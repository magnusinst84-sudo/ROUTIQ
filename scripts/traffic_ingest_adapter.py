# traffic_ingest_adapter.py
#
# Bridges collector.py's local SQLite output to Shruti's /ingest/traffic
# endpoint. The core problem this solves: collector.py polls per NAMED
# ROAD (one representative coordinate), but the routing graph is keyed
# per EDGE, and one named road maps to many edges. This script broadcasts
# each road-level reading to every edge belonging to that road.
#
# ASSUMPTION TO CONFIRM WITH SHRUTI: this assumes road_edges.edge_id in
# her PostGIS schema is the same value as edges.id in this local SQLite
# db — i.e. whatever script exports the graph into PostGIS copies the id
# column straight across. If her export reassigns IDs, this script sends
# edge_ids that don't exist on her side and every request will fail or
# silently no-op. Verify this before trusting the output.
#
# Safe to run repeatedly / re-send the same observations — /ingest/traffic
# is idempotent on (edge_id, recorded_at), so duplicates no-op on her end
# rather than double-inserting.

import sqlite3
import requests
import sys
from datetime import datetime

from chennai_config import DB_PATH as DB
INGEST_URL = 'http://127.0.0.1:8000/api/v1/ingest/traffic'  # confirmed working against Shruti's main.py
BATCH_SIZE = 500  # requests per POST, avoid one giant payload

# CONGESTION_LEVEL DERIVATION — not directly collected by collector.py.
# TomTom's raw congestion scale isn't stored (only observed_speed_kmh,
# free_flow_speed_kmh, slowdown_factor, confidence). Deriving a simple
# 0-4 severity bucket from slowdown_factor as a placeholder — confirm
# with Shruti/Tanmay whether this scale is what the schema actually
# expects, or whether TomTom's raw scale should be captured directly in
# collector.py instead (cleaner long-term, but a collector.py change,
# not something this adapter can fix after the fact).
def derive_congestion_level(slowdown_factor):
    if slowdown_factor is None:
        return 0
    if slowdown_factor >= 0.85:
        return 0  # free-flowing
    elif slowdown_factor >= 0.65:
        return 1  # light
    elif slowdown_factor >= 0.45:
        return 2  # moderate
    elif slowdown_factor >= 0.25:
        return 3  # heavy
    else:
        return 4  # severe


def get_edge_ids_for_road(cursor, road_name):
    cursor.execute('SELECT id FROM edges WHERE road_name = ?', (road_name,))
    return [row[0] for row in cursor.fetchall()]


def build_payloads():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    # Join traffic_observations -> road_list to get the road name each
    # observation was actually taken on.
    c.execute('''
        SELECT o.obs_id, o.travel_time_secs, o.slowdown_factor, o.collected_at,
               rl.road_name
        FROM traffic_observations o
        JOIN road_list rl ON o.edge_id = rl.id
    ''')
    observations = c.fetchall()
    print(f'{len(observations)} raw observations to expand across edges.')

    # Cache road_name -> [edge_ids] lookups so we don't re-query per row.
    road_edge_cache = {}
    payloads = []
    skipped_no_edges = 0

    for obs_id, travel_time_secs, slowdown_factor, collected_at, road_name in observations:
        if road_name not in road_edge_cache:
            road_edge_cache[road_name] = get_edge_ids_for_road(c, road_name)
        edge_ids = road_edge_cache[road_name]

        if not edge_ids:
            skipped_no_edges += 1
            continue

        congestion_level = derive_congestion_level(slowdown_factor)
        for edge_id in edge_ids:
            payloads.append({
                'edge_id': edge_id,
                'recorded_at': collected_at,
                'travel_time_sec': travel_time_secs,
                'congestion_level': congestion_level,
            })

    conn.close()
    print(f'{len(payloads)} edge-level readings built (broadcast across {len(road_edge_cache)} distinct roads).')
    if skipped_no_edges:
        print(f'WARNING: {skipped_no_edges} observations skipped — road_name had no matching edges. '
              f'Check for road_name mismatches between road_list and edges.')
    return payloads


def send_batch(batch):
    try:
        r = requests.post(INGEST_URL, json={'readings': batch}, timeout=15)
        if r.status_code == 200:
            return r.status_code, r.json()  # {accepted, duplicates, rejected, errors}
        return r.status_code, r.text[:300]
    except Exception as e:
        return None, str(e)


def main():
    payloads = build_payloads()
    if not payloads:
        print('Nothing to send.')
        return

    sent, dup, failed = 0, 0, 0
    for i in range(0, len(payloads), BATCH_SIZE):
        batch = payloads[i:i + BATCH_SIZE]
        status, detail = send_batch(batch)
        if status == 200:
            sent += detail.get('accepted', 0)
            dup += detail.get('duplicates', 0)
            if detail.get('rejected', 0):
                failed += detail['rejected']
                print(f'Batch {i}-{i+len(batch)}: {detail["rejected"]} rejected — {detail.get("errors", [])[:3]}')
        else:
            failed += len(batch)
            print(f'Batch {i}-{i+len(batch)} failed: {status} {detail}')

    print(f'Done: {sent} accepted, {dup} duplicates (already sent), {failed} failed.')


if __name__ == '__main__':
    main()
