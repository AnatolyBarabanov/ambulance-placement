"""
Problem:
Find out how much each station matters. Remove every station in turn
and see how the coverage and the worst response time change.

Input:
    stations: List of station neighborhood IDs.
    dist_from: {station: {neighborhood: minutes}}, from Dijkstra.
    nodes: List of all neighborhood IDs.
    population: {neighborhood: residents}.
    limit: The time limit T in minutes.

Output:
    {
      "baseline": {"coverage": percent, "worst": minutes},
      "ranking": [one entry per station, biggest coverage drop first]
    }
    Each entry has the station, coverage_after, coverage_drop,
    worst_after and areas_lost (neighborhoods that were covered
    before and are not covered after the closure).

Design:
    Build the hash coverage index once. A neighborhood is lost when
    the closed station is the only one in its list. For the worst
    time, every neighborhood remembers its closest and second closest
    station, so after a closure it uses the second one if the closest
    station is the one that closed. This avoids running the whole
    calculation again for every station.
    The entries are ranked with randomized QuickSort.

Time Complexity:
    O(s * n) to build the index and the two closest stations, then
    O(n) per closure, so O(s * n) in total, plus O(s log s) to rank.

Space Complexity:
    O(s * n) for the index.
"""

import math

from backend.analysis.coverage_index import CoverageIndex
from backend.analysis.quicksort import quicksort


def resilience(stations, dist_from, nodes, population, limit):
    """Rank stations by how much coverage is lost if they close."""

    stations = list(dict.fromkeys(stations))
    nodes = list(nodes)

    if not stations:
        raise ValueError("At least one station is required.")

    index = CoverageIndex(
        {station: dist_from[station] for station in stations},
        nodes,
        limit,
    )

    total_population = sum(population[node] for node in nodes)

    # Closest station and second closest distance for every node
    closest = {}
    second = {}

    for node in nodes:

        best_time = math.inf
        best_station = None
        next_time = math.inf

        for station in stations:

            minutes = dist_from[station].get(node, math.inf)

            if minutes < best_time:
                next_time = best_time
                best_time = minutes
                best_station = station

            elif minutes < next_time:
                next_time = minutes

        closest[node] = (best_time, best_station)
        second[node] = next_time

    covered_population = sum(
        population[node] for node in nodes if index.is_covered(node)
    )

    baseline_coverage = _percent(covered_population, total_population)
    baseline_worst = _worst(closest[node][0] for node in nodes)

    entries = []

    for station in stations:

        lost = [
            node for node in nodes
            if index.stations_for(node) == [station]
        ]

        lost_population = sum(population[node] for node in lost)

        coverage_after = _percent(
            covered_population - lost_population,
            total_population,
        )

        worst_after = _worst(
            second[node] if closest[node][1] == station
            else closest[node][0]
            for node in nodes
        )

        entries.append({
            "station": station,
            "coverage_after": coverage_after,
            "coverage_drop": baseline_coverage - coverage_after,
            "worst_after": worst_after,
            "areas_lost": sorted(lost),
        })

    ranking = quicksort(
        entries,
        key=lambda entry: (-entry["coverage_drop"], entry["station"]),
    )

    for entry in ranking:
        entry["coverage_after"] = round(entry["coverage_after"], 1)
        entry["coverage_drop"] = round(entry["coverage_drop"], 1)

        if entry["worst_after"] is not None:
            entry["worst_after"] = round(entry["worst_after"], 1)

    return {
        "baseline": {
            "coverage": round(baseline_coverage, 1),
            "worst": (
                None if baseline_worst is None
                else round(baseline_worst, 1)
            ),
        },
        "ranking": ranking,
    }


def _percent(part, total):
    """Percentage of the total, or 0 when the total is 0."""

    if total == 0:
        return 0.0

    return 100 * part / total


def _worst(times):
    """Largest finite time, or None if no neighborhood is reachable."""

    finite = [t for t in times if t < math.inf]

    if not finite:
        return None

    return max(finite)
