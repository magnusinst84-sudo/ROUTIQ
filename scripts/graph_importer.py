import osmnx as ox, sqlite3
from chennai_config import BBOX, N_KEYS
DB='routiq_chennai.db'

# Full drivable network — no road-class filtering. ROUTIQ routes real
# origin-to-destination trips on ordinary streets, not just between
# highways, so residential/tertiary roads stay in the graph.
SPEED_MAP={'motorway':80,'trunk':60 , 'primary':40 , 'secondary':30,'tertiary':20 , 'residential':15,'unclassified':20}
ox.settings.use_cache=True

# NOTE: check `import osmnx; print(osmnx.__version__)` before running.
# osmnx 2.x takes bbox=(west,south,east,north) as below; 1.x needs
# separate north=/south=/east=/west= kwargs and throws a TypeError
# immediately on bbox= — loud failure, not a silently wrong-area graph.
G = ox.graph_from_bbox(bbox=BBOX, network_type='drive')
print(f'Graph: {len(G.nodes)} nodes,{len(G.edges)} edges ')
conn=sqlite3.connect(DB)
c=conn.cursor()

node_coords ={}
for nid,data in G.nodes(data=True):
    lat,lng = round(data['y'],6),round(data['x'],6)
    node_coords[nid]=(lat,lng)
    c.execute('INSERT OR IGNORE INTO nodes(node_id,lat,lng) VALUES(?,?,?)' , (nid,lat,lng))

all_edges=[]
for u,v ,data in G.edges(data=True):
    name=data.get('name','Unnamed')
    if isinstance(name,list):
        name=', ' .join(name)
    length=round(data.get('length',0),2)
    hw=data.get('highway','unclassified')
    if isinstance(hw,list):
        hw=hw[0]
    spd=data.get('maxspeed',SPEED_MAP.get(hw,20))
    try:
        spd=float(str(spd).split()[0])
    except:
        spd=SPEED_MAP.get(hw,20)
    qlat,qlng = node_coords.get(u,(0,0))
    all_edges.append((u,v,name,length,hw,spd,qlat,qlng))


# NOTE: this per-edge api_key_group assignment is vestigial — collector.py
# never reads edges.api_key_group. The real poll-list assignment happens
# in build_road_list.py, which dedupes by road NAME (not raw edge order),
# caps at a budget-derived limit, and prioritizes by road class. This
# loop just keeps the column populated with something sane; it has no
# effect on what actually gets polled.
group_size = max(len(all_edges) // N_KEYS, 1)
for i, (u, v, name, length, hw, spd, qlat, qlng) in enumerate(all_edges):
    group = min((i // group_size) + 1, N_KEYS)
    c.execute('''
        INSERT OR IGNORE INTO edges
        (u, v, road_name, length_m, road_type, speed_limit_kmh,
         tomtom_query_lat, tomtom_query_lng, api_key_group)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (u, v, name, length, hw, spd, qlat, qlng, group))

conn.commit()
conn.close()
print(f'Imported {len(all_edges)} edges into DB ')
print('Verify: open DB and check edges table row count against the printed edge count above')