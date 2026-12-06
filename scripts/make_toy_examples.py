"""
Builds frontend/js/toy-examples.js (data for the Algorithms tab): algorithm cards + exact step-by-step toy examples.
Every step is computed by running the algorithm, so the viewer can't disagree with the code.
"""
import heapq, json, math

OUT = "frontend/js/toy-examples.js"  # run from the repo root: python scripts/make_toy_examples.py
ALGS = []


def card(**kw):
    ALGS.append(kw)


# ------------------------------------------------------------------ 1. Greedy set cover
N = "ABCDEF"
SITES = {"S1": "ABD", "S2": "ABC", "S3": "BCF", "S4": "DEF"}
steps, uncovered, chosen = [], set(N), []
cols = ["Site", "Covers", "New neighborhoods covered"]


def sc_rows():
    return [[s, " ".join(c), " ".join(x for x in c if x in uncovered) or "—"] for s, c in SITES.items()]


steps.append(dict(text="Each site covers the neighborhoods it reaches within T minutes. Goal: cover A–F with as few sites as possible. Nothing is covered yet.",
                  columns=cols, rows=sc_rows(), hi=[], done=[]))
while uncovered:
    best = max(SITES, key=lambda s: (len(set(SITES[s]) & uncovered), -list(SITES).index(s)))
    gain = sorted(set(SITES[best]) & uncovered)
    ties = [s for s in SITES if s != best and len(set(SITES[s]) & uncovered) == len(gain)]
    rows_before = sc_rows()
    chosen.append(best)
    uncovered -= set(SITES[best])
    tie_txt = f" ({', '.join(ties)} {'ties' if len(ties) == 1 else 'tie'}; the first site wins)" if ties else ""
    left = " ".join(sorted(uncovered)) or "none"
    steps.append(dict(text=f"Pick {best}: it covers the most uncovered neighborhoods ({', '.join(gain)}){tie_txt}. Still uncovered: {left}.",
                      columns=cols, rows=rows_before, hi=[list(SITES).index(best)], done=[list(SITES).index(s) for s in chosen[:-1]]))
steps.append(dict(text=f"Greedy used {len(chosen)} stations: {', '.join(chosen)}. Brute force finds that S2 + S4 cover everything with only 2, so greedy is not always optimal (but it is never worse than ln n + 1 times the optimum).",
                  columns=["Site", "Covers", "Greedy", "Optimal"],
                  rows=[[s, " ".join(c), "✓" if s in chosen else "", "✓" if s in ("S2", "S4") else ""] for s, c in SITES.items()],
                  hi=[1, 3], done=[]))
card(id="setcover", name="Greedy set cover", owner="Anatoly", lecture="Lecture 11 · Greedy",
     problem="Find the fewest stations so every neighborhood is reached within T minutes.",
     input="Neighborhoods, candidate sites, travel times, target T",
     output="Chosen stations; neighborhoods no site can reach",
     design="Repeatedly add the site that covers the most still-uncovered neighborhoods.",
     complexity="O(k · n · min(k, n))", file="backend/placement/set_cover.py",
     example=dict(title="6 neighborhoods (A–F), 4 candidate sites", kind="table", steps=steps))

# ------------------------------------------------------------------ 2. Greedy maximal coverage
POP = dict(A=100, B=100, C=100, D=5000, E=5000, F=100)
rows = [[s, " ".join(c), f"{sum(POP[x] for x in c):,}"] for s, c in SITES.items()]
best = max(SITES, key=lambda s: sum(POP[x] for x in SITES[s]))
steps = [
    dict(text="Same sites as set cover, but now the budget is p = 1 station and each neighborhood has a population. D and E are large (5,000 people each).",
         columns=["Neighborhood", *N], rows=[["Population", *[f"{POP[x]:,}" for x in N]]], hi=[], done=[]),
    dict(text="For every site, add up the population it would newly cover.",
         columns=["Site", "Covers", "People covered"], rows=rows, hi=[], done=[]),
    dict(text=f"Pick {best}: it covers {rows[list(SITES).index(best)][2]} people. With equal populations every site covers 3 neighborhoods and the tie would go to S1, so weighting by population changes the answer.",
         columns=["Site", "Covers", "People covered"], rows=rows, hi=[list(SITES).index(best)], done=[]),
]
card(id="maxcover", name="Greedy maximal coverage", owner="Anatoly", lecture="Lecture 11 · Greedy",
     problem="With exactly p stations, reach as many people (or vulnerable residents) as possible within T.",
     input="Neighborhoods with population, candidate sites, travel times, T, budget p",
     output="p chosen stations",
     design="p times, add the site that covers the most newly covered people.",
     complexity="O(p · k · n); always ≥ 63% (1 − 1/e) of the best possible coverage", file="backend/placement/max_coverage.py",
     example=dict(title="Same 4 sites, p = 1, weighted by population", kind="table", steps=steps))

# ------------------------------------------------------------------ 3. Efficiency–equity trade-off
TT = {"S1 (town centre)": dict(A=2, B=3, C=4, R=20), "S2 (between town and farm)": dict(A=9, B=9, C=6, R=9)}
P2 = dict(A=4000, B=4000, C=3000, R=200)
T, D = 8, 20
tot = sum(P2.values())
info = {}
for s, t in TT.items():
    cov = sum(P2[v] for v in t if t[v] <= T) / tot
    worst = max(t.values())
    info[s] = (cov, worst, 1 - worst / D)
cols = ["Site", "Covered within 8 min", "Worst time", "Score"]
steps = [dict(text="Town neighborhoods A, B, C (11,000 people) and a farm area R (200 people). One station. S1 is fast for the town but 20 min from R; S2 is 6–9 min from everyone.",
              columns=["Site", "A", "B", "C", "R (farm)"], rows=[[s, *[f"{t[v]} min" for v in "ABCR"]] for s, t in TT.items()], hi=[], done=[])]
for lam in (0.0, 0.5, 1.0):
    sc = {s: lam * c + (1 - lam) * f for s, (c, w, f) in info.items()}
    win = max(sc, key=sc.get)
    steps.append(dict(text=f"λ = {lam:g}: score = λ × coverage + (1 − λ) × fairness. "
                      + ("Only fairness counts, so S2 wins: nobody waits more than 9 min." if lam == 0 else
                         "Coverage counts fully, so S1 wins: 98% of people reached in time." if lam == 1 else
                         f"Both count; {win.split()[0]} scores higher."),
                      columns=cols, rows=[[s, f"{100 * c:.1f}%", f"{w} min", f"{sc[s]:.3f}"] for s, (c, w, f) in info.items()],
                      hi=[list(TT).index(win)], done=[]))
cross = info["S2 (between town and farm)"][2] / (info["S1 (town centre)"][0] - info["S2 (between town and farm)"][0] + info["S2 (between town and farm)"][2])
steps.append(dict(text=f"The choice flips at about λ = {cross:.2f}. Plotting every λ gives the trade-off curve on the Analysis tab, so the county sees what each extra % of coverage costs the farm area.",
                  columns=cols, rows=[[s, f"{100 * c:.1f}%", f"{w} min", "—"] for s, (c, w, f) in info.items()], hi=[], done=[]))
card(id="tradeoff", name="Efficiency–equity trade-off", owner="Anatoly", lecture="Lecture 11 · Greedy (novelty)",
     problem="Show the whole range between 'reach the most people' and 'help the worst-off areas'.",
     input="Same as maximal coverage, plus a weight λ between 0 and 1",
     output="One placement per λ = 0, 0.1, …, 1, with the best (Pareto) points marked",
     design="Greedy on λ × coverage + (1 − λ) × fairness (worst-10% average), then swap stations while the score improves.",
     complexity="O(p · k · n log n) per pass", file="backend/placement/tradeoff.py",
     example=dict(title="Town vs. farm, one station, three values of λ", kind="table", steps=steps))

# ------------------------------------------------------------------ 4. Kruskal districts
KN = [dict(id=i, label=str(i), x=x, y=y) for i, (x, y) in enumerate([(10, 40), (25, 15), (40, 40), (60, 40), (75, 15), (90, 40)])]
KE = [(0, 1, 1), (1, 2, 1), (2, 3, 10), (3, 4, 1), (4, 5, 1), (0, 2, 3)]
graph = dict(nodes=KN, edges=[dict(u=u, v=v, w=w) for u, v, w in KE])
parent = list(range(6))


def find(x):
    while parent[x] != x:
        x = parent[x]
    return x


steps, done_e, skip_e = [], [], []
order = sorted(KE, key=lambda e: e[2])
steps.append(dict(text="6 neighborhoods, 100 people each. Kruskal sorts the roads by travel time: "
                  + ", ".join(f"{u}–{v} ({w})" for u, v, w in order) + ". Goal: k = 2 districts.", hiEdges=[], doneEdges=[], skipEdges=[]))
for u, v, w in order:
    if find(u) != find(v):
        parent[find(u)] = find(v)
        done_e.append([u, v])
        steps.append(dict(text=f"Road {u}–{v} ({w} min) joins two separate groups → add it to the tree.",
                          hiEdges=[[u, v]], doneEdges=done_e[:-1], skipEdges=list(skip_e)))
    else:
        skip_e.append([u, v])
        steps.append(dict(text=f"Road {u}–{v} ({w} min) would make a loop ({u} and {v} are already connected) → skip it.",
                          hiEdges=[], doneEdges=list(done_e), skipEdges=list(skip_e), badEdges=[[u, v]]))
steps.append(dict(text="The minimum spanning tree is done: 5 roads connecting all 6 neighborhoods.", hiEdges=[], doneEdges=list(done_e), skipEdges=list(skip_e)))
steps.append(dict(text="Cut the tree once (k − 1 = 1) at the road that splits the 600 people most evenly: removing 2–3 gives 300 + 300.",
                  hiEdges=[], doneEdges=[e for e in done_e if e != [2, 3]], skipEdges=list(skip_e), badEdges=[[2, 3]],
                  groups={0: 0, 1: 0, 2: 0, 3: 1, 4: 1, 5: 1}))
steps.append(dict(text="Each district gets the site with the smallest worst travel time inside it: 1 and 4 (the middle of each group, at most 1 min from every neighbor).",
                  hiEdges=[], doneEdges=[e for e in done_e if e != [2, 3]], skipEdges=list(skip_e),
                  groups={0: 0, 1: 0, 2: 0, 3: 1, 4: 1, 5: 1}, stations=[1, 4]))
card(id="kruskal", name="Kruskal service districts", owner="Anatoly", lecture="Lecture 12 · Minimum spanning tree",
     problem="Divide the county into k districts of nearby neighborhoods, one station each.",
     input="Road graph with travel times, number of districts k",
     output="A district for every neighborhood and one station per district",
     design="Kruskal's MST (sort roads, union-find), then cut the tree k − 1 times at the most population-balanced road.",
     complexity="O(E log E) + O(k · n)", file="backend/placement/kruskal_districts.py",
     example=dict(title="6 neighborhoods, k = 2", kind="graph", **graph, steps=steps))

# ------------------------------------------------------------------ 5. BFS components
BN = [dict(id=i, label=str(i), x=x, y=y) for i, (x, y) in
      [(1, (10, 30)), (2, (25, 12)), (3, (40, 30)), (4, (55, 12)), (5, (70, 30)), (6, (82, 50)), (7, (95, 30))]]
BE = [(1, 2), (2, 3), (3, 4), (4, 5), (1, 3), (6, 7)]
adj = {n["id"]: [] for n in BN}
for u, v in BE:
    adj[u].append(v); adj[v].append(u)
for k in adj:
    adj[k].sort()
steps, visited, comps = [], set(), []
steps.append(dict(text="7 neighborhoods. Which ones can reach each other by road? BFS explores outward from a start, using a queue.", hiNodes=[], doneNodes=[]))
for s in sorted(adj):
    if s in visited:
        continue
    q, comp = [s], []
    visited.add(s)
    steps.append(dict(text=f"Start a new group at {s}. Queue: [{s}].", hiNodes=[s], doneNodes=sorted(visited - {s}),
                      groups={v: i for i, c in enumerate(comps) for v in c}))
    while q:
        u = q.pop(0)
        comp.append(u)
        new = [v for v in adj[u] if v not in visited]
        for v in new:
            visited.add(v)
        q += new
        steps.append(dict(text=f"Take {u} from the queue; add its unvisited neighbors {new if new else '(none)'}. Queue: {q}.",
                          hiNodes=[u], doneNodes=sorted(visited - {u}), groups={v: i for i, c in enumerate(comps) for v in c}))
    comps.append(comp)
steps.append(dict(text=f"Done: {len(comps)} groups, {sorted(comps[0])} and {sorted(comps[1])}. Neighborhoods 6 and 7 can't be reached from the main road network, so the map marks them grey.",
                  hiNodes=[], doneNodes=[], groups={v: i for i, c in enumerate(comps) for v in c}))
card(id="bfs", name="BFS / DFS connectivity check", owner="Bello", lecture="Lecture 8 · BFS and DFS",
     problem="Find neighborhoods that can't be reached by road.",
     input="Road graph", output="Connected groups, largest first",
     design="BFS from each unvisited neighborhood with a queue; DFS does the same with a stack.",
     complexity="O(V + E)", file="backend/graph/traversal.py",
     example=dict(title="7 neighborhoods, one cut-off pair", kind="graph", nodes=BN, edges=[dict(u=u, v=v) for u, v in BE], steps=steps))

# ------------------------------------------------------------------ 6. Dijkstra
DN = [dict(id=c, label=c, x=x, y=y) for c, (x, y) in zip("ABCDE", [(10, 30), (40, 8), (40, 52), (70, 30), (95, 30)])]
DE = [("A", "B", 4), ("A", "C", 1), ("C", "B", 2), ("B", "D", 1), ("C", "D", 5), ("D", "E", 3)]
adj = {c: [] for c in "ABCDE"}
for u, v, w in DE:
    adj[u].append((v, w)); adj[v].append((u, w))
dist = {c: math.inf for c in "ABCDE"}
dist["A"] = 0
heap, final, steps = [(0, "A")], [], []
fmt = lambda: {c: ("∞" if dist[c] == math.inf else f"{dist[c]:g}") for c in dist}
steps.append(dict(text="Shortest travel time from A to everywhere. Start: A = 0, everything else = ∞. The heap holds (time, place) pairs.",
                  labels=fmt(), hiNodes=["A"], doneNodes=[]))
while heap:
    d, u = heapq.heappop(heap)
    if d > dist[u] or u in final:
        continue
    final.append(u)
    changed = []
    for v, w in adj[u]:
        if v not in final and d + w < dist[v]:
            old = dist[v]
            dist[v] = d + w
            heapq.heappush(heap, (dist[v], v))
            changed.append(f"{v}: {'∞' if old == math.inf else f'{old:g}'} → {dist[v]:g}")
    steps.append(dict(text=f"Take the closest unfinished place from the heap: {u} ({d:g} min). It is final. "
                      + (f"Update its neighbors: {'; '.join(changed)}." if changed else "No neighbor gets faster."),
                      labels=fmt(), hiNodes=[u], doneNodes=final[:-1], hiEdges=[[u, v] for v, _ in adj[u] if v not in final]))
steps.append(dict(text="Done. A→B is 3 min via C (not 4 directly), and A→D is 4 min via C and B. These numbers fill the travel-time table that every placement algorithm uses.",
                  labels=fmt(), hiNodes=[], doneNodes=final))
card(id="dijkstra", name="Dijkstra travel times", owner="Bello", lecture="Lecture 9 · Dijkstra",
     problem="Shortest travel time from a station site to every neighborhood (normal and rush hour).",
     input="Road graph with minutes on each road, a starting site", output="Travel time to every neighborhood",
     design="Always finalize the closest unfinished place (min-heap), then update its neighbors.",
     complexity="O((V + E) log V) per site", file="backend/graph/dijkstra.py",
     example=dict(title="5 places, start at A", kind="graph", nodes=DN, edges=[dict(u=u, v=v, w=w) for u, v, w in DE], steps=steps))

# ------------------------------------------------------------------ 7. Greedy p-center
POS = dict(A=0, B=2, C=4, D=10, E=12, F=20)
# Evenly spaced so the dots never overlap; the real minutes are shown on each road segment.
PN = [dict(id=c, label=c, x=8 + i * 16.8, y=30) for i, c in enumerate(POS)]
PE = [dict(u=a, v=b, w=POS[b] - POS[a]) for a, b in zip("ABCDE", "BCDEF")]
d = lambda a, b: abs(POS[a] - POS[b])
first = min(POS, key=lambda c: max(d(c, v) for v in POS))
sel = [first]
near = {v: d(first, v) for v in POS}
steps = [dict(text="6 neighborhoods along one road (numbers are minutes between them). Choose p = 2 stations so the WORST response time is as small as possible.", hiNodes=[], doneNodes=[]),
         dict(text=f"Start at the most central site: {first} (farthest neighborhood is {max(near.values())} min away).",
              hiNodes=[first], doneNodes=[], stations=[first], labels={v: f"{near[v]}" for v in POS})]
worst = max(POS, key=lambda v: near[v])
nxt = min((c for c in POS if c not in sel), key=lambda c: d(c, worst))
sel.append(nxt)
for v in POS:
    near[v] = min(near[v], d(nxt, v))
steps.append(dict(text=f"The worst-served neighborhood is {worst} ({max(d(first, v) for v in POS)} min; ties go to the first one). Add the site closest to it: {nxt}.",
                  hiNodes=[worst, nxt], doneNodes=[], stations=sel, labels={v: f"{near[v]}" for v in POS}))
best_pair = min(((a, b) for a in POS for b in POS if a < b), key=lambda pr: max(min(d(pr[0], v), d(pr[1], v)) for v in POS))
opt = max(min(d(best_pair[0], v), d(best_pair[1], v)) for v in POS)
steps.append(dict(text=f"Greedy's worst time is {max(near.values())} min. The best possible pair ({best_pair[0]} + {best_pair[1]}) gets {opt} min. Greedy stays within 2× the optimum, as the theory promises.",
                  hiNodes=[], doneNodes=[], stations=sel, labels={v: f"{near[v]}" for v in POS}))
card(id="pcenter", name="Greedy p-center", owner="Bello", lecture="Lecture 11 · Greedy",
     problem="With p stations, make the longest response time as short as possible (fairness).",
     input="Travel times from each site, budget p", output="p stations and the worst-case time",
     design="Start at the most central site; repeatedly add the site closest to the worst-served neighborhood.",
     complexity="O(k · n + p · (k + n)) with the travel-time table", file="backend/graph/pcenter.py",
     example=dict(title="6 neighborhoods on one road, p = 2", kind="graph", nodes=PN, edges=PE, steps=steps))

# ------------------------------------------------------------------ 8. Closest pair
PTS = dict(S1=(8, 12), S2=(20, 45), S3=(33, 25), S4=(46, 50), S5=(55, 20), S6=(63, 44), S7=(80, 15), S8=(92, 40))
CN = [dict(id=k, label=k, x=x, y=y) for k, (x, y) in PTS.items()]
dd = lambda a, b: math.dist(PTS[a], PTS[b])
names = sorted(PTS, key=lambda k: PTS[k][0])
L, R = names[:4], names[4:]
mid = (PTS[L[-1]][0] + PTS[R[0]][0]) / 2
bl = min(((a, b) for i, a in enumerate(L) for b in L[i + 1:]), key=lambda p: dd(*p))
br = min(((a, b) for i, a in enumerate(R) for b in R[i + 1:]), key=lambda p: dd(*p))
delta = min(dd(*bl), dd(*br))
strip = [k for k in names if abs(PTS[k][0] - mid) < delta]
bs = min(((a, b) for a in strip for b in strip if a < b and (a in L) != (b in L)), key=lambda p: dd(*p), default=None)
allbest = min(((a, b) for i, a in enumerate(names) for b in names[i + 1:]), key=lambda p: dd(*p))
steps = [dict(text="8 stations. Which two are closest together (maybe redundant)? Checking all pairs takes O(n²); divide and conquer does it in O(n log n).", hiNodes=[], doneNodes=[]),
         dict(text=f"Sort by x and split in half at x = {mid:g}: left {', '.join(L)}; right {', '.join(R)}.", vline=mid, groups={k: 0 if k in L else 1 for k in names}),
         dict(text=f"Solve each half (recursively): left best {bl[0]}–{bl[1]} = {dd(*bl):.1f}, right best {br[0]}–{br[1]} = {dd(*br):.1f}. So far δ = {delta:.1f}.",
              vline=mid, groups={k: 0 if k in L else 1 for k in names}, pairs=[list(bl), list(br)]),
         dict(text=f"Check only stations within δ of the split line (the strip): {', '.join(strip)}. "
              + (f"Best pair crossing the line: {bs[0]}–{bs[1]} = {dd(*bs):.1f}." if bs else "No crossing pair is closer."),
              vline=mid, strip=[mid - delta, mid + delta], hiNodes=strip, pairs=[list(bs)] if bs else []),
         dict(text=f"Closest pair: {allbest[0]}–{allbest[1]} ({dd(*allbest):.1f} units). Recurrence T(n) = 2T(n/2) + O(n) gives O(n log n) by case 2 of the master method.",
              hiNodes=list(allbest), pairs=[list(allbest)])]
card(id="closest", name="Closest pair of stations", owner="Alex", lecture="Lectures 3–4 · Divide and conquer, master method",
     problem="Find stations placed so close together that one may be redundant.",
     input="Station coordinates", output="The closest pair and its distance",
     design="Sort by x, split in half, solve each half, then check the narrow strip around the split line.",
     complexity="O(n log n); T(n) = 2T(n/2) + O(n)", file="backend/analysis/closest_pair.py",
     example=dict(title="8 stations", kind="graph", nodes=CN, edges=[], steps=steps))

# ------------------------------------------------------------------ 9. QuickSort
arr = [7.2, 3.1, 9.8, 4.5, 6.0, 1.2, 8.3, 5.4]
steps = [dict(text="Average response time (min) of 8 neighborhoods. Sort them so the website can list the slowest first. (The real code picks a random pivot; here the pivot is the last value so the steps are easy to follow.)",
              rows=[dict(label="Values", values=list(arr))])]


def qs(a, lo, hi, depth):
    if lo >= hi:
        return
    pivot = a[hi]
    i = lo
    for j in range(lo, hi):
        if a[j] < pivot:
            a[i], a[j] = a[j], a[i]
            i += 1
    a[i], a[hi] = a[hi], a[i]
    steps.append(dict(text=f"Partition positions {lo}–{hi} around pivot {pivot:g}: smaller values to its left, larger to its right. {pivot:g} is now in its final place.",
                      rows=[dict(label="Values", values=list(a), hi=list(range(lo, hi + 1)), marks={str(i): "pivot"},
                                 done=[k for k in range(len(a)) if k < lo or k > hi])]))
    qs(a, lo, i - 1, depth + 1)
    qs(a, i + 1, hi, depth + 1)


qs(arr, 0, len(arr) - 1, 0)
steps.append(dict(text="Sorted. Expected time O(n log n); the worst case O(n²) happens only with consistently bad pivots, which a random pivot makes very unlikely.",
                  rows=[dict(label="Values", values=list(arr), done=list(range(len(arr))))]))
card(id="quicksort", name="QuickSort ranking", owner="Alex", lecture="Lecture 5 · QuickSort",
     problem="Rank neighborhoods by response time to find the slowest ones.",
     input="Response times", output="Sorted list",
     design="Pick a pivot, partition into smaller and larger, sort each side.",
     complexity="O(n log n) expected, O(n²) worst case", file="backend/analysis/quicksort.py",
     example=dict(title="8 response times", kind="array", steps=steps))

# ------------------------------------------------------------------ 10. Median of medians
vals = [12, 3, 25, 7, 18, 9, 30, 4, 15, 21, 6, 27, 11, 2, 19]
k = len(vals) // 2
groups = [vals[i:i + 5] for i in range(0, len(vals), 5)]
meds = [sorted(g)[len(g) // 2] for g in groups]
pivot = sorted(meds)[len(meds) // 2]
low = [v for v in vals if v < pivot]
high = [v for v in vals if v > pivot]
steps = [dict(text=f"15 response times. Find the median (the {k + 1}th smallest) without sorting everything.", rows=[dict(label="Values", values=vals)]),
         dict(text="Split into groups of 5 and find each group's median.",
              rows=[dict(label=f"Group {i + 1}", values=g, marks={str(g.index(m)): "median"}) for i, (g, m) in enumerate(zip(groups, meds))]),
         dict(text=f"The median of those medians {meds} is {pivot}. Use it as the pivot: it is guaranteed to be near the middle.",
              rows=[dict(label="Medians", values=meds, marks={str(meds.index(pivot)): "pivot"})]),
         dict(text=f"Partition: {len(low)} values are smaller than {pivot}, {len(high)} are larger. We want position {k + 1}; since {len(low)} + 1 = {len(low) + 1} "
              + ("is exactly that, the pivot IS the median." if len(low) == k else f"{'>' if len(low) > k else '<'} {k + 1}, recurse into the {'smaller' if len(low) > k else 'larger'} side only."),
              rows=[dict(label="Smaller", values=low), dict(label="Pivot", values=[pivot], marks={"0": "pivot"}), dict(label="Larger", values=high)])]
from statistics import median
ans = sorted(vals)[k]
steps.append(dict(text=f"The median is {ans}. Because the pivot is always near the middle, each round throws away at least ~30% of the values, so the total work is O(n) even in the worst case.",
                  rows=[dict(label="Sorted (check)", values=sorted(vals), marks={str(k): "median"})]))
card(id="select", name="Median-of-medians selection", owner="Alex", lecture="Lecture 6 · Linear-time selection",
     problem="Find the median and 90th-percentile response time without sorting all calls.",
     input="Response times, position k", output="The k-th smallest value",
     design="Groups of 5 → median of medians as pivot → partition → recurse into one side only.",
     complexity="O(n) worst case", file="backend/analysis/selection.py",
     example=dict(title="15 response times, find the median", kind="array", steps=steps))

# ------------------------------------------------------------------ Alex: hash coverage index, dispatch, closure
# These use Alex's own code (backend/analysis), so the steps match what the server computes.
import os, sys  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.analysis.coverage_index import CoverageIndex  # noqa: E402
from backend.analysis.resilience import resilience as alex_resilience  # noqa: E402

AREAS = "ABCDE"
TIMES = {"S1": dict(A=3, B=6, C=7, D=12, E=18), "S2": dict(A=14, B=9, C=5, D=4, E=16)}
T = 8
idx = CoverageIndex(TIMES, list(AREAS), T)
cols = ["Neighborhood", "S1 (minutes)", "S2 (minutes)", "Stations within 8 min"]


def ci_rows(upto):
    return [[a, str(TIMES["S1"][a]), str(TIMES["S2"][a]),
             (", ".join(idx.stations_for(a)) or "none") if k < upto else ""] for k, a in enumerate(AREAS)]


steps = [dict(text="Two stations and five neighborhoods, with travel times from Dijkstra. Goal: answer 'which stations reach this neighborhood within 8 minutes?' instantly, many times.",
              columns=cols, rows=ci_rows(0), hi=[], done=[])]
for k, a in enumerate(AREAS):
    st = idx.stations_for(a)
    steps.append(dict(text=f"Build: {a} → [{', '.join(st)}]. " + ("No station is within 8 minutes, so the list is empty." if not st else "Store the list in a dictionary under the key " + a + "."),
                      columns=cols, rows=ci_rows(k + 1), hi=[k], done=list(range(k))))
covered = idx.covered_nodes()
steps.append(dict(text=f"Lookups are now one dictionary access, O(1) on average: C is reached by {' and '.join(idx.stations_for('C'))}; E by nobody. "
                       f"Covered: {', '.join(covered)} ({len(covered)} of 5). Building took one pass over 2 stations × 5 neighborhoods = O(s · n).",
                  columns=cols, rows=ci_rows(5), hi=[AREAS.index("C"), AREAS.index("E")], done=[]))
card(id="coverage", name="Hash-table coverage lookup", owner="Alex", lecture="Lecture 10 · Hash tables",
     problem="Answer 'which stations reach this neighborhood within T minutes?' instantly, because the closure analysis asks it many times.",
     input="Stations, travel times, target T", output="A dictionary: neighborhood → stations that reach it in time",
     design="Build the dictionary once; afterwards 'who covers this neighborhood?' is one lookup.",
     complexity="O(s · n) to build, O(1) per lookup on average", file="backend/analysis/coverage_index.py",
     example=dict(title="2 stations, 5 neighborhoods, T = 8", kind="table", steps=steps))

# Dispatch: a fixed scenario (no randomness) that follows event_sim.py's rules:
# closest station with a free ambulance responds; if none is free the call waits in line;
# a returning ambulance takes the oldest waiting call. Busy time = trip + 20 min on scene + trip back.
DT = {"S1": dict(A=3, B=7, C=10), "S2": dict(A=9, B=4, C=5)}
CALLS = [(0, "A"), (5, "B"), (8, "C"), (12, "A")]
SCENE = 20
heap, free, line, log, done_calls = [], {"S1": 1, "S2": 1}, [], [], []
for t, a in CALLS:
    heapq.heappush(heap, (t, 0, f"Call at {a}", a))
cols = ["Time", "Event", "What happens", "Response time"]
steps = [dict(text="Two stations with one ambulance each, four emergency calls. Events wait in a min-heap ordered by time; the earliest one is handled next. "
                    "Here every call spends 20 minutes on scene (the real simulation picks 10–30 at random).",
              columns=cols, rows=[[f"{t} min", f"Call at {a}", "", ""] for t, a in CALLS], hi=[], done=[])]


def dispatch(station, area, arrived, now):
    trip = DT[station][area]
    free[station] -= 1
    back = now + trip + SCENE + trip
    heapq.heappush(heap, (back, 1, f"{station} back", station))
    return (now - arrived) + trip, back


while heap:
    now, kind, label, data = heapq.heappop(heap)
    if kind == 0:
        area = data
        options = sorted((DT[s][area], s) for s in DT if free[s] > 0)
        if options:
            s = options[0][1]
            resp, back = dispatch(s, area, now, now)
            closest = min(DT, key=lambda x: DT[x][area])
            why = f"{s} is closest" if s == closest else f"{closest} is closer but busy, so {s} goes"
            log.append([f"{now} min", label, f"{why} ({DT[s][area]} min away). Busy until {back} min.", f"{resp} min"])
        else:
            line.append((area, now))
            log.append([f"{now} min", label, "Every ambulance is out: the call waits in line.", "waiting"])
    else:
        s = data
        free[s] += 1
        if line:
            area, arrived = line.pop(0)
            resp, back = dispatch(s, area, arrived, now)
            log.append([f"{now} min", label, f"Takes the oldest waiting call ({area}, waiting since {arrived} min). Busy until {back} min.", f"{resp} min"])
        else:
            log.append([f"{now} min", label, "No one is waiting: the ambulance is free again.", ""])
    steps.append(dict(text=f"Take the earliest event from the heap: {label} ({now} min). Still in the heap: "
                           + (", ".join(f"{h[2]} ({h[0]} min)" for h in sorted(heap)) or "nothing") + ".",
                      columns=cols, rows=[r[:] for r in log], hi=[len(log) - 1], done=list(range(len(log) - 1))))
answered = [int(r[3].split()[0]) for r in log if r[3].endswith("min")]
waited = sum(1 for r in log if r[3] == "waiting")
steps.append(dict(text=f"All {len(CALLS)} calls answered; {waited} had to wait in line. Response times: {', '.join(map(str, answered))} min. "
                       "The real simulation does the same for thousands of random calls, then finds the median and 90th percentile with median-of-medians.",
                  columns=cols, rows=log, hi=[], done=list(range(len(log)))))
card(id="dispatch", name="Dispatch simulation", owner="Alex", lecture="Lecture 10 · Heaps",
     problem="Test a placement with random emergency calls over time, where an ambulance out on a call can't take the next one.",
     input="Stations, ambulances per station, number of calls, travel times, population",
     output="Calls that waited, median and 90th-percentile response time, histogram",
     design="Events (call arrives, ambulance returns) in a min-heap ordered by time. A call goes to the nearest station with a free ambulance, or waits in line.",
     complexity="O(c log c + c · s) for c calls and s stations", file="backend/analysis/event_sim.py",
     example=dict(title="2 stations, 1 ambulance each, 4 calls", kind="table", steps=steps))

# Station closure: Alex's resilience() on a small example.
RT = {"S1": dict(A=2, B=5, C=9, D=15, E=20, F=14), "S2": dict(A=7, B=4, C=6, D=8, E=12, F=11), "S3": dict(A=19, B=14, C=10, D=6, E=3, F=7)}
RP = dict(A=3000, B=2000, C=1500, D=1000, E=800, F=500)
res = alex_resilience(list(RT), RT, list(RP), RP, 8)
cidx = CoverageIndex(RT, list(RP), 8)
cols = ["Neighborhood", "People", "Stations within 8 min"]
base_rows = [[a, f"{RP[a]:,}", ", ".join(cidx.stations_for(a)) or "none"] for a in RP]
steps = [dict(text=f"Three stations, six neighborhoods, T = 8 minutes. The hash coverage index lists who reaches each neighborhood. Now {res['baseline']['coverage']:.1f}% of people are reached in time.",
              columns=cols, rows=base_rows, hi=[], done=[])]
by_station = {x["station"]: x for x in res["ranking"]}
for s in RT:
    x = by_station[s]
    lost = x["areas_lost"]
    hi = [list(RP).index(a) for a in lost]
    steps.append(dict(text=f"Close {s}. A neighborhood is lost only if {s} is the only station in its list: "
                           + (f"{', '.join(lost)} ({sum(RP[a] for a in lost):,} people). " if lost else "none. ")
                           + f"Coverage drops by {x['coverage_drop']:.1f} points; the longest wait becomes {x['worst_after']:g} min.",
                      columns=cols, rows=base_rows, hi=hi, done=[]))
steps.append(dict(text="Rank the closures by coverage lost with randomized QuickSort, biggest loss first. The top station is the one the county can least afford to lose.",
                  columns=["Rank", "Station closed", "Neighborhoods lost", "Coverage drop", "Longest wait after"],
                  rows=[[str(k + 1), x["station"], ", ".join(x["areas_lost"]) or "none", f"{x['coverage_drop']:.1f} pts", f"{x['worst_after']:g} min"]
                        for k, x in enumerate(res["ranking"])], hi=[0], done=[]))
card(id="resilience", name="Station closure ranking", owner="Alex", lecture="Novelty",
     problem="Which station would hurt most if it closed?",
     input="Stations, travel times, population, T", output="Stations ranked by coverage lost and the new longest wait",
     design="Build the coverage index once; a neighborhood is lost when the closed station is the only one covering it. Each area remembers its closest and second-closest station for the new worst time. Rank with QuickSort.",
     complexity="O(s · n + s log s)", file="backend/analysis/resilience.py",
     example=dict(title="3 stations, 6 neighborhoods, T = 8", kind="table", steps=steps))

with open(OUT, "w", encoding="utf-8") as f:
    f.write("/*\n * toy-examples.js — Algorithm cards and step-by-step toy examples for the Algorithms tab.\n"
            " * GENERATED by a script that runs each algorithm on its toy input, so every step is exact.\n"
            " * Each example has a kind: 'table', 'graph' or 'array'.\n */\n")
    f.write("window.APO = window.APO || {};\nAPO.ALGORITHM_CARDS = ")
    f.write(json.dumps(ALGS, indent=1, ensure_ascii=False))
    f.write(";\n")
print("cards:", len(ALGS), "steps:", sum(len(a["example"]["steps"]) for a in ALGS if a["example"]))
for a in ALGS:
    if a["example"]:
        print(" ", a["id"], len(a["example"]["steps"]))
