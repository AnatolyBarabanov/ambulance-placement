"""
Shared logic for the /simulate and /resilience endpoints.

The functions here do not depend on FastAPI, so they can be tested
directly. Same n and seed always give the same map, so the map, the
road graph and every Dijkstra run are cached.
"""

from functools import lru_cache

from backend.analysis.event_sim import simulate
from backend.analysis.resilience import resilience
from backend.graph.dijkstra import dijkstra
from backend.graph.generator import generate_map
from backend.graph.traversal import build_adjacency

MAX_NEIGHBORHOODS = 2000
MAX_CALLS = 100000
MAX_AMBULANCES = 50
TRAFFIC_TYPES = ("normal", "rush")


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

    stations, nodes, population, dist_from = _load(
        n, seed, traffic, stations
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


def run_resilience(stations, limit, traffic, n, seed):
    """Run the station closure analysis for the /resilience endpoint."""

    if limit <= 0:
        raise ValueError("T must be positive.")

    stations, nodes, population, dist_from = _load(
        n, seed, traffic, stations
    )

    return resilience(stations, dist_from, nodes, population, limit)
