# Claude Code Build Brief — Step 3: Data Collection (Members + Voting Records)

## Context

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**Prerequisite:** Step 2 scaffold is complete — FastAPI backend, React frontend, SQLite DB with 20 policies + 6 disqualifiers seeded.
**This step:** Pull all current Democratic members of Congress into the database, fetch their voting records and bill cosponsorships, and store everything in SQLite.
**Full rubric:** Read `docs/RUBRIC.md` for the complete policy table and scoring methodology.

## CRITICAL: ProPublica Congress API is dead

ProPublica shut down their Congress API in July 2024. Do NOT use it. The build brief in `docs/BUILD_BRIEF_STEP2.md` references ProPublica — ignore those references. Use the replacement sources below.

---

## Data Sources (all free, all active as of March 2026)

### Source 1: `unitedstates/congress-legislators` (GitHub bulk data)
**What:** Complete roster of all current members of Congress in JSON
**URL:** `https://theunitedstates.io/congress-legislators/legislators-current.json`
**No API key needed** — direct download
**Fields we need:** bioguide_id (use as our member PK), first_name, last_name, state, district, party, chamber (derived from latest term type: "sen" or "rep")
**Photos:** `https://www.congress.gov/img/member/{bioguide_id}_200.jpg`

### Source 2: Congress.gov API (Library of Congress)
**What:** Bill data, cosponsorship, and legislative actions
**Base URL:** `https://api.congress.gov/v3/`
**API key:** Free, sign up at https://api.data.gov/signup/ — passed as `?api_key=KEY` query param
**Rate limit:** 5,000 requests/hour
**Key endpoints:**

| Endpoint | What it returns |
|---|---|
| `GET /member?currentMember=true&limit=250` | All current members with bioguide IDs |
| `GET /member/{bioguideId}/sponsored-legislation` | Bills a member has sponsored |
| `GET /member/{bioguideId}/cosponsored-legislation` | Bills a member has cosponsored |
| `GET /bill/{congress}/{type}/{number}` | Bill details including actions and votes |
| `GET /bill/{congress}/{type}/{number}/cosponsors` | All cosponsors of a bill |

### Source 3: House Clerk + Senate.gov (roll call vote XML)
**What:** Individual vote positions for every roll call vote
**House:** `https://clerk.house.gov/evs/{year}/roll{number}.xml`
**Senate:** `https://www.senate.gov/legislative/LIS/roll_call_votes/vote{congress}{session}/vote_{congress}_{session}_{number}.xml`
**No API key needed** — direct XML download
**Alternative:** Use the `unitedstates/congress` GitHub scrapers which parse these into JSON.

### Source 4: GovTrack.us (supplementary)
**What:** Cross-reference and ideology scores
**API:** `https://www.govtrack.us/api/v2/`
**No key needed**, but be polite with rate limiting

---

## Task 1: Pull all current Democratic members

### Script: `scripts/fetch_members.py`

1. Download `https://theunitedstates.io/congress-legislators/legislators-current.json`
2. Filter to `party == "Democrat"` (check the latest term's `party` field)
3. For each Democrat, extract:
   - `id.bioguide` → `members.id` (this is our primary key everywhere)
   - `name.first` → `members.first_name`
   - `name.last` → `members.last_name`
   - Latest term's `state` → `members.state`
   - Latest term's `district` → `members.district` (null for senators)
   - Latest term's `type` → `members.chamber` (map "sen" → "senate", "rep" → "house")
   - `"Democrat"` → `members.party`
   - `https://www.congress.gov/img/member/{bioguide}_200.jpg` → `members.photo_url`
   - Latest term's `url` → `members.website`
   - `True` → `members.in_office`
   - Latest term's `start` year → `members.congress_start_year` (use the earliest term start)
4. Upsert into the `members` table (update if bioguide already exists, insert if new)
5. Print summary: "Loaded {n} Democrats ({house} House, {senate} Senate)"

### Important notes:
- The JSON uses `terms[-1]` (last element) for the current/most recent term
- Independent senators who caucus with Democrats (e.g., Bernie Sanders, Angus King) have `party: "Independent"` — include them too (check if they caucus with Dems)
- Store the bioguide ID as the member PK — this is the universal ID used by Congress.gov, GovTrack, and all other sources

---

## Task 2: Build a bill mapping (rubric policies → specific bills)

### File: `data/bill_mapping.json`

Before we can score anyone, we need to know WHICH bills map to WHICH rubric policies. Create a JSON mapping file that Claude Code should populate with known relevant bills. This is a research task — for each of the 20 policies, identify 3-10 specific bills from the 118th and 119th Congress that are relevant.

Structure:
```json
{
  "1": {
    "policy": "Carbon tax / carbon pricing",
    "bills": [
      {
        "bill_id": "hr2307-118",
        "title": "Energy Innovation and Carbon Dividend Act",
        "congress": 118,
        "signal": "support",
        "weight": "primary"
      }
    ]
  }
}
```

For each bill entry:
- `bill_id`: Congress.gov format (e.g., "hr2307-118", "s1234-119")
- `signal`: "support" (cosponsoring = positive score) or "oppose" (cosponsoring = negative score)
- `weight`: "primary" (directly maps to policy) or "secondary" (tangentially related)

**How to find relevant bills:** Use the Congress.gov API to search by keyword:
`GET /bill/{congress}?query={keyword}&limit=50`

Search terms per policy (starting points):
1. Carbon tax → "carbon tax", "carbon pricing", "carbon dividend", "carbon fee"
2. Rent control → "rent control", "rent stabilization", "rent cap" (look for opposition)
3. Free trade → "tariff", "trade agreement", "Jones Act", "trade promotion"
4. YIMBY → "zoning reform", "housing supply", "YIMBY", "exclusionary zoning"
5. Congestion pricing → "congestion pricing", "road pricing", "VMT tax"
6. Mortgage interest deduction → "mortgage interest deduction", "MID reform"
7. Permitting reform → "NEPA reform", "permitting", "environmental review"
8. Immigration expansion → "H-1B", "immigration reform", "skilled worker visa"
9. Occupational licensing → "occupational licensing", "license reform"
10. Farm subsidies → "farm subsidy", "agricultural subsidy", "farm bill"
11. Pigouvian tax → "sugar tax", "soda tax", "pollution tax", "externality"
12. EITC → "earned income tax credit", "EITC expansion", "wage subsidy"
13. Land value tax → "land value tax", "property tax reform", "land tax"
14. Drug decriminalization → "cannabis legalization", "marijuana", "drug decriminalization"
15. UBI → "universal basic income", "guaranteed income", "cash transfer"
16. Criminal justice → "sentencing reform", "mandatory minimum", "police reform"
17. Public R&D → "NSF funding", "NIH funding", "ARPA", "research funding"
18. Means-testing → "means testing", "income-based", "entitlement reform"
19. Deregulation → "deregulation", "regulatory reform" (sector-specific)
20. Charter schools → "charter school", "school choice"

---

## Task 3: Fetch cosponsorship data for mapped bills

### Script: `scripts/fetch_cosponsorships.py`

For each bill in `data/bill_mapping.json`:
1. Call Congress.gov API: `GET /bill/{congress}/{type}/{number}/cosponsors?limit=250&api_key=KEY`
2. Extract the list of cosponsor bioguide IDs
3. For each cosponsor that's in our `members` table, record the cosponsorship

Store in a new table or cache file: `data/cosponsorships.json`
```json
{
  "hr2307-118": {
    "sponsor": "T000468",
    "cosponsors": ["D000191", "B000574", "L000551", ...]
  }
}
```

### Rate limiting
- Congress.gov allows 5,000 requests/hour
- Add a 0.5s delay between requests
- Cache responses in `data/cache/congress_gov/` so re-runs don't re-fetch
- If a request fails, log and skip (don't crash)

---

## Task 4: Fetch roll call vote positions

### Script: `scripts/fetch_votes.py`

For key roll call votes that map to rubric policies (identified in Task 2):

1. Get the vote URL from bill actions via Congress.gov API
2. Download the raw vote XML from House Clerk or Senate.gov
3. Parse each member's vote position (Yea/Nay/Not Voting/Present)
4. Store in the `voting_records` table:
   - `member_id` = bioguide ID
   - `bill_id` = Congress.gov bill ID
   - `vote_position` = "Yes" / "No" / "Not Voting" / "Present"
   - `vote_date` = date of vote
   - `congress` = congress number
   - `source` = "house_clerk" or "senate_gov"

### Parsing House Clerk XML
```
URL: https://clerk.house.gov/evs/{year}/roll{number}.xml
Structure: <rollcall-vote> → <vote-data> → <recorded-vote> → <legislator> + <vote>
The <legislator> element has a `name-id` attribute = bioguide ID
```

### Parsing Senate XML
```
URL: https://www.senate.gov/legislative/LIS/roll_call_votes/vote{congress}{session}/vote_{congress}_{session}_{vote_number}.xml
Structure: <roll_call_vote> → <members> → <member> → <lis_member_id> + <vote_cast>
Map lis_member_id to bioguide via the congress-legislators data
```

---

## Environment setup

### `.env` file (add these keys):
```
CONGRESS_GOV_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here
```

Update `.env.example` to include `CONGRESS_GOV_API_KEY` and remove any ProPublica references.

### New dependencies (add to `backend/requirements.txt`):
- `pyyaml` (for parsing YAML if needed)
- `lxml` (for parsing vote XML)

---

## Files to create/modify

```
scripts/
├── fetch_members.py          # Task 1: Pull Democrats from unitedstates/congress-legislators
├── fetch_cosponsorships.py   # Task 3: Pull cosponsorship data from Congress.gov API
├── fetch_votes.py            # Task 4: Pull roll call votes from House Clerk / Senate.gov
└── build_bill_mapping.py     # Task 2: Search Congress.gov for relevant bills per policy

data/
├── cache/
│   └── congress_gov/         # Cached API responses (gitignored)
├── bill_mapping.json         # Policy → bill mapping (checked in)
├── cosponsorships.json       # Bill → cosponsor mapping (cached)
└── political_dashboard.db    # SQLite database (gitignored)
```

Update `.gitignore` to add:
```
data/cache/
data/cosponsorships.json
```

---

## Execution order

Run in this order (each script is independent but builds on prior data):

```bash
# 1. Fetch all current Democratic members
python scripts/fetch_members.py

# 2. Build the bill mapping (policy → bills)
python scripts/build_bill_mapping.py

# 3. Fetch cosponsorship data for mapped bills
python scripts/fetch_cosponsorships.py

# 4. Fetch roll call vote positions
python scripts/fetch_votes.py
```

After running all four, verify:
- `GET /api/v1/members` returns 200+ Democrats
- `GET /api/v1/stats` shows `total_members > 200`
- The `voting_records` table has data
- `data/bill_mapping.json` exists and has entries for all 20 policies

---

## Success criteria

1. `members` table has all current House + Senate Democrats (~213 House + ~46 Senate + independents who caucus with Dems)
2. Every member has a photo URL, state, district (if House), and chamber
3. `data/bill_mapping.json` has at least 3 bills mapped for each of the 20 policies
4. `voting_records` table has vote positions for key roll call votes
5. Cosponsorship data is cached for all mapped bills
6. All scripts are idempotent (safe to re-run)
7. All scripts handle API failures gracefully (log and continue)

## Do NOT do
- Don't run the grading pipeline yet (that's Step 4)
- Don't score any members yet
- Don't modify the frontend
- Don't change the rubric or policies table
