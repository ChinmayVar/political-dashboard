import json
from pathlib import Path

from backend.grader.engine import determine_position, load_bill_mapping, load_cosponsorships


def test_policy_1_mapping_uses_canonical_carbon_pricing_bill_ids():
    mapping = load_bill_mapping("data/bill_mapping.json")

    policy_1_bills = {bill["bill_id"]: bill for bill in mapping["1"]["bills"]}

    assert "hr2307-117" in policy_1_bills
    assert "s3422-118" in policy_1_bills
    assert "hr5744-118" in policy_1_bills
    assert "hr2307-118" not in policy_1_bills
    assert "s3491-118" not in policy_1_bills
    assert policy_1_bills["s3422-118"]["title"] == "Clean Competition Act"
    assert policy_1_bills["hr5744-118"]["title"] == "Energy Innovation and Carbon Dividend Act of 2023"


def test_carbon_pricing_policy_recognizes_whitehouse_and_clean_competition_cosponsors():
    mapping = load_bill_mapping("data/bill_mapping.json")
    cosponsorships = load_cosponsorships("data/cosponsorships.json")
    carbon_bills = mapping["1"]["bills"]

    whitehouse = determine_position("W000802", carbon_bills, cosponsorships, {})
    assert whitehouse["position"] == "supports"
    assert whitehouse["issue_stance"] == "supports"
    assert whitehouse["evidence_source"] in {"sponsorship", "cosponsorship"}
    assert "Clean Competition Act" in whitehouse["evidence"]

    blumenthal = determine_position("B001277", carbon_bills, cosponsorships, {})
    assert blumenthal["position"] == "supports"
    assert blumenthal["issue_stance"] == "supports"
    assert blumenthal["evidence_source"] in {"sponsorship", "cosponsorship"}
    assert "Clean Competition Act" in blumenthal["evidence"]
