# Humanitarian Discovery Map

Finds **information blind spots** in a disaster scope and drives exploration missions to close them.
Principle: *absence of reports is not absence of needs.* Page: **Discovery Map** (`/discovery`, coordinator and operator workspaces).

## Data sources
| Source | Used for |
|---|---|
| `discovery_zones` | Monitored zones per incident: an optional `polygon` (`[[lat, lon], ...]`, exact shape used for all membership tests) plus its bounding box; zones without a polygon are plain rectangles, with optional `population_estimate`, `exposure`, `accessibility` |
| `discovery_observations` | Field evidence: `request_origin`, `collection`, `visit`, `assessment`; `observed_at` (event time) vs `recorded_at` (sync time); `trusted` = submitted by an authenticated, authorized field user |
| `reports` (existing) | Reports with coordinates inside a zone count as unverified/verified requests |
| `mesh_packets` (existing, mobile mesh sync) | Only the coordinates of accepted SOS packets (unverified request origins); payload text is never read or exposed |
| `discovery_missions` + `missions`/`assignments` (existing) | Each discovery mission creates a regular assessment `Mission` and an `Assignment` for the team |

## Detection rules (`backend/app/services/discovery.py`, `CONFIG`)
Information coverage is derived **only** from evidence, independent of mission status, accessibility, communication and needs:

1. trusted assessment (outcome ≠ inaccessible) → **ASSESSED**
2. else trusted visit/collection → **VISITED**
3. else any request evidence (unverified observation, report, mesh packet) → **REPORTED**
4. else → **UNKNOWN**
5. if the best level's newest evidence is older than `stale_hours` (72 h) → **STALE**

Blind spots = UNKNOWN + STALE. Consequences by design: a request never makes a zone assessed or safe; a visit is not an assessment; a silent zone is *unknown*, never a "confirmed blackout"; untrusted reports of connectivity cannot clear a blind spot (only trusted submissions count); completing a mission does **not** assess the zone (the API returns `assessment_required`).

## Priority (information-gathering priority, **not** severity)
Weighted score 0-100: population 25, exposure 20, information gap 25, time since last assessment 15, neighbouring verified risk 15 (`CONFIG.weights`). High ≥ 60, Medium ≥ 35, else Low. **Missing inputs score a neutral 0.5 (never 0) and are listed in the explanation.**

## Coverage statistic
`coverage % = zones with a trusted assessment < 72 h old ÷ all monitored zones` for the selected incident. It is not the share of people rescued or needs fulfilled.

## API (`/api/v1/discovery`, all authenticated)
- `GET /map?incident_id=` — zones, status, priority, layer data, stats, ranking, missions (needs incident read access)
- `GET /teams?incident_id=` — available volunteers (ops roles)
- `POST /missions` — create for a zone (owner/admin/coordinator/operator); `409` if the zone has an active mission unless `allow_duplicate` **and** org admin
- `POST /missions/{id}/transition` — `assign | start | complete | cancel | inaccessible` (pending→assigned→in_progress→completed; cancelled / inaccessible). The assigned user may start/complete/mark inaccessible
- `POST /missions/{id}/observations` — field sync contract for the mobile app: `{observations:[{kind, observed_at, lat?, lon?, request_count?, outcome?, note?}]}`. Validates coordinates (inside zone), timestamps (≤14 days old, not future), counts, outcomes; mission must be `in_progress`; **assessments require an assessor-level role**
- Every mission/observation change writes an `audit_events` row. Map coordinates are rounded to ~1 km; no public endpoint exposes any of this.

## Limitations / missing contracts (for the backend owner)
- Real boundaries/population/exposure data need an import path; the seeded irregular polygons are synthetic.
- **Confirmed aid deliveries per zone** are not derivable (`deliveries` link to missions, not zones) — shown as unavailable in the API (`confirmed_deliveries: null`). Needs a zone link on deliveries.
- Mobile: the app does not yet upload visit/collection/assessment records to `/observations`; today only SOS packets flow via `POST /offline/packets` (they appear as unverified request origins). Device-level trust (untrusted device connectivity claims) is not modelled — such claims are simply not accepted as evidence.
- The map is Leaflet over OpenStreetMap tiles. The public OSM server needs internet and sees which areas are viewed, so for field deployments set `VITE_TILE_URL` to a self-hosted/offline tile server (zones still draw if tiles fail to load). The UI is English-only (the app has no i18n layer).
- Seed grids are centred on inland areas so no zone covers the sea (the demo has no land/sea mask: real deployments should import real boundaries). Seed data: `backend/seed_demo.py` (Bejaia incident: 1 assessed, 2 stale, 3 unknown, reported/visited zones, one inaccessible, one in-progress mission).

## Tests
`backend/tests/test_api/test_discovery.py` covers classification (UNKNOWN/REPORTED/STALE/ASSESSED/VISITED), mission lifecycle, duplicate prevention, completion-without-assessment, sync updating the map, role enforcement and validation.
