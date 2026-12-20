# FloodLens architecture

```text
Resident browser ─┐
AI monitoring UI ─┼── FastAPI ── Open-Meteo weather API
Municipal UI ────┘      │
                        ├── Neighborhood screening formula in `ml/flood_prediction/`
                        └── SQLite report queue in `data/floodlens.sqlite3`
```

The browser loads a static, dependency-free interface from the same FastAPI process. That keeps Python setup and Docker deployment small and gives all three views one API and one report store.

## Main flows

1. The monitoring screen requests `/api/overview`. The backend reads cached weather, scores the approximate neighborhood points, and returns the latest community reports.
2. A resident submits a report to `POST /api/reports`. The API validates the selected area and stores the report in SQLite.
3. The municipal view reads the same report records and updates triage status through `PATCH /api/reports/{id}/status`.
4. A planner adjusts the rainfall slider. `POST /api/simulation` returns new scores without changing live weather or stored reports.

The service worker caches only the app shell. API calls remain network-only so an offline browser never presents old data as current.
