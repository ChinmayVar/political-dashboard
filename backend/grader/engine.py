"""
Scoring engine for the political dashboard grader.

Pure functions for loading data and scoring members — no DB access here.
"""
import json
from pathlib import Path
from typing import Optional

from backend.grader.stance import aggregate_evidence, make_evidence_item
from backend.grader.utils import score_to_grade


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------

def load_bill_mapping(path: str = "data/bill_mapping.json") -> dict:
    return json.loads(Path(path).read_text())


def load_disqualifier_mapping(path: str = "data/disqualifier_mapping.json") -> dict:
    return json.loads(Path(path).read_text())


def load_cosponsorships(path: str = "data/cosponsorships.json") -> dict:
    return json.loads(Path(path).read_text())


def missing_cosponsorship_bill_ids(bill_mapping: dict, cosponsorships: dict) -> list[str]:
    """Return mapped bill IDs that are missing from the cosponsorship dataset."""
    missing: set[str] = set()
    for policy_data in bill_mapping.values():
        for bill in policy_data.get("bills", []):
            bill_id = bill.get("bill_id")
            if bill_id and bill_id not in cosponsorships:
                missing.add(bill_id)
    return sorted(missing)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _format_bill_ref(bill: dict) -> str:
    """Return a human-readable bill reference, e.g. 'HR 2307'."""
    btype = bill.get("type", "").upper()
    number = bill.get("number", "")
    if btype and number:
        return f"{btype} {number}"
    return bill.get("bill_id", "?")


def _member_on_bill(member_id: str, bill_id: str, cosponsorships: dict) -> Optional[str]:
    """
    Return 'sponsor', 'cosponsor', or None if the member has no signal on the bill.
    """
    bill_data = cosponsorships.get(bill_id, {})
    if bill_data.get("sponsor") == member_id:
        return "sponsor"
    if member_id in bill_data.get("cosponsors", []):
        return "cosponsor"
    return None


# ---------------------------------------------------------------------------
# Disqualifier check
# ---------------------------------------------------------------------------

def check_disqualifier(
    member_id: str,
    disq_id: int,
    disq_data: dict,
    cosponsorships: dict,
    voting_records: dict,  # member_id -> {bill_id -> vote_position}
) -> tuple:
    """
    Returns (passed: bool, evidence: str, sources: list).

    Pass/fail logic:
      - Disq 1 (Party): auto-pass — already filtered to Democrats.
      - Disq 2-6: fail beats pass.
        * ANY oppose signal → FAILS
        * ANY support signal → PASSES
        * No evidence → FAILS (strict gate)
    """
    if disq_id == 1:
        return True, "Democrat", []

    bills = disq_data.get("bills", [])
    member_votes = voting_records.get(member_id, {})

    pass_signals = []   # (evidence, sources)
    fail_signals = []

    for bill in bills:
        bill_id = bill["bill_id"]
        signal = bill["signal"]
        title = bill.get("title", bill_id)
        bill_ref = _format_bill_ref(bill)

        # 1. Voting record (beats cosponsorship)
        vote = member_votes.get(bill_id)
        if vote and vote.lower() in ("yes", "no"):
            vote_lower = vote.lower()
            if signal == "support" and vote_lower == "yes":
                pass_signals.append((f"Voted Yes on {bill_ref} ({title})", []))
            elif signal == "support" and vote_lower == "no":
                fail_signals.append((f"Voted No on {bill_ref} ({title})", []))
            elif signal == "oppose" and vote_lower == "yes":
                fail_signals.append((f"Voted Yes on opposing bill {bill_ref} ({title})", []))
            elif signal == "oppose" and vote_lower == "no":
                pass_signals.append((f"Voted No on opposing bill {bill_ref} ({title})", []))
            continue  # vote found — skip cosponsor check for this bill

        # 2. Cosponsorship
        role = _member_on_bill(member_id, bill_id, cosponsorships)
        if role is not None:
            prefix = "Sponsored" if role == "sponsor" else "Cosponsored"
            if signal == "support":
                pass_signals.append((f"{prefix} {bill_ref} ({title})", []))
            else:
                fail_signals.append((f"{prefix} opposing bill {bill_ref} ({title})", []))

    # Fail beats pass
    if fail_signals:
        return False, fail_signals[0][0], fail_signals[0][1]
    if pass_signals:
        return True, pass_signals[0][0], pass_signals[0][1]

    return False, "No cosponsorship or voting evidence found — manual review required", []


# ---------------------------------------------------------------------------
# Economic policy scoring
# ---------------------------------------------------------------------------

def determine_position(
    member_id: str,
    bills: list,
    cosponsorships: dict,
    voting_records: dict,  # member_id -> {bill_id -> vote_position}
) -> tuple:
    """
    Determine member's position on a policy.
    Returns a normalized stance payload.
    """
    member_votes = voting_records.get(member_id, {})
    evidence_items = []

    for bill in bills:
        bill_id = bill["bill_id"]
        signal = bill["signal"]
        title = bill.get("title", bill_id)
        bill_ref = _format_bill_ref(bill)

        # 1. Voting record (priority 0, always high confidence)
        vote = member_votes.get(bill_id)
        if vote and vote.lower() in ("yes", "no"):
            vote_lower = vote.lower()
            if signal == "support" and vote_lower == "yes":
                evidence_items.append(make_evidence_item(
                    direction="support",
                    summary=f"Voted Yes on {bill_ref} ({title})",
                    evidence_type="bill_vote",
                    evidence_source="bill_vote",
                    proposal_name=bill_ref,
                ))
            elif signal == "support" and vote_lower == "no":
                evidence_items.append(make_evidence_item(
                    direction="oppose",
                    summary=f"Voted No on {bill_ref} ({title})",
                    evidence_type="bill_vote",
                    evidence_source="bill_vote",
                    scope="proposal",
                    proposal_name=bill_ref,
                ))
            elif signal == "oppose" and vote_lower == "yes":
                evidence_items.append(make_evidence_item(
                    direction="oppose",
                    summary=f"Voted Yes on opposing bill {bill_ref} ({title})",
                    evidence_type="bill_vote",
                    evidence_source="bill_vote",
                    scope="proposal",
                    proposal_name=bill_ref,
                ))
            elif signal == "oppose" and vote_lower == "no":
                evidence_items.append(make_evidence_item(
                    direction="support",
                    summary=f"Voted No on opposing bill {bill_ref} ({title})",
                    evidence_type="bill_vote",
                    evidence_source="bill_vote",
                    proposal_name=bill_ref,
                ))
            continue  # vote found — skip cosponsor check for this bill

        # 2. Cosponsorship
        role = _member_on_bill(member_id, bill_id, cosponsorships)
        if role is not None:
            summary = f"{'Sponsored' if role == 'sponsor' else 'Cosponsored'} {bill_ref} ({title})"
            evidence_items.append(make_evidence_item(
                direction="support" if signal == "support" else "oppose",
                summary=summary if signal == "support" else f"{summary} as opposing legislation",
                evidence_type="cosponsorship",
                evidence_source="sponsorship" if role == "sponsor" else "cosponsorship",
                scope="issue" if signal == "support" else "proposal",
                proposal_name=bill_ref,
            ))

    if not evidence_items:
        return {
            "position": "no_evidence",
            "stance_label": "insufficient evidence",
            "issue_stance": "insufficient_evidence",
            "proposal_stance": "insufficient_evidence",
            "score": 0,
            "evidence": "",
            "sources": [],
            "confidence": "low",
            "confidence_score": 0.0,
            "contradiction_notes": [],
            "evidence_source": "no_evidence",
            "source_url": None,
            "source_date": None,
            "evidence_items": [],
            "rationale": "No legislative evidence found.",
            "stance_details": {
                "issue_stance": "insufficient_evidence",
                "proposal_stance": "insufficient_evidence",
                "confidence": "low",
                "support_weight": 0.0,
                "oppose_weight": 0.0,
                "has_contradiction": False,
                "summary": ["No legislative evidence found."],
                "dominant_evidence_summary": None,
            },
        }

    aggregated = aggregate_evidence(
        evidence_items=evidence_items,
        plus_score=1,
        minus_score=-1,
    )
    aggregated["stance_label"] = aggregated["position"].replace("_", " ")
    aggregated["confidence_score"] = aggregated["stance_details"]["support_weight"] - aggregated["stance_details"]["oppose_weight"]
    aggregated["contradiction_notes"] = (
        ["Conflicting evidence exists across proposals or sources."]
        if aggregated["stance_details"]["has_contradiction"]
        else []
    )
    aggregated["rationale"] = " ".join(aggregated["stance_details"]["summary"])
    return aggregated


# ---------------------------------------------------------------------------
# Member scoring orchestration
# ---------------------------------------------------------------------------

def score_member(
    member_id: str,
    bill_mapping: dict,
    disq_mapping: dict,
    cosponsorships: dict,
    voting_records: dict,      # member_id -> {bill_id -> vote_position}
    policies_db: dict,         # policy_id (int) -> {plus_score, minus_score, name}
) -> dict:
    """
    Score a single member. Returns a dict with all grading data.
    """
    # --- Step A: Disqualifier checks ---
    disqualifier_results = []
    failed_checks = []

    for disq_id_str, disq_data in sorted(disq_mapping.items(), key=lambda x: int(x[0])):
        disq_id = int(disq_id_str)
        passed, evidence, sources = check_disqualifier(
            member_id, disq_id, disq_data, cosponsorships, voting_records
        )
        disqualifier_results.append({
            "disqualifier_id": disq_id,
            "passed": passed,
            "evidence": evidence,
            "sources": sources,
        })
        if not passed:
            failed_checks.append(disq_data.get("disqualifier", f"Disqualifier {disq_id}") + f" — {evidence}")

    disqualified = len(failed_checks) > 0

    # --- Step B: Economic policy scoring ---
    policy_results = []
    total_stated_voted_conflicts = []

    for policy_id_str, policy_data in sorted(bill_mapping.items(), key=lambda x: int(x[0])):
        policy_id = int(policy_id_str)
        policy_info = policies_db.get(policy_id, {})
        plus_score = policy_info.get("plus_score", 0)
        minus_score = policy_info.get("minus_score", 0)
        policy_name = policy_info.get("name", policy_data.get("policy", ""))

        bills = policy_data.get("bills", [])
        stance = determine_position(
            member_id, bills, cosponsorships, voting_records
        )
        stance = aggregate_evidence(
            evidence_items=stance.get("raw_evidence_items", stance["evidence_items"]),
            plus_score=plus_score,
            minus_score=minus_score,
        )
        stance["stance_label"] = stance["position"].replace("_", " ")
        stance["confidence_score"] = stance["stance_details"]["support_weight"] - stance["stance_details"]["oppose_weight"]
        stance["contradiction_notes"] = (
            ["Conflicting evidence exists across proposals or sources."]
            if stance["stance_details"]["has_contradiction"]
            else []
        )
        stance["rationale"] = " ".join(stance["stance_details"]["summary"])

        if stance["contradiction_notes"]:
            for c in stance["contradiction_notes"]:
                total_stated_voted_conflicts.append(f"Policy {policy_id} ({policy_name}): {c}")

        policy_results.append({
            "policy_id": policy_id,
            "score": stance["score"],
            "position": stance["position"],
            "issue_stance": stance["issue_stance"],
            "proposal_stance": stance["proposal_stance"],
            "stance_label": stance["stance_label"],
            "evidence": stance["evidence"],
            "sources": stance["sources"],
            "confidence": stance["confidence"],
            "confidence_score": stance["confidence_score"],
            "evidence_source": stance["evidence_source"],
            "source_url": stance["source_url"],
            "source_date": stance["source_date"],
            "evidence_items": stance["evidence_items"],
            "stance_details": {
                "issue_stance": stance["issue_stance"],
                "proposal_stance": stance["proposal_stance"],
                "confidence": stance["confidence"],
                "support_weight": stance["stance_details"]["support_weight"],
                "oppose_weight": stance["stance_details"]["oppose_weight"],
                "has_contradiction": stance["stance_details"]["has_contradiction"],
                "summary": stance["stance_details"]["summary"],
                "dominant_evidence_summary": stance["stance_details"]["dominant_evidence_summary"],
            },
            "contradiction_notes": stance["contradiction_notes"],
        })

    # --- Step C: Aggregate score ---
    economic_score = sum(r["score"] for r in policy_results)
    grade = score_to_grade(economic_score)

    # Overall confidence
    high_conf = sum(1 for r in policy_results if r["confidence"] == "high")
    med_conf = sum(1 for r in policy_results if r["confidence"] in ("high", "medium"))
    if high_conf > 10:
        overall_confidence = "high"
    elif med_conf > 5:
        overall_confidence = "medium"
    else:
        overall_confidence = "low"

    # Low-confidence policies with non-zero scores
    low_confidence_policies = [
        policies_db.get(r["policy_id"], {}).get("name", f"Policy {r['policy_id']}")
        for r in policy_results
        if r["confidence"] == "low" and r["position"] not in ("no_evidence", "mixed")
    ]

    return {
        "economic_score": economic_score,
        "grade": grade,
        "disqualified": disqualified,
        "disqualifier_reasons": failed_checks,
        "overall_confidence": overall_confidence,
        "low_confidence_policies": low_confidence_policies,
        "stated_voted_conflicts": total_stated_voted_conflicts,
        "disqualifier_checks": disqualifier_results,
        "policy_scores": policy_results,
    }
