#!/usr/bin/env python3
"""
Task 3 — Fetch cosponsorship data for all bills in bill_mapping.json.

For each bill:
  - Calls Congress.gov /bill/{congress}/{type}/{number}/cosponsors
  - Also captures the bill sponsor from /bill/{congress}/{type}/{number}
  - Writes data/cosponsorships.json (keyed by bill_id)
  - Caches all API responses under data/cache/congress_gov/

Usage:
    python scripts/fetch_cosponsorships.py
    python scripts/fetch_cosponsorships.py --force  # ignore cache
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import time
import argparse
import hashlib
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("CONGRESS_GOV_API_KEY", "")
BASE_URL = "https://api.congress.gov/v3"
CACHE_DIR = Path("data/cache/congress_gov")
BILL_MAPPING_PATH = Path("data/bill_mapping.json")
OUTPUT_PATH = Path("data/cosponsorships.json")
DELAY = 0.5

CACHE_DIR.mkdir(parents=True, exist_ok=True)


def cache_path(key: str) -> Path:
    h = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / f"{h}.json"


def api_get(path: str, params: Optional[dict] = None, force: bool = False) -> Optional[dict]:
    """Cached GET against Congress.gov. Returns None on 404 or error."""
    params = params or {}
    params["api_key"] = API_KEY

    cache_key = path + json.dumps(params, sort_keys=True)
    cp = cache_path(cache_key)

    if cp.exists() and not force:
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
        print(f"    ERROR {path}: {e}")
        return None


def fetch_bill_info(congress: int, btype: str, number: str) -> Optional[dict]:
    """Fetch bill metadata including sponsor."""
    return api_get(f"/bill/{congress}/{btype}/{number}")


def fetch_cosponsors(congress: int, btype: str, number: str, force: bool = False) -> list:
    """Fetch all cosponsors for a bill (handles pagination)."""
    cosponsors = []
    offset = 0
    limit = 250

    while True:
        path = f"/bill/{congress}/{btype}/{number}/cosponsors"
        result = api_get(path, {"limit": limit, "offset": offset}, force=force)
        if not result:
            break

        batch = result.get("cosponsors", [])
        cosponsors.extend(batch)

        pagination = result.get("pagination", {})
        total = pagination.get("count", len(cosponsors))
        if len(cosponsors) >= total or len(batch) < limit:
            break
        offset += limit

    return cosponsors


def extract_bioguide(cosponsor: dict) -> Optional[str]:
    """Extract bioguide ID from a cosponsor record."""
    # Congress.gov returns bioguideId directly
    return cosponsor.get("bioguideId")


def extract_sponsor_bioguide(bill_data: dict) -> Optional[str]:
    """Extract the sponsor's bioguide from a bill detail record."""
    sponsors = bill_data.get("bill", {}).get("sponsors", [])
    if sponsors:
        return sponsors[0].get("bioguideId")
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Ignore cache and re-fetch")
    args = parser.parse_args()

    if not API_KEY:
        print("ERROR: CONGRESS_GOV_API_KEY not set in .env")
        sys.exit(1)

    if not BILL_MAPPING_PATH.exists():
        print(f"ERROR: {BILL_MAPPING_PATH} not found")
        sys.exit(1)

    mapping = json.loads(BILL_MAPPING_PATH.read_text())

    # Load existing cosponsorships if any (for incremental updates)
    existing: dict = {}
    if OUTPUT_PATH.exists():
        try:
            existing = json.loads(OUTPUT_PATH.read_text())
        except Exception:
            pass

    # Collect all unique bills across all policies
    all_bills: list[dict] = []
    seen_ids: set[str] = set()
    for policy_data in mapping.values():
        for bill in policy_data.get("bills", []):
            bill_id = bill.get("bill_id")
            if bill_id and bill_id not in seen_ids:
                all_bills.append(bill)
                seen_ids.add(bill_id)

    print(f"Fetching cosponsors for {len(all_bills)} unique bills...\n")

    results: dict = dict(existing)
    success = errors = skipped = 0

    for i, bill in enumerate(all_bills, 1):
        bill_id = bill["bill_id"]
        congress = bill.get("congress")
        btype = bill.get("type")
        number = bill.get("number")

        if not all([congress, btype, number]):
            print(f"  [{i}/{len(all_bills)}] SKIP {bill_id} — missing congress/type/number")
            skipped += 1
            continue

        if bill_id in results and not args.force:
            print(f"  [{i}/{len(all_bills)}] CACHED {bill_id}")
            skipped += 1
            continue

        print(f"  [{i}/{len(all_bills)}] {bill_id} — ", end="", flush=True)

        # Fetch bill metadata for sponsor
        bill_data = fetch_bill_info(congress, btype, number)
        if bill_data is None:
            print("not found (404)")
            errors += 1
            continue

        sponsor = extract_sponsor_bioguide(bill_data)

        # Fetch cosponsors
        cosponsors_raw = fetch_cosponsors(congress, btype, number, force=args.force)
        cosponsor_ids = [
            bid for c in cosponsors_raw
            if (bid := extract_bioguide(c)) is not None
        ]

        results[bill_id] = {
            "sponsor": sponsor,
            "cosponsors": cosponsor_ids,
            "total_cosponsors": len(cosponsor_ids),
        }

        print(f"sponsor={sponsor}, {len(cosponsor_ids)} cosponsors")
        success += 1

    # Write output
    OUTPUT_PATH.write_text(json.dumps(results, indent=2))

    print(f"\nDone: {success} fetched, {skipped} cached/skipped, {errors} errors")
    print(f"Wrote {OUTPUT_PATH} ({len(results)} bills)")

    # Cross-reference with members in DB
    _print_member_coverage(results)


def _print_member_coverage(cosponsorships: dict):
    """Print how many DB members appear in cosponsorship data."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from sqlalchemy.orm import Session
        from backend.models.database import engine, Member

        with Session(engine) as session:
            member_ids = {m.id for m in session.query(Member).all()}

        all_cosponsor_ids: set[str] = set()
        for data in cosponsorships.values():
            all_cosponsor_ids.update(data.get("cosponsors", []))
            if sponsor := data.get("sponsor"):
                all_cosponsor_ids.add(sponsor)

        matched = all_cosponsor_ids & member_ids
        print(f"\nMember coverage: {len(matched)} of {len(member_ids)} DB members appear in cosponsorship data")
    except Exception as e:
        print(f"\n(Could not compute member coverage: {e})")


if __name__ == "__main__":
    main()
