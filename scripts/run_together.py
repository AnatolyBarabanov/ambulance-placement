"""
Runs Anatoly's placement algorithms on Bello's county map and travel times.

    python -m scripts.run_together            (normal traffic, 8-minute target, 5 stations)
    python -m scripts.run_together 10 12      (T = 10 minutes, p = 12 stations)

Bello:   map (data/sample_map_500.json), BFS connectivity, Dijkstra travel times, greedy p-center
Anatoly: greedy set cover, greedy maximal coverage, Kruskal districts, efficiency-equity trade-off
"""

import json
import sys
import time

from backend.graph.dijkstra import dijkstra, travel_time_matrix
from backend.graph.pcenter import greedy_pcenter
from backend.graph.traversal import build_adjacency, bfs_components
from backend.placement import greedy_max_coverage, greedy_set_cover, kruskal_districts, tradeoff_curve

T = float(sys.argv[1]) if len(sys.argv) > 1 else 8
P = int(sys.argv[2]) if len(sys.argv) > 2 else 5

# ---- Bello's part: map, connectivity, travel times
county = json.load(open("data/sample_map_500.json", encoding="utf-8"))
adj = build_adjacency(county)
components = bfs_components(adj)
ids = sorted(components[0])  # neighborhoods reachable by road
reachable = set(ids)
candidates = [n["id"] for n in county["neighborhoods"] if n["is_candidate"] and n["id"] in reachable]
population = [n["population"] for n in county["neighborhoods"]]

start = time.perf_counter()
rows = travel_time_matrix(adj, candidates)
print(f"Map: {len(ids)} reachable neighborhoods, {len(candidates)} candidate sites, "
      f"{len(components)} road component(s). Dijkstra matrix: {time.perf_counter() - start:.2f}s\n")


def dist_of(site):
    """Travel times from a site to every neighborhood (Bello's Dijkstra)."""
    if site not in rows:
        rows[site] = dijkstra(adj, site)
    return rows[site]


def summary(name, stations, seconds):
    times = [min(dist_of(s)[v] for s in stations) for v in ids]
    total = sum(population[v] for v in ids)
    covered = sum(population[v] for v, t in zip(ids, times) if t <= T)
    print(f"{name:<26} {len(stations):>3} stations   {100 * covered / total:5.1f}% covered   "
          f"worst {max(times):5.1f} min   {seconds * 1000:7.1f} ms")


print(f"Target T = {T:g} min, p = {P} stations\n")

t = time.perf_counter(); stations, _ = greedy_set_cover(ids, candidates, dist_of, T)
summary("Greedy set cover (auto p)", stations, time.perf_counter() - t)

t = time.perf_counter(); stations = greedy_max_coverage(ids, candidates, dist_of, T, P, population)
summary("Greedy maximal coverage", stations, time.perf_counter() - t)

matrix = {c: {v: rows[c][v] for v in ids} for c in candidates}
t = time.perf_counter(); stations = greedy_pcenter(matrix, P)["selected_stations"]
summary("Greedy p-center (Bello)", stations, time.perf_counter() - t)

graph = {"nodes": county["neighborhoods"], "edges": county["roads"]}
t = time.perf_counter(); stations, _ = kruskal_districts(graph, ids, candidates, dist_of, P)
summary("Kruskal districts", stations, time.perf_counter() - t)

print("\nTrade-off curve (lambda 0 = fairest, 1 = most coverage).")
print("'best' = no other point has both more coverage and a lower worst-10% average.")
for point in tradeoff_curve(ids, candidates, dist_of, T, P, population):
    star = "  best" if point["pareto"] else ""
    print(f"  lambda {point['lam']:.1f}:  {point['covered_pct']:5.1f}% covered   "
          f"worst-10% avg {point['worst10_avg']:5.1f} min   worst {point['worst']:5.1f} min{star}")
