"""
Runtime experiments for Alex's algorithms.

Measures each algorithm at the same map sizes Bello used and adds the
rows to experiments/results/runtime_results.csv. Rows from an earlier
run of this script are replaced, so it can be run again safely.

Run from the repository root:
    python -m experiments.run_alex_runtime

What is measured (neighborhoods = map size n):
    Heap Simulation        10 stations, 2 ambulances each, 10 * n calls
    Hash Coverage Index    build the index for 10 stations, T = 8
    Closest Pair           all candidate sites as points
                           (the stations column is the point count)
    Randomized QuickSort   sort the n travel times from one station
    Median of Medians      median of the same n travel times
    Station Closure        close each of 10 stations in turn

Travel times (Dijkstra) are computed before timing starts, so only the
algorithm itself is measured.
"""

import csv
import math
import statistics
import time
from pathlib import Path

from backend.analysis.closest_pair import closest_pair
from backend.analysis.coverage_index import CoverageIndex
from backend.analysis.event_sim import simulate
from backend.analysis.quicksort import quicksort
from backend.analysis.resilience import resilience
from backend.analysis.selection import median
from backend.graph.dijkstra import dijkstra
from backend.graph.generator import generate_map
from backend.graph.traversal import build_adjacency

SIZES = [50, 100, 200, 400, 800]
STATIONS = 10
REPEATS = 30
LIMIT = 8
SEED = 42

CSV_PATH = Path("experiments/results/runtime_results.csv")

COLUMNS = [
    "algorithm", "neighborhoods", "roads", "candidates", "stations",
    "repeats", "mean_ms", "median_ms", "min_ms", "max_ms", "std_ms",
    "theoretical_growth",
]

NAMES = [
    "Heap Simulation",
    "Hash Coverage Index",
    "Closest Pair",
    "Randomized QuickSort",
    "Median of Medians",
    "Station Closure Resilience",
]


def measure(function):
    """Run a function REPEATS times and return the times in ms."""

    times = []

    for _ in range(REPEATS):

        start = time.perf_counter()
        function()
        times.append((time.perf_counter() - start) * 1000)

    return times


def make_row(name, size, roads, candidates, stations, times, growth):
    """Build one CSV row from the measured times."""

    return {
        "algorithm": name,
        "neighborhoods": size,
        "roads": roads,
        "candidates": candidates,
        "stations": stations,
        "repeats": len(times),
        "mean_ms": statistics.mean(times),
        "median_ms": statistics.median(times),
        "min_ms": min(times),
        "max_ms": max(times),
        "std_ms": statistics.stdev(times),
        "theoretical_growth": growth,
    }


def run_size(size):
    """Measure every algorithm on one map size."""

    county = generate_map(size, seed=SEED)
    adj = build_adjacency(county, rush_hour=False)

    nodes = [node["id"] for node in county["neighborhoods"]]
    population = {n["id"]: n["population"] for n in county["neighborhoods"]}
    candidates = [n for n in county["neighborhoods"] if n["is_candidate"]]

    roads = len(county["roads"])
    station_ids = [n["id"] for n in candidates[:STATIONS]]

    dist_from = {s: dijkstra(adj, s) for s in station_ids}

    # Travel times from one station, unreachable neighborhoods left out
    one_station = [
        t for t in dist_from[station_ids[0]].values() if t < math.inf
    ]

    points = [(n["id"], n["x"], n["y"]) for n in candidates]

    calls = 10 * size
    s = len(station_ids)

    rows = []

    def add(name, function, stations, growth):
        rows.append(make_row(
            name, size, roads, len(candidates), stations,
            measure(function), growth,
        ))

    add(
        "Heap Simulation",
        lambda: simulate(station_ids, 2, calls, dist_from, nodes,
                         population, rng_seed=1),
        s,
        calls * math.log2(calls),
    )

    add(
        "Hash Coverage Index",
        lambda: CoverageIndex(dist_from, nodes, LIMIT),
        s,
        s * size,
    )

    add(
        "Closest Pair",
        lambda: closest_pair(points),
        len(points),
        len(points) * math.log2(len(points)),
    )

    add(
        "Randomized QuickSort",
        lambda: quicksort(one_station),
        s,
        len(one_station) * math.log2(len(one_station)),
    )

    add(
        "Median of Medians",
        lambda: median(one_station),
        s,
        len(one_station),
    )

    add(
        "Station Closure Resilience",
        lambda: resilience(station_ids, dist_from, nodes, population, LIMIT),
        s,
        s * size,
    )

    return rows


def main():
    """Measure all sizes and update the CSV file."""

    new_rows = []

    for size in SIZES:
        print("Measuring", size, "neighborhoods")
        new_rows.extend(run_size(size))

    with CSV_PATH.open("r", newline="", encoding="utf-8") as file:
        old_rows = list(csv.DictReader(file))

    kept = [row for row in old_rows if row["algorithm"] not in NAMES]

    with CSV_PATH.open("w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(file, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(kept)
        writer.writerows(new_rows)

    print("Wrote", len(new_rows), "rows to", CSV_PATH)


if __name__ == "__main__":
    main()
