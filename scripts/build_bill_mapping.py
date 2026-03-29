#!/usr/bin/env python3
"""
Task 2 — Search Congress.gov for relevant bills per policy and update bill_mapping.json.

This script:
  1. Validates existing bills in bill_mapping.json against the Congress.gov API
  2. Searches Congress.gov by keyword to find additional relevant bills
  3. Updates bill_mapping.json in place (safe to re-run)

Usage:
    python scripts/build_bill_mapping.py
    python scripts/build_bill_mapping.py --search-only   # skip validation
    python scripts/build_bill_mapping.py --validate-only # skip keyword search
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import time
import argparse
import hashlib
import re
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("CONGRESS_GOV_API_KEY", "")
BASE_URL = "https://api.congress.gov/v3"
CACHE_DIR = Path("data/cache/congress_gov")
BILL_MAPPING_PATH = Path("data/bill_mapping.json")
DELAY = 0.5  # seconds between API calls

CACHE_DIR.mkdir(parents=True, exist_ok=True)


def cache_path(key: str) -> Path:
    h = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / f"{h}.json"


def api_get(path: str, params: Optional[dict] = None) -> Optional[dict]:
    """Cached GET from Congress.gov API. Returns None on error."""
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


def validate_bill(bill: dict) -> bool:
    """Check if a bill exists in the Congress.gov API."""
    congress = bill.get("congress")
    btype = bill.get("type")
    number = bill.get("number")
    if not all([congress, btype, number]):
        return False
    result = api_get(f"/bill/{congress}/{btype}/{number}")
    return result is not None


def official_bill_title(bill: dict) -> str:
    """Return the current official Congress.gov title for a mapped bill."""
    congress = bill.get("congress")
    btype = bill.get("type")
    number = bill.get("number")
    if not all([congress, btype, number]):
        return ""
    result = api_get(f"/bill/{congress}/{btype}/{number}")
    if not result:
        return ""
    return result.get("bill", {}).get("title", "")


def search_bills(congress: int, query: str, limit: int = 20) -> list[dict]:
    """Search Congress.gov for bills matching a query."""
    result = api_get(f"/bill/{congress}", {"query": query, "limit": limit, "sort": "relevance"})
    if not result:
        return []
    return result.get("bills", [])


def parse_bill_type_and_number(bill_data: dict):
    """Extract type and number from Congress.gov search result."""
    url = bill_data.get("url", "")
    # URL format: .../bill/{congress}/{type}/{number}
    parts = url.rstrip("/").split("/")
    if len(parts) >= 2:
        return parts[-2].lower(), parts[-1]
    return "", ""


def make_bill_id(congress: int, btype: str, number: str) -> str:
    return f"{btype}{number}-{congress}"


def bills_already_mapped(mapping: dict, policy_id: str) -> set[str]:
    return {b["bill_id"] for b in mapping.get(policy_id, {}).get("bills", [])}


def _normalize_title(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def candidate_matches_policy(policy_data: dict, title: str) -> bool:
    """
    Only auto-add search results whose titles clearly match the policy terms.

    The search API returns many false positives for broad issue keywords. If the
    title does not directly match the policy vocabulary, leave it for manual
    curation instead of polluting the linkage set.
    """
    normalized_title = _normalize_title(title)
    if not normalized_title:
        return False

    for term in policy_data.get("search_terms", []):
        normalized_term = _normalize_title(term)
        if normalized_term and normalized_term in normalized_title:
            return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--search-only", action="store_true")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()

    if not API_KEY:
        print("ERROR: CONGRESS_GOV_API_KEY not set in .env")
        sys.exit(1)

    if not BILL_MAPPING_PATH.exists():
        print(f"ERROR: {BILL_MAPPING_PATH} not found. Run from project root.")
        sys.exit(1)

    mapping = json.loads(BILL_MAPPING_PATH.read_text())
    print(f"Loaded bill_mapping.json with {len(mapping)} policies\n")

    # --- Step 1: Validate existing bills ---
    if not args.search_only:
        print("=== Validating existing bills ===")
        invalid_count = 0
        for policy_id, policy_data in mapping.items():
            policy_name = policy_data["policy"]
            bills = policy_data.get("bills", [])
            valid_bills = []
            for bill in bills:
                bill_id = bill["bill_id"]
                exists = validate_bill(bill)
                if exists:
                    current_title = official_bill_title(bill)
                    if current_title and bill.get("title") != current_title:
                        print(f"  [{policy_id}] ↺ {bill_id} — title updated to official Congress.gov title")
                        bill["title"] = current_title
                    valid_bills.append(bill)
                    print(f"  [{policy_id}] ✓ {bill_id}")
                else:
                    print(f"  [{policy_id}] ✗ {bill_id} — not found, removing")
                    invalid_count += 1
            mapping[policy_id]["bills"] = valid_bills
        print(f"\n  Removed {invalid_count} invalid bills\n")

    # --- Step 2: Search for additional bills ---
    if not args.validate_only:
        print("=== Searching for additional bills ===")
        added_count = 0
        for policy_id, policy_data in mapping.items():
            policy_name = policy_data["policy"]
            search_terms = policy_data.get("search_terms", [])
            existing_ids = bills_already_mapped(mapping, policy_id)
            print(f"\n  Policy {policy_id}: {policy_name}")

            new_bills = []
            for term in search_terms[:2]:  # limit to 2 terms per policy to stay within rate limits
                for congress in [118, 119]:
                    results = search_bills(congress, term, limit=10)
                    for r in results:
                        btype, number = parse_bill_type_and_number(r)
                        if not btype or not number:
                            continue
                        bill_id = make_bill_id(congress, btype, number)
                        if bill_id in existing_ids:
                            continue
                        title = r.get("title", "")
                        if not candidate_matches_policy(policy_data, title):
                            continue
                        new_bill = {
                            "bill_id": bill_id,
                            "title": title,
                            "congress": congress,
                            "type": btype,
                            "number": number,
                            "signal": "support",  # default; requires human review
                            "weight": "secondary",
                            "source": "api_search",
                            "search_term": term,
                        }
                        new_bills.append(new_bill)
                        existing_ids.add(bill_id)

            if new_bills:
                mapping[policy_id]["bills"].extend(new_bills)
                added_count += len(new_bills)
                print(f"    Added {len(new_bills)} bills from API search")
            else:
                print(f"    No new bills found")

        print(f"\n  Added {added_count} bills from API search\n")

    # Save updated mapping
    BILL_MAPPING_PATH.write_text(json.dumps(mapping, indent=2))
    total = sum(len(p.get("bills", [])) for p in mapping.values())
    print(f"Saved bill_mapping.json — {total} total bills across {len(mapping)} policies")


if __name__ == "__main__":
    main()
