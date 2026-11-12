# Technical Requirement Document — ROUTIQ

**Status:** Draft
**City scope:** Chennai, Tamil Nadu
**Team:** 3 — role split below
**Build status:** From scratch. Only a TomTom traffic-collection pipeline exists, and it was built for a different city — it needs re-scoping to Chennai roads before reuse (see PRD Risk 7). Road graph, NLP, geocoding, scoring, and routing are all unbuilt.

---

## 0. Role Split (as given)

| Owner      | Area                                   |
| ---------- | -------------------------------------- |
| Tanmay     | AI / Data / NLP + overall architecture |
| Teammate 1 | Frontend / maps / UI                   |
| Teammate 2 | Backend / platform / database          |

This document is organized by these three lanes, plus a shared-contracts section, since the lanes only work if the interfaces between them are fixed early — otherwise "architecture" ownership becomes retroactive firefighting when Teammate 1/2's assumptions don't match what the AI/NLP pipeline actually outputs.

---

## Lane 1 — AI / Data / NLP

### 1.1 Data Collection
- Retarget existing TomTom traffic collection scripts from prior city scope to Chennai road list.
- Requirement: enumerate Chennai roads/segments to poll — this list doesn't exist yet and blocks the scheduler config. **UPDATED:** the old "480 named roads" figure was Thane-specific and doesn't transfer — Chennai's road count came back at 8,223 named roads (verified). The actual approach: full drivable network for routing (no road-class filtering), but the *live TomTom polling list* is capped at a budget-derived ceiling (1,000 roads across **10** keys, 100 roads per key; TomTom's quota is 20,000 requests per key per month, and a 3.8-hour polling interval projects 19,579 requests in a 31-day month) and prioritized by road class (arterials first) then length — see `build_road_list.py` / `chennai_config.py`. Excluded roads (the remaining ~7,223) stay in the routing graph but don't get a live reading — they resolve through a three-tier fallback: live reading → spatial proxy (nearest polled road of the same class within 1.5km) → static class-based estimate. See `model-planning-doc.md`'s "Coverage Gap" section.
- Scheduler: elapsed-time polling, one run per key group every 3.8 hours (next run = last actual run + interval, read from the database so restarts don't reset it), with a runtime quota guard that counts every request against a rolling 31-day window. Output format must match what the routing/backend layer expects (see Section 4).

### 1.2 Crime Data Ingestion
- Sources: news articles (scraped or API-fed), police press releases/FIRs where accessible, and official statistics (Tamil Nadu police open data portals / data.gov.in — **availability/granularity for Chennai unverified, check before committing to this as the baseline source**, per PRD Risk 2).
- Output: raw text + source metadata (timestamp, source type, URL) — timestamp is required for the recency-weighting step in 1.4.

### 1.3 NLP Extraction (NER)
- Extract location mentions from text at whatever granularity they appear — landmark, road, sub-city zone, or police jurisdiction name, sometimes multiple per article.
- Tooling: spaCy (baseline/fast) or LLM-based structured extraction (higher accuracy, higher cost/latency) — decide after the validation gate below, not before.
- **Gate (do this first, before any downstream layer is built):** hand-label ~50 Chennai crime articles, run extraction, measure accurate-geocode rate end-to-end (extraction → geocoding, see 1.4). If <~70%, stop and rework extraction/geocoding approach before building risk scoring or routing integration on top of it. This is a hard dependency for every other component in this section.

### 1.4 Geocoding
- Priority order (highest confidence first):
  1. Police jurisdiction name match → official GIS polygon (most reliable per manual review — jurisdiction boundaries are fixed and official, unlike landmarks).
  2. Landmark gazetteer match (needs a Chennai landmark gazetteer — doesn't exist yet, has to be built or sourced).
  3. Free-text locality match — last resort, wide uncertainty, should be flagged as low-confidence downstream rather than treated equivalently to 1/2.
- Output: incident → locality polygon mapping, with a confidence tier attached (not just a point).

### 1.5 Risk Scoring
- Two-layer model, not single-source:
  - **Baseline:** official crime statistics per locality (subject to 1.2's data-availability check).
  - **Overlay:** news-derived incidents, applied as a recency/trend adjustment on the baseline, weighted by severity + recency + time-of-day.
- Output: one risk score per locality per time-bucket (day/night at minimum), versioned so the backend can serve historical scores if needed later.
- Requirement: score must carry the underlying incident list it was derived from (for the frontend's "incident transparency" feature — Section 2.3) — don't collapse to a bare number.

### 1.6 ML Scoring Layer (Routing Cost)
- **Architecture clarification, own this explicitly with the team:** the model does not route. It produces the risk/cost value used as an edge weight. Path-finding itself is a graph search (Dijkstra/A*-family), which may sit in the AI/NLP lane or the backend's — decide and document (see Section 4).
- Phase 1: XGBoost. **Target and features, defined to avoid circularity:** the target is a *refined edge-level risk value*, not a bare copy of the locality score the edge falls inside — if the target were literally the locality score, the model would just be re-deriving what the spatial join already computed, doing no real work. Features: locality baseline score, locality overlay score, road class, time-of-day/time-bucket, distance from edge midpoint to locality boundary (an edge near a boundary shouldn't inherit the full weight of either adjacent locality's score uncritically), and any other route-prediction-style features the team finds useful (segment length, connectivity). The model learns how these combine into a smoothed, edge-specific value — locality score is one input among several, not the output being reproduced.
- Phase 2 (explicitly later-roadmap, not this build cycle): DQN-based RL agent replacing/augmenting the XGBoost layer.
- Formula (shared contract with backend):
  ```
  edge_risk = XGBoost(locality_baseline, locality_overlay, road_class, time_bucket, distance_to_boundary, ...)
  edge_cost = travel_time × (1 + α × edge_risk)
  ```
  `travel_time` comes from the traffic-adjusted travel-time model (1.6b), not a static pre-traffic value. `α` is the safety-sensitivity weight behind the Fastest/Cautious toggle — needs to be a parameter the backend can pass per-request, not hardcoded in the scoring service.
- **Insufficient-data handling:** edges falling in an `insufficient_data` locality are excluded from the α-weighted safety term at route-computation time, not imputed with a default value (city median, 0, etc.) — see `backend_schema.md` Section 4 and PRD Risk 4b. `overlay_only` scores are discounted relative to `official_backed` before entering this formula, not weighted equally.

### 1.6b Traffic-Adjusted Travel-Time Model
- **Gap this closes:** 1.1's traffic collection was previously ingested but never used by the routing formula in 1.6/3.2 — routes were computed on static pre-traffic `base_cost` only, contradicting the PRD's "live traffic" pitch.
- Trains only on `traffic_readings` (self-supervised: predict a future reading from past readings on the same edge) — no trip-completion data required or collected, matching the no-user-accounts decision in `backend_schema.md`.
- Stage 1: historical travel-time profile per edge × time-bucket. Stage 2 (optional): gradient-boosted correction model — only build if Stage 1's measured error justifies it.
- **Three-tier fallback, not two:** live reading (the ~1,000 polled roads) → spatial proxy (nearest polled road of the same class within 1.5km) → static class-based estimate. Real Chennai numbers (8,223 named roads, ~1,000 pollable at 10 keys) mean a two-tier chain would leave ~88% of roads on a permanent flat guess — the spatial-proxy tier exists specifically to close that gap. See `model-planning-doc.md`'s "Coverage Gap" section for the full reasoning.
- Output feeds `edge_travel_time_cache` (see `backend_schema.md` 2.6), which replaces static `base_cost` in the `edge_cost` formula (1.6) — the `source` column on that table tracks which tier populated each row.
- Full detail: `model-planning-doc.md`.

### 1.7 Road Graph (Architecture-level, coordinate with backend)
- OSMnx graph construction for Chennai — unstarted. Decide with Teammate 2 whether this lives in the AI/NLP service or backend's, since routing/pathfinding (1.6) depends on it and backend likely owns serving it.

### 1.8 Streetlighting Signal (flagged, not committed)
- Do not build this until a data-availability check for Chennai is done: OSM lighting tags are sparse/inconsistent in India, and satellite nightlight data (VIIRS-class) is ~500m resolution — road-segment-level claims from that data would be unsupportable. Spend a day checking coverage before writing extraction code for this.

### 1.9 Deployment (co-owned with Lane 3 — moved from sole Lane 1 ownership, see `tech_prerequisites.md`)
- Overall system deployment (where the full stack runs — hosting choice, env config, deploy pipeline for all three lanes' services). Lane 1 defines what needs deploying (its own services); Lane 3 owns the actual hosting/CI given it already owns platform/backend infrastructure. Reassigned because Lane 1 was carrying deployment on top of the two highest-uncertainty new-skill areas (NER, GIS) in the whole project.

### 1.10 Overall Flow Integration
- Own end-to-end integration across lanes: verifying that AI/NLP output → backend storage/serving → frontend rendering actually connects correctly at each handoff (Section 4's shared contracts), and debugging cross-lane breakage when it doesn't.

### 1.11 Platform / Scheduling
- Task-queue/cron infra to run the ingestion scripts (1.1, 1.2) on schedule and handle failures (source down, rate limits).

---

## Lane 2 — Frontend / Maps / UI

### 2.1 Map Rendering
- Choropleth layer: shade localities by risk score (from 1.5's output) — needs a defined color scale and legend that doesn't read as alarmist (ties to PRD Section 11 framing commitment).
- **Confidence-tier texture, not color alone:** solid fill (official-stats backed), hatched (overlay-only), outline-only-no-fill (insufficient data) — per `ui_ux_design_brief.md` Section 4. This is structural, not optional polish: an area with no data must never render identically to a confirmed-low-risk area.
- Base map: Leaflet or Mapbox GL — decide based on team familiarity/cost, not covered by this doc.

### 2.1b Search / POI UI (previously missing from this section)
- Origin/destination fields with real-POI autocomplete (`GET /api/pois/search`) — no free-text-to-coordinate guessing, per `map-rendering-guide.md`.
- Dropped-pin / "use my location" (one-time, non-tracking) also allowed alongside POI search — a real trip doesn't always start exactly at a named POI, and a dropped pin still resolves to real graph-snapped coordinates, not typed free text.
- α control: presets (Fastest / Balanced / Cautious), not a raw continuous slider — re-query the backend on selection, not on every drag, since each α change is a network round-trip (TRD Section 4 shared contract).

### 2.2 Route Display
- Render two routes per query: fastest vs. safety-weighted (both come from backend's routing endpoint — Section 3.2).
- Route-reveal animation: line draws itself from origin to destination on query results loading (progressive stroke, ~400–600ms ease-out) — one-time per query result, not persistent.
- **No live navigation** — no moving position marker, GPS tracking, or continuous recalculation during a trip (see PRD non-goals). No location-permissions handling or real-time polling infra needed for this lane.
- α control (see 2.1b) — passes through to backend per-request, not a frontend-only visual filter.
- Time-of-day context: request carries a `depart_at` timestamp (default: now); backend derives the correct time-bucket server-side. UI needs an explicit day/night preview toggle for exploring off-default times.
- **Route Comparison panel must show the safety differential** (incident count or risk-score delta between the two routes), not just distance/time stats — otherwise there's no visible reason to pick the slower route.

### 2.3 Incident Transparency UI
- When a locality/route segment is shown as high-risk, surface the specific incidents behind that score (from 1.5's output) — not just a colored zone. This is a stated product requirement (PRD Section 6), not optional polish.

### 2.3b Error and Insufficient-Data States (previously missing from this section)
- Distinct visual/UI state for `insufficient_data` — never rendered identically to confirmed-low-risk (see 2.1's texture system).
- Explicit states for: no route found, origin/destination outside Chennai coverage, safest route identical to fastest (common at low α — should read as confirmation, not a bug), origin equals destination, no POI search results, backend/scoring failure.
- **Framing disclaimer touchpoint** (PRD Section 11): persistent, low-friction (e.g. small icon near the risk legend), reachable any time — a one-time onboarding modal alone doesn't satisfy this.

### 2.4 Supporting Map Layers
- Nearby police stations as static/queryable markers. **Data source:** the Overpass query already used for POIs (`map-rendering-guide.md`) pulls `amenity=police` — this is not actually unidentified, just needs Chennai-specific coverage verified before treating it as complete.

---

## Lane 3 — Backend / Platform / Database

### 3.1 Data Storage
- PostGIS (recommended over flat lat/lng tables given the spatial-join requirements in 1.6) — decide based on team's Postgres/GIS familiarity, flag if this is a new tool for the team since it has a learning curve.
- Schemas needed: raw incident records (with confidence tier from 1.4), locality risk scores (versioned/time-bucketed), road graph/edges, traffic data.

### 3.2 API Layer
- Route-scoring endpoint: accepts origin/destination + α parameter, returns fastest route and safety-weighted route.
- Must expose the incident-transparency data (2.3) alongside route/area risk, not as a separate uncoordinated endpoint.
- Ingestion infra: an endpoint or queue that the AI/NLP lane's (1.1) traffic/crime collection scripts push data into, plus scheduling/orchestration to run those scripts on a cadence and handle failures (source down, rate limits) — AI/NLP owns the scripts, backend owns the pipe they write into and what runs them.
- POI search/autocomplete endpoint (`GET /api/pois/search`) — serves real OSM + curated POIs only, no synthetic data (see `map-rendering-guide.md`). Origin/destination on the Home/Search screen must resolve through this, not accept raw typed coordinates.

### 3.3 Routing Engine Hosting
- Pathfinding execution (Dijkstra/A*-family over OSMnx graph). **Ownership (Lane 1 vs. Lane 3) deliberately deferred to deployment time — not resolved in this document.** Build the API/service boundary so routing logic sits behind a clean interface, so whichever lane ends up hosting it isn't a rewrite.

---

## 4. Shared Contracts (cross-lane — must be agreed before parallel work starts)

These are the interfaces where a wrong assumption in one lane breaks another lane's work silently until integration — fix them first.

| Contract | Between | Status |
|---|---|---|
| Locality risk score schema (fields, confidence tier, incident list, time-bucketing) | AI/NLP → Backend, Backend → Frontend | Defined — `backend_schema.md` Sections 2.4–2.5 |
| Edge-weight/routing-cost interface (`edge_cost` formula inputs/outputs) | AI/ML → Backend | Formula and XGBoost target defined (1.6) — which service computes it (ML service vs. backend) is unresolved |
| α (safety-sensitivity) parameter passing | Frontend → Backend → ML | Request-time parameter, presets not raw slider (2.1b) |
| Road graph ownership (construction + serving) | AI/architecture → Backend | Effectively decided: Lane 1 builds it, Lane 3's backend serves it |
| Routing engine hosting (Lane 1 vs. Lane 3) | AI/architecture → Backend | **Deliberately deferred to deployment time — see 3.3. Not a blocker for parallel work, but the API boundary must not assume either answer.** |
| Chennai road list for traffic polling | AI/Data | **Resolved and verified — 8,223 named roads, 1,000 live-polled across 10 keys** |
| Traffic-adjusted travel-time cache schema (`edge_travel_time_cache`) | AI/ML → Backend | Defined (1.6b, `model-planning-doc.md`) — three-tier fallback, `source` column tracks which tier |
| Coordinate format across all endpoints | Backend → Frontend | `{lat, lng}` objects everywhere except literal GeoJSON geometry fields (`[lng, lat]` per spec, unavoidable) |
| Time-bucket derivation | Frontend → Backend | Requests carry a single `depart_at` timestamp (default: now); backend derives day/night and hour×day-of-week buckets server-side, not the frontend |
| Locality partition scheme | AI/NLP → Backend | Police jurisdictions primary, wards as fallback where jurisdiction polygons don't exist — **verify Chennai jurisdiction polygons are actually obtainable before building against this assumption** |

---

## 5. Sequencing Dependency (why this can't fully parallelize from day one)

Per the PRD's risk list, the NLP/geocoding validation gate (1.3) determines whether the extraction approach is viable at all. Frontend and backend can build against mocked/synthetic risk-score data in parallel, but should not build against the AI/NLP lane's real output until the gate passes — otherwise a failed gate means their integration work gets redone too, not just that lane's.
