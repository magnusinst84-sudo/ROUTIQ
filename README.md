# ROUTIQ
### Route Optimization and Urban Transit Intelligence Quotient

> Active Build — Being built incrementally during a self-directed engineering break (May-July 2026). This README reflects what is actually being built right now — not a future vision document.

ROUTIQ is an intelligent route scoring engine for Thane, Maharashtra. Given a start and end point, it scores candidate routes across walking, auto-rickshaw, and bus transport modes using a trained XGBoost model. The ML layer is the product — not a wrapper around someone else's API.

---

## What This Does

- Generates candidate routes across Thane's real road network (480 named roads, 7,310 nodes, 16,469 edges from OpenStreetMap)
- Scores each route 0-100 using an XGBoost model trained on features like mode switches, distance ratio, time of day, and congestion
- Displays top routes with scores and feature breakdown via a Streamlit interface
- Passively collects real Thane traffic data in the background via TomTom Traffic Flow API for future model retraining and RL agent training

---

## Architecture
```
OSM Data (OSMnx)
      |
SQLite Database (nodes, edges, road_list, traffic_observations, query_logs, collection_log)
      |
Synthetic Route Dataset (generated from real graph)
      |
XGBoost Route Scorer (trained, evaluated, explained)
      |
Streamlit UI (select nodes, scores appear)
```
---

## Build Status

| Component | Status |
|---|---|
| Thane road graph (OSMnx) | Complete — 480 roads, 7,310 nodes, 16,469 edges |
| SQLite database schema | Complete — 6 tables |
| Graph importer | Complete — 7,310 nodes, 16,469 edges imported |
| Road list builder | Complete — 480 roads assigned to 6 API key groups |
| TomTom traffic pipeline | Complete — collecting 11,520 observations/day |
| Synthetic route dataset | Planned — Week 2 |
| Feature engineering | Planned — Week 2-3 |
| XGBoost route scorer | Planned — Week 3-4 |
| Streamlit UI | Planned — Week 4-5 |
| Model explainability (SHAP) | Planned — Week 5 |
| Interview documentation | Planned — Week 5-6 |
| RL routing agent | Phase 2 — post-semester |

---

## Tech Stack

| Layer | Tools |
|---|---|
| Road Network | OSMnx, OpenStreetMap |
| Data Storage | SQLite |
| ML / Scoring | XGBoost, scikit-learn, pandas, numpy |
| Explainability | SHAP |
| UI | Streamlit |
| Traffic Collection | TomTom Traffic Flow API |
| Visualisation | Matplotlib, Seaborn |

---

## Dataset

The route scoring model is trained on a synthetic dataset generated from Thane's real road graph:

| Feature | Description |
|---|---|
| `distance_m` | Total route distance in metres |
| `num_mode_switches` | Number of transport mode changes |
| `bus_ratio` | Fraction of route on bus segments |
| `auto_ratio` | Fraction of route on auto segments |
| `walk_ratio` | Fraction of route on walk segments |
| `hour_of_day` | Hour of query (0-23) |
| `day_of_week` | Day of query (0=Mon, 6=Sun) |
| `is_peak_hour` | 1 if hour in [7,8,9,17,18,19,20,21] |
| `road_type_encoded` | Primary / secondary / residential |
| `score` | Rule-based label (0-100) — training target |

---

## Traffic Data Collection Pipeline

Real Thane traffic data is being collected passively via TomTom Traffic Flow API:

- 480 roads split across 6 API keys (80 roads per key)
- Hourly collection — 24 readings per road per day
- ~4.2 million rows/year of observed speed, travel time, and congestion data
- Stored in SQLite `traffic_observations` table
- Pipeline operational as of 31 May 2026
- Groups fire at :00, :05, :10, :15, :20, :25 each hour
- This dataset feeds Phase 2 RL agent training

---

## Phase 2 — Reinforcement Learning Routing Agent

The planned RL layer replaces static Dijkstra with an agent that learns from real routing outcomes.

- Algorithm: Deep Q-Network (DQN)
- State: current node + hour of day + observed edge congestion
- Action: which adjacent node to move to next
- Reward: positive if route faster than free-flow baseline, negative if heavily congested
- Training data: `traffic_observations` and `query_logs` accumulated over 6-12 months

Will not be attempted until after semester 2 exams and after completing CS234 (Reinforcement Learning) formally.

---

## Why Not Google Maps

Google Maps calls a third-party traffic API at query time — the intelligence lives elsewhere. ROUTIQ builds its own traffic observations from the ground up. Every routing decision runs on data this system collected itself. The traffic layer starts rule-based, becomes XGBoost, and eventually becomes a self-correcting RL agent. The external API makes itself redundant over time.

---

## Road Network

```
Bounding Box: 72.9380 E - 73.0550 E, 19.1600 N - 19.2500 N
Nodes:        7,310
Edges:        16,469
Named Roads:  480
Network Type: Drive
Source:       OpenStreetMap via OSMnx
```

---

*Road network data © OpenStreetMap contributors.*