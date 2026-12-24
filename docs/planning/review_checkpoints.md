# ROUTIQ review checkpoints (v2, December 2026)

Updated to the current plan. The review schedule is unchanged; deliverables and evidence are rewritten against the Master Build Order. Detailed checklists are in `detailed_checkpoints.md`.

| Review | Dates | Marks | Panel | Expected completion |
|---|---|---|---|---|
| I | Done | 5 | | |
| II | 21 to 25 Sep 2026 (past) | 20 | School panel | about 20% |
| III | 12 to 16 Oct 2026 (past) | 10 | Guide | about 30% |
| IV | 25 to 29 Jan 2027 | 15 | Guide | about 50% |
| V | 8 to 12 Mar 2027 | 25 | School panel | about 80% |
| VI (open house) | 29 Mar to 2 Apr 2027 | 15 | Open house | Final demo |
| Report | 2 Apr 2027 | 10 | Guide | Final |

Outcomes and feedback for Reviews II and III are not recorded in this document. Add them when known.

## Review IV: core functionality integrated

**What to show:** an end-to-end route in Chennai using real traffic profiles and real crime scores, inside the covered area, with the evidence behind them.

| Lane | Deliverable |
|---|---|
| Lane 1 | Map foundation (graph, `edge_id`, frozen gazetteer); coverage report; backfill coverage report; validation gate result with an interval; first published crime run; speed profiles with held-out error against baselines; fake-score divergence result |
| Lane 2 | Gazetteer choropleth with the three textures; presets; route display and comparison; incident panel; states, legend, disclaimer |
| Lane 3 | Database loaded; endpoints live; `/route` with presets and detour cap; publish and rollback demonstrated |
| Evidence pack | Tables listed in `planning/ROUTIQ_Master_Build_Order.md` section 9, with limits stated plainly |

**Honest fallbacks:** if the gate fails, show the measured accuracy and the rework plan, not hidden numbers; if two years of articles yield few events, show neighbourhood-level scores and say street-level is unsupported; if fastest and safest routes barely differ, show that result and the edge-level spread.

## Review V: near-complete system and evaluation (panel)

- Daily collector running unattended for several weeks; traffic profiles on more than three months of data.
- Evaluation chapter: extraction and geocoding accuracy on a larger labelled set; speed-profile error by source tag; route trade-offs (detour against exposure reduction) across presets; sensitivity analysis; the zero versus neutral-prior ablation; coverage and tier distribution.
- Maintainer agent v0 reporting weekly, with one approved improvement and before and after metrics.
- Optional: a small usability session (needs consent and a plan agreed with the guide).
- Paper draft with the verified literature, the claims limited to what the evidence supports.

## Review VI (open house)

- Stable demo from a clean start on the laptop (and a recorded fallback), three prepared queries, a poster showing the pipeline, the evidence and the limits.
- Final data pull from AWS completed, with backups, before the free plan closes (about 9 May 2027).

## Report (2 April 2027)

Problem and scope; related work (verified items only); data (sources, terms, coverage); methods (extraction, geocoding, weighting, speed profiles, routing); evaluation with intervals; limitations (reporting bias, no ground truth, placeholder parameters, coverage gaps); ethics and framing; future work (official statistics if station-level data is obtained, accident scores, walking graph).

## Risks across checkpoints
Archive yield; police polygons missing the demo area; label time and a low gate score; teammates' availability; TomTom counting mismatch; locality-level scores not changing routes; placeholder parameters mistaken for validated ones.
