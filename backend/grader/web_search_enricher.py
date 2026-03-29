"""
Web search enrichment pass for the political dashboard grading pipeline.

Fills low-evidence policy entries with attributed public evidence from web search.
This is a fallback enrichment step and must not let weak web evidence override
stronger official evidence already present in the pipeline.
"""

import json
import logging
import os
import re
from datetime import date, datetime
from functools import lru_cache
from html import unescape
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import anthropic
import httpx

from backend.grader.prompts.web_search_grader import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from backend.grader.stance import (
    STANCE_INSUFFICIENT,
    aggregate_evidence,
    infer_source_quality,
    make_evidence_item,
)

logger = logging.getLogger(__name__)

POLICY_SEARCH_TERMS: dict[int, list[str]] = {
    1: ["carbon tax", "carbon pricing", "price on carbon", "carbon fee", "carbon dividend", "carbon pollution tax"],
    2: ["rent control", "rent stabilization", "rent ceiling"],
    3: ["free trade", "tariffs", "protectionism", "trade policy"],
    4: ["zoning reform", "YIMBY", "upzoning", "housing supply", "by-right permitting"],
    5: ["congestion pricing", "road pricing", "tolling", "VMT tax"],
    6: ["mortgage interest deduction", "MID reform"],
    7: ["permitting reform", "NEPA reform", "energy permitting"],
    8: ["immigration expansion", "H-1B", "skilled visa", "legal immigration"],
    9: ["occupational licensing", "licensing reform"],
    10: ["farm subsidies", "corporate welfare", "agricultural subsidies"],
    11: ["Pigouvian tax", "sugar tax", "pollution tax", "externality tax"],
    12: ["EITC", "earned income tax credit", "wage subsidy", "minimum wage alternative"],
    13: ["land value tax", "Georgism", "property tax reform"],
    14: ["drug decriminalization", "cannabis legalization", "marijuana federal"],
    15: ["UBI", "universal basic income", "negative income tax", "cash transfers"],
    16: ["criminal justice reform", "mandatory minimums", "mass incarceration"],
    17: ["NIH funding", "NSF funding", "ARPA-E", "public R&D", "basic research"],
    18: ["means testing", "entitlement reform", "income-based benefits"],
    19: ["deregulation", "energy deregulation", "telecom deregulation", "housing deregulation"],
    20: ["charter schools", "school choice"],
}

POLICY_PLUS_SCORES: dict[int, int] = {
    1: 8, 2: 8, 3: 8, 4: 7, 5: 6, 6: 6, 7: 5, 8: 5, 9: 5, 10: 5,
    11: 5, 12: 5, 13: 4, 14: 4, 15: 4, 16: 3, 17: 3, 18: 3, 19: 3, 20: 2,
}
POLICY_MINUS_SCORES: dict[int, int] = {
    1: -4, 2: -6, 3: -6, 4: -4, 5: -3, 6: -2, 7: -3, 8: -4, 9: -3, 10: -3,
    11: -2, 12: -2, 13: -1, 14: -2, 15: -1, 16: -2, 17: -2, 18: -1, 19: -1, 20: -1,
}
POLICY_NAMES: dict[int, str] = {
    1: "Carbon tax / carbon pricing",
    2: "Oppose rent control",
    3: "Free trade / oppose protectionism",
    4: "YIMBY / zoning reform",
    5: "Congestion pricing",
    6: "Oppose mortgage interest deduction",
    7: "Permitting reform (NEPA/energy/infrastructure)",
    8: "Immigration expansion (economic pathways)",
    9: "Oppose occupational licensing overreach",
    10: "Oppose farm subsidies / corporate welfare",
    11: "Pigouvian taxes (pollution levies, sugar tax)",
    12: "EITC / wage subsidy over mandates",
    13: "Land value tax (Georgism)",
    14: "Drug decriminalization / legalization",
    15: "UBI / negative income tax / cash transfers",
    16: "Criminal justice reform",
    17: "Public R&D investment",
    18: "Means-testing for entitlements",
    19: "Sector-specific deregulation",
    20: "Charter school openness",
}
POLICY_WHAT_COUNTS: dict[int, str] = {
    1: "Explicit support for a price on carbon — not vague climate action.",
    2: "Explicit opposition to rent ceilings.",
    3: "Opposes broad tariffs and protectionism.",
    4: "Supports upzoning, by-right permitting, or reducing exclusionary zoning.",
    5: "Supports road pricing, tolling, urban access charges, or VMT-based taxation.",
    6: "Willing to reform or eliminate the mortgage interest deduction.",
    7: "Supports streamlining environmental review or permitting timelines.",
    8: "Supports skilled visa reform or expanding legal labor pathways.",
    9: "Supports reducing unnecessary licensing barriers to work.",
    10: "Supports cutting farm subsidies or corporate carve-outs.",
    11: "Supports taxing negative externalities beyond just carbon.",
    12: "Prefers wage subsidies such as the EITC.",
    13: "Supports land-value-tax style property tax reform.",
    14: "Supports decriminalization or legalization.",
    15: "Supports direct cash transfers or UBI-like policy.",
    16: "Supports criminal justice reform and reducing incarceration.",
    17: "Supports public R&D investment.",
    18: "Open to means-testing some transfer programs.",
    19: "Supports sector-specific deregulation.",
    20: "Supports charter school expansion.",
}

VALID_CLASSIFICATIONS = frozenset({"clear_support", "clear_opposition", "ambiguous", "no_evidence"})
STRIP_TAGS_RE = re.compile(r"<[^>]+>")
BLOCK_BREAK_RE = re.compile(r"</?(?:p|div|section|article|li|ul|ol|h[1-6]|br|tr|td|blockquote)[^>]*>", re.IGNORECASE)


@lru_cache(maxsize=1)
def _bill_mapping_context() -> dict:
    return json.loads(Path("data/bill_mapping.json").read_text())


def _policy_context(policy_id: int) -> dict:
    return _bill_mapping_context().get(str(policy_id), {})


def _policy_authoritative_sources(policy_id: int) -> list[dict[str, str]]:
    return _policy_context(policy_id).get("authoritative_sources", [])


def _policy_canonical_domains(policy_id: int) -> set[str]:
    domains: set[str] = set()
    for source in _policy_authoritative_sources(policy_id):
        domain = source.get("domain") or urlparse(source.get("url", "")).netloc.lower()
        if domain:
            domains.add(domain.lower())
    return domains


def _format_authoritative_sources(policy_id: int) -> str:
    sources = _policy_authoritative_sources(policy_id)
    if not sources:
        return "None specified."
    return "; ".join(f"{source['label']}: {source['url']}" for source in sources)


def _recency_multiplier(source_date_str: str, today: date) -> float:
    if not source_date_str:
        return 1.0
    try:
        source_date = datetime.strptime(source_date_str, "%Y-%m-%d").date()
    except ValueError:
        return 1.0
    years_ago = (today - source_date).days / 365.25
    if years_ago <= 2:
        return 2.0
    if years_ago <= 6:
        return 1.0
    return 0.5


def _enforce_sufficiency(result: dict, plus_score: int, minus_score: int, today: date) -> dict:
    classification = result.get("classification", "no_evidence")
    if classification not in VALID_CLASSIFICATIONS:
        result["classification"] = "no_evidence"
        result["score"] = 0
        result["confidence"] = "low"
        result["recencyMultiplier"] = 1.0
        return result

    multiplier = _recency_multiplier(result.get("sourceDate", ""), today)
    result["recencyMultiplier"] = multiplier

    if classification in {"ambiguous", "no_evidence"}:
        result["score"] = 0
    elif classification == "clear_support":
        result["score"] = max(int(round(plus_score * multiplier)), 0)
    elif classification == "clear_opposition":
        result["score"] = min(int(round(minus_score * multiplier)), 0)

    if result.get("confidence") == "high":
        result["confidence"] = "medium"
    return result


def _no_evidence_stub(policy_id: int, policy_name: str) -> dict:
    return {
        "policyId": policy_id,
        "policy": policy_name,
        "classification": "no_evidence",
        "score": 0,
        "confidence": "low",
        "evidence": "",
        "sourceUrl": "",
        "sourceDate": "",
        "recencyMultiplier": 1.0,
    }


def _parse_grader_response(text: str, policy_id: int, policy_name: str) -> dict:
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}") + 1
    if start == -1 or end == 0:
        return _no_evidence_stub(policy_id, policy_name)
    try:
        data = json.loads(text[start:end])
    except json.JSONDecodeError:
        return _no_evidence_stub(policy_id, policy_name)

    data.setdefault("policyId", policy_id)
    data.setdefault("policy", policy_name)
    data.setdefault("classification", "no_evidence")
    data.setdefault("score", 0)
    data.setdefault("confidence", "low")
    data.setdefault("evidence", "")
    data.setdefault("sourceUrl", "")
    data.setdefault("sourceDate", "")
    data.setdefault("recencyMultiplier", 1.0)
    return data


def _build_search_query(member_name: str, state: str, policy_id: int) -> str:
    policy_context = _policy_context(policy_id)
    terms = policy_context.get("search_terms") or POLICY_SEARCH_TERMS[policy_id]
    terms_str = " OR ".join(f'"{term}"' for term in terms)
    canonical_domains = sorted(_policy_canonical_domains(policy_id))
    domain_terms = " OR ".join(f"site:{domain}" for domain in canonical_domains)
    suffix = f" ({domain_terms})" if domain_terms else ""
    return f'"{member_name}" {state} ({terms_str}){suffix}'


def _strip_html(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(STRIP_TAGS_RE.sub(" ", html or ""))).strip()


def _html_to_lines(html: str) -> list[str]:
    with_breaks = BLOCK_BREAK_RE.sub("\n", html or "")
    text = unescape(STRIP_TAGS_RE.sub(" ", with_breaks))
    return [
        cleaned
        for raw_line in text.splitlines()
        if (cleaned := re.sub(r"\s+", " ", raw_line).strip())
    ]


def _member_heading_match(text: str, member_name: str, state: str) -> bool:
    normalized = text.lower()
    parts = member_name.split()
    if not parts:
        return False
    last_name = parts[-1].lower()
    first_name = parts[0].lower()
    state_fragment = f"-{state.lower()})"
    return (
        (last_name in normalized and (first_name in normalized or state_fragment in normalized))
        or normalized.startswith(f"senator {member_name.lower()}")
        or normalized.startswith(f"representative {member_name.lower()}")
        or normalized.startswith(f"congressman {member_name.lower()}")
        or normalized.startswith(f"congresswoman {member_name.lower()}")
    )


def _looks_like_member_heading(text: str) -> bool:
    lowered_text = text.lower()
    return (
        lowered_text.startswith(("senator ", "representative ", "rep. ", "congressman ", "congresswoman "))
        and bool(re.search(r"\([a-z\s.-]*-[a-z]{2}\)$", lowered_text))
    )


@lru_cache(maxsize=16)
def _fetch_issue_source_html(url: str) -> str:
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.text


def _load_issue_source_content(source: dict[str, str]) -> str:
    try:
        return _fetch_issue_source_html(source["url"])
    except Exception as exc:
        cache_path = source.get("cache_path")
        if cache_path:
            path = Path(cache_path)
            if path.exists():
                logger.warning("Issue-source fetch failed for %s: %s. Using cached copy at %s.", source["url"], exc, cache_path)
                return path.read_text()
        raise


def _extract_member_section_from_issue_page(html: str, member_name: str, state: str) -> list[str]:
    lines = _html_to_lines(html)
    start_index = next((i for i, line in enumerate(lines) if _member_heading_match(line, member_name, state)), None)
    if start_index is None:
        return []

    collected: list[str] = []
    for line in lines[start_index:start_index + 12]:
        if collected and _looks_like_member_heading(line) and not _member_heading_match(line, member_name, state):
            break
        collected.append(line)
    return collected


def _make_issue_source_item(
    *,
    member_name: str,
    state: str,
    policy_id: int,
    member_website: Optional[str] = None,
) -> Optional[dict]:
    canonical_domains = _policy_canonical_domains(policy_id)
    for source in _policy_authoritative_sources(policy_id):
        try:
            html = _load_issue_source_content(source)
        except Exception as exc:
            logger.warning("Issue-source fetch failed for %s: %s", source["url"], exc)
            continue

        paragraphs = _extract_member_section_from_issue_page(html, member_name, state)
        if not paragraphs:
            continue

        summary = paragraphs[1] if len(paragraphs) > 1 else paragraphs[0]
        if len(summary) > 420:
            summary = summary[:417].rstrip() + "..."

        return make_evidence_item(
            direction=source.get("direction", "support"),
            summary=summary,
            evidence_type="issue_page",
            evidence_source="issue_organization",
            scope="issue",
            source_url=source["url"],
            member_website=member_website,
            quality="issue_specific_source",
            source_label=source["label"],
            canonical_source_domains=canonical_domains,
            metadata={
                "source_kind": "canonical_issue_page",
                "policy_id": policy_id,
            },
        )

    return None


def _infer_evidence_source(position: str, evidence: Optional[str]) -> str:
    if position in {"no_evidence", "insufficient_evidence"} or not evidence:
        return "no_evidence"
    lowered = evidence.lower()
    if lowered.startswith("voted"):
        return "bill_vote"
    if lowered.startswith("sponsored") or lowered.startswith("cosponsored"):
        return "cosponsorship"
    return "official_statement"


def enrich_policy(
    member_name: str,
    state: str,
    policy_id: int,
    dry_run: bool = False,
    client: Optional[anthropic.Anthropic] = None,
    today: Optional[date] = None,
) -> dict:
    if today is None:
        today = date.today()

    policy_name = POLICY_NAMES[policy_id]
    plus_score = POLICY_PLUS_SCORES[policy_id]
    minus_score = POLICY_MINUS_SCORES[policy_id]
    search_query = _build_search_query(member_name, state, policy_id)

    if dry_run:
        result = _no_evidence_stub(policy_id, policy_name)
        result.update({
            "searchQuery": search_query,
            "inputTokens": 0,
            "outputTokens": 0,
            "_dry_run": True,
        })
        return result

    if client is None:
        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    user_prompt = USER_PROMPT_TEMPLATE.format(
        member_name=member_name,
        state=state,
        policy_id=policy_id,
        policy_name=policy_name,
        what_counts=POLICY_WHAT_COUNTS[policy_id],
        plus_score=plus_score,
        minus_score=minus_score,
        search_query=search_query,
        authoritative_sources=_format_authoritative_sources(policy_id),
        today_date=today.isoformat(),
    )

    try:
        response = client.messages.create(
            model="claude-sonnet-4-5-20251001",
            max_tokens=1024,
            tools=[{
                "type": "web_search_20250305",
                "name": "web_search",
                "max_uses": 3,
            }],
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
    except Exception as exc:
        logger.warning("Web search API call failed for policy %d: %s", policy_id, exc)
        result = _no_evidence_stub(policy_id, policy_name)
        result.update({
            "searchQuery": search_query,
            "inputTokens": 0,
            "outputTokens": 0,
            "_error": str(exc),
        })
        return result

    text_content = ""
    for block in response.content:
        if getattr(block, "type", None) == "text":
            text_content += block.text

    result = _parse_grader_response(text_content, policy_id, policy_name)
    result = _enforce_sufficiency(result, plus_score, minus_score, today)
    result["searchQuery"] = search_query
    result["inputTokens"] = response.usage.input_tokens
    result["outputTokens"] = response.usage.output_tokens
    return result


def _make_web_evidence_item(result: dict, member_website: Optional[str] = None) -> Optional[dict]:
    classification = result.get("classification")
    if classification not in {"clear_support", "clear_opposition"}:
        return None

    evidence = result.get("evidence", "")
    source_url = result.get("sourceUrl") or None
    source_date = result.get("sourceDate") or None
    policy_id = int(result.get("policyId", 0) or 0)
    quality = infer_source_quality(
        evidence_source="web_search",
        source_url=source_url,
        member_website=member_website,
        evidence=evidence,
        canonical_source_domains=_policy_canonical_domains(policy_id),
    )
    if quality == "tertiary":
        return None

    evidence_source = "official_statement"
    evidence_type = "official_statement"
    if quality == "issue_specific_source":
        evidence_source = "issue_organization"
        evidence_type = "issue_page"
    elif quality != "official_record":
        evidence_source = "news_report"
        evidence_type = "report"

    return make_evidence_item(
        direction="support" if classification == "clear_support" else "oppose",
        summary=evidence,
        evidence_type=evidence_type,
        evidence_source=evidence_source,
        scope="issue",
        source_url=source_url,
        source_date=source_date,
        member_website=member_website,
        quality=quality,
        canonical_source_domains=_policy_canonical_domains(policy_id),
    )


def enrich_member(
    member_id: str,
    member_name: str,
    state: str,
    policy_scores: list[dict],
    member_website: Optional[str] = None,
    dry_run: bool = False,
    client: Optional[anthropic.Anthropic] = None,
    today: Optional[date] = None,
) -> tuple[list[dict], dict]:
    if today is None:
        today = date.today()

    for ps in policy_scores:
        if "evidence_source" not in ps:
            ps["evidence_source"] = _infer_evidence_source(ps.get("position", "no_evidence"), ps.get("evidence"))
        ps.setdefault("issue_stance", STANCE_INSUFFICIENT if ps.get("position") in {"no_evidence", "insufficient_evidence"} else ps.get("position"))
        ps.setdefault("proposal_stance", ps.get("issue_stance", STANCE_INSUFFICIENT))
        ps.setdefault("evidence_items", [])
        ps.setdefault("stance_details", {
            "issue_stance": ps.get("issue_stance", STANCE_INSUFFICIENT),
            "proposal_stance": ps.get("proposal_stance", STANCE_INSUFFICIENT),
            "confidence": ps.get("confidence", "low"),
            "support_weight": 0.0,
            "oppose_weight": 0.0,
            "has_contradiction": False,
            "summary": [],
            "dominant_evidence_summary": ps.get("evidence"),
            "reason": ps.get("evidence") or "Insufficient reliable evidence.",
        })
        ps.setdefault("source_url", "")
        ps.setdefault("source_date", "")

    eligible = [
        ps for ps in policy_scores
        if ps.get("score", 0) == 0 and ps.get("position", "no_evidence") in {"no_evidence", "mixed", "insufficient_evidence"}
    ]

    if dry_run:
        return (
            policy_scores,
            {"total_input": 0, "total_output": 0, "policies_searched": len(eligible)},
        )

    scores_by_policy = {ps["policy_id"]: ps for ps in policy_scores}
    total_input = 0
    total_output = 0
    api_key_available = bool(os.environ.get("ANTHROPIC_API_KEY"))

    for ps in eligible:
        policy_id = ps["policy_id"]
        item = _make_issue_source_item(
            member_name=member_name,
            state=state,
            policy_id=policy_id,
            member_website=member_website,
        )
        if item is None:
            continue

        entry = scores_by_policy[policy_id]
        aggregated = aggregate_evidence(
            entry.get("evidence_items", []) + [item],
            plus_score=POLICY_PLUS_SCORES[policy_id],
            minus_score=POLICY_MINUS_SCORES[policy_id],
            policy_name=POLICY_NAMES[policy_id],
            today=today,
        )

        entry["score"] = aggregated["score"]
        entry["position"] = aggregated["position"]
        entry["issue_stance"] = aggregated["stance_details"]["issue_stance"]
        entry["proposal_stance"] = aggregated["stance_details"]["proposal_stance"]
        entry["evidence"] = aggregated["evidence"]
        entry["sources"] = aggregated["sources"]
        entry["confidence"] = aggregated["confidence"]
        entry["evidence_source"] = aggregated["evidence_source"]
        entry["source_url"] = aggregated["source_url"] or ""
        entry["source_date"] = aggregated["source_date"] or ""
        entry["evidence_items"] = aggregated["evidence_items"]
        entry["stance_details"] = aggregated["stance_details"]
        entry["stance_label"] = aggregated["stance_label"]
        entry["confidence_score"] = aggregated["confidence_score"]
        entry["rationale"] = aggregated["rationale"]
        entry["contradiction_notes"] = aggregated["contradiction_notes"]

    if client is None and not api_key_available:
        return (
            list(scores_by_policy.values()),
            {"total_input": 0, "total_output": 0, "policies_searched": len(eligible)},
        )

    for ps in eligible:
        policy_id = ps["policy_id"]
        if scores_by_policy[policy_id].get("position") not in {"no_evidence", "mixed", "insufficient_evidence"} or scores_by_policy[policy_id].get("score", 0) != 0:
            continue
        if client is None:
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not api_key:
                logger.info("Skipping live web search for policy %s because ANTHROPIC_API_KEY is not set.", policy_id)
                continue
            client = anthropic.Anthropic(api_key=api_key)
        result = enrich_policy(
            member_name=member_name,
            state=state,
            policy_id=policy_id,
            dry_run=False,
            client=client,
            today=today,
        )
        total_input += result.get("inputTokens", 0)
        total_output += result.get("outputTokens", 0)

        item = _make_web_evidence_item(result, member_website=member_website)
        if item is None:
            continue

        entry = scores_by_policy[policy_id]
        aggregated = aggregate_evidence(
            entry.get("evidence_items", []) + [item],
            plus_score=POLICY_PLUS_SCORES[policy_id],
            minus_score=POLICY_MINUS_SCORES[policy_id],
            policy_name=POLICY_NAMES[policy_id],
            today=today,
        )

        entry["score"] = aggregated["score"]
        entry["position"] = aggregated["position"]
        entry["issue_stance"] = aggregated["stance_details"]["issue_stance"]
        entry["proposal_stance"] = aggregated["stance_details"]["proposal_stance"]
        entry["evidence"] = aggregated["evidence"]
        entry["sources"] = aggregated["sources"]
        entry["confidence"] = aggregated["confidence"]
        entry["evidence_source"] = aggregated["evidence_source"]
        entry["source_url"] = aggregated["source_url"] or ""
        entry["source_date"] = aggregated["source_date"] or ""
        entry["evidence_items"] = aggregated["evidence_items"]
        entry["stance_details"] = aggregated["stance_details"]
        entry["stance_label"] = aggregated["stance_label"]
        entry["confidence_score"] = aggregated["confidence_score"]
        entry["rationale"] = aggregated["rationale"]
        entry["contradiction_notes"] = aggregated["contradiction_notes"]

    return (
        list(scores_by_policy.values()),
        {"total_input": total_input, "total_output": total_output, "policies_searched": len(eligible)},
    )
