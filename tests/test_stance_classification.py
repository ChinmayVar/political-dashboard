from backend.grader.stance import aggregate_evidence, build_evidence_item, make_evidence_item


def test_supports_issue_when_official_support_outweighs_reporting_oppose():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="Sponsored the Energy Innovation and Carbon Dividend Act.",
                source_quality="sponsored_legislation",
                evidence_type="cosponsorship",
                bill_id="hr763",
                bill_title="Energy Innovation and Carbon Dividend Act",
            ),
            build_evidence_item(
                stance="opposes",
                evidence="A tertiary roundup claimed the member was skeptical of a carbon tax.",
                source_quality="tertiary_summary",
                evidence_type="web_search",
                source_url="https://example.net/roundup",
            ),
        ],
        plus_score=8,
        minus_score=-4,
        policy_name="Carbon tax / carbon pricing",
    )

    assert result["issue_stance"] == "supports"
    assert result["stance_label"] == "supports"
    assert result["score"] == 8
    assert result["evidence_source"] in {"sponsorship", "cosponsorship"}


def test_whitehouse_carbon_pricing_regression_does_not_flip_to_oppose():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="Sponsored legislation establishing a carbon fee and dividend.",
                source_quality="sponsored_legislation",
                evidence_type="cosponsorship",
                bill_id="s940",
                bill_title="American Opportunity Carbon Fee Act",
            ),
            build_evidence_item(
                stance="supports",
                evidence="Official Senate release backed putting a price on carbon pollution.",
                source_quality="official_statement",
                evidence_type="official_statement",
                source_url="https://www.whitehouse.senate.gov/news/release/example",
            ),
            build_evidence_item(
                stance="opposes",
                evidence="A noisy blog post framed cap-and-trade criticism as opposition to carbon pricing.",
                source_quality="tertiary_summary",
                evidence_type="web_search",
                source_url="https://random-blog.example/carbon-tax",
            ),
        ],
        plus_score=8,
        minus_score=-4,
        policy_name="Carbon tax / carbon pricing",
    )

    assert result["issue_stance"] == "supports"
    assert result["stance_label"] == "supports"
    assert result["position"] != "opposes"
    assert result["score"] == 8


def test_official_oppose_signal_produces_oppose():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="opposes",
                evidence="Voted No on the housing supply bill.",
                source_quality="voting_record",
                evidence_type="bill_vote",
                bill_id="hr111",
                bill_title="Housing Supply Act",
            ),
            build_evidence_item(
                stance="supports",
                evidence="An article speculated the member was open to zoning reform.",
                source_quality="high_quality_reporting",
                evidence_type="web_search",
                source_url="https://www.reuters.com/example",
            ),
        ],
        plus_score=7,
        minus_score=-4,
        policy_name="YIMBY / zoning reform",
    )

    assert result["issue_stance"] == "opposes"
    assert result["stance_label"] == "opposes"
    assert result["score"] == -4


def test_mixed_proposal_specific_case_returns_non_binary_label():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="Sponsored one immigration expansion bill.",
                source_quality="sponsored_legislation",
                evidence_type="cosponsorship",
                bill_id="s100",
                bill_title="Skilled Visas Act",
            ),
            build_evidence_item(
                stance="opposes",
                evidence="Voted against a different labor-pathways package.",
                source_quality="voting_record",
                evidence_type="bill_vote",
                bill_id="hr200",
                bill_title="Workforce Pathways Act",
            ),
        ],
        plus_score=5,
        minus_score=-4,
        policy_name="Immigration expansion (economic pathways)",
    )

    assert result["stance_label"] == "mixed / proposal-specific"
    assert result["position"] in {"mixed", "proposal_specific"}
    assert result["score"] == 0


def test_conflicting_sources_do_not_collapse_into_confident_wrong_binary():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="Official statement endorsed congestion pricing in Manhattan.",
                source_quality="official_statement",
                evidence_type="official_statement",
                source_url="https://example.house.gov/news/congestion-pricing",
            ),
            build_evidence_item(
                stance="opposes",
                evidence="Reuters quoted the member criticizing a specific tolling plan.",
                source_quality="high_quality_reporting",
                evidence_type="web_search",
                source_url="https://www.reuters.com/example",
            ),
        ],
        plus_score=6,
        minus_score=-3,
        policy_name="Congestion pricing",
    )

    assert result["stance_label"] == "mixed / proposal-specific"
    assert result["confidence"] != "high"
    assert result["contradiction_notes"]


def test_low_evidence_case_stays_insufficient():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="A generic aggregator page listed the member under climate champions.",
                source_quality="tertiary_summary",
                evidence_type="web_search",
                source_url="https://aggregator.example/listicle",
            ),
        ],
        plus_score=8,
        minus_score=-4,
        policy_name="Carbon tax / carbon pricing",
    )

    assert result["stance_label"] == "insufficient evidence"
    assert result["position"] == "no_evidence"
    assert result["score"] == 0


def test_canonical_issue_source_counts_without_overriding_official_hierarchy():
    result = aggregate_evidence(
        evidence_items=[
            build_evidence_item(
                stance="supports",
                evidence="Carbon Tax Center listed the member with an attributed carbon tax endorsement.",
                source_quality="issue_specific_source",
                evidence_type="issue_page",
                source_url="https://www.carbontax.org/public-officials/",
            ),
        ],
        plus_score=8,
        minus_score=-4,
        policy_name="Carbon tax / carbon pricing",
    )

    assert result["issue_stance"] == "supports"
    assert result["evidence_source"] == "issue_organization"
    assert result["score"] == 8


def test_issue_specific_source_counts_without_overpowering_official_hierarchy():
    result = aggregate_evidence(
        evidence_items=[
            make_evidence_item(
                direction="support",
                summary="Carbon Tax Center listed the member among public officials backing a carbon pollution tax.",
                evidence_type="issue_page",
                evidence_source="issue_organization",
                scope="issue",
                source_url="https://www.carbontax.org/public-officials/",
            ),
        ],
        plus_score=8,
        minus_score=-4,
        policy_name="Carbon tax / carbon pricing",
    )

    assert result["issue_stance"] == "supports"
    assert result["score"] == 8
    assert result["evidence_source"] in {"issue_organization", "news_report"}
