"""FAKE crime scores, only for testing the router. Never show these as real.

Run from the repo root:  python scripts/scoring/fake_scores.py
Writes data/edge_scores.csv (edge_id, risk from 0 to 1). Roads left out are "unknown".
"""
import csv
from pathlib import Path
import numpy as np
import osmnx as ox

DATA = Path(__file__).resolve().parents[2] / "data"
rng = np.random.default_rng(42)  # same fake city every run

G = ox.load_graphml(DATA / "chennai_drive.graphml")
with open(DATA / "edge_ids.csv", newline="") as f:
    ids = {(int(r["u"]), int(r["v"]), int(r["key"])): int(r["edge_id"]) for r in csv.DictReader(f)}

edges = list(G.edges(keys=True))
mid = np.array([((G.nodes[u]["x"] + G.nodes[v]["x"]) / 2,
                 (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2) for u, v, _ in edges])
xy = mid * (111320 * np.cos(np.radians(13)), 110540)  # metres

risk = np.zeros(len(edges))
for c in xy[rng.choice(len(xy), min(150, len(xy)), replace=False)]:  # smooth fake hotspots
    risk = np.maximum(risk, rng.uniform(0.3, 1) * np.exp(-((xy - c) ** 2).sum(1) / (2 * 500**2)))

unknown = np.zeros(len(edges), bool)
for c in xy[rng.choice(len(xy), min(60, len(xy)), replace=False)]:  # areas with no evidence
    unknown |= ((xy - c) ** 2).sum(1) < 800**2

with open(DATA / "edge_scores.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["edge_id", "risk"])
    w.writerows((ids[e], round(float(r), 4)) for e, r, k in zip(edges, risk, unknown) if not k)
print(f"{(~unknown).sum()} edges scored, {unknown.sum()} unknown (FAKE data)")