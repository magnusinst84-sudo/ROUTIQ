# chennai_config.py — shared constants only. No DB access, no side effects.
import os
from math import ceil

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv('ROUTIQ_DB', os.path.join(HERE, 'routiq_chennai.db'))

# Bounding box, (west, south, east, north)
BBOX = (80.05, 12.83, 80.32, 13.24)

# TomTom Traffic Flow API quota: 20,000 requests per key per month.
# Confirmed on the account dashboard for all 10 keys.
# Do not scale past 10 keys: opening more free accounts to get around a
# per-account cap is a likely TomTom ToS violation.
TOMTOM_MONTHLY_LIMIT = 20000
DAYS_PER_MONTH_MAX = 31
N_KEYS = 10
MAX_POLL_ROADS = 1000

# Polling interval per key group. 3.8h is the tightest interval that stays
# under the monthly cap in a 31-day month: 31 * 100 * 24 / 3.8 = 19,579.
# It does not divide 24 evenly, so an elapsed-time schedule (next run =
# last run + interval) drifts through every hour of the day over time.
POLL_INTERVAL_HOURS = 3.8
STAGGER_MINUTES = 6            # initial offset between key groups

# Runtime quota guard (counts every HTTP request attempted, rolling window)
QUOTA_WINDOW_DAYS = 31
QUOTA_SAFETY_BUFFER = 100
MIN_SPACING_FRACTION = 0.5     # manual runs closer than this fraction of the interval are skipped
RETRY_AFTER_ABORT_HOURS = 1.0

# Request pacing / failure handling
REQUEST_DELAY_SEC = float(os.getenv('ROUTIQ_REQUEST_DELAY', '0.5'))
REQUEST_TIMEOUT_SEC = 10
MAX_CONSECUTIVE_TRANSIENT_FAILURES = 10
TOMTOM_BASE_URL = os.getenv(
    'TOMTOM_BASE_URL',
    'https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json')

# Time features are always computed in Chennai time, never server-local time.
TIMEZONE_NAME = 'Asia/Kolkata'
PEAK_HOURS = {7, 8, 9, 17, 18, 19, 20, 21}
TIME_BUCKET_SCHEME = 'day_night'
NIGHT_START_HOUR = 19
NIGHT_END_HOUR = 6

# Poll-list selection (full routing graph is kept regardless; this only
# decides which roads get a live reading)
ROAD_TYPE_PRIORITY = {
    'motorway': 1, 'motorway_link': 1,
    'trunk': 2, 'trunk_link': 2,
    'primary': 3, 'primary_link': 3,
    'secondary': 4, 'secondary_link': 4,
    'tertiary': 5, 'tertiary_link': 5,
    'unclassified': 6,
    'residential': 7,
    'living_street': 8,
}

ROADS_PER_KEY = ceil(MAX_POLL_ROADS / N_KEYS)
PROJECTED_REQUESTS_PER_KEY_MONTH = ceil(
    ROADS_PER_KEY * (24 / POLL_INTERVAL_HOURS) * DAYS_PER_MONTH_MAX)


def validate_budget():
    limit = TOMTOM_MONTHLY_LIMIT - QUOTA_SAFETY_BUFFER
    if PROJECTED_REQUESTS_PER_KEY_MONTH > limit:
        raise SystemExit(
            f'Config exceeds quota: {PROJECTED_REQUESTS_PER_KEY_MONTH} projected '
            f'requests/key/month vs usable limit {limit}. Raise POLL_INTERVAL_HOURS '
            f'or lower MAX_POLL_ROADS.')
