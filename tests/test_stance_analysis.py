from backend.grader.stance import (
    STANCE_INSUFFICIENT,
    STANCE_MIXED,
    STANCE_OPPOSES,
    STANCE_PROPOSAL_SPECIFIC,
    STANCE_SUPPORTS,
    aggregate_evidence,
    make_evidence_item,
)


def test_supporting_official_evidence_beats_tertiary_oppose_regression():
    evidence = [
        make_evidence_item(
            direction="support",
            summary="Sponsored a carbon fee bill.",
            evidence_type="sponsorship",
            evidence_source="sponsorship",
        ),
        make_evidence_item(
            direction="oppose",
            summary="A tertiary blog framed the member as anti-carbon-tax.",
            evidence_type="tertiary",
            evidence_source="web_search",
            source_url="https://randompoliticsblog.example/whitehouse-carbon-tax",
        ),
    ]

    result = aggregate_evidence(evidence, plus_score=8, minus_score=-4)

    assert result["issue_stance"] == STANCE_SUPPORTS
    assert result["score"] == 8
    assert result["confidence"] == "high"


def test_clear_official_opposition_scores_negative():
    evidence = [
        make_evidence_item(
            direction="oppose",
            summary="Voted No on the aligned bill.",
            evidence_type="vote",
            evidence_source="bill_vote",
        )
    ]

    result = aggregate_evidence(evidence, plus_score=8, minus_score=-4)

    assert result["issue_stance"] == STANCE_OPPOSES
    assert result["score"] == -4


def test_mixed_issue_level_returns_non_binary_score_zero():
    evidence = [
        make_evidence_item(
            direction="support",
            summary="Backed carbon pricing in hearing remarks.",
            evidence_type="direct_quote",
            evidence_source="floor_statement",
        ),
        make_evidence_item(
            direction="oppose",
            summary="Rejected a separate carbon-tax proposal in an interview.",
            evidence_type="direct_quote",
            evidence_source="floor_statement",
        ),
    ]

    result = aggregate_evidence(evidence, plus_score=8, minus_score=-4)

    assert result["issue_stance"] == STANCE_MIXED
    assert result["score"] == 0
    assert result["position"] == STANCE_MIXED


def test_proposal_specific_conflict_stays_proposal_specific():
    evidence = [
        make_evidence_item(
            direction="support",
            summary="Cosponsored an aligned housing supply bill.",
            evidence_type="cosponsorship",
            evidence_source="cosponsorship",
        ),
        make_evidence_item(
            direction="oppose",
            summary="Voted against a narrower permitting proposal.",
            evidence_type="vote",
            evidence_source="bill_vote",
            scope="proposal",
        ),
    ]

    result = aggregate_evidence(evidence, plus_score=7, minus_score=-4)

    assert result["stance_label"] == "mixed / proposal-specific"
    assert result["position"] in {STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC}
    assert result["proposal_stance"] == STANCE_OPPOSES
    assert result["score"] == 0


def test_low_quality_single_source_is_insufficient():
    evidence = [
        make_evidence_item(
            direction="oppose",
            summary="Unverified summary site claims opposition.",
            evidence_type="tertiary",
            evidence_source="web_search",
            source_url="https://politics-summary.example/member",
        )
    ]

    result = aggregate_evidence(evidence, plus_score=8, minus_score=-4)

    assert result["issue_stance"] == STANCE_INSUFFICIENT
    assert result["score"] == 0
