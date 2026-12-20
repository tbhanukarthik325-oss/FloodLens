# FloodLens

FloodLens is a responsive, Telangana-wide weather and flood-screening prototype. It follows modeled rain, heat, hot-dry wind conditions, gusts and cool-night temperatures at reference points across all 33 districts, with resident reports and municipal triage in the same app.

## What is included

- **Statewide operations view:** 33 district weather nodes on a pan-and-zoom OpenStreetMap basemap, with Water, Heat, Hot-dry wind, Gusts and Cool nights layers.
- **At-a-glance widgets:** live statewide weather readings and an India Standard Time clock above the district dashboard.
- **Season-aware monitoring:** winter, hot season, monsoon and post-monsoon context, with a 24-hour outlook for the selected signal.
- **Resident view:** report waterlogging, blocked drains, rising water, extreme heat, strong winds or cold-night concerns against a district.
- **Municipal view:** triage reports and compare the transparent district flood-screen scores.
- **Member accounts:** register or sign in, choose a district, set heavy-rain and feels-like heat thresholds, and enable browser notifications.
- **Shared backend:** FastAPI JSON API, bulk multi-location weather request and SQLite report storage.
- **Mobile-ready installable shell:** responsive layout and a service worker for the application shell.
- **Portable run options:** Python or Docker, with local-network access from another phone or laptop.

## Run with Python

You need Python 3.10 or newer.

On Windows, run `./setup-floodlens.ps1`, then `./start-floodlens.ps1`.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r backend\requirements.txt
py -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Open <http://127.0.0.1:8000>. API documentation is at <http://127.0.0.1:8000/docs>.

If Windows blocks port 8000 with `WinError 10013`, use this local-only command instead:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8001
```

Then open <http://127.0.0.1:8001>.

On macOS or Linux:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

## Run with Docker

Install Docker Desktop, then run:

```sh
docker compose up --build
```

Open <http://localhost:8000>. SQLite reports are stored in the persistent `data/` volume.

## Open on a phone or another laptop

Start FloodLens using `--host 0.0.0.0 --port 8000`, find the host computer's local IPv4 address (`ipconfig` on Windows, `ip addr` on Linux, or Network Settings on macOS), then open `http://<computer-ip>:8000` on the other device. Both devices need to be on the same Wi-Fi. The host firewall may need to allow Python or Docker on private networks.

To use FloodLens outside your local network, deploy the Docker image to a host with HTTPS and persistent storage. The service reads its port from `PORT` and SQLite storage from `/app/data` when configured. This repository does not publish a public instance by itself.

### Create a public hosted link with Render

1. Push this project to a GitHub repository.
2. In Render, create a new **Blueprint** and connect that repository. Render reads `render.yaml` and builds the Dockerfile.
3. Confirm the service and persistent disk. Render requires a paid web service for persistent disks.
4. Open the generated HTTPS URL on a phone or laptop.

The Blueprint uses a Singapore region. Change `render.yaml` if another supported region is better for your deployment.

## Data and model notes

- The district list follows the [Government of Telangana district directory](https://www.telangana.gov.in/about/districts/). Weather is requested in one multi-coordinate call to the [Open-Meteo Forecast API](https://open-meteo.com/en/docs) for approximate district-headquarters reference points, with current conditions and 24 hourly steps. It is weather-model output, not readings from local weather stations. Responses are cached in process for 10 minutes.
- The map uses Leaflet with live [OpenStreetMap](https://www.openstreetmap.org/copyright) tiles and visible attribution. Map tiles need internet access and follow the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/).
- Map nodes mark approximate district-headquarters locations. They are not district polygons or administrative boundary data. Basemap roads, place names and mapped features are real map data.
- The heat, hot-dry wind, gust and cool-night bands are simple prototype indicators. The hot-dry wind signal combines modeled apparent temperature, wind speed and humidity; it does not verify a local named wind event.
- Account passwords are stored as salted PBKDF2 hashes. Session cookies are HTTP-only and same-site. Browser alerts check the selected district when the app refreshes, about every five minutes; the page must be open. Browser notifications need permission and HTTPS on phones or deployed sites (localhost is also supported). This prototype does not include a remote push service, so it cannot send alerts after the app is closed.
- Rain and heat alert lines are member-set thresholds over modeled weather. They are not official warnings. Accounts are stored in the app's SQLite database, email is not verified, and the local prototype has no production identity or account-recovery service.
- District flood-screen susceptibility and drainage values in `ml/flood_prediction/model.py` are illustrative inputs. The rainfall slider runs a deterministic what-if scenario. These scores are not validated risk estimates, official alerts or dispatch guidance.
- Reports are stored locally in SQLite. There is no sign-in or production access control, so do not enter personal contact details in a publicly reachable deployment.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service status |
| `GET` | `/api/overview` | Statewide weather, 33 district scores and recent reports |
| `GET` | `/api/zones` | District reference points and flood-screen scores |
| `GET` | `/api/auth/me` | Current signed-in account |
| `POST` | `/api/auth/register` | Create account and start a session |
| `POST` | `/api/auth/login` | Start a session |
| `POST` | `/api/auth/logout` | End the current session |
| `PATCH` | `/api/auth/preferences` | Save district and weather-alert thresholds |
| `GET` | `/api/auth/alerts` | Check current rain and heat threshold matches |
| `GET` | `/api/reports` | Latest reports |
| `POST` | `/api/reports` | Create a resident weather or flood report |
| `PATCH` | `/api/reports/{id}/status` | Update municipal triage status |
| `POST` | `/api/simulation` | Re-score districts for a rainfall scenario |

## Project layout

```text
FloodLens/
├── backend/                 # FastAPI routes, weather service and SQLite storage
├── frontend/                # Responsive UI, Leaflet map and PWA files
├── ml/flood_prediction/     # Transparent prototype flood-screen formula
├── documentation/           # Product and data notes
├── datasets/                # Place for sourced, versioned district data
├── Dockerfile
└── docker-compose.yml
```
