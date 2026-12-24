# ROUTIQ detailed checkpoints (v2, December 2026)

Each item has an owner, the evidence to bring, and a cut line if time runs short. Item IDs follow the lane documents. Dates assume the schedule in `review_checkpoints.md`.

## Review IV (25 to 29 January 2027)

| # | Item | Owner | Evidence | Cut if behind |
|---|---|---|---|---|
| IV-1 | Collector health and TomTom reconciliation (1.1) | Lane 1 | `check_status` output beside the dashboard figures | Never cut |
| IV-2 | Coverage report on the police polygons (1.2) | Lane 1 | Percentages for roads, POIs and demo points; demo area chosen inside coverage | Never cut |
| IV-3 | Graph, permanent `edge_id`, gazetteer with frozen codes, edge-to-locality (1.2) | Lane 1 | Uniqueness checks; overlap-and-gap report | Skip walk graph and context features |
| IV-4 | Archive audit and backfill coverage (1.4) | Lane 1 | Written verdict per source; articles per source per month | Use one or two sources |
| IV-5 | Extraction, geocoding, dedupe, weighting with tests (1.5, 1.6) | Lane 1 | Tests passing offline | Rules only; no LLM |
| IV-6 | Validation gate (1.7) | Lane 1 and a second labeller | Holdout locked before tuning; accuracy with an interval; failure categories | Report 50 labels; do not tune on them |
| IV-7 | Speed profiles and held-out error (1.3) | Lane 1 | Error against free-flow and class baselines, by source tag | Day/night bins instead of twelve cells |
| IV-8 | Fake-score divergence test (1.10) | Lane 1 | Overlap, detour and exposure for 30 pairs | Report with 10 pairs |
| IV-9 | First published crime run, rollback shown (1.6, 3.6) | Lane 1 and Lane 3 | A known incident on the right streets on a map | Never cut |
| IV-10 | Endpoints, route service, presets, detour cap, steps (3.3 to 3.7) | Lane 3 | Contract tests; three demo routes | Fastest and one preset only |
| IV-11 | Choropleth, textures, route display, incident panel, states (2.2 to 2.11) | Lane 2 | Screens for each state; style test | Drop the animation |
| IV-12 | Evidence pack and honest limits page | Lane 1 | Tables and the list of what is placeholder or imputed | Never cut |

## Review V (8 to 12 March 2027)

| # | Item | Owner | Evidence |
|---|---|---|---|
| V-1 | Daily collector unattended four or more weeks, alerts tested | Lane 1 | Run log, uptime, alert tests |
| V-2 | Larger labelled set and updated accuracy | Lane 1 | Numbers with intervals on the dev and holdout sets |
| V-3 | Sensitivity analysis and ablations | Lane 1 | Rank correlations; zero versus neutral-prior route comparison |
| V-4 | Speed profiles on more data | Lane 1 | Updated held-out error; refreshed `profile_version` diff |
| V-5 | Maintainer agent weekly reports | Lane 1 | Reports and one approved improvement |
| V-6 | Accessibility and error-state polish | Lane 2 | Recorded contrast and keyboard checks |
| V-7 | Backups and restore tested | Lane 3 | One successful restore |
| V-8 | Paper draft and reference list | Lane 1 | Verified references only |

## Review VI (29 March to 2 April 2027)

Demo rehearsal and a recorded fallback; poster; clean-start test on the demo machine; final AWS data pull and backups; report proofread against the evidence pack.

## Report

Chapter outline in `review_checkpoints.md`. Every figure traces to a stored run id, config hash and dataset snapshot.

## Standing rules
Never report a placeholder parameter as validated. Never describe a route as "safer"; say lower exposure to reported incidents. Record decisions in `decisions.md` with dates.
