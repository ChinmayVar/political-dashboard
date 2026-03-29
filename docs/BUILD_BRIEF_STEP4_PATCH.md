# Claude Code Build Brief — Step 4 Patch: Fix Senate Healthcare Disqualifier

## Context

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**Problem:** The Universal Healthcare disqualifier (disqualifier 5) only has House bills (Medicare for All HR versions). All 47 senators auto-fail because there are no Senate bills to check against. This is a data gap, not intentional.
**Fix:** Add Senate healthcare bills to `data/disqualifier_mapping.json`, fetch their cosponsorship data, and re-run the grader.

---

## Task 1: Add Senate healthcare bills

Search Congress.gov API for these Senate bills and add them to disqualifier 5 in `data/disqualifier_mapping.json`:

- **Medicare for All Act** — Senate version (S. 1655-118 or whatever the 118th/119th number is)
- **Medicare-X Choice Act** — Senate bill for public option
- **CHOICE Act / Choose Medicare Act** — another public option vehicle
- **State Public Option Act** — if it exists in 118th/119th

Search terms: "Medicare for All" (Senate), "public option", "Medicare-X", "universal healthcare"

Also check: are there similar gaps in the OTHER disqualifiers for senators? Specifically:
- Disqualifier 2 (Trans rights) — does the Equality Act have a Senate version? If not, add one.
- Disqualifier 4 (Abortion) — does Women's Health Protection Act have a Senate version? If not, add one.
- Disqualifier 6 (Voting rights) — Freedom to Vote Act was a Senate bill, so this should be fine. Verify.

Fix ALL Senate gaps you find, not just healthcare.

## Task 2: Fetch cosponsorship data for new bills

For each new bill added to the disqualifier mapping:
1. Call Congress.gov API to fetch cosponsors
2. Append to `data/cosponsorships.json`
3. Respect the existing cache — don't re-fetch bills already in cosponsorships.json

## Task 3: Re-run the grader

```bash
python scripts/grade_members.py
```

This should be idempotent — it clears old scores and re-grades from scratch.

## Task 4: Print before/after comparison

After re-grading, print:
```
=== PATCH RESULTS ===
Before: 74 passed, 190 disqualified
After:  X passed, X disqualified

Disqualifier 5 (Healthcare):
  Before: X senators passed, X failed
  After:  X senators passed, X failed

Senators who changed from disqualified → passed:
  - Name (State) — now passes on: [list of disqualifiers]
  ...

Updated grade distribution (non-disqualified):
  A+: X | A: X | B: X | C: X | D: X | F: X

New top 10 (non-disqualified):
  1. Name (State) — Score: XX, Grade: X
  ...
```

Save updated report to `data/grading_report.txt`.

## Success criteria
1. `data/disqualifier_mapping.json` has Senate bills for disqualifier 5 (and any other gaps found)
2. Senators are no longer blanket-failing the healthcare check due to missing data
3. Disqualified count drops significantly (from 190)
4. All API endpoints still work
5. `data/grading_report.txt` updated with before/after comparison
