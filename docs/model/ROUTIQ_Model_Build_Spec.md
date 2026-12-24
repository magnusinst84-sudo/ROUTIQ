# ROUTIQ Model Build Spec

December 2026. Companion to the map layer, backfill and daily collector specs. This covers every computed quantity between the collected data and the route a user sees. It follows their identifiers (`edge_id`, `locality_code`, `run_id`) and does not redefine them.

## 1. What counts as a "model" here

| ID | Model | Data behind it | Kind |
|---|---|---|---|
| M1 | Edge speed profile (travel time by time of day) | Your TomTom collection | Estimator with shrinkage, measurable |
| M2 | Edge crime score and confidence | Clustered news events | Formula, not trained |
| M3 | Route cost and router | M1 plus M2 plus the graph | Optimisation with presets |
| M4 | Learned models (deferred) | Needs labels you do not have | Not built now |

There is no ground truth for how safe a street is. So M2 is an explicit, documented formula, M4 is deferred, and nothing in this spec claims a route is "safer", only that it has lower exposure to reported incidents under stated parameters.

## 2. Rules

1. Measure what can be measured; label everything else as assumed. Placeholder parameters say "placeholder" in config and in reports.
2. Every output is versioned and reproducible: `run_id`, `profile_version`, `config_hash`, `code_version`, and a pointer to the input snapshot. Outputs are never overwritten in place.
3. Missing is not safe and missing is not fast. `n_obs`, `confidence`, `source` and `imputed` travel from the model to the router and the UI.
4. All parameters live in `config.yaml` and are logged with the run. No magic numbers in code.
5. Holdouts are defined before tuning and are never used for tuning.
6. A model claim needs a metric with an interval and a baseline it beats.
7. Heavy computation runs in batch on your laptop (or another machine with enough memory); the AWS t3.micro only collects.

## 3. Inputs and outputs

| Needs (from) | Produces (for) |
|---|---|
| Graph with stable `edge_id` and edge geometry (map layer) | `speed_profile` (router) |
| Frozen gazetteer, `locality_code` (map layer) | `edge_crime_score`, `locality_summary` (router, frontend) |
| TomTom observations plus segment geometry (collector) | `model_runs` registry (all) |
| Clusters of events with type, time, precision, role (crime core) | Route responses with risk summary and flags (backend) |

## 4. M1: speed profiles

### 4.1 Preconditions
The collector currently stores one query point per road and discards the segment shape TomTom returns. Patch it first so each road's segment polyline, its functional road class (`frc`), and its free-flow speed are saved once in `tomtom_segments(road_id, geom, frc, free_flow_kph, captured_at)`. Check a real response for these fields before relying on them. Readings already collected stay usable because they are keyed to the road id.

### 4.2 Matching TomTom segments to edges
TomTom reports speed for its own segment, which may be shorter or longer than an OSM named road, so a reading must not be copied to every edge sharing the road's name.
1. Project the segment and the edges to EPSG:32644.
2. Candidate edges: those within 25 m of the segment.
3. Overlap = share of the edge's length inside a 15 m buffer of the segment. Accept an edge at 0.6 or more.
4. Direction: compare the segment's travel bearing with the edge bearing; accept within 35 degrees. For a two-way road, the matching direction is `measured`; the opposite-direction edge gets a copy flagged `mirrored` (lower trust).
5. Log every road with no accepted edge. Target: 95% of polled roads matched, with a map spot-check of 30.
Tolerances are placeholders; adjust after the spot-check.

### 4.3 Cleaning
Drop readings with `confidence` below a configured threshold (start 0.5), road closures, zero speeds when free-flow is positive and the reading is isolated, and implausible ratios. Define the speed ratio `r = currentSpeed / freeFlowSpeed`, capped at 1.2. Keep the raw table untouched; cleaning produces a view or derived table.

### 4.4 Time cells
A profile cell is `(edge, day_type, bin)`. Start with two day types (weekday, weekend) and six four-hour bins in IST (12 cells). At about 6.3 readings per road per day, that gives roughly 19 readings per cell per road after 36 days and about 63 after 120. Choose the cell scheme by held-out error: try 2 bins (day, night), 6, and 12, and keep the finest scheme whose error is no worse than the coarser one by a margin you set in advance. Bins are config, not code.

### 4.5 Estimator
Work in ratios, which transfer between roads better than raw speeds:

```
m        = median of r in the cell
n        = count of readings in the cell
mu(c,b)  = class-level mean ratio for road class c in bin b, over all edges
r_hat    = (n * m + k * mu(c,b)) / (n + k)          # shrinkage, k placeholder 8
speed    = r_hat * free_flow_edge                    # free-flow from matched TomTom segment, else maxspeed, else class default
travel_time = length_m / max(speed, speed_floor)     # floor 5 kph
```
Tune `k` by cross-validation on held-out days.

### 4.6 Edges with no direct data
| Source tag | How | Flag |
|---|---|---|
| `measured` | Matched to a polled segment, n at or above a minimum | none |
| `mirrored` | Opposite direction of a measured edge | lower trust |
| `proxy` | Nearest measured edge of the same class within 1.5 km, using its ratio | imputed |
| `class_avg` | Road-class mean ratio for that cell | imputed |
The proxy radius and the minimum n are placeholders for validation.

### 4.7 Output
`speed_profile(edge_id, day_type, bin, speed_kph, free_flow_kph, ratio, n_obs, source, profile_version)`.

### 4.8 Evaluation
- **Held-out time:** build on the first 80% of days, test on the last 20%. Report mean absolute error of the ratio and mean absolute percentage error of travel time per cell, by bin and by road class.
- **Held-out roads:** remove each measured road in turn and predict it through the `proxy` and `class_avg` paths. Report error per source tag. This tells you how far imputed edges can be trusted.
- **Baselines:** free-flow only, and class average. The profile must beat both on held-out time; report the improvement with an interval, not a pre-claimed percentage.
- **Spec check:** also report the share of the graph by source tag; with about 1,000 polled roads, most edges will be imputed, and the router and UI must say so.

### 4.9 Refresh and tests
Rebuild weekly, diff against the previous `profile_version`, and swap only after review. Tests: matching is deterministic; no edge has two profiles per cell; shrinkage pulls a one-reading cell toward the class mean; a held-out run reproduces from stored inputs.

## 5. M2: crime weighting

This is the daily spec's formula, written out so the numbers are explicit. Every parameter below is a placeholder to be tuned and reported, not claimed as validated.

### 5.1 Event weight
```
w = severity[type] * exp(-age_days / tau[type]) * precision_w[tier] * role_w[role]
```
Parameters as in the daily spec: severity (homicide 1.0, sexual offence 1.0, robbery 0.8, assault 0.7, snatching 0.6, theft 0.3, fatal accident 0.8, injury accident 0.4), tau (violent 60, property 30, accidents 90 days), precision weights (street 1.0, landmark 0.8, neighbourhood 0.3). Events older than 3 tau drop out. Accident events feed a separate `accident_score`.

### 5.2 Spatial allocation
Distribute each event's weight as mass, so a long edge does not get more total mass than a short one:
- Street or landmark: edges within 3 sigma (sigma about 150 m, in EPSG:32644) receive mass proportional to `kernel(distance) * length`, normalised so the allocated mass sums to `w`.
- Neighbourhood: mass split over all edges in the polygon in proportion to length.
Edge density = mass per 100 m of edge length. Test: allocated mass equals `w` for every event.

### 5.3 Exposure normalisation
Divide density by an exposure proxy so busy roads are not flagged only because more is reported there. Start with a road-class factor table in config. This is a heuristic, not measured exposure; report it as such. Optional later: a footfall proxy such as POI density.

### 5.4 Shrinkage and confidence
```
d_e   = exposure-normalised density of edge e
p_L   = mean d over edges in the same locality (city mean if the locality has none)
n_e   = number of distinct clusters contributing mass to e
score = (n_e * d_e + k * p_L) / (n_e + k)               # k placeholder 3

E_e   = sum over events of precision_w[tier] * kernel_share(e)     # evidence
conf  = 1 - exp(-E_e / E0)                                         # E0 placeholder 2
```
An edge with no events has `E = 0`, so `conf = 0`. It is never given a score that looks like "safe".

### 5.5 Tiers
Thresholds on `conf` (placeholders): at or above 0.6 `well_supported`, from 0.2 to 0.6 `limited`, below 0.2 `insufficient_data`. See decision D1 in the master build order about tier names; the official-statistics tier from the earlier design has no data behind it.

### 5.6 Normalising for the router
The router needs risk in 0 to 1 so the weight `a_c` means the same thing each run. Use a fixed reference scale: winsorise at the 99th percentile of the first published run, freeze that cap in config, and divide. Per-run percentile ranks would make scores jump between runs. Store the raw score as well.

### 5.7 Locality summary for the choropleth
A display aggregate only: for each polygon, a length-weighted mean of edge scores over edges with `conf` at or above the lowest threshold, with the polygon's tier set by its total evidence. The router never reads this.

### 5.8 Sensitivity analysis (also a paper result)
Vary sigma, tau, k and the severity table; report Spearman rank correlation of edge scores against the default, and how many top-decile edges change. Re-run leaving out one source at a time. A score that reshuffles under small parameter changes should be reported as fragile.

### 5.9 Tests
The daily spec's seven (span grounding, idempotency, generic token, dedupe, missing-is-not-safe, decay, rollback), plus mass conservation, length invariance (splitting an edge in two leaves total mass unchanged), and recompute determinism.

## 6. M3: route cost and router

### 6.1 Cost
```
cost(edge, hour) = travel_time(edge, day_type, bin)
                   * (1 + a_c * crime_risk_norm + a_a * accident_risk_norm)
```
Presets (placeholders): fastest (`a_c = 0`), balanced (`a_c = 1`), safest (`a_c = 3`). `a_a` stays 0 until the accident pipeline exists.

Edges with tier `insufficient_data` contribute zero to the risk term and are flagged in the response (the earlier team decision: excluded, not imputed). Report an ablation against a neutral prior (locality or city mean) to show how much this choice moves routes.

### 6.2 Detour cap
Compute the fastest travel time `T0`. If the preset's route exceeds `1.25 * T0`, reduce `a_c` by bisection (about six iterations) until the route fits the cap, and return the effective `a_c` used.

### 6.3 Implementation
Load the graph and per-edge costs into memory at start (igraph or NetworkX; measure query latency on the full graph, because NetworkX can be slow). PostGIS is for offline scoring. Costs are recomputed when `published.run_id` or `profile_version` changes, not per request.

### 6.4 Output
Geometry (decimated to about 5 m), distance, time, turn-by-turn steps, risk summary (length-weighted mean risk, share of length in high-risk edges, share of length with `insufficient_data` or `limited` tier), flagged segments, and the effective preset.
Steps (from the map spec): merge consecutive edges with the same name, classify turns by bearing change (placeholder thresholds: under 20 degrees continue, 20 to 45 slight, 45 to 135 turn, over 135 U-turn), add distance and a nearby landmark anchor.

### 6.5 Evaluation
1. **Fake-score divergence test (before any real scoring):** assign spatially smooth fake scores to localities, take 30 origin-destination pairs, and compare fastest and safest routes: overlap (Jaccard of edges), detour, and exposure reduction. If routes barely differ, locality-level scores are too coarse and the edge-level kernel is the real source of variation.
2. **With real scores:** per pair, detour percent and exposure reduction percent across presets; share of the route on low-confidence edges.
3. **Stability:** how often the route changes under small parameter changes.
4. **Latency:** p50 and p95 on the full graph.

## 7. M4: learned models (deferred)

| Candidate | Condition to build | Why not now |
|---|---|---|
| Learned crime-risk model (XGBoost or other) | Edge-level ground truth, such as geocoded incident points or police data at street level | No labels; training on your own scores is circular |
| Crime-type, relevance or role classifier | At least a few hundred labelled articles beyond the holdout | Rules come first; compare on the dev set |
| Dedupe threshold tuning | Labelled duplicate pairs | A grid search over the dev set is enough |
| Speed-profile GBM | M1 held-out error is high and a model shows a gain on the holdout | The shrinkage estimator is simpler and may suffice |

## 8. Registry and versions

```
model_runs(run_id, kind, config_hash, code_version, input_snapshot, created_at,
           metrics JSONB, status)          -- kind: speed | crime | route_cache
published(kind PRIMARY KEY, run_id)        -- one pointer per kind; rollback = move the pointer
```
Every output table carries its `run_id` or `profile_version`.

## 9. Reporting standard

Report each metric with an interval and the baseline it was compared against, and say whether it came from the dev set or the locked holdout. Describe route results as exposure to reported incidents. State the coverage gaps (share of edges by source tag and tier) alongside any headline number.

## 10. Build order for the model work

| Step | Deliverable | Gate |
|---|---|---|
| 1 | Collector geometry patch; `tomtom_segments` table | A real response confirms the fields |
| 2 | Segment-to-edge matching | 95% matched; spot-check of 30 |
| 3 | Baseline router on free-flow speeds; turn steps | Fastest route end to end |
| 4 | Fake-score divergence test | Routes differ, or the plan changes |
| 5 | M1 estimator, source tags, evaluation | Beats baselines on held-out time |
| 6 | M2 allocation, shrinkage, confidence, tests | All tests pass |
| 7 | M3 presets, detour cap, risk summary | Latency measured; cap works |
| 8 | Sensitivity and ablations | Report written |

## 11. Risks

- Most edges will rely on imputed speeds. Held-out road error decides how much to claim.
- Placeholder parameters can look authoritative once plotted. Label them on every chart.
- Heavy dependence on how many relevant articles exist; thin data makes `insufficient_data` the common tier.
- Exposure normalisation by road class is a guess and can shift hot spots.
- Matching tolerances may need adjusting after the spot-check.

## 12. Decisions needed

1. Tier names (see D1 in the master build order).
2. Time-cell scheme (settled by held-out error).
3. Preset weights and the detour cap.
4. Whether `insufficient_data` edges use zero (current decision) or a neutral prior in the product, with the ablation as evidence.
5. Reference scale for risk normalisation (first run or a fixed cap).
