# Product Requirement Document — ROUTIQ

**Status:** Draft
**Team size:** 3
**Context:** Year-round innovation project, 2nd year

---

## 1. Overview

ROUTIQ is a crime-aware navigation system for Chennai, Tamil Nadu, that scores urban routes on live traffic conditions **and** a locality-level safety signal, instead of optimizing purely for speed or distance. It turns unstructured crime reporting (news, police reports) and official crime statistics into a structured, queryable safety layer, then feeds that layer into a routing engine so users can choose paths that are informed, not just fast.

The system extracts incident locations from text (including informal references like "near T. Nagar"), geocodes them, aggregates them at locality level, and combines them with an official-statistics baseline to produce a risk score per area. That score is converted into a routing cost so a graph-based routing engine can rank "fastest" vs. "safer" paths for the same trip.

**Current build status:** only a live traffic data collection pipeline exists (Python scripts pulling TomTom traffic data on a scheduler, originally scoped for a different city and now being retargeted to Chennai). Everything else in this document — road graph construction, NLP extraction, geocoding, risk scoring, the routing/scoring engine, and the map layer — has not been built. This PRD describes a from-scratch build, not an extension of working infrastructure.

---

## 2. Problem Statement

Navigation apps optimize for speed and distance and never factor in safety. Crime information exists constantly in the public domain — news articles, police press releases, FIR reports — but stays scattered as unstructured text with no link back to routing. A person walking or driving through an area has no way to know a route passes through a locality with a recent spike in reported incidents, even when that information is already published somewhere.

---

## 3. Goals

- Convert unstructured crime reporting + official crime statistics into a structured, geocoded, locality-level risk score.
- Feed that risk score into route scoring as an additional edge-weight signal alongside a traffic-adjusted travel-time model (not a static pre-traffic value — see `model-planning-doc.md`).
- Give users a choice between fastest route and safety-weighted route for the same trip.
- Surface *why* an area is scored as higher risk (recent reported incidents), not just a red zone with no explanation.

## 4. Non-Goals (explicitly out of scope for this phase)

- Live SOS / community alert notifications — different reliability, moderation, and privacy problem; not attempted here.
- Community-submitted safety ratings — deferred; gameable/proxy-bias risk not yet solved.
- Predicting or forecasting crime — this system reports and aggregates *past reported incidents*, not predictive policing. This distinction should be stated explicitly in any public-facing framing of the product.
- Live/turn-by-turn navigation — no moving position marker, GPS tracking, or continuous route recalculation during a trip. The product shows route comparison (fastest vs. safety-weighted) before a trip starts; it is not a live guidance tool. This is a materially different technical scope (device location permissions, continuous position polling, live recalculation against the routing engine) and is not part of this build.

---

## 5. System Overview / Pipeline

```
News articles / police reports / official crime statistics    TomTom traffic readings (every 3.8h/key)
        ↓                                                              ↓
NLP location extraction (NER) — pulls out place mentions,    Traffic-adjusted travel-time model
incl. informal ones                                           (live → spatial proxy → static
        ↓                                                      fallback — model-planning-doc.md)
Geocoding — jurisdiction-name match (primary) → landmark              ↓
gazetteer → free-text locality (fallback)                             │
        ↓                                                              │
Area-level aggregation — grouped by locality, not exact points        │
        ↓                                                              │
Risk scoring — official-stats baseline + news-derived recency/trend   │
                overlay, weighted by severity + recency + time-of-day │
        ↓                                                              │
   ┌────────────────────┬─────────────────────────┐                  │
   ↓                                               ↓                  │
Map visualization                          Route scoring layer ◀──────┘
(choropleth by locality risk)              (edge weights into ROUTIQ routing graph)
```

**Risk scoring is two-layer by design:**
- **Baseline layer:** official government crime statistics (state/police open data portals) — slower-updating but not shaped by what journalists choose to cover.
- **Overlay layer:** news-derived incidents used only as a recency/trend adjustment on top of the baseline (e.g. "this area's baseline is medium, but 3 fresh reports this week nudge it up"), not as the sole signal.

Single-source, news-only scoring was considered and rejected: it reflects media attention, not crime rate, and risks under-flagging less-covered but genuinely higher-crime localities — inversely correlated with actual safety in places, which defeats the purpose.

---

## 6. Core Features

| Feature | Description |
|---|---|
| **Crime-aware risk layer** | Locality-level risk scores from the two-layer baseline + overlay model above. |
| **Crime heatmap** | Choropleth map shaded by relative area risk, built from real crime text + official stats. |
| **Safe vs. Fast route toggle** | Two route options for the same trip: one optimized purely for distance/time, one weighted against high-risk areas via the edge-cost formula below. |
| **Time-of-day awareness** | The same route/area can be scored differently at night vs. day. |
| **Incident transparency** | Routes/areas flagged as higher-risk show the specific recent reported incidents behind the score — not just a colored zone — so it reads as information, not a permanent label. |
| **Nearby police stations** | Plotted as reference points on the map. |

**Conditional / future scope — not a committed Core Feature:** streetlighting-aware weighting (OSM lighting tags and/or nightlight satellite proxy). Data availability for Chennai is unverified (see Risks) — matches TRD 1.8's treatment, which already withholds this from committed build scope until a data-availability check passes.

---

## 7. Routing Integration

Locality-level risk scores are spatially joined onto graph edges and folded into routing cost as a multiplier:

```
edge_risk = spatial_join(edge_midpoint, locality_risk_polygons)
edge_cost = travel_time × (1 + α × edge_risk)
```

`travel_time` comes from the traffic-adjusted travel-time model (live reading → spatial proxy → static fallback, see `model-planning-doc.md`), not a flat pre-traffic `base_cost` — this was previously out of sync with Risk 6b below, which already marks the traffic-integration gap as resolved.

`α` is a per-profile safety-sensitivity weight — the mechanism behind the "Fastest vs. Cautious" toggle. This is the same edge-weighting mechanism used for ROUTIQ's other route features (e.g. traffic), so safety is treated as one weighted signal among others within a single scoring system, not a bolted-on separate one.

**ML layer clarification:** the scoring model (initially XGBoost, later a DQN-based RL agent) predicts the **risk/cost value used as an edge weight** — it does not perform routing itself. Path-finding is a graph search (Dijkstra/A*-family) over OSMnx edges using the weights the model produces. These are two separate components and should not be described interchangeably.

---

## 8. Tech Direction

| Layer | Choice |
|---|---|
| Backend | Python (FastAPI) |
| NLP extraction | spaCy or LLM-based structured extraction |
| Geocoding | OSM Nominatim or Google Geocoding API |
| Mapping | Leaflet / Mapbox GL, choropleth by locality |
| Road graph / routing | OSMnx-based graph for Chennai — not yet built |
| Scoring model | XGBoost initially → DQN-based RL agent (longer-term roadmap) |
| Storage | PostGIS — `backend_schema.md` commits to this given spatial-join requirements, not a fallback lat/lng table |

---

## 9. What Makes This Different

Most existing crime-map tools rely on pre-defined or manually curated crime zones. The differentiator here is the extraction layer: turning live, informal, real-world text (the way crime actually gets reported, at inconsistent granularity — landmark, road, sub-city zone, police jurisdiction, sometimes all four in one article) into structured geographic data automatically, rather than relying on a static or manually maintained dataset. Jurisdiction-name matching is prioritized first in geocoding because police jurisdiction names map to fixed, official GIS boundaries — jurisdictions, not landmarks or informal locality references, are the most reliable anchor found across manually reviewed articles.

---

## 10. Known Risks / Open Problems (stated explicitly, not footnoted)

These are unresolved as of this document and materially affect whether the system works as described. They are listed here deliberately rather than deferred to a later phase, since this PRD is scoped as one continuous project without a v1/v2 split.

1. **Geocoding accuracy is unvalidated.** No systematic test has been run yet. Plan: hand-label ~50 Chennai articles, run extraction, measure accurate-geocode rate. If this comes back below ~70%, the extraction/geocoding approach needs rethinking before further build time goes into downstream layers — this is a pre-commitment gate, not a nice-to-have.
2. **Official baseline data reliability is unverified.** The two-layer fix assumes government crime statistics (e.g. Tamil Nadu police open data / data.gov.in) are granular and recent enough to serve as a baseline. **Check this within one day, same treatment as the streetlighting check (Risk 3)** — this has not been checked for Chennai specifically, and it's now a scheduled action, not an open-ended unknown. Contingency if locality-level granularity doesn't exist: fall back to district-level baseline, explicitly flagged as lower confidence rather than treated as equivalent to a real locality-level baseline. If no usable official baseline exists at all, the `official_backed` confidence tier shrinks to near-empty and the product's actual differentiator (baseline + overlay, not overlay-only) is undermined — this is the single highest-leverage unknown in the whole risk list and should be resolved before Review III, not discovered during it.
3. **Streetlighting data availability is unverified.** OSM lighting tags in India are sparse — most roads are untagged, which is not the same as "unlit." Satellite nightlight data (e.g. VIIRS) is block-level resolution (~500m), not road-segment level. This needs a data-availability check for Chennai before being treated as a reliable feature, not after build time goes in.
4. **Feedback-loop risk is unresolved — two distinct mechanisms, not one.** (a) **Area stigma:** flagging an area as high-risk may suppress foot traffic/investment, worsening conditions and reinforcing the same score. (b) **Discovered-vs-reported incident loops:** if enforcement or reporting attention concentrates on already-flagged areas, more incidents get *discovered* there regardless of where they actually occur, compounding the score independent of true underlying risk — the mechanism `literature_review.md`'s Ensign et al. citation (runaway feedback loops in predictive policing) documents directly. Incident transparency (showing specific reports behind a score, per Section 6) is a partial mitigation for (a), not a solved answer for either.
4b. **Insufficient-data numeric handling is now defined, not left implicit.** `edge_risk_cache.edge_risk` and `locality_risk_scores.final_score` are `NOT NULL` columns, so an `insufficient_data` locality must still carry some number in storage — but that number is never used as a real risk value. `edge_risk_cache` carries its own `confidence_tier` column, and any edge tagged `insufficient_data` is excluded from the α-weighted safety multiplier at route-computation time (see `backend_schema.md` Section 4/5) rather than being imputed with a city median or defaulted to 0, either of which would let "we don't know" silently read as "safest." `overlay_only` scores are not weighted equally to `official_backed` — discounted before entering `edge_cost`, since overlay-only is explicitly the lower-confidence tier.
5. **Official data undercounts too.** Official statistics mitigate media-coverage bias but have their own underreporting issues, particularly in lower-income or less-policed areas. The system does not currently correct for this. **Normalization note:** raw incident counts must be normalized against locality size/population before comparison — an uncorrected raw count conflates "more incidents" with "bigger or denser area," not necessarily "more dangerous."
6. ~~Standalone vs. ROUTIQ-integrated scope~~ — **resolved:** the crime-aware safety layer is part of ROUTIQ, not a separate product. Section 7's routing integration is not optional/conditional.
6b. ~~Live traffic data collected but never used in routing~~ — **resolved:** earlier drafts computed `edge_cost` from static pre-traffic `base_cost` only, so the "live traffic" half of the pitch (Section 1) wasn't actually reflected in any returned route. Fixed via a traffic-adjusted travel-time model trained only on collected `traffic_readings` (no trip-completion data, consistent with the no-accounts decision) — see `model-planning-doc.md` and TRD 1.6b.
7. **Existing traffic pipeline is not Chennai-ready.** The only built component (TomTom traffic collection) was scoped against a different city's road list. It needs to be re-scoped to Chennai roads/geography before it's usable here — this is real but non-trivial rework, not a copy-paste retarget.
8. **Road graph does not exist yet for Chennai.** OSMnx graph construction for Chennai is unstarted. Everything downstream (edge weights, routing, scoring) depends on this being built first.

---

## 11. Explicit Framing Commitment

This tool is intended to inform, not stigmatize. Any public-facing presentation of risk scores should show the underlying reported incidents driving a score, avoid permanent-sounding labels for areas, and state clearly that scores reflect **reported** incidents (subject to both official and media reporting bias), not a verified or complete measure of actual danger.
