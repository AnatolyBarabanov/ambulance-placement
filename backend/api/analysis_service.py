"""
Shared logic for the /simulate and /resilience endpoints.

The functions here do not depend on FastAPI, so they can be tested
directly. Same n and seed always give the same map, so the map, the
road graph and every Dijkstra run are cached.
"""

import json
import math
from functools import lru_cache
from pathlib import Path

from backend.analysis.event_sim import simulate
from backend.analysis.resilience import resilience
from backend.graph.dijkstra import dijkstra
from backend.graph.generator import generate_map
from backend.graph.traversal import build_adjacency

MAX_NEIGHBORHOODS = 2000
MAX_CALLS = 100000
MAX_AMBULANCES = 50
TRAFFIC_TYPES = ("normal", "rush")
COUNTIES = ("generated", "real")

# The real Montgomery County: the same file the website uses (block groups, population,
# and Bello's precomputed travel times from every station site to every block group).
REAL_DATA = Path(__file__).resolve().parents[2] / "frontend" / "data" / "montgomery.js"


@lru_cache(maxsize=8)
def get_map(n, seed):
    """Generate the county once for each (n, seed)."""

    return generate_map(n, seed=seed)


@lru_cache(maxsize=16)
def get_adjacency(n, seed, traffic):
    """Road graph for normal or rush hour traffic."""

    return build_adjacency(
        get_map(n, seed),
        rush_hour=(traffic == "rush"),
    )


@lru_cache(maxsize=2048)
def get_travel_times(n, seed, traffic, station):
    """Shortest travel times from one station to every neighborhood."""

    return dijkstra(get_adjacency(n, seed, traffic), station)


@lru_cache(maxsize=1)
def get_real_county():
    """Load the real county once."""

    text = REAL_DATA.read_text(encoding="utf-8")
    start = text.index("APO.REAL_COUNTY = ") + len("APO.REAL_COUNTY = ")
    return json.loads(text[start:text.rstrip().rindex(";")])


def _load_real(traffic, stations):
    """Like _load, for the real county: travel times come from the data file."""

    if traffic not in TRAFFIC_TYPES:
        raise ValueError("traffic must be 'normal' or 'rush'.")

    if not stations:
        raise ValueError("At least one station is required.")

    data = get_real_county()
    rows = data["rows"][traffic]
    nodes = [node["id"] for node in data["nodes"] if not node.get("siteOnly")]
    population = {node: data["nodes"][node]["population"] for node in nodes}

    stations = list(dict.fromkeys(stations))
    for station in stations:
        if str(station) not in rows:
            raise ValueError(f"Station {station} is not a station site in the real county.")

    dist_from = {
        station: {
            node: math.inf if rows[str(station)][node] is None else rows[str(station)][node]
            for node in nodes
        }
        for station in stations
    }

    return stations, nodes, population, dist_from


def _check_county(n, seed, traffic):
    """Validate the map settings shared by both endpoints."""

    if traffic not in TRAFFIC_TYPES:
        raise ValueError("traffic must be 'normal' or 'rush'.")

    if n < 1 or n > MAX_NEIGHBORHOODS:
        raise ValueError(
            f"n must be between 1 and {MAX_NEIGHBORHOODS}."
        )


def _load(n, seed, traffic, stations):
    """Return nodes, population and travel times for the stations."""

    _check_county(n, seed, traffic)

    if not stations:
        raise ValueError("At least one station is required.")

    county = get_map(n, seed)

    nodes = [node["id"] for node in county["neighborhoods"]]
    population = {
        node["id"]: node["population"]
        for node in county["neighborhoods"]
    }

    known = set(nodes)
    stations = list(dict.fromkeys(stations))

    for station in stations:
        if station not in known:
            raise ValueError(f"Station {station} is not a neighborhood.")

    dist_from = {
        station: get_travel_times(n, seed, traffic, station)
        for station in stations
    }

    return stations, nodes, population, dist_from


def run_simulation(
    stations,
    ambulances_per_station,
    calls,
    traffic,
    n,
    seed,
    rng_seed,
    mean_gap=15.0,
    county="generated",
):
    """Run the dispatch simulation for the /simulate endpoint."""

    if calls < 1 or calls > MAX_CALLS:
        raise ValueError(f"calls must be between 1 and {MAX_CALLS}.")

    if ambulances_per_station < 1 or ambulances_per_station > MAX_AMBULANCES:
        raise ValueError(
            f"ambulances_per_station must be between 1 and {MAX_AMBULANCES}."
        )

    if mean_gap <= 0:
        raise ValueError("mean_gap must be positive.")

    stations, nodes, population, dist_from = _load_any(
        county, n, seed, traffic, stations
    )

    return simulate(
        stations,
        ambulances_per_station,
        calls,
        dist_from,
        nodes,
        population,
        rng_seed=rng_seed,
        mean_gap=mean_gap,
    )


def _load_any(county, n, seed, traffic, stations):
    """Generated county (n, seed) or the real Montgomery County."""

    if county not in COUNTIES:
        raise ValueError("county must be 'generated' or 'real'.")

    if county == "real":
        return _load_real(traffic, stations)

    return _load(n, seed, traffic, stations)


def run_resilience(stations, limit, traffic, n, seed, county="generated"):
    """Run the station closure analysis for the /resilience endpoint."""

    if limit <= 0:
        raise ValueError("T must be positive.")

    stations, nodes, population, dist_from = _load_any(
        county, n, seed, traffic, stations
    )

    return resilience(stations, dist_from, nodes, population, limit)
