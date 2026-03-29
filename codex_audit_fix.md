# Codex Audit — Political Dashboard
**Type:** Full audit + fix pass  
**Project:** `/Users/chinmayvarshneya/code/political-dashboard/`  
**Goal:** Get the full stack running end-to-end as a working web app

---

## Context

This project is a US political dashboard that scores Democratic members of Congress on economist-consensus policy positions. The backend grading pipeline and web search enrichment layer were built in prior sessions. The frontend was never scaffolded. Several backend wiring issues exist. Nothing currently runs. This session fixes everything and leaves the app fully operational.

---

## Known Issues to Fix

### 1. Missing `backend/api/main.py`
The FastAPI entry point doesn't exist. `backend/api/routes.py` exists with an `APIRouter`. Create `main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.routes import router

app = FastAPI(title="Political Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
```

### 2. Missing frontend scaffold
No `package.json` exists — the React app was never initialized. Create a full React + TypeScript frontend using Vite:

```bash
cd /Users/chinmayvarshneya/code/political-dashboard
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install react-simple-maps recharts axios @types/react-simple-maps
```

### 3. Missing frontend source files
`frontend/src/` only has a `.gitkeep`. Build the full frontend as described in the UI spec below.

### 4. Missing Python dependencies
Audit `backend/` for all imports and ensure a `requirements.txt` exists and is complete. Must include at minimum:
```
fastapi
uvicorn
sqlalchemy
anthropic
httpx
pydantic
```

### 5. Missing `__init__.py` files
Audit all `backend/` subdirectories and ensure `__init__.py` exists where needed for Python module resolution.

---

## Full Audit Checklist

Before writing any new code, read every existing file in the project and verify:

- [ ] All Python imports resolve correctly
- [ ] All API route handlers return valid response shapes matching `backend/api/schemas.py`
- [ ] Database schema matches what `backend/grader/pipeline.py` writes
- [ ] `backend/models/database.py` initializes the DB correctly on first run
- [ ] `backend/grader/web_search_enricher.py` imports cleanly
- [ ] `tests/test_web_search_enricher.py` passes: `python3 -m pytest tests/`

Fix any issues found before moving to the frontend build.

---

## Frontend Build Spec

### Tech stack
```
Framework:    React + TypeScript (Vite)
Maps:         react-simple-maps
Charts:       Recharts
HTTP:         axios
Styling:      CSS modules or Tailwind (your choice, be consistent)
```

### Pages to build

#### 1. Map View — `/` (home)
- US choropleth map colored by average state delegation score
- Color scale: red (low/F) → yellow (C) → green (A+), using grade bands from rubric
- Click a state → sidebar slides in showing all reps for that state with name, chamber, score, grade, disqualified flag
- Click a rep in the sidebar → profile modal opens
- Filter bar at top: `House | Senate | Both` (default: Both)
- If no data exists for a state, render it grey with a tooltip saying "No data"

#### 2. Rankings Page — `/rankings`
- Sortable table of all members
- Columns: Name, State, Chamber, Economic Score, Grade, Disqualified
- Sort by any column, default: score descending
- Filters: State (dropdown), Chamber (House/Senate/Both), Grade (A+/A/B/C/D/F), Disqualified (Yes/No/All)
- Search by name (live filter)
- Disqualified members shown with ❌ and muted styling, not hidden

#### 3. Rep Profile Modal
- Triggered from map sidebar or rankings row click
- Shows: name, state/district, chamber, score, grade, disqualified warning if flagged
- Per-policy breakdown table: policy name, score earned, max possible, position (supports/opposes/no evidence), evidence text, source link
- Evidence source badge: `bill_vote` | `cosponsorship` | `web_search` | `no_evidence`
- Confidence badge: `high` | `medium` | `low`
- Close button / click outside to dismiss

### API endpoints to wire up
All data comes from the FastAPI backend at `http://localhost:8000`. Check `backend/api/routes.py` for exact paths. Expected endpoints:
- `GET /members` — all members with scores (used by rankings page)
- `GET /members/{id}` — single member detail with policy breakdown (used by profile modal)
- `GET /map` — state-level aggregated scores (used by choropleth)
- `GET /health` — health check

If any of these routes are missing or broken in `routes.py`, fix them.

### Grade color map
```
A+  → #16a34a  (green-600)
A   → #4ade80  (green-400)
B   → #86efac  (green-300)
C   → #facc15  (yellow-400)
D   → #f97316  (orange-500)
F   → #ef4444  (red-500)
❌  → #6b7280  (grey-500, with ❌ icon)
no data → #d1d5db (grey-300)
```

---

## Definition of Done

The app is done when ALL of the following are true:

- [ ] `python3 -m uvicorn backend.api.main:app --reload` starts without errors at `http://localhost:8000`
- [ ] `http://localhost:8000/health` returns `{"status": "ok"}`
- [ ] `http://localhost:8000/members` returns valid JSON (empty array is fine if no members graded yet)
- [ ] `http://localhost:8000/map` returns valid JSON
- [ ] `cd frontend && npm run dev` starts without errors at `http://localhost:5173`
- [ ] Map view renders the US choropleth (grey states are fine if no data)
- [ ] Rankings page renders (empty table is fine if no data)
- [ ] Clicking a state shows the sidebar
- [ ] Clicking a rep shows the profile modal
- [ ] No console errors in the browser
- [ ] `python3 -m pytest tests/` passes

---

## What NOT to Change

- `docs/RUBRIC.md` — rubric is locked, do not touch
- `backend/grader/web_search_enricher.py` — the sufficiency test logic is locked, do not change scoring behavior
- `backend/grader/prompts/web_search_grader.py` — prompt is locked
- Any existing test logic in `tests/test_web_search_enricher.py`
- The scoring values in the rubric (point weights, grade bands)

---

## File Map (expected final state)

```
political-dashboard/
├── backend/
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py          ← CREATE (missing)
│   │   ├── routes.py        ← audit + fix if needed
│   │   ├── schemas.py       ← audit only
│   │   └── deps.py          ← audit only
│   ├── grader/
│   │   ├── __init__.py
│   │   ├── pipeline.py
│   │   ├── web_search_enricher.py
│   │   └── prompts/
│   │       ├── __init__.py
│   │       └── web_search_grader.py
│   └── models/
│       ├── __init__.py
│       └── database.py
├── frontend/
│   ├── package.json         ← CREATE (missing)
│   ├── vite.config.ts       ← CREATE (missing)
│   ├── tsconfig.json        ← CREATE (missing)
│   └── src/
│       ├── main.tsx         ← CREATE
│       ├── App.tsx          ← CREATE
│       ├── components/
│       │   ├── MapView.tsx  ← CREATE
│       │   ├── StateSidebar.tsx ← CREATE
│       │   ├── RepModal.tsx ← CREATE
│       │   └── Rankings.tsx ← CREATE
│       └── api/
│           └── client.ts    ← CREATE (axios wrapper)
├── tests/
│   └── test_web_search_enricher.py
├── docs/
│   └── RUBRIC.md
├── requirements.txt         ← CREATE or fix
└── README.md
```

---

## Running the App (reference)

After this session, the commands to run the app should be:

**Terminal 1 — Backend:**
```bash
cd /Users/chinmayvarshneya/code/political-dashboard
pip install -r requirements.txt
python3 -m uvicorn backend.api.main:app --reload
```

**Terminal 2 — Frontend:**
```bash
cd /Users/chinmayvarshneya/code/political-dashboard/frontend
npm install
npm run dev
```

**Browser:** `http://localhost:5173`
