#scheduler.py - automates the run of keys
import subprocess ,time,schedule,sys,os
from datetime import datetime
from chennai_config import N_KEYS

# Cross-platform: os.path.join builds the right separator for whatever OS
# this runs on (was hardcoded 'scripts\\collector.py' — Windows-only,
# would silently fail to find the file on a Linux VM). sys.executable
# uses whichever Python interpreter is currently running this script,
# instead of assuming a bare 'python' command exists on PATH (Linux
# often only has 'python3').
COLLECTOR_PATH = os.path.join('scripts', 'collector.py')

def run_group(group_num):
    print(f'--- Group{group_num} : {datetime.now().strftime("%Y-%m-%d %H:%M")}---')
    subprocess.run([sys.executable, COLLECTOR_PATH, str(group_num)])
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