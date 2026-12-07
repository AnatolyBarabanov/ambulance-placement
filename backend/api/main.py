"""
FastAPI server for the website (owner: Alex).

Run from the repository root:
    python -m pip install fastapi uvicorn
    uvicorn backend.api.main:app --reload

Then open http://localhost:8000 — the server also serves the website (frontend/).

/health, /map, /place and /travel-from use Bello's graph code and Anatoly's placement code.
/simulate and /resilience use Alex's algorithms in backend/analysis, through analysis_service.py,
on a generated county or (county = "real") on Montgomery County.
"""

import math
import time
from functools import lru_cache
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.api.analysis_service import check_settings, real_county, run_resilience, run_simulation
from backend.graph.dijkstra import dijkstra
from backend.graph.generator import generate_map
from backend.graph.pcenter import greedy_pcenter
from backend.graph.traversal import bfs_components, build_adjacency
from backend.placement import greedy_max_coverage, greedy_set_cover, kruskal_districts

app = FastAPI(title="Ambulance Station Placement API")

# The website is opened as a file, so the browser sends "Origin: null". Allow everything.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class County:
    """One generated county with its road graph and a cache of Dijkstra rows."""

    def __init__(self, n, seed):
        self.map = generate_map(n, seed)
        self.nodes = self.map["neighborhoods"]
        self.adj = {
            "normal": build_adjacency(self.map),
            "rush": build_adjacency(self.map, rush_hour=True),
        }
        main = max(bfs_components(self.adj["normal"]), key=len)  # neighborhoods reachable by road
        self.ids = sorted(main)
        self.candidates = [v["id"] for v in self.nodes if v["is_candidate"] and v["id"] in main]
        self.rows = {"normal": {}, "rush": {}}

    def dist_of(self, traffic):
        t = "rush" if traffic == "rush" else "normal"

        def row(site):
            if site not in self.rows[t]:
                self.rows[t][site] = dijkstra(self.adj[t], site)
            return self.rows[t][site]

        return row


@lru_cache(maxsize=8)
def county(n, seed):
    """Same n + seed always gives the same county, so build it once."""
    return County(n, seed)


class PlaceRequest(BaseModel):
    algorithm: str
    T: float = 8
    p: int = 5
    traffic: str = "normal"
    vulnerable: bool = False  # count older and uninsured residents first (max coverage only)
    n: int = 500
    seed: int = 42


class TravelRequest(BaseModel):
    node_id: int
    traffic: str = "normal"
    n: int = 500
    seed: int = 42


@app.get("/health")
def health():
    return {"status": "ok"}


MAP_WIDTH, MAP_HEIGHT = 1000, 640  # the website draws generated counties in this box
MAP_PAD = 30                       # space between the county outline and the edge of the box
OUTLINE_MARGIN = 22                # how far the outline sits outside the outermost neighborhoods


def _convex_hull(points):
    """Monotone chain convex hull, counter-clockwise."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _county_outline(points):
    """A rounded outline around the neighborhoods: hull, pushed outward, then smoothed (Chaikin)."""
    hull = _convex_hull(points)
    cx = sum(p[0] for p in hull) / len(hull)
    cy = sum(p[1] for p in hull) / len(hull)
    ring = []
    for x, y in hull:
        d = math.hypot(x - cx, y - cy) or 1
        ring.append((x + (x - cx) / d * OUTLINE_MARGIN, y + (y - cy) / d * OUTLINE_MARGIN))
    for _ in range(3):
        smooth = []
        for k, a in enumerate(ring):
            b = ring[(k + 1) % len(ring)]
            smooth.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            smooth.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        ring = smooth
    return ring


@app.get("/map")
def get_map(n: int = 500, seed: int = 42):
    """The county in the website's format: drawing units instead of km, an outline, road-connected groups."""
    c = county(n, seed)

    # Fit the neighborhoods (plus the outline margin) into the website's drawing box.
    xs = [v["x"] for v in c.nodes]
    ys = [v["y"] for v in c.nodes]
    span_x = (max(xs) - min(xs)) or 1
    span_y = (max(ys) - min(ys)) or 1
    room = 2 * (MAP_PAD + OUTLINE_MARGIN)
    scale = min((MAP_WIDTH - room) / span_x, (MAP_HEIGHT - room) / span_y)  # drawing units per km
    off_x = (MAP_WIDTH - span_x * scale) / 2 - min(xs) * scale
    off_y = (MAP_HEIGHT - span_y * scale) / 2 - min(ys) * scale
    nodes = [{**v, "x": round(v["x"] * scale + off_x, 2), "y": round(v["y"] * scale + off_y, 2)} for v in c.nodes]

    component_of = [-1] * len(c.nodes)
    groups = sorted(bfs_components(c.adj["normal"]), key=len, reverse=True)  # group 0 = the largest
    for number, group in enumerate(groups):
        for v in group:
            component_of[v] = number

    outline = _county_outline([(v["x"], v["y"]) for v in nodes])
    return {
        "seed": seed,
        "width": MAP_WIDTH,
        "height": MAP_HEIGHT,
        "milesPerUnit": 0.621371 / scale,
        "boundary": [[round(x, 1), round(y, 1)] for x, y in outline],
        "nodes": nodes,
        "edges": c.map["roads"],
        "componentOf": component_of,
        "componentCount": len(groups),
    }


@app.post("/place")
def place(req: PlaceRequest):
    c = county(req.n, req.seed)
    dist_of = c.dist_of(req.traffic)
    for s in c.candidates:  # run Dijkstra first so runtimeMs measures only the algorithm
        dist_of(s)
    population = [v["population"] for v in c.nodes]
    if req.vulnerable:
        population = [v["population"] * v.get("vulnerability", 0) for v in c.nodes]

    start = time.perf_counter()
    district_of, not_coverable = None, []
    if req.algorithm == "setcover":
        stations, not_coverable = greedy_set_cover(c.ids, c.candidates, dist_of, req.T)
    elif req.algorithm == "maxcover":
        stations = greedy_max_coverage(c.ids, c.candidates, dist_of, req.T, req.p, population)
    elif req.algorithm == "pcenter":
        matrix = {s: {v: dist_of(s)[v] for v in c.ids} for s in c.candidates}
        stations = greedy_pcenter(matrix, req.p)["selected_stations"]
    elif req.algorithm == "kruskal":
        graph = {"nodes": c.nodes, "edges": c.map["roads"]}
        stations, districts = kruskal_districts(graph, c.ids, c.candidates, dist_of, req.p, req.traffic)
        district_of = [districts.get(v["id"], -1) for v in c.nodes]
    else:
        raise HTTPException(400, f"Unknown algorithm: {req.algorithm}")
    runtime_ms = (time.perf_counter() - start) * 1000

    return {
        "algorithm": req.algorithm,
        "stations": list(stations),
        "districtOf": district_of,
        "notCoverable": list(not_coverable),
        "runtimeMs": runtime_ms,
    }


@app.post("/travel-from")
def travel_from(req: TravelRequest):
    c = county(req.n, req.seed)
    row = c.dist_of(req.traffic)(req.node_id)
    return {"minutes": [None if math.isinf(row[v["id"]]) else row[v["id"]] for v in c.nodes]}


# ---------------------------------------------------------------- Alex: /simulate and /resilience

class SimulateRequest(BaseModel):
    stations: List[int]
    ambulances_per_station: int = 2
    calls: int = 1000
    traffic: str = "normal"
    n: int = 500
    seed: int = 42
    rng_seed: int = 1
    mean_gap: float = 15.0
    county: str = "generated"  # or "real" for Montgomery County


class ResilienceRequest(BaseModel):
    stations: List[int]
    T: float = 8
    traffic: str = "normal"
    n: int = 500
    seed: int = 42
    county: str = "generated"  # or "real" for Montgomery County


def _county_for(name, n, seed, traffic):
    """The generated county (cached by n and seed) or the real one."""
    check_settings(n, traffic)
    if name == "real":
        return real_county()
    if name != "generated":
        raise ValueError("county must be 'generated' or 'real'.")
    return county(n, seed)


@app.post("/simulate")
def simulate(req: SimulateRequest):
    """Heap event simulation of ambulance dispatch."""
    try:
        c = _county_for(req.county, req.n, req.seed, req.traffic)
        return run_simulation(c, req.stations, req.ambulances_per_station, req.calls, req.traffic, req.rng_seed, req.mean_gap)
    except ValueError as error:
        raise HTTPException(400, str(error))


@app.post("/resilience")
def resilience(req: ResilienceRequest):
    """Close each station in turn and rank how much coverage is lost."""
    try:
        c = _county_for(req.county, req.n, req.seed, req.traffic)
        return run_resilience(c, req.stations, req.T, req.traffic)
    except ValueError as error:
        raise HTTPException(400, str(error))


# ---------------------------------------------------------------- the website
# Mounted last, so the API routes above are matched first. Opening http://localhost:8000
# shows the site, and the site talks to this same server (no browser cross-origin issues).
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="website")
