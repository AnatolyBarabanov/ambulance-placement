"""
Greedy set cover: the fewest stations so every neighborhood is within T minutes of one.

Owner: Anatoly  ·  Course topic: lecture 11 (greedy algorithms)

Problem
    Input:  ids         neighborhoods to serve (n of them)
            candidates  possible station sites (k of them)
            dist_of(s)  travel times from site s to every neighborhood (list indexed by id)
            T           response-time target in minutes
    Output: (stations, not_coverable)
            stations       chosen sites, in the order greedy picked them
            not_coverable  neighborhoods that no candidate reaches within T

Design
    Coverage set C(s) = neighborhoods within T minutes of site s.
    While some coverable neighborhood is uncovered, add the site that covers the most
    uncovered neighborhoods. Ties go to the site that appears first in `candidates`.

Time complexity
    Building the coverage sets: O(k · n).
    Each pick scans every site's coverage set: O(k · n). At most min(k, n) picks.
    Total: O(k · n · min(k, n)).

Quality
    Greedy uses at most H(n) ≤ ln n + 1 times the optimal number of stations.
    It is NOT always optimal (see tests/test_placement.py for a 3-vs-2 example).
"""

from typing import Callable, Sequence

DistOf = Callable[[int], Sequence[float]]


def coverage_sets(ids: Sequence[int], candidates: Sequence[int], dist_of: DistOf, T: float) -> dict[int, set[int]]:
    """C(s) for every candidate site s. O(k · n)."""
    return {s: {v for v in ids if dist_of(s)[v] <= T} for s in candidates}


def greedy_set_cover(
    ids: Sequence[int], candidates: Sequence[int], dist_of: DistOf, T: float
) -> tuple[list[int], list[int]]:
    cover = coverage_sets(ids, candidates, dist_of, T)
    coverable = set().union(*cover.values()) if cover else set()
    uncovered = set(coverable)
    stations: list[int] = []

    while uncovered:
        best, best_gain = None, 0
        for s in candidates:
            gain = len(cover[s] & uncovered)
            if gain > best_gain:  # strict ">" keeps the first site on ties
                best, best_gain = s, gain
        if best is None:
            break
        stations.append(best)
        uncovered -= cover[best]

    not_coverable = [v for v in ids if v not in coverable]
    return stations, not_coverable
