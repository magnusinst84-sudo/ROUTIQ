# query_logger.py — import and call log_query() from Streamlit app
import sqlite3, json
from datetime import datetime

# UPDATED: was 'routiq_traffic.db' — reverted back in this copy, fixed again.
DB = 'routiq_chennai.db'
PEAK_HOURS = {7, 8, 9, 17, 18, 19, 20, 21}

def log_query(start_node, end_node, route_nodes,
              total_distance_m, num_mode_switches,
              transport_mode, ml_score):
    now     = datetime.now()
    hour    = now.hour
    dow     = now.weekday()
    is_peak = 1 if hour in PEAK_HOURS else 0

    conn = sqlite3.connect(DB)
    c    = conn.cursor()
    c.execute('''INSERT INTO query_logs
        (start_node, end_node, route_nodes, total_distance_m,
         num_mode_switches, transport_mode, hour_of_day,
         day_of_week, is_peak_hour, ml_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (start_node, end_node, json.dumps(route_nodes),
         total_distance_m, num_mode_switches, transport_mode,
         hour, dow, is_peak, ml_score))
    conn.commit()
    conn.close()