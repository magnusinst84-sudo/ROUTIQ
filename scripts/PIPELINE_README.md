# ROUTIQ Data Collection Pipeline — Chennai

## Overview
Collects real-time Chennai traffic data via TomTom Traffic Flow API.
Full Chennai road network (~350,700 edges, 8,223 named roads) imported;
1,000 highest-priority roads (arterials first) monitored hourly across
10 API keys. Data stored in SQLite for ML training (see `model-planning-doc.md`).

**Coverage note:** the remaining ~7,223 named roads stay in the routing
graph but don't get a live TomTom reading — they fall back through the
spatial-proxy / static-fallback chain described in `model-planning-doc.md`'s
"Coverage Gap" section, not a silent gap.

## Setup — Run Once

### 1. Install dependencies
pip install requests schedule python-dotenv openpyxl osmnx matplotlib

### 2. Create `.env` file in project root
```
TOMTOM_KEY_1=your_key_here
TOMTOM_KEY_2=your_key_here
TOMTOM_KEY_3=your_key_here
TOMTOM_KEY_4=your_key_here
TOMTOM_KEY_5=your_key_here
TOMTOM_KEY_6=your_key_here
TOMTOM_KEY_7=your_key_here
TOMTOM_KEY_8=your_key_here
TOMTOM_KEY_9=your_key_here
TOMTOM_KEY_10=your_key_here
```
Each key needs a separate TomTom developer account, **Traffic Flow API only** enabled (that's the only TomTom endpoint this pipeline calls — no Traffic Incidents, Routing, or Geocoding APIs needed).

### 3. Run setup scripts in order
```
python scripts\db_setup.py
python scripts\graph_importer.py
python scripts\build_road_list.py
```

### 4. Verify DB in DB Browser for SQLite
- `nodes`: ~141,387 rows
- `edges`: ~350,700 rows (graph_importer.py prints a slightly higher count at import time — SQLite's `UNIQUE(u,v)` constraint drops a small number of duplicate multi-edges, expected)
- `road_list`: 1,000 rows (100 per group across 10 groups)

## Running the Pipeline

### Manual test (one group)
```
python scripts\collector.py 1
```
Test every group individually (`1` through `10`) before trusting the scheduler unattended — confirms each key actually works and each `.env` line parses correctly.

### Start automated hourly collection
```
python scripts\scheduler.py
```
Groups fire at: :00, :06, :12, :18, :24, :30, :36, :42, :48, :54 (staggered every 6 minutes across 10 groups). Stagger timing is generated from `N_KEYS` in `chennai_config.py` at startup — changing `N_KEYS` requires restarting `scheduler.py` to take effect.

## Data Collection Stats (verified, not projected)
- 1,000 roads / 10 keys = 100 roads per key
- 100 roads × 24 hours = 2,400 requests/day per key
- Daily limit per key: 2,500 (TomTom free tier) — 100 requests/day headroom per key
- Total observations per day: ~24,000 rows
- Total observations per year: ~8.76 million rows

## Files
| Script | Purpose | Run |
|---|---|---|
| `chennai_config.py` | Shared bbox + budget constants (`BBOX`, `N_KEYS`, `MAX_POLL_ROADS`, `ROAD_TYPE_PRIORITY`) | Imported by everything else, not run directly |
| `db_setup.py` | Creates SQLite schema | Once |
| `graph_importer.py` | Imports OSMnx graph for the Chennai bbox | Once |
| `build_road_list.py` | Builds the 1,000-road priority-capped collection list, splits across `N_KEYS` groups | Once |
| `MAPS.py` | Standalone Excel report (road list + budget check) — no DB dependency, run anytime | Optional |
| `collector.py` | TomTom API calls per group | Hourly via scheduler |
| `scheduler.py` | Automates all `N_KEYS` groups, staggered | Continuous |
| `query_logger.py` | Logs Streamlit route queries | Via app |

## Database Tables
| Table | Purpose |
|---|---|
| `nodes` | ~141,387 Chennai intersections with coordinates |
| `edges` | ~350,700 road segments with speed estimates (full drivable network, no road-class filtering) |
| `road_list` | 1,000 named roads assigned to 10 API key groups — priority-capped subset of the full graph, not every road |
| `traffic_observations` | Real observed speeds — grows ~24,000 rows/day |
| `collection_log` | Audit trail of every hourly run |
| `query_logs` | Streamlit route queries |

## Reference: Thane Build
The original Thane pipeline's database (`routiq_traffic.db`) is kept untouched as a separate reference artifact — this pipeline writes to `routiq_chennai.db` only, never that file.