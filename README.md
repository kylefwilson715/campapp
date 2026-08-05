# Fieldnote

**Where are conditions actually suitable for camping right now?** 
Fieldnote pulls information for the national and state forests of Oregon and Washington- grabbing weather, active wildfire/smoke, and burn ban information into one view, so you can decide where to go without opening up six different agency websites.
---

## Why I made it

Planning a weekend trip from Portland means answering a scattered question: which
forests within driving range have decent weather, aren't choked with wildfire smoke,
and will actually let you have a campfire? That information lives across the NWS,
NIFC, and a dozen individual forest and state-agency pages. Fieldnote is the tool I've wanted for years, one search that aggregates your criteria and hands off to
[freecampsites.net](https://freecampsites.net) to find free or low cost camping in that area.

It covers 22 regions: 16 national forests (live burn-ban status) and 6 state forests
(link-out to the managing agency)

---

## Features

- **Condition search** — filter forests by drive time from Portland, temperature
  range, rain, and active fire/smoke alerts, over a customizeable date window. 
- **Two views of the same results** — a scannable card list and an interactive map with pins colored by whether they match.
- **Live weather** per region from the National Weather Service, with an expandable
  7-day forecast.
- **Active wildfire proximity** — fires within 40 km of each forest, pulled from the
  NIFC/IRWIN feed and *graded by significance* (a 0.01-acre spot and a 29,000-acre
  incident are not the same warning).
- **Campfire-ban status** — scraped live from USFS forest alert pages for the 16
  national forests, with the order's date window and a link to the source.
- **Handoff to freecampsites.net** — matching regions link straight to that forest's
  spot on the camping map.

---

## Architecture

```
┌─────────────┐     /api/search      ┌──────────────┐
│  React +    │ ───────────────────▶ │  Flask API   │
│  Vite       │ ◀─────────────────── │              │
│  (Leaflet)  │   regions + weather  │              │
└─────────────┘                      │              │
                                     │   ┌──────────┴───────────┐
                                     │   │ PostgreSQL (regions) │
                                     │   └──────────┬───────────┘
                                     │              │
        ┌────────────────────────────┼──────────────┼─────────────────┐
        ▼                            ▼              ▼                  ▼
   NWS forecast              NWS alerts      NIFC/IRWIN         USFS alert pages
   (weather)                 (fire/smoke)    (active fires)     (burn bans, scraped)
```


### Back end (`backend/`)

| File | Responsibility |
|------|----------------|
| `app.py` | Flask API — routes, DB access, request handling |
| `burn_bans.py` | Scrapes + parses USFS forest alert pages into a fire-restriction status |
| `fire_rules.py` | Maps a region to its burn-ban source (scrape vs. link-out); caches results |
| `active_fires.py` | Queries the NIFC/IRWIN wildfire feed by point; grades fires by significance |
| `config.py` | Environment/config |

### Front end (`frontend/src/`)

| File | Responsibility |
|------|----------------|
| `App.jsx` | Search form, result cards, fire/weather/ban lines, state |
| `MapView.jsx` | Leaflet map view of results |
| `App.css` / `index.css` | Styling (a topographic field-guide theme) |

### API

| Endpoint | Purpose |
|----------|---------|
| `GET /api/health` | Health check |
| `GET /api/regions` | List regions, optionally filtered by drive time |
| `GET /api/regions/<id>/weather` | Weather + active alerts for one region |
| `GET /api/regions/<id>/fire-rules` | Burn-ban status + active fires for one region |
| `GET /api/search` | The main search: filters regions and returns matches with weather |

---



## Running it

Requires [Docker](https://docs.docker.com/get-docker/) and Docker Compose.

```bash
git clone <repo-url>
cd campapp
docker compose up
```

That boots PostgreSQL, applies the schema and seed data, starts the Flask API, and
serves the front end. Open **http://localhost:5173**.

> Some data sources (the NIFC wildfire feed) block datacenter IPs, so active-fire
> lookups work best when run from a normal residential connection.

<details>
<summary>Running without Docker (manual setup)</summary>

**Back end:**
```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
createdb campapp
psql campapp < ../database/schema.sql
psql campapp < ../database/seed_data.sql
psql campapp < ../database/migration_002_statewide.sql
python app.py            # serves on :5001
```

**Front end** (separate terminal):
```bash
cd frontend
npm install
npm run dev              # serves on :5173
```
</details>

---

## Tech

React · Vite · Leaflet · Flask · PostgreSQL · BeautifulSoup · the NWS, NIFC/IRWIN, and
USFS data sources.

