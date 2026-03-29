# Claude Code Build Brief — Step 4 Patch v2: Add S.1655 to Healthcare Disqualifier

## The problem
Disqualifier 5 (Universal healthcare) in `data/disqualifier_mapping.json` has ONLY House bills:
- hr3421-118 (Medicare for All Act — House)
- hr1976-117 (Medicare for All Act of 2021 — House)

This means all 47 senators auto-fail. The Senate companion bill exists: **S.1655-118** (Medicare for All Act, introduced by Sanders).

## The fix — 3 steps, do them in order

### Step 1: Add S.1655-118 to disqualifier_mapping.json

Open `data/disqualifier_mapping.json`. In the `"5"` entry (Universal healthcare), add this bill to the `bills` array:
```json
{
  "bill_id": "s1655-118",
  "title": "Medicare for All Act",
  "congress": 118,
  "type": "s",
  "number": "1655",
  "signal": "support",
  "weight": "primary"
}
```

Also search Congress.gov API for other Senate public option bills and add any you find:
- Search: "Medicare-X" in Senate bills (118th and 117th)
- Search: "public option" in Senate bills (118th and 117th)
- Search: "Choose Medicare" in Senate bills

Add any valid results as secondary weight bills.

### Step 2: Fetch cosponsorship data for S.1655-118

Call the Congress.gov API:
`GET https://api.congress.gov/v3/bill/118/s/1655/cosponsors?limit=250&api_key=KEY`

Add the result to `data/cosponsorships.json` under the key `"s1655-118"`.

Do the same for any other new Senate bills added in Step 1.

### Step 3: Re-run the grader

```bash
python scripts/grade_members.py
```

### Step 4: Print before/after comparison

After re-grading, print:
```
BEFORE: 74 passed, 190 disqualified, healthcare failures: 160
AFTER:  X passed, X disqualified, healthcare failures: X
Senators now passing healthcare: X/47
```

Save updated `data/grading_report.txt`.

## Success criteria
- `data/disqualifier_mapping.json` disqualifier 5 has at least one Senate bill (s1655-118)
- `data/cosponsorships.json` has an entry for `s1655-118`
- Disqualified count drops below 190
- Healthcare failure count drops below 160
