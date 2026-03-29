# Claude Code Build Brief — Step 2: Project Scaffold

## Context

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**What exists:** `.gitignore`, `README.md`, `docs/RUBRIC.md`, empty directory stubs with `.gitkeep` files.
**What we're building:** A dashboard scoring every active Democratic member of Congress on economist-consensus policy alignment. Two-step scoring: pass/fail social baseline gate, then flat +/0/– economic scoring across 20 policies.
**Full rubric:** Read `docs/RUBRIC.md` — it has the complete policy table, disqualifier list, scoring methodology, grade bands, and JSON output schema.

## Task: Build the project scaffold

Set up the full backend + frontend + database with working dev servers. No data yet — just the skeleton that Steps 3-4 will populate.

---

## Backend — FastAPI + SQLite

### Setup
- Python 3.11+, FastAPI, uvicorn, SQLAlchemy 2.x, Pydantic v2, httpx, python-dotenv, anthropic SDK
- `backend/` is the Python package root
- SQLite database at `data/political_dashboard.db`
- `.env` file for API keys (ProPublica, Anthropic) — add to `.gitignore`
### Database schema (SQLAlchemy models in `backend/models/`)

**`members`** — one row per congressperson
- `id` (string PK — ProPublica member ID)
- `first_name`, `last_name`, `state` (2-char), `district` (nullable for senators), `chamber` ("house"/"senate"), `party`
- `photo_url`, `website` (nullable)
- `in_office` (bool), `congress_start_year` (nullable int)
- `created_at`, `updated_at`

**`policies`** — the 20 economic policies from rubric v1.0 (seed data, read from `docs/RUBRIC.md`)
- `id` (int PK, 1-20)
- `name`, `description`, `what_counts` (text)
- `plus_score` (int), `minus_score` (int, stored as negative)
- `consensus_pct` (string), `consensus_source` (string)

**`disqualifiers`** — the 6 auto-disqualifier conditions (seed data)
- `id` (int PK, 1-6)
- `name`, `description`, `failure_trigger` (text)

The 6 disqualifiers are:
1. Party affiliation — Is Republican or caucuses with GOP
2. Trans rights — Opposes or hedges on trans rights
3. Same-sex marriage — Opposes or hedges on same-sex marriage
4. Abortion rights — Opposes or hedges on abortion rights (post-2015)
5. Universal healthcare — Opposes both single payer and robust public option
6. Voting rights — Voted against major voting rights legislation
**`member_scores`** — aggregate score per member (one-to-one with members)
- `id` (auto PK), `member_id` (FK → members, unique)
- `economic_score` (int), `grade` (string: A+/A/B/C/D/F)
- `disqualified` (bool), `disqualifier_reasons` (JSON array of strings)
- `overall_confidence` ("high"/"medium"/"low")
- `low_confidence_policies` (JSON array), `stated_voted_conflicts` (JSON array)
- `graded_at`, `created_at`, `updated_at`

**`policy_scores`** — per-policy score per member (many-to-one with members, many-to-one with policies)
- `id` (auto PK), `member_id` (FK), `policy_id` (FK)
- `score` (int — the +, 0, or – value), `position` ("supports"/"opposes"/"no_evidence")
- `evidence` (text), `sources` (JSON array of URLs), `confidence` ("high"/"medium"/"low")
- `created_at`, `updated_at`

**`disqualifier_checks`** — per-disqualifier check per member
- `id` (auto PK), `member_id` (FK), `disqualifier_id` (FK)
- `passed` (bool — True means NOT disqualified), `evidence` (text), `sources` (JSON array)
- `created_at`

**`voting_records`** — cached votes on relevant bills
- `id` (auto PK), `member_id` (FK)
- `bill_id`, `bill_title`, `vote_position` (Yes/No/Not Voting), `vote_date`
- `congress`, `session`, `source` (propublica/govtrack)
- `created_at`
### Seed script (`backend/models/seed.py`)
- Parse the 20 policies from the rubric (hardcode them — they're stable)
- Parse the 6 disqualifiers
- `seed_all()` function that creates tables + inserts reference data
- Make it idempotent (upsert, not fail on re-run)

### API routes (`backend/api/routes.py`)

All under `/api/v1/`:

| Method | Path | Returns |
|---|---|---|
| GET | `/health` | `{ status, version }` |
| GET | `/policies` | All 20 policies with scoring info |
| GET | `/policies/{id}` | Single policy detail |
| GET | `/members` | Paginated list with filters (chamber, state, grade, disqualified, search by name) + sorting (score, name, state) |
| GET | `/members/{id}` | Full profile: scores, policy breakdown, disqualifier checks |
| GET | `/map` | State-aggregated scores for choropleth (avg score, member count, top grade per state) |
| GET | `/stats` | Dashboard summary: total members, graded count, grade distribution, avg score |

### Pydantic schemas (`backend/api/schemas.py`)
- `PolicyOut`, `MemberBrief` (for list views), `MemberDetail` (full profile with breakdowns)
- `PolicyScoreOut`, `DisqualifierCheckOut`
- `RankingsResponse` (paginated), `StateScore`, `MapData`

### Main app (`backend/main.py`)
- FastAPI app with CORS middleware (allow localhost:5173 for Vite dev)
- Mount routes under `/api/v1`
- On startup: run `init_db()` + `seed_all()`
### Grade bands (for the grading logic, implement as a utility)
```
A+ = 50+
A  = 40–49
B  = 28–39
C  = 15–27
D  = 1–14
F  = ≤0
```

---

## Frontend — Vite + React + TypeScript + Tailwind

### Setup
- `npm create vite@latest frontend -- --template react-ts`
- Tailwind CSS v3
- React Router v6 for page routing
- No component library yet — just clean Tailwind

### Pages (placeholder components, no real data yet)

1. **`/` — Map View** (home)
   - Placeholder for US choropleth
   - Sidebar placeholder for state member list
   - Chamber toggle (House / Senate / Both)

2. **`/rankings` — Rankings Table**
   - Placeholder sortable table
   - Filter bar: chamber, state dropdown, grade, disqualified toggle
   - Search input
   - Pagination
3. **`/member/:id` — Member Profile**
   - Header: name, photo, state/district, grade badge
   - Disqualifier warning banner if flagged
   - Policy breakdown table (20 rows)
   - Evidence/sources expandable per policy

4. **`/about` — About page**
   - Brief explanation of methodology
   - Link to `docs/RUBRIC.md`

### Layout
- Top nav: Logo/title, Map, Rankings, About
- Responsive — works on mobile

### API client (`frontend/src/api/client.ts`)
- Typed fetch wrapper hitting `http://localhost:8000/api/v1/`
- Functions: `getMembers()`, `getMember(id)`, `getPolicies()`, `getMapData()`, `getStats()`

### Types (`frontend/src/types/index.ts`)
- Mirror the Pydantic schemas: `Member`, `MemberDetail`, `Policy`, `PolicyScore`, `StateScore`, etc.

---

## Dev workflow

After scaffold is done, I should be able to:
1. `cd backend && pip install -r requirements.txt && python -m backend.main` → FastAPI running on :8000
2. `cd frontend && npm install && npm run dev` → Vite running on :5173
3. Hit `http://localhost:8000/api/v1/policies` and get the 20 policies back as JSON
4. Hit `http://localhost:5173` and see placeholder pages with navigation
---

## Files to create

```
political-dashboard/
├── backend/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app entry point
│   ├── requirements.txt
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py             # DB session dependency
│   │   ├── routes.py           # All API routes
│   │   └── schemas.py          # Pydantic models
│   ├── grader/
│   │   ├── __init__.py
│   │   └── utils.py            # Grade calculation utility
│   └── models/
│       ├── __init__.py
│       ├── database.py         # SQLAlchemy models
│       └── seed.py             # Seed 20 policies + 6 disqualifiers
├── frontend/                   # Vite React TS project
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx             # Router setup
│       ├── index.css           # Tailwind imports│       ├── api/
│       │   └── client.ts       # Typed API client
│       ├── types/
│       │   └── index.ts        # TypeScript types
│       ├── components/
│       │   ├── Layout.tsx      # Nav + page shell
│       │   ├── GradeBadge.tsx  # Color-coded grade display
│       │   └── LoadingSpinner.tsx
│       └── pages/
│           ├── MapView.tsx     # Placeholder
│           ├── Rankings.tsx    # Placeholder
│           ├── MemberProfile.tsx # Placeholder
│           └── About.tsx
├── data/                       # .db file lives here (gitignored)
├── .env.example                # Template for API keys
└── scripts/
    └── dev.sh                  # Script to start both servers
```

## Do NOT do
- Don't pull any real member data yet (that's Step 3, needs ProPublica key)
- Don't build the Claude grader yet (Step 4)
- Don't install map libraries yet (Step 5)
- Don't over-style — clean Tailwind defaults are fine for now