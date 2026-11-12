import sqlite3
conn = sqlite3.connect(__import__('chennai_config').DB_PATH)
c = conn.cursor()
c.execute('''SELECT DISTINCT road_name, road_type, tomtom_query_lat, tomtom_query_lng 
             FROM edges 
             WHERE road_type IN ('residential', 'living_street', 'unclassified')
             AND road_name != 'Unnamed'
             LIMIT 20''')
for row in c.fetchall():
    print(row)
conn.close()