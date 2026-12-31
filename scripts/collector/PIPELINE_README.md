# ROUTIQ traffic pipeline: Chennai

Collects TomTom Traffic Flow readings for 1,000 prioritized Chennai roads into SQLite.
Two environments share one codebase:

| Where | What runs | Files |
|---|---|---|
| Your machine (build time) | Pull the road graph from OSM, choose the 1,000 roads, export the road list | graph_importer.py, build_road_list.py, make_cloud_bundle.py, MAPS.py |
| Cloud VM (runtime) | Poll TomTom on a schedule and log every request | cloud_bundle/ (collector.py, scheduler.py, check_status.py, db_setup.py, seed_road_list.py, road_list.csv) |

## Quota model
TomTom allows 20,000 requests per key per month (confirmed on the dashboard for all 10 keys).
100 roads per key at a 3.8h interval projects 19,579 requests in a 31-day month. The collector
logs every request and refuses to start a run that would pass 19,900 in the trailing 31 days.
Roads outside the 1,000 are still in the routing graph and use the fallback chain described in
model-planning-doc.md (live reading, spatial proxy, static estimate).

## Build-time steps (local)
```
python scripts\db_setup.py
python scripts\graph_importer.py          # needs internet; 141k nodes, takes minutes
python scripts\build_road_list.py         # refuses to run twice; --rebuild only before any data exists
python scripts\make_cloud_bundle.py       # writes cloud_bundle/ including road_list.csv
```
Optional: `python scripts\MAPS.py` writes the Excel report and quota sheet to data\.
Do not run the old collector against the old local routiq_chennai.db: its schema predates
run_id/time_bucket and db_setup.py refuses it on purpose.

## Runtime (cloud)
See cloud_bundle/DEPLOY.md. After 24 hours compare each key's TomTom dashboard usage with
`check_status.py` before trusting the schedule.

## Data per run
Each row in traffic_observations has speed, free-flow speed, slowdown factor, travel time,
confidence, hour_of_day / day_of_week / is_peak_hour / time_bucket in Asia/Kolkata time, the
run it came from, and a UTC timestamp. About 6,300 rows a day across all keys.

## Other files
- query_logger.py: logs app route queries into query_logs.
- traffic_ingest_adapter.py: expands each road-level reading to every edge of that road and posts
  it to the backend's /api/v1/ingest/traffic. It assumes backend road_edges.edge_id equals the
  local edges.id; that is still unconfirmed with the backend owner.
- check_roads.py: ad hoc look at unnamed/residential roads.
