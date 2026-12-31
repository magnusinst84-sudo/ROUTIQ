import sqlite3
import osmnx as ox
from chennai_config import BBOX, DB_PATH

# Full drivable network, no road-class filtering: routing needs residential
# streets because real origins and destinations sit on them.
SPEED_MAP = {'motorway': 80, 'trunk': 60, 'primary': 40, 'secondary': 30,
             'tertiary': 20, 'residential': 15, 'unclassified': 20}
ox.settings.use_cache = True

# osmnx 2.x takes bbox=(west, south, east, north). osmnx 1.x needs separate
# north/south/east/west kwargs and raises a TypeError on bbox=.
G = ox.graph_from_bbox(bbox=BBOX, network_type='drive')
print(f'Graph: {len(G.nodes)} nodes, {len(G.edges)} edges')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

node_coords = {}
bad_nodes = 0
for nid, data in G.nodes(data=True):
    if 'x' not in data or 'y' not in data:
        bad_nodes += 1
        continue
    lat, lng = round(data['y'], 6), round(data['x'], 6)
    node_coords[nid] = (lat, lng)
    c.execute('INSERT OR IGNORE INTO nodes(node_id, lat, lng) VALUES (?,?,?)', (nid, lat, lng))

imported = skipped = 0
for u, v, data in G.edges(data=True):
    if u not in node_coords:
        skipped += 1
        continue
    name = data.get('name', 'Unnamed')
    if isinstance(name, list):
        name = ', '.join(name)
    hw = data.get('highway', 'unclassified')
    if isinstance(hw, list):
        hw = hw[0]
    spd = data.get('maxspeed', SPEED_MAP.get(hw, 20))
    try:
        spd = float(str(spd).split()[0])
    except ValueError:
        spd = SPEED_MAP.get(hw, 20)
    qlat, qlng = node_coords[u]
    c.execute('''INSERT OR IGNORE INTO edges
                 (u, v, road_name, length_m, road_type, speed_limit_kmh,
                  tomtom_query_lat, tomtom_query_lng)
                 VALUES (?,?,?,?,?,?,?,?)''',
              (u, v, name, round(data.get('length', 0), 2), hw, spd, qlat, qlng))
    imported += 1

conn.commit()
conn.close()
print(f'Processed {imported} edges ({skipped} skipped: start node had no coordinates; {bad_nodes} nodes lacked coordinates).')
print('Rows in the edges table can be slightly lower than this: UNIQUE(u, v) drops parallel edges.')
