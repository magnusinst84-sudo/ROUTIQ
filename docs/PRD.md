# Product Requirement Document: ROUTIQ (v2)

**Status:** Draft v2, December 2026. Supersedes the August draft. Decisions D1 to D12 referenced here are listed in `planning/ROUTIQ_Master_Build_Order.md`, section 3; where a decision is still open, this document states the default it assumes.
**Team:** 3. **Context:** year-long Innovative Design Project, second year (Aug 2026 to Apr 2027).

---

## 1. Overview

ROUTIQ is a navigation system for Chennai that plans routes on a traffic-adjusted travel time and a street-level measure of exposure to reported crime, instead of speed or distance alone. It reads crime and accident reports from Chennai news coverage, extracts where they happened, places them on the road network, and turns them into per-road scores with an honest confidence value. A router then offers a fastest route and a lower-exposure route for the same trip.

It does not claim to measure how dangerous a street is. It measures exposure to *reported* incidents, and says how much evidence sits behind each number.

## 2. Current build status (December 2026)

| Component | State |
|---|---|
| TomTom traffic collector (1,000 roads, 10 keys, 3.8 h interval) | Running on AWS since Nov 11 (reported); output not yet reconciled against TomTom's dashboard |
| Road graph and road list | Built locally (141,387 nodes, about 350,700 edges, 8,223 named roads) |
| Map layer (stable `edge_id`, gazetteer, edge-to-locality) | Specified, not built |
| Crime layer (backfill, daily collector, extraction, geocoding, weighting) | Specified, not built |
| Speed profiles, route cost, router | Specified (Model Build Spec), not built |
| Backend | Skeleton exists; to be rebuilt to the v2 schema |
| Frontend | Main page on demo data |

## 3. Problem statement

Navigation apps optimise for time and distance and ignore safety. Crime and accident reporting is public in news coverage, but it is unstructured text with no link to the road network. A traveller cannot see that a route passes through an area with recent reported incidents, even when the information is already published.

## 4. Goals

- Turn Chennai news reports into structured, geocoded, de-duplicated incidents with measured extraction accuracy.
- Convert incidents into per-edge scores with a confidence value, so "no evidence" is never displayed as "safe".
- Combine a traffic-adjusted travel time with that score in one route cost, with preset trade-offs and a detour cap.
- Show *why* an area is flagged: the underlying reported incidents, not just a colour.
- Report every claim with its evidence and limits.

## 5. Non-goals

- Live GPS tracking and turn-by-turn guidance that follows the user. The product shows an overview route plus written steps anchored to street names, distances and landmarks.
- Predicting or forecasting crime; this reports and aggregates past reported incidents.
- SOS or alert features; community-submitted ratings; user accounts.
- An official-statistics baseline in version 1 (see Risk 5).
- Blending accidents into the crime score; accidents are a separate score added later.
- A trained crime-risk model. There is no ground truth to train on (see Model Build Spec, M4).
- Copying Google Maps data; open sources only.

## 6. System pipeline

```
Chennai news outlets ──▶ archive audit ──▶ 2-year backfill (resumable)  ┐
                         daily collector (RSS / sitemaps)                ├─▶ articles (raw text kept)
                                                                         ┘        │
                                          filter ─▶ extract (spans must be exact text) ─▶ geocode
                                                                                   (street / landmark / neighbourhood)
                                                                                          │
                                                       dedupe into incident clusters ◀────┘
                                                                  │
                  weigh edges: severity × decay × precision × role, spatial spread,
                  exposure normalisation, shrinkage, confidence
                                                                  │
                                          edge_crime_score (versioned run) ─▶ published pointer
TomTom collector ─▶ match segments to edges ─▶ speed profiles ──────────────┐
                                                                            ▼
                                            router: cost = travel time × (1 + a_c × crime risk)
                                                                            │
                                                          backend ─▶ frontend map
```

## 7. Core features

| Feature | Description |
|---|---|
| Risk map | Locality polygons shaded by a summary of edge scores, with texture for confidence: solid (well supported), hatched (limited), outline only (insufficient data) |
| Fastest and lower-exposure routes | Presets Fastest, Balanced and Safest with a detour cap (about 25% longer than the fastest) |
| Traffic awareness | Travel time from speed profiles by time of day; the time-of-travel control changes the traffic estimate |
| Incident transparency | Opening an area shows the underlying reported incidents (short excerpts with links) |
| Route summary | Detour, share of the route in high-exposure edges, share on low-confidence edges, and flags for areas with insufficient data |
| Written steps | Street-name-merged steps with turn type, distance and a landmark anchor |
| Reference layers | Police stations and points of interest |
| Streetlighting | Conditional and uncommitted; data for Chennai is unverified |

## 8. Routing integration

```
cost(edge, time) = travel_time(edge, time) × (1 + a_c × crime_risk + a_a × accident_risk)
```
`crime_risk` is the edge score normalised to 0 to 1 against a fixed reference scale. Preset weights are placeholders to be tuned and reported. `a_a` is 0 until the accident pipeline exists. Edges in the `insufficient_data` tier contribute no risk term and are flagged in the response (decision: excluded, not imputed; an ablation against a neutral prior is part of the evaluation). A route that exceeds the detour cap is recomputed with a smaller `a_c`.

`travel_time` comes from edge speed profiles. Edges without direct TomTom data use an explicit fallback chain: measured, mirrored (opposite direction), proxy (nearest measured edge of the same class), road-class average. The source is stored on every value and passed to the response.

## 9. Tech direction

| Layer | Choice |
|---|---|
| Collection (traffic) | Python, TomTom Traffic Flow API, SQLite, AWS (free plan, ends about May 9, 2027) |
| Crime pipeline | Python 3.11+, httpx, feedparser, trafilatura, spaCy with an EntityRuler built from the gazetteer, rapidfuzz, sentence embeddings for dedupe; Postgres with PostGIS; batch processing on the laptop |
| Map data | OpenStreetMap pinned extract, OSMnx, GeoPandas; police jurisdiction polygons from OpenCity |
| Backend | FastAPI, PostgreSQL with PostGIS; router in memory (igraph or NetworkX) |
| Frontend | Existing app; MapLibre GL or Leaflet; attribution displayed; no OSM public tiles in production |

## 10. What makes this different (stated carefully)

Safe routing from crime data and from news is established (see the literature survey; a Delhi system already combines crime news with other sources for safe routes). ROUTIQ's intended differences, each to be shown with evidence rather than asserted:
- Confidence is carried into the route cost and the interface, so missing evidence is distinguishable from low risk.
- Extracted places must be exact substrings of the source text, with measured accuracy and an interval.
- A Chennai-specific gazetteer built from police jurisdictions, with aliases for local naming.
- A traffic component built from a low-budget collection with explicit fallbacks and measured error.
Novelty is not claimed beyond what the evaluation supports.

## 11. Known risks and open problems

1. **Archive yield.** Two years of news may produce only a few hundred relevant events citywide. The per-source, per-month coverage report decides what resolution can be claimed.
2. **Extraction and geocoding accuracy are unmeasured.** Plan: a locked 150-article holdout, 50 labelled first, accuracy reported with a Wilson interval (35 of 50 is 70%, interval about 56% to 81%).
3. **Coverage of the service area.** The police jurisdiction polygons may not include areas south of the city such as OMR and VIT Chennai. The coverage report decides the service area (D5).
4. **No ground truth for safety.** Claims are limited to exposure to reported incidents. Placeholder parameters (severity, decay, kernel, shrinkage) are reported with a sensitivity analysis.
5. **Official statistics.** A check found city-level and possibly sub-division summaries but no open locality-level crime counts. The baseline layer in the earlier design is therefore deferred (D8); it returns if station-level data is obtained.
6. **Reporting bias.** News reflects media attention. Mitigations (exposure normalisation, shrinkage toward the locality mean, confidence, coverage reporting) reduce but do not remove it.
7. **Feedback loops**, two mechanisms: area stigma, and discovered-versus-reported incident loops (Ensign et al., 2018). Showing underlying incidents is a partial mitigation.
8. **Resolution.** Neighbourhood-level events give every edge in a polygon the same value; fastest and safest routes may then barely differ. A fake-score divergence test runs before real scoring.
9. **Traffic coverage and quota.** About 1,000 of 8,223 named roads are polled; the rest are imputed. The quota is 20,000 requests per key per month, and TomTom's counting must be reconciled with the collector's.
10. **Operations.** The AWS free plan closes around May 9, 2027; weekly backups and a final data pull are required.
11. **Streetlighting** data availability is unverified.

## 12. Explicit framing commitment

This tool is intended to inform, not stigmatise. Any public presentation of scores shows the reported incidents behind them, avoids permanent-sounding labels for areas, and states that scores reflect reported incidents (subject to media and reporting bias), not a verified or complete measure of danger.
