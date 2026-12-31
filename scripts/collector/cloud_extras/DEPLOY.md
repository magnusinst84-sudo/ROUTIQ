# ROUTIQ traffic collector: cloud deployment

This bundle runs only the collection side: 1,000 Chennai roads across 10 TomTom keys,
polled every 3.8 hours per key group. It does not need OSMnx, the road graph, or the
350k-row edges table, so it fits on a small VM.

## What the collector guarantees
- Quota: 20,000 requests per key per month. 100 roads per key at a 3.8h interval projects
  to 19,579 requests in a 31-day month.
- Every HTTP request attempted is logged. Before each run the collector sums the last 31 days
  for that key and skips the run if it would pass 19,900. Rolling 31 days is an upper bound
  for any monthly reset alignment.
- A 429 or 403 stops the run immediately. Ten consecutive 5xx or network errors also stop it.
  A per-road 400/404 is recorded as a failure and the run continues.
- Scheduling is elapsed-time: next run = last actual run + 3.8h, read from the database, so
  restarts and downtime do not reset or double-poll anything.
- hour_of_day, day_of_week and time_bucket are computed in Asia/Kolkata, not VM time.
  Night is 19:00 to 06:00 IST.

## Files
chennai_config.py, db_setup.py, seed_road_list.py, collector.py, scheduler.py, check_status.py,
road_list.csv, requirements.txt, .env.example, routiq-scheduler.service

## Setup (Ubuntu VM)
```
sudo apt update && sudo apt install -y python3-venv sqlite3
mkdir -p ~/routiq && cd ~/routiq
# copy the bundle contents here (scp -r cloud_bundle/. ubuntu@<ip>:~/routiq/)
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env && nano .env        # real keys; no quotes, no spaces around =
chmod 600 .env
./venv/bin/python db_setup.py
./venv/bin/python seed_road_list.py road_list.csv
./venv/bin/python scheduler.py --plan    # prints the stagger, starts nothing
```
Never commit `.env`. If python-dotenv prints "could not parse statement", fix that line in
`.env` before continuing, otherwise some keys will silently load as empty.

## Test every key once, then start
Each of these is real collection (100 requests), so nothing is wasted; the scheduler picks up
from these timestamps and will not poll those groups again for 3.8h.
```
for g in 1 2 3 4 5 6 7 8 9 10; do ./venv/bin/python collector.py $g; done
```
Every line should read `100 OK, 0 failed (status=ok ...)`. Do not run extra tests beyond
this: manual runs spend real quota.
```
sudo cp routiq-scheduler.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now routiq-scheduler
journalctl -u routiq-scheduler -f
./venv/bin/python check_status.py
```

## Reconcile with TomTom after 24 hours (do not skip)
The 20,000/month figure was confirmed on the dashboard, but how TomTom counts a request is
not. After 24h compare each key's dashboard usage with the "used 31d" column in
`check_status.py`. If the dashboard is higher (for example it counts each call as more than
one request), raise `POLL_INTERVAL_HOURS` in `chennai_config.py` by the same ratio and restart
the service. The guard only knows what the collector counted.

## Operations
- Backup (the DB runs in WAL mode, so use .backup, not cp):
  `sqlite3 ~/routiq/routiq_chennai.db ".backup ~/routiq/backup.db"`
  then pull it: `scp ubuntu@<ip>:~/routiq/backup.db .` Do this at least weekly.
- Status: `check_status.py` shows per-group usage, headroom, last run, next due and IST hour
  coverage. It warns above 90% of quota or if a group is overdue by more than 2 intervals.
- Changing `N_KEYS`, `MAX_POLL_ROADS` or `POLL_INTERVAL_HOURS` requires a restart. Changing the
  roads requires a new road_list.csv and a fresh database (observations reference road ids).
- Old-schema databases are refused by db_setup.py on purpose. Do not copy the earlier local
  routiq_chennai.db to the VM.

## Known risks
- Free cloud tiers can reclaim instances that look idle. This workload is very light, so check
  the provider's current idle policy and keep weekly backups regardless.
- Burst limits per key are unverified; requests are paced at 0.5s.
- If a key is revoked or exhausted early, that group logs `aborted_auth_or_quota` or
  `aborted_rate_limit` and retries hourly; the other nine groups keep running.
