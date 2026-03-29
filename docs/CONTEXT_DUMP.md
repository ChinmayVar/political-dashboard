# US Political Dashboard — Context Dump (2026-03-23)

## Project

**Mission:** Score every active Democratic member of Congress on economist-consensus policy alignment. Identify market-friendly, socially progressive politicians (Georgist, YIMBY, pro-carbon-tax, anti-rent-control) who are unambiguously progressive on social issues.

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**GitHub:** github.com/ChinmayVar/political-dashboard

---

## What Has Been Built (Steps 1-4)

### Step 1 — Rubric (Workflow A, complete)
Finalized rubric v1.0 with:
- **20 economic policies** scored flat +/0/– with asymmetric negatives (high-consensus positions penalize opposition more). Max +94, min –50, realistic range 10–55.
- **6 auto-disqualifiers** (social baseline gate, pass/fail): party affiliation, trans rights, same-sex marriage, abortion rights, universal healthcare, voting rights. Fail any = ❌ flag.
- **Grade bands:** A+ (50+), A (40-49), B (28-39), C (15-27), D (1-14), F (≤0)
- Full rubric in `docs/RUBRIC.md`

### Step 2 — Project Scaffold (complete)
- **Backend:** FastAPI + SQLAlchemy 2.x + SQLite. 6 tables: members, policies, disqualifiers, member_scores, policy_scores, disqualifier_checks, voting_records. 8 API endpoints under `/api/v1/`.
- **Frontend:** Vite + React + TypeScript + Tailwind + React Router v6. 4 pages: MapView (home), Rankings, MemberProfile, About. Dark theme. Typed API client.
- **Seed data:** 20 policies + 6 disqualifiers auto-seeded on startup.

### Step 3 — Data Collection (complete)
- **264 Democrats loaded** (217 House, 47 Senate) from `unitedstates/congress-legislators` GitHub YAML
- **60 bills mapped** across all 20 economic policies in `data/bill_mapping.json`
- **Cosponsorship data** for 59 bills; 186/264 members have at least one signal
- **180 voting records** (thin — most bills never got floor votes)
- **Data source swap:** ProPublica API is dead (shutdown July 2024). Using Congress.gov API (Library of Congress) + `unitedstates/congress-legislators` + House Clerk/Senate.gov XML instead.

### Step 4 — Grading Pipeline (complete)
- **Deterministic scoring engine** in `backend/grader/engine.py` — no LLM calls needed
- **Disqualifier checking** uses bill mapping same as economic scoring (NOT auto-passed)
- **10 disqualifier bills** mapped and validated in `data/disqualifier_mapping.json`
- Results as of latest run:
  - 264 member_scores, 5,280 policy_scores, 1,584 disqualifier_checks
  - **74 passed all checks, 190 disqualified** (strict gate: no evidence = fail)
  - Grade distribution (non-disqualified): A:1, B:6, C:32, D:33, F:2 (A+:0)
  - Score range: –3 to 45 | Average: 12.0
  - Top scorer: Joe Neguse (CO-2, score 45, Grade A)
  - Most common disqualifier failure: Universal healthcare (160 members)

---

## Known Issue: Senate Healthcare Gap

**Problem:** Disqualifier 5 (Universal Healthcare) only has House bills (Medicare for All HR versions). All 47 senators auto-fail because there are no Senate healthcare bills in the mapping.

**Fix written but not yet executed:** `docs/BUILD_BRIEF_STEP4_PATCH.md` adds Senate healthcare bills (Medicare for All Senate version, Medicare-X Choice Act, public option bills) to the disqualifier mapping. Also checks other disqualifiers for Senate gaps.

**Status:** Patch brief is written. Needs to be run via Claude Code before proceeding.

---

## What's Next — Remaining Build Order

### Step 4 Patch (BLOCKING — do first)
Fix Senate healthcare disqualifier gap. Re-grade all 264 members.

### Step 5 — Map View
US choropleth on the home page. Color states by average delegation score. Click state → sidebar with members. Currently a placeholder div. Needs `react-simple-maps` or D3-geo.

### Step 6 — Rankings Page  
Already functional with live data. Sortable table, filters (chamber, state, grade, disqualified), search, pagination. May need polish but core is working.

### Step 7 — Member Profile Page
Already functional with live data. Shows photo, grade badge, disqualifier warning, 20-row policy breakdown with expandable evidence. May need polish.

### Step 8 — Polish
Mobile responsiveness, loading states, search improvements, styling refinements.

### Step 9 — Automation
Weekly cron job for voting records, quarterly re-grade, post-election new member trigger.

**Key insight:** Steps 6-7 (Rankings + Profile) are already built and functional with real data. The main visual gap is Step 5 (the map). Steps 5-7 could run as parallel subagent tasks if desired.

---

## File Structure

```
political-dashboard/
├── .env                        # API keys (CONGRESS_GOV_API_KEY, ANTHROPIC_API_KEY)
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── RUBRIC.md               # Full rubric v1.0 (THE source of truth)
│   ├── BUILD_BRIEF_STEP2.md    # Scaffold brief (executed)
│   ├── BUILD_BRIEF_STEP3.md    # Data collection brief (executed)
│   ├── BUILD_BRIEF_STEP4.md    # Grading pipeline brief (executed)
│   └── BUILD_BRIEF_STEP4_PATCH.md  # Senate healthcare fix (NOT YET EXECUTED)
├── backend/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app, CORS, lifespan init+seed
│   ├── requirements.txt        # fastapi, uvicorn, sqlalchemy, pydantic, httpx, anthropic, etc.
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py             # DB session dependency
│   │   ├── routes.py           # 8 endpoints: health, policies, members, map, stats
│   │   └── schemas.py          # Pydantic v2 response models
│   ├── grader/
│   │   ├── __init__.py
│   │   ├── engine.py           # Pure scoring engine (determine_position, check_disqualifier, score_member)
│   │   └── utils.py            # score_to_grade(), grade bands, best_grade()
│   └── models/
│       ├── __init__.py
│       ├── database.py         # SQLAlchemy 2.x models (7 tables)
│       └── seed.py             # Seeds 20 policies + 6 disqualifiers (idempotent)
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx             # React Router: /, /rankings, /member/:id, /about
│       ├── index.css           # Tailwind
│       ├── api/client.ts       # Typed fetch wrapper for all endpoints
│       ├── types/index.ts      # TS types mirroring Pydantic schemas
│       ├── components/
│       │   ├── Layout.tsx      # Nav + page shell (dark theme)
│       │   ├── GradeBadge.tsx  # Color-coded A+/A/B/C/D/F/❌ badge
│       │   └── LoadingSpinner.tsx
│       └── pages/
│           ├── MapView.tsx     # Placeholder map + state sidebar (NEEDS Step 5)
│           ├── Rankings.tsx    # Sortable table + filters (FUNCTIONAL)
│           ├── MemberProfile.tsx # Policy breakdown + evidence (FUNCTIONAL)
│           └── About.tsx
├── scripts/
│   ├── dev.sh                  # Starts both backend + frontend
│   ├── fetch_members.py        # Pulls 264 Dems from unitedstates/congress-legislators
│   ├── build_bill_mapping.py   # Maps 60 bills to 20 policies via Congress.gov API
│   ├── fetch_cosponsorships.py # Fetches cosponsors for all mapped bills
│   ├── fetch_votes.py          # Fetches roll call votes from House Clerk/Senate.gov
│   ├── build_disqualifier_mapping.py # Maps 10 bills to 6 disqualifiers
│   └── grade_members.py        # Grades all 264 members (idempotent)
├── data/
│   ├── bill_mapping.json       # 20 policies → 60 bills
│   ├── disqualifier_mapping.json # 6 disqualifiers → 10 bills
│   ├── cosponsorships.json     # bill_id → {sponsor, cosponsors[]}
│   ├── grading_report.txt      # Latest grading summary
│   ├── political_dashboard.db  # SQLite database
│   └── cache/congress_gov/     # Cached API responses
```

---

## API Endpoints (all verified working)

| Method | Path | Returns |
|---|---|---|
| GET | `/api/v1/health` | `{status: "ok", version: "1.0.0"}` |
| GET | `/api/v1/policies` | All 20 policies with +/– scores |
| GET | `/api/v1/policies/{id}` | Single policy detail |
| GET | `/api/v1/members?chamber=&state=&grade=&disqualified=&search=&sort=&page=` | Paginated, filterable member list |
| GET | `/api/v1/members/{bioguide_id}` | Full profile: 20 policy scores + 6 disqualifier checks |
| GET | `/api/v1/map?chamber=` | State-aggregated scores for choropleth |
| GET | `/api/v1/stats` | Dashboard summary: counts, grade distribution, avg score |

---

## Dev Commands

```bash
# Start both servers
cd /Users/chinmayvarshneya/code/political-dashboard && bash scripts/dev.sh

# Or separately:
cd /Users/chinmayvarshneya/code/political-dashboard && python -m backend.main  # :8000
cd /Users/chinmayvarshneya/code/political-dashboard/frontend && npm run dev    # :5173

# Re-grade all members
cd /Users/chinmayvarshneya/code/political-dashboard && python scripts/grade_members.py

# Claude Code command pattern
cd /Users/chinmayvarshneya/code/political-dashboard && claude --dangerously-skip-permissions "Read docs/{BRIEF}.md and docs/RUBRIC.md, then execute the build brief."
```

---

## Open Rubric Questions (parked, not blocking)

- Whether to add "oppose price controls broadly" (drug pricing, grocery caps)
- Whether LVT (+4) is too generous given near-zero congressional engagement
- Stress-testing grade bands with dry runs once Senate gap is fixed

---

## Conventions

- **Chat is for rubric discussions, planning, design decisions, and generating build briefs**
- **All code work happens in Claude Code** — never build code in chat
- Build briefs go in `docs/BUILD_BRIEF_STEP{N}.md` and are executed via `claude --dangerously-skip-permissions`
- Rubric changes always proposed with rationale before applied to scores
- No evidence → score 0 for economic policies, FAIL for social disqualifiers
