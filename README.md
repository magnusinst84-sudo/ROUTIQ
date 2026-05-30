# ROUTIQ
### Route Optimization and Urban Transit Intelligence Quotient

> 🚧 **Active Build** — This project is being built incrementally over 8 weeks. The architecture is designed, the repo is live, and components are being added week by week. This README reflects the full intended system — not everything listed here exists yet.

ROUTIQ will be an intelligent multi-modal routing engine built for Thane, Maharashtra. It will find optimal routes across walking, auto-rickshaw, bus, and rail — with dynamic edge weights driven by a self-learning traffic inference layer and an XGBoost route scorer. No third-party traffic API at query time. Every routing decision will run on its own data.

---

## What This Will Do Differently from Google Maps

Google Maps calls someone else's traffic API and wraps it. ROUTIQ will build its own traffic intelligence from the ground up — logging every query, learning time-based congestion patterns from real usage data, and scoring routes with a trained ML model. The traffic layer will start rule-based and gradually replace itself with its own model as data accumulates.

---

## Planned Architecture

```
OSM Data → PostgreSQL (PostGIS)
              ↓
        Graph Engine (Dijkstra / A*)
              ↓
   Traffic Layer (rule-based → XGBoost → RL)
              ↓
        FastAPI Backend
              ↓
     Leaflet.js Frontend (Thane map)
```

---

## Build Status

| Component | Status |
|---|---|
| Dijkstra + A* routing engine | Planned — Week 1 |
| Multi-modal graph (walk, auto, bus, rail) | Planned — Week 1 |
| FastAPI backend + PostgreSQL | Planned — Week 2 |
| Leaflet.js map frontend | Planned — Week 3 |
| Real OSM data for Thane | Planned — Week 4 |
| XGBoost route scorer | Planned — Week 6 |
| Self-learning traffic layer | Planned — Week 6 |
| K-Means transport zone clustering | Planned — Week 7 |
| Deployed to Railway + Vercel | Planned — Week 8 |
| RL routing agent |  Post-semester |

---

## Planned Components

**Routing Engine** — Dijkstra and A* will be implemented from scratch. Multi-modal graph with walk, auto, bus, and Central Railway edges. Weight formula will be tunable by time, cost, or switches.

**Self-Learning Traffic Layer** — Every route query will log timestamp and segments to PostgreSQL. A gradient boosting model will train on this data to predict per-segment slowdown factors by hour and day. Cold start will use rule-based peak-hour multipliers (7–10am, 5–8pm). No external traffic API will be called at request time.

**XGBoost Route Scorer** — Will be trained on 500+ route samples. Features will include mode switches, distance ratio, bus segment ratio, hour of day, day of week, peak hour flag, segment slowdown factor, and historical average travel time. Will return a 0–100 smart score per route.

**FastAPI Backend** — REST endpoints for routing, scoring, traffic status, zone clusters, and nearest-node lookup. PostgreSQL with PostGIS for spatial queries. Route caching to avoid recomputation.

**Leaflet.js Frontend** — Full-screen Thane map with click-to-set start/end, animated segment-by-segment route drawing colour-coded by transport mode, transport switch cards, top-3 route comparison panel, ML score badge, and K-Means zone overlays.

---

## Planned Tech Stack

| Layer | Tools |
|---|---|
| Routing Engine | Python, NetworkX, OSMnx |
| ML / Scoring | XGBoost, scikit-learn, pandas |
| Backend | FastAPI, SQLAlchemy, PostgreSQL + PostGIS |
| Frontend | Leaflet.js, Vanilla JS |
| Deploy | Railway (backend), Vercel (frontend) |

---

## Planned API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/route` | Returns optimal route between two nodes |
| POST | `/routes` | Returns top 3 routes ranked by ML score |
| POST | `/score-route` | Returns XGBoost smart score for a route |
| GET | `/nodes` | All graph nodes with name and coordinates |
| GET | `/nearest-node` | Snap a lat/lng click to nearest graph node |
| GET | `/traffic-status` | Current peak hour status and slowdown factor |
| GET | `/zones` | K-Means cluster zone polygons as GeoJSON |
| GET | `/health` | Service health check |

---

## Future: Reinforcement Learning Routing Agent

The planned RL layer will turn the routing system into an agent that learns from outcomes rather than just computing them. Built on Deep Q-Network (DQN) where state = current node + traffic conditions and action = which adjacent node to traverse next. If a suggested route consistently underperforms, the agent will self-correct over time. The foundation is being laid now through query logging and the traffic inference pipeline. Formal implementation is planned post-semester after completing CS234 (Reinforcement Learning) coursework.

---

## Data Strategy

Traffic data will be seeded via a background job pulling from TomTom/HERE into PostgreSQL — never called at query time. As real usage data accumulates, the XGBoost model will progressively replace the API dependency. By year two, the RL agent is intended to be self-sufficient on query logs alone. The API makes itself redundant. That is the design.

---

*Road network data © OpenStreetMap contributors. Being built during a self-directed 8-week engineering sprint.*
