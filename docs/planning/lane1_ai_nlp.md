# Lane 1: data, crime pipeline, models, architecture (v2)

**Owner:** Tanmay. **Updated:** December 2026. Source of requirements: `core/TRD.md` section 1; task IDs 1.1 to 1.10 follow the TRD's numbering. Build steps: the layer specs in `data_layer_specs/`, `model/ROUTIQ_Model_Build_Spec.md`, and `planning/ROUTIQ_Master_Build_Order.md`.

## 1. What this lane owns
Traffic collection and speed profiles; the map foundation (graph, `edge_id`, gazetteer, edge-to-locality); the crime pipeline (backfill, daily collector, extraction, geocoding, dedupe, edge scoring); the validation gate; the maintainer agent; and the data handed to Lane 3. Lane 1 produces files and tables; Lane 3 loads and serves them.

## 2. Tasks

| ID | Task | Spec | Depends on | Gate | Status (Dec 2026) |
|---|---|---|---|---|---|
| 1.1 | Traffic collection: reconcile usage with TomTom's dashboard; store segment geometry, `frc`, free-flow speed (D10); weekly backup pull | Model spec 4.1; cloud guide | none | Counts agree; geometry fields confirmed on a real response | Collector built and reported running; patch and reconciliation not done |
| 1.2 | Map foundation: pinned OSM extract, drive graph, permanent `edge_id`, frozen gazetteer with `locality_code` and aliases, edge-to-locality, POIs and police stations, coverage report | Map spec 5 | KML download | No duplicate ids; every edge has a code or flag; overlap-and-gap and coverage reports committed | Not built |
| 1.3 | Speed profiles: match TomTom segments to edges, estimator with shrinkage, source tags, held-out evaluation | Model spec 4 | 1.1, 1.2 | 95% of polled roads matched; beats baselines on held-out time | Not built |
| 1.4 | Crime collection: archive audit, backfill job table and fetch, daily collector | Backfill spec; Daily spec 7.1 | audit verdicts | Kill and restart test; coverage report per source and month | Not built |
| 1.5 | Extraction, geocoding, deduplication | Daily spec 7.3 to 7.5 | 1.2 (gazetteer), 1.4 | Seven tests in the daily spec pass offline | Not built |
| 1.6 | Edge crime scoring, confidence, tiers, publish by pointer | Model spec 5; Daily spec 7.6, 7.7 | 1.5 | Mass conservation and rollback tests; sensitivity analysis | Not built |
| 1.7 | Validation gate: lock a 150-article holdout, label 50, double-label 10, accuracy with a Wilson interval | Backfill spec 9 | 1.4 | A human decides pass or fail | Not started |
| 1.8 | Maintainer agent v0: watcher, alias miner, selector repair, shadow runner | Master order P11 | 1.5 to 1.7 | One approved improvement with before and after metrics | Designed |
| 1.9 | Operations: daily collector cutover with a one-week overlap, monitoring and alerts, backups, final AWS data pull | Backfill spec 10; Daily spec 9; cloud guide | 1.6 | Three days unattended; alerts tested; restore tested | Not built |
| 1.10 | Integration: baseline router and fake-score divergence test (with Lane 3's graph loader); handoff packets for Lanes 2 and 3; end-to-end tests | Model spec 6.5; Master order sections 5 to 7 | 1.2; decisions D1 to D13 | Routes differ or the plan changes; packets acknowledged | Not started |
| 1.11 | Streetlighting signal (conditional, uncommitted) | PRD section 7 | none | Only if a Chennai data source is verified | Uncommitted |

## 3. Tests Lane 1 owns
Quota guard and idempotent collection; segment geometry stored; unique `edge_id`; gazetteer valid and frozen; matching deterministic; span grounding; "Nagar" alone matches nothing; pipeline idempotency; dedupe; missing-is-not-safe; decay; mass conservation and length invariance; rollback; profile beats baselines; reproducible runs.

## 4. Hand-offs
To Lane 3: `edges`, `nodes`, `zones` (gazetteer GeoJSON), `aliases`, `pois`, `police_stations`, `speed_profile`, `edge_crime_score`, `locality_summary`, `incidents_public`, `model_runs`, each with load scripts and a published-pointer value. To Lane 2: gazetteer GeoJSON, style constants (tiers, textures, bands), fixture score file, a sample route response.

## 5. Not owned by this lane
Frontend rendering, API implementation, the router service (Lane 3, decision D13), cloud account administration.

## 6. Constraints
Heavy processing runs on the laptop (the AWS instance only collects). Placeholder parameters stay labelled. Describe results as exposure to reported incidents. No fabricated data, sources or citations.

## 7. Decisions this lane waits on
D1 to D5 and D8 to D12 in the Master Build Order. The coverage report decides D5; the archive audit decides D12.
