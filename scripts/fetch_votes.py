#!/usr/bin/env python3
"""
Task 4 — Fetch roll call vote positions for bills in bill_mapping.json.

For each primary bill:
  1. Calls Congress.gov to get bill actions and find roll call vote URLs
  2. Downloads the vote XML from House Clerk or Senate.gov
  3. Parses each member's vote position
  4. Upserts into the voting_records table

Usage:
    python scripts/fetch_votes.py
    python scripts/fetch_votes.py --force  # re-fetch cached XML
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import re
import time
import argparse
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional

import httpx
from lxml import etree
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from sqlalchemy import and_

from backend.models.database import engine, init_db, Member, VotingRecord

load_dotenv()

API_KEY = os.getenv("CONGRESS_GOV_API_KEY", "")
BASE_URL = "https://api.congress.gov/v3"
CACHE_DIR = Path("data/cache/congress_gov")
BILL_MAPPING_PATH = Path("data/bill_mapping.json")
DELAY = 0.5

CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Regex patterns for House Clerk and Senate URLs in bill actions
HOUSE_VOTE_RE = re.compile(
    r"https?://clerk\.house\.gov/evs/(\d{4})/roll(\d+)\.xml", re.IGNORECASE
)
SENATE_VOTE_RE = re.compile(
    r"https?://www\.senate\.gov/legislative/LIS/roll_call_votes/vote(\d+)(\d)/vote_(\d+)_(\d)_(\d+)\.xml",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Congress.gov helpers
# ---------------------------------------------------------------------------


def cache_path(key: str) -> Path:
    h = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / f"{h}.json"


def api_get(path: str, params: Optional[dict] = None) -> Optional[dict]:
    params = params or {}
    params["api_key"] = API_KEY
    cache_key = path + json.dumps(params, sort_keys=True)
    cp = cache_path(cache_key)
    if cp.exists():
        try:
            return json.loads(cp.read_text())
        except Exception:
            pass
    url = f"{BASE_URL}/{path.lstrip('/')}"
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
            cp.write_text(json.dumps(data))
            time.sleep(DELAY)
            return data
    except Exception as e:
        print(f"    API error {path}: {e}")
        return None


def fetch_bill_actions(congress: int, btype: str, number: str) -> list[dict]:
    result = api_get(f"/bill/{congress}/{btype}/{number}/actions", {"limit": 250})
    if not result:
        return []
    return result.get("actions", [])


def extract_vote_urls(actions: list[dict]) -> list[str]:
    """Pull House Clerk and Senate.gov vote XML URLs from bill actions."""
    urls = []
    for action in actions:
        text = action.get("text", "")
        # Congress.gov sometimes puts the URL in the action text
        urls.extend(HOUSE_VOTE_RE.findall(text))  # returns (year, roll_num) tuples
        urls.extend(SENATE_VOTE_RE.findall(text))

        # Also check the recordedVotes field
        for rv in action.get("recordedVotes", []):
            url = rv.get("url", "")
            if url:
                urls_direct = [url]
                for u in urls_direct:
                    if "clerk.house.gov" in u or "senate.gov" in u:
                        urls.append(u)
    return urls


def build_house_url(year: str, roll_num: str) -> str:
    roll_padded = roll_num.zfill(3)
    return f"https://clerk.house.gov/evs/{year}/roll{roll_padded}.xml"


def find_vote_urls_in_actions(actions: list[dict]) -> list[tuple[str, str]]:
    """Return list of (url, source) tuples from bill actions."""
    results = []
    for action in actions:
        # Check recordedVotes array (most reliable)
        for rv in action.get("recordedVotes", []):
            url = rv.get("url", "")
            if not url:
                continue
            if "clerk.house.gov" in url:
                results.append((url, "house_clerk"))
            elif "senate.gov" in url:
                results.append((url, "senate_gov"))

        # Also scan action text for embedded URLs
        text = action.get("text", "")
        for m in HOUSE_VOTE_RE.finditer(text):
            url = build_house_url(m.group(1), m.group(2))
            results.append((url, "house_clerk"))

    return results


# ---------------------------------------------------------------------------
# XML parsing
# ---------------------------------------------------------------------------


def fetch_xml(url: str, force: bool = False) -> Optional[bytes]:
    cp = CACHE_DIR / (hashlib.md5(url.encode()).hexdigest() + ".xml")
    if cp.exists() and not force:
        return cp.read_bytes()
    try:
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            cp.write_bytes(resp.content)
            time.sleep(DELAY)
            return resp.content
    except Exception as e:
        print(f"    XML fetch error {url}: {e}")
        return None


def parse_house_xml(xml_bytes: bytes) -> list[dict]:
    """
    Parse House Clerk roll call vote XML.
    Returns list of {bioguide, position, name} dicts.

    Structure:
      <rollcall-vote>
        <vote-data>
          <recorded-vote>
            <legislator name-id="BIOGUIDE">...</legislator>
            <vote>Yea|Nay|Not Voting|Present</vote>
          </recorded-vote>
        </vote-data>
      </rollcall-vote>
    """
    try:
        root = etree.fromstring(xml_bytes)
    except Exception as e:
        print(f"    XML parse error: {e}")
        return []

    votes = []
    for rv in root.iter("recorded-vote"):
        leg = rv.find("legislator")
        vote_el = rv.find("vote")
        if leg is None or vote_el is None:
            continue
        bioguide = leg.get("name-id", "").strip()
        position_raw = (vote_el.text or "").strip()
        position = normalize_position(position_raw)
        if bioguide:
            votes.append({"bioguide": bioguide, "position": position})
    return votes


def parse_senate_xml(xml_bytes: bytes, lis_to_bioguide: dict) -> list:
    """
    Parse Senate roll call vote XML.
    Returns list of {bioguide, position} dicts.

    Structure:
      <roll_call_vote>
        <members>
          <member>
            <lis_member_id>...</lis_member_id>
            <vote_cast>Yea|Nay|Not Voting|Present</vote_cast>
          </member>
        </members>
      </roll_call_vote>
    """
    try:
        root = etree.fromstring(xml_bytes)
    except Exception as e:
        print(f"    XML parse error: {e}")
        return []

    votes = []
    for member in root.iter("member"):
        lis_id_el = member.find("lis_member_id")
        vote_el = member.find("vote_cast")
        if lis_id_el is None or vote_el is None:
            continue
        lis_id = (lis_id_el.text or "").strip()
        position_raw = (vote_el.text or "").strip()
        position = normalize_position(position_raw)
        bioguide = lis_to_bioguide.get(lis_id)
        if bioguide:
            votes.append({"bioguide": bioguide, "position": position})
        elif lis_id:
            # Store with lis_id prefix so we can debug
            votes.append({"bioguide": f"LIS:{lis_id}", "position": position})
    return votes


def normalize_position(raw: str) -> str:
    mapping = {
        "yea": "Yes",
        "yes": "Yes",
        "aye": "Yes",
        "nay": "No",
        "no": "No",
        "not voting": "Not Voting",
        "present": "Present",
        "paired for": "Present",
        "paired against": "Present",
    }
    return mapping.get(raw.lower(), raw)


def extract_vote_date(actions: list, url: str) -> Optional[str]:
    """Try to find the date associated with a vote URL."""
    for action in actions:
        for rv in action.get("recordedVotes", []):
            if rv.get("url") == url:
                return action.get("actionDate")
    return None


# ---------------------------------------------------------------------------
# LIS ID → bioguide mapping (for Senate votes)
# ---------------------------------------------------------------------------


def build_lis_to_bioguide() -> dict:
    """
    Build a map from LIS member IDs to bioguide IDs using the congress-legislators data.
    """
    import yaml
    url = "https://raw.githubusercontent.com/unitedstates/congress-legislators/main/legislators-current.yaml"
    cp = CACHE_DIR / "legislators_current.yaml"
    if cp.exists():
        data = yaml.safe_load(cp.read_text())
    else:
        try:
            with httpx.Client(timeout=30) as client:
                resp = client.get(url)
                resp.raise_for_status()
            data = yaml.safe_load(resp.text)
            cp.write_text(resp.text)
        except Exception as e:
            print(f"  WARNING: Could not fetch legislators for LIS map: {e}")
            return {}

    mapping = {}
    for leg in data:
        ids = leg.get("id", {})
        bioguide = ids.get("bioguide")
        lis = ids.get("lis")
        if bioguide and lis:
            mapping[str(lis)] = bioguide
    return mapping


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------


def get_member_ids(session: Session) -> set:
    return {m.id for m in session.query(Member).all()}


def upsert_vote(session: Session, member_id: str, bill_id: str, bill_title: str,
                position: str, vote_date: Optional[str], congress: Optional[int],
                source: str):
    existing = session.query(VotingRecord).filter(
        and_(VotingRecord.member_id == member_id, VotingRecord.bill_id == bill_id)
    ).first()
    if existing:
        existing.vote_position = position
        existing.vote_date = vote_date
        existing.congress = congress
        existing.source = source
    else:
        session.add(VotingRecord(
            member_id=member_id,
            bill_id=bill_id,
            bill_title=bill_title,
            vote_position=position,
            vote_date=vote_date,
            congress=congress,
            source=source,
        ))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Re-fetch cached XML")
    args = parser.parse_args()

    if not API_KEY:
        print("ERROR: CONGRESS_GOV_API_KEY not set in .env")
        sys.exit(1)

    if not BILL_MAPPING_PATH.exists():
        print(f"ERROR: {BILL_MAPPING_PATH} not found")
        sys.exit(1)

    init_db()
    mapping = json.loads(BILL_MAPPING_PATH.read_text())
    lis_to_bioguide = build_lis_to_bioguide()
    print(f"Built LIS→bioguide map for {len(lis_to_bioguide)} senators\n")

    # Focus on primary-weight bills only (most likely to have floor votes)
    primary_bills = [
        (policy_id, bill)
        for policy_id, policy_data in mapping.items()
        for bill in policy_data.get("bills", [])
        if bill.get("weight") == "primary"
    ]
    print(f"Processing {len(primary_bills)} primary bills for roll call votes\n")

    total_votes = total_records = total_skipped = 0

    with Session(engine) as session:
        member_ids = get_member_ids(session)
        print(f"DB has {len(member_ids)} members\n")

        for policy_id, bill in primary_bills:
            bill_id = bill["bill_id"]
            congress = bill.get("congress")
            btype = bill.get("type")
            number = bill.get("number")
            title = bill.get("title", bill_id)

            if not all([congress, btype, number]):
                continue

            print(f"  [{policy_id}] {bill_id}: {title[:60]}")

            # Get bill actions to find vote URLs
            actions = fetch_bill_actions(congress, btype, number)
            vote_urls = find_vote_urls_in_actions(actions)

            if not vote_urls:
                print(f"    No roll call votes found in bill actions")
                continue

            for vote_url, source in vote_urls:
                print(f"    Fetching {source} XML: {vote_url}")
                xml_bytes = fetch_xml(vote_url, force=args.force)
                if xml_bytes is None:
                    print(f"    Not found or error")
                    continue

                if source == "house_clerk":
                    vote_records = parse_house_xml(xml_bytes)
                else:
                    vote_records = parse_senate_xml(xml_bytes, lis_to_bioguide)

                vote_date = extract_vote_date(actions, vote_url)

                inserted_for_bill = skipped_for_bill = 0
                for vr in vote_records:
                    bioguide = vr["bioguide"]
                    if bioguide not in member_ids:
                        skipped_for_bill += 1
                        continue
                    upsert_vote(
                        session=session,
                        member_id=bioguide,
                        bill_id=bill_id,
                        bill_title=title,
                        position=vr["position"],
                        vote_date=vote_date,
                        congress=congress,
                        source=source,
                    )
                    inserted_for_bill += 1

                session.commit()
                total_records += inserted_for_bill
                total_skipped += skipped_for_bill
                print(f"    Stored {inserted_for_bill} member votes ({skipped_for_bill} non-members skipped)")
                total_votes += 1

    print(f"\nDone:")
    print(f"  {total_votes} vote XML files processed")
    print(f"  {total_records} voting_records upserted")
    print(f"  {total_skipped} votes skipped (member not in DB)")


if __name__ == "__main__":
    main()
