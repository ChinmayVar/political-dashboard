# Political Dashboard

A dashboard that scores every active U.S. Democratic Representative and Senator on alignment with economist-consensus policy positions. The goal: identify the rare politicians who champion market-friendly left-of-center economics (carbon pricing, land value tax, free trade, anti-rent-control) while being unambiguously progressive on social issues.

## How It Works

**Two-step scoring:**

1. **Social baseline gate (pass/fail)** — Table-stakes progressive positions (trans rights, abortion, healthcare, voting rights, same-sex marriage). Fail any one = ❌ flag regardless of score.

2. **Economic scoring (flat +/0/–)** — 20 policies scored against economist consensus. Support = positive points, opposition = negative points, no evidence = 0. Weighted by consensus strength × political signal value.

See [`docs/RUBRIC.md`](docs/RUBRIC.md) for the full scoring rubric.

## Score Ranges

| Grade | Range | Meaning |
|---|---|---|
| A+ | 50+ | True unicorn |
| A | 40–49 | Excellent alignment |
| B | 28–39 | Strong, some gaps |
| C | 15–27 | Conventional Democrat |
| D | 1–14 | Minimal alignment |
| F | ≤0 | Actively misaligned |

## Tech Stack (Planned)

```
Frontend:   React + TypeScript
Maps:       react-simple-maps or D3-geo
Charts:     Recharts
Backend:    FastAPI (Python)
Database:   SQLite (dev) → Postgres (prod)
AI Grader:  Claude Sonnet via Anthropic API
```

## Project Structure

```
political-dashboard/
├── docs/
│   └── RUBRIC.md          # Scoring rubric (v1.0)
├── backend/               # FastAPI + grading pipeline (TBD)
│   ├── api/
│   ├── grader/
│   └── models/
├── frontend/              # React dashboard (TBD)
│   ├── src/
│   └── public/
├── data/                  # Cached API responses, scores DB
├── scripts/               # Data collection, cron jobs
└── README.md
```

## Build Order

1. ✅ Rubric finalized (v1.0 — 20 economic policies, 6 auto-disqualifiers)
2. ⬜ Project scaffold — React + FastAPI + SQLite schema
3. ⬜ ProPublica integration — pull all current Dem members
4. ⬜ Grading pipeline — Claude Sonnet grader + JSON storage
5. ⬜ Map view — choropleth + state sidebar
6. ⬜ Rankings page — sortable table + filters
7. ⬜ Rep profile page — breakdown + voting record
8. ⬜ Polish — search, mobile, loading states
9. ⬜ Automation — cron jobs + refresh logic

## Data Sources

- [ProPublica Congress API](https://projects.propublica.org/api-docs/congress-api/)
- [GovTrack API](https://www.govtrack.us/developers/api)
- [OpenSecrets API](https://www.opensecrets.org/open-data/api)
- [VoteSmart](https://justfacts.votesmart.org/share/api)

## License

MIT
