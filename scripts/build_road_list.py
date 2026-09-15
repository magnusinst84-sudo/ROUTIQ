# build_road_list.py — run once after graph_importer.py
import sqlite3
from chennai_config import N_KEYS, MAX_POLL_ROADS, ROAD_TYPE_PRIORITY, MAX_ROADS_BEFORE_BUDGET_BREACH

DB = 'routiq_chennai.db'

conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute('''SELECT road_name, tomtom_query_lat, tomtom_query_lng, road_type, length_m
             FROM edges
             WHERE road_name IS NOT NULL AND road_name != 'Unnamed'
             ORDER BY id''')

# One representative coordinate per named road (first occurrence),
# deduped by road NAME rather than OSM segment ID — a single long
# arterial split across many segments shouldn't be able to eat dozens of
# poll-list slots by itself.
road_info = {}
for road_name, lat, lng, road_type, length in c.fetchall():
    if road_name not in road_info:
        road_info[road_name] = {'lat': lat, 'lng': lng, 'road_type': road_type, 'total_length': 0.0}
    road_info[road_name]['total_length'] += (length or 0)

all_roads = list(road_info.items())
print(f'Total named roads in graph: {len(all_roads)}')

# Rank: road-class priority first (arterials before residential), then
# total length within the same class — then cap at MAX_POLL_ROADS.
def rank_key(item):
    name, info = item
    priority = ROAD_TYPE_PRIORITY.get(info['road_type'], 9)
    return (priority, -info['total_length'])

ranked_roads = sorted(all_roads, key=rank_key)
roads = [(name, (info['lat'], info['lng'])) for name, info in ranked_roads[:MAX_POLL_ROADS]]

if len(all_roads) > MAX_POLL_ROADS:
    dropped = len(all_roads) - len(roads)
    print(f'{dropped} roads excluded from live TomTom polling (kept in the routing graph, '
          f'just not live-tracked — falls back through the spatial-proxy / static-fallback '
          f'chain, see model-planning-doc.md) — prioritized arterials/longer roads over residential.')
elif len(all_roads) > MAX_ROADS_BEFORE_BUDGET_BREACH:
    print(f'NOTE: MAX_POLL_ROADS ({MAX_POLL_ROADS}) is set above the hard ceiling '
          f'({MAX_ROADS_BEFORE_BUDGET_BREACH} at {N_KEYS} keys) — check your cap.')

group_size = max(len(roads) // N_KEYS, 1)

for i, (road_name, (lat, lng)) in enumerate(roads):
    group = min((i // group_size) + 1, N_KEYS)
    c.execute('''INSERT OR IGNORE INTO road_list
                 (road_name, lat, lng, api_key_group)
                 VALUES (?, ?, ?, ?)''',
              (road_name, lat, lng, group))

conn.commit()
conn.close()
print(f'Road list built: {len(roads)} roads (of {len(all_roads)} total in the graph) assigned to {N_KEYS} groups for live polling.')
print(f'Roughly {group_size} roads per group.')