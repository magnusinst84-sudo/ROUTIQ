# ROUTIQ: project summary

Crime-aware navigation for Chennai. Routes are scored on a traffic-adjusted travel time and a locality safety score, and the user picks fastest or safety-weighted. Year-long academic project (Aug 2026 to Apr 2027), three lanes: Lane 1 AI/data/NLP and architecture (Tanmay), Lane 2 frontend, Lane 3 backend (Shruti).

## Review schedule
Review I done. Review II (Sep 21 to 25) done. Review III is Oct 12 to 16 (10 marks, guide). Review IV Jan 25 to 29, Review V Mar 8 to 12, Review VI/open house Mar 29 to Apr 2, report Apr 2, 2027.

## Status

| Area | State |
|---|---|
| Docs (PRD, TRD, schema, app flow, UI brief, model plan, lane docs, checkpoints, literature review) | Written and cross-checked; a few lines still stale (see pending) |
| Road graph | Built locally: 141,387 nodes, about 350,700 edges, 8,223 named roads |
| Road list | 1,000 prioritized roads, 100 per key, exported to cloud_bundle/road_list.csv |
| Traffic collector, scheduler, quota guard | Rewritten for the 20,000/key/month quota. Tested against a simulated TomTom API only |
| Cloud deployment | Bundle and DEPLOY.md ready; not deployed |
| Backend | Shruti's schema and FastAPI skeleton exist; my patched schema/main provided, confirm applied |
| Frontend | Main page in progress on demo data; not connected to the backend |
| Crime scraper, NLP extraction, geocoding, risk scoring | Specified and scripted, run only on fake data. Nothing run on real articles. Validation gate not started |
| Edge-level risk model | Blocked on a design decision (below) |

## The quota correction
The pipeline assumed 2,500 requests per key per day. The dashboard shows 20,000 per key per month, which is about 645 per day, roughly a quarter of the old budget. Public pages I found still said 2,500/day, so only the dashboard figure is trusted. What changed:
- Interval is 3.8h per key group, not hourly. 100 roads x 31 days x 24 / 3.8 = 19,579 requests, the tightest safe interval (3.72h is the break-even).
- Volume is about 6,300 rows a day (was 24,000).
- Scheduling is elapsed-time (last run + 3.8h, read from the DB), so it survives restarts and covers every hour of the day. Simulated over 120 days: all 24 IST hours covered in 6 days, no run skipped by the guard, peak trailing-31-day usage 19,600.
- The collector counts every request, stops on 429/403, and skips a run that would pass 19,900 in the trailing 31 days.
- Time features were being computed in server time; they are now Asia/Kolkata, which matters on a UTC VM.
- Per road, hour x weekday gives only about 4.5 readings per cell in four months. Day/night buckets give 350 to 410. I defaulted to day/night.

## Decisions I made that you should confirm
Interval 3.8h; safety buffer 100 requests; night window 19:00 to 06:00 IST; day/night as the starting bucket scheme; manual runs closer than half an interval are skipped unless forced; cloud VM gets road_list.csv only (no OSMnx, no edges table).

## Pending

Immediate (this week)
1. Review III prep: the NLP validation gate has not started. Scrape at least 50 articles, define "accurate", hand-label, run extraction.
2. Deploy cloud_bundle, test all 10 keys, start the scheduler, then compare TomTom dashboard usage with check_status.py after 24h. If TomTom counts more per call than the collector does, raise the interval.
3. Confirm with Shruti that road_edges.edge_id equals the local edges.id (the ingest adapter depends on it) and that the patched schema and main.py were applied.

Decisions needed
4. Edge-level risk model: TRD 1.6 names features but no ground-truth label, and incidents are only geocoded to locality level. Proposed: make Phase 1 a distance-weighted spatial smoothing formula, not a trained XGBoost, unless real edge-level labels exist.
5. Routing engine hosting (Lane 1 or Lane 3), still deferred.
6. Official baseline data: one-day check for locality-level Chennai crime statistics.
7. Police jurisdiction polygons: source not found. Gazetteer build method, population data, news sources and their robots.txt/ToS, spaCy vs LLM (decide after the gate; any LLM output must be span-verified).
8. TomTom historical data request: message drafted, send status unknown. Check whether TomTom can supply history for your query points at all.

Docs still stale
9. PRD Risk 7 and the TRD build-status line (left alone on purpose). Other docs may still mention the old daily quota or hourly cadence beyond the lines patched; grep for "hourly", "2,500", "1,041".
10. Old files in outputs (chennai_pipeline/ folder, loose copies) predate this package; routiq_pipeline/ supersedes them.

Not started: app.py (empty), frontend-to-backend wiring, the scoring batch jobs, the spatial-proxy fallback tier (designed, not coded), incidents/police endpoints beyond stubs.

## Risks
Free cloud tiers can reclaim idle instances, so back up weekly. Burst limits per key are unverified. Review III timing is tight against the NLP gate. The two-layer score has a weak baseline if no locality-level official data exists. A panelist already raised LLM hallucination in extraction; the span-grounding answer is documented but not demonstrated.

## Key numbers
Bbox 80.05 to 80.32 E, 12.83 to 13.24 N. 10 keys, 100 roads each, 3.8h, 19,579 of 20,000 requests per key per 31 days. 1,000 of 8,223 roads live-polled; the rest use the fallback chain.
