# Data and model notes

FloodLens is an early prototype. The interface separates live provider data from demonstration values so an operator can see what is available.

## Weather

The backend requests current conditions and six hourly precipitation estimates from Open-Meteo for Hyderabad city center. Responses are cached for ten minutes. A network timeout or provider error results in an explicit offline state; it does not create synthetic live observations.

## Geography

Neighborhood points are approximate reference coordinates. They are rendered using a simple latitude/longitude projection on a schematic canvas. These points are useful for demonstrating map interaction but are not municipal ward polygons, drainage catchments, or surveyed assets.

## Screening score

Each neighborhood has a demonstration vulnerability factor and drainage stress factor. The what-if score is:

```text
12 + (vulnerability × 38) + (drainage stress × 24) + (scenario rainfall mm/h × 1.25)
```

The score is capped at 100 and grouped into Low, Elevated, High, or Severe bands. It is a deterministic demonstration formula, not trained machine learning. Replace its factors with sourced, reviewed data and validate against historical event observations before using it for operational decisions.

## Reports

Resident reports are stored in the local SQLite database. They have no identity fields. A production deployment needs authentication, abuse controls, a privacy policy, backups, and an operational workflow before the report queue is exposed to the public.
