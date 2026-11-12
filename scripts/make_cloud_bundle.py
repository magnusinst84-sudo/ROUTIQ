import csv
import os
import shutil
import sqlite3
import sys

import chennai_config as cfg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'cloud_bundle')
SOURCE_DB = next((a for a in sys.argv[1:] if not a.startswith('--')), cfg.DB_PATH)

CODE = ['chennai_config.py', 'db_setup.py', 'seed_road_list.py',
        'collector.py', 'scheduler.py', 'check_status.py']
EXTRAS = ['requirements.txt', '.env.example', 'routiq-scheduler.service', 'DEPLOY.md']

os.makedirs(OUT, exist_ok=True)
for f in CODE:
    shutil.copy(os.path.join(HERE, f), OUT)
for f in EXTRAS:
    shutil.copy(os.path.join(HERE, 'cloud_extras', f), OUT)

conn = sqlite3.connect(SOURCE_DB)
rows = conn.execute('SELECT id, road_name, lat, lng, api_key_group FROM road_list ORDER BY id').fetchall()
conn.close()
if not rows:
    sys.exit(f'No roads in {SOURCE_DB}: run build_road_list.py first.')
counts = {}
for r in rows:
    counts[r[4]] = counts.get(r[4], 0) + 1
if set(counts) != set(range(1, cfg.N_KEYS + 1)):
    sys.exit(f'Groups present {sorted(counts)} do not match 1..{cfg.N_KEYS}')

with open(os.path.join(OUT, 'road_list.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['id', 'road_name', 'lat', 'lng', 'api_key_group'])
    w.writerows(rows)

assert not os.path.exists(os.path.join(OUT, '.env')), 'a real .env must never be in the bundle'
print(f'Bundle written to {os.path.abspath(OUT)}')
print(f'road_list.csv: {len(rows)} roads, per group {dict(sorted(counts.items()))}')
