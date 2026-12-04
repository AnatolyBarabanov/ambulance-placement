"""
Efficiency–equity trade-off: a weighted greedy that blends coverage and worst-case time.

Owner: Anatoly  ·  Course topic: lecture 11 (greedy algorithms)  ·  Novelty addition

Problem
    Input:  ids, candidates, dist_of, T, p, weight   (as in max_coverage.py)
            lam   weight between the two goals, 0 ≤ lam ≤ 1
    Output: p chosen sites

Design
    Each pick adds the site with the highest score

        score(S ∪ {s}) = lam · covered_weight(S ∪ {s}) / total_weight
                       + (1 − lam) · (1 − tail_time(S ∪ {s}) / D)

    where tail_time is the AVERAGE response time of the worst 10% of neighborhoods and D is
    the longest finite travel time from any candidate (so both terms lie between 0 and 1).

    Why the worst 10% and not the single worst neighborhood: with the single maximum, most
    sites leave that one neighborhood unchanged, so their scores tie and greedy wastes picks
    (tests showed lam = 0 doing worse than lam = 1 on some maps). The tail average still
    measures fairness but changes whenever any badly served neighborhood improves.

    lam = 1  → pure coverage (behaves like greedy maximal coverage)
    lam = 0  → pure fairness (each pick shrinks the worst response time the most)

    Greedy commits to its early picks, so a 1-swap improvement step follows: try replacing
    each chosen station with each unused candidate, keep any swap that raises the score, and
    repeat until no swap helps (a local optimum). Without it, tests found maps where the
    lam = 0 placement was less fair than the lam = 1 placement.

    tradeoff_curve() runs lam = 0, 0.1, …, 1 and returns every placement with its metrics,
    so the Analysis tab can plot coverage against worst-case time.

Time complexity
    Each candidate is scored with the current response-time array: O(n) for coverage plus
    O(n log m) for the worst m = n/10 times (heapq.nlargest). One pick is O(k · n log n),
    greedy placement O(p · k · n log n). Each swap pass tries p · k swaps: O(p · k · n log n)
    per pass; passes are capped (max_passes), and in practice 2–5 are needed.
    The curve with m values of lam repeats this m times; marking Pareto points is O(m²).
"""

import heapq
from typing import Sequence

from .set_cover import DistOf

TAIL_SHARE = 0.10  # fairness looks at the worst 10% of neighborhoods


def tail_mean(times: Sequence[float], share: float = TAIL_SHARE) -> float:
    """Average of the largest `share` of the values (at least one value)."""
    m = max(1, int(len(times) * share))
    return sum(heapq.nlargest(m, times)) / m


def weighted_greedy(
    ids: Sequence[int],
    candidates: Sequence[int],
    dist_of: DistOf,
    T: float,
    p: int,
    weight: Sequence[float],
    lam: float,
    improve: bool = True,
    max_passes: int = 20,
) -> list[int]:
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be between 0 and 1")

    total = sum(weight[v] for v in ids)
    D = max((d for s in candidates for v in ids if (d := dist_of(s)[v]) != float("inf")), default=1.0) or 1.0
    ws = [weight[v] for v in ids]

    def score(resp: list[float]) -> float:
        covered = sum(w for w, r in zip(ws, resp) if r <= T)
        cov_term = covered / total if total else 0.0
        fair_term = 1.0 - min(tail_mean(resp), D) / D
        return lam * cov_term + (1.0 - lam) * fair_term

    def row(s: int) -> list[float]:
        d = dist_of(s)
        return [d[v] for v in ids]

    # ---- greedy construction
    resp = [float("inf")] * len(ids)
    stations: list[int] = []
    for _ in range(min(p, len(candidates))):
        best, best_score = None, float("-inf")
        for s in candidates:
            if s in stations:
                continue
            sc = score([min(a, b) for a, b in zip(resp, row(s))])  # response times if s were added
            if sc > best_score:
                best, best_score = s, sc
        stations.append(best)
        resp = [min(a, b) for a, b in zip(resp, row(best))]

    if not improve or len(stations) < 1:
        return stations

    # ---- 1-swap improvement (local search on the same score)
    current = score(resp)
    for _ in range(max_passes):
        improved = False
        for i in range(len(stations)):
            others = [row(s) for j, s in enumerate(stations) if j != i]
            without_i = [min(col) for col in zip(*others)] if others else [float("inf")] * len(ids)
            for s in candidates:
                if s in stations:
                    continue
                sc = score([min(a, b) for a, b in zip(without_i, row(s))])
                if sc > current + 1e-12:
                    stations[i], current, improved = s, sc, True
                    break
            if improved:
                break
        if not improved:
            break

    return stations


def tradeoff_curve(
    ids: Sequence[int],
    candidates: Sequence[int],
    dist_of: DistOf,
    T: float,
    p: int,
    weight: Sequence[float],
    steps: int = 11,
) -> list[dict]:
    """One placement per lam in 0, 1/(steps−1), …, 1, with coverage %, worst-10% average and worst time."""
    total = sum(weight[v] for v in ids)
    curve = []
    for i in range(steps):
        lam = i / (steps - 1)
        stations = weighted_greedy(ids, candidates, dist_of, T, p, weight, lam)
        resp = [min(dist_of(s)[v] for s in stations) for v in ids]
        covered = sum(weight[v] for v, r in zip(ids, resp) if r <= T)
        curve.append({
            "lam": round(lam, 3),
            "stations": stations,
            "covered_pct": 100 * covered / total if total else 0.0,
            "worst10_avg": tail_mean(resp),
            "worst": max(resp),
        })
    mark_pareto(curve)
    return curve


def mark_pareto(curve: list[dict]) -> None:
    """Flag each point that no other point beats on both goals (higher coverage AND a lower
    worst-10% average). Greedy + swaps is a heuristic, so a middle lam can land on a slightly
    dominated placement; the chart highlights only the Pareto-optimal points. O(m²)."""
    for a in curve:
        a["pareto"] = not any(
            b["covered_pct"] >= a["covered_pct"] and b["worst10_avg"] <= a["worst10_avg"]
            and (b["covered_pct"] > a["covered_pct"] or b["worst10_avg"] < a["worst10_avg"])
            for b in curve
        )
