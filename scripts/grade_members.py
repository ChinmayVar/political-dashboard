#!/usr/bin/env python3
"""
Tasks 1-2 — Grade all members using the scoring engine.

Idempotent: clears existing scores and re-grades from scratch.

Usage:
    python3 scripts/grade_members.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime
from pathlib import Path
from collections import defaultdict, Counter

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models.database import (
    engine,
    Member,
    MemberScore,
    PolicyScore,
    DisqualifierCheck,
    Policy,
    Disqualifier,
)
from backend.grader.engine import (
    load_bill_mapping,
    load_disqualifier_mapping,
    load_cosponsorships,
    missing_cosponsorship_bill_ids,
    score_member,
)
from backend.grader.utils import GRADE_ORDER

BILL_MAPPING_PATH = "data/bill_mapping.json"
DISQ_MAPPING_PATH = "data/disqualifier_mapping.json"
COSPONSORSHIPS_PATH = "data/cosponsorships.json"
REPORT_PATH = Path("data/grading_report.txt")


def build_voting_records(session: Session) -> dict:
    """Build member_id -> {bill_id -> vote_position} from the DB."""
    from backend.models.database import VotingRecord

    records = session.execute(select(VotingRecord)).scalars().all()
    result: dict = defaultdict(dict)
    for r in records:
        result[r.member_id][r.bill_id] = r.vote_position
    return dict(result)


def build_policies_dict(session: Session) -> dict:
    """Build policy_id -> {name, plus_score, minus_score} from the DB."""
    policies = session.execute(select(Policy)).scalars().all()
    return {
        p.id: {
            "name": p.name,
            "plus_score": p.plus_score,
            "minus_score": p.minus_score,
        }
        for p in policies
    }


def main():
    # ------------------------------------------------------------------
    # 1. Load data
    # ------------------------------------------------------------------
    print("Loading data files...")

    if not Path(DISQ_MAPPING_PATH).exists():
        print(f"ERROR: {DISQ_MAPPING_PATH} not found.")
        print("Run: python3 scripts/build_disqualifier_mapping.py first.")
        sys.exit(1)

    bill_mapping = load_bill_mapping(BILL_MAPPING_PATH)
    disq_mapping = load_disqualifier_mapping(DISQ_MAPPING_PATH)
    cosponsorships = load_cosponsorships(COSPONSORSHIPS_PATH)
    missing_bill_ids = missing_cosponsorship_bill_ids(bill_mapping, cosponsorships)
    if missing_bill_ids:
        print("ERROR: data/cosponsorships.json is missing mapped bills:")
        for bill_id in missing_bill_ids:
            print(f"  - {bill_id}")
        print("Run: python3 scripts/fetch_cosponsorships.py")
        sys.exit(1)

    print(f"  Bill mapping:         {len(bill_mapping)} economic policies")
    print(f"  Disqualifier mapping: {len(disq_mapping)} disqualifiers")
    print(f"  Cosponsorships:       {len(cosponsorships)} bills")

    with Session(engine) as session:
        # ------------------------------------------------------------------
        # 2. Load DB state
        # ------------------------------------------------------------------
        members = session.execute(select(Member)).scalars().all()
        voting_records = build_voting_records(session)
        policies_dict = build_policies_dict(session)
        disqualifiers = {
            d.id: d for d in session.execute(select(Disqualifier)).scalars().all()
        }

        print(f"\nLoaded {len(members)} members, {len(policies_dict)} policies, "
              f"{len(disqualifiers)} disqualifiers from DB")
        print(f"Voting records: {sum(len(v) for v in voting_records.values())} entries "
              f"across {len(voting_records)} members")

        # ------------------------------------------------------------------
        # 3. Clear existing scores (idempotent)
        # ------------------------------------------------------------------
        print("\nClearing existing scores...")
        session.execute(delete(DisqualifierCheck))
        session.execute(delete(PolicyScore))
        session.execute(delete(MemberScore))
        session.commit()
        print("  Done.")

        # ------------------------------------------------------------------
        # 4. Grade each member
        # ------------------------------------------------------------------
        print(f"\nGrading {len(members)} members...")
        graded_at = datetime.utcnow()

        all_results = []  # for report
        batch_member_scores = []
        batch_policy_scores = []
        batch_disq_checks = []

        for i, member in enumerate(members, 1):
            result = score_member(
                member_id=member.id,
                bill_mapping=bill_mapping,
                disq_mapping=disq_mapping,
                cosponsorships=cosponsorships,
                voting_records=voting_records,
                policies_db=policies_dict,
            )

            all_results.append((member, result))

            # MemberScore row
            batch_member_scores.append(MemberScore(
                member_id=member.id,
                economic_score=result["economic_score"],
                grade=result["grade"],
                disqualified=result["disqualified"],
                disqualifier_reasons=result["disqualifier_reasons"],
                overall_confidence=result["overall_confidence"],
                low_confidence_policies=result["low_confidence_policies"],
                stated_voted_conflicts=result["stated_voted_conflicts"],
                graded_at=graded_at,
            ))

            # PolicyScore rows (one per policy)
            for ps in result["policy_scores"]:
                batch_policy_scores.append(PolicyScore(
                    member_id=member.id,
                    policy_id=ps["policy_id"],
                    score=ps["score"],
                    position=ps["position"],
                    issue_stance=ps.get("issue_stance", "insufficient evidence"),
                    proposal_stance=ps.get("proposal_stance", "insufficient evidence"),
                    evidence=ps["evidence"] or None,
                    sources=ps["sources"],
                    confidence=ps["confidence"],
                    evidence_source=ps.get("evidence_source", "no_evidence"),
                    source_url=ps.get("source_url") or None,
                    source_date=ps.get("source_date") or None,
                    stance_label=ps.get("stance_label", "insufficient evidence"),
                    confidence_score=ps.get("confidence_score", 0.0),
                    rationale=ps.get("rationale"),
                    evidence_items=ps.get("evidence_items", []),
                    stance_details=ps.get("stance_details", {}),
                    contradiction_notes=ps.get("contradiction_notes", []),
                ))

            # DisqualifierCheck rows (one per disqualifier)
            for dc in result["disqualifier_checks"]:
                batch_disq_checks.append(DisqualifierCheck(
                    member_id=member.id,
                    disqualifier_id=dc["disqualifier_id"],
                    passed=dc["passed"],
                    evidence=dc["evidence"] or None,
                    sources=dc["sources"],
                ))

            if i % 50 == 0:
                print(f"  Processed {i}/{len(members)}...")

        # ------------------------------------------------------------------
        # 5. Batch write to DB
        # ------------------------------------------------------------------
        print(f"\nWriting {len(batch_member_scores)} member scores...")
        session.add_all(batch_member_scores)
        session.flush()

        print(f"Writing {len(batch_policy_scores)} policy scores...")
        session.add_all(batch_policy_scores)

        print(f"Writing {len(batch_disq_checks)} disqualifier checks...")
        session.add_all(batch_disq_checks)

        session.commit()
        print("  All committed.")

        # Snapshot member data before session closes (avoid DetachedInstanceError)
        all_results_snapshot = [
            (
                {
                    "id": m.id,
                    "first_name": m.first_name,
                    "last_name": m.last_name,
                    "state": m.state,
                    "district": m.district,
                    "chamber": m.chamber,
                },
                r,
            )
            for m, r in all_results
        ]

    # ------------------------------------------------------------------
    # 6. Generate report
    # ------------------------------------------------------------------
    report = _build_report(all_results_snapshot, policies_dict)
    print("\n" + report)

    REPORT_PATH.write_text(report)
    print(f"\nReport saved to {REPORT_PATH}")


def _build_report(all_results: list, policies_dict: dict) -> str:
    lines = []
    total = len(all_results)

    # Disqualifier stats
    disq_pass = sum(1 for _, r in all_results if not r["disqualified"])
    disq_fail = total - disq_pass

    # Find most common failure
    failure_counter: Counter = Counter()
    for _, r in all_results:
        if r["disqualified"]:
            for reason in r["disqualifier_reasons"]:
                # Reason format: "Disqualifier name — evidence"
                check_name = reason.split(" — ")[0]
                failure_counter[check_name] += 1

    most_common_failure = failure_counter.most_common(1)
    most_common_str = (
        f"{most_common_failure[0][0]} ({most_common_failure[0][1]} members)"
        if most_common_failure
        else "none"
    )

    # Grade distribution among non-disqualified
    grade_counter: Counter = Counter()
    scores_non_disq = []
    scores_all = []

    for _, r in all_results:
        scores_all.append(r["economic_score"])
        if not r["disqualified"]:
            grade_counter[r["grade"]] += 1
            scores_non_disq.append(r["economic_score"])

    # Members with economic signals
    members_with_signals = sum(
        1 for _, r in all_results
        if any(ps["position"] != "no_evidence" for ps in r["policy_scores"])
    )
    members_all_zeros = sum(
        1 for _, r in all_results
        if all(ps["position"] == "no_evidence" for ps in r["policy_scores"])
    )

    avg_score = sum(scores_all) / len(scores_all) if scores_all else 0.0
    min_score = min(scores_all) if scores_all else 0
    max_score = max(scores_all) if scores_all else 0

    lines.append("=" * 56)
    lines.append("=== GRADING COMPLETE ===")
    lines.append(f"Total members graded: {total}")
    lines.append("")
    lines.append("Disqualifier results:")
    lines.append(f"  Passed all checks: {disq_pass}/{total}")
    lines.append(f"  Disqualified:      {disq_fail}/{total}")
    lines.append(f"  Most common failure: {most_common_str}")
    lines.append("")
    lines.append("Grade distribution (among non-disqualified):")
    for grade in GRADE_ORDER:
        count = grade_counter.get(grade, 0)
        lines.append(f"  {grade + ':':<4} {count} members")
    lines.append("")
    lines.append(f"Score range: {min_score} — {max_score}")
    lines.append(f"Average score: {avg_score:.1f}")
    lines.append(f"Members with economic signals: {members_with_signals}/{total}")
    lines.append(f"Members with zero economic evidence (all 0s): {members_all_zeros}/{total}")
    lines.append("")

    # Top 10 non-disqualified
    non_disq = [(m, r) for m, r in all_results if not r["disqualified"]]
    non_disq.sort(key=lambda x: x[1]["economic_score"], reverse=True)

    lines.append("Top 10 by score (non-disqualified):")
    for rank, (member, r) in enumerate(non_disq[:10], 1):
        district = f"-{member['district']}" if member.get("district") else ""
        lines.append(
            f"  {rank:>2}. {member['first_name']} {member['last_name']} "
            f"({member['state']}{district}) — "
            f"Score: {r['economic_score']}, Grade: {r['grade']}"
        )
    if not non_disq:
        lines.append("  (none)")
    lines.append("")

    # Top 10 disqualified
    disq_members = [(m, r) for m, r in all_results if r["disqualified"]]
    disq_members.sort(key=lambda x: x[1]["economic_score"], reverse=True)

    lines.append("Top 10 by score (disqualified — score shown but flagged):")
    for rank, (member, r) in enumerate(disq_members[:10], 1):
        district = f"-{member['district']}" if member.get("district") else ""
        # First disqualifier reason
        first_reason = r["disqualifier_reasons"][0] if r["disqualifier_reasons"] else "unknown"
        lines.append(
            f"  {rank:>2}. {member['first_name']} {member['last_name']} "
            f"({member['state']}{district}) — "
            f"Score: {r['economic_score']}, Grade: {r['grade']} \u274c ({first_reason})"
        )
    if not disq_members:
        lines.append("  (none)")
    lines.append("")
    lines.append("=" * 56)

    return "\n".join(lines)


if __name__ == "__main__":
    main()
