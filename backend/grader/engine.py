"""
Scoring engine for the political dashboard grader.

Pure functions for loading data and scoring members — no DB access here.
"""
import json
from pathlib import Path
from typing import Optional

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
    Returns (position, evidence, sources, confidence, conflicts).

    Priority: vote (0) > primary cosponsor (1) > secondary cosponsor (2).
    Conflict resolution: lower priority number wins; support breaks ties.
    """
    member_votes = voting_records.get(member_id, {})

    # Signals: (priority, direction, evidence, confidence)
    # priority: 0=vote, 1=primary cosponsor, 2=secondary cosponsor
    support_signals = []
    oppose_signals = []

    for bill in bills:
        bill_id = bill["bill_id"]
        signal = bill["signal"]
        weight = bill["weight"]
        title = bill.get("title", bill_id)
        bill_ref = _format_bill_ref(bill)

        conf_for_weight = "high" if weight == "primary" else "medium"
        cosponsor_priority = 1 if weight == "primary" else 2

        # 1. Voting record (priority 0, always high confidence)
        vote = member_votes.get(bill_id)
        if vote and vote.lower() in ("yes", "no"):
            vote_lower = vote.lower()
            if signal == "support" and vote_lower == "yes":
                support_signals.append((0, f"Voted Yes on {bill_ref} ({title})", "high"))
            elif signal == "support" and vote_lower == "no":
                oppose_signals.append((0, f"Voted No on {bill_ref} ({title})", "high"))
            elif signal == "oppose" and vote_lower == "yes":
                oppose_signals.append((0, f"Voted Yes on opposing bill {bill_ref} ({title})", "high"))
            elif signal == "oppose" and vote_lower == "no":
                support_signals.append((0, f"Voted No on opposing bill {bill_ref} ({title})", "high"))
            continue  # vote found — skip cosponsor check for this bill

        # 2. Cosponsorship
        role = _member_on_bill(member_id, bill_id, cosponsorships)
        if role is not None:
            prefix = "Sponsored" if role == "sponsor" else "Cosponsored"
            evidence_str = f"{prefix} {bill_ref} ({title})"
            if signal == "support":
                support_signals.append((cosponsor_priority, evidence_str, conf_for_weight))
            else:
                oppose_signals.append((cosponsor_priority, evidence_str, conf_for_weight))

    if not support_signals and not oppose_signals:
        return "no_evidence", "", [], "low", []

    conflicts = []
    if support_signals and oppose_signals:
        conflicts.append("Conflicting support and oppose signals for this policy")

    # Pick best signal per direction (lowest priority number wins)
    best_support = min(support_signals, key=lambda x: x[0]) if support_signals else None
    best_oppose = min(oppose_signals, key=lambda x: x[0]) if oppose_signals else None

    if best_support and best_oppose:
        # Lower priority number = stronger signal
        if best_support[0] < best_oppose[0]:
            position, best = "supports", best_support
        elif best_oppose[0] < best_support[0]:
            position, best = "opposes", best_oppose
        else:
            # Tie: support wins (benefit of the doubt)
            position, best = "supports", best_support
    elif best_support:
        position, best = "supports", best_support
    else:
        position, best = "opposes", best_oppose

    return position, best[1], [], best[2], conflicts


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
        position, evidence, sources, confidence, conflicts = determine_position(
            member_id, bills, cosponsorships, voting_records
        )

        if position == "supports":
            score = plus_score
        elif position == "opposes":
            score = minus_score
        else:
            score = 0

        if conflicts:
            for c in conflicts:
                total_stated_voted_conflicts.append(f"Policy {policy_id} ({policy_name}): {c}")

        policy_results.append({
            "policy_id": policy_id,
            "score": score,
            "position": position,
            "evidence": evidence,
            "sources": sources,
            "confidence": confidence,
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
        if r["confidence"] == "low" and r["score"] != 0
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
