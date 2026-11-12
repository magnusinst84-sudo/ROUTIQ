import signal
import sys
import time
from datetime import timedelta

import chennai_config as cfg
from collector import IST, connect, last_actual_run, run_collection, to_iso, utc_now

INTERVAL = timedelta(hours=cfg.POLL_INTERVAL_HOURS)
RETRY = timedelta(hours=cfg.RETRY_AFTER_ABORT_HOURS)


def compute_schedule(conn, now):
    """Next due time per group: last actual run + interval. Groups that have
    never run start staggered so they don't all fire at once."""
    due = {}
    for g in range(1, cfg.N_KEYS + 1):
        last = last_actual_run(conn, g)
        if last is None:
            due[g] = now + timedelta(minutes=cfg.STAGGER_MINUTES * (g - 1))
        else:
            due[g] = last + INTERVAL
    return due


def print_plan(due, now):
    for g in sorted(due):
        d = due[g]
        label = 'due now' if d <= now else d.astimezone(IST).strftime('%Y-%m-%d %H:%M IST')
        print(f'  group {g:2d}: {label}', flush=True)


def mark_interrupted(conn, now):
    cutoff = to_iso(now - timedelta(minutes=15))
    conn.execute("UPDATE collection_log SET status='interrupted' "
                 "WHERE status='running' AND run_at < ?", (cutoff,))
    conn.commit()


def main():
    cfg.validate_budget()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    conn = connect()
    now = utc_now()
    mark_interrupted(conn, now)
    due = compute_schedule(conn, now)
    conn.close()

    print(f'Scheduler started: {cfg.N_KEYS} groups, {cfg.POLL_INTERVAL_HOURS}h interval '
          f'(elapsed-time), projected {cfg.PROJECTED_REQUESTS_PER_KEY_MONTH} '
          f'requests/key/31d of {cfg.TOMTOM_MONTHLY_LIMIT}.', flush=True)
    print_plan(due, now)
    if '--plan' in sys.argv:
        return

    while True:
        now = utc_now()
        ready = sorted((d, g) for g, d in due.items() if d <= now)
        if not ready:
            time.sleep(30)
            continue
        g = ready[0][1]
        try:
            res = run_collection(g)
        except Exception as e:
            print(f'group {g} crashed: {type(e).__name__}: {e}', flush=True)
            res = {'status': 'error', 'started_at': now, 'requests_made': 0,
                   'succeeded': 0, 'failed': 0}
        print(f"{utc_now().astimezone(IST):%Y-%m-%d %H:%M IST} group {g}: "
              f"{res['succeeded']} OK, {res['failed']} failed, status={res['status']}, "
              f"requests={res['requests_made']}", flush=True)
        if res['status'] in ('ok', 'partial'):
            due[g] = res['started_at'] + INTERVAL
        else:
            due[g] = utc_now() + RETRY


if __name__ == '__main__':
    main()
