#scheduler.py - automates the run of keys 
import subprocess ,time,schedule
from datetime import datetime

def run_group(group_num):
    print(f'--- Group{group_num} : {datetime.now().strftime("%Y-%m-%d %H:%M")}---')
    subprocess.run(['python','scripts\\collector.py',str(group_num)])
    print(f'Group {group_num} complete')

    #stagger 
schedule.every().hour.at(':00').do(run_group,1)
schedule.every().hour.at(':05').do(run_group,2)
schedule.every().hour.at(':10').do(run_group,3)
schedule.every().hour.at(':15').do(run_group,4)
schedule.every().hour.at(':20').do(run_group,5)
schedule.every().hour.at(':25').do(run_group,6)

print('Scheduler started. Groups fire at :00, :05 , :10, :15 , :20 , :25 each hour.')

while True:
    schedule.run_pending()
    time.sleep(30)
