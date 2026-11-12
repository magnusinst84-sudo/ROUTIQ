# Lane 1 — AI / Data / NLP + Overall Architecture
### Owner: Tanmay

Source documents this pulls from: `TRD.md` (Lane 1 sections 1.1–1.11), `tech_prerequisites.md`, `PRD.md`, `model-planning-doc.md`, `backend_schema.md`, and the Chennai pipeline scripts already built (`db_setup.py`, `graph_importer.py`, `build_road_list.py`, `MAPS.py`, `collector.py`, `scheduler.py`, `chennai_config.py`).

---

## 1. What This Lane Owns

This is the intelligence layer of ROUTIQ — everything that turns raw data (traffic feeds, crime text, road geometry) into the signals the routing engine actually uses. It also carries overall system architecture: making sure Lanes 2 and 3 aren't building against assumptions that don't match what this lane actually produces.

## 2. Task Breakdown (by TRD section)

### 1.1 — Data Collection
Chennai traffic pipeline. **Status: built, not yet run against real data.**
- `graph_importer.py` — pulls the Chennai road graph from OSM (bbox in `chennai_config.py`), imports into `routiq_chennai.db`
- `build_road_list.py` — selects which roads get live TomTom polling (capped at 600, prioritized by road class then length — not every road in the full routing graph gets a live reading, see `chennai_config.py`'s `ROAD_TYPE_PRIORITY`)
- `collector.py` / `scheduler.py` — elapsed-time polling (3.8h per group) across 10 API key groups, 20,000 requests/key/month quota
- **Next action:** run the full chain against real Chennai OSM data — everything so far has only been validated against fake test data in a sandboxed environment with no OSM network access

### 1.2 — Crime Data Ingestion
Not yet built. Sources: news articles (scraped or API-fed), police press releases/FIRs where accessible, official statistics (availability/granularity for Chennai unverified — PRD Risk 2, check before committing to this as the baseline source). Output needs raw text + timestamp + source type + URL — timestamp is required for 1.4's recency weighting.

### 1.3 — NLP Extraction (NER) — **the hard gate, do this first**
- Extract location mentions from crime text at whatever granularity they appear (landmark, road, sub-city zone, jurisdiction name)
- **Validation gate, mandatory before building anything downstream:** hand-label ~50 Chennai crime articles, run extraction, measure accurate-geocode rate end-to-end. Below ~70% → stop, rework the extraction/geocoding approach before any risk-scoring or routing-integration work goes on top of it.
- Decide the labeling methodology (what counts as "accurate") before labeling, not after — an ungoverned label set makes the threshold meaningless.

### 1.4 — Geocoding
Three-tier fallback, highest confidence first:
1. Police jurisdiction name → official GIS polygon
2. Landmark gazetteer match (gazetteer doesn't exist yet — needs building or sourcing)
3. Free-text locality match (last resort, flagged low-confidence downstream)

Output: incident → locality polygon, with a confidence tier attached — never a bare point.

### 1.5 — Risk Scoring
Two-layer, not single-source:
- **Baseline:** official crime statistics per locality
- **Overlay:** news-derived incidents as a recency/trend adjustment on the baseline (weighted by severity + recency + time-of-day)

Output: one score per locality per time-bucket (day/night minimum), versioned, carrying the underlying incident list (not a bare number) — the frontend's incident-transparency feature reads this directly.

### 1.6 — ML Scoring Layer (Routing Cost)
- The model produces the risk/cost value used as an edge weight — it does **not** perform routing itself. Keep this distinction explicit when talking to Lanes 2/3.
- Phase 1: XGBoost, trained on locality risk scores spatially joined onto graph edges.
- Phase 2 (DQN/RL): **removed from required prep and near-term planning entirely** — not budgeted for this build cycle, revisit only if Phase 1 ships with term time left over.

### 1.6b — Traffic-Adjusted Travel-Time Model
Full detail in `model-planning-doc.md`. Self-supervised on `traffic_readings` only — no trip-completion data needed or collected (matches the no-user-accounts decision).
- Stage 1: historical travel-time profile per edge × time-bucket
- Stage 2 (optional, only if Stage 1's error justifies it): gradient-boosted correction model
- Output feeds `edge_travel_time_cache`, replacing static `base_cost` in the routing formula — this is what makes collected traffic data actually affect a returned route

### 1.7 — Road Graph
OSMnx graph construction — code exists (`graph_importer.py`). **Open decision with Lane 3:** whether this lives in the AI/NLP service or backend's for serving purposes — not yet resolved.

### 1.8 — Streetlighting Signal
**Do not build yet.** OSM lighting tags are sparse/inconsistent in India; satellite nightlight data is block-level, not road-segment level. Spend a day checking Chennai-specific data availability before writing any extraction code for this.

### 1.9 — Deployment (co-owned with Lane 3)
Lane 1 defines what needs deploying (its own services); Lane 3 owns actual hosting/CI. Reassigned from sole Lane 1 ownership because this lane already carries the two highest-uncertainty new-skill areas in the project (NER, GIS).

### 1.10 — Overall Flow Integration
Own end-to-end verification that AI/NLP output → backend storage/serving → frontend rendering connects correctly at each handoff, and debug cross-lane breakage when it doesn't. This is ongoing throughout the project, not a single deliverable.

### 1.11 — Platform / Scheduling
Task-queue/cron infra for the ingestion scripts (1.1, 1.2) — handle failures (source down, rate limits) gracefully, not silently.

---

## 3. Open Item — Routing Engine Hosting

**Not yet decided.** TRD Section 3.3 deliberately defers whether the actual Dijkstra pathfinding execution lives in this lane or Lane 3's backend service. Whichever way it goes, it should sit behind a clean function boundary (`compute_route(node_a, node_b, weights) -> path`) so relocating it later isn't a rewrite. Flag this for a team decision before it becomes an assumption baked into either lane's code.

## 4. Skills to Prioritize (from `tech_prerequisites.md`)

In order: **NER + evaluation methodology first** (highest uncertainty, hard gate at 1.3) → **GIS/geocoding second** → cross-lane integration debugging ongoing throughout. RL/DQN is explicitly not required prep for this build cycle.

## 5. What This Lane Does NOT Own

- Frontend rendering of any kind (Lane 2)
- API layer / schema serving (Lane 3) — this lane produces the data, Lane 3 serves it
- UI/UX decisions on how risk is visually communicated (Lane 2, though this lane should sanity-check that the confidence-tier data structurally supports what Lane 2 wants to render)
