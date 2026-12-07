"""
Logic behind the /simulate and /resilience endpoints.

These functions take the County object from main.py (it has the
neighborhoods, the reachable neighborhood IDs and cached Dijkstra rows),
so they do not need FastAPI and can be tested on their own.
"""

from backend.analysis.event_sim import simulate
from backend.analysis.resilience import resilience

MAX_NEIGHBORHOODS = 2000
MAX_CALLS = 100000
MAX_AMBULANCES = 50
TRAFFIC_TYPES = ("normal", "rush")


def check_settings(n, traffic):
    """Validate the map size and traffic type before building a county."""

    if traffic not in TRAFFIC_TYPES:
        raise ValueError("traffic must be 'normal' or 'rush'.")

    if n < 1 or n > MAX_NEIGHBORHOODS:
        raise ValueError(
            f"n must be between 1 and {MAX_NEIGHBORHOODS}."
        )


def _prepare(county, stations, traffic):
    """Return the neighborhoods, population and travel times to use."""

    if not stations:
        raise ValueError("At least one station is required.")

    known = {node["id"] for node in county.nodes}
    stations = list(dict.fromkeys(stations))

    for station in stations:
        if station not in known:
            raise ValueError(f"Station {station} is not a neighborhood.")

    row = county.dist_of(traffic)

    dist_from = {station: row(station) for station in stations}
    population = {node["id"]: node["population"] for node in county.nodes}

    # Only neighborhoods reachable by road, the same set the
    # placement algorithms use
    return stations, county.ids, population, dist_from


def run_simulation(
    county,
    stations,
    ambulances_per_station,
    calls,
    traffic,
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

    stations, nodes, population, dist_from = _prepare(
        county, stations, traffic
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


def run_resilience(county, stations, limit, traffic):
    """Run the station closure analysis for the /resilience endpoint."""

    if limit <= 0:
        raise ValueError("T must be positive.")

    stations, nodes, population, dist_from = _prepare(
        county, stations, traffic
    )

    return resilience(stations, dist_from, nodes, population, limit)
