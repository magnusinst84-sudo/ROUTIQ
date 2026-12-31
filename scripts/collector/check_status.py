from datetime import timedelta

import chennai_config as cfg
from collector import IST, connect, last_actual_run, rolling_requests_used, utc_now
from scheduler import INTERVAL, compute_schedule

conn = connect()
now = utc_now()
usable = cfg.TOMTOM_MONTHLY_LIMIT - cfg.QUOTA_SAFETY_BUFFER
due = compute_schedule(conn, now)

print(f'{now.astimezone(IST):%Y-%m-%d %H:%M IST}  |  interval {cfg.POLL_INTERVAL_HOURS}h  |  '
      f'quota {cfg.TOMTOM_MONTHLY_LIMIT}/key/month (guard at {usable})\n')
print(f'{"grp":>3} {"roads":>5} {"last run (IST)":>15} {"last status":>22} '
      f'{"used 31d":>8} {"headroom":>8} {"obs":>6} {"next due (IST)":>15}')
warn = []
for g in range(1, cfg.N_KEYS + 1):
    roads = conn.execute('SELECT COUNT(*) FROM road_list WHERE api_key_group=?', (g,)).fetchone()[0]
    last = last_actual_run(conn, g)
    status = conn.execute('SELECT status FROM collection_log WHERE api_key_group=? '
                          'ORDER BY log_id DESC LIMIT 1', (g,)).fetchone()
    used = rolling_requests_used(conn, g, now)
    obs = conn.execute('SELECT COUNT(*) FROM traffic_observations WHERE api_key_used=?', (g,)).fetchone()[0]
    nxt = 'due now' if due[g] <= now else due[g].astimezone(IST).strftime('%m-%d %H:%M')
    last_s = last.astimezone(IST).strftime('%m-%d %H:%M') if last else '-'
    print(f'{g:>3} {roads:>5} {last_s:>15} {(status[0] if status else "-"):>22} '
          f'{used:>8} {cfg.TOMTOM_MONTHLY_LIMIT - used:>8} {obs:>6} {nxt:>15}')
    if used > 0.9 * cfg.TOMTOM_MONTHLY_LIMIT:
        warn.append(f'group {g} is above 90% of the monthly quota')
    if last and now - last > 2 * INTERVAL:
        warn.append(f'group {g} has not run for {(now - last).total_seconds() / 3600:.1f}h')

hours = {r[0] for r in conn.execute('SELECT DISTINCT hour_of_day FROM traffic_observations')}
buckets = dict(conn.execute('SELECT time_bucket, COUNT(*) FROM traffic_observations GROUP BY time_bucket').fetchall())
print(f'\nIST hours covered so far: {len(hours)}/24   buckets: {buckets}')
day_ago = (now - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%S+00:00')
recent = dict(conn.execute('SELECT status, COUNT(*) FROM collection_log WHERE run_at >= ? '
                           'GROUP BY status', (day_ago,)).fetchall())
print('Runs in last 24h by status:', recent or 'none')
for w in warn:
    print('WARNING:', w)
conn.close()
