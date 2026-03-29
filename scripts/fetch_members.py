#!/usr/bin/env python3
"""
Task 1 — Fetch all current Democratic members of Congress.

Source: https://theunitedstates.io/congress-legislators/legislators-current.json
Upserts into the members table (safe to re-run).
"""

import sys
import os

# Run from project root: python scripts/fetch_members.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
import httpx
from sqlalchemy.orm import Session
from backend.models.database import engine, init_db, Member

# theunitedstates.io is gone (410); use the GitHub repo directly
LEGISLATORS_URL = "https://raw.githubusercontent.com/unitedstates/congress-legislators/main/legislators-current.yaml"
HOUSE_PHOTO_URL = "https://clerk.house.gov/images/members/{bioguide}.jpg"
SENATE_PHOTO_URL = "https://www.congress.gov/img/member/{bioguide}_200.jpg"

# Independents who caucus with Democrats (bioguide IDs)
DEM_CAUCUS_INDEPENDENTS = {
    "S000033",  # Bernie Sanders (VT)
    "K000383",  # Angus King (ME)
}


def fetch_legislators() -> list[dict]:
    print("Downloading legislators roster from GitHub (unitedstates/congress-legislators)...")
    with httpx.Client(timeout=30) as client:
        resp = client.get(LEGISLATORS_URL)
        resp.raise_for_status()
    data = yaml.safe_load(resp.text)
    print(f"  Downloaded {len(data)} total legislators")
    return data


def is_democrat(leg: dict) -> bool:
    terms = leg.get("terms", [])
    if not terms:
        return False
    latest = terms[-1]
    party = latest.get("party", "")
    bioguide = leg.get("id", {}).get("bioguide", "")
    if party == "Democrat":
        return True
    if party == "Independent" and bioguide in DEM_CAUCUS_INDEPENDENTS:
        return True
    return False


def build_member(leg: dict) -> Member:
    bioguide = leg["id"]["bioguide"]
    name = leg.get("name", {})
    terms = leg.get("terms", [])
    latest = terms[-1]
    earliest = terms[0]

    chamber = "senate" if latest.get("type") == "sen" else "house"

    district = latest.get("district")
    district_str = str(district) if district is not None else None

    start_year = None
    start_str = earliest.get("start", "")
    if start_str:
        try:
            start_year = int(start_str[:4])
        except (ValueError, TypeError):
            pass

    photo_url = HOUSE_PHOTO_URL.format(bioguide=bioguide) if chamber == "house" else SENATE_PHOTO_URL.format(bioguide=bioguide)

    return Member(
        id=bioguide,
        first_name=name.get("first", ""),
        last_name=name.get("last", ""),
        state=latest.get("state", ""),
        district=district_str,
        chamber=chamber,
        party=latest.get("party", "Democrat"),
        photo_url=photo_url,
        website=latest.get("url"),
        in_office=True,
        congress_start_year=start_year,
    )


def upsert_member(session: Session, m: Member) -> str:
    """Returns 'inserted' or 'updated'."""
    existing = session.get(Member, m.id)
    if existing:
        existing.first_name = m.first_name
        existing.last_name = m.last_name
        existing.state = m.state
        existing.district = m.district
        existing.chamber = m.chamber
        existing.party = m.party
        existing.photo_url = m.photo_url
        existing.website = m.website
        existing.in_office = m.in_office
        existing.congress_start_year = m.congress_start_year
        return "updated"
    else:
        session.add(m)
        return "inserted"


def main():
    init_db()
    legislators = fetch_legislators()

    dems = [leg for leg in legislators if is_democrat(leg)]
    print(f"  Found {len(dems)} Democrats + Dem-caucusing independents")

    inserted = updated = house = senate = 0

    with Session(engine) as session:
        for leg in dems:
            try:
                m = build_member(leg)
                action = upsert_member(session, m)
                if action == "inserted":
                    inserted += 1
                else:
                    updated += 1
                if m.chamber == "house":
                    house += 1
                else:
                    senate += 1
            except Exception as e:
                bioguide = leg.get("id", {}).get("bioguide", "?")
                print(f"  ERROR processing {bioguide}: {e}")
        session.commit()

    total = inserted + updated
    print(f"\nLoaded {total} Democrats ({house} House, {senate} Senate)")
    print(f"  {inserted} inserted, {updated} updated")


if __name__ == "__main__":
    main()
