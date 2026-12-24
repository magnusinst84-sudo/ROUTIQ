# Lane 3: backend, database, routing service (v2)

**Owner:** Shruti. **Updated:** December 2026. Requirements: `core/TRD.md` section 3; schema and API: `core/backend_schema.md`; routing: `model/ROUTIQ_Model_Build_Spec.md` section 6.

## 1. What this lane owns
The PostGIS database, the API, the in-memory router, the publish procedure and its checks, and the contract tests. Lane 1 supplies data and a published pointer; Lane 3 serves it.

## 2. Tasks

| ID | Task | Depends on | Gate |
|---|---|---|---|
| 3.1 | Local PostGIS (Docker); apply the v2 schema; run the SQL against a real PostGIS | Schema | All tables created |
| 3.2 | Loaders for `nodes`, `edges`, `zones`, `aliases`, `pois`, `police_stations` from Lane 1's files | Lane 1 files | Row counts match; no duplicate `edge_id`; every edge has a code or an outside-coverage flag |
| 3.3 | Endpoints against fixtures first: `/localities`, `/risk-layer`, `/incidents/{locality_code}`, `/pois`, `/pois/search`, `/police-stations`, `/health` | Handoff packet | Contract tests pass; 422 on bad input |
| 3.4 | Route service: load the graph and per-edge costs into memory with igraph or NetworkX (measure latency on the full graph); pick the speed-profile cell from `depart_at`; cost formula; presets; detour cap by bisection; risk summary; flags | 3.2, `speed_profile`, `edge_crime_score` | Fastest route end to end first; then presets |
| 3.5 | Turn steps: merge same-name edges, bearing-based turn class, distance and landmark anchor | 3.4 | Steps readable on three sample routes |
| 3.6 | Publish procedure: staging tables, checks, one transaction that updates `published`, rollback by pointer; router reloads on a pointer change | Lane 1 outputs | Rollback restores previous scores exactly |
| 3.7 | Contract tests for `/route` (request, response, `route_found: false` cases, outside-coverage error) | 3.4 | Tests pass |
| 3.8 | Hosting: backend and database on the laptop for the demo; a cloud option later | Decision D9 | Demo runs from a clean start |
| 3.9 | Backups of the database and the published runs | 3.6 | Restore tested once |

## 3. Retired
The per-record ingest endpoints for traffic, incidents and risk scores (batch publish replaces them); the old edge-travel-time and edge-risk cache tables; the traffic ingest adapter.

## 4. Open items for this lane
Confirm D13 (router in the backend); confirm identifiers and tier names; confirm that local `edges.id` mappings are no longer used (`edge_id` is permanent); measure NetworkX versus igraph latency before choosing.

## 5. Not owned
Scoring and models, scraping, frontend rendering.
