# Placement algorithms (Anatoly)

| File | Algorithm | Course topic | Time complexity |
| --- | --- | --- | --- |
| `set_cover.py` | Greedy set cover: fewest stations so everyone is within T | Lecture 11 | O(k · n · min(k, n)) |
| `max_coverage.py` | Greedy maximal coverage: best p stations by population (or vulnerable population) | Lecture 11 | O(p · k · n) |
| `tradeoff.py` | Efficiency–equity trade-off: weighted greedy + 1-swap improvement, curve over λ, Pareto points | Lecture 11 (novelty) | O(p · k · n log n) per pass |
| `kruskal_districts.py` | Kruskal MST cut into k population-balanced districts, one station each | Lecture 12 | O(E log E + k · n) |
| `brute_force.py` | Exact minimum set cover, for checking greedy on small maps | Verification | O(2^k · n) |

n = neighborhoods, k = candidate sites, p = stations, E = roads.

Every function takes `dist_of(s)`: the travel times from site `s` to every neighborhood.
In the app this comes from Bello's Dijkstra; the tests use a small local Dijkstra so they run on their own.

## Tests

From the repo root:

```
pip install pytest
pytest tests/test_placement.py -v
```

42 tests: the report's toy examples (greedy picks 3 stations where the optimum is 2; Kruskal splits a
6-node path into two districts), plus random maps checked against brute force and the
ln n + 1 (set cover) and 1 − 1/e (max coverage) guarantees.

## Findings worth putting in the report

- **Greedy set cover is not optimal:** the toy example needs 3 stations with greedy and 2 with brute force.
- **Stopping Kruskal at k components** (single linkage) chains into one giant district plus tiny ones,
  so the MST is cut at the most balanced edges instead.
- **Greedy alone failed the trade-off:** on some maps the "fairness" end (λ = 0) was less fair than the
  "coverage" end (λ = 1), because greedy commits to early picks and a single-worst-neighborhood score
  ties for most sites. Two fixes: score fairness by the worst 10% average, and add a 1-swap
  improvement step. After both, λ = 0 is fairest and λ = 1 covers the most on every test county.
