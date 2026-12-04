"""
Greedy maximal coverage: with a budget of p stations, cover as much weight as possible.

Owner: Anatoly  ·  Course topic: lecture 11 (greedy algorithms)

Problem
    Input:  ids, candidates, dist_of, T   (as in set_cover.py)
            p        number of stations the budget allows
            weight   weight[v] for every neighborhood, usually its population;
                     use population × vulnerability to cover the most vulnerable residents
    Output: p chosen sites

Design
    p times, add the site that covers the most newly covered weight.
    If no site adds any new coverage, the remaining stations go to the candidate closest to
    the worst-served neighborhood, so the budget is never wasted.

Time complexity
    Each pick checks k sites against n neighborhoods: O(k · n). Total O(p · k · n).

Quality
    Coverage is a monotone submodular function, so greedy always covers at least
    (1 − 1/e) ≈ 63% of the weight the best p stations could cover.
"""

from typing import Sequence

from .set_cover import DistOf


def covered_weight(stations: Sequence[int], ids: Sequence[int], dist_of: DistOf, T: float, weight: Sequence[float]) -> float:
    """Total weight of neighborhoods within T of at least one station. O(p · n)."""
    rows = [dist_of(s) for s in stations]
    return sum(weight[v] for v in ids if any(row[v] <= T for row in rows))


def greedy_max_coverage(
    ids: Sequence[int],
    candidates: Sequence[int],
    dist_of: DistOf,
    T: float,
    p: int,
    weight: Sequence[float],
) -> list[int]:
    covered = {v: False for v in ids}
    resp = {v: float("inf") for v in ids}  # current response time, used only for the fallback
    stations: list[int] = []

    for _ in range(min(p, len(candidates))):
        best, best_gain = None, -1.0
        for s in candidates:
            if s in stations:
                continue
            row = dist_of(s)
            gain = sum(weight[v] for v in ids if not covered[v] and row[v] <= T)
            if gain > best_gain:
                best, best_gain = s, gain

        if best_gain == 0 and stations:
            # Nothing new to cover: help the worst-served neighborhood instead.
            worst = max(ids, key=lambda v: resp[v])
            best = min((s for s in candidates if s not in stations), key=lambda s: dist_of(s)[worst])

        stations.append(best)
        row = dist_of(best)
        for v in ids:
            if row[v] <= T:
                covered[v] = True
            resp[v] = min(resp[v], row[v])

    return stations
