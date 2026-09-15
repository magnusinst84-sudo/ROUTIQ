# chennai_config.py — shared constants only. No logic, no DB access.

# Confirmed bbox — city is Chennai. (west, south, east, north)
BBOX = (80.05, 12.83, 80.32, 13.24)

# TomTom free-tier budget
TOMTOM_DAILY_LIMIT = 2500       # requests/day/key
HOURS_PER_DAY = 24              # polling frequency

# UPDATED: 6 -> 10 keys. Real Chennai road count came back at 8,233 named
# roads — 13x Thane's 480, and 13x the old 625-road ceiling. Even at 10
# keys the ceiling (1,041) only covers ~12.6% of the city. Going further
# than 10 keys (e.g. toward the ~80 keys full hourly coverage would need)
# isn't just impractical — creating dozens of free-tier accounts to route
# around a per-account rate limit is very likely a TomTom ToS violation,
# not a scaling strategy. 10 is the agreed ceiling; the gap is covered by
# the priority-cap + static-fallback design below, not more keys.
N_KEYS = 10
MAX_ROADS_BEFORE_BUDGET_BREACH = int((TOMTOM_DAILY_LIMIT / HOURS_PER_DAY) * N_KEYS)  # 1041

# Poll-list selection (full routing network kept regardless — this only
# controls which roads get a LIVE TomTom reading vs. a static fallback)
MAX_POLL_ROADS = 1000  # safe margin under the 1041 hard ceiling at 10 keys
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