"""
FastAPI server for the website (owner: Alex).

Run from the repository root:
    python -m pip install fastapi uvicorn
    uvicorn backend.api.main:app --reload

Endpoints: /health, /map, /place, /travel-from, /simulate and /resilience.
The map, travel times and placement use Bello's graph code and Anatoly's
placement code. /simulate and /resilience use the algorithms in backend/analysis.
"""

import math
import time
from functools import lru_cache
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.api.analysis_service import (
    check_settings,
    run_resilience,
    run_simulation,
)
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
    n: int = 500
    seed: int = 42


class TravelRequest(BaseModel):
    node_id: int
    traffic: str = "normal"
    n: int = 500
    seed: int = 42


class SimulateRequest(BaseModel):
    stations: List[int]
    ambulances_per_station: int = 2
    calls: int = 1000
    traffic: str = "normal"
    n: int = 500
    seed: int = 42
    rng_seed: int = 1
    mean_gap: float = 15.0


class ResilienceRequest(BaseModel):
    stations: List[int]
    T: float = 8
    traffic: str = "normal"
    n: int = 500
    seed: int = 42


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/map")
def get_map(n: int = 500, seed: int = 42):
    c = county(n, seed)
    return {"nodes": c.nodes, "edges": c.map["roads"]}


@app.post("/place")
def place(req: PlaceRequest):
    c = county(req.n, req.seed)
    dist_of = c.dist_of(req.traffic)
    for s in c.candidates:  # run Dijkstra first so runtimeMs measures only the algorithm
        dist_of(s)
    population = [v["population"] for v in c.nodes]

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


@app.post("/simulate")
def simulate(req: SimulateRequest):
    """Heap event simulation of ambulance dispatch."""

    try:
        check_settings(req.n, req.traffic)

        return run_simulation(
            county(req.n, req.seed),
            req.stations,
            req.ambulances_per_station,
            req.calls,
            req.traffic,
            req.rng_seed,
            req.mean_gap,
        )
    except ValueError as error:
        raise HTTPException(400, str(error))


@app.post("/resilience")
def resilience(req: ResilienceRequest):
    """Close each station in turn and rank how much coverage is lost."""

    try:
        check_settings(req.n, req.traffic)

        return run_resilience(
            county(req.n, req.seed),
            req.stations,
            req.T,
            req.traffic,
        )
    except ValueError as error:
        raise HTTPException(400, str(error))
