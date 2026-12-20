# Data and model notes

FloodLens is an early prototype. The interface separates live provider data from demonstration values so an operator can see what is available.

## Weather

The backend requests current conditions and 24 hourly steps from Open-Meteo for reference points at all 33 Telangana district headquarters. Responses are cached for ten minutes. A network timeout or provider error results in an explicit offline state; it does not create synthetic live observations.

## Geography

District points are approximate headquarters reference coordinates. They appear on a Leaflet and OpenStreetMap basemap but are not official district polygons, drainage catchments, or surveyed assets.

## Screening score

Each neighborhood has a demonstration vulnerability factor and drainage stress factor. The what-if score is:

```text
12 + (vulnerability × 38) + (drainage stress × 24) + (scenario rainfall mm/h × 1.25)
```

The score is capped at 100 and grouped into Low, Elevated, High, or Severe bands. It is a deterministic demonstration formula, not trained machine learning. Replace its factors with sourced, reviewed data and validate against historical event observations before using it for operational decisions.

## Reports

Reports and member accounts use local SQLite unless `DATABASE_URL` points to PostgreSQL. Reports have no identity fields, but anyone can submit text, so do not include contact details. The municipal triage route is prototype functionality and should not be treated as a secured authority workflow.
