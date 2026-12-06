"""
Speed tests for Anatoly's placement algorithms.

Run from the repository root, AFTER Bello's experiments/runtime.py (his script rewrites the
whole CSV; this one only replaces its own rows):

    python -m experiments.runtime_placement

Uses the same county sizes, seed and station budget as Bello's runtime.py, so all algorithms
are measured on the same maps. Travel times are computed BEFORE timing (Dijkstra is Bello's
algorithm and is measured separately), so each number is the placement algorithm alone.

Theoretical growth used for comparison (n neighborhoods, E roads, k candidates, p stations):
    Greedy Set Cover          k · n · s       (s = stations it ends up choosing)
    Greedy Max Coverage       p · k · n
    Kruskal Districts         E log E + n · k (sort the roads, then one station per district)
    Trade-off (one lambda)    p · k · n log n (greedy picks; the swap step repeats similar passes)
"""

import csv
import math
import statistics
import time

from backend.graph.dijkstra import dijkstra, travel_time_matrix
from backend.graph.generator import generate_map
from backend.graph.traversal import bfs_components, build_adjacency
from backend.placement import greedy_max_coverage, greedy_set_cover, kruskal_districts, weighted_greedy

MAP_SIZES = [50, 100, 200, 400, 800]   # same as Bello's runtime.py
SEED = 42
STATION_BUDGET = 10
T = 8
REPEATS = {"Greedy Set Cover": 10, "Greedy Max Coverage": 10, "Kruskal Districts": 10, "Trade-off (one lambda)": 3}
CSV_PATH = "experiments/results/runtime_results.csv"
FIELDS = ["algorithm", "neighborhoods", "roads", "candidates", "stations", "repeats",
          "mean_ms", "median_ms", "min_ms", "max_ms", "std_ms", "theoretical_growth"]


def measure(function, repeats):
    function()  # warm-up
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        function()
        times.append((time.perf_counter() - start) * 1000)
    return {
        "mean_ms": statistics.mean(times),
        "median_ms": statistics.median(times),
        "min_ms": min(times),
        "max_ms": max(times),
        "std_ms": statistics.stdev(times) if len(times) > 1 else 0.0,
    }


def run():
    rows = []
    for n in MAP_SIZES:
        county = generate_map(n, SEED)
        adj = build_adjacency(county)
        main = max(bfs_components(adj), key=len)
        ids = sorted(main)
        candidates = [v["id"] for v in county["neighborhoods"] if v["is_candidate"] and v["id"] in main]
        population = [v["population"] for v in county["neighborhoods"]]
        matrix = travel_time_matrix(adj, candidates)  # not timed

        def dist_of(site, matrix=matrix, adj=adj):
            # Kruskal may need a non-candidate site when a district has no candidate;
            # it is computed once during the warm-up run, so timed runs only look it up.
            if site not in matrix:
                matrix[site] = dijkstra(adj, site)
            return matrix[site]

        graph = {"nodes": county["neighborhoods"], "edges": county["roads"]}

        v, e, k, p = len(ids), len(county["roads"]), len(candidates), min(STATION_BUDGET, len(candidates))
        chosen = len(greedy_set_cover(ids, candidates, dist_of, T)[0])

        tests = {
            "Greedy Set Cover": (lambda: greedy_set_cover(ids, candidates, dist_of, T), k * v * chosen),
            "Greedy Max Coverage": (lambda: greedy_max_coverage(ids, candidates, dist_of, T, p, population), p * k * v),
            "Kruskal Districts": (lambda: kruskal_districts(graph, ids, candidates, dist_of, p), e * math.log2(e) + v * k),
            "Trade-off (one lambda)": (lambda: weighted_greedy(ids, candidates, dist_of, T, p, population, 0.5),
                                       p * k * v * math.log2(v)),
        }
        print(f"\nCounty size {n}: {v} neighborhoods, {e} roads, {k} candidates")
        for name, (function, growth) in tests.items():
            stats = measure(function, REPEATS[name])
            rows.append({"algorithm": name, "neighborhoods": n, "roads": e, "candidates": k,
                         "stations": chosen if name == "Greedy Set Cover" else p,
                         "repeats": REPEATS[name], **stats, "theoretical_growth": growth})
            print(f"  {name:<24} median {stats['median_ms']:9.2f} ms")
    return rows


def save(rows):
    """Keep Bello's rows, replace any old rows of these algorithms."""
    mine = {r["algorithm"] for r in rows}
    with open(CSV_PATH, encoding="utf-8-sig") as f:
        kept = [r for r in csv.DictReader(f) if r["algorithm"] not in mine]
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(kept + rows)
    print(f"\nSaved {len(rows)} rows to {CSV_PATH} (kept {len(kept)} of Bello's rows)")


if __name__ == "__main__":
    save(run())
