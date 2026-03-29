# Claude Code Build Brief — Step 5: Map View (US Choropleth)

## Context

**Repo:** `/Users/chinmayvarshneya/code/political-dashboard/`
**What exists:** Full backend with 264 scored members, working Rankings and MemberProfile pages, API endpoints all functional.
**This step:** Replace the map placeholder on the home page (`/`) with an interactive US choropleth map colored by state delegation scores.

## API endpoint already exists

`GET /api/v1/map?chamber=house|senate` returns:
```json
{
  "states": [
    { "state": "CA", "avg_score": 14.2, "member_count": 40, "top_grade": "B" },
    { "state": "TX", "avg_score": 8.1, "member_count": 13, "top_grade": "C" }
  ]
}
```

The frontend already calls this in `MapView.tsx` and has the chamber toggle working. The only thing missing is the actual map visualization.

---

## Install react-simple-maps

```bash
cd frontend
npm install react-simple-maps @types/react-simple-maps
```

This library renders a US map using TopoJSON. It's lightweight, React-native, and handles state boundaries out of the box.

## What to build

### 1. US Choropleth component (`frontend/src/components/USMap.tsx`)


Props:
- `stateScores: StateScore[]` — from the API
- `onStateClick: (stateCode: string) => void` — callback when a state is clicked

Behavior:
- Render all 50 states + DC using `react-simple-maps` with the US Atlas TopoJSON
- Color each state by `avg_score` using a diverging color scale:
  - No data (state not in stateScores) → gray (`#374151`)
  - Score ≤ 0 → red-ish (`#dc2626` to `#f87171`)
  - Score 1-14 → orange/yellow range
  - Score 15-27 → yellow/light green
  - Score 28-39 → green
  - Score 40+ → deep green/emerald (`#059669`)
  - Use a continuous scale, not discrete buckets. A simple linear interpolation between red → yellow → green works.
- On hover: show a tooltip with state name, avg score, member count, top grade
- On click: call `onStateClick(stateCode)`
- The map should use the Albers USA projection (default for react-simple-maps) which includes Alaska and Hawaii

### 2. State sidebar with member list

When a state is clicked on the map, the right sidebar should:
- Show the state name as a header
- List all members from that state (fetch from `GET /api/v1/members?state=XX`)
- Each member row: name (linked to `/member/:id`), score, grade badge, disqualified flag
- Sort by score descending

The existing MapView.tsx already has:
- Chamber toggle (both/house/senate) — working
- API calls to `getMapData()` and `getStats()` — working
- A states list sidebar — working but basic

Modify `MapView.tsx` to:
1. Replace the placeholder div with the `<USMap>` component
2. Add a `selectedState` state variable
3. When a state is clicked, fetch that state's members and display in the sidebar
4. The sidebar should switch from "all states list" to "selected state members" view
5. Add a "← Back to all states" button in the sidebar when viewing a specific state

### 3. Color legend

Below the map, add a horizontal color legend bar showing the score-to-color mapping:
- Left label: "Low alignment" (red)
- Right label: "High alignment" (green)
- Show the grade band boundaries (F | D | C | B | A | A+) as tick marks

### 4. Stats summary cards

Above the map (or below the header), show 3-4 summary stat cards from `GET /api/v1/stats`:
- Total members graded
- Average score
- Grade distribution (small horizontal bar chart or just numbers)
- Disqualified count

Keep these compact — one row of small cards, not a full dashboard.

---

## Technical notes

### TopoJSON source
react-simple-maps uses a TopoJSON file for state boundaries. Use the built-in US atlas:
```jsx
import { ComposableMap, Geographies, Geography } from "react-simple-maps";

const geoUrl = "https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json";
```

### State code mapping
The TopoJSON uses FIPS codes. You'll need a FIPS-to-state-abbreviation mapping to join with the API data (which uses 2-letter codes like "CA", "TX"). Create a small lookup object.

### Tooltip
Use a simple div positioned with CSS (absolute/fixed) that follows the mouse on hover. Or use a lightweight tooltip library. Don't over-engineer this — a basic HTML tooltip is fine.

### Styling
- The map should match the existing dark theme (bg-gray-950, borders gray-700/800)
- State borders should be thin and subtle (stroke: gray-700, strokeWidth: 0.5)
- Hovered state should brighten slightly or show an outline
- Selected state should have a distinct outline (blue-500 or white)

---

## Files to create/modify

```
frontend/src/
├── components/
│   ├── USMap.tsx              # NEW: Choropleth map component
│   └── ColorLegend.tsx        # NEW: Score-to-color legend bar
├── utils/
│   └── colorScale.ts          # NEW: Score → color mapping function + FIPS lookup
└── pages/
    └── MapView.tsx             # MODIFY: Wire up real map, state click, sidebar
```

---

## Execution

```bash
cd frontend
npm install react-simple-maps @types/react-simple-maps
npm run dev
```

Then open `http://localhost:5173/` and verify the map renders with colored states.

Make sure the backend is running too (`python -m backend.main` from the repo root) so the API calls work.

---

## Success criteria

1. The home page (`/`) shows a colored US choropleth map instead of the placeholder
2. States are colored by average delegation score (red → yellow → green)
3. States with no Democratic members show as gray
4. Hovering a state shows a tooltip with state name, avg score, member count, top grade
5. Clicking a state updates the sidebar to show that state's members with scores and grades
6. Each member name in the sidebar links to their profile page (`/member/:id`)
7. Chamber toggle (both/house/senate) still works and updates the map colors
8. A color legend is visible below the map
9. Summary stat cards show total members, average score, disqualified count
10. The map matches the existing dark theme
11. `npm run build` passes with zero TypeScript errors

## Do NOT do
- Don't modify the Rankings or MemberProfile pages
- Don't change any backend code or API endpoints
- Don't add new API endpoints — everything needed already exists
- Don't use D3 directly — use react-simple-maps which wraps D3-geo
