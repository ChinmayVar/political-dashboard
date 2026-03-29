# Claude Code Build Brief — Step 4: Grading Pipeline

## Context

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**Prerequisite:** Step 3 is complete — 264 Democrats loaded, 60 bills mapped across 20 policies, cosponsorship data for 59 bills (186 members with signals), 180 voting records.
**This step:** Build the grading pipeline that scores all 264 members against the rubric.
**Full rubric:** Read `docs/RUBRIC.md` — it has the complete scoring methodology, policy table, disqualifier list, grade bands, and JSON output schema.

## Key insight: scoring is deterministic, not AI

ALL scoring — both economic policies AND social baseline disqualifiers — can be done mechanically using cosponsorship and voting data. No LLM calls needed.

For each rubric item (economic or social), we map specific bills to it, then check whether members cosponsored or voted on those bills. Same logic, same data sources.

---

## Input data (from Step 3)

### `data/bill_mapping.json`
Maps each of the 20 policies to specific bills. Structure:
```json
{
  "1": {
    "policy": "Carbon tax / carbon pricing",
    "bills": [
      { "bill_id": "hr2307-118", "signal": "support", "weight": "primary" },
      { "bill_id": "s3491-118", "signal": "support", "weight": "secondary" }
    ]
  }
}
```
- `signal`: "support" means cosponsoring this bill = supports the policy. "oppose" means cosponsoring = opposes the policy.
- `weight`: "primary" = direct match. "secondary" = tangentially related.

### `data/cosponsorships.json`
For each bill, lists the sponsor and cosponsors by bioguide ID:
```json
{
  "hr2307-118": {
    "sponsor": "B001302",
    "cosponsors": ["R000103", "G000578", ...],
    "total_cosponsors": 5
  }
}
```

### `voting_records` table (SQLite)
Roll call vote positions: member_id, bill_id, vote_position (Yes/No/Not Voting).
Thin data (180 records) — cosponsorship is the primary signal.

### `policies` table (SQLite)
The 20 policies with plus_score and minus_score values.

---

## NEW: Task 0 — Build disqualifier bill mapping

### File: `data/disqualifier_mapping.json`

Before grading, create a mapping of specific bills to each of the 6 disqualifiers. This is the same pattern as `bill_mapping.json` but for the social baseline gate.

**Use the Congress.gov API to find and validate these bills.** Search for each, confirm the bill exists, and fetch its cosponsors (add them to `cosponsorships.json`).

### Script: `scripts/build_disqualifier_mapping.py`

This script should:
1. Search Congress.gov for the bills listed below
2. Validate they exist
3. Fetch cosponsorship data for each and append to `data/cosponsorships.json`
4. Write `data/disqualifier_mapping.json`

Structure:
```json
{
  "1": {
    "disqualifier": "Party affiliation",
    "check": "mechanical",
    "note": "Already filtered to Democrats — auto-pass"
  },
  "2": {
    "disqualifier": "Trans rights",
    "bills": [
      { "bill_id": "...", "signal": "support", "weight": "primary", "title": "..." }
    ],
    "pass_logic": "Passes if cosponsored ANY support bill. Fails if cosponsored ANY oppose bill. No evidence = FAILS (not assumed safe)."
  }
}
```

### Key bills to map per disqualifier:

**Disqualifier 2 — Trans rights:**
- Equality Act (HR 15 / S 5 in 118th, or prior Congress versions) — primary support signal
- Any anti-trans bills cosponsored = fail signal
- Search: "Equality Act", "transgender", "gender identity"

**Disqualifier 3 — Same-sex marriage:**
- Respect for Marriage Act (HR 8404-117) — had a roll call vote in both chambers in 2022, passed. This is the gold standard.
- Search: "Respect for Marriage", "same-sex marriage", "marriage equality"
- Check voting_records for this vote too

**Disqualifier 4 — Abortion rights (post-2015):**
- Women's Health Protection Act (HR 12 / S 701 in 118th, or prior versions) — primary support signal
- Search: "Women's Health Protection", "abortion", "reproductive rights"

**Disqualifier 5 — Universal healthcare:**
- Medicare for All Act (HR 3421 in 118th, or prior versions) — primary support signal
- Public option bills (e.g., Medicare-X, Choose Medicare Act) — also count as support
- Search: "Medicare for All", "public option", "universal healthcare", "Medicare-X"

**Disqualifier 6 — Voting rights:**
- John Lewis Voting Rights Advancement Act (HR 14 in 118th, or prior versions) — primary
- Freedom to Vote Act (S 2747-117) — primary
- For the People Act (HR 1-117) — had a roll call vote
- Search: "voting rights", "John Lewis", "Freedom to Vote", "For the People"

### Pass/fail logic for disqualifiers (IMPORTANT — different from economic scoring):

The social baseline is a FLOOR, not a spectrum. The logic is asymmetric and strict:

```
Disqualifier 1 (Party): Auto-pass — we already filtered to Democrats.

Disqualifiers 2-6:
  IF member cosponsored or voted YES on a SUPPORT bill → PASSES
  IF member cosponsored or voted YES on an OPPOSE bill → FAILS
  IF member voted NO on a SUPPORT bill → FAILS
  IF no evidence at all → "no_evidence" — flag for manual review, do NOT auto-pass
```

**CRITICAL: "no_evidence" ≠ pass.** Members without cosponsorship or voting signals on social baseline bills should NOT be auto-passed. They get:
- `passed = False`
- `evidence = "No cosponsorship or voting evidence found — manual review required"`
- This means they ARE flagged as disqualified until evidence is found

This is intentionally strict. The dashboard's target user wants to be sure someone is unambiguously progressive on social issues. Absence of evidence is not evidence of support.

**The `disqualified` flag in `member_scores`:**
- `disqualified = True` if ANY of the 6 checks has `passed = False`
- `disqualifier_reasons` = list of which checks failed (e.g., ["Trans rights — no evidence", "Abortion rights — no evidence"])

---

## Task 1: Deterministic scoring engine

### Script: `scripts/grade_members.py`

For each of the 264 members in the `members` table:

#### Step A — Auto-disqualifier checks (social baseline gate)

For each disqualifier (1-6) in `data/disqualifier_mapping.json`:

1. **Disqualifier 1 (Party):** All members in our DB are Democrats → `passed = True`, evidence = "Democrat"
2. **Disqualifiers 2-6:** Check `data/cosponsorships.json` and `voting_records` for mapped bills:
   - Found support signal → `passed = True`, evidence = "Cosponsored {bill title}" or "Voted Yes on {bill}"
   - Found oppose signal → `passed = False`, evidence = "Cosponsored {oppose bill}" or "Voted No on {support bill}"
   - No evidence → `passed = False`, evidence = "No cosponsorship or voting evidence found"

3. Store in `disqualifier_checks` table: member_id, disqualifier_id, passed, evidence, sources
4. Set `member_scores.disqualified = True` if ANY check has `passed = False`
5. Set `member_scores.disqualifier_reasons` = list of failed check names + reasons

#### Step B — Score each of the 20 economic policies

For each policy (1-20) in `data/bill_mapping.json`:
1. Get the list of bills mapped to that policy
2. For each bill, check if the member is a sponsor or cosponsor (from `data/cosponsorships.json`)
3. Also check if the member has a voting record on that bill (from `voting_records` table)
4. Determine the member's position:

**Position determination logic (in priority order):**

```
IF member voted on a relevant bill:
    IF bill.signal == "support" AND vote == "Yes" → position = "supports"
    IF bill.signal == "support" AND vote == "No" → position = "opposes"
    IF bill.signal == "oppose" AND vote == "Yes" → position = "opposes"
    IF bill.signal == "oppose" AND vote == "No" → position = "supports"

ELSE IF member cosponsored a relevant bill:
    IF bill.signal == "support" → position = "supports"
    IF bill.signal == "oppose" → position = "opposes"

ELSE:
    position = "no_evidence"
```

**Conflict resolution:** If a member has signals in BOTH directions for the same policy (e.g., cosponsored a pro-trade bill AND an anti-trade bill), flag the conflict in `stated_voted_conflicts` and use the most recent signal.

**Voting record beats cosponsorship.** If both exist for the same bill, voting record wins.

**Primary beats secondary.** When multiple bills give signals for the same policy, prefer "primary" weight bills.

5. Assign the score:
   - `position == "supports"` → score = policy.plus_score
   - `position == "opposes"` → score = policy.minus_score (negative int)
   - `position == "no_evidence"` → score = 0

6. Set confidence:
   - Voting record exists → "high"
   - Cosponsorship on primary bill → "high"
   - Cosponsorship on secondary bill only → "medium"
   - No evidence → "low"

7. Build evidence string:
   - "Cosponsored HR 2307 (Energy Innovation and Carbon Dividend Act)"
   - "Voted Yes on HR 3941 (FAST Act Road Usage Charge)"
   - "" (empty for no_evidence)

8. Store in `policy_scores` table:
   - member_id, policy_id, score, position, evidence, sources (list of bill URLs), confidence

#### Step C — Calculate aggregate score and store

```
economic_score = SUM(policy_scores.score) for all 20 policies
grade = score_to_grade(economic_score)  # uses backend/grader/utils.py
```

Upsert into `member_scores` table:
- `economic_score` = sum from above
- `grade` = from `score_to_grade()`
- `disqualified` = True if ANY disqualifier check failed (from Step A)
- `disqualifier_reasons` = list of failed check names
- `overall_confidence`:
  - "high" if >10 policies have high confidence
  - "medium" if >5 policies have high or medium confidence
  - "low" otherwise
- `low_confidence_policies` = list of policy names where confidence == "low" AND score != 0
- `stated_voted_conflicts` = list of any conflicts found in Step B
- `graded_at` = current timestamp

---

## Task 2: Grade distribution report

After grading all 264 members, print a summary:

```
=== GRADING COMPLETE ===
Total members graded: 264

Disqualifier results:
  Passed all checks: X/264
  Disqualified: X/264
  Most common failure: [disqualifier name] (X members)

Grade distribution (among non-disqualified):
  A+: X members
  A:  X members
  B:  X members
  C:  X members
  D:  X members
  F:  X members

Score range: min — max
Average score: X.X
Members with economic signals: X/264
Members with zero economic evidence (all 0s): X/264

Top 10 by score (non-disqualified):
  1. Name (State-District) — Score: XX, Grade: X
  ...

Top 10 by score (disqualified — score shown but flagged):
  1. Name (State-District) — Score: XX, Grade: X ❌ (reason)
  ...
```

Also save this report to `data/grading_report.txt`.

---

## Task 3: Verify API endpoints return scored data

After grading, start the backend and verify:

1. `GET /api/v1/stats` → `graded_count: 264`, non-empty `grade_distribution`, non-null `avg_score`, `disqualified_count > 0`
2. `GET /api/v1/members?sort=score` → Members sorted by score, top member has highest score
3. `GET /api/v1/members?disqualified=true` → Returns disqualified members
4. `GET /api/v1/members?disqualified=false` → Returns only clean members
5. `GET /api/v1/members/{bioguide_id}` for a top-scored member → Full policy breakdown with 20 entries + 6 disqualifier checks
6. `GET /api/v1/map` → State scores populated with averages

If any endpoint breaks with the new data, fix it.

---

## Files to create/modify

```
scripts/
├── build_disqualifier_mapping.py  # NEW: Task 0 — find disqualifier bills, fetch cosponsors
└── grade_members.py               # Tasks 1-2 — grade all members

data/
├── disqualifier_mapping.json      # NEW: disqualifier → bill mapping
├── cosponsorships.json            # UPDATED: add disqualifier bill cosponsors
└── grading_report.txt             # Summary output from Task 2

backend/grader/
└── engine.py                      # Scoring engine (importable module)
                                   # Contains: load_bill_mapping(), load_cosponsorships(),
                                   # load_disqualifier_mapping(), score_member(),
                                   # score_policy(), check_disqualifier(),
                                   # determine_position(), calculate_confidence()
```

The scoring logic should live in `backend/grader/engine.py` as an importable module, NOT all in the script. The script (`grade_members.py`) orchestrates: load data → check disqualifiers → score economic policies → store results → print report.

---

## Execution order

```bash
# 0. Build disqualifier mapping and fetch cosponsorship data for those bills
python scripts/build_disqualifier_mapping.py

# 1. Grade all members (disqualifiers + economic policies)
python scripts/grade_members.py

# 2. Start backend and verify
python -m backend.main
# Then hit the endpoints listed in Task 3
```

All scripts should be idempotent — re-running clears old scores and re-grades from scratch.

---

## Success criteria

1. All 264 members have rows in `member_scores` with economic_score and grade
2. All 264 members have 20 rows each in `policy_scores` (264 × 20 = 5,280 rows)
3. All 264 members have 6 rows each in `disqualifier_checks` (264 × 6 = 1,584 rows)
4. `disqualifier_checks` has real pass/fail data — NOT all passed by default
5. Some members ARE disqualified (expected: members with no social baseline cosponsorship data)
6. Grade distribution is plausible (expect mostly C/D/F with a few B's among non-disqualified)
7. Members with cosponsorship signals have non-zero scores
8. Members with no economic signals score 0 (grade F) — this is expected and correct
9. `GET /api/v1/members?sort=score` works and returns sorted results
10. `GET /api/v1/members?disqualified=false` returns only clean members
11. `GET /api/v1/members/{id}` returns full policy breakdown + disqualifier checks
12. `data/grading_report.txt` exists with the summary including disqualifier stats
13. `data/disqualifier_mapping.json` exists with bills mapped for all 6 disqualifiers

## Do NOT do
- Don't build the frontend dashboard pages yet (Steps 5-7)
- Don't modify the economic bill mapping or fetch new economic data
- Don't change the rubric policies or weights
- Don't auto-pass members on social baseline without evidence
