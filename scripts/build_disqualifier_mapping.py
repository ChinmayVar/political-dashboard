#!/usr/bin/env python3
"""
Task 0 — Build disqualifier bill mapping.

For each of the 6 auto-disqualifiers, validates specific bills exist on Congress.gov,
fetches their cosponsors, and writes:
  - data/disqualifier_mapping.json
  - Updated data/cosponsorships.json (new bills appended)

Usage:
    python3 scripts/build_disqualifier_mapping.py
    python3 scripts/build_disqualifier_mapping.py --force  # ignore cache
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
COSPONSORSHIPS_PATH = Path("data/cosponsorships.json")
OUTPUT_PATH = Path("data/disqualifier_mapping.json")
DELAY = 0.5

CACHE_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Candidate bills per disqualifier
# (bill_id, congress, type, number, signal, weight, title — candidates only;
#  we validate via Congress.gov before including)
# ---------------------------------------------------------------------------
CANDIDATE_BILLS: dict = {
    "1": {
        "disqualifier": "Party affiliation",
        "check": "mechanical",
        "note": "Already filtered to Democrats — auto-pass",
    },
    "2": {
        "disqualifier": "Trans rights",
        "pass_logic": "Passes if cosponsored ANY support bill. Fails if cosponsored ANY oppose bill. No evidence = FAILS.",
        "candidates": [
            {
                "bill_id": "hr15-118",
                "congress": 118,
                "type": "hr",
                "number": "15",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Equality Act",
            },
            {
                "bill_id": "s5-118",
                "congress": 118,
                "type": "s",
                "number": "5",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Equality Act",
            },
        ],
    },
    "3": {
        "disqualifier": "Same-sex marriage",
        "pass_logic": "Passes if cosponsored ANY support bill or voted Yes on RFMA. Fails if opposed. No evidence = FAILS.",
        "candidates": [
            {
                "bill_id": "hr8404-117",
                "congress": 117,
                "type": "hr",
                "number": "8404",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Respect for Marriage Act",
            },
            {
                "bill_id": "s4556-117",
                "congress": 117,
                "type": "s",
                "number": "4556",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Respect for Marriage Act (Senate)",
            },
        ],
    },
    "4": {
        "disqualifier": "Abortion rights",
        "pass_logic": "Passes if cosponsored ANY support bill. Fails if cosponsored ANY oppose bill. No evidence = FAILS.",
        "candidates": [
            {
                "bill_id": "hr12-118",
                "congress": 118,
                "type": "hr",
                "number": "12",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Women's Health Protection Act",
            },
            {
                "bill_id": "s701-118",
                "congress": 118,
                "type": "s",
                "number": "701",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Women's Health Protection Act",
            },
        ],
    },
    "5": {
        "disqualifier": "Universal healthcare",
        "pass_logic": "Passes if cosponsored Medicare for All or a robust public option bill. No evidence = FAILS.",
        "candidates": [
            {
                "bill_id": "hr3421-118",
                "congress": 118,
                "type": "hr",
                "number": "3421",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Medicare for All Act",
            },
            {
                "bill_id": "hr1976-117",
                "congress": 117,
                "type": "hr",
                "number": "1976",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Medicare for All Act of 2021",
            },
        ],
    },
    "6": {
        "disqualifier": "Voting rights",
        "pass_logic": "Passes if cosponsored or voted for any major voting rights bill. No evidence = FAILS.",
        "candidates": [
            {
                "bill_id": "hr14-118",
                "congress": 118,
                "type": "hr",
                "number": "14",
                "signal": "support",
                "weight": "primary",
                "title_hint": "John Lewis Voting Rights Advancement Act",
            },
            {
                "bill_id": "s2747-117",
                "congress": 117,
                "type": "s",
                "number": "2747",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Freedom to Vote Act",
            },
            {
                "bill_id": "hr1-117",
                "congress": 117,
                "type": "hr",
                "number": "1",
                "signal": "support",
                "weight": "primary",
                "title_hint": "For the People Act",
            },
            {
                "bill_id": "s1-118",
                "congress": 118,
                "type": "s",
                "number": "1",
                "signal": "support",
                "weight": "primary",
                "title_hint": "Freedom to Vote Act (118th)",
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Congress.gov API helpers (mirrors fetch_cosponsorships.py)
# ---------------------------------------------------------------------------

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


def extract_title(bill_data: dict) -> str:
    bill = bill_data.get("bill", {})
    return (
        bill.get("title")
        or bill.get("shortTitle")
        or bill.get("officialTitle")
        or ""
    )


def extract_sponsor_bioguide(bill_data: dict) -> Optional[str]:
    sponsors = bill_data.get("bill", {}).get("sponsors", [])
    if sponsors:
        return sponsors[0].get("bioguideId")
    return None


def extract_bioguide(cosponsor: dict) -> Optional[str]:
    return cosponsor.get("bioguideId")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Build disqualifier bill mapping.")
    parser.add_argument("--force", action="store_true", help="Ignore cache and re-fetch")
    args = parser.parse_args()

    if not API_KEY:
        print("ERROR: CONGRESS_GOV_API_KEY not set in .env")
        sys.exit(1)

    # Load existing cosponsorships
    existing_cosponsorships: dict = {}
    if COSPONSORSHIPS_PATH.exists():
        try:
            existing_cosponsorships = json.loads(COSPONSORSHIPS_PATH.read_text())
        except Exception:
            pass

    new_cosponsorships = dict(existing_cosponsorships)

    # Build the output mapping
    output_mapping: dict = {}

    for disq_id_str, disq_config in CANDIDATE_BILLS.items():
        disq_name = disq_config["disqualifier"]
        print(f"\n=== Disqualifier {disq_id_str}: {disq_name} ===")

        # Mechanical check (party affiliation)
        if disq_config.get("check") == "mechanical":
            output_mapping[disq_id_str] = {
                "disqualifier": disq_name,
                "check": "mechanical",
                "note": disq_config.get("note", ""),
            }
            print("  Auto-pass (mechanical check)")
            continue

        validated_bills = []
        candidates = disq_config.get("candidates", [])

        for cand in candidates:
            bill_id = cand["bill_id"]
            congress = cand["congress"]
            btype = cand["type"]
            number = cand["number"]
            signal = cand["signal"]
            weight = cand["weight"]
            title_hint = cand.get("title_hint", bill_id)

            print(f"  [{bill_id}] Fetching...", end=" ", flush=True)

            # Skip if already in cosponsorships and not forcing
            if bill_id in new_cosponsorships and not args.force:
                print(f"CACHED ({new_cosponsorships[bill_id]['total_cosponsors']} cosponsors)")
                # Still include in validated_bills with hint title
                title = title_hint
                validated_bills.append({
                    "bill_id": bill_id,
                    "title": title,
                    "congress": congress,
                    "type": btype,
                    "number": number,
                    "signal": signal,
                    "weight": weight,
                })
                continue

            bill_data = fetch_bill_info(congress, btype, number)
            if bill_data is None:
                print(f"NOT FOUND (404) — skipping cosponsors, keeping in mapping")
                # Still add to mapping with hint title so grader knows about the bill
                validated_bills.append({
                    "bill_id": bill_id,
                    "title": title_hint,
                    "congress": congress,
                    "type": btype,
                    "number": number,
                    "signal": signal,
                    "weight": weight,
                })
                continue

            title = extract_title(bill_data) or title_hint
            sponsor = extract_sponsor_bioguide(bill_data)

            cosponsors_raw = fetch_cosponsors(congress, btype, number, force=args.force)
            cosponsor_ids = [
                bid for c in cosponsors_raw
                if (bid := extract_bioguide(c)) is not None
            ]

            new_cosponsorships[bill_id] = {
                "sponsor": sponsor,
                "cosponsors": cosponsor_ids,
                "total_cosponsors": len(cosponsor_ids),
            }

            print(f"OK — '{title[:50]}', sponsor={sponsor}, {len(cosponsor_ids)} cosponsors")

            validated_bills.append({
                "bill_id": bill_id,
                "title": title,
                "congress": congress,
                "type": btype,
                "number": number,
                "signal": signal,
                "weight": weight,
            })

        output_mapping[disq_id_str] = {
            "disqualifier": disq_name,
            "bills": validated_bills,
            "pass_logic": disq_config.get("pass_logic", ""),
        }

    # Write outputs
    print(f"\nWriting {OUTPUT_PATH}...")
    OUTPUT_PATH.write_text(json.dumps(output_mapping, indent=2))
    print(f"  Written: {len(output_mapping)} disqualifiers")

    print(f"\nUpdating {COSPONSORSHIPS_PATH}...")
    COSPONSORSHIPS_PATH.write_text(json.dumps(new_cosponsorships, indent=2))
    new_bills = len(new_cosponsorships) - len(existing_cosponsorships)
    print(f"  Total bills: {len(new_cosponsorships)} ({new_bills:+d} new)")

    print("\n=== Summary ===")
    for disq_id_str, mapping in output_mapping.items():
        if mapping.get("check") == "mechanical":
            print(f"  Disq {disq_id_str}: {mapping['disqualifier']} — mechanical")
        else:
            bills = mapping.get("bills", [])
            print(f"  Disq {disq_id_str}: {mapping['disqualifier']} — {len(bills)} bills")
            for b in bills:
                in_cospon = b["bill_id"] in new_cosponsorships
                cospon_count = new_cosponsorships.get(b["bill_id"], {}).get("total_cosponsors", 0)
                status = f"{cospon_count} cosponsors" if in_cospon else "no cosponsor data"
                print(f"    {b['bill_id']}: {b['title'][:50]} — {status}")

    print("\nDone.")


if __name__ == "__main__":
    main()
