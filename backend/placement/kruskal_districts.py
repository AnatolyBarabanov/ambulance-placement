"""
Service districts: Kruskal's MST cut into k balanced districts, one station per district.

Owner: Anatoly  ·  Course topic: lecture 12 (minimum spanning trees)

Problem
    Input:  graph_map   Map dict (nodes, edges with 'minutes' and 'rush_minutes')
            ids         neighborhoods in the main road network
            candidates  possible station sites
            dist_of     travel times from a site to every neighborhood
            k           number of districts
            traffic     "normal" or "rush" (which edge weight to use)
    Output: (stations, district_of)
            stations      one site per district
            district_of   dict neighborhood → district number (0 … k−1)

Design
    1. Kruskal: sort edges by travel time and add each edge that joins two different
       components (union-find). This gives the minimum spanning tree of the road network.
    2. Cut the tree into k districts: k − 1 times, take the most populated district and
       remove the tree edge that splits its population most evenly.
       (Simply stopping Kruskal at k components gives single-linkage clusters, which chain
       into one giant district plus tiny ones. Balanced cuts avoid that.)
    3. In each district, the station is the candidate whose longest travel time to the
       district's neighborhoods is smallest. A district with no candidate uses any of its nodes.

Time complexity
    Sorting edges O(E log E); union-find operations are nearly O(1) each (α(n)).
    Each cut walks one district's tree: O(n). k − 1 cuts: O(k · n).
    Station choice: O(c · m) per district (c candidates, m members), at most O(n²) overall.
"""

from typing import Sequence

from .set_cover import DistOf


class UnionFind:
    """Disjoint sets with path compression and union by rank."""

    def __init__(self, items):
        self.parent = {x: x for x in items}
        self.rank = {x: 0 for x in items}

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:  # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b) -> bool:
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.rank[a] < self.rank[b]:
            a, b = b, a
        self.parent[b] = a
        if self.rank[a] == self.rank[b]:
            self.rank[a] += 1
        return True


def kruskal_mst(ids: Sequence[int], edges: Sequence[dict], key: str = "minutes") -> list[tuple[int, int, float]]:
    """Minimum spanning tree (forest) of the given neighborhoods. O(E log E)."""
    inside = set(ids)
    uf = UnionFind(ids)
    tree = []
    for e in sorted((e for e in edges if e["u"] in inside and e["v"] in inside), key=lambda e: e[key]):
        if uf.union(e["u"], e["v"]):
            tree.append((e["u"], e["v"], e[key]))
            if len(tree) == len(ids) - 1:
                break
    return tree


def _walk(start: int, tree_adj: dict[int, list[int]], cut: set[frozenset]) -> tuple[list[int], dict[int, int]]:
    """DFS over the tree without crossing cut edges. Returns visit order and parents."""
    order, parent, stack = [], {start: -1}, [start]
    while stack:
        u = stack.pop()
        order.append(u)
        for w in tree_adj[u]:
            if w not in parent and frozenset((u, w)) not in cut:
                parent[w] = u
                stack.append(w)
    return order, parent


def balanced_cuts(ids: Sequence[int], tree: Sequence[tuple[int, int, float]], population: Sequence[float], k: int) -> dict[int, int]:
    """Split the tree into (up to) k districts with balanced population. O(k · n)."""
    tree_adj: dict[int, list[int]] = {v: [] for v in ids}
    for u, v, _ in tree:
        tree_adj[u].append(v)
        tree_adj[v].append(u)

    cut: set[frozenset] = set()
    district_of = {v: 0 for v in ids}
    members = [list(ids)]

    for _ in range(k - 1):
        totals = [sum(population[v] for v in g) if len(g) > 1 else -1 for g in members]
        target = max(range(len(members)), key=lambda d: totals[d])
        if totals[target] < 0:
            break  # every district is a single neighborhood
        order, parent = _walk(members[target][0], tree_adj, cut)

        subtree = {u: population[u] for u in order}
        for u in reversed(order):  # children before parents
            if parent[u] != -1:
                subtree[parent[u]] += subtree[u]

        total = totals[target]
        child = min((u for u in order if parent[u] != -1), key=lambda u: abs(total - 2 * subtree[u]))
        cut.add(frozenset((child, parent[child])))

        new_id = len(members)
        new_group, _ = _walk(child, tree_adj, cut)
        for v in new_group:
            district_of[v] = new_id
        members.append(new_group)
        members[target] = [v for v in members[target] if district_of[v] == target]

    return district_of


def kruskal_districts(
    graph_map: dict,
    ids: Sequence[int],
    candidates: Sequence[int],
    dist_of: DistOf,
    k: int,
    traffic: str = "normal",
) -> tuple[list[int], dict[int, int]]:
    key = "rush_minutes" if traffic == "rush" else "minutes"
    population = [node["population"] for node in graph_map["nodes"]]

    tree = kruskal_mst(ids, graph_map["edges"], key)
    district_of = balanced_cuts(ids, tree, population, k)

    groups: dict[int, list[int]] = {}
    for v in ids:
        groups.setdefault(district_of[v], []).append(v)

    cand = set(candidates)
    stations = []
    for d in sorted(groups):
        group = groups[d]
        pool = [v for v in group if v in cand] or group
        stations.append(min(pool, key=lambda s: max(dist_of(s)[v] for v in group)))
    return stations, district_of
