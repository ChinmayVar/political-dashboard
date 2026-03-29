from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Optional
from urllib.parse import urlparse

STANCE_SUPPORTS = "supports"
STANCE_OPPOSES = "opposes"
STANCE_MIXED = "mixed"
STANCE_PROPOSAL_SPECIFIC = "proposal_specific"
STANCE_INSUFFICIENT = "insufficient_evidence"

QUALITY_OFFICIAL = "official_record"
QUALITY_DIRECT = "direct_statement"
QUALITY_ISSUE_SPECIFIC = "issue_specific_source"
QUALITY_REPORTING = "high_quality_reporting"
QUALITY_TERTIARY = "tertiary"
QUALITY_NONE = "none"

SOURCE_QUALITY_ORDER = {
    QUALITY_OFFICIAL: 4.0,
    QUALITY_DIRECT: 3.0,
    QUALITY_ISSUE_SPECIFIC: 2.5,
    QUALITY_REPORTING: 2.0,
    QUALITY_TERTIARY: 1.0,
    QUALITY_NONE: 0.0,
}

SOURCE_QUALITY_PRIORITY = {
    QUALITY_OFFICIAL: 1,
    QUALITY_DIRECT: 2,
    QUALITY_ISSUE_SPECIFIC: 3,
    QUALITY_REPORTING: 4,
    QUALITY_TERTIARY: 5,
    QUALITY_NONE: 6,
}

EVIDENCE_SOURCE_QUALITY = {
    "bill_vote": QUALITY_OFFICIAL,
    "cosponsorship": QUALITY_OFFICIAL,
    "sponsorship": QUALITY_OFFICIAL,
    "official_statement": QUALITY_OFFICIAL,
    "direct_quote": QUALITY_DIRECT,
    "floor_statement": QUALITY_DIRECT,
    "hearing": QUALITY_DIRECT,
    "issue_organization": QUALITY_ISSUE_SPECIFIC,
    "web_search": QUALITY_TERTIARY,
    "news_report": QUALITY_REPORTING,
    "tertiary_summary": QUALITY_TERTIARY,
    "no_evidence": QUALITY_NONE,
}

OFFICIAL_DOMAIN_HINTS = (
    ".senate.gov",
    ".house.gov",
    ".gov",
    "congress.gov",
)

REPORTING_DOMAIN_HINTS = (
    "nytimes.com",
    "washingtonpost.com",
    "wsj.com",
    "reuters.com",
    "apnews.com",
    "politico.com",
    "thehill.com",
    "bloomberg.com",
    "npr.org",
    "cnn.com",
    "abcnews.go.com",
    "cbsnews.com",
    "nbcnews.com",
)

ISSUE_SPECIFIC_DOMAIN_HINTS = (
    "carbontax.org",
    "citizensclimatelobby.org",
    "energyinnovationact.org",
)


def normalize_stance(value: Optional[str]) -> str:
    if value in {STANCE_SUPPORTS, STANCE_OPPOSES, STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC, STANCE_INSUFFICIENT}:
        return value
    if value == "proposal-specific":
        return STANCE_PROPOSAL_SPECIFIC
    if value == "no_evidence" or not value:
        return STANCE_INSUFFICIENT
    return value


def position_for_display(issue_stance: Optional[str]) -> str:
    stance = normalize_stance(issue_stance)
    return stance if stance in {STANCE_SUPPORTS, STANCE_OPPOSES, STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC} else "no_evidence"


def source_quality_for(source_type: str, source_url: Optional[str] = None) -> str:
    explicit = EVIDENCE_SOURCE_QUALITY.get(source_type)
    if explicit and explicit != QUALITY_TERTIARY:
        return explicit

    if source_url:
        host = urlparse(source_url).netloc.lower()
        if any(hint in host for hint in OFFICIAL_DOMAIN_HINTS):
            return QUALITY_OFFICIAL
        if any(hint in host for hint in ISSUE_SPECIFIC_DOMAIN_HINTS):
            return QUALITY_ISSUE_SPECIFIC
        if any(hint in host for hint in REPORTING_DOMAIN_HINTS):
            return QUALITY_REPORTING

    if explicit:
        return explicit
    return QUALITY_TERTIARY if source_url else QUALITY_NONE


def infer_source_quality(
    evidence_source: Optional[str] = None,
    source_url: Optional[str] = None,
    member_website: Optional[str] = None,
    evidence: Optional[str] = None,
    canonical_source_domains: Optional[set[str]] = None,
) -> str:
    if evidence_source and evidence_source.startswith(("http://", "https://")):
        evidence_source, source_url, member_website, evidence = "web_search", evidence_source, None, source_url
    quality = source_quality_for(evidence_source or "no_evidence", source_url)
    if canonical_source_domains and source_url:
        source_host = urlparse(source_url).netloc.lower()
        if any(
            source_host == domain.lower() or source_host.endswith(f".{domain.lower()}")
            for domain in canonical_source_domains
        ):
            quality = QUALITY_ISSUE_SPECIFIC
    if member_website and source_url:
        member_host = urlparse(member_website).netloc.lower()
        source_host = urlparse(source_url).netloc.lower()
        if member_host and member_host == source_host:
            return QUALITY_OFFICIAL
    if quality == QUALITY_TERTIARY and evidence:
        inferred = source_quality_for(evidence_source or "no_evidence", source_url)
        return inferred
    return quality


def recency_multiplier(source_date_str: Optional[str], today: Optional[date] = None) -> float:
    if not source_date_str:
        return 1.0
    if today is None:
        today = date.today()
    try:
        source_date = datetime.strptime(source_date_str, "%Y-%m-%d").date()
    except ValueError:
        return 1.0

    years_ago = (today - source_date).days / 365.25
    if years_ago <= 2:
        return 1.15
    if years_ago <= 6:
        return 1.0
    return 0.85


@dataclass
class ScoredEvidence:
    item: dict[str, Any]
    support_issue: float
    oppose_issue: float
    support_proposal: float
    oppose_proposal: float


def _parse_numeric(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def make_evidence_item(
    *,
    direction: str,
    summary: str,
    evidence_type: str,
    evidence_source: str,
    scope: str = "issue",
    source_url: Optional[str] = None,
    source_date: Optional[str] = None,
    member_website: Optional[str] = None,
    quality: Optional[str] = None,
    proposal_name: Optional[str] = None,
    base_weight: float = 1.0,
    source_label: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
    canonical_source_domains: Optional[set[str]] = None,
) -> dict[str, Any]:
    stance = STANCE_SUPPORTS if direction == "support" else STANCE_OPPOSES
    issue_scope = stance if scope == "issue" else STANCE_INSUFFICIENT
    proposal_scope = stance if scope == "proposal" else STANCE_INSUFFICIENT
    source_quality = quality or infer_source_quality(
        evidence_source=evidence_source,
        source_url=source_url,
        member_website=member_website,
        canonical_source_domains=canonical_source_domains,
    )
    return {
        "stance": stance,
        "issue_scope": issue_scope,
        "proposal_scope": proposal_scope,
        "summary": summary,
        "evidence": summary,
        "source_type": evidence_source,
        "source_url": source_url,
        "source_date": source_date,
        "proposal_name": proposal_name,
        "base_weight": base_weight,
        "source_quality": source_quality,
        "metadata": {
            "evidence_type": evidence_type,
            "source_label": source_label,
            **(metadata or {}),
        },
    }


def build_evidence_item(
    *,
    stance: str,
    evidence: str,
    source_quality: str,
    evidence_type: str,
    source_url: Optional[str] = None,
    source_date: Optional[str] = None,
    bill_id: Optional[str] = None,
    bill_title: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    if source_quality in {"sponsored_legislation", "cosponsored_legislation"}:
        normalized_quality = QUALITY_OFFICIAL
        source_type = "sponsorship" if source_quality == "sponsored_legislation" else "cosponsorship"
        scope = "issue" if stance == STANCE_SUPPORTS else "proposal"
    elif source_quality in {"official_statement", "voting_record"}:
        normalized_quality = QUALITY_OFFICIAL
        source_type = "official_statement" if evidence_type == "official_statement" else "bill_vote"
        scope = "issue" if evidence_type == "official_statement" else "proposal"
    elif source_quality == "high_quality_reporting":
        normalized_quality = QUALITY_REPORTING
        source_type = "web_search"
        scope = "issue"
    else:
        normalized_quality = QUALITY_TERTIARY
        source_type = "web_search"
        scope = "proposal" if stance == STANCE_OPPOSES else "issue"

    item = make_evidence_item(
        direction="support" if stance == STANCE_SUPPORTS else "oppose",
        summary=evidence,
        evidence_type=evidence_type,
        evidence_source=source_type,
        scope=scope,
        source_url=source_url,
        source_date=source_date,
        proposal_name=bill_title or bill_id,
        quality=normalized_quality,
    )
    item["metadata"].update(metadata or {})
    if bill_id:
        item["metadata"]["bill_id"] = bill_id
    if bill_title:
        item["metadata"]["bill_title"] = bill_title
    return item


def build_evidence_item(
    *,
    stance: str,
    evidence: str,
    source_quality: str,
    evidence_type: str,
    scope: str = "issue",
    bill_id: Optional[str] = None,
    bill_title: Optional[str] = None,
    source_url: Optional[str] = None,
    source_date: Optional[str] = None,
    source_label: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    evidence_source = "news_report"
    if evidence_type == "bill_vote":
        evidence_source = "bill_vote"
    elif source_quality in {"sponsored_legislation", "cosponsored_legislation"}:
        evidence_source = "sponsorship" if source_quality == "sponsored_legislation" else "cosponsorship"
    elif source_quality == "official_statement":
        evidence_source = "official_statement"
    elif source_quality == "direct_quote":
        evidence_source = "direct_quote"
    elif source_quality == "issue_specific_source":
        evidence_source = "issue_organization"
    elif source_quality == "tertiary_summary":
        evidence_source = "web_search"

    item = make_evidence_item(
        direction="support" if stance == STANCE_SUPPORTS else "oppose",
        summary=evidence,
        evidence_type=evidence_type,
        evidence_source=evidence_source,
        scope=scope,
        source_url=source_url,
        source_date=source_date,
        source_label=source_label,
        metadata=metadata,
    )
    item["metadata"].update({"bill_id": bill_id, "bill_title": bill_title, "source_quality_hint": source_quality})
    if source_quality in {"sponsored_legislation", "cosponsored_legislation"}:
        item["base_weight"] = 1.6 if source_quality == "sponsored_legislation" else 1.35
    elif source_quality == "voting_record":
        item["base_weight"] = 1.2
    elif source_quality == "official_statement":
        item["base_weight"] = 1.1
    elif source_quality == "direct_quote":
        item["base_weight"] = 1.0
    elif source_quality == "issue_specific_source":
        item["base_weight"] = 0.9
    elif source_quality == "high_quality_reporting":
        item["base_weight"] = 0.8
    elif source_quality == "tertiary_summary":
        item["base_weight"] = 0.5
    item["source_quality"] = {
        "sponsored_legislation": QUALITY_OFFICIAL,
        "cosponsored_legislation": QUALITY_OFFICIAL,
        "voting_record": QUALITY_OFFICIAL,
        "official_statement": QUALITY_OFFICIAL,
        "direct_quote": QUALITY_DIRECT,
        "issue_specific_source": QUALITY_ISSUE_SPECIFIC,
        "high_quality_reporting": QUALITY_REPORTING,
        "tertiary_summary": QUALITY_TERTIARY,
    }.get(source_quality, item.get("source_quality", QUALITY_TERTIARY))
    return item


def normalize_evidence_item(item: dict[str, Any], today: Optional[date] = None) -> dict[str, Any]:
    normalized = dict(item)
    source_type = normalized.get("source_type", "no_evidence")
    source_url = normalized.get("source_url")
    quality = normalized.get("source_quality") or source_quality_for(source_type, source_url)
    source_date = normalized.get("source_date")
    base_weight = _parse_numeric(normalized.get("base_weight"), 1.0)
    recency = _parse_numeric(normalized.get("recency_weight"), recency_multiplier(source_date, today))

    normalized["stance"] = normalize_stance(normalized.get("stance"))
    normalized["issue_scope"] = normalize_stance(normalized.get("issue_scope"))
    normalized["proposal_scope"] = normalize_stance(normalized.get("proposal_scope"))
    normalized["source_type"] = source_type
    normalized["source_quality"] = quality
    normalized["base_weight"] = base_weight
    normalized["recency_weight"] = recency
    normalized["effective_weight"] = round(
        SOURCE_QUALITY_ORDER.get(quality, 0.0) * base_weight * recency,
        3,
    )
    normalized.setdefault("summary", normalized.get("evidence") or "")
    normalized.setdefault("proposal_name", "")
    normalized.setdefault("metadata", {})
    return normalized


def _score_evidence_item(item: dict[str, Any]) -> ScoredEvidence:
    weight = _parse_numeric(item.get("effective_weight"), 0.0)
    proposal_issue_factor = {
        QUALITY_OFFICIAL: 0.55,
        QUALITY_DIRECT: 0.45,
        QUALITY_ISSUE_SPECIFIC: 0.38,
        QUALITY_REPORTING: 0.3,
        QUALITY_TERTIARY: 0.15,
        QUALITY_NONE: 0.0,
    }.get(item.get("source_quality", QUALITY_NONE), 0.15)
    issue_support = weight if item.get("issue_scope") == STANCE_SUPPORTS else 0.0
    issue_oppose = weight if item.get("issue_scope") == STANCE_OPPOSES else 0.0
    if item.get("issue_scope") == STANCE_INSUFFICIENT:
        if item.get("proposal_scope") == STANCE_SUPPORTS:
            issue_support = weight * proposal_issue_factor
        elif item.get("proposal_scope") == STANCE_OPPOSES:
            issue_oppose = weight * proposal_issue_factor
    proposal_support = weight if item.get("proposal_scope") == STANCE_SUPPORTS else 0.0
    proposal_oppose = weight if item.get("proposal_scope") == STANCE_OPPOSES else 0.0
    return ScoredEvidence(
        item=item,
        support_issue=issue_support,
        oppose_issue=issue_oppose,
        support_proposal=proposal_support,
        oppose_proposal=proposal_oppose,
    )


def _pick_top_evidence(
    evidence_items: list[dict[str, Any]],
    issue_stance: str,
    proposal_stance: str,
) -> list[dict[str, Any]]:
    filtered = []
    for item in evidence_items:
        if issue_stance != STANCE_INSUFFICIENT and item.get("issue_scope") == issue_stance:
            filtered.append(item)
            continue
        if proposal_stance != STANCE_INSUFFICIENT and item.get("proposal_scope") == proposal_stance:
            filtered.append(item)

    ranked = sorted(
        filtered,
        key=lambda item: (
            -_parse_numeric(item.get("effective_weight"), 0.0),
            SOURCE_QUALITY_PRIORITY.get(item.get("source_quality", QUALITY_NONE), 9),
        ),
    )
    return ranked[:3]


def _quality_confidence(evidence_items: list[dict[str, Any]], contradictory: bool, final_stance: str) -> str:
    if final_stance == STANCE_INSUFFICIENT or not evidence_items:
        return "low"

    top_weight = max(_parse_numeric(item.get("effective_weight"), 0.0) for item in evidence_items)
    official_count = sum(1 for item in evidence_items if item.get("source_quality") == QUALITY_OFFICIAL)
    direct_count = sum(1 for item in evidence_items if item.get("source_quality") == QUALITY_DIRECT)
    issue_specific_count = sum(1 for item in evidence_items if item.get("source_quality") == QUALITY_ISSUE_SPECIFIC)

    if contradictory or final_stance in {STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC}:
        return "medium" if official_count or direct_count or issue_specific_count else "low"
    if official_count >= 1:
        return "high"
    if official_count >= 2 or top_weight >= 5.5:
        return "high"
    if official_count or direct_count or issue_specific_count or top_weight >= 2.5:
        return "medium"
    return "low"


def _build_reason(
    issue_stance: str,
    proposal_stance: str,
    evidence_items: list[dict[str, Any]],
    contradictory: bool,
) -> str:
    if issue_stance == STANCE_INSUFFICIENT and proposal_stance == STANCE_INSUFFICIENT:
        return "Insufficient reliable evidence."

    parts: list[str] = []
    if issue_stance in {STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC} or contradictory:
        parts.append("Evidence is conflicting across sources or proposals.")
    elif issue_stance == STANCE_SUPPORTS:
        parts.append("Issue-level evidence leans supportive.")
    elif issue_stance == STANCE_OPPOSES:
        parts.append("Issue-level evidence leans opposed.")

    if proposal_stance == STANCE_PROPOSAL_SPECIFIC:
        parts.append("Proposal-specific evidence cuts in different directions.")
    elif proposal_stance != STANCE_INSUFFICIENT and proposal_stance != issue_stance:
        parts.append(f"Proposal-specific evidence is {proposal_stance}.")

    if evidence_items:
        quality_counts = Counter(item.get("source_quality") for item in evidence_items)
        if quality_counts.get(QUALITY_OFFICIAL):
            parts.append("Official evidence is present.")
        elif quality_counts.get(QUALITY_DIRECT):
            parts.append("Direct attributed evidence is present.")
        elif quality_counts.get(QUALITY_ISSUE_SPECIFIC):
            parts.append("Canonical issue-specific evidence is present.")
        else:
            parts.append("Assessment relies on lower-quality reporting or summaries.")

    return " ".join(parts) if parts else "Stance inferred from available evidence."


def aggregate_stance(
    evidence_items: list[dict[str, Any]],
    today: Optional[date] = None,
) -> dict[str, Any]:
    normalized_items = [normalize_evidence_item(item, today) for item in evidence_items if item]
    if not normalized_items:
        return {
            "issue_stance": STANCE_INSUFFICIENT,
            "proposal_stance": STANCE_INSUFFICIENT,
            "position": "no_evidence",
            "confidence": "low",
            "contradiction": False,
            "reason": "Insufficient reliable evidence.",
            "top_evidence": [],
            "evidence_items": [],
        }

    scored = [_score_evidence_item(item) for item in normalized_items]
    support_issue = sum(item.support_issue for item in scored)
    oppose_issue = sum(item.oppose_issue for item in scored)
    support_proposal = sum(item.support_proposal for item in scored)
    oppose_proposal = sum(item.oppose_proposal for item in scored)

    official_support = sum(item.support_issue for item in scored if item.item.get("source_quality") == QUALITY_OFFICIAL)
    official_oppose = sum(item.oppose_issue for item in scored if item.item.get("source_quality") == QUALITY_OFFICIAL)
    strong_support = any(
        item.support_issue >= 1.5 and item.item.get("source_quality") in {QUALITY_OFFICIAL, QUALITY_DIRECT, QUALITY_ISSUE_SPECIFIC, QUALITY_REPORTING}
        for item in scored
    )
    strong_oppose = any(
        item.oppose_issue >= 1.5 and item.item.get("source_quality") in {QUALITY_OFFICIAL, QUALITY_DIRECT, QUALITY_ISSUE_SPECIFIC, QUALITY_REPORTING}
        for item in scored
    )
    contradictory = strong_support and strong_oppose
    issue_diff = support_issue - oppose_issue
    proposal_diff = support_proposal - oppose_proposal
    max_weight = max(_parse_numeric(item.item.get("effective_weight"), 0.0) for item in scored)
    weak_only = max_weight < 2.0

    if weak_only:
        issue_stance = STANCE_INSUFFICIENT
    elif support_issue == 0 and oppose_issue == 0:
        issue_stance = STANCE_INSUFFICIENT
    elif official_support >= 4.0 and official_oppose == 0 and support_issue > oppose_issue and oppose_proposal > 0:
        issue_stance = STANCE_PROPOSAL_SPECIFIC
    elif official_oppose >= 4.0 and official_support == 0 and oppose_issue > support_issue and support_proposal > 0:
        issue_stance = STANCE_PROPOSAL_SPECIFIC
    elif contradictory and abs(issue_diff) <= 3.0:
        issue_stance = STANCE_PROPOSAL_SPECIFIC if support_proposal > 0 and oppose_proposal > 0 else STANCE_MIXED
    elif official_support >= 4.0 and oppose_issue >= support_issue and official_oppose < official_support + 1.5:
        issue_stance = STANCE_PROPOSAL_SPECIFIC
    elif official_oppose >= 4.0 and support_issue >= oppose_issue and official_support < official_oppose + 1.5:
        issue_stance = STANCE_PROPOSAL_SPECIFIC
    elif abs(issue_diff) <= 1.5 or (support_issue > 0 and oppose_issue > 0 and min(support_issue, oppose_issue) >= 2.0):
        issue_stance = STANCE_PROPOSAL_SPECIFIC if support_proposal > 0 and oppose_proposal > 0 else STANCE_MIXED
    elif issue_diff > 0:
        issue_stance = STANCE_SUPPORTS
    else:
        issue_stance = STANCE_OPPOSES

    if weak_only or (support_proposal == 0 and oppose_proposal == 0):
        proposal_stance = STANCE_INSUFFICIENT
    elif abs(proposal_diff) <= 1.5 or (support_proposal > 0 and oppose_proposal > 0):
        proposal_stance = STANCE_PROPOSAL_SPECIFIC
    elif proposal_diff > 0:
        proposal_stance = STANCE_SUPPORTS
    else:
        proposal_stance = STANCE_OPPOSES

    confidence = _quality_confidence(normalized_items, contradictory, issue_stance)
    reason = _build_reason(issue_stance, proposal_stance, normalized_items, contradictory)
    top_evidence = _pick_top_evidence(normalized_items, issue_stance, proposal_stance)

    return {
        "issue_stance": issue_stance,
        "proposal_stance": proposal_stance,
        "position": position_for_display(issue_stance),
        "confidence": confidence,
        "contradiction": contradictory,
        "reason": reason,
        "top_evidence": top_evidence,
        "evidence_items": normalized_items,
    }


def aggregate_evidence(
    evidence_items: list[dict[str, Any]],
    plus_score: int,
    minus_score: int,
    policy_name: str = "",
    today: Optional[date] = None,
) -> dict[str, Any]:
    aggregated = aggregate_stance(evidence_items, today=today)
    issue_stance = aggregated["issue_stance"]
    proposal_stance = aggregated["proposal_stance"]
    top_evidence = aggregated["top_evidence"]
    primary = top_evidence[0] if top_evidence else None

    score = 0
    if issue_stance == STANCE_SUPPORTS:
        score = plus_score
    elif issue_stance == STANCE_OPPOSES:
        score = minus_score

    final_position = aggregated["position"]

    support_weight = round(sum(
        _parse_numeric(item.get("effective_weight"), 0.0)
        for item in aggregated["evidence_items"]
        if item.get("issue_scope") == STANCE_SUPPORTS
    ), 3)
    oppose_weight = round(sum(
        _parse_numeric(item.get("effective_weight"), 0.0)
        for item in aggregated["evidence_items"]
        if item.get("issue_scope") == STANCE_OPPOSES
    ), 3)

    if (
        issue_stance in {STANCE_SUPPORTS, STANCE_OPPOSES}
        and proposal_stance not in {STANCE_INSUFFICIENT, issue_stance}
        and min(support_weight, oppose_weight) >= 2.0
    ):
        final_position = STANCE_PROPOSAL_SPECIFIC
        score = 0

    evidence_items_out = []
    for item in aggregated["evidence_items"]:
        issue_scope = item.get("issue_scope")
        proposal_scope = item.get("proposal_scope")
        direction = "support" if issue_scope == STANCE_SUPPORTS or proposal_scope == STANCE_SUPPORTS else "oppose"
        scope = "issue" if issue_scope in {STANCE_SUPPORTS, STANCE_OPPOSES} else "proposal"
        evidence_items_out.append({
            "direction": direction,
            "summary": item.get("summary", ""),
            "evidence_type": item.get("metadata", {}).get("evidence_type", item.get("source_type", "unknown")),
            "evidence_source": item.get("source_type", "no_evidence"),
            "source_quality": item.get("source_quality", QUALITY_NONE),
            "source_url": item.get("source_url"),
            "source_date": item.get("source_date"),
            "sources": [item["source_url"]] if item.get("source_url") else [],
            "scope": scope,
            "weight": _parse_numeric(item.get("effective_weight"), 0.0),
            "confidence": _quality_confidence([item], False, direction),
        })

    stance_label = (
        "supports" if issue_stance == STANCE_SUPPORTS else
        "opposes" if issue_stance == STANCE_OPPOSES else
        "mixed / proposal-specific" if final_position in {STANCE_MIXED, STANCE_PROPOSAL_SPECIFIC} or proposal_stance == STANCE_PROPOSAL_SPECIFIC else
        "insufficient evidence"
    )
    confidence_score = round(
        min(
            1.0,
            abs(support_weight - oppose_weight) / max(support_weight + oppose_weight, 1.0)
            + (0.2 if any(item.get("source_quality") == QUALITY_OFFICIAL for item in aggregated["evidence_items"]) else 0.0),
        ),
        2,
    )
    if stance_label == "mixed / proposal-specific":
        confidence_score = min(confidence_score, 0.45)

    return {
        "position": final_position,
        "issue_stance": issue_stance,
        "proposal_stance": proposal_stance,
        "stance_label": stance_label,
        "score": score,
        "evidence": primary.get("summary", "") if primary else "",
        "sources": [item["source_url"] for item in top_evidence if item.get("source_url")],
        "confidence": aggregated["confidence"],
        "confidence_score": confidence_score,
        "evidence_source": primary.get("source_type", "no_evidence") if primary else "no_evidence",
        "source_url": primary.get("source_url") if primary else None,
        "source_date": primary.get("source_date") if primary else None,
        "raw_evidence_items": aggregated["evidence_items"],
        "evidence_items": evidence_items_out,
        "rationale": f"{policy_name}: {aggregated['reason']}" if policy_name else aggregated["reason"],
        "contradiction_notes": [aggregated["reason"]] if aggregated["contradiction"] or stance_label == "mixed / proposal-specific" else [],
        "stance_details": {
            "issue_stance": issue_stance,
            "proposal_stance": proposal_stance,
            "stance_label": stance_label,
            "confidence": aggregated["confidence"],
            "confidence_score": confidence_score,
            "support_weight": support_weight,
            "oppose_weight": oppose_weight,
            "has_contradiction": aggregated["contradiction"],
            "summary": [aggregated["reason"]],
            "dominant_evidence_summary": primary.get("summary") if primary else None,
        },
    }


def summarize_policy_stance(
    *,
    policy_name: str,
    plus_score: int,
    minus_score: int,
    evidence_items: list[dict[str, Any]],
    today: Optional[date] = None,
) -> dict[str, Any]:
    return aggregate_evidence(
        evidence_items=evidence_items,
        plus_score=plus_score,
        minus_score=minus_score,
        policy_name=policy_name,
        today=today,
    )
