#collector.py- calls hourly with key group as argument

import requests,sqlite3,json,time,sys
from datetime import datetime
from dotenv import load_dotenv
import os
from chennai_config import N_KEYS

load_dotenv()

# Needs TOMTOM_KEY_1 through TOMTOM_KEY_{N_KEYS} in .env — a missing key
# for a group prints "No key for group X" and collects nothing for it.
KEYS = {i: os.getenv(f'TOMTOM_KEY_{i}') for i in range(1, N_KEYS + 1)}

PEAK_HOURS = {7,8,9,17,18,19,20,21}
DB = 'routiq_chennai.db'
BASE_URL= 'https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json'


def query_tomtom(lat,lng,api_key):
    params={'point':f'{lat},{lng}','key':api_key}
    try:
        r=requests.get(BASE_URL,params=params,timeout=10)
        if r.status_code==200:
            return r.json().get('flowSegmentData',{})
        return None
    except Exception as e:
        return None
    
def run_collection(group_num):
    api_key=KEYS.get(group_num)
    if not api_key:
        print(f'No key for group {group_num}')
        return 
    conn=sqlite3.connect(DB)
    c=conn.cursor()
     # Query from road_list — however many roads build_road_list.py assigned to this group
    c.execute('''SELECT id, road_name, lat, lng
                 FROM road_list
                 WHERE api_key_group=?''',
              (group_num,))
    roads = c.fetchall()

    now=datetime.now()
    hour=now.hour
    dow=now.weekday()
    is_peak=1 if hour in PEAK_HOURS else 0 
    succeeded = 0 
    failed = 0 
    errors = []

    for (road_id, road_name, qlat, qlng) in roads:
        data = query_tomtom(qlat, qlng, api_key)
        time.sleep(0.5)

        if data:
            obs_spd  = data.get('currentSpeed', 0)
            ff_spd   = data.get('freeFlowSpeed', 1)
            obs_tt   = data.get('currentTravelTime', 0)
            conf     = data.get('confidence', 'unknown')
            slowdown = round(obs_spd / ff_spd, 4) if ff_spd > 0 else 1.0

            c.execute('''INSERT INTO traffic_observations
                    (edge_id, u, v, observed_speed_kmh, free_flow_speed_kmh,
                     slowdown_factor, travel_time_secs, confidence,
                     hour_of_day, day_of_week, is_peak_hour, api_key_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (road_id, 0, 0, obs_spd, ff_spd, slowdown, obs_tt,
                     conf, hour, dow, is_peak, group_num))
            succeeded += 1
        else:
            failed += 1
            errors.append({'road_id': road_id, 'road_name': road_name})

    
    #LOG this run 
    c.execute('''INSERT INTO collection_log
              (api_key_group,roads_attempted,roads_succeeded,
              roads_failed,requests_used_today,error_details)
              VALUES(?,?,?,?,?,?)''',
              (group_num,len(roads),succeeded,failed,
               succeeded,json.dumps(errors)))
    
    conn.commit()
    conn.close()
    print(f'Group {group_num}:{succeeded} OK,{failed} failed')

if __name__=='__main__':
    group=int(sys.argv[1]) if len(sys.argv)>1 else 1  
    run_collection(group)