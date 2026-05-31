#graph_importer.py 
import osmnx as ox, sqlite3
DB='routiq_traffic.db'
BBOX=(72.9380 , 19.1600,73.0550,19.2500)  # west,south,east,north
SPEED_MAP={'motorway':80,'trunk':60 , 'primary':40 , 'secondary':30,'tertiary':20 , 'residential':15,'unclassified':20}
ox.settings.use_cache=True
G =ox.graph_from_bbox(bbox=BBOX,network_type='drive')
print(f'Graph: {len(G.nodes)} nodes,{len(G.edges)} edges ')
conn=sqlite3.connect(DB)
c=conn.cursor()

#Build node coord lookup
node_coords ={}
for nid,data in G.nodes(data=True):
    lat,lng = round(data['y'],6),round(data['x'],6)
    node_coords[nid]=(lat,lng)
    c.execute('INSERT OR IGNORE INTO nodes(node_id,lat,lng) VALUES(?,?,?)' , (nid,lat,lng))

#Collect all edges , assign key groups 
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


# Assign key groups : split by index 
group_size = len(all_edges) // 6
for i, (u, v, name, length, hw, spd, qlat, qlng) in enumerate(all_edges):
    group = min((i // group_size) + 1, 6)  # groups 1-6
    c.execute('''
        INSERT OR IGNORE INTO edges
        (u, v, road_name, length_m, road_type, speed_limit_kmh,
         tomtom_query_lat, tomtom_query_lng, api_key_group)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (u, v, name, length, hw, spd, qlat, qlng, group))

conn.commit()
conn.close()
print(f'Imported {len(all_edges)} edges into DB ')
print('Verify: open DB and check edges table has ~15,054 rows')