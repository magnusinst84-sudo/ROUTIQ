# Backend Schema & Logic — ROUTIQ

**Status:** First-pass proposal — Lane 3 (backend owner) should review and push back before this is treated as final, since it resolves several previously-open contracts (Section 4 of the TRD) by making concrete design calls.

**Stack assumption:** PostgreSQL + PostGIS, FastAPI. Swap freely if the team standardizes differently — the logic below doesn't depend on the specific framework.

---

## 1. Design Principles Behind This Schema

- **Risk scores are precomputed, not calculated per user request.** A user's route query should be fast (spatial lookups + graph search), not blocked on running NLP/geocoding/scoring live. Lane 1's scoring pipeline runs on a schedule (batch job) and writes results into storage; the API layer only reads.
- **Confidence tier is a first-class column, not implied by a missing value.** This directly encodes the App Flow doc's "insufficient data ≠ low risk" requirement — it must be structurally impossible to confuse the two, not a convention someone has to remember.
- **No user accounts.** Nothing in the PRD requires auth — no SOS, no community ratings, no saved routes mentioned. Keeping this out unless the team decides otherwise; adding auth later is a schema migration, not a redesign, so it's safe to defer.
- **α is a request-time parameter, never stored.** Per TRD Section 4 — it only ever exists inside a single API call.

---

## 2. Database Schema

### 2.1 `roads` / graph storage
```sql
CREATE TABLE road_nodes (
    node_id         BIGINT PRIMARY KEY,       -- OSMnx node id
    geom            GEOMETRY(Point, 4326) NOT NULL
);

CREATE TABLE road_edges (
    edge_id         BIGINT PRIMARY KEY,
    from_node       BIGINT REFERENCES road_nodes(node_id),
    to_node         BIGINT REFERENCES road_nodes(node_id),
    geom            GEOMETRY(LineString, 4326) NOT NULL,
    base_cost       DOUBLE PRECISION NOT NULL,  -- distance/time, pre-traffic
    road_name       TEXT
);
CREATE INDEX idx_road_edges_geom ON road_edges USING GIST(geom);
```
Populated once from the OSMnx graph build (TRD 1.7) via an export script — not written to at request time.

### 2.2 `traffic_readings`
```sql
CREATE TABLE traffic_readings (
    id              BIGSERIAL PRIMARY KEY,
    edge_id         BIGINT REFERENCES road_edges(edge_id),
    recorded_at     TIMESTAMPTZ NOT NULL,
    travel_time_sec DOUBLE PRECISION,
    congestion_level SMALLINT   -- e.g. TomTom's own scale, keep raw
);
CREATE INDEX idx_traffic_edge_time ON traffic_readings(edge_id, recorded_at DESC);
```
Written every 3.8 hours per key group by Lane 1's retargeted TomTom collection scripts (TRD 1.1) via the ingestion endpoint (Section 4 below). Old readings can be pruned/aggregated later — not a v1 concern.

### 2.3 `localities`
```sql
CREATE TABLE localities (
    locality_id     SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    source          TEXT NOT NULL,   -- 'police_jurisdiction' | 'landmark_gazetteer' | 'free_text'
    geom            GEOMETRY(Polygon, 4326) NOT NULL
);
CREATE INDEX idx_localities_geom ON localities USING GIST(geom);
```
`source` mirrors the geocoding priority tiers from TRD 1.4 — kept on the locality record itself so downstream consumers know how reliable the boundary is, not just the incidents inside it.

### 2.4 `incidents`
```sql
CREATE TABLE incidents (
    incident_id     BIGSERIAL PRIMARY KEY,
    locality_id     INTEGER REFERENCES localities(locality_id),
    source_type     TEXT NOT NULL,     -- 'news' | 'official_stat' | 'police_report'
    source_url      TEXT,
    reported_at     TIMESTAMPTZ NOT NULL,
    severity        SMALLINT,          -- normalized scale, defined by Lane 1's scoring logic
    geocode_confidence TEXT NOT NULL,  -- 'jurisdiction_match' | 'landmark_match' | 'free_text_match'
    raw_text_excerpt TEXT,             -- short excerpt for incident-transparency UI (2.3), not full article (copyright)
    created_at      TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_incidents_locality_time ON incidents(locality_id, reported_at DESC);
```
This is the table the App Flow's Incident Detail panel (Section 1 of that doc) reads from directly.

### 2.5 `locality_risk_scores`
```sql
CREATE TABLE locality_risk_scores (
    id                  BIGSERIAL PRIMARY KEY,
    locality_id         INTEGER REFERENCES localities(locality_id),
    time_bucket         TEXT NOT NULL,     -- 'day' | 'night' (TRD 1.5 minimum granularity)
    baseline_score      DOUBLE PRECISION,  -- from official stats, nullable if unavailable
    overlay_score       DOUBLE PRECISION,  -- news-derived recency/trend adjustment
    final_score         DOUBLE PRECISION NOT NULL,
    confidence_tier     TEXT NOT NULL,     -- 'official_backed' | 'overlay_only' | 'insufficient_data'
    computed_at         TIMESTAMPTZ NOT NULL,
    model_version       TEXT NOT NULL      -- which scoring model/version produced this, for reproducibility
);
CREATE INDEX idx_risk_locality_bucket ON locality_risk_scores(locality_id, time_bucket, computed_at DESC);
```
`confidence_tier` is the column the UI/UX brief's texture system (solid/hatched/outline) reads directly — this is the structural guarantee that "no data" can't silently render as "low risk." `insufficient_data` rows should still exist (not be omitted) so the frontend has something explicit to check against, rather than inferring absence.

### 2.6 `edge_travel_time_cache`
```sql
CREATE TABLE edge_travel_time_cache (
    edge_id         BIGINT REFERENCES road_edges(edge_id),
    time_bucket     TEXT NOT NULL,
    predicted_travel_time_sec DOUBLE PRECISION NOT NULL,
    source          TEXT NOT NULL,   -- 'live_reading' | 'spatial_proxy' | 'static_fallback'
    computed_at     TIMESTAMPTZ NOT NULL,
    model_version   TEXT NOT NULL,
    PRIMARY KEY (edge_id, time_bucket)
);
```
**Added — fixes a real gap:** `traffic_readings` was previously ingested on a 3.8-hour cycle but never read by `/route` (Section 4/5 below), which only used static `base_cost`. This table is the precomputed output of the traffic-adjusted travel-time model (see `model-planning-doc.md`), and is what actually makes "live traffic" affect a returned route.

**UPDATED — `source` column added:** real Chennai road counts (8,223 named roads, verified) mean only ~1,000 roads get a live TomTom reading even at 10 keys — the other ~88% previously fell straight to a flat class-based `base_cost` guess. A spatial-proxy tier now sits between live and static (nearest polled road of the same class within 1.5km, see `model-planning-doc.md`'s "Coverage Gap" section) — `source` tracks which of the three tiers produced a given row, same discipline as `locality_risk_scores.confidence_tier` (a first-class column, never inferred from a missing value).

### 2.7 `edge_risk_cache`
```sql
CREATE TABLE edge_risk_cache (
    edge_id         BIGINT REFERENCES road_edges(edge_id),
    time_bucket     TEXT NOT NULL,
    edge_risk       DOUBLE PRECISION NOT NULL,   -- see note below: NOT NULL but never a naive default
    confidence_tier TEXT NOT NULL,   -- 'official_backed' | 'overlay_only' | 'insufficient_data' — mirrors locality_risk_scores
    computed_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (edge_id, time_bucket)
);
```
Precomputed by a batch job whenever `locality_risk_scores` updates (spatial join of edge midpoint → locality polygon, per TRD 1.6's formula) — this is what makes request-time routing fast: no live spatial join per user query, just a join against this table plus the request's α.

**`edge_risk` is `NOT NULL` — this used to be a real conflation risk, now resolved explicitly.** Every edge needs *some* stored value because the column can't be null, but that value is never treated as a real risk number when `confidence_tier = 'insufficient_data'`. `/route` (Section 4) excludes any edge carrying that tier from the α-weighted safety multiplier entirely at computation time — it does not impute a city median or default to 0, either of which would let "we don't know" silently read as "confirmed safest." The stored `edge_risk` value for an `insufficient_data` row is a placeholder never consumed by the routing formula, gated purely by `confidence_tier`. `overlay_only` rows are real values but discounted (×0.7) relative to `official_backed` before entering `edge_cost` — see Section 5.

### 2.8 `police_stations`
```sql
CREATE TABLE police_stations (
    id              SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    geom            GEOMETRY(Point, 4326) NOT NULL
);
```
Static reference data (TRD 2.4) — source still needs identifying, flagged as open in the TRD.

### 2.9 `pois`
```sql
CREATE TABLE pois (
    id              TEXT PRIMARY KEY,   -- 'osm_node_<id>' or a curated slug like 'vit_chennai'
    name            TEXT NOT NULL,
    type            TEXT NOT NULL,
    subtype         TEXT,
    geom            GEOMETRY(Point, 4326) NOT NULL,
    aliases         TEXT[] NOT NULL DEFAULT '{}',   -- e.g. ["T. Nagar", "Thyagaraya Nagar"] — see note below
    address         TEXT,
    source          TEXT NOT NULL   -- 'osm' | 'curated' — provenance only, never used to decide what renders
);
CREATE INDEX idx_pois_geom ON pois USING GIST(geom);
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX idx_pois_name_trgm ON pois USING GIN (name gin_trgm_ops);
```
**Previously missing from this schema entirely**, despite `/api/pois` and `/api/pois/search` (Section 4) already assuming it, and Review II explicitly expecting "all tables" to exist by that checkpoint.

**Aliases can't stay empty for OSM-sourced rows.** Chennai place names commonly have multiple real spellings/forms (e.g. "T. Nagar" vs. "Thyagaraya Nagar") — the same informal-naming problem the whole PRD is built around for crime-text extraction also applies to POI search. An empty `aliases` array on OSM rows means search only matches the OSM tag's exact string. Populate aliases for common Chennai locality name variants at load time (fuzzy matching via `pg_trgm`, shown above, helps close gaps but doesn't replace having real alias data for well-known places).

Backs `GET /api/pois` and `GET /api/pois/search` (Section 4) directly.

---

## 3. Data Pipelines (batch jobs, not request-time)

```
[Lane 1 traffic scripts] ──3.8h──▶ traffic_readings
[Lane 1 crime pipeline]  ──periodic─▶ incidents (already geocoded + confidence-tiered by Lane 1's NLP/geocoding logic — backend does not do extraction)
                                          │
                                          ▼
                          [Lane 1 scoring batch job — XGBoost]
                                          │
                                          ▼
                              locality_risk_scores (new rows per run)
                                          │
                                          ▼
                    [edge-risk recompute batch job — spatial join]
                                          │
                                          ▼
                              edge_risk_cache (refreshed)
```

Backend's role in this pipeline is storage + serving, not computation — consistent with TRD's lane split (Lane 1 owns the intelligence, Lane 3 owns the platform it runs on). The scoring batch job itself may run as a scheduled job Lane 3's platform triggers, even though Lane 1 owns its logic — worth agreeing explicitly who owns the *scheduler* for this specific job vs. the ingestion scripts' scheduler (TRD 1.11).

---

## 4. API Endpoints

### `POST /api/v1/route`
Request:
```json
{ "origin": {"lat": 13.05, "lng": 80.21}, "destination": {"lat": 13.08, "lng": 80.25}, "alpha": 0.5, "depart_at": "2026-09-20T22:30:00+05:30" }
```
`depart_at` replaces the earlier single `time_bucket` string — defaults to the current time if omitted. Backend derives **both** the day/night bucket (for `locality_risk_scores`) and the hour×day-of-week bucket (for `edge_travel_time_cache`) from this one timestamp, server-side. This is what makes the frontend's day/night preview toggle actually affect traffic weighting too, not just risk.

Logic:
1. Snap origin/destination to nearest `road_nodes`.
2. Derive `time_bucket` (day/night) and the travel-time model's bucket from `depart_at`.
3. Pull `edge_travel_time_cache` — three-tier fallback: live reading → spatial proxy (nearest polled edge of the same road class within 1.5km) → static `base_cost`. See `model-planning-doc.md`'s "Coverage Gap" section.
4. Pull `edge_risk_cache` rows for the derived time_bucket. Any edge with `confidence_tier = 'insufficient_data'` is excluded from the safety multiplier (not imputed). `overlay_only` edges are discounted ×0.7 relative to `official_backed` before use.
5. Compute `travel_time = edge_travel_time_cache[e]` (whichever tier populated it) OR `base_cost(e)` as absolute last resort; `edge_cost = travel_time × (1 + alpha × adjusted_edge_risk)` for the safety-weighted graph (where `adjusted_edge_risk` is 0 for excluded/insufficient-data edges); use `travel_time` alone for the fastest graph.
6. Run pathfinding twice (fastest, safety-weighted) — see Section 5.
7. For any locality a returned route passes through with `confidence_tier = 'insufficient_data'`, flag it in the response rather than silently including/excluding it.

Response:
```json
{
  "route_found": true,
  "fastest_route": {
    "geometry": { "type": "LineString", "coordinates": [[80.21, 13.05], ["...lng,lat pairs, GeoJSON order"]] },
    "distance_m": 4200, "duration_s": 780,
    "risk_summary": { "pct_length_in_high_risk": 0.12, "mean_edge_risk": 0.31 }
  },
  "safety_route": {
    "geometry": { "type": "LineString", "coordinates": ["..."] },
    "distance_m": 4900, "duration_s": 900,
    "risk_summary": { "pct_length_in_high_risk": 0.03, "mean_edge_risk": 0.09 }
  },
  "flagged_segments": [
    { "locality_id": 12, "confidence_tier": "official_backed", "risk_score": 0.71, "position_in_route": "fastest" }
  ],
  "data_freshness": { "edge_risk_cache": "2026-09-20T18:00:00+05:30", "edge_travel_time_cache": "2026-09-20T22:00:00+05:30" }
}
```
**Additions from the previous version, all previously missing:** `route_found` at the top level (with a reason field when `false` — see Section 7); route geometry as actual GeoJSON `LineString` (`[lng, lat]` order, per spec — this is the one place `{lat,lng}` objects don't apply, since it's a standard geometry format, not a custom field), not a bare `path: [...]`; `risk_summary` per route so the frontend's comparison panel has an actual safety differential to show, not just distance/time; `data_freshness` timestamps at the top level, matching Section 7's stale-cache handling. All non-geometry coordinate fields (`origin`, `destination`) use `{lat, lng}` objects consistently — the previous mix of `[lat,lng]` arrays here and `{lat,lon}` objects in the POI API was a real inconsistency, now standardized.

### `GET /api/v1/risk-layer?bbox=...&depart_at=...`
Returns `localities` geometry + latest `locality_risk_scores` for the visible map viewport — feeds the choropleth (App Flow Map screen, UI/UX Section 4's texture system). Bbox-filtered so the frontend isn't pulling the whole city on every pan. **Caching note:** locality polygons change rarely — serve geometry once and cache it client-side, refresh risk scores separately on their own cadence, rather than re-fetching full polygon geometry on every request. Don't query Postgres edge tables per request for this endpoint; load the graph and current weights into memory and refresh after each batch job run, or slider/pan interactions will be slow.

### `GET /api/v1/incidents/{locality_id}`
Returns recent `incidents` rows for a locality — backs the Incident Detail panel (App Flow Section 1). Paginate; don't return unbounded history.

### `GET /api/v1/police-stations?bbox=...`
Static reference layer.

### `GET /api/v1/pois?bbox=...` / `GET /api/v1/pois/search?q=...`
Serves real OSM + curated POIs (no synthetic data — see `map-rendering-guide.md`). `search` powers the origin/destination autocomplete on the Home/Search screen (`app_flow.md` Section 2) — every `/route` request should be built from a resolved POI's coordinates, not raw typed lat/lng. Response coordinates use `{lat, lng}` objects, matching `/route` — the earlier `{lat, lon}` (note the spelling) shape is retired for consistency.

### `POST /api/v1/ingest/traffic` (internal, called by Lane 1's scripts)
Accepts a batch of `{edge_id, recorded_at, travel_time_sec, congestion_level}` — needs to authenticate the internal caller (even a simple shared secret is fine for a student project; don't over-build this). **Idempotent on `(edge_id, recorded_at)`** — a retried or duplicate-delivered batch shouldn't double-insert the same reading; use `INSERT ... ON CONFLICT DO NOTHING` or an equivalent unique constraint.

### `POST /api/v1/ingest/incidents` (internal, called by Lane 1's crime pipeline)
Accepts already-extracted, already-geocoded, already-confidence-tiered incident records. **Backend does not run NLP or geocoding** — if a payload arrives without a `geocode_confidence` value, reject it rather than guessing, since that value is load-bearing for the UI's insufficient-data distinction.

### `GET /api/v1/health`
Standard liveness check — needed for whatever deployment setup Lane 1 sets up (TRD 1.9).

---

## 5. Route Computation Logic (detail)

```
snap(origin) → node_a
snap(destination) → node_b

travel_time(e) = edge_travel_time_cache[e, time_bucket]   # live reading, spatial proxy, or static fallback — whichever tier populated this row (see edge_travel_time_cache.source)
                 OR base_cost(e)                          # only if even the static-fallback tier hasn't been computed yet

fastest_path = dijkstra(graph, node_a, node_b, weight = travel_time)

# adjusted_edge_risk: 0 for any edge whose confidence_tier = 'insufficient_data'
# (excluded from the safety term entirely, not imputed); overlay_only rows
# discounted ×0.7 relative to official_backed before use here.
safety_graph = graph with edge weights replaced by:
    edge_cost(e) = travel_time(e) × (1 + alpha × adjusted_edge_risk(e, time_bucket))
safety_path = dijkstra(safety_graph, node_a, node_b, weight = edge_cost)

if either path not found:
    → return {"route_found": false, "reason": "..."} (App Flow Section 4's disconnected-graph case)
```
**Validation:** `alpha` should be range-checked (e.g. 0–1) at the API boundary, not trusted as-is — an unbounded or negative α makes the safety-weighted graph meaningless. `edge_risk` values feeding this formula should be normalized to a consistent 0–1 scale before the multiply, so α's effect is predictable regardless of how raw risk scores were computed upstream.

**Open decision carried over from TRD Section 4:** whether this pathfinding step runs inside the backend service or a separate AI/ML service is still deliberately deferred to deployment time. Whichever it is, it should sit behind a clean function boundary (`compute_route(node_a, node_b, weights) -> path`) so relocating it later doesn't require rewriting the API layer — same guidance the TRD already gives, restated here because this is where it actually gets implemented.

---

## 6. Confidence-Tier / Insufficient-Data Handling (explicit, since this has been flagged repeatedly)

- A locality with no `locality_risk_scores` row at all, or a row with `confidence_tier = 'insufficient_data'`, must **never** be treated as equivalent to a low `final_score`. The API should return these as a distinct, explicit state (not a 0 or null that a frontend dev might misinterpret as "safe").
- If a route passes through an `insufficient_data` locality, the `/route` response's `flagged_segments` should say so explicitly — this is what lets the frontend show "no data available here" instead of implying safety.

---

## 7. Error Handling

| Case | Response |
|---|---|
| Origin/destination outside road graph coverage (Chennai bounds) | 400 — explicit "outside coverage area" message, not a generic 404/500 |
| No path exists between snapped nodes | 200 with `{"route_found": false, "reason": "..."}`, not a silent empty array |
| `edge_risk_cache` or `edge_travel_time_cache` stale (batch job hasn't run recently) | Serve anyway, include `data_freshness` timestamps in the response (Section 4) so the frontend *could* surface it later — don't block routing on this for now |
| `alpha` outside 0–1, or `depart_at` unparseable | 422 — reject with a specific message, don't silently clamp or default |
| `/ingest/*` payload missing required confidence/tier fields | 422 — reject, don't backfill a guessed default |

---

## 8. Explicitly Out of Scope for This Schema

- User accounts, auth, saved trips/history — no PRD requirement for these.
- Live position tracking tables — consistent with the no-live-navigation decision already recorded in the PRD/TRD/App Flow docs.
- Community ratings tables — PRD non-goal, deferred.
