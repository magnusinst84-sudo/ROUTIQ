# Traffic Data Pipeline — Quota Correction & Redesign

**Status:** Fix required before deployment — supersedes the polling-rate assumptions in `chennai_config.py`, `model-planning-doc.md`, and TRD 1.1/1.6b where they conflict with this doc.

---

## 0. Summary — Problem, Cause, Fix

**Problem:** As designed, the traffic collection pipeline would exhaust each TomTom key's entire monthly quota in ~8 days, then go dead (zero requests possible) for the remaining ~22 days of every month. Over a 3-month run this repeats three times — not a one-time failure, a recurring monthly outage baked into the design.

**Why it's occurring:** `chennai_config.py` was built against an incorrect assumption — `TOMTOM_DAILY_LIMIT = 2500`, treated as a **per-day** cap. The actual confirmed limit is **20,000 requests/month/key** — a per-*month* cap, not a per-day one scaled up. These are not the same budget: 2,500/day × 30 days would allow 75,000/month, but the real monthly cap is ~3.75x tighter than that. The current design (100 roads/key, polled hourly) burns 2,400 requests/day/key — a rate that only makes sense against the wrong (daily) assumption, and blows through the real monthly cap in 8.3 days.

**Fix (adopted):** Keep the existing 1,000-road poll list (unchanged coverage, unchanged priority ranking), but reduce polling frequency from hourly to **every 3.8 hours** — the tightest interval that stays under the real 20,000/month cap even in a 31-day month — scheduled via elapsed-time (not a fixed clock anchor) so hour-of-day coverage rotates naturally instead of sticking to the same clock hours forever. Combine with a switch from hour×day-of-week to **day/night** time buckets so the resulting lower per-road sample count is still enough to train against. Full detail below.

---

## 1. What Was Wrong

`chennai_config.py` was built against `TOMTOM_DAILY_LIMIT = 2500` (assumed per-day, per-key). The actual confirmed limit is **20,000 requests/month/key** — not the same number scaled up. 2,500/day × 30 days would be 75,000/month; the real cap is ~3.75x tighter.

**Consequence of the error:** at the original design (100 roads/key, polled hourly):
- 100 req/hour × 24 hours = 2,400 requests/day/key
- 20,000 ÷ 2,400 = key exhausts its full monthly quota in **8.3 days**
- For the remaining ~22 days of every month, that key is dead until the next monthly reset

Over a 3-month run this produces a repeating pattern — ~8 days of real data, then a ~22-day gap, three times over — not a one-time failure.

---

## 2. Corrected Design — Flat 1,000 Roads, Reduced Frequency

Rather than cutting road coverage, the adopted fix keeps all 1,000 currently-polled roads (12.6% of the 8,223-road network) and stretches the polling interval so the same 100-roads-per-key design fits the real monthly cap:

```
Monthly cap:           20,000 requests / key
Roads per key:         100 (unchanged)
Target polling interval: every 3.8 hours (~6.32 polls/day)

Requests/day/key  = 100 roads x 6.316 polls/day     = ~631.6
Requests/month/key (30-day month)  = 631.6 x 30      = ~18,947
Requests/month/key (31-day month, worst case)        = ~19,579
                                                       -> ~2% buffer even in a 31-day month

(A rounder 4h interval gives more buffer (~18,000/month, ~10%),
 but 3.8h is the tightest interval that still stays under the
 20,000 cap in every real calendar month -- 3.6h and 3.7h both
 exceed 20,000 in any 31-day month, which is 7 months of the year.)
```

This is a straightforward frequency change, not a coverage cut: the same 1,000 roads, the same per-key group assignment, the same `ROAD_TYPE_PRIORITY` ranking — only the scheduler's polling interval changes, from hourly to every 3.8 hours.

**Rotation comes for free at 3.8h — no explicit offset logic needed.** A round interval like 4h divides evenly into 24, so a naive "every 4 hours starting at :00" schedule would sample the *same six clock hours every day forever* (00, 04, 08, 12, 16, 20) — permanently zero data for the other 18 hours. 3.8h doesn't divide evenly into 24, so a simple **elapsed-time scheduler** (next run = last run + 3.8h, with no fixed daily clock anchor) naturally drifts through all 24 hours over time — confirmed by simulation: a pure elapsed-time schedule touches all 24 hour-buckets within roughly 200 polls (~32 days), no manual "shift the offset by 1 hour per day" logic required.

---

## 3. Why This Doesn't Break the Architecture

The three-tier fallback (`live reading -> spatial proxy -> static fallback`, TRD 1.6b / `model-planning-doc.md`) already assumes most roads (the other 7,223) never get a live reading at all. Slowing the polling interval for the 1,000 that do get live reads doesn't change that architecture — it changes how *fresh* a live reading is between refreshes, which is a smaller change than losing live coverage on roads entirely.

---

## 4. Alternative Considered and Rejected — Tiered Polling Frequency by Road Class

A tiered scheme (poll arterials more often than residential streets, using `ROAD_TYPE_PRIORITY` to set *frequency* rather than just which roads make the list) was considered as a way to spend the corrected budget more intelligently. **Rejected once checked against real per-class counts from the Chennai OSM extract:**

| Road class | Actual road count (verified) | At originally-proposed frequency | Monthly cost |
|---|---|---|---|
| Motorway/trunk/primary (+links) | 245 | Hourly | 176,400 |
| Secondary/tertiary (+links) | 1,013 | Every 4h | 182,340 |
| Unclassified/residential/living_street | 6,965 | Skipped (proxy/static only) | 0 |

245 arterial roads polled hourly alone consumes 176,400/month — 88% of the entire 200,000/month network-wide budget (10 keys x 20,000) — before secondary/tertiary roads are touched at all. Combined, the naive tiered proposal totals 358,740/month, **79% over the total available budget.**

A feasible tiered variant exists (tier 1 every 2h, tier 2 every 8h, tier 3 skipped -> ~179,370/month, under budget) and would cover more roads live (1,258 vs. 1,000) than the flat design. It was not adopted here in favor of the simpler flat 1,000-road/4h design — kept in this doc as a documented, evaluated alternative, not a dead end, in case road coverage becomes a higher priority than scheduling simplicity later.

---

## 5. Fix: Time-Bucket Granularity

**Problem:** at 100 roads/key polled every 3.8 hours (~6.3 polls/day), each road accumulates ~190 readings/month. Split across `model-planning-doc.md`'s originally stated hour-of-day x day-of-week buckets (168 total), that's ~1.1 samples/bucket/month — not enough to compute a stable average, and structurally incapable of even sampling all 24 hours evenly at a fixed multi-hour interval.

**Fix:** use **day/night buckets** (2 total), matching `locality_risk_scores`' already-stated minimum granularity (TRD 1.5) and `edge_travel_time_cache`'s own schema note ("hour-of-day x day-of-week bucket, **or day/night** to match `edge_risk_cache`"). At 2 buckets:
- ~180 readings/month -> ~90 samples/bucket/month, ~270/bucket over 3 months — enough to compute a real mean and observe variance.

**If rush-hour distinction is genuinely needed later:** a middle ground of 4-6 broader buckets (e.g. morning-rush / midday / evening-rush / night) is possible, but should be a deliberate choice validated against real per-bucket sample counts — not a default reached for before checking whether the data supports it.

---

## 6. Config Changes Required (`chennai_config.py`)

```python
# BEFORE (wrong -- daily limit assumed):
TOMTOM_DAILY_LIMIT = 2500
MAX_ROADS_BEFORE_BUDGET_BREACH = int((TOMTOM_DAILY_LIMIT / HOURS_PER_DAY) * N_KEYS)  # 1041

# AFTER (corrected -- monthly limit, same 1,000-road list, reduced frequency):
TOMTOM_MONTHLY_LIMIT = 20000       # requests/month/key, confirmed
DAYS_PER_MONTH_MAX = 31             # use the worst case, not an assumed 30
POLL_INTERVAL_HOURS = 3.8           # tightest interval that stays under 20,000
                                     # even in a 31-day month (~2% buffer worst case)
                                     # -- does NOT divide evenly into 24, which is
                                     # deliberate: see ROTATION note below
ROTATION_METHOD = 'elapsed_time'    # schedule next run as last_run + POLL_INTERVAL_HOURS,
                                     # never anchored to a fixed daily clock time --
                                     # because 3.8 doesn't divide 24 evenly, this alone
                                     # drifts through all 24 hour-of-day buckets over
                                     # ~32 days with no extra offset-rotation logic needed

MAX_POLL_ROADS = 1000              # unchanged -- coverage is not being cut

TIME_BUCKET_SCHEME = 'day_night'   # was implicitly hour_x_dow; now explicit and matches edge_risk_cache
```

---

## 7. Open Items Before This Is Final

1. **TomTom's per-second/per-minute burst limit** — still unconfirmed separately from the monthly cap. Even at the corrected lower rate, requests must be paced (not batched) to avoid tripping a separate short-window throttle. Confirm from TomTom's dashboard/docs before writing the scheduler.
2. **Whether "3 months" is still the right collection window** — `model-planning-doc.md`'s own Stage 1 requirement is "multiple weeks, ideally covering weekday and weekend patterns," not 3 months specifically. With day/night buckets, 4-6 weeks may already produce sufficient samples/bucket; re-evaluate against Review IV's timeline (Jan 25-29).

---

## 8. What Doesn't Change

- Three-tier fallback chain (`live -> spatial_proxy -> static_fallback`) — unchanged.
- `edge_travel_time_cache` schema — unchanged; only the value populating `time_bucket` changes (day/night instead of hour x day-of-week).
- 10-key architecture — unchanged.
- 1,000-road poll list and its priority ranking — unchanged. Only the polling *interval* changes (hourly -> every 3.8h, elapsed-time scheduled).

---

## 9. File-by-File Fixes (based on actual source)

### `chennai_config.py`
- **Root cause of the whole issue.** `TOMTOM_DAILY_LIMIT = 2500` is a per-day assumption; the real cap is `20,000/month`. Replace per Section 6 above: `TOMTOM_MONTHLY_LIMIT`, `POLL_INTERVAL_HOURS = 4`, `TIME_BUCKET_SCHEME`. `MAX_POLL_ROADS` stays at 1,000.

### `db_setup.py`
- **No uniqueness constraint on `traffic_observations`.** Nothing stops a duplicate insert if `collector.py` is run twice for the same group/interval (e.g. a manual test run per the README's own "test every group individually" instructions, followed by the scheduler firing the same window). Add a constraint like `UNIQUE(edge_id, hour_of_day, day_of_week, collected_at)` or an application-level check, or test runs will silently contaminate the same table used for model training.
- **No monthly-usage tracking table/column.** `collection_log.requests_used_today` (misnamed — see `collector.py` below) has nowhere to accumulate a running per-key monthly total. Needs either a new table (`key_usage_monthly(api_key_group, month, requests_used)`) or a query that sums `collection_log` per key per calendar month at runtime.

### `graph_importer.py`
- `qlat, qlng = node_coords.get(u, (0, 0))` — if a node is ever missing from `node_coords` (shouldn't normally happen, but not impossible with malformed OSM data), this silently produces `(0, 0)` — a real coordinate in the Gulf of Guinea, not an error. If such an edge later gets selected into the poll list, `collector.py` would silently query TomTom for the wrong location and log it as a normal success. Should raise/skip instead of defaulting, matching the "reject rather than guess" discipline already used elsewhere in this project (`backend_schema.md`'s `/ingest/*` rejection rule).
- The per-edge `api_key_group` column populated here is vestigial (per your own comment) — consider dropping the column or the assignment loop entirely rather than leaving dead logic that could confuse a future reader into thinking it's the real assignment mechanism (it isn't -- `build_road_list.py` is).

### `build_road_list.py`
- No change needed to the road list itself (1,000 roads, same ranking). The polling *interval* now lives in the scheduler/collector, not here.
- Minor, independent of this fix: `group_size = max(len(roads) // N_KEYS, 1)` combined with `min((i // group_size) + 1, N_KEYS)` overloads the *last* group whenever `len(roads)` doesn't divide evenly by `N_KEYS`. At exactly 1,000 roads / 10 keys this divides evenly (100 each) so it's currently invisible, but worth fixing defensively (e.g. `divmod`-based even distribution) in case `MAX_POLL_ROADS` ever changes to a non-round number later.
- This same bucketing logic is duplicated in `MAPS.py` — fix both together if fixed at all, or they'll drift, the same failure pattern already flagged in `map-rendering-guide.md` for a different duplicated-query problem.

### `collector.py`
- **The single most important finding: there is no quota enforcement anywhere in this file.** `requests_used_today` is misleadingly named — it's set to `succeeded` (this run's count), not a cumulative total, and nothing checks it against any limit before or during a run. All of the corrected math in this doc is arithmetic performed *outside* the code; nothing in `collector.py` or `scheduler.py` actually stops a key from exceeding its monthly cap. This needs a real pre-flight check: query cumulative usage for `(api_key_group, current_month)` before running, and skip/abort if it would exceed the monthly limit — not just log after the fact.
- `query_tomtom`'s exception handling collapses every failure mode (429 rate-limit, timeout, 5xx, malformed response) into the same generic `None` / caught exception, and `errors` only records `road_id`/`road_name`, never the actual status code or exception message. This makes it structurally impossible to distinguish "TomTom rate-limited us" from "no data for this point" from "network blip" after the fact — exactly the ambiguity that made the original key-group-5 failure a mystery. Capture and log the actual status code/exception type per failure.
- `time.sleep(0.5)` between requests (~2 req/sec/key) is still unverified against TomTom's actual per-second/burst limit (Open Item #1 in Section 7) -- confirm that number before trusting this sleep value is sufficient.
- On hitting a 429 specifically, the loop should stop for that group's remaining roads this run (further requests will likely also fail and may still count against quota), not continue attempting all other roads and logging each as a generic failure.

### `scheduler.py`
- Change trigger from `schedule.every().hour.at(...)` to an elapsed-time interval of 3.8 hours — **not** the `schedule` library's fixed clock-anchor pattern. The current design (`schedule.every().hour.at(f':{minute_mark:02d}')`) anchors to specific clock minutes, which would force 3.8h into either an uneven clock pattern or (if forced to a round number like 4h) the same-six-hours-forever problem. Instead: track `last_run_time` per group (persisted across restarts, e.g. in `collection_log` or a small state file), and trigger the next run when `now >= last_run_time + timedelta(hours=3.8)`. This is what makes the natural hour-of-day rotation work — no manual offset-tracking logic needed, just don't anchor to fixed clock times.
- Otherwise sound -- the cross-platform path fix and `sys.executable` usage are both real, correct fixes over a prior hardcoded-Windows-path version.

### `MAPS.py`
- **Currently produces an actively misleading Excel output.** The "Summary" sheet's budget-check formula (`=IF(C{i}<=$B$3,"OK","OVER LIMIT")`) checks each group's *daily* request count against `TOMTOM_DAILY_LIMIT` (2,500) -- the wrong, already-invalidated number, and doesn't account for the new 3.8h interval either. Anyone opening this spreadsheet today would see "OK" for a design that actually violates the real monthly cap. Must be updated to check monthly totals (`100 roads x ~6.32 polls/day x 31 days (worst case) = ~19,579`) against `TOMTOM_MONTHLY_LIMIT` (20,000), not daily against the old constant.
- Shares the same uneven-group-size logic as `build_road_list.py` -- currently invisible at exactly 1,000/10, low priority to fix unless `MAX_POLL_ROADS` changes.

### `PIPELINE_README.md`
- **"Data Collection Stats (verified, not projected)" is the section most directly falsified by the quota correction.** "Daily limit per key: 2,500 (TomTom free tier) -- 100 requests/day headroom per key" states the wrong cap as verified fact, and assumes hourly polling. Needs a full rewrite: 100 roads/key x ~6.32 polls/day (every 3.8h) x 31 days (worst case) = ~19,579/month/key (~2% headroom under 20,000); total observations/day = 1,000 roads x ~6.32 polls/day = ~6,320 rows/day (not 24,000); recompute the yearly projection accordingly.
- The 10-separate-developer-account setup instructions should carry the ToS-risk caveat that currently only lives as a comment in `chennai_config.py` -- a reader who only reads the README wouldn't see that warning at all.

### `query_logger.py`
- No fixes needed relative to this issue -- unaffected by the quota correction, not part of the traffic-collection path.

---

## 10. Design Assessment

**Real strengths, not just politeness:** the codebase has better self-documentation discipline than most student pipelines -- `NOTE:`/`UPDATED:` comments explain *why* a change was made, not just what changed (e.g. the cross-platform path fix in `scheduler.py`, the vestigial-column callout in `graph_importer.py`, the explicit refusal to scale past 10 keys due to ToS risk rather than just "because it's slower otherwise"). Deduping `build_road_list.py`'s poll list by road *name* rather than raw OSM segment ID was a genuinely correct call that a less careful pass would have missed. The three-tier fallback design and the deliberate never-impute-insufficient-data discipline (carried consistently from the crime-scoring side into the traffic side) show real architectural coherence across the whole project, not just this one pipeline.

**The core failure mode, and it's a specific, nameable one:** rigor was spent on *derivation*, not on *verifying premises*. `MAX_ROADS_BEFORE_BUDGET_BREACH` is computed correctly, precisely, from `TOMTOM_DAILY_LIMIT` -- the arithmetic is right, the input was wrong, and nothing in the design questioned the input before building five files and a spreadsheet on top of it. This is the same pattern that showed up earlier with the 100/hour assumption and the $19.62-scale extrapolation: confident, careful math applied to an unverified number, presented with the same tone of certainty as verified facts. The README's own section header -- "Data Collection Stats (**verified, not projected**)" -- is the clearest artifact of this: it explicitly claims verification for numbers that were never actually checked against TomTom's real documentation.

**The second real gap: enforcement exists on paper, not in code.** Every constraint in this system (monthly caps, polling interval) lives in comments, config constants, and this fix doc -- none of it is actually checked at runtime by `collector.py` before a request fires. A system this thoughtfully commented should have a quota guard clause, and doesn't. That's a bigger tell than the wrong number itself: the wrong number was a research failure; the missing enforcement is a design gap that would have let the *right* number silently fail the same way.

**Net assessment:** above-average engineering hygiene and architectural self-awareness for a solo second-year build, undermined by a habit of treating derived confidence as a substitute for source verification, and by constraints that are documented everywhere except in the one place (running code) that would actually prevent violating them. Fix the verification habit and add runtime enforcement, and the actual design instincts underneath are solid.
