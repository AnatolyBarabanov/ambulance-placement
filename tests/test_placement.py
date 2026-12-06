"""
Tests for backend/placement (owner: Anatoly).

Part 1 — the toy examples from the report (hand-verified, report section 5).
Part 2 — random small maps, checked against brute force and the algorithms' guarantees.

Run from the repo root:  pytest tests/test_placement.py -v
"""

import heapq
import math
import random

import pytest

from backend.placement import (
    covered_weight,
    exact_set_cover,
    greedy_max_coverage,
    greedy_set_cover,
    kruskal_districts,
    kruskal_mst,
    tradeoff_curve,
    weighted_greedy,
)

INF = float("inf")


# ---------------------------------------------------------------- helpers
def dist_from_cover(cover: dict[int, set[int]], n: int):
    """Travel times where a site reaches its coverage set in 0 min and everything else in 99."""
    return lambda s: [0 if v in cover[s] else 99 for v in range(n)]


def dijkstra(adj, src):
    """Small local Dijkstra so these tests don't depend on Bello's module."""
    dist = [INF] * len(adj)
    dist[src] = 0
    heap = [(0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(heap, (dist[v], v))
    return dist


def random_map(n: int, seed: int):
    """Random connected road graph on n neighborhoods (each linked to its 3 nearest)."""
    rng = random.Random(seed)
    nodes = [{"id": i, "x": rng.uniform(0, 100), "y": rng.uniform(0, 100), "population": rng.randint(50, 5000)} for i in range(n)]
    edges, seen = [], set()
    for a in nodes:
        near = sorted(nodes, key=lambda b: (a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2)[1:4]
        for b in near:
            key = frozenset((a["id"], b["id"]))
            if key not in seen:
                seen.add(key)
                m = math.dist((a["x"], a["y"]), (b["x"], b["y"])) / 3
                edges.append({"u": a["id"], "v": b["id"], "minutes": m, "rush_minutes": m * 1.5})
    for i in range(n - 1):  # a chain guarantees connectivity
        key = frozenset((i, i + 1))
        if key not in seen:
            seen.add(key)
            m = math.dist((nodes[i]["x"], nodes[i]["y"]), (nodes[i + 1]["x"], nodes[i + 1]["y"])) / 3
            edges.append({"u": i, "v": i + 1, "minutes": m, "rush_minutes": m * 1.5})
    adj = [[] for _ in range(n)]
    for e in edges:
        adj[e["u"]].append((e["v"], e["minutes"]))
        adj[e["v"]].append((e["u"], e["minutes"]))
    rows = {}

    def dist_of(s):
        if s not in rows:
            rows[s] = dijkstra(adj, s)
        return rows[s]

    return {"nodes": nodes, "edges": edges}, dist_of


# ---------------------------------------------------------------- part 1: toy examples
# Neighborhoods A..F = 0..5. Four candidate sites with these coverage sets:
A, B, C, D, E, F = range(6)
TOY_COVER = {
    10: {A, B, D},
    11: {A, B, C},
    12: {B, C, F},
    13: {D, E, F},
}
TOY_DIST = lambda s: [0 if v in TOY_COVER[s] else 99 for v in range(6)]  # noqa: E731
TOY_IDS = list(range(6))
TOY_SITES = [10, 11, 12, 13]


def test_toy_greedy_set_cover_picks_three():
    # Pick 1: all sites cover 3 → tie → site 10 {A,B,D}. Uncovered {C,E,F}.
    # Pick 2: site 12 covers {C,F}, site 13 covers {E,F} → tie → site 12. Uncovered {E}.
    # Pick 3: site 13.
    stations, not_coverable = greedy_set_cover(TOY_IDS, TOY_SITES, TOY_DIST, T=8)
    assert stations == [10, 12, 13]
    assert not_coverable == []


def test_toy_brute_force_finds_two():
    # Optimal: {A,B,C} + {D,E,F} = sites 11 and 13 → greedy is not optimal here.
    assert exact_set_cover(TOY_IDS, TOY_SITES, TOY_DIST, T=8) == [11, 13]


def test_toy_max_coverage_follows_population():
    population = [100, 100, 100, 5000, 5000, 100]  # D and E are the big neighborhoods
    # With p = 1, only site 13 reaches both D and E.
    assert greedy_max_coverage(TOY_IDS, TOY_SITES, TOY_DIST, 8, 1, population) == [13]
    # With equal populations every site covers 3, so the tie goes to the first site.
    assert greedy_max_coverage(TOY_IDS, TOY_SITES, TOY_DIST, 8, 1, [1] * 6) == [10]


def test_toy_vulnerability_weighting_changes_the_pick():
    # Same people everywhere, but C and F are mostly older or uninsured residents.
    population = [1000] * 6
    vulnerability = [0.05, 0.05, 0.40, 0.05, 0.05, 0.40]
    vulnerable = [pop * vul for pop, vul in zip(population, vulnerability)]
    # Counting everyone: every site covers 3000 people, the tie goes to site 10 {A,B,D}.
    assert greedy_max_coverage(TOY_IDS, TOY_SITES, TOY_DIST, 8, 1, population) == [10]
    # Counting vulnerable residents: site 12 {B,C,F} reaches 50+400+400 = 850, the most.
    assert greedy_max_coverage(TOY_IDS, TOY_SITES, TOY_DIST, 8, 1, vulnerable) == [12]


def test_toy_set_cover_reports_unreachable():
    cover = {10: {0, 1}, 11: {1, 2}}
    stations, not_coverable = greedy_set_cover([0, 1, 2, 3], [10, 11], dist_from_cover(cover, 4), T=8)
    assert set(stations) == {10, 11}
    assert not_coverable == [3]


def test_toy_kruskal_two_districts():
    # Path 0-1-2 (cheap) — expensive link — 3-4-5 (cheap); equal populations.
    # The MST keeps the expensive link 2-3; the balanced cut removes it → {0,1,2} and {3,4,5}.
    edges = [
        {"u": 0, "v": 1, "minutes": 1, "rush_minutes": 1},
        {"u": 1, "v": 2, "minutes": 1, "rush_minutes": 1},
        {"u": 2, "v": 3, "minutes": 10, "rush_minutes": 10},
        {"u": 3, "v": 4, "minutes": 1, "rush_minutes": 1},
        {"u": 4, "v": 5, "minutes": 1, "rush_minutes": 1},
        {"u": 0, "v": 2, "minutes": 3, "rush_minutes": 3},  # not in the MST
    ]
    graph = {"nodes": [{"id": i, "population": 100} for i in range(6)], "edges": edges}
    adj = [[] for _ in range(6)]
    for e in edges:
        adj[e["u"]].append((e["v"], e["minutes"]))
        adj[e["v"]].append((e["u"], e["minutes"]))
    dist_of = lambda s: dijkstra(adj, s)  # noqa: E731

    tree = kruskal_mst(list(range(6)), edges)
    assert sorted((min(u, v), max(u, v)) for u, v, _ in tree) == [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]

    stations, district_of = kruskal_districts(graph, list(range(6)), list(range(6)), dist_of, k=2)
    assert district_of[0] == district_of[1] == district_of[2]
    assert district_of[3] == district_of[4] == district_of[5]
    assert district_of[0] != district_of[3]
    assert sorted(stations) == [1, 4]  # the middle of each path minimizes the worst travel time


# ---------------------------------------------------------------- part 2: random maps
@pytest.mark.parametrize("seed", range(10))
def test_set_cover_covers_everything_and_is_close_to_optimal(seed):
    graph, dist_of = random_map(30, seed)
    ids = list(range(30))
    candidates = random.Random(seed).sample(ids, 10)
    T = 15
    stations, not_coverable = greedy_set_cover(ids, candidates, dist_of, T)
    reachable = [v for v in ids if v not in not_coverable]
    assert all(min(dist_of(s)[v] for s in stations) <= T for v in reachable)

    optimal = exact_set_cover(ids, candidates, dist_of, T)
    assert len(optimal) <= len(stations) <= len(optimal) * (math.log(30) + 1)


@pytest.mark.parametrize("seed", range(10))
def test_max_coverage_meets_the_63_percent_guarantee(seed):
    graph, dist_of = random_map(25, seed)
    ids = list(range(25))
    candidates = random.Random(seed).sample(ids, 9)
    population = [node["population"] for node in graph["nodes"]]
    T, p = 12, 3

    greedy = covered_weight(greedy_max_coverage(ids, candidates, dist_of, T, p, population), ids, dist_of, T, population)
    from itertools import combinations

    best = max(covered_weight(c, ids, dist_of, T, population) for c in combinations(candidates, p))
    assert greedy >= (1 - 1 / math.e) * best - 1e-9


@pytest.mark.parametrize("seed", range(10))
def test_tradeoff_endpoints(seed):
    graph, dist_of = random_map(40, seed)
    ids = list(range(40))
    candidates = random.Random(seed).sample(ids, 12)
    population = [node["population"] for node in graph["nodes"]]
    T, p = 12, 4

    # Without the swap step, lam = 1 is pure coverage greedy: same coverage as greedy maximal coverage
    full_cov = weighted_greedy(ids, candidates, dist_of, T, p, population, lam=1.0, improve=False)
    max_cov = greedy_max_coverage(ids, candidates, dist_of, T, p, population)
    assert covered_weight(full_cov, ids, dist_of, T, population) == pytest.approx(covered_weight(max_cov, ids, dist_of, T, population))
    # The swap step can only improve it
    improved = weighted_greedy(ids, candidates, dist_of, T, p, population, lam=1.0)
    assert covered_weight(improved, ids, dist_of, T, population) >= covered_weight(max_cov, ids, dist_of, T, population) - 1e-9

    curve = tradeoff_curve(ids, candidates, dist_of, T, p, population)
    assert [pt["lam"] for pt in curve] == [i / 10 for i in range(11)]
    # Each end wins on its own goal: lam = 1 covers at least as much, lam = 0 serves the
    # worst-off 10% at least as well. (Greedy has no guarantee on the single worst value.)
    assert curve[-1]["covered_pct"] >= curve[0]["covered_pct"] - 1e-9
    assert curve[0]["worst10_avg"] <= curve[-1]["worst10_avg"] + 1e-9


@pytest.mark.parametrize("seed", range(5))
def test_kruskal_districts_partition(seed):
    graph, dist_of = random_map(60, seed)
    ids = list(range(60))
    candidates = ids[::4]
    stations, district_of = kruskal_districts(graph, ids, candidates, dist_of, k=5)
    assert set(district_of) == set(ids)
    assert len(set(district_of.values())) == 5
    assert len(stations) == 5
    for s in stations:  # every station sits inside the district it serves
        assert s in district_of


def test_pareto_marking():
    from backend.placement.tradeoff import mark_pareto

    curve = [
        {"covered_pct": 80, "worst10_avg": 8},   # best fairness → Pareto
        {"covered_pct": 90, "worst10_avg": 9},   # Pareto
        {"covered_pct": 85, "worst10_avg": 10},  # beaten by the 90 / 9 point → not Pareto
        {"covered_pct": 95, "worst10_avg": 11},  # best coverage → Pareto
    ]
    mark_pareto(curve)
    assert [pt["pareto"] for pt in curve] == [True, True, False, True]


def test_weighted_greedy_rejects_bad_lambda():
    with pytest.raises(ValueError):
        weighted_greedy(TOY_IDS, TOY_SITES, TOY_DIST, 8, 1, [1] * 6, lam=1.5)
