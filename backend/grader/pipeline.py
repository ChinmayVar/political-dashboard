#!/usr/bin/env python3
"""
Full grading pipeline with optional web search enrichment pass.

Usage:
    # Normal grading (ProPublica/GovTrack only, no enrichment):
    python3 -m backend.grader.pipeline

    # Grade + enrich all zero-scored policies via web search:
    python3 -m backend.grader.pipeline --enrichment

    # Show what searches would run without calling the API:
    python3 -m backend.grader.pipeline --enrichment --dry-run

    # Enrich a specific member only:
    python3 -m backend.grader.pipeline --enrichment --member-id K000388

This script is additive. It does NOT modify the ProPublica/GovTrack pull logic
in engine.py or grade_members.py — it runs after those produce initial scores.

Auto-disqualifier gate is off-limits. Enrichment only touches economic policy
entries where score == 0 and position == "no_evidence".
"""

import argparse
import os
import sys
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.database import (
    engine,
    Member,
    MemberScore,
    PolicyScore,
    DisqualifierCheck,
    Policy,
    Disqualifier,
    VotingRecord,
)
from backend.grader.engine import (
    load_bill_mapping,
    load_disqualifier_mapping,
    load_cosponsorships,
    missing_cosponsorship_bill_ids,
    score_member,
)
from backend.grader.utils import score_to_grade

BILL_MAPPING_PATH = "data/bill_mapping.json"
DISQ_MAPPING_PATH = "data/disqualifier_mapping.json"
COSPONSORSHIPS_PATH = "data/cosponsorships.json"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_voting_records(session: Session) -> dict:
    records = session.execute(select(VotingRecord)).scalars().all()
    result: dict = defaultdict(dict)
    for r in records:
        result[r.member_id][r.bill_id] = r.vote_position
    return dict(result)


def _build_policies_dict(session: Session) -> dict:
    policies = session.execute(select(Policy)).scalars().all()
    return {
        p.id: {"name": p.name, "plus_score": p.plus_score, "minus_score": p.minus_score}
        for p in policies
    }


def _infer_evidence_source(position: str, evidence: str) -> str:
    """Tag existing bill-based scores with the appropriate evidence_source."""
    if position in {"no_evidence", "insufficient_evidence"} or not evidence:
        return "no_evidence"
    ev = (evidence or "").lower()
    if ev.startswith("voted"):
        return "bill_vote"
    if ev.startswith("sponsored") or ev.startswith("cosponsored"):
        return "cosponsorship"
    return "floor_statement"


def _policy_score_kwargs(ps: dict) -> dict:
    """Build PolicyScore constructor kwargs, gracefully handling missing columns."""
    kwargs = dict(
        member_id=ps["member_id"],
        policy_id=ps["policy_id"],
        score=ps["score"],
        position=ps["position"],
        issue_stance=ps.get("issue_stance", "insufficient_evidence"),
        proposal_stance=ps.get("proposal_stance", ps.get("issue_stance", "insufficient_evidence")),
        evidence=ps.get("evidence") or None,
        sources=ps.get("sources", []),
        confidence=ps.get("confidence", "low"),
        evidence_items=ps.get("evidence_items", []),
        stance_details=ps.get("stance_details", {}),
        stance_label=ps.get("stance_label", "insufficient evidence"),
        confidence_score=ps.get("confidence_score", 0.0),
        rationale=ps.get("rationale"),
        contradiction_notes=ps.get("contradiction_notes", []),
    )
    # New columns — only include if the model supports them (after migration)
    try:
        from sqlalchemy import inspect as sa_inspect
        cols = {c.key for c in sa_inspect(PolicyScore).mapper.column_attrs}
        if "evidence_source" in cols:
            kwargs["evidence_source"] = ps.get("evidence_source", "no_evidence")
        if "source_url" in cols:
            kwargs["source_url"] = ps.get("source_url") or None
        if "source_date" in cols:
            kwargs["source_date"] = ps.get("source_date") or None
        if "issue_stance" not in cols:
            kwargs.pop("issue_stance", None)
        if "proposal_stance" not in cols:
            kwargs.pop("proposal_stance", None)
        if "evidence_items" not in cols:
            kwargs.pop("evidence_items", None)
        if "stance_details" not in cols:
            kwargs.pop("stance_details", None)
        if "stance_label" not in cols:
            kwargs.pop("stance_label", None)
        if "confidence_score" not in cols:
            kwargs.pop("confidence_score", None)
        if "rationale" not in cols:
            kwargs.pop("rationale", None)
        if "contradiction_notes" not in cols:
            kwargs.pop("contradiction_notes", None)
    except Exception:
        pass
    return kwargs


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_pipeline(
    enrichment: bool = False,
    dry_run: bool = False,
    member_id_filter: Optional[str] = None,
) -> None:
    print("=" * 60)
    print("Political Dashboard — Grading Pipeline")
    if enrichment and dry_run:
        print("Mode: DRY RUN (enrichment pass — no API calls)")
    elif enrichment:
        print("Mode: Full grade + web search enrichment")
    else:
        print("Mode: ProPublica/GovTrack only (no enrichment)")
    print("=" * 60)

    # ------------------------------------------------------------------
    # 1. Load data files
    # ------------------------------------------------------------------
    print("\nLoading data files...")
    for path in [DISQ_MAPPING_PATH, BILL_MAPPING_PATH, COSPONSORSHIPS_PATH]:
        if not Path(path).exists():
            print(f"ERROR: {path} not found.")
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

    # ------------------------------------------------------------------
    # 2. Load Anthropic client if enrichment is requested
    # ------------------------------------------------------------------
    anthropic_client = None
    if enrichment and not dry_run:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if api_key:
            import anthropic as _anthropic
            anthropic_client = _anthropic.Anthropic(api_key=api_key)
            print("  Anthropic client:     initialized")
        else:
            print("  Anthropic client:     unavailable (canonical issue sources only)")

    with Session(engine) as session:
        # ------------------------------------------------------------------
        # 3. Load DB state
        # ------------------------------------------------------------------
        members_query = select(Member)
        if member_id_filter:
            members_query = members_query.where(Member.id == member_id_filter)
        members = session.execute(members_query).scalars().all()

        voting_records = _build_voting_records(session)
        policies_dict = _build_policies_dict(session)

        print(f"\nLoaded {len(members)} member(s) for grading")

        if not members:
            print("No members found. Exiting.")
            return

        # ------------------------------------------------------------------
        # 4. Step 1 — ProPublica/GovTrack scoring pass
        # ------------------------------------------------------------------
        print(f"\nStep 1: Scoring {len(members)} member(s) via bill/vote data...")
        graded_at = datetime.utcnow()

        all_scored: list[tuple[dict, dict]] = []  # (member_snapshot, result)

        for member in members:
            result = score_member(
                member_id=member.id,
                bill_mapping=bill_mapping,
                disq_mapping=disq_mapping,
                cosponsorships=cosponsorships,
                voting_records=voting_records,
                policies_db=policies_dict,
            )
            # Tag evidence_source for each policy score
            for ps in result["policy_scores"]:
                ps["member_id"] = member.id
                ps["evidence_source"] = _infer_evidence_source(
                    ps.get("position", "no_evidence"),
                    ps.get("evidence", "") or "",
                )
                ps.setdefault("source_url", "")
                ps.setdefault("source_date", "")

            all_scored.append((
                {
                    "id": member.id,
                    "first_name": member.first_name,
                    "last_name": member.last_name,
                    "state": member.state,
                    "district": member.district,
                    "chamber": member.chamber,
                },
                result,
            ))

        print(f"  Done. {len(all_scored)} member(s) scored.")

        # ------------------------------------------------------------------
        # 5. Step 2 — Web search enrichment pass (if --enrichment)
        # ------------------------------------------------------------------
        if enrichment:
            from backend.grader.web_search_enricher import enrich_member
            from datetime import date

            print(f"\nStep 2: Web search enrichment pass...")
            total_policies_searched = 0
            total_input_tokens = 0
            total_output_tokens = 0

            for member_snap, result in all_scored:
                full_name = f"{member_snap['first_name']} {member_snap['last_name']}"
                zero_count = sum(
                    1 for ps in result["policy_scores"]
                    if ps.get("score", 0) == 0 and ps.get("position", "no_evidence") == "no_evidence"
                )
                if zero_count == 0:
                    continue

                print(f"  {full_name} ({member_snap['state']}): {zero_count} policies to search")

                if not dry_run:
                    # Log estimated token usage before running
                    est_tokens = zero_count * 800  # rough estimate: ~800 input tokens per policy
                    print(f"    Estimated input tokens: ~{est_tokens:,}")

                enriched_scores, token_summary = enrich_member(
                    member_id=member_snap["id"],
                    member_name=full_name,
                    state=member_snap["state"],
                    policy_scores=result["policy_scores"],
                    member_website=member.website,
                    dry_run=dry_run,
                    client=anthropic_client,
                    today=date.today(),
                )
                result["policy_scores"] = enriched_scores

                total_policies_searched += token_summary["policies_searched"]
                total_input_tokens += token_summary["total_input"]
                total_output_tokens += token_summary["total_output"]

                # Recalculate member's total economic score after enrichment
                result["economic_score"] = sum(ps["score"] for ps in enriched_scores)
                result["grade"] = score_to_grade(result["economic_score"])

            if not dry_run:
                print(f"\n  Enrichment summary:")
                print(f"    Policies searched:    {total_policies_searched}")
                print(f"    Total input tokens:   {total_input_tokens:,}")
                print(f"    Total output tokens:  {total_output_tokens:,}")
            else:
                print(f"\n  [DRY RUN] {total_policies_searched} searches would be run.")
                print("  Exiting without DB writes.")
                return

        elif not enrichment:
            print("\nStep 2: Skipped (run with --enrichment to enable web search pass)")

        # ------------------------------------------------------------------
        # 6. Step 3 — Merge enriched scores into DB
        # ------------------------------------------------------------------
        print("\nStep 3: Writing results to DB...")

        # Clear only the records we're updating (not a full table wipe)
        from sqlalchemy import delete as sa_delete

        member_ids = [snap["id"] for snap, _ in all_scored]
        session.execute(
            sa_delete(PolicyScore).where(PolicyScore.member_id.in_(member_ids))
        )
        session.execute(
            sa_delete(DisqualifierCheck).where(DisqualifierCheck.member_id.in_(member_ids))
        )
        session.execute(
            sa_delete(MemberScore).where(MemberScore.member_id.in_(member_ids))
        )
        session.flush()

        batch_member_scores = []
        batch_policy_scores = []
        batch_disq_checks = []

        for member_snap, result in all_scored:
            batch_member_scores.append(MemberScore(
                member_id=member_snap["id"],
                economic_score=result["economic_score"],
                grade=result["grade"],
                disqualified=result["disqualified"],
                disqualifier_reasons=result["disqualifier_reasons"],
                overall_confidence=result["overall_confidence"],
                low_confidence_policies=result["low_confidence_policies"],
                stated_voted_conflicts=result["stated_voted_conflicts"],
                graded_at=graded_at,
            ))

            for ps in result["policy_scores"]:
                batch_policy_scores.append(PolicyScore(
                    **_policy_score_kwargs(ps)
                ))

            for dc in result["disqualifier_checks"]:
                batch_disq_checks.append(DisqualifierCheck(
                    member_id=member_snap["id"],
                    disqualifier_id=dc["disqualifier_id"],
                    passed=dc["passed"],
                    evidence=dc["evidence"] or None,
                    sources=dc["sources"],
                ))

        session.add_all(batch_member_scores)
        session.flush()
        session.add_all(batch_policy_scores)
        session.add_all(batch_disq_checks)
        session.commit()

        print(f"  Wrote {len(batch_member_scores)} member scores")
        print(f"  Wrote {len(batch_policy_scores)} policy scores")
        print(f"  Wrote {len(batch_disq_checks)} disqualifier checks")

        # ------------------------------------------------------------------
        # 7. Quick summary
        # ------------------------------------------------------------------
        print("\n" + "=" * 60)
        total = len(all_scored)
        disq_count = sum(1 for _, r in all_scored if r["disqualified"])
        enrichment_fills = sum(
            1 for _, r in all_scored
            for ps in r["policy_scores"]
            if ps.get("evidence_source") in {"web_search", "news_report", "official_statement", "issue_organization"}
        )
        grade_counter: Counter = Counter(
            r["grade"] for _, r in all_scored if not r["disqualified"]
        )
        print(f"Graded: {total} member(s)")
        print(f"Disqualified: {disq_count}/{total}")
        if enrichment:
            print(f"Enrichment fills: {enrichment_fills} policy entries updated")
        print("Grade distribution (non-disqualified):")
        from backend.grader.utils import GRADE_ORDER
        for grade in GRADE_ORDER:
            if grade in grade_counter:
                print(f"  {grade}: {grade_counter[grade]}")
        print("=" * 60)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Political dashboard grading pipeline with optional web search enrichment"
    )
    parser.add_argument(
        "--enrichment",
        action="store_true",
        help="Run web search enrichment pass after ProPublica/GovTrack scoring",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what web searches would run without calling the API (requires --enrichment)",
    )
    parser.add_argument(
        "--member-id",
        metavar="ID",
        default=None,
        help="Run pipeline for a single member ID only",
    )
    args = parser.parse_args()

    if args.dry_run and not args.enrichment:
        print("Note: --dry-run has no effect without --enrichment")

    run_pipeline(
        enrichment=args.enrichment,
        dry_run=args.dry_run,
        member_id_filter=args.member_id,
    )


if __name__ == "__main__":
    main()
