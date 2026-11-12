# Lane 3 — Backend / Platform / Database
### Owner: Teammate 2

Source documents this pulls from: `TRD.md` (Lane 3 sections 3.1–3.3), `tech_prerequisites.md`, `backend_schema.md`.

---

## 1. What This Lane Owns

Storage and serving — not computation. Lane 1 produces risk scores and traffic predictions; this lane's job is to store them efficiently, serve them fast at request time, and expose a clean API for Lane 2 to build against. The core design principle throughout `backend_schema.md`: **risk scores are precomputed, not calculated per user request** — a route query should be fast (spatial lookups + graph search), never blocked on live NLP/geocoding/scoring.

## 2. Database Schema (PostgreSQL + PostGIS)

Full detail in `backend_schema.md` — summary of every table this lane owns:

| Table | Purpose |
|---|---|
| `road_nodes` / `road_edges` | Graph storage — populated once from the OSMnx build, not written to at request time |
| `traffic_readings` | Written on a 3.8-hour cycle by Lane 1's collection scripts via the ingestion endpoint |
| `localities` | Locality polygons, with a `source` field tracking geocoding confidence tier |
| `incidents` | Individual reported incidents — backs the Incident Detail panel directly |
| `locality_risk_scores` | Versioned, time-bucketed risk scores — **`confidence_tier` is a first-class column, not an inferred value.** `insufficient_data` rows must still exist explicitly, never be omitted, so the frontend has something concrete to check against |
| `edge_travel_time_cache` | Precomputed traffic-adjusted travel time per edge/time-bucket — replaces static `base_cost` in routing (see `model-planning-doc.md`) |
| `edge_risk_cache` | Precomputed spatial join of locality risk → edge midpoint |
| `police_stations` | Static reference data — source still needs identifying |

**No user accounts, no auth, no saved-trip tables** — nothing in the PRD requires this; adding it later is a schema migration, not a redesign, so it's safe to defer indefinitely.

## 3. API Layer

| Endpoint | Purpose |
|---|---|
| `POST /route` | Accepts origin/destination + α + time_bucket. Returns fastest route, safety-weighted route, and `flagged_segments` for any locality with `insufficient_data`. |
| `GET /risk-layer?bbox=...&time_bucket=...` | Feeds the choropleth — bbox-filtered so the frontend isn't pulling the whole city on every pan |
| `GET /incidents/{locality_id}` | Backs Incident Detail — paginated, not unbounded |
| `GET /police-stations?bbox=...` | Static reference layer |
| `GET /api/pois?bbox=...` / `GET /api/pois/search?q=...` | Real OSM + curated POI data — **no synthetic data, ever, in any environment.** Powers Lane 2's origin/destination autocomplete; every `/route` call should be built from a resolved POI's coordinates, never raw typed lat/lng. |
| `POST /ingest/traffic` (internal) | Receives batches from Lane 1's `collector.py` — needs to authenticate the internal caller (a shared secret is fine for a student project) |
| `POST /ingest/incidents` (internal) | Receives already-extracted, already-geocoded, already-tiered incident records. **This lane does not run NLP or geocoding.** Reject payloads missing `geocode_confidence` rather than guessing — that value is load-bearing for the UI's insufficient-data distinction. |
| `GET /health` | Standard liveness check |

## 4. Route Computation Logic

```
snap(origin) → node_a
snap(destination) → node_b

travel_time(e) = edge_travel_time_cache[e, time_bucket] OR base_cost(e)   # cold-start fallback

fastest_path = dijkstra(graph, node_a, node_b, weight = travel_time)

edge_cost(e) = travel_time(e) × (1 + alpha × edge_risk_cache[e, time_bucket])
safety_path = dijkstra(safety_graph, node_a, node_b, weight = edge_cost)
```
Both sections of `backend_schema.md` (the endpoint logic and the detailed computation walkthrough) are now synced to this formula — earlier drafts had these two sections disagree, since the traffic-time fix landed in one but not the other.

## 5. Confidence-Tier Handling — Non-Negotiable

A locality with no risk-score row at all, or `confidence_tier = 'insufficient_data'`, must **never** be treated as equivalent to a low score. Return it as an explicit, distinct state — not a 0 or null a frontend dev might misread as "safe." If a route passes through one, `flagged_segments` must say so explicitly.

## 6. Error Handling

| Case | Response |
|---|---|
| Origin/destination outside Chennai coverage | 400 — explicit message, not generic 404/500 |
| No path between snapped nodes | 200 with `"route_found": false` and a reason — not a silent empty array |
| `edge_risk_cache` stale | Serve anyway, include a `data_freshness` timestamp for the frontend to surface later |
| `/ingest/*` payload missing confidence/tier fields | 422 — reject, never backfill a guessed default |

## 7. Open Item — Routing Engine Hosting

**Not yet decided.** Whether the actual Dijkstra pathfinding execution runs inside this lane's service or Lane 1's is deliberately deferred to deployment time (TRD Section 3.3). Build the API/service boundary now so this doesn't require a rewrite later: keep `compute_route(node_a, node_b, weights) -> path` behind a clean function interface regardless of which lane ends up calling it.

## 8. Deployment (co-owned with Lane 1)

This lane owns actual hosting/CI for the full stack, since it already owns platform/backend infrastructure — Lane 1 defines what its own services need, this lane handles the mechanics of running them.

## 9. What This Lane Does NOT Own

- Any NLP, geocoding, or risk-scoring computation (Lane 1) — this lane stores and serves the output only
- Frontend rendering or UI/UX decisions (Lane 2)
- Sourcing POI or crime data content itself — receives it already-processed from Lane 1 via the ingestion endpoints
