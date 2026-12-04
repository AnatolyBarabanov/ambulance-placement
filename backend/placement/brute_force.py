"""
Exact minimum set cover by brute force — used only to check greedy on small maps.

Owner: Anatoly  ·  Purpose: verification (report section 5)

Problem
    Input:  ids, candidates, dist_of, T   (as in set_cover.py)
    Output: a smallest set of sites covering every coverable neighborhood

Design
    Try all subsets of size 1, then size 2, and so on; return the first subset that covers
    everything greedy could cover. Neighborhoods no site can reach are ignored, as in greedy.

Time complexity
    Up to 2^k subsets, each checked in O(n): O(2^k · n). Only practical for k ≤ ~15,
    which is exactly why the greedy algorithms are needed on real maps.
"""

from itertools import combinations
from typing import Sequence

from .set_cover import DistOf, coverage_sets


def exact_set_cover(ids: Sequence[int], candidates: Sequence[int], dist_of: DistOf, T: float, max_k: int = 15) -> list[int]:
    if len(candidates) > max_k:
        raise ValueError(f"brute force is limited to {max_k} candidate sites (got {len(candidates)})")
    cover = coverage_sets(ids, candidates, dist_of, T)
    goal = set().union(*cover.values()) if cover else set()
    if not goal:
        return []
    for size in range(1, len(candidates) + 1):
        for subset in combinations(candidates, size):
            if set().union(*(cover[s] for s in subset)) >= goal:
                return list(subset)
    return list(candidates)
