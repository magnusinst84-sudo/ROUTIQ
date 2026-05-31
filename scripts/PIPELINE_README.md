# ROUTIQ Data Collection Pipeline

## Overview
Collects real-time Thane traffic data via TomTom Traffic Flow API.
480 named roads monitored hourly across 6 API keys.
Data stored in SQLite for ML training and RL agent (Phase 2).

## Setup — Run Once

### 1. Install dependencies
pip install requests schedule python-dotenv openpyxl osmnx

### 2. Create .env file in project root
TOMTOM_KEY_1=your_key_here
TOMTOM_KEY_2=your_key_here
TOMTOM_KEY_3=your_key_here
TOMTOM_KEY_4=your_key_here
TOMTOM_KEY_5=your_key_here
TOMTOM_KEY_6=your_key_here

### 3. Run setup scripts in order
python scripts\db_setup.py
python scripts\graph_importer.py
python scripts\build_road_list.py

### 4. Verify DB in DB Browser for SQLite
- nodes: ~7,310 rows
- edges: ~16,469 rows
- road_list: 480 rows (80 per group)

## Running the Pipeline

### Manual test (one group)
python scripts\collector.py 1

### Start automated hourly collection
python scripts\scheduler.py

Groups fire at: :00, :05, :10, :15, :20, :25 each hour.

## Data Collection Stats
- 480 roads / 6 keys = 80 roads per key
- 80 roads x 24 hours = 1,920 requests/day per key
- Daily limit per key: 2,500 (TomTom free tier)
- Total observations per day: ~11,520 rows
- Total observations per year: ~4.2 million rows

## Files
| Script | Purpose | Run |
|---|---|---|
| db_setup.py | Creates SQLite schema | Once |
| graph_importer.py | Imports OSMnx graph | Once |
| build_road_list.py | Builds 480-road collection list | Once |
| collector.py | TomTom API calls per group | Hourly via scheduler |
| scheduler.py | Automates all 6 groups | Continuous |
| query_logger.py | Logs Streamlit route queries | Via app |

## Database Tables
| Table | Purpose |
|---|---|
| nodes | 7,310 Thane intersections with coordinates |
| edges | 16,469 road segments with speed estimates |
| road_list | 480 named roads assigned to 6 API key groups |
| traffic_observations | Real observed speeds — grows 11,520 rows/day |
| collection_log | Audit trail of every hourly run |
| query_logs | Streamlit route queries — future RL training data |

##