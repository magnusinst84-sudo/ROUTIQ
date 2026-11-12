import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

import chennai_config as cfg

load_dotenv(os.path.join(cfg.HERE, '.env'))

IST = ZoneInfo(cfg.TIMEZONE_NAME)
ISO_UTC = '%Y-%m-%dT%H:%M:%S+00:00'


def get_key(group):
    return os.getenv(f'TOMTOM_KEY_{group}')


def utc_now():
    return datetime.now(timezone.utc)


def to_iso(dt):
    return dt.astimezone(timezone.utc).strftime(ISO_UTC)


def from_iso(s):
    return datetime.strptime(s, ISO_UTC).replace(tzinfo=timezone.utc)


def time_bucket(hour):
    return 'night' if (hour >= cfg.NIGHT_START_HOUR or hour < cfg.NIGHT_END_HOUR) else 'day'


def connect():
    conn = sqlite3.connect(cfg.DB_PATH, timeout=30)
    conn.execute('PRAGMA journal_mode=WAL')
    return conn


def rolling_requests_used(conn, group, now):
    cutoff = to_iso(now - timedelta(days=cfg.QUOTA_WINDOW_DAYS))
    row = conn.execute(
        'SELECT COALESCE(SUM(requests_made), 0) FROM collection_log '
        'WHERE api_key_group = ? AND run_at >= ?', (group, cutoff)).fetchone()
    return row[0]


def last_actual_run(conn, group):
    row = conn.execute(
        'SELECT MAX(run_at) FROM collection_log WHERE api_key_group = ? AND requests_made > 0',
        (group,)).fetchone()
    return from_iso(row[0]) if row and row[0] else None


def query_tomtom(lat, lng, api_key):
    try:
        r = requests.get(cfg.TOMTOM_BASE_URL, params={'point': f'{lat},{lng}', 'key': api_key},
                         timeout=cfg.REQUEST_TIMEOUT_SEC)
    except requests.RequestException as e:
        return None, 'network', type(e).__name__
    if r.status_code == 200:
        try:
            data = r.json().get('flowSegmentData')
        except ValueError:
            return None, 'bad_response', 'invalid JSON'
        if not data:
            return None, 'no_data', 'empty flowSegmentData'
        return data, 'ok', ''
    if r.status_code == 429:
        return None, 'rate_limited', 'HTTP 429'
    if r.status_code in (401, 403):
        return None, 'auth_or_quota', f'HTTP {r.status_code}'
    if r.status_code in (400, 404):
        return None, 'no_data', f'HTTP {r.status_code}'
    if r.status_code >= 500:
        return None, 'server_error', f'HTTP {r.status_code}'
    return None, 'bad_response', f'HTTP {r.status_code}'


def _log_skip(conn, group, started, status, detail):
    conn.execute(
        'INSERT INTO collection_log (run_at, finished_at, api_key_group, status, error_details) '
        'VALUES (?, ?, ?, ?, ?)', (to_iso(started), to_iso(utc_now()), group, status, detail))
    conn.commit()
    return {'group': group, 'status': status, 'requests_made': 0, 'succeeded': 0,
            'failed': 0, 'started_at': started, 'detail': detail}


def run_collection(group, force=False):
    started = utc_now()
    conn = connect()
    try:
        api_key = get_key(group)
        if not api_key:
            return _log_skip(conn, group, started, 'skipped_no_key', f'TOMTOM_KEY_{group} not set')

        roads = conn.execute(
            'SELECT id, road_name, lat, lng FROM road_list WHERE api_key_group = ? ORDER BY id',
            (group,)).fetchall()
        if not roads:
            return _log_skip(conn, group, started, 'skipped_no_roads', 'no roads in this group')

        used = rolling_requests_used(conn, group, started)
        usable = cfg.TOMTOM_MONTHLY_LIMIT - cfg.QUOTA_SAFETY_BUFFER
        if used + len(roads) > usable:
            return _log_skip(conn, group, started, 'skipped_quota',
                             f'{used} used in last {cfg.QUOTA_WINDOW_DAYS}d + {len(roads)} planned > {usable}')

        if not force:
            last = last_actual_run(conn, group)
            min_gap = timedelta(hours=cfg.POLL_INTERVAL_HOURS * cfg.MIN_SPACING_FRACTION)
            if last and started - last < min_gap:
                return _log_skip(conn, group, started, 'skipped_spacing',
                                 f'last run {to_iso(last)}; use --force to override')

        ist = started.astimezone(IST)
        hour, dow = ist.hour, ist.weekday()
        peak = 1 if hour in cfg.PEAK_HOURS else 0
        bucket = time_bucket(hour)

        cur = conn.execute(
            'INSERT INTO collection_log (run_at, api_key_group, status, roads_attempted) '
            "VALUES (?, ?, 'running', ?)", (to_iso(started), group, len(roads)))
        run_id = cur.lastrowid
        conn.commit()

        succeeded = failed = requests_made = consecutive_transient = 0
        errors = []
        final_status = None

        def checkpoint():
            conn.execute(
                'UPDATE collection_log SET requests_made=?, roads_succeeded=?, roads_failed=? '
                'WHERE log_id=?', (requests_made, succeeded, failed, run_id))
            conn.commit()

        for road_id, road_name, lat, lng in roads:
            data, outcome, detail = query_tomtom(lat, lng, api_key)
            requests_made += 1
            time.sleep(cfg.REQUEST_DELAY_SEC)

            if outcome == 'ok':
                consecutive_transient = 0
                obs_spd = data.get('currentSpeed', 0)
                ff_spd = data.get('freeFlowSpeed', 1)
                slowdown = round(obs_spd / ff_spd, 4) if ff_spd and ff_spd > 0 else 1.0
                conn.execute(
                    'INSERT OR IGNORE INTO traffic_observations '
                    '(edge_id, run_id, observed_speed_kmh, free_flow_speed_kmh, slowdown_factor, '
                    'travel_time_secs, confidence, hour_of_day, day_of_week, is_peak_hour, '
                    'time_bucket, api_key_used, collected_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (road_id, run_id, obs_spd, ff_spd, slowdown, data.get('currentTravelTime', 0),
                     data.get('confidence', 'unknown'), hour, dow, peak, bucket, group,
                     to_iso(utc_now())))
                succeeded += 1
            else:
                failed += 1
                errors.append({'road_id': road_id, 'road_name': road_name,
                               'outcome': outcome, 'detail': detail})
                if outcome == 'rate_limited':
                    final_status = 'aborted_rate_limit'
                elif outcome == 'auth_or_quota':
                    final_status = 'aborted_auth_or_quota'
                elif outcome in ('network', 'server_error', 'bad_response'):
                    consecutive_transient += 1
                    if consecutive_transient >= cfg.MAX_CONSECUTIVE_TRANSIENT_FAILURES:
                        final_status = 'aborted_network'
                else:
                    consecutive_transient = 0

            if requests_made % 10 == 0:
                checkpoint()
            if final_status:
                break

        if not final_status:
            final_status = 'ok' if failed == 0 else 'partial'
        checkpoint()
        conn.execute('UPDATE collection_log SET status=?, finished_at=?, error_details=? WHERE log_id=?',
                     (final_status, to_iso(utc_now()), json.dumps(errors[:50]), run_id))
        conn.commit()
        return {'group': group, 'status': final_status, 'requests_made': requests_made,
                'succeeded': succeeded, 'failed': failed, 'started_at': started, 'run_id': run_id}
    finally:
        conn.close()


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    group = int(args[0]) if args else 1
    res = run_collection(group, force='--force' in sys.argv)
    print(f"Group {group}: {res['succeeded']} OK, {res['failed']} failed "
          f"(status={res['status']}, requests this run={res['requests_made']})")
    if res.get('detail'):
        print(res['detail'])
