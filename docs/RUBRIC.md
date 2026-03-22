# Scoring Rubric — v1.0

> **Last updated:** 2026-03-22
> **Status:** Finalized for initial grading pipeline

## Overview

This rubric scores active U.S. Democratic members of Congress on alignment with economist-consensus policy positions. The goal: identify market-friendly, socially progressive politicians — the libertarian-left (Georgist, YIMBY, pro-carbon-tax) who are unambiguously progressive on social issues.

**Two-step scoring:**
1. **Auto-disqualifier gate** — binary pass/fail on table-stakes progressive positions
2. **Economic scoring** — flat +/0/– points on 20 policies, weighted by economist consensus strength × political signal value

---

## Step 1 — Auto-Disqualifier Gate (Pass/Fail)

Any single failure = ❌ flag. The candidate is still scored numerically but permanently flagged as disqualified. These carry **zero points** — they are binary eligibility checks, not score contributors.

| Condition | What triggers failure |
|---|---|
| Party affiliation | Is Republican or caucuses with GOP |
| Trans rights | Opposes or hedges on trans rights |
| Same-sex marriage | Opposes or hedges on same-sex marriage |
| Abortion rights | Opposes or hedges on abortion rights (post-2015 positions) |
| Universal healthcare | Opposes both single payer and robust public option |
| Voting rights | Voted against major voting rights legislation |

**Design rationale:** These are table-stakes liberal positions. Failing any one means the politician is outside the target population for this dashboard. The gate exists so economic scoring isn't wasted on candidates who fail the social baseline.

---

## Step 2 — Economic Scoring (+/0/– Flat Points)

The entire numeric score. Each policy is scored independently:
- **+** = Supports the position (via voting record, co-sponsorship, or documented public statement)
- **0** = No evidence found (never penalized for data gaps)
- **–** = Actively opposes the position

Negatives are **asymmetric**: high-consensus positions carry heavier penalties for opposition than moderate-consensus ones.

### Scoring Methodology

| Evidence type | Weight |
|---|---|
| Voting record | Highest — explicit on-record position |
| Bill co-sponsorship | Strong secondary signal |
| Floor statements / committee work | Tertiary |
| Public statements (documented) | Lowest — only if no vote/bill evidence |

**Recency weighting:**
- Last 2 years: 2× weight
- 2–6 years ago: 1× weight
- Older than 6 years: 0.5× weight

**Conflict resolution:** When stated position conflicts with voting record, the voting record wins. The conflict is flagged in the evidence notes.

### Policy Table

| # | Policy | + | 0 | – | Econ. Consensus | What counts as support |
|---|---|---|---|---|---|---|
| 1 | Carbon tax / carbon pricing | +8 | 0 | –4 | ~97% (IGM) | Explicit support for a price on carbon — not vague "climate action" or cap-and-trade only |
| 2 | Oppose rent control | +8 | 0 | –6 | ~95% (IGM) | Explicit opposition to rent ceilings — not just silence on the issue |
| 3 | Free trade / oppose protectionism | +8 | 0 | –6 | ~96% (IGM) | Opposes broad tariffs; does not use "jobs" as blanket excuse for protectionism. Jones Act reform counts as bonus evidence. |
| 4 | YIMBY / zoning reform | +7 | 0 | –4 | ~92% (housing econ) | Supports upzoning, by-right permitting, reducing parking minimums, opposing exclusionary zoning. Mixed-use support captured here. |
| 5 | Congestion pricing | +6 | 0 | –3 | ~85% (IGM) | Supports road pricing, tolling, urban access charges, or VMT-based taxation |
| 6 | Oppose mortgage interest deduction | +6 | 0 | –2 | ~90% (IGM) | Willing to reform or eliminate the MID |
| 7 | Permitting reform (NEPA/energy/infrastructure) | +5 | 0 | –3 | ~80–85% (expert) | Supports streamlining environmental review, reducing permitting timelines for clean energy/infrastructure. Distinct from YIMBY (housing) and deregulation (broad). |
| 8 | Immigration expansion (economic pathways) | +5 | 0 | –4 | ~96% (IGM + AEA) | H-1B expansion, skilled visa reform, increasing legal labor market pathways — not just DACA/humanitarian |
| 9 | Oppose occupational licensing overreach | +5 | 0 | –3 | ~95% (Brookings/AEA) | Supports reducing unnecessary licensing barriers to employment |
| 10 | Oppose farm subsidies / corporate welfare | +5 | 0 | –3 | ~85% (AEA) | Willing to cut ag subsidies or oppose industry-specific bailouts/carve-outs |
| 11 | Pigouvian taxes (pollution levies, sugar tax) | +5 | 0 | –2 | ~90% (IGM) | Supports taxing negative externalities beyond just carbon |
| 12 | EITC / wage subsidy over mandates | +5 | 0 | –2 | ~88% (AEA) | Prefers wage subsidies to minimum wage hikes as primary poverty intervention |
| 13 | Land value tax (Georgism) | +4 | 0 | –1 | ~82% (theoretical) | Support for shifting property tax burden toward land value; LVT-adjacent bill co-sponsorship |
| 14 | Drug decriminalization / legalization | +4 | 0 | –2 | ~80% (expert) | Federal cannabis legalization; harm-reduction framework over criminalization |
| 15 | UBI / negative income tax / cash transfers | +4 | 0 | –1 | ~70% (mixed) | Co-sponsorship or public support for direct cash transfers as primary social policy |
| 16 | Criminal justice reform | +3 | 0 | –2 | ~75% (expert) | Ending mandatory minimums, reducing incarceration, police accountability |
| 17 | Public R&D investment | +3 | 0 | –2 | ~75% (AEA) | Strong support for NIH, NSF, ARPA-E, basic research funding |
| 18 | Means-testing for entitlements | +3 | 0 | –1 | ~65% (AEA) | Open to income-based targeting for some transfer programs |
| 19 | Sector-specific deregulation | +3 | 0 | –1 | varies | Housing, energy permitting, telecom — not blanket deregulation |
| 20 | Charter school openness | +2 | 0 | –1 | ~60% (IGM) | Supports charter expansion — not religious vouchers |

### Score Ranges

| Metric | Value |
|---|---|
| Maximum possible | +94 (all 20 policies supported) |
| Minimum possible | –50 (all 20 policies opposed) |
| Realistic ceiling | ~45–55 (best-case Dem, many 0s) |
| Typical Dem | ~10–25 (most positions unscored) |

### Grade Bands

| Grade | Range | Meaning |
|---|---|---|
| A+ | 50+ | True unicorn — deeply aligned with economist consensus |
| A | 40–49 | Excellent alignment |
| B | 28–39 | Strong, some gaps |
| C | 15–27 | Conventional Democrat |
| D | 1–14 | Minimal alignment |
| F | 0 or below | Actively misaligned with economist consensus |
| ❌ | Any score | Failed social baseline gate (score shown but flagged) |

---

## Data Sources

| Source | What it provides | Access |
|---|---|---|
| ProPublica Congress API | Voting records, bill co-sponsorships, member info | Free, API key required |
| GovTrack API | Bill tracking, voting records | Free |
| OpenSecrets API | Donor data (regulatory capture detection) | Free tier available |
| VoteSmart / Ballotpedia | Position statements, background | Free |
| Member websites + news | Position statements | Claude-assisted scraping |

---

## Grading Pipeline Output Schema

```json
{
  "memberId": "string",
  "name": "string",
  "state": "string",
  "district": "string | null",
  "chamber": "house | senate",
  "disqualified": false,
  "disqualifierReasons": [],
  "economicScore": 0,
  "grade": "C",
  "policyBreakdown": [
    {
      "policyId": 1,
      "policy": "Carbon tax / carbon pricing",
      "score": 8,
      "maxScore": 8,
      "minScore": -4,
      "position": "supports | opposes | no_evidence",
      "evidence": "Co-sponsored H.R. XXXX (Energy Innovation Act)",
      "sources": ["https://..."],
      "confidence": "high | medium | low"
    }
  ],
  "overallConfidence": "high | medium | low",
  "lowConfidencePolicies": [],
  "statedVotedConflicts": [],
  "lastUpdated": "2026-03-22"
}
```

---

## Changelog

| Date | Change |
|---|---|
| 2026-03-22 | v1.0 — Initial rubric finalized. 20 economic policies, 6 auto-disqualifiers. Flat +/0/– scoring with asymmetric negatives. Social baseline is pure pass/fail gate with no point impact. |
