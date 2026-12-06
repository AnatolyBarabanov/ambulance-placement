"""
FastAPI server for the website (owner: Alex).

Run from the repository root:
    python -m pip install fastapi uvicorn
    uvicorn backend.api.main:app --reload

Then open http://localhost:8000 — the server also serves the website (frontend/).

/health, /map, /place and /travel-from use Bello's graph code and Anatoly's placement code.
/simulate and /resilience come from Alex's routes in analysis_routes.py.
"""

import math
import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.api.analysis_routes import router as analysis_router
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


MAP_UNITS = 900  # the website draws the county in a 900 x 900 box


@app.get("/map")
def get_map(n: int = 500, seed: int = 42):
    """The county in the website's format: drawing units instead of km, plus road-connected groups."""
    c = county(n, seed)
    size_km = c.map.get("county_size_km", 30)
    scale = MAP_UNITS / size_km
    nodes = [{**v, "x": v["x"] * scale, "y": v["y"] * scale} for v in c.nodes]

    component_of = [-1] * len(c.nodes)
    groups = sorted(bfs_components(c.adj["normal"]), key=len, reverse=True)  # group 0 = the largest
    for number, group in enumerate(groups):
        for v in group:
            component_of[v] = number

    return {
        "seed": seed,
        "width": MAP_UNITS,
        "height": MAP_UNITS,
        "milesPerUnit": 0.621371 / scale,
        "boundary": [[0, 0], [MAP_UNITS, 0], [MAP_UNITS, MAP_UNITS], [0, MAP_UNITS]],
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

app.include_router(analysis_router)

# ---------------------------------------------------------------- the website
# Mounted last, so the API routes above are matched first. Opening http://localhost:8000
# shows the site, and the site talks to this same server (no browser cross-origin issues).
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="website")
