# db_setup.py - run once to create tables on database
import sqlite3

DB = 'routiq_traffic.db'
conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS nodes (
    node_id         INTEGER PRIMARY KEY,
    lat             REAL NOT NULL,
    lng             REAL NOT NULL,
    created_at      TEXT DEFAULT (datetime('now')))
''')

c.execute('''CREATE TABLE IF NOT EXISTS edges (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    u                     INTEGER NOT NULL,
    v                     INTEGER NOT NULL,
    road_name             TEXT,
    length_m              REAL,
    road_type             TEXT,
    speed_limit_kmh       REAL,
    tomtom_query_lat      REAL,
    tomtom_query_lng      REAL,
    api_key_group         INTEGER,
    created_at            TEXT DEFAULT (datetime('now')),
    UNIQUE(u, v))
''')

c.execute('''CREATE TABLE IF NOT EXISTS traffic_observations (
    obs_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    edge_id                INTEGER NOT NULL,
    u                      INTEGER,
    v                      INTEGER,
    observed_speed_kmh     REAL,
    free_flow_speed_kmh    REAL,
    slowdown_factor        REAL,
    travel_time_secs       REAL,
    confidence             TEXT,
    hour_of_day            INTEGER,
    day_of_week            INTEGER,
    is_peak_hour           INTEGER,
    api_key_used           INTEGER,
    collected_at           TEXT DEFAULT (datetime('now')))
''')

c.execute('''CREATE TABLE IF NOT EXISTS collection_log (
    log_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at                  TEXT DEFAULT (datetime('now')),
    api_key_group           INTEGER,
    roads_attempted         INTEGER,
    roads_succeeded         INTEGER,
    roads_failed            INTEGER,
    requests_used_today     INTEGER,
    error_details           TEXT)
''')

c.execute('''CREATE TABLE IF NOT EXISTS road_list (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    road_name       TEXT NOT NULL,
    lat             REAL NOT NULL,
    lng             REAL NOT NULL,
    api_key_group   INTEGER NOT NULL)
''')
c.execute('''CREATE TABLE IF NOT EXISTS query_logs (
    query_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    start_node       INTEGER,
    end_node         INTEGER,
    route_nodes      TEXT,
    total_distance_m REAL,
    num_mode_switches INTEGER,
    transport_mode   TEXT,
    hour_of_day      INTEGER,
    day_of_week      INTEGER,
    is_peak_hour     INTEGER,
    ml_score         REAL,
    timestamp        TEXT DEFAULT (datetime('now')))
''')
conn.commit()
conn.close()
print('Database created: routiq_traffic.db')