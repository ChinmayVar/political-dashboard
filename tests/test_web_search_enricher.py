"""
End-to-end and unit tests for web_search_enricher.py

Run:
    python3 -m pytest tests/test_web_search_enricher.py -v
    # or without pytest:
    python3 tests/test_web_search_enricher.py
"""

import sys
import os
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.grader.web_search_enricher import (
    _enforce_sufficiency,
    _parse_grader_response,
    _no_evidence_stub,
    _infer_evidence_source,
    _build_search_query,
    enrich_member,
    POLICY_PLUS_SCORES,
    POLICY_MINUS_SCORES,
    POLICY_NAMES,
)

TODAY = date(2026, 3, 29)
RECENT_DATE = "2025-06-01"   # < 2 years → multiplier 2.0
OLD_DATE = "2018-01-01"      # > 6 years → multiplier 0.5
MID_DATE = "2023-01-01"      # 3 years → multiplier 1.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_stub(classification: str, score: int = 0, confidence: str = "medium",
              source_date: str = "") -> dict:
    return {
        "policyId": 1,
        "policy": POLICY_NAMES[1],
        "classification": classification,
        "score": score,
        "confidence": confidence,
        "evidence": "test evidence",
        "sourceUrl": "https://example.com",
        "sourceDate": source_date,
        "recencyMultiplier": 1.0,
    }


# ---------------------------------------------------------------------------
# Test: sufficiency enforcement
# ---------------------------------------------------------------------------

def test_ambiguous_always_zero():
    result = _enforce_sufficiency(
        make_stub("ambiguous", score=8),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] == 0, "ambiguous must always produce score=0"


def test_no_evidence_always_zero():
    result = _enforce_sufficiency(
        make_stub("no_evidence", score=8),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] == 0, "no_evidence must always produce score=0"


def test_clear_support_positive_score():
    result = _enforce_sufficiency(
        make_stub("clear_support", score=0),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] > 0, "clear_support must produce a positive score"


def test_clear_opposition_negative_score():
    result = _enforce_sufficiency(
        make_stub("clear_opposition", score=0),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] < 0, "clear_opposition must produce a negative score"


def test_clear_support_never_negative():
    # Even if model returns a negative score for clear_support, enforce >= 0
    result = _enforce_sufficiency(
        make_stub("clear_support", score=-99),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] >= 0, "clear_support score must never be negative"


def test_clear_opposition_never_positive():
    # Even if model returns a positive score for clear_opposition, enforce <= 0
    result = _enforce_sufficiency(
        make_stub("clear_opposition", score=99),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] <= 0, "clear_opposition score must never be positive"


def test_confidence_never_high():
    result = _enforce_sufficiency(
        make_stub("clear_support", confidence="high"),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["confidence"] != "high", "web search confidence must never be 'high'"


def test_unknown_classification_treated_as_no_evidence():
    result = _enforce_sufficiency(
        make_stub("definitely_supports", score=8),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["score"] == 0
    assert result["classification"] == "no_evidence"


# ---------------------------------------------------------------------------
# Test: recency multiplier
# ---------------------------------------------------------------------------

def test_recent_date_multiplier_2x():
    result = _enforce_sufficiency(
        make_stub("clear_support", source_date=RECENT_DATE),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["recencyMultiplier"] == 2.0
    assert result["score"] == int(round(POLICY_PLUS_SCORES[1] * 2.0))


def test_old_date_multiplier_half():
    result = _enforce_sufficiency(
        make_stub("clear_support", source_date=OLD_DATE),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["recencyMultiplier"] == 0.5
    assert result["score"] == int(round(POLICY_PLUS_SCORES[1] * 0.5))


def test_mid_date_multiplier_1x():
    result = _enforce_sufficiency(
        make_stub("clear_support", source_date=MID_DATE),
        POLICY_PLUS_SCORES[1], POLICY_MINUS_SCORES[1], TODAY
    )
    assert result["recencyMultiplier"] == 1.0
    assert result["score"] == POLICY_PLUS_SCORES[1]


# ---------------------------------------------------------------------------
# Test: JSON parsing
# ---------------------------------------------------------------------------

def test_parse_valid_json():
    text = '{"policyId": 1, "policy": "Carbon tax", "classification": "clear_support", "score": 8, "confidence": "medium", "evidence": "stated...", "sourceUrl": "", "sourceDate": "", "recencyMultiplier": 1.0}'
    result = _parse_grader_response(text, 1, POLICY_NAMES[1])
    assert result["classification"] == "clear_support"


def test_parse_json_with_preamble():
    text = 'Based on my research:\n\n{"policyId": 1, "policy": "Carbon tax", "classification": "no_evidence", "score": 0, "confidence": "low", "evidence": "", "sourceUrl": "", "sourceDate": "", "recencyMultiplier": 1.0}'
    result = _parse_grader_response(text, 1, POLICY_NAMES[1])
    assert result["classification"] == "no_evidence"


def test_parse_invalid_json_returns_no_evidence():
    result = _parse_grader_response("not json at all", 1, POLICY_NAMES[1])
    assert result["classification"] == "no_evidence"
    assert result["score"] == 0


def test_parse_empty_returns_no_evidence():
    result = _parse_grader_response("", 1, POLICY_NAMES[1])
    assert result["classification"] == "no_evidence"
    assert result["score"] == 0


# ---------------------------------------------------------------------------
# Test: evidence source inference
# ---------------------------------------------------------------------------

def test_infer_bill_vote():
    assert _infer_evidence_source("supports", "Voted Yes on HR 123 (Carbon Tax Act)") == "bill_vote"


def test_infer_cosponsorship():
    assert _infer_evidence_source("supports", "Cosponsored HR 123 (Carbon Tax Act)") == "cosponsorship"
    assert _infer_evidence_source("supports", "Sponsored HR 456 (something)") == "cosponsorship"


def test_infer_no_evidence():
    assert _infer_evidence_source("no_evidence", "") == "no_evidence"
    assert _infer_evidence_source("no_evidence", None) == "no_evidence"


# ---------------------------------------------------------------------------
# Test: enrich_member dry run
# ---------------------------------------------------------------------------

def test_enrich_member_dry_run_returns_unchanged_scores():
    policy_scores = [
        {
            "policy_id": i,
            "score": 0,
            "position": "no_evidence",
            "evidence": "",
            "sources": [],
            "confidence": "low",
        }
        for i in range(1, 4)
    ]
    updated, summary = enrich_member(
        member_id="test_id",
        member_name="Jane Smith",
        state="CA",
        policy_scores=policy_scores,
        dry_run=True,
        today=TODAY,
    )
    assert summary["total_input"] == 0
    assert summary["total_output"] == 0
    assert summary["policies_searched"] == 3
    # Scores unchanged in dry run
    for ps in updated:
        assert ps["score"] == 0


def test_enrich_member_skips_nonzero_scores():
    """Entries with score != 0 must never be touched by the enricher."""
    policy_scores = [
        {
            "policy_id": 1,
            "score": 8,  # already scored — must not be overwritten
            "position": "supports",
            "evidence": "Voted Yes on HR 9 (Climate Action Now Act)",
            "sources": [],
            "confidence": "high",
        },
        {
            "policy_id": 2,
            "score": 0,
            "position": "no_evidence",
            "evidence": "",
            "sources": [],
            "confidence": "low",
        },
    ]
    updated, summary = enrich_member(
        member_id="test_id",
        member_name="Jane Smith",
        state="CA",
        policy_scores=policy_scores,
        dry_run=True,
        today=TODAY,
    )
    # Policy 1 score must not be touched
    pol1 = next(ps for ps in updated if ps["policy_id"] == 1)
    assert pol1["score"] == 8, "Non-zero scores must never be modified by enricher"
    assert summary["policies_searched"] == 1  # only policy 2 eligible


def test_enrich_member_output_schema():
    """Verify output schema matches what the rubric expects."""
    import json as _json
    policy_scores = [
        {
            "policy_id": 1,
            "score": 0,
            "position": "no_evidence",
            "evidence": "",
            "sources": [],
            "confidence": "low",
        }
    ]
    updated, _ = enrich_member(
        member_id="test_id",
        member_name="Jane Smith",
        state="CA",
        policy_scores=policy_scores,
        dry_run=True,
        today=TODAY,
    )
    ps = updated[0]
    assert "policy_id" in ps
    assert "score" in ps
    assert "position" in ps
    assert "evidence" in ps
    assert "sources" in ps
    assert "confidence" in ps
    assert "evidence_source" in ps
    assert "source_url" in ps
    assert "source_date" in ps
    # Validate JSON-serializable
    _json.dumps(ps)


# ---------------------------------------------------------------------------
# Test: search query format
# ---------------------------------------------------------------------------

def test_search_query_includes_member_name():
    q = _build_search_query("Alexandria Ocasio-Cortez", "NY", 1)
    assert '"Alexandria Ocasio-Cortez"' in q
    assert "NY" in q


def test_search_query_includes_policy_terms():
    q = _build_search_query("John Smith", "TX", 1)
    assert "carbon" in q.lower()


# ---------------------------------------------------------------------------
# Runner (no pytest required)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        test_ambiguous_always_zero,
        test_no_evidence_always_zero,
        test_clear_support_positive_score,
        test_clear_opposition_negative_score,
        test_clear_support_never_negative,
        test_clear_opposition_never_positive,
        test_confidence_never_high,
        test_unknown_classification_treated_as_no_evidence,
        test_recent_date_multiplier_2x,
        test_old_date_multiplier_half,
        test_mid_date_multiplier_1x,
        test_parse_valid_json,
        test_parse_json_with_preamble,
        test_parse_invalid_json_returns_no_evidence,
        test_parse_empty_returns_no_evidence,
        test_infer_bill_vote,
        test_infer_cosponsorship,
        test_infer_no_evidence,
        test_enrich_member_dry_run_returns_unchanged_scores,
        test_enrich_member_skips_nonzero_scores,
        test_enrich_member_output_schema,
        test_search_query_includes_member_name,
        test_search_query_includes_policy_terms,
    ]

    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as exc:
            print(f"  FAIL  {t.__name__}: {exc}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)
