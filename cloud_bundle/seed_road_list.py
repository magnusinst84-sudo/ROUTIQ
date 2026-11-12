import csv
import sqlite3
import sys
from collections import Counter
from chennai_config import DB_PATH, BBOX, N_KEYS

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'road_list.csv'
REPLACE = '--replace' in sys.argv
MARGIN = 0.05

west, south, east, north = BBOX
rows = []
with open(CSV_PATH, newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        rows.append((int(r['id']), r['road_name'], float(r['lat']), float(r['lng']), int(r['api_key_group'])))

problems = []
if len(set(r[0] for r in rows)) != len(rows):
    problems.append('duplicate ids')
if len(set(r[1] for r in rows)) != len(rows):
    problems.append('duplicate road names')
for rid, name, lat, lng, grp in rows:
    if not (1 <= grp <= N_KEYS):
        problems.append(f'id {rid}: group {grp} outside 1..{N_KEYS}')
    if not (south - MARGIN <= lat <= north + MARGIN and west - MARGIN <= lng <= east + MARGIN):
        problems.append(f'id {rid} ({name}): ({lat}, {lng}) outside bbox')
if problems:
    sys.exit('Refusing to seed:\n  ' + '\n  '.join(problems[:20]))

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute('SELECT COUNT(*) FROM road_list')
existing = c.fetchone()[0]
if existing and not REPLACE:
    conn.close()
    sys.exit(f'road_list already has {existing} rows. Re-run with --replace to overwrite '
             f'(this changes road ids, so only do it on a database with no observations).')
if existing and REPLACE:
    c.execute('SELECT COUNT(*) FROM traffic_observations')
    if c.fetchone()[0]:
        conn.close()
        sys.exit('Refusing --replace: traffic_observations is not empty and references road ids.')
    c.execute('DELETE FROM road_list')

c.executemany('INSERT INTO road_list (id, road_name, lat, lng, api_key_group) VALUES (?,?,?,?,?)', rows)
conn.commit()
conn.close()
print(f'Seeded {len(rows)} roads from {CSV_PATH}')
for g, n in sorted(Counter(r[4] for r in rows).items()):
    print(f'  group {g}: {n} roads')
