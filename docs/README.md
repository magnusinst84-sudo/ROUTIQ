# ROUTIQ
### Crime-Aware Navigation for Chennai

**Status:** Active build — year-round Innovative Design Project (Aug 2026 – Apr 2027), 3-person team.

ROUTIQ is a crime-aware navigation system for Chennai, Tamil Nadu, that scores urban routes on live traffic conditions **and** a locality-level safety signal, instead of optimizing purely for speed or distance. It turns unstructured crime reporting (news, police reports) and official crime statistics into a structured, queryable safety layer, then feeds that layer into a routing engine so users can choose paths that are informed, not just fast.

The system extracts incident locations from text — including informal references like "near T. Nagar" — geocodes them, aggregates them at locality level, and combines them with an official-statistics baseline to produce a risk score per area. That score becomes a routing cost so the engine can rank fastest vs. safer paths for the same trip.

---

## Problem Statement

Navigation apps optimize for speed and distance and never factor in safety. Crime information exists constantly in the public domain — news articles, police press releases, FIR reports — but stays scattered as unstructured text with no link back to routing. A person walking or driving through an area has no way to know a route passes through a locality with a recent spike in reported incidents, even when that information is already published somewhere.

---

## Goals

- Convert unstructured crime reporting + official crime statistics into a structured, geocoded, locality-level risk score
- Feed that risk score into route scoring as an additional edge-weight signal alongside traffic
- Give users a choice between fastest route and safety-weighted route for the same trip
- Surface *why* an area is scored as higher risk (recent reported incidents), not just a red zone with no explanation

## Non-Goals

- Live SOS / community alert notifications
- Community-submitted safety ratings
- Predicting or forecasting crime — this system reports and aggregates *past reported incidents*, not predictive policing
- Live/turn-by-turn navigation — no moving position marker, GPS tracking, or continuous recalculation during a trip

---

## System Pipeline

```
News articles / police reports / official crime statistics
        ↓
NLP location extraction (NER) — pulls out place mentions, incl. informal ones
        ↓
Geocoding — jurisdiction-name match (primary) → landmark gazetteer → free-text locality (fallback)
        ↓
Area-level aggregation — grouped by locality, not exact points
        ↓
Risk scoring — official-stats baseline + news-derived recency/trend overlay,
                weighted by severity + recency + time-of-day
        ↓
   ┌────────────────────┬─────────────────────────┐
   ↓                                               ↓
Map visualization                          Route scoring layer
(choropleth by locality risk)              (edge weights into ROUTIQ routing graph)
```

Risk scoring is two-layer by design: an official-statistics **baseline** (slower-updating, not shaped by media coverage) and a news-derived **overlay** used only as a recency/trend adjustment on top of it — never the sole signal. Single-source, news-only scoring was considered and rejected, since it reflects media attention rather than actual crime rate.

---

## Core Features

| Feature | Description |
|---|---|
| Crime-aware risk layer | Locality-level risk scores from the two-layer baseline + overlay model |
| Crime heatmap | Choropleth map shaded by relative area risk |
| Safe vs. Fast route toggle | Two route options per trip — distance/time-optimal vs. weighted against high-risk areas |
| Time-of-day awareness | Same route/area scored differently at night vs. day |
| Incident transparency | Flagged routes/areas show the specific recent reported incidents behind the score |
| Nearby police stations | Plotted as reference points on the map |
| Streetlighting-aware weighting | OSM lighting tags / nightlight satellite proxy — **data availability for Chennai unverified, not yet built** |

---

## Routing Integration

```
edge_risk = spatial_join(edge_midpoint, locality_risk_polygons)
edge_cost = travel_time × (1 + α × edge_risk)
```

`α` is the safety-sensitivity weight behind the Fastest/Cautious toggle. `travel_time` comes from a traffic-adjusted travel-time model (live TomTom reading → spatial proxy from a nearby polled road of the same class → static class-based estimate, in that order), not a flat pre-traffic distance value — see `model-planning-doc.md`.

The scoring model (XGBoost, Phase 1) predicts the risk/cost value used as an edge weight — it does not perform routing itself. Path-finding is a separate graph search (Dijkstra) over the road graph.

---

## Role Split

| Lane | Owner | Scope |
|---|---|---|
| Lane 1 | Tanmay | AI / Data / NLP + overall architecture — traffic pipeline, crime ingestion, NLP extraction, geocoding, risk scoring, travel-time model |
| Lane 2 | Teammate 1 | Frontend / Maps / UI — map rendering, route display, incident transparency UI, supporting layers |
| Lane 3 | Teammate 2 | Backend / Platform / Database — schema, API layer, routing engine hosting (TBD with Lane 1) |

---

## Build Status

| Component | Status |
|---|---|
| Chennai road graph (OSMnx) | **Complete, verified** — 141,387 nodes, ~350,700 edges, full drivable network |
| Traffic collection pipeline | **Complete, verified** — 1,000 roads across 10 API keys, 3.8h interval per group, quota 20,000 requests/key/month. Rebuilt and tested against a simulated TomTom API; not yet run against the real API with the new code |
| NLP crime extraction + geocoding validation gate | **Not started** — hard blocker (TRD Section 5) for everything below this line |
| Risk scoring (XGBoost) | Not started — depends on the gate above |
| Traffic-adjusted travel-time model | Not started — designed in `model-planning-doc.md` |
| Routing engine (Dijkstra) | Not started — hosting lane undecided |
| Backend API / schema | Not started — designed in `backend_schema.md` |
| Frontend (search, map, route display) | Not started — designed in `app_flow.md`, `ui_ux_design_brief.md` |
| RL routing agent | Explicitly deferred — not budgeted for this build cycle |

---

## Tech Direction

| Layer | Choice |
|---|---|
| Backend | Python (FastAPI) |
| NLP extraction | spaCy or LLM-based structured extraction |
| Geocoding | OSM Nominatim or Google Geocoding API |
| Mapping | Leaflet / Mapbox GL, choropleth by locality |
| Road graph / routing | OSMnx-based graph for Chennai — built and verified |
| Scoring model | XGBoost |
| Storage | PostGIS (planned) |
| Traffic Collection | TomTom Traffic Flow API |

---

## Traffic Data Collection — Verified Numbers

```
Bounding Box: 80.05 E - 80.32 E, 12.83 N - 13.24 N
Nodes:        141,387
Edges:        ~350,700
Named Roads:  8,223 total
Live-Polled:  1,000 roads (10 API keys, 100/key, prioritized arterials-first)
Requests:     19,579 per key in a 31-day month (TomTom quota: 20,000/key/month)
Network Type: Drive (full network, no road-class filtering)
Source:       OpenStreetMap via OSMnx
```

The remaining ~7,223 roads stay in the routing graph without a live reading — they resolve through a spatial-proxy tier (nearest polled road of the same class within 1.5km), then a static class-based estimate, per `model-planning-doc.md`.

---

## What Makes This Different

Most existing crime-map tools rely on pre-defined or manually curated crime zones. The differentiator is the extraction layer: turning live, informal, real-world text into structured geographic data automatically, rather than relying on a static dataset. Jurisdiction-name matching is prioritized first in geocoding because police jurisdiction names map to fixed, official GIS boundaries, unlike landmarks or informal locality references.

---

## Known Risks

1. **Geocoding accuracy unvalidated** — hand-label ~50 Chennai articles, measure accurate-geocode rate; below ~70% requires rework before downstream layers are built
2. **Official baseline data reliability unverified** for Chennai specifically
3. **Streetlighting data availability unverified** — do not build until checked
4. **Feedback-loop risk** — flagging an area high-risk may suppress foot traffic/investment, reinforcing the score; incident transparency is a partial mitigation
5. **Official data undercounts too**, particularly in lower-income or less-policed areas

---

## Explicit Framing Commitment

This tool is intended to inform, not stigmatize. Any public-facing presentation of risk scores shows the underlying reported incidents driving a score, avoids permanent-sounding labels for areas, and states clearly that scores reflect **reported** incidents, not a verified or complete measure of actual danger.

---

*Road network data © OpenStreetMap contributors.*
