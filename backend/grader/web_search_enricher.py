"""
Web search enrichment pass for the political dashboard grading pipeline.

Fills zero-scored policy entries with advocacy evidence from web search
(op-eds, floor statements, press releases, interviews). This is a fallback
enrichment step — it never overwrites a bill-based score, only fills 0s.

Auto-disqualifier gate is completely off-limits. This module only touches
economic policy scores where score == 0 and position == "no_evidence".
"""

import json
import logging
import os
from datetime import date, datetime
from typing import Optional

import anthropic

from backend.grader.prompts.web_search_grader import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Policy data maps (locked at rubric v1.0)
# ---------------------------------------------------------------------------

POLICY_SEARCH_TERMS: dict[int, list[str]] = {
    1: ["carbon tax", "carbon pricing", "price on carbon"],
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

# Point values from rubric v1.0 (locked)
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
    1: "Explicit support for a price on carbon — not vague 'climate action' or cap-and-trade only",
    2: "Explicit opposition to rent ceilings — not just silence on the issue",
    3: "Opposes broad tariffs; does not use 'jobs' as blanket excuse for protectionism",
    4: "Supports upzoning, by-right permitting, reducing parking minimums, opposing exclusionary zoning",
    5: "Supports road pricing, tolling, urban access charges, or VMT-based taxation",
    6: "Willing to reform or eliminate the mortgage interest deduction",
    7: "Supports streamlining environmental review, reducing permitting timelines for clean energy/infrastructure",
    8: "H-1B expansion, skilled visa reform, increasing legal labor market pathways — not just DACA/humanitarian",
    9: "Supports reducing unnecessary licensing barriers to employment",
    10: "Willing to cut ag subsidies or oppose industry-specific bailouts/carve-outs",
    11: "Supports taxing negative externalities beyond just carbon",
    12: "Prefers wage subsidies to minimum wage hikes as primary poverty intervention",
    13: "Support for shifting property tax burden toward land value; LVT-adjacent bill co-sponsorship",
    14: "Federal cannabis legalization; harm-reduction framework over criminalization",
    15: "Co-sponsorship or public support for direct cash transfers as primary social policy",
    16: "Ending mandatory minimums, reducing incarceration, police accountability",
    17: "Strong support for NIH, NSF, ARPA-E, basic research funding",
    18: "Open to income-based targeting for some transfer programs",
    19: "Housing, energy permitting, telecom — not blanket deregulation",
    20: "Supports charter expansion — not religious vouchers",
}

VALID_CLASSIFICATIONS = frozenset({"clear_support", "clear_opposition", "ambiguous", "no_evidence"})


# ---------------------------------------------------------------------------
# Recency weighting
# ---------------------------------------------------------------------------

def _recency_multiplier(source_date_str: str, today: date) -> float:
    """Return recency multiplier: 2.0 (≤2yr), 1.0 (2–6yr), 0.5 (>6yr)."""
    if not source_date_str:
        return 1.0
    try:
        source_date = datetime.strptime(source_date_str, "%Y-%m-%d").date()
        years_ago = (today - source_date).days / 365.25
        if years_ago <= 2:
            return 2.0
        elif years_ago <= 6:
            return 1.0
        else:
            return 0.5
    except ValueError:
        return 1.0


# ---------------------------------------------------------------------------
# Sufficiency enforcement — runs in code, never trusts model output alone
# ---------------------------------------------------------------------------

def _enforce_sufficiency(
    result: dict,
    plus_score: int,
    minus_score: int,
    today: date,
) -> dict:
    """
    Hard-enforce sufficiency rules after parsing Claude's response.

    This is the code-level gate required by the build brief:
    - ambiguous or no_evidence → score = 0, regardless of what Claude returned
    - clear_support → score = round(plus_score * multiplier), always >= 0
    - clear_opposition → score = round(minus_score * multiplier), always <= 0
    - confidence is NEVER 'high' for web search evidence
    - unknown/invalid classification → treated as no_evidence

    Do NOT remove or bypass this function. It is the safety net that prevents
    a mis-classified Claude output from silently inflating or deflating scores.
    """
    classification = result.get("classification", "no_evidence")

    # Guard: unknown classification → no_evidence
    if classification not in VALID_CLASSIFICATIONS:
        result["classification"] = "no_evidence"
        result["score"] = 0
        result["confidence"] = "low"
        result["recencyMultiplier"] = 1.0
        return result

    multiplier = _recency_multiplier(result.get("sourceDate", ""), today)
    result["recencyMultiplier"] = multiplier

    # Enforce score by classification — the model cannot override this
    if classification in ("ambiguous", "no_evidence"):
        result["score"] = 0  # hard zero — ambiguous is not a partial positive

    elif classification == "clear_support":
        raw = int(round(plus_score * multiplier))
        result["score"] = max(raw, 0)  # support is never negative

    elif classification == "clear_opposition":
        raw = int(round(minus_score * multiplier))
        result["score"] = min(raw, 0)  # opposition is never positive

    # Web search evidence is never high-confidence
    if result.get("confidence") == "high":
        result["confidence"] = "medium"

    return result


# ---------------------------------------------------------------------------
# JSON parsing helpers
# ---------------------------------------------------------------------------

def _parse_grader_response(text: str, policy_id: int, policy_name: str) -> dict:
    """Extract and parse JSON from Claude's text response."""
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}") + 1

    if start == -1 or end == 0:
        logger.warning("No JSON found in grader response for policy %d", policy_id)
        return _no_evidence_stub(policy_id, policy_name)

    try:
        data = json.loads(text[start:end])
    except json.JSONDecodeError as exc:
        logger.warning("JSON parse error for policy %d: %s", policy_id, exc)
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


# ---------------------------------------------------------------------------
# Single-policy enrichment
# ---------------------------------------------------------------------------

def _build_search_query(member_name: str, state: str, policy_id: int) -> str:
    terms = POLICY_SEARCH_TERMS[policy_id][:3]
    terms_str = " OR ".join(f'"{t}"' for t in terms)
    return f'"{member_name}" {state} ({terms_str})'


def enrich_policy(
    member_name: str,
    state: str,
    policy_id: int,
    dry_run: bool = False,
    client: Optional[anthropic.Anthropic] = None,
    today: Optional[date] = None,
) -> dict:
    """
    Run a web search for a single member + policy and return a classification dict.

    Returns a dict matching the web_search_grader output schema. On dry_run=True,
    returns a stub with the search query that would have been used.

    The sufficiency test is enforced in code via _enforce_sufficiency() — the model
    output alone is never trusted for score assignment.
    """
    if today is None:
        today = date.today()

    policy_name = POLICY_NAMES[policy_id]
    plus_score = POLICY_PLUS_SCORES[policy_id]
    minus_score = POLICY_MINUS_SCORES[policy_id]
    search_query = _build_search_query(member_name, state, policy_id)

    if dry_run:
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
            "searchQuery": search_query,
            "inputTokens": 0,
            "outputTokens": 0,
            "_dry_run": True,
        }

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
        stub = _no_evidence_stub(policy_id, policy_name)
        stub["searchQuery"] = search_query
        stub["inputTokens"] = 0
        stub["outputTokens"] = 0
        stub["_error"] = str(exc)
        return stub

    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens
    logger.info(
        "  Policy %d (%s): %d in / %d out tokens",
        policy_id, policy_name, input_tokens, output_tokens,
    )

    # Extract the final text block (after any tool_use / tool_result blocks)
    text_content = ""
    for block in response.content:
        if hasattr(block, "type") and block.type == "text":
            text_content += block.text

    result = _parse_grader_response(text_content, policy_id, policy_name)

    # Hard-enforce sufficiency test in code — never trust model output alone
    result = _enforce_sufficiency(result, plus_score, minus_score, today)

    result["searchQuery"] = search_query
    result["inputTokens"] = input_tokens
    result["outputTokens"] = output_tokens

    return result


# ---------------------------------------------------------------------------
# Member-level enrichment
# ---------------------------------------------------------------------------

def _infer_evidence_source(position: str, evidence: str) -> str:
    """
    Infer evidence_source from the evidence string produced by engine.py.
    Used to back-fill the field for existing bill-based scores.
    """
    if position == "no_evidence" or not evidence:
        return "no_evidence"
    ev = evidence.lower()
    if ev.startswith("voted"):
        return "bill_vote"
    if ev.startswith("sponsored") or ev.startswith("cosponsored"):
        return "cosponsorship"
    return "floor_statement"


def enrich_member(
    member_id: str,
    member_name: str,
    state: str,
    policy_scores: list[dict],
    dry_run: bool = False,
    client: Optional[anthropic.Anthropic] = None,
    today: Optional[date] = None,
) -> tuple[list[dict], dict]:
    """
    Run enrichment for all zero-scored policies for a member.

    Args:
        member_id:     Member ID (for logging only).
        member_name:   Full name used in search queries.
        state:         Two-letter state abbreviation.
        policy_scores: Current policy scores from the ProPublica/GovTrack pass.
                       Each entry is a dict with keys: policy_id, score, position,
                       evidence, sources, confidence.
        dry_run:       If True, print planned searches without calling the API.
        client:        Anthropic client (created from env if not provided).
        today:         Reference date for recency weighting (defaults to today).

    Returns:
        (updated_scores, token_summary)
        - updated_scores: Same list with web_search entries filled in and
          evidence_source back-filled for all entries.
        - token_summary: {total_input, total_output, policies_searched}

    Invariants upheld here:
    - Never modifies entries where score != 0 (bill-based scores are untouched)
    - ambiguous and no_evidence classifications always produce score = 0
    - Negative scores only assigned on clear_opposition (explicit opposition)
    - Auto-disqualifier gate is never touched
    """
    if today is None:
        today = date.today()

    # Back-fill evidence_source for all existing entries before enrichment
    for ps in policy_scores:
        if "evidence_source" not in ps:
            ps["evidence_source"] = _infer_evidence_source(
                ps.get("position", "no_evidence"),
                ps.get("evidence", "") or "",
            )
        ps.setdefault("source_url", "")
        ps.setdefault("source_date", "")

    # Identify eligible policies: score == 0 AND position == "no_evidence"
    zero_policies = [
        ps for ps in policy_scores
        if ps.get("score", 0) == 0 and ps.get("position", "no_evidence") == "no_evidence"
    ]

    policies_searched = len(zero_policies)

    if dry_run:
        print(
            f"  [DRY RUN] {member_name} ({state}): "
            f"{policies_searched} zero-scored policies would be searched:"
        )
        for ps in zero_policies:
            pid = ps["policy_id"]
            query = _build_search_query(member_name, state, pid)
            print(f"    Policy {pid:>2}: {POLICY_NAMES.get(pid, '?')}")
            print(f"             query: {query}")
        return (
            policy_scores,
            {"total_input": 0, "total_output": 0, "policies_searched": policies_searched},
        )

    if client is None:
        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    scores_by_policy = {ps["policy_id"]: ps for ps in policy_scores}
    total_input = 0
    total_output = 0

    for ps in zero_policies:
        pid = ps["policy_id"]
        result = enrich_policy(
            member_name=member_name,
            state=state,
            policy_id=pid,
            dry_run=False,
            client=client,
            today=today,
        )

        total_input += result.get("inputTokens", 0)
        total_output += result.get("outputTokens", 0)

        classification = result["classification"]

        if classification in ("clear_support", "clear_opposition"):
            entry = scores_by_policy[pid]
            entry["score"] = result["score"]
            entry["position"] = "supports" if classification == "clear_support" else "opposes"
            entry["evidence"] = result.get("evidence", "")
            entry["sources"] = [result["sourceUrl"]] if result.get("sourceUrl") else []
            entry["confidence"] = result.get("confidence", "low")
            entry["evidence_source"] = "web_search"
            entry["source_url"] = result.get("sourceUrl", "")
            entry["source_date"] = result.get("sourceDate", "")
        elif classification == "ambiguous":
            # Score stays 0; log but don't update evidence_source
            logger.debug(
                "Policy %d ambiguous for %s: %s",
                pid, member_name, result.get("evidence", "")[:120],
            )
        # no_evidence: leave entry unchanged (evidence_source = 'no_evidence' already set)

    logger.info(
        "%s (%s): enriched %d/%d policies — %d in / %d out tokens",
        member_name, state,
        sum(
            1 for ps in zero_policies
            if scores_by_policy[ps["policy_id"]].get("evidence_source") == "web_search"
        ),
        policies_searched,
        total_input,
        total_output,
    )

    return (
        list(scores_by_policy.values()),
        {"total_input": total_input, "total_output": total_output, "policies_searched": policies_searched},
    )
