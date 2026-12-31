import sqlite3
import sys
import chennai_config as cfg

REBUILD = '--rebuild' in sys.argv

conn = sqlite3.connect(cfg.DB_PATH)
c = conn.cursor()

c.execute('SELECT COUNT(*) FROM road_list')
existing = c.fetchone()[0]
if existing:
    if not REBUILD:
        sys.exit(f'road_list already has {existing} rows. Re-run with --rebuild to replace it '
                 f'(only safe before any traffic has been collected: rebuilding changes road ids).')
    c.execute('SELECT COUNT(*) FROM traffic_observations')
    if c.fetchone()[0]:
        sys.exit('Refusing --rebuild: traffic_observations is not empty and references road ids.')
    c.execute('DELETE FROM road_list')

c.execute("""SELECT road_name, tomtom_query_lat, tomtom_query_lng, road_type, length_m
             FROM edges
             WHERE road_name IS NOT NULL AND road_name != 'Unnamed'
             ORDER BY id""")

# One representative point per named road (first edge seen), deduped by road
# name so one long arterial cannot take many poll slots.
road_info = {}
for name, lat, lng, road_type, length in c.fetchall():
    if name not in road_info:
        road_info[name] = {'lat': lat, 'lng': lng, 'road_type': road_type, 'total_length': 0.0}
    road_info[name]['total_length'] += (length or 0)

all_roads = list(road_info.items())
print(f'Total named roads in graph: {len(all_roads)}')

# Arterials before residential; longer roads first within a class.
def rank_key(item):
    _, info = item
    return (cfg.ROAD_TYPE_PRIORITY.get(info['road_type'], 9), -info['total_length'])

selected = sorted(all_roads, key=rank_key)[:cfg.MAX_POLL_ROADS]

# Spread roads evenly: the first (n % N_KEYS) groups get one extra road.
base, extra = divmod(len(selected), cfg.N_KEYS)
sizes = [base + (1 if g < extra else 0) for g in range(cfg.N_KEYS)]
idx = 0
for g, size in enumerate(sizes, start=1):
    for name, info in selected[idx:idx + size]:
        c.execute('INSERT INTO road_list (road_name, lat, lng, api_key_group) VALUES (?,?,?,?)',
                  (name, info['lat'], info['lng'], g))
    idx += size

conn.commit()
conn.close()
print(f'road_list built: {len(selected)} of {len(all_roads)} roads live-polled across {cfg.N_KEYS} groups '
      f'({min(sizes)}-{max(sizes)} per group).')
print(f'The other {len(all_roads) - len(selected)} roads stay in the routing graph without a live reading.')
