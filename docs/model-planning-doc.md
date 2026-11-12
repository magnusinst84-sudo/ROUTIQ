# Traffic-Adjusted Travel-Time Model — ROUTIQ

**Status:** Rewritten — the prior version of this doc specified a generic Uber-style ETA system trained on completed-trip duration labels. ROUTIQ's schema deliberately has no user accounts, no saved trips, and no trip-completion tracking (`backend_schema.md` Section 8). That data will never exist, so any model plan that depends on it is unbuildable as written. This version is scoped to only the data ROUTIQ actually collects: `traffic_readings`, written hourly by Lane 1's TomTom scripts.

**Why this doc exists at all (integration gap this fixes):** `backend_schema.md` Section 5 currently computes `edge_cost` from `road_edges.base_cost` (a static, pre-traffic distance/time value) and `edge_risk_cache` only. `traffic_readings` is ingested hourly but **is never read by the route computation logic** — the live/historical traffic data has nowhere to plug in. This model is that missing piece: its output becomes the traffic-adjusted travel-time value that replaces static `base_cost` in the routing formula.

---

## Goal

Produce a traffic-adjusted travel-time estimate per edge per time-bucket, using only historically observed `traffic_readings` — no trip-level ground truth required, because none is collected.

## Why this is still trainable without trip labels

`traffic_readings` rows are themselves both the feature source and the label source: each row records `travel_time_sec` for an edge at a timestamp. A model can be trained to predict a *future* reading from *past* readings on the same edge (time-of-day, day-of-week, recent trend) — this is self-supervised on the collection pipeline's own output, not on any user's trip. No accounts, no saved routes, no completed-trip tracking needed anywhere in this pipeline.

## Staged Approach

| Stage | Approach | Data used | Output |
|---|---|---|---|
| Stage 1 | Historical speed/travel-time profile per edge, bucketed by hour-of-day × day-of-week | `traffic_readings` only | A lookup table: edge → expected `travel_time_sec` for a given time bucket |
| Stage 2 (optional, only if Stage 1's error is worth correcting) | Gradient-boosted model predicting travel_time_sec from recent readings + time features | `traffic_readings` only, engineered into rolling features (last-N-readings, trend) | A corrected travel-time estimate, still edge + time-bucket scoped |

**Sampling density (pending team confirmation):** each polled road is read about 6.3 times a day (24 / 3.8h), roughly 758 times in 120 days. An hour-of-day × day-of-week profile has 168 cells, so that is about 4.5 readings per cell per road after four months, too thin to trust. Day/night buckets (night = 19:00 to 06:00 IST) give roughly 350 to 410 readings per road per bucket over the same period. Recommended starting scheme: day/night, matching `locality_risk_scores`; move to finer buckets only if observed density supports it. The collector stores `hour_of_day`, `day_of_week` and `time_bucket` on every row, so finer buckets stay possible later.

Do not build Stage 2 until Stage 1 is live and its error is actually measured — building a correction model before you know what you're correcting is premature, same discipline the PRD already applies to the RL layer.

## Data Model (extends `backend_schema.md`, does not replace it)

```sql
CREATE TABLE edge_travel_time_cache (
    edge_id         BIGINT REFERENCES road_edges(edge_id),
    time_bucket     TEXT NOT NULL,   -- hour-of-day × day-of-week bucket, or day/night to match edge_risk_cache
    predicted_travel_time_sec DOUBLE PRECISION NOT NULL,
    source          TEXT NOT NULL,   -- 'live_reading' | 'spatial_proxy' | 'static_fallback' — see Coverage Gap section below
    computed_at     TIMESTAMPTZ NOT NULL,
    model_version   TEXT NOT NULL,
    PRIMARY KEY (edge_id, time_bucket)
);
```
Same pattern as `edge_risk_cache` — precomputed by a batch job, not calculated per request, for the same reason (fast request-time routing). The `source` column is new — see below for why it's not optional.

**Note on `time_bucket` vs. the request contract:** `/route` now accepts a single `depart_at` timestamp (see `backend_schema.md` Section 4), and the backend derives this table's `time_bucket` (hour×day-of-week) server-side from that timestamp — the frontend never sends `time_bucket` directly. This table's internal storage format is unchanged; only how a request maps onto it changed.

## Required Fix to `/route` Logic (backend_schema.md Section 5)

Current:
```
edge_cost(e) = base_cost(e) × (1 + alpha × edge_risk_cache[e, time_bucket])
```
Should become:
```
travel_time(e) = edge_travel_time_cache[e, time_bucket]  OR  base_cost(e) if no reading exists yet (cold-start fallback)
edge_cost(e) = travel_time(e) × (1 + alpha × edge_risk_cache[e, time_bucket])
```
This is a one-line but structurally important change — without it, "live traffic data" is collected and stored but has zero effect on any route ROUTIQ actually returns, which contradicts the PRD's core pitch ("scores urban routes on live traffic conditions **and** a locality-level safety signal").

## Coverage Gap — Why a Two-Tier Fallback Isn't Enough

**Real Chennai numbers (verified via `build_road_list.py` / `MAPS.py` runs):** 8,223 named roads total. Even at 10 TomTom keys, only 1,000 get a live reading (quota ceiling: 20,000 requests/key/month, about 100 roads per key at a 3.8h interval). That leaves **~88% of roads** falling straight to `base_cost` — a flat, class-based speed estimate (`SPEED_MAP` in `graph_importer.py`: e.g. every "primary" road assumed to move at 40 km/h regardless of actual local conditions). That's not traffic-awareness, it's a guess wearing a data structure — unacceptable as a permanent state for the majority of the routing graph.

**Fix: a spatial-proxy tier between the live cache and the static fallback.** For any unpolled road, before falling back to the flat class-based number, look for the nearest *polled* road of the **same road class** within a configurable radius (default: 1.5 km) and borrow its live reading. Only fall back to the flat `base_cost` estimate when no polled road of the same class exists within that radius at all — which should be rare given the poll list (`build_road_list.py`) is prioritized and spread across the whole bbox, not clustered.

Revised fallback chain:
```
travel_time(e) = edge_travel_time_cache[e, time_bucket]                         (live reading — best)
                 OR nearest_polled_proxy(e, radius=1.5km, same road_type)        (spatial proxy — real local conditions)
                 OR base_cost(e)                                                (static class-based estimate — last resort)
```

Why this is a spatial join, not a new model: it's the same operation type already planned for `edge_risk_cache` (locality risk → edge midpoint). No new ML skill required — a nearest-neighbor spatial query against the same-timestamp set of currently-polled edges, filtered by matching `road_type`.

**Source tracking, not a silent guess:** every row in `edge_travel_time_cache` should carry a `source` column (`'live_reading'` | `'spatial_proxy'` | `'static_fallback'`) — same discipline already applied to `locality_risk_scores`' `confidence_tier` (a first-class column, never inferred from a missing value). This means the frontend or a future evaluation pass can always tell which of the three tiers produced a given number, instead of every value looking equally authoritative regardless of where it actually came from.

**Tuning note:** 1.5 km is a starting default, not a validated constant — too small and sparse/low-priority areas still fall through to the static tier most of the time; too large and the "proxy" stops being representative of genuinely local conditions. Treat this as something to check against real data once the pipeline is running, not a fixed choice.

## Evaluation

Time-based holdout only (train on weeks 1–N, evaluate on week N+1), same discipline as the risk-scoring gate — never a random split, since the whole point is generalizing to future traffic windows, not memorizing past ones. Metric: mean absolute error between `predicted_travel_time_sec` and the actual next `traffic_readings` value for that edge/bucket.

## Explicitly Out of Scope

- Any model trained on completed trips, user routes, or ETA-accuracy-as-experienced-by-a-user — no mechanism exists to collect this and none is planned (no accounts).
- Segment-sequence/attention models — deferred indefinitely; Stage 1 alone may be sufficient for a student project and should be judged sufficient before reaching for Stage 2.
- Real-time re-routing during a trip — out of scope per PRD non-goals; this model only informs the *initial* route choice, not a live journey.

## Immediate Next Step

Confirm `traffic_readings` has enough historical depth (multiple weeks, ideally covering both weekday and weekend patterns) before building Stage 1 — a profile built on three days of data will not capture a weekly cycle and will silently underperform without an obvious error signal.
