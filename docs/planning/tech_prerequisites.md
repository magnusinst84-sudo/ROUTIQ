# Tech prerequisites (v2, December 2026)

What each lane needs to be able to do, and the setup to complete before building. Ordered by when it is first needed.

## Lane 1: data, crime pipeline, models

| Skill or tool | Used for | Needed by |
|---|---|---|
| GeoPandas, shapely, pyproj; metric CRS (EPSG:32644) | Gazetteer, overlap and gap checks, coverage report, kernels, buffers | Day 1 |
| PostgreSQL and PostGIS SQL (Docker) | Local processing database, spatial joins, `ST_LineInterpolatePoint`, GIST indexes | Day 1 |
| OSMnx, pinned OSM extract | Graph build, stable edge identity | Days 2 to 3 |
| httpx, feedparser, trafilatura, robots handling | Backfill and daily collection | Days 3 to 5 |
| spaCy with an EntityRuler; rapidfuzz | Extraction and geocoding | Days 4 to 7 |
| Sentence embeddings and clustering | Deduplication | Days 4 to 7 |
| Evaluation statistics: Wilson interval, MAE, rank correlation | Gate, profile error, sensitivity analysis | Days 6 to 9 |
| SQLite WAL, systemd, backups | The collector on AWS | Ongoing |
| igraph or NetworkX | Baseline router and divergence test | Days 4 to 6 |

## Lane 2: frontend

| Skill or tool | Used for |
|---|---|
| GeoJSON handling; MapLibre GL or Leaflet (whichever the app uses) | Polygons, routes, markers |
| SVG patterns (Leaflet) or generated canvas images with `fill-pattern` (MapLibre) | Hatched fills, one per colour class |
| Shared style constants, unit tests for style functions | Map and legend cannot disagree; `insufficient_data` never filled |
| Accessibility basics: contrast ratios, keyboard focus, text alternatives | Amber border, non-colour cues |
| Fixture-first development | Work before the API exists |

## Lane 3: backend

| Skill or tool | Used for |
|---|---|
| FastAPI and pydantic validation | Endpoints and 422 errors |
| PostGIS, psycopg, bulk loading | Map tables, publish procedure |
| igraph or NetworkX, graph routing, bisection on a cost weight | Route service, detour cap |
| Contract testing against JSON schemas | `/route` and the others |
| Docker, backups, restore testing | Local database and safety |

## Cross-lane
Git hygiene (no `.env`, keys, databases or raw articles in the repository); permanent identifiers (`edge_id`, `locality_code`); versioned runs and rollback; a shared `decisions.md`; the invariants in `ROUTIQ_HANDOFF.md` section 9.

## Not required now
Reinforcement learning, GNN traffic models, streetlighting data, a walking graph, transit feeds, Overture POIs, edge context features.

## Setup checklist
Docker with PostGIS running; Python 3.11 environment with the Lane 1 libraries; the spaCy English model; repository cloned with `.env` ignored; the police KML downloaded; the three layer specs and the Master Build Order read by everyone.
