# Ambulance Station Placement Optimization

**CMPSC 463 — Design and Analysis of Algorithms, Project 2 · Penn State Abington**

A web app that decides where a county should put its ambulance stations so that as many people as possible
can be reached quickly, without leaving rural and vulnerable neighborhoods behind. It runs the course's
algorithms (greedy, graph search, shortest paths, minimum spanning trees, divide and conquer, sorting and
selection) on a generated county and on real data from **Montgomery County, Pennsylvania**.

## Report and demo video

- **Report:** [docs/CMPSC463_Project2_Report.pdf](docs/CMPSC463_Project2_Report.pdf) (also as [Word](docs/CMPSC463_Project2_Report.docx))
- **Demo video (2 min):** [youtu.be/WLeg0L8XnzA](https://youtu.be/WLeg0L8XnzA)

## Why it matters

In a cardiac arrest or a stroke, every minute counts. Where stations stand decides how long an ambulance takes
to arrive, and the slowest areas are often rural or low-income. This app shows those gaps on a map and finds
station placements that close them.

**What is new compared with a standard placement problem:**

- **Efficiency–equity trade-off curve:** instead of one answer, the app shows a range of plans from "cover the
  most people" to "help the worst-served areas most", and marks which plans are not beaten by any other (Pareto).
- **Vulnerability weighting:** older residents and people without health insurance count more when choosing stations.
- **Station closure resilience:** what happens if a station closes, and which areas lose coverage.
- **Real county:** Montgomery County's 594 Census block groups, real road network and its 40 real EMS stations.

## Team

| Member | Part |
| --- | --- |
| **Anatoly Barabanov** | Website (UI), greedy set cover, greedy maximal coverage, Kruskal districts, trade-off curve, brute-force check |
| **Bello** | County generator, BFS/DFS, Dijkstra with rush hour, greedy p-center, real Montgomery County data, vulnerability data, runtime experiments |
| **Alex Watson** | FastAPI server, heap-based dispatch simulation, hash coverage index, closest pair (divide and conquer), QuickSort, median-of-medians, station closure resilience |

## Quick start

Requires Python 3.11+ (tested with Python 3.13 on Windows). Run everything from the repository root.

```bash
python -m pip install -r requirements.txt
python -m pytest
```

**Open the website:** double-click `frontend/index.html`. It works without a server and without internet,
using built-in sample data and the real county data.

**Start the server** (Alex's FastAPI backend), which also serves the website:

```bash
uvicorn backend.api.main:app --reload
```

Then open **http://localhost:8000**. The badge in the header says **Connected to server**. Placement on generated counties then runs in Python,
and the Simulation tab can run the dispatch simulation and station-closure analysis on your own plan.

**Run Anatoly's algorithms on Bello's county:**

```bash
python -m scripts.run_together            # 8-minute target, 5 stations
python -m scripts.run_together 10 12      # 10-minute target, 12 stations
```

**Speed tests and website data** (after changing code or data):

```bash
python -m experiments.runtime              # Bello's algorithms (rewrites the CSV)
python -m experiments.runtime_placement    # Anatoly's algorithms (adds its rows to the same CSV)
python -m experiments.run_alex_runtime     # Alex's algorithms (adds its rows to the same CSV)
python -m scripts.make_results_data        # rebuilds frontend/data/results.js (about a minute)
```

More detail: [GRAPH_SETUP.md](GRAPH_SETUP.md) (Bello's graph algorithms and real data),
[frontend/README.md](frontend/README.md) (website), [backend/placement/README.md](backend/placement/README.md)
(placement algorithms).

## Website

| Tab | What it shows |
| --- | --- |
| Plan stations | Map of the county shaded by response time. Pick a goal and a method (optionally putting older and uninsured residents first), place stations, drag a station to any neighborhood, click a station to see the roads its ambulances take. Compare two plans side by side, export PNG or CSV. |
| How the algorithms work | A card for each algorithm with a small step-by-step example. |
| Simulation | Ambulance dispatch simulation: today's stations vs. our plan on the real county, and a live run on your own plan when the server is running. |
| Speed tests | Measured running times of every algorithm compared with its theoretical complexity. |
| Tests | Results of all automated tests. |
| Analysis | Today's real stations vs. our algorithms, city/suburb/countryside breakdown, trade-off curve, vulnerability weighting, which station matters most if one closes. |
| About | Project summary, team and data sources. |

Light and dark themes are included.

## Algorithms

| Algorithm | Used for | Complexity | Owner |
| --- | --- | --- | --- |
| BFS / DFS | Finding neighborhoods no road reaches | O(V + E) | Bello |
| Dijkstra (binary heap) | Travel times, normal and rush hour | O((V + E) log V) per source | Bello |
| Greedy p-center (farthest-first) | Lowest worst-case response time | O(p · n · m) | Bello |
| Greedy set cover | Fewest stations so everyone is within T minutes | O(m · n · k), ≤ (ln n + 1) × optimal | Anatoly |
| Greedy maximal coverage | Most people covered with p stations | O(p · m · n), ≥ (1 − 1/e) × optimal | Anatoly |
| Kruskal MST + union-find | Splitting the county into k service districts | O(E log E) | Anatoly |
| Weighted greedy + 1-swap | Efficiency–equity trade-off curve | O(p · m · n) per λ | Anatoly |
| Brute force | Exact answer on small maps to check the greedy results | O(C(m, p) · n) | Anatoly |
| Heap event simulation | Ambulance dispatch over time | O(E log E) | Alex |
| Hash coverage index | Fast "which stations reach this area" lookups | O(1) average | Alex |
| Closest pair (divide and conquer) | Stations placed too close together | O(n log n) | Alex |
| Randomized QuickSort | Ranking the slowest neighborhoods | O(n log n) expected | Alex |
| Median-of-medians | Median and percentile response times | O(n) | Alex |

(n = neighborhoods, m = candidate sites, p = stations, k = stations chosen, V/E = road graph nodes/edges.)

## Results on Montgomery County (8-minute target)

| Plan | Covered within 8 min | Average | Worst |
| --- | --- | --- | --- |
| Today's 40 real stations | 97.2% | 3.67 min | 10.01 min |
| 40 stations, greedy maximal coverage | 99.9% | 4.2 min | 8.9 min |

- Greedy set cover needs **28 stations** to reach everyone within 8 minutes.
- Rural coverage rises from **75.7%** today to **98.2%** with optimized stations.
- Vulnerability weighting matters when stations are scarce: with 5 stations it reaches 54.0% of older and uninsured
  residents instead of 50.8%, for 0.9 points less total coverage. It helped in 4 of 6 station budgets tested;
  greedy is approximate, so it is not guaranteed to win every time.
- Trade-off curve with 15 stations: from 85.2% covered / 10.4 min worst-10% average (fairest)
  to 93.8% / 13.0 min (most coverage), with 93.3% / 11.0 min as a strong middle plan.
- Station closure: closing the single most important station today (Volunteer Medical Service Corps of Lower Merion
  and Narberth) leaves 56,245 people outside 8 minutes; in the max-coverage plan the worst closure affects 38,277.
- Dispatch simulation: today's stations respond faster than the max-coverage plan (half of calls within 3.8 vs.
  5.0 min, one ambulance per station, a call every 5 minutes). Max coverage spreads stations to reach the edges,
  while today's stations sit near most calls: coverage and response time under load are different goals.

## Repository structure

```
backend/
  analysis/       Alex: heap simulation, hash coverage index, closest pair, QuickSort, median-of-medians, station closure
  api/            Alex: FastAPI server (main.py, analysis_service.py)
  graph/          Bello: generator, BFS/DFS, Dijkstra, p-center
  placement/      Anatoly: set cover, max coverage, Kruskal districts, trade-off, brute force
data/             Bello: real county scripts, raw and processed data, sample_map_500.json
experiments/      runtime experiments for everyone's algorithms, Bello's visualizations, results
frontend/         Anatoly: the website (HTML/CSS/JS, no build step)
scripts/          Anatoly: builds the website's data files, run_together.py
tests/            test_graph.py and test_real_county.py (Bello), test_placement.py (Anatoly),
                  test_analysis.py, test_analysis_service.py and test_api.py (Alex)
```

## Tests

```bash
python -m pytest
```

216 tests: 28 for the graph algorithms, 43 for the placement algorithms (including brute-force checks of the
greedy guarantees), 79 for the real county data, 55 for the simulation and analysis algorithms and 11 for the
server endpoints.

## Data sources

- U.S. Census Bureau, American Community Survey 2024 5-year estimates (B01003 population, B01001 age, B27010 health insurance)
- U.S. Census Bureau, TIGER/Line block group boundaries
- OpenStreetMap road network (via OSMnx)
- Montgomery County, PA, EMS station locations (county ArcGIS service)

Travel times are estimated from road speed limits, not from real ambulance trips.
