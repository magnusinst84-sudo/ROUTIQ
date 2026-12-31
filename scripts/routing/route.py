"""Fastest, balanced and safest routes on the pinned graph.  Run from the repo root:

  python scripts/route.py                         T. Nagar -> Egmore
  python scripts/route.py --from 13.0012,80.2565 --to 13.0850,80.2101

Reads data/chennai_drive.graphml, data/edge_ids.csv and data/edge_scores.csv
(if present). Saves data/route.html.
"""
import argparse
import csv 
from pathlib import Path

import folium 
import networkx as nx
import numpy as np 
import osmnx as ox 

DATA = Path(__file__).resolve().parents[2] / "data"

SPEED = {"motorway":60,
         "trunk":40,
         "primary":35,
         "secondary":30,
         "tertiary":25,
         "unclassified":20,
         "residential":18,
         "living_street":12
         }
PRESETS = {"fastest":(0,"blue"),
           "balanced":(1,"orange"),
           "safest":(3,"green")
           }
MAX_DETOUR = 1.25

def cost(edge):
    """Seconds to drive one edge, before any crime penalty."""
    road = edge.get("highway", "residential")
    road = road[0] if isinstance(road, list) else road
    speed = SPEED.get(road.removesuffix("_link"), 18)
    return float(edge["length"]) / (speed / 3.6)

def nearest_node(G, nodes, lat, lng):
    xy = np.array([(G.nodes[n]["x"], G.nodes[n]["y"]) for n in nodes])
    d = (xy - (lng, lat)) * (111320 * np.cos(np.radians(lat)), 110540)
    i = np.hypot(d[:, 0], d[:, 1]).argmin()
    return nodes[i], float(np.hypot(*d[i]))

def latlng(text):
    lat, lng = map(float, text.split(","))
    return lat, lng

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--from",dest="start",type=latlng,default=(13.0418,80.2341))
    ap.add_argument("--to",dest="end",type=latlng,default=(13.0732,80.2609))
    args=ap.parse_args()

    print("loading graph ..")
    G=ox.load_graphml(DATA/"chennai_drive.graphml")
    with open(DATA/"edge_ids.csv",newline="") as f:
        ids={(int(r["u"]),int(r["v"]),int(r["key"])): int(r["edge_id"])
             for r in csv.DictReader(f)}

    nodes = list(max(nx.strongly_connected_components(G), key=len))
    a, da = nearest_node(G, nodes, *args.start)
    b, db = nearest_node(G, nodes, *args.end)
    print(f"snapped start {da:.0f} m, end {db:.0f} m")

    scores = {}
    if (DATA / "edge_scores.csv").exists():
        with open(DATA / "edge_scores.csv", newline="") as f:
            scores = {int(r["edge_id"]): float(r["risk"]) for r in csv.DictReader(f)}
    else:
        print("no edge_scores.csv: all roads unknown, so the three routes will match")
    neutral = sum(scores.values()) / len(scores) if scores else 0.0

    def risk(u, v, key):
        return scores.get(ids[(u, v, key)], neutral)

    def solve(alpha):
        def penalised(u, v, key, edge):
            return cost(edge) * (1 + alpha * risk(u, v, key))

        path = nx.shortest_path(G, a, b, weight=lambda u, v, parallel: min(
            penalised(u, v, k, e) for k, e in parallel.items())
            )
        return [(u, v, 
                *min(G[u][v].items(),
                key=lambda kv: penalised(u, v, *kv)))
                for u, v in zip(path, path[1:])
                ]

    def seconds(hops):
        return sum(cost(edge) for *_, edge in hops)

    m = folium.Map()
    bounds, fastest = [], None
    for name, (alpha, colour) in PRESETS.items():
        hops = solve(alpha)
        if fastest is None:
            fastest = seconds(hops)
        elif seconds(hops) > MAX_DETOUR * fastest:  # weaken the penalty until it fits
            lo, hi, hops = 0.0, alpha, solve(0)
            for _ in range(6):
                mid = (lo + hi) / 2
                trial = solve(mid)
                if seconds(trial) <= MAX_DETOUR * fastest:
                    lo, hops = mid, trial
                else:
                    hi = mid
            alpha = lo

        metres = sum(float(edge["length"]) for *_, edge in hops)
        if not metres:
            raise SystemExit("start and end snap to the same junction")
        mean_risk = sum(float(e["length"]) * risk(u, v, k) for u, v, k, e in hops) / metres
        unknown = sum(float(e["length"]) for u, v, k, e in hops
                      if ids[(u, v, k)] not in scores) / metres
        print(f"{name:8} {metres / 1000:5.1f} km {seconds(hops) / 60:4.0f} min  "
              f"mean risk {mean_risk:.3f}  unknown {unknown:.0%}  penalty used {alpha:.2f}")

        line = []
        for u, v, _, edge in hops:
            if "geometry" in edge:
                line += [(y, x) for x, y in edge["geometry"].coords]
            else:
                line += [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in (u, v)]
        folium.PolyLine(line, color=colour, weight={"fastest": 9, "balanced": 6, "safest": 3}[name],
                        tooltip=name).add_to(m)
        bounds += line

    folium.Marker(args.start, tooltip="start").add_to(m)
    folium.Marker(args.end, tooltip="end").add_to(m)
    m.fit_bounds([[min(p[0] for p in bounds), min(p[1] for p in bounds)],
                  [max(p[0] for p in bounds), max(p[1] for p in bounds)]])
    m.save(str(DATA / "route.html"))



if __name__ == "__main__":
    main() 