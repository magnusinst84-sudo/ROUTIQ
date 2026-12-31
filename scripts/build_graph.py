"""Build the pinned Chennai drive graph with permanent edge_ids and police station codes.

Run from the repo root:  python scripts/build_graph.py

Reads   data/chennai_police_jurisdictions.kml
Writes  data/chennai_drive.graphml  (pinned graph; downloaded only if missing)
        data/edge_ids.csv           (edge_id <-> u, v, key; existing IDs never change)
        data/edges.gpkg             (one row per edge, with shape and station code)
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import pandas as pd
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.validation import make_valid

DATA = Path(__file__).resolve().parent.parent / "data"
BBOX = (80.05, 12.83, 80.32, 13.24)  # west, south, east, north (osmnx 2.x)
GRAPH, IDS, EDGES = DATA / "chennai_drive.graphml", DATA / "edge_ids.csv", DATA / "edges.gpkg"
NS = "{http://www.opengis.net/kml/2.2}"


def stations(path):
    """One (multi)polygon per police_station_code, with repeated shapes merged."""
    shapes = {}
    for pm in ET.parse(path).getroot().iter(f"{NS}Placemark"):
        code = next(d.text.strip() for d in pm.iter(f"{NS}SimpleData")
                    if d.get("name") == "police_station_code")
        for pg in pm.iter(f"{NS}Polygon"):
            def rings(tag):
                return [[tuple(map(float, p.split(",")[:2])) for p in c.text.split()]
                        for b in pg.findall(f"{NS}{tag}") for c in b.iter(f"{NS}coordinates")]
            shape = Polygon(rings("outerBoundaryIs")[0], rings("innerBoundaryIs"))
            shapes.setdefault(code, []).append(make_valid(shape))
    return gpd.GeoDataFrame({"police_station_code": list(shapes)},
                            geometry=[unary_union(v) for v in shapes.values()], crs="EPSG:4326")


def main():
    if GRAPH.exists():
        G = ox.load_graphml(GRAPH)
    else:
        print("downloading from OpenStreetMap (several minutes)...")
        G = ox.graph_from_bbox(bbox=BBOX, network_type="drive")
        ox.save_graphml(G, GRAPH)

    e = ox.graph_to_gdfs(G, nodes=False).reset_index().sort_values(["u", "v", "key"])

    old = pd.read_csv(IDS) if IDS.exists() else pd.DataFrame(columns=["edge_id", "u", "v", "key"])
    old = old.astype("int64")
    e = e.merge(old, on=["u", "v", "key"], how="left")
    new = e.edge_id.isna()
    start = 1 if old.empty else old.edge_id.max() + 1
    e.loc[new, "edge_id"] = range(start, start + new.sum())
    e["edge_id"] = e.edge_id.astype("int64")
    pd.concat([old, e.loc[new, ["edge_id", "u", "v", "key"]]]).to_csv(IDS, index=False)

    polys = stations(DATA / "chennai_police_jurisdictions.kml")
    mids = gpd.GeoDataFrame(e[["edge_id"]], crs="EPSG:4326",
                            geometry=[g.interpolate(0.5, normalized=True) for g in e.geometry])
    hit = gpd.sjoin(mids, polys, how="left", predicate="intersects")
    hit = hit.sort_values("police_station_code").drop_duplicates("edge_id")
    e = e.merge(hit[["edge_id", "police_station_code"]], on="edge_id")
    e["outside_coverage"] = e.police_station_code.isna()

    # OSM merges ways, so some values are lists; take the first road class
    e["highway"] = e.highway.map(lambda h: h[0] if isinstance(h, list) else h)
    keep = ["edge_id", "u", "v", "key", "highway", "length", "oneway",
            "police_station_code", "outside_coverage", "geometry"]
    gpd.GeoDataFrame(e[keep], crs="EPSG:4326").to_file(EDGES, driver="GPKG")

    assert e.edge_id.is_unique
    print(f"{len(e)} edges, {new.sum()} new IDs, {len(polys)} stations, "
          f"{e.outside_coverage.mean():.0%} of edges outside coverage")


if __name__ == "__main__":
    main()
