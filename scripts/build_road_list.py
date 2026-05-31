# build_road_list.py — run once after db_setup.py
# Reads Excel, builds clean 455-road list, assigns to 6 key groups
import openpyxl
import sqlite3

DB         = 'routiq_traffic.db'
EXCEL_PATH = 'data/thane_road_network.xlsx'

wb  = openpyxl.load_workbook(EXCEL_PATH)
ws2 = wb['Adjacency List']
ws3 = wb['Node Coordinates']

# Build node coord lookup
node_coords = {}
for row in ws3.iter_rows(min_row=2, values_only=True):
    if row[0]:
        node_coords[row[0]] = (row[1], row[2])

# Get one representative coordinate per named road
road_coords = {}
for row in ws2.iter_rows(min_row=2, values_only=True):
    if row[2] and row[2] != 'Unnamed' and row[2] not in road_coords:
        from_node = row[0]
        if from_node in node_coords:
            road_coords[row[2]] = node_coords[from_node]

roads = list(road_coords.items())
print(f'Total named roads: {len(roads)}')

# Assign to 6 groups
group_size = len(roads) // 6
conn = sqlite3.connect(DB)
c    = conn.cursor()

for i, (road_name, (lat, lng)) in enumerate(roads):
    group = min((i // group_size) + 1, 6)
    c.execute('''INSERT OR IGNORE INTO road_list
                 (road_name, lat, lng, api_key_group)
                 VALUES (?, ?, ?, ?)''',
              (road_name, lat, lng, group))

conn.commit()
conn.close()
print(f'Road list built. Groups assigned 1-6.')
print(f'Roughly {group_size} roads per group.')