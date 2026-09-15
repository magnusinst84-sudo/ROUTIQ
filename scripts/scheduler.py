#scheduler.py - automates the run of keys
import subprocess ,time,schedule
from datetime import datetime
from chennai_config import N_KEYS

def run_group(group_num):
    print(f'--- Group{group_num} : {datetime.now().strftime("%Y-%m-%d %H:%M")}---')
    subprocess.run(['python','scripts\\collector.py',str(group_num)])
    print(f'Group {group_num} complete')

# Stagger N_KEYS groups evenly across the hour so they don't all fire at
# once. If N_KEYS doesn't divide 60 evenly, the last gap is slightly
# uneven — fine, this only needs to keep groups from colliding, not hit
# exact intervals.
stagger_minutes = 60 // N_KEYS
for group_num in range(1, N_KEYS + 1):
    minute_mark = (group_num - 1) * stagger_minutes
    schedule.every().hour.at(f':{minute_mark:02d}').do(run_group, group_num)

print(f'Scheduler started. {N_KEYS} groups fire every {stagger_minutes} minutes, starting at :00.')

while True:
    schedule.run_pending()
    time.sleep(30)