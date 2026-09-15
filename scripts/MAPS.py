# MAPS.py — standalone Excel road-list tool for Chennai
#
# Generalized to N_KEYS (chennai_config.py) instead of hardcoded 6.
# Output now goes to data/ (matching the repo's existing convention of
# data/thane_road_network.xlsx), not the repo root.
#
# Run from repo root: python scripts\MAPS.py

import os
import osmnx as ox
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter
from collections import defaultdict
from chennai_config import BBOX, N_KEYS, MAX_POLL_ROADS, ROAD_TYPE_PRIORITY, TOMTOM_DAILY_LIMIT, HOURS_PER_DAY

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# ── 1. DOWNLOAD GRAPH ──────────────────────────────────────────────────────────
ox.settings.use_cache = True
G = ox.graph_from_bbox(bbox=BBOX, network_type="drive")  # full network — confirmed, no arterial-only filter

print(f"Nodes: {len(G.nodes)}")
print(f"Edges: {len(G.edges)}")

# ── 2. SAVE MAP IMAGE ──────────────────────────────────────────────────────────
fig, ax = ox.plot_graph(G, show=False, close=False)
plt.savefig(os.path.join(DATA_DIR, "chennai_map.png"), dpi=300, bbox_inches='tight')
plt.close()
print(f"Map saved as {DATA_DIR}/chennai_map.png")

# ── 3. GET ROAD NAMES ──────────────────────────────────────────────────────────
edges = ox.graph_to_gdfs(G, nodes=False)

unique_names = set()
for name in edges['name'].dropna():
    if isinstance(name, list):
        for n in name:
            unique_names.add(n)
    else:
        unique_names.add(name)

print(f"Total unique road names: {len(unique_names)}")

# ── 4. BUILD ADJACENCY LIST + PER-ROAD AGGREGATION ─────────────────────────────
# NOTE: this dict-based aggregation (keyed by combined name string) is why
# this count can differ from the "unique road names" count above, which
# splits multi-name OSM tags into separate entries — two different
# counting passes over the same data, not a bug in either individually,
# but worth not treating them as interchangeable.
adjacency = defaultdict(list)
road_agg = defaultdict(lambda: {'road_type': None, 'total_length': 0.0, 'lat': None, 'lng': None})

for u, v, data in G.edges(data=True):
    name = data.get('name', 'Unnamed')
    if isinstance(name, list):
        name = ', '.join(name)
    length = round(data.get('length', 0), 2)
    hw = data.get('highway', 'unclassified')
    if isinstance(hw, list):
        hw = hw[0]
    adjacency[u].append((v, name, length, hw))
    if name and name != 'Unnamed':
        entry = road_agg[name]
        entry['road_type'] = hw
        entry['total_length'] += length
        if entry['lat'] is None:
            node_data = G.nodes[u]
            entry['lat'] = round(node_data['y'], 6)
            entry['lng'] = round(node_data['x'], 6)

# ── 5. BUILD PRIORITIZED, CAPPED POLL LIST ──────────────────────────────────────
def rank_key(item):
    name, info = item
    priority = ROAD_TYPE_PRIORITY.get(info['road_type'], 9)
    return (priority, -info['total_length'])

ranked_roads = sorted(road_agg.items(), key=rank_key)
poll_list = ranked_roads[:MAX_POLL_ROADS]
poll_list_names = set(name for name, info in poll_list)

print(f"{len(poll_list)} of {len(road_agg)} roads selected for live TomTom polling "
      f"(capped at {MAX_POLL_ROADS}, {N_KEYS} keys, prioritized arterials-first).")
if len(road_agg) > MAX_POLL_ROADS:
    print(f"{len(road_agg) - MAX_POLL_ROADS} roads excluded from live polling — "
          f"still routable, just using a static fallback speed instead of a live reading.")

# ── 6. ASSIGN TO N_KEYS API KEY GROUPS ──────────────────────────────────────────
# UPDATED: was hardcoded to 6 groups — now uses N_KEYS from chennai_config.py.
group_size = max(len(poll_list) // N_KEYS, 1)
keyed_roads = []
for i, (name, info) in enumerate(poll_list):
    group = min((i // group_size) + 1, N_KEYS)
    keyed_roads.append((name, info['lat'], info['lng'], group))

# ── 7. EXPORT TO EXCEL ─────────────────────────────────────────────────────────
wb = openpyxl.Workbook()
header_fill = PatternFill("solid", start_color="1F4E79", end_color="1F4E79")
header_font = Font(bold=True, color="FFFFFF", name="Arial")

ws1 = wb.active
ws1.title = "Road Names"
ws1.append(["#", "Road Name"])
for cell in ws1[1]:
    cell.fill = header_fill; cell.font = header_font; cell.alignment = Alignment(horizontal="center")
for i, name in enumerate(sorted(unique_names), 1):
    ws1.append([i, name])
ws1.column_dimensions['A'].width = 6
ws1.column_dimensions['B'].width = 50

ws2 = wb.create_sheet("Unique Roads")
ws2.append(["Road Name", "Road Type", "Total Length (m)", "In Poll List"])
for cell in ws2[1]:
    cell.fill = header_fill; cell.font = header_font; cell.alignment = Alignment(horizontal="center")
for name, info in sorted(road_agg.items(), key=lambda kv: -kv[1]['total_length']):
    in_poll = "Yes" if name in poll_list_names else ""
    ws2.append([name, info['road_type'], round(info['total_length'], 2), in_poll])
for col, w in zip('ABCD', [50, 16, 18, 14]):
    ws2.column_dimensions[col].width = w
last_row_ws2 = len(road_agg) + 1

ws3 = wb.create_sheet("Road List (Keyed)")
ws3.append(["Road Name", "Latitude", "Longitude", "API Key Group"])
for cell in ws3[1]:
    cell.fill = header_fill; cell.font = header_font; cell.alignment = Alignment(horizontal="center")
for name, lat, lng, group in keyed_roads:
    ws3.append([name, lat, lng, group])
for col, w in zip('ABCD', [40, 15, 15, 15]):
    ws3.column_dimensions[col].width = w
last_row_ws3 = len(keyed_roads) + 1

# UPDATED: Summary sheet now loops over N_KEYS groups instead of a
# hardcoded 6-row block (rows 7-12) — now rows 7 through 6+N_KEYS.
ws4 = wb.create_sheet("Summary")
ws4['A1'] = "ROUTIQ Chennai — Road Collection Budget Check"
ws4['A1'].font = Font(name='Arial', bold=True, size=13)
ws4['A3'] = "TomTom free-tier daily limit (requests/key)"
ws4['B3'] = TOMTOM_DAILY_LIMIT
ws4['A4'] = "Collection frequency (polls/day)"
ws4['B4'] = HOURS_PER_DAY
ws4['A5'] = "Number of API keys"
ws4['B5'] = N_KEYS
for ref in ['A3', 'A4', 'A5']:
    ws4[ref].font = Font(name='Arial')
for ref in ['B3', 'B4', 'B5']:
    ws4[ref].font = Font(name='Arial', color='0000FF')

headers4 = ["API Key Group", "Roads Assigned", "Requests/Day", "Within Free Tier?"]
for col, h in enumerate(headers4, start=1):
    cell = ws4.cell(row=7, column=col, value=h)
    cell.fill = header_fill; cell.font = header_font; cell.alignment = Alignment(horizontal="center")

red_fill = PatternFill("solid", start_color="FFC7CE", end_color="FFC7CE")
first_data_row = 8
last_data_row = 7 + N_KEYS
for i, group in enumerate(range(1, N_KEYS + 1), start=first_data_row):
    ws4.cell(row=i, column=1, value=group).font = Font(name='Arial')
    ws4.cell(row=i, column=2, value=f"=COUNTIF('Road List (Keyed)'!D2:D{last_row_ws3},A{i})").font = Font(name='Arial')
    ws4.cell(row=i, column=3, value=f"=B{i}*$B$4").font = Font(name='Arial')
    ws4.cell(row=i, column=4, value=f'=IF(C{i}<=$B$3,"OK","OVER LIMIT")').font = Font(name='Arial')
ws4.conditional_formatting.add(f'D{first_data_row}:D{last_data_row}',
                                FormulaRule(formula=[f'D{first_data_row}="OVER LIMIT"'], fill=red_fill))

summary_row = last_data_row + 2
ws4.cell(row=summary_row, column=1, value="Total roads in graph").font = Font(name='Arial', bold=True)
ws4.cell(row=summary_row, column=2, value=f"=COUNTA('Unique Roads'!A2:A{last_row_ws2})").font = Font(name='Arial')
ws4.cell(row=summary_row+1, column=1, value="Roads in poll list").font = Font(name='Arial', bold=True)
ws4.cell(row=summary_row+1, column=2, value=f"=SUM(B{first_data_row}:B{last_data_row})").font = Font(name='Arial')
ws4.cell(row=summary_row+2, column=1, value="Roads excluded from live polling (still routable, static fallback)").font = Font(name='Arial', bold=True)
ws4.cell(row=summary_row+2, column=2, value=f"=B{summary_row}-B{summary_row+1}").font = Font(name='Arial')

for col in range(1, 3):
    ws4.column_dimensions[get_column_letter(col)].width = 42

output_path = os.path.join(DATA_DIR, "chennai_road_network.xlsx")
wb.save(output_path)
print(f"Excel saved as {output_path}")