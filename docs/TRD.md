# Technical Requirement Document: ROUTIQ (v2)

**Status:** Draft v2, December 2026. Supersedes the August draft. The detailed build steps live in the three layer specs (`data_layer_specs/`), the Model Build Spec (`model/`) and the Master Build Order (`planning/`); this document fixes the requirements, ownership and contracts they must satisfy.
**City scope:** Chennai. **Team:** 3.

## 0. Roles

| Owner | Lane |
|---|---|
| Tanmay | Lane 1: data collection, crime pipeline, models, architecture |
| Frontend owner | Lane 2: map and interface |
| Shruti | Lane 3: backend, database, routing service |

## 1. Lane 1: data, crime pipeline, models

### 1.1 Traffic collection (built)
- `collector.py` polls TomTom Traffic Flow for 1,000 prioritised roads over 10 keys, 100 roads each, one group per 3.8 hours (elapsed-time scheduler).
- Quota: 20,000 requests per key per month. Every HTTP attempt is logged; a rolling 31-day guard skips a run that would pass 19,900. Time features are computed in Asia/Kolkata.
- Required change: store each road's segment geometry, functional class and free-flow speed (`tomtom_segments`) so readings can be matched to graph edges (Model Build Spec 4.1). Reconcile logged requests against TomTom's dashboard after the first day and whenever the interval changes.

### 1.2 Map foundation (Map Layer Spec)
Pinned OSM extract, drive graph, permanent `edge_id`, frozen gazetteer with `locality_code` and aliases, edge-to-locality assignment (explicit outside-coverage flag), POIs and police stations. Gates: no duplicate `edge_id`, every edge has a code or flag, overlap-and-gap report committed, coverage report committed.

### 1.3 Speed profiles (Model Build Spec, M1)
Match TomTom segments to edges by geometry and direction (95% of polled roads matched, spot-checked). Estimate speed ratios per edge, day type and time bin with shrinkage toward the road-class mean. Every value carries `source` (`measured`, `mirrored`, `proxy`, `class_avg`), `n_obs` and an imputed flag. Evaluation by held-out time and held-out roads against free-flow and class-average baselines.

### 1.4 Crime collection (Backfill and Daily specs)
Archive audit first; sources that fail robots, terms or archive depth are dropped. A resumable job table for the 24-month backfill; a daily collector for new articles; one shared core library. Raw HTML and text kept. Politeness rules (identified user-agent, at least 2 to 3 seconds between requests per host, backoff, no evasion). A coverage report (articles per source per month) is a required output.

### 1.5 Extraction, geocoding, deduplication
- Extraction: spaCy with an EntityRuler built from the gazetteer. Every stored place must be an exact substring of the article at stored offsets; a test enforces this. Location role (scene, accused origin, court, hospital, police station, other) is tagged and only scene feeds geocoding.
- Geocoding tiers: exact landmark or street, then locality polygon, then labelled fuzzy fallback. A bare generic token ("Nagar") matches nothing. Output precision tier and geometry.
- Deduplication: embedding clusters within a three-day window and shared locality or 1 km; one cluster is one incident.
- Any LLM use is allowed only after the gate, returning verified offsets; rejections are logged as the measured hallucination rate.

### 1.6 Edge crime scoring (Model Build Spec, M2)
Event weight is severity × decay × precision × role; spatial allocation by mass with a Gaussian kernel (street, landmark) or an equal split (neighbourhood); exposure normalisation; shrinkage toward the locality mean; confidence from effective evidence; tiers from confidence (`well_supported`, `limited`, `insufficient_data`). Full recompute every run; outputs versioned by `run_id`; a `published` pointer selects the live run and allows rollback. All parameters are placeholders in config, reported with a sensitivity analysis. Accident scores are separate.

### 1.7 Validation gate
A locked 150-article holdout drawn before tuning, stratified by source and month. Label 50 first, double-label 10 with a second person, keep a separate dev set. Report accuracy with a Wilson interval. A human decides pass or fail; nothing downstream is scored on real data before that decision.

### 1.8 Maintainer agent (after the core)
Watches source health, mines unresolved place names into proposed aliases, drafts selector repairs checked against saved fixtures, and runs candidate extractor versions in shadow. It never changes weights, tier rules or severity, never sees the holdout labels, and cannot move the published pointer without human approval.

### 1.9 Operations
AWS collects (small instance); heavy processing runs on the laptop in batch; results are loaded into the backend database by an atomic publish step. Daily backups; pull a copy at least weekly; the AWS free plan closes around May 9, 2027, so the final data pull happens well before then.

### 1.10 Integration
End-to-end tests across identifiers, the publish step and the API (section 4).

## 2. Lane 2: frontend

- Layer order: basemap, locality fill, outline, police stations, POIs (zoom-filtered), route lines, markers, popups.
- Style constants in one file shared by map and legend. Fill by score band (amber higher, teal lower, never red); texture by tier: solid (`well_supported`), hatched (`limited`), outline with no fill (`insufficient_data`). A test asserts that `insufficient_data` can never render with a fill. Darker border on amber.
- Search: POI autocomplete plus dropped pin or one-time location; coordinates as `{lat, lng}`.
- Presets Fastest, Balanced, Safest, re-queried on selection. Time-of-travel control affects the traffic estimate only.
- Route display: fastest solid, selected route dashed, text labels as well as colour; steps list; risk summary; flagged areas.
- Incident panel keyed by `locality_code`; states for no route, outside coverage, insufficient data, loading and errors; persistent disclaimer link; attribution displayed; no OSM public tiles in production.
- Web only, responsive.

## 3. Lane 3: backend

- Database: PostgreSQL with PostGIS holding the published map data and scores (schema in `backend_schema.md`).
- Router service in the backend (decision D13, default): the graph and per-edge costs load into memory at start and when the published pointer or profile version changes. PostGIS is not queried at route time. A `compute_route` function boundary is kept so the engine can move later.
- Publishing is a batch load from the processing machine into staging tables followed by one transaction that moves the `published` pointer. There are no per-record ingest endpoints for scores or traffic.
- API under `/api/v1`, coordinates as `{lat, lng}` objects except GeoJSON geometry (`[lng, lat]`), validation with 422 on bad input, gzip, cache headers on static data.

## 4. Shared contracts

| Contract | Rule |
|---|---|
| Identifiers | `edge_id` and `locality_code` are permanent and assigned by us; OSM ids and serial ids never cross systems |
| Tiers | `well_supported`, `limited`, `insufficient_data`; derived from confidence thresholds in config |
| Versions | `run_id` (crime), `profile_version` (speed), `snapshot_date` (map), `config_hash` on every run |
| Missing is explicit | An edge or polygon without evidence has an explicit row or flag; never a silent gap or a zero that reads as safe |
| Time | Stored in UTC with offset; day type and bins computed in Asia/Kolkata |
| Excerpts | Short, redacted, no private individuals' names or contact details; raw article text stays local |
| Route response | See `backend_schema.md` section 4 |

## 5. Sequencing

The order, gates and branch conditions are in `planning/ROUTIQ_Master_Build_Order.md`. The map foundation (identifiers, gazetteer) comes first because every other component joins to it. The validation gate blocks real scoring. The fake-score divergence test runs as soon as the baseline router exists.

## 6. Open decisions

D1 to D13 in the Master Build Order, section 3, with defaults. D13 (router in the backend) is new in this version.
