import sqlite3
import sys
from chennai_config import DB_PATH

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='traffic_observations'")
if c.fetchone():
    c.execute('PRAGMA table_info(traffic_observations)')
    if 'run_id' not in [row[1] for row in c.fetchall()]:
        conn.close()
        sys.exit(f'{DB_PATH} was created with the old schema (no run_id column). '
                 f'Use a fresh database file for collection; keep the old file only '
                 f'as the source of nodes/edges/road_list.')

c.execute('PRAGMA journal_mode=WAL')

c.execute('''CREATE TABLE IF NOT EXISTS nodes (
    node_id     INTEGER PRIMARY KEY,
    lat         REAL NOT NULL,
    lng         REAL NOT NULL,
    created_at  TEXT DEFAULT (datetime('now')))
''')

c.execute('''CREATE TABLE IF NOT EXISTS edges (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    u                 INTEGER NOT NULL,
    v                 INTEGER NOT NULL,
    road_name         TEXT,
    length_m          REAL,
    road_type         TEXT,
    speed_limit_kmh   REAL,
    tomtom_query_lat  REAL,
    tomtom_query_lng  REAL,
    created_at        TEXT DEFAULT (datetime('now')),
    UNIQUE(u, v))
''')

c.execute('''CREATE TABLE IF NOT EXISTS road_list (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    road_name      TEXT NOT NULL UNIQUE,
    lat            REAL NOT NULL,
    lng            REAL NOT NULL,
    api_key_group  INTEGER NOT NULL)
''')

c.execute('''CREATE TABLE IF NOT EXISTS collection_log (
    log_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at            TEXT NOT NULL,
    finished_at       TEXT,
    api_key_group     INTEGER NOT NULL,
    status            TEXT NOT NULL,
    roads_attempted   INTEGER DEFAULT 0,
    roads_succeeded   INTEGER DEFAULT 0,
    roads_failed      INTEGER DEFAULT 0,
    requests_made     INTEGER DEFAULT 0,
    error_details     TEXT)
''')
c.execute('CREATE INDEX IF NOT EXISTS idx_log_group_time ON collection_log(api_key_group, run_at)')

# edge_id holds road_list.id (one reading per named road); the name is kept
# because downstream adapters join on it.
c.execute('''CREATE TABLE IF NOT EXISTS traffic_observations (
    obs_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    edge_id              INTEGER NOT NULL,
    run_id               INTEGER NOT NULL,
    observed_speed_kmh   REAL,
    free_flow_speed_kmh  REAL,
    slowdown_factor      REAL,
    travel_time_secs     REAL,
    confidence           TEXT,
    hour_of_day          INTEGER,
    day_of_week          INTEGER,
    is_peak_hour         INTEGER,
    time_bucket          TEXT,
    api_key_used         INTEGER,
    collected_at         TEXT NOT NULL,
    UNIQUE(edge_id, run_id))
''')
c.execute('CREATE INDEX IF NOT EXISTS idx_obs_time ON traffic_observations(collected_at)')

c.execute('''CREATE TABLE IF NOT EXISTS query_logs (
    query_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    start_node         INTEGER,
    end_node           INTEGER,
    route_nodes        TEXT,
    total_distance_m   REAL,
    num_mode_switches  INTEGER,
    transport_mode     TEXT,
    hour_of_day        INTEGER,
    day_of_week        INTEGER,
    is_peak_hour       INTEGER,
    ml_score           REAL,
    timestamp          TEXT DEFAULT (datetime('now')))
''')

conn.commit()
conn.close()
print(f'Database ready: {DB_PATH}')
