"""
Packs Bello's real Montgomery County data into one file the website can load:
    frontend/data/montgomery.js

Run from the repo root (needs Bello's data/ folder):
    python scripts/make_real_county.py

Uses only the Python standard library.

What goes in the file
    nodes     594 Census block groups (population, vulnerability, area type, centre point)
              + the 40 real EMS stations (as extra "site only" points with their names)
    shapes    each block group's outline as an SVG path (simplified so the page stays fast)
    roads     motorways, trunk roads and primary roads, for orientation on the map
    rows      travel minutes from every possible station site to every block group
              (Bello's Dijkstra results), normal and rush hour
    today     which sites are today's real stations

Coordinates are projected from latitude/longitude to a flat map 1000 units wide.
"""

import csv
import json
import math
import xml.etree.ElementTree as ET

OUT = "frontend/data/montgomery.js"
NEIGHBORHOODS = "data/processed/neighborhoods.csv"
EXISTING = "data/processed/existing_stations.csv"
SHAPES = "data/raw/census_block_groups.geojson"
ROADS = "data/raw/montgomery_roads.graphml"
MATRICES = {
    ("candidate", "normal"): "data/processed/candidate_normal.csv",
    ("candidate", "rush"): "data/processed/candidate_rush.csv",
    ("existing", "normal"): "data/processed/existing_normal.csv",
    ("existing", "rush"): "data/processed/existing_rush.csv",
}
MAJOR = {"motorway", "trunk", "primary"}
WIDTH = 1000
MARGIN = 20


# ---------------------------------------------------------------- geometry helpers
def simplify(points, tol):
    """Douglas-Peucker line simplification (keeps the shape, drops tiny wiggles)."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1e-9
    far, far_d = 0, -1.0
    for i in range(1, len(points) - 1):
        x, y = points[i]
        d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / length
        if d > far_d:
            far, far_d = i, d
    if far_d <= tol:
        return [points[0], points[-1]]
    return simplify(points[: far + 1], tol)[:-1] + simplify(points[far:], tol)


def simplify_ring(points, tol):
    """Simplify a closed outline. A ring starts and ends at the same point, so split it at the
    point farthest from the start and simplify each half (otherwise everything collapses)."""
    x0, y0 = points[0]
    far = max(range(len(points)), key=lambda i: (points[i][0] - x0) ** 2 + (points[i][1] - y0) ** 2)
    if far == 0:
        return []
    return simplify(points[: far + 1], tol)[:-1] + simplify(points[far:], tol)


def path(points, closed):
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return d + ("Z" if closed else "")


# ---------------------------------------------------------------- read data
neighborhoods = list(csv.DictReader(open(NEIGHBORHOODS, encoding="utf-8")))
existing = list(csv.DictReader(open(EXISTING, encoding="utf-8")))
features = {f["properties"]["GEOID"]: f for f in json.load(open(SHAPES, encoding="utf-8"))["features"]}

# Projection: degrees → km (equirectangular around the county's middle latitude) → map units
lat0 = sum(float(r["latitude"]) for r in neighborhoods) / len(neighborhoods)
KX, KY = 111.32 * math.cos(math.radians(lat0)), 110.57


def rings_of(feature):
    g = feature["geometry"]
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return [poly[0] for poly in polys]  # outer rings only


all_pts = [pt for r in neighborhoods for ring in rings_of(features[r["GEOID"]]) for pt in ring]
min_lon, max_lon = min(p[0] for p in all_pts), max(p[0] for p in all_pts)
min_lat, max_lat = min(p[1] for p in all_pts), max(p[1] for p in all_pts)
scale = (WIDTH - 2 * MARGIN) / ((max_lon - min_lon) * KX)  # map units per km
HEIGHT = round((max_lat - min_lat) * KY * scale + 2 * MARGIN)


def project(lon, lat):
    return ((lon - min_lon) * KX * scale + MARGIN, (max_lat - lat) * KY * scale + MARGIN)


# ---------------------------------------------------------------- nodes and shapes
nodes, shapes = [], []
for r in neighborhoods:
    x, y = project(float(r["longitude"]), float(r["latitude"]))
    nodes.append({
        "id": int(r["id"]), "x": round(x, 1), "y": round(y, 1),
        "lat": round(float(r["latitude"]), 5), "lon": round(float(r["longitude"]), 5),
        "population": int(float(r["population"])), "area": r["area_type"],
        "vulnerability": round(float(r["vulnerability"]), 3),
        "is_candidate": r["is_candidate"] == "True", "geoid": r["GEOID"],
    })
    d = ""
    for ring in rings_of(features[r["GEOID"]]):
        pts = simplify_ring([project(lon, lat) for lon, lat in ring], tol=0.6)
        if len(pts) >= 3:
            d += path(pts, closed=True)
    shapes.append(d)

station_node = {}  # Bello's station_id → our node id
for s in existing:
    nid = len(nodes)
    station_node[int(s["station_id"])] = nid
    x, y = project(float(s["longitude"]), float(s["latitude"]))
    nodes.append({
        "id": nid, "x": round(x, 1), "y": round(y, 1),
        "lat": round(float(s["latitude"]), 5), "lon": round(float(s["longitude"]), 5),
        "population": 0, "area": "station", "vulnerability": 0, "is_candidate": True,
        "siteOnly": True, "name": s["name"], "address": f'{s["address"]}, {s["city"]}',
    })

# ---------------------------------------------------------------- travel-time rows
rows = {"normal": {}, "rush": {}}
for (kind, traffic), filename in MATRICES.items():
    reader = csv.reader(open(filename, encoding="utf-8"))
    header = next(reader)
    columns = [int(c) for c in header[1:]]
    for line in reader:
        src = int(line[0])
        node_id = src if kind == "candidate" else station_node[src]
        row = [None] * len(neighborhoods)
        for col, value in zip(columns, line[1:]):
            v = float(value)
            row[col] = round(v, 2) if math.isfinite(v) else None
        rows[traffic][node_id] = row

# ---------------------------------------------------------------- major roads
graph_ns = "{http://graphml.graphdrawing.org/xmlns}"
root = ET.parse(ROADS).getroot()
keys = {k.get("attr.name") + ":" + k.get("for"): k.get("id") for k in root.iter(graph_ns + "key")}
kx, ky = keys["x:node"], keys["y:node"]
khw, kgeo = keys["highway:edge"], keys["geometry:edge"]
coords = {}
for n in root.iter(graph_ns + "node"):
    data = {d.get("key"): d.text for d in n.findall(graph_ns + "data")}
    coords[n.get("id")] = (float(data[kx]), float(data[ky]))

road_paths = {"motorway": "", "trunk": "", "primary": ""}
seen = set()
for e in root.iter(graph_ns + "edge"):
    data = {d.get("key"): d.text for d in e.findall(graph_ns + "data")}
    hw = data.get(khw, "")
    kinds = [k for k in MAJOR if k in hw]
    pair = frozenset((e.get("source"), e.get("target")))
    if not kinds or pair in seen:
        continue
    seen.add(pair)
    kind = "motorway" if "motorway" in kinds else "trunk" if "trunk" in kinds else "primary"
    if data.get(kgeo, "").startswith("LINESTRING"):
        pts = [tuple(map(float, p.split())) for p in data[kgeo][data[kgeo].index("(") + 1:-1].split(",")]
    else:
        pts = [coords[e.get("source")], coords[e.get("target")]]
    road_paths[kind] += path(simplify([project(lon, lat) for lon, lat in pts], tol=0.5), closed=False)

# ---------------------------------------------------------------- write
data = {
    "name": "Montgomery County, PA",
    "width": WIDTH,
    "height": HEIGHT,
    "milesPerUnit": round(1 / scale * 0.621371, 5),
    "nodes": nodes,
    "shapes": shapes,
    "roads": road_paths,
    "rows": rows,
    "today": list(station_node.values()),
}
with open(OUT, "w", encoding="utf-8") as f:
    f.write("/* Real Montgomery County data for the website. GENERATED by scripts/make_real_county.py from Bello's data. */\n")
    f.write("window.APO = window.APO || {};\nAPO.REAL_COUNTY = ")
    json.dump(data, f, separators=(",", ":"))
    f.write(";\n")

size = sum(len(s) for s in shapes) + sum(len(v) for v in road_paths.values())
print(f"{len(neighborhoods)} block groups, {len(existing)} real stations, "
      f"{len(rows['normal'])} station sites, map {WIDTH}x{HEIGHT}, drawing {size // 1024} KB")
