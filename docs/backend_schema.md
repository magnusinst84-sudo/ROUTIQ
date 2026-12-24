# Backend Schema and Logic: ROUTIQ (v2)

**Status:** Proposal for the Lane 3 owner to review and challenge, December 2026. Replaces the August schema. Matches the Map Layer Spec, the Daily Collector Spec and the Model Build Spec. PostgreSQL with PostGIS, FastAPI.

## 1. Principles

- **Our identifiers only.** `edge_id` and `locality_code` are permanent and assigned by the project. OSM ids and database serial ids never cross a system boundary.
- **Scores are precomputed and versioned.** The backend serves published runs; it does not compute scores. A run is selected by the `published` pointer; rollback moves the pointer.
- **Missing is explicit.** Edges outside every polygon, or with no evidence, have explicit values (`outside_coverage`, tier `insufficient_data`). Nothing is silently absent or zero.
- **Batch publish, not per-record ingest.** The processing machine loads staging tables, then one transaction updates `published`. There are no ingest endpoints for scores or traffic.
- **Routing never queries PostGIS.** The router service loads the graph and costs into memory (decision D13).
- No user accounts, no saved trips, no live tracking.

## 2. Tables

### 2.1 Map layer
```sql
CREATE TABLE zones (
  locality_code TEXT PRIMARY KEY, name TEXT NOT NULL,
  geom GEOMETRY(MultiPolygon,4326) NOT NULL, source TEXT NOT NULL, parent_code TEXT);
CREATE INDEX ON zones USING GIST(geom);

CREATE TABLE nodes (
  node_id BIGINT PRIMARY KEY, geom GEOMETRY(Point,4326) NOT NULL, snapshot_date DATE NOT NULL);

CREATE TABLE edges (
  edge_id BIGINT PRIMARY KEY, mode TEXT NOT NULL DEFAULT 'drive',
  osmid BIGINT, u BIGINT, v BIGINT, key INT,
  highway TEXT, length_m DOUBLE PRECISION NOT NULL, maxspeed DOUBLE PRECISION,
  oneway BOOLEAN, name TEXT, geom GEOMETRY(LineString,4326) NOT NULL,
  locality_code TEXT REFERENCES zones(locality_code),
  outside_coverage BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL DEFAULT 'active',          -- active | retired
  snapshot_date DATE NOT NULL,
  CHECK (locality_code IS NOT NULL OR outside_coverage));
CREATE INDEX ON edges USING GIST(geom);

CREATE TABLE aliases (alias TEXT, locality_code TEXT REFERENCES zones, PRIMARY KEY (alias, locality_code));

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TABLE pois (
  poi_id BIGSERIAL PRIMARY KEY, source TEXT, source_id TEXT, category TEXT, name TEXT,
  aliases TEXT[] NOT NULL DEFAULT '{}', geom GEOMETRY(Point,4326) NOT NULL,
  locality_code TEXT, snapshot_date DATE);
CREATE INDEX ON pois USING GIST(geom);
CREATE INDEX ON pois USING GIN (name gin_trgm_ops);

CREATE TABLE police_stations (id SERIAL PRIMARY KEY, name TEXT NOT NULL, geom GEOMETRY(Point,4326) NOT NULL, source TEXT);
```
Edge identity is maintained across rebuilds by geometry matching; vanished ids are marked `retired`, never reused.

### 2.2 Traffic
```sql
CREATE TABLE tomtom_segments (
  road_id INT PRIMARY KEY, geom GEOMETRY(LineString,4326), frc TEXT,
  free_flow_kph DOUBLE PRECISION, captured_at TIMESTAMPTZ);

CREATE TABLE speed_profile (
  profile_version TEXT, edge_id BIGINT REFERENCES edges, day_type TEXT, bin SMALLINT,
  speed_kph DOUBLE PRECISION NOT NULL, free_flow_kph DOUBLE PRECISION, ratio DOUBLE PRECISION,
  n_obs INT NOT NULL, source TEXT NOT NULL,        -- measured | mirrored | proxy | class_avg
  PRIMARY KEY (profile_version, edge_id, day_type, bin));
```
Raw readings stay in the collector's SQLite database at road level. They are not mirrored into this database.

### 2.3 Crime scores and incidents
```sql
CREATE TABLE edge_crime_score (
  run_id INT, edge_id BIGINT REFERENCES edges, score REAL NOT NULL, confidence REAL NOT NULL,
  tier TEXT NOT NULL,                              -- well_supported | limited | insufficient_data
  n_events INT NOT NULL, PRIMARY KEY (run_id, edge_id));

CREATE TABLE locality_summary (                    -- display only; the router never reads this
  run_id INT, locality_code TEXT REFERENCES zones, score REAL, confidence REAL, tier TEXT NOT NULL,
  n_events INT, reason TEXT, PRIMARY KEY (run_id, locality_code));

CREATE TABLE incidents_public (                    -- cluster-level, redacted excerpts only
  run_id INT, cluster_id INT, locality_code TEXT REFERENCES zones, crime_type TEXT,
  event_time TIMESTAMPTZ, precision TEXT, excerpt TEXT, source_name TEXT, source_url TEXT,
  PRIMARY KEY (run_id, cluster_id));

CREATE TABLE model_runs (
  run_id SERIAL PRIMARY KEY, kind TEXT NOT NULL, config_hash TEXT, code_version TEXT,
  input_snapshot TEXT, created_at TIMESTAMPTZ DEFAULT now(), metrics JSONB, status TEXT);

CREATE TABLE published (kind TEXT PRIMARY KEY, value TEXT NOT NULL);   -- crime: run_id, speed: profile_version
```
Excerpts are short and redacted of private individuals' names and contact details; raw article text never leaves the processing machine.

## 3. Publish procedure
1. The processing machine writes results into staging tables (or a dump).
2. Checks: row counts versus the previous run, no duplicate keys, tier values valid, edges scored not fewer than before, share of edges changing by more than 50% within bounds.
3. One transaction: promote staging rows, insert the `model_runs` row, update `published`.
4. Rollback: point `published` at the previous run. The router reloads on a pointer change.

## 4. API (under `/api/v1`)

Coordinates are `{lat, lng}` objects everywhere except GeoJSON geometry, which is `[lng, lat]`. Bad input returns 422.

| Endpoint | Returns |
|---|---|
| `GET /localities` | Simplified zone polygons with `locality_code`, `name`; static, ETag |
| `GET /risk-layer` | Per `locality_code`: score band, confidence, tier, short reason; frontend joins to cached polygons |
| `GET /incidents/{locality_code}` | Paginated cluster-level incidents (excerpt, type, date, source link) |
| `GET /pois?bbox=&category=` and `/pois/search?q=` | POIs; search uses trigram matching on names and aliases |
| `GET /police-stations?bbox=` | Station markers |
| `POST /route` | See below |
| `GET /health` | Service status, published run ids, profile version |

### `POST /route`
Request:
```json
{ "origin": {"lat": 12.98, "lng": 80.22}, "destination": {"lat": 13.04, "lng": 80.25},
  "preset": "balanced", "depart_at": "2026-12-20T18:30:00+05:30" }
```
`preset` is `fastest`, `balanced` or `safest`. `depart_at` defaults to now and selects the speed-profile cell; crime scores do not vary by time in version 1.

Response:
```json
{ "route_found": true, "reason": null,
  "effective_preset": {"name": "safest", "a_c": 1.8, "capped": true},
  "fastest_route":  { "geometry": {"type":"LineString","coordinates":[[80.22,12.98]]}, "distance_m": 0, "duration_s": 0,
                      "risk_summary": {"mean_risk": 0, "pct_high_risk": 0, "pct_low_confidence": 0},
                      "steps": [] },
  "selected_route": { "geometry": {}, "distance_m": 0, "duration_s": 0, "risk_summary": {}, "steps": [] },
  "flagged_segments": [ {"locality_code": "PJ-EXAMPLE", "tier": "insufficient_data", "position_in_route": "selected"} ],
  "data_freshness": {"crime_run_id": 0, "profile_version": "", "map_snapshot": ""} }
```
Steps merge consecutive edges with the same street name, classify the turn from the bearing change, and give distance and a landmark anchor. Geometry is decimated to about 5 m.

### Route logic
1. Snap origin and destination to the nearest graph nodes; return `outside coverage` if too far.
2. Cost per edge = `travel_time(edge, day_type, bin) × (1 + a_c × crime_risk)`; `insufficient_data` edges add no risk term and are flagged.
3. Run the fastest route, then the preset route. If the preset route exceeds 1.25 × the fastest time, reduce `a_c` by bisection and report the effective value.
4. Return both routes so the interface can compare them.

## 5. Errors

| Case | Response |
|---|---|
| Origin or destination outside the graph | 400 with an explicit message |
| No path between snapped nodes | 200 with `route_found: false` and a reason |
| Invalid preset or time | 422 |
| Published run missing | 503 with a clear message; the service keeps serving the last loaded run if it has one |

## 6. Out of scope
User accounts, saved routes, live position, community ratings, per-record ingest of scores or traffic, serving the graph to the browser.
