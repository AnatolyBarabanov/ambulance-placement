/*
 * placement.js — Station placement algorithms
 * (offline fallback for Anatoly's placement/*.py and Bello's pcenter.py)
 *
 * All functions take:
 *   ids        array of neighborhood ids to serve (the reachable ones)
 *   candidates array of candidate site ids
 *   distOf(s)  travel times (Float64Array) from site s to every neighborhood
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  /**
   * Greedy set cover (lecture 11).
   * Picks the site covering the most uncovered neighborhoods until all coverable ones are covered.
   * Time: O(k · n · picks).  Quality: ≤ (ln n + 1) × optimal.
   */
  function greedySetCover(ids, candidates, distOf, T) {
    const cover = new Map(); // site -> array of neighborhoods within T
    const coverable = new Set();
    for (const s of candidates) {
      const d = distOf(s);
      const list = ids.filter((v) => d[v] <= T);
      cover.set(s, list);
      for (const v of list) coverable.add(v);
    }
    const uncovered = new Set(coverable);
    const stations = [];
    while (uncovered.size) {
      let best = -1;
      let bestGain = 0;
      for (const s of candidates) {
        let gain = 0;
        for (const v of cover.get(s)) if (uncovered.has(v)) gain++;
        if (gain > bestGain) { bestGain = gain; best = s; }
      }
      if (best === -1) break;
      stations.push(best);
      for (const v of cover.get(best)) uncovered.delete(v);
    }
    const notCoverable = ids.filter((v) => !coverable.has(v));
    return { stations, notCoverable };
  }

  /**
   * Greedy maximal coverage (lecture 11).
   * p times, adds the site that covers the most newly covered population.
   * Time: O(p · k · n).  Quality: ≥ (1 − 1/e) × optimal coverage.
   */
  function greedyMaxCoverage(ids, candidates, distOf, T, p, population) {
    const covered = new Uint8Array(population.length);
    const stations = [];
    const chosen = new Set();
    for (let round = 0; round < p; round++) {
      let best = -1;
      let bestGain = -1;
      for (const s of candidates) {
        if (chosen.has(s)) continue;
        const d = distOf(s);
        let gain = 0;
        for (const v of ids) if (!covered[v] && d[v] <= T) gain += population[v];
        if (gain > bestGain) { bestGain = gain; best = s; }
      }
      if (best === -1) break;
      if (bestGain === 0 && stations.length) {
        // Nothing new to cover: place the remaining station farthest from current ones.
        best = farthestCandidate(ids, candidates, distOf, stations, chosen);
      }
      stations.push(best);
      chosen.add(best);
      const d = distOf(best);
      for (const v of ids) if (d[v] <= T) covered[v] = 1;
    }
    return { stations };
  }

  function currentResponse(ids, distOf, stations) {
    const resp = new Map();
    for (const v of ids) resp.set(v, Infinity);
    for (const s of stations) {
      const d = distOf(s);
      for (const v of ids) if (d[v] < resp.get(v)) resp.set(v, d[v]);
    }
    return resp;
  }

  function farthestCandidate(ids, candidates, distOf, stations, chosen) {
    const resp = currentResponse(ids, distOf, stations);
    let far = ids[0];
    for (const v of ids) if (resp.get(v) > resp.get(far)) far = v;
    let best = -1;
    let bestD = Infinity;
    for (const s of candidates) {
      if (chosen.has(s)) continue;
      const d = distOf(s)[far];
      if (d < bestD) { bestD = d; best = s; }
    }
    return best;
  }

  /**
   * Greedy p-center, farthest-first (lecture 11).
   * Starts at the most central site, then repeatedly serves the worst-served neighborhood.
   * Time: O(p · k · n).  2-approximation when every neighborhood is a candidate.
   */
  function greedyPCenter(ids, candidates, distOf, p) {
    let first = -1;
    let bestMax = Infinity;
    for (const s of candidates) {
      const d = distOf(s);
      let mx = 0;
      for (const v of ids) if (d[v] > mx) mx = d[v];
      if (mx < bestMax) { bestMax = mx; first = s; }
    }
    const stations = [first];
    const chosen = new Set(stations);
    while (stations.length < p && stations.length < candidates.length) {
      stations.push(farthestCandidate(ids, candidates, distOf, stations, chosen));
      chosen.add(stations[stations.length - 1]);
    }
    return { stations };
  }

  // Union-find with path compression + union by rank.
  function makeUnionFind(n) {
    const parent = Int32Array.from({ length: n }, (_, i) => i);
    const rank = new Uint8Array(n);
    const find = (x) => {
      while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; }
      return x;
    };
    const union = (a, b) => {
      a = find(a); b = find(b);
      if (a === b) return false;
      if (rank[a] < rank[b]) [a, b] = [b, a];
      parent[b] = a;
      if (rank[a] === rank[b]) rank[a]++;
      return true;
    };
    return { find, union };
  }

  /**
   * Kruskal district clustering (lecture 12).
   *
   * Step 1 — Kruskal's MST of the main road network (sort edges, union-find).   O(E log E)
   * Step 2 — Cut the MST into k districts: k−1 times, take the most populated district
   *          and remove the tree edge that splits its population most evenly.    O(k · n)
   *          (Stopping Kruskal early at k components gives single-linkage clusters, which
   *          "chain" into one giant district plus tiny ones; balanced cuts avoid that.)
   * Step 3 — Each district gets the candidate whose worst travel time inside the district is smallest.
   */
  function kruskalDistricts(map, ids, candidates, distOf, k, traffic) {
    const key = traffic === 'rush' ? 'rush_minutes' : 'minutes';
    const n = map.nodes.length;
    const pop = map.nodes.map((v) => v.population);
    const inMain = new Uint8Array(n);
    for (const v of ids) inMain[v] = 1;

    // Step 1: Kruskal's MST
    const edges = map.edges.filter((e) => inMain[e.u] && inMain[e.v]).sort((a, b) => a[key] - b[key]);
    const uf = makeUnionFind(n);
    const tree = Array.from({ length: n }, () => []);
    let used = 0;
    for (const e of edges) {
      if (used === ids.length - 1) break;
      if (uf.union(e.u, e.v)) { tree[e.u].push(e.v); tree[e.v].push(e.u); used++; }
    }

    // Step 2: balanced cuts
    const cut = new Set();
    const ek = (a, b) => (a < b ? a + '-' + b : b + '-' + a);
    const districtOf = new Int32Array(n).fill(-1);
    for (const v of ids) districtOf[v] = 0;
    let members = [ids.slice()];

    const walk = (startNode) => {
      // DFS over the MST without crossing cut edges; returns visit order and parents.
      const order = [startNode];
      const parent = new Map([[startNode, -1]]);
      for (let i = 0; i < order.length; i++) {
        const u = order[i];
        for (const w of tree[u]) {
          if (parent.has(w) || cut.has(ek(u, w))) continue;
          parent.set(w, u);
          order.push(w);
        }
      }
      return { order, parent };
    };

    for (let round = 1; round < k; round++) {
      let target = -1;
      let targetPop = -1;
      members.forEach((group, d) => {
        const total = group.reduce((s, v) => s + pop[v], 0);
        if (group.length > 1 && total > targetPop) { targetPop = total; target = d; }
      });
      if (target < 0) break;
      const { order, parent } = walk(members[target][0]);
      const sub = new Map();
      for (let i = order.length - 1; i >= 0; i--) {
        const u = order[i];
        sub.set(u, (sub.get(u) || 0) + pop[u]);
        const p = parent.get(u);
        if (p >= 0) sub.set(p, (sub.get(p) || 0) + sub.get(u));
      }
      let bestChild = -1;
      let bestGap = Infinity;
      for (const u of order) {
        if (parent.get(u) < 0) continue;
        const gap = Math.abs(targetPop - 2 * sub.get(u));
        if (gap < bestGap) { bestGap = gap; bestChild = u; }
      }
      cut.add(ek(bestChild, parent.get(bestChild)));
      const newGroup = walk(bestChild).order;
      const newId = members.length;
      for (const v of newGroup) districtOf[v] = newId;
      members.push(newGroup);
      members[target] = members[target].filter((v) => districtOf[v] === target);
    }
    members = members.filter((g) => g.length);
    const candSet = new Set(candidates);
    const stations = members.map((group) => {
      let pool = group.filter((v) => candSet.has(v));
      if (!pool.length) pool = group; // no candidate site in this district
      let best = pool[0];
      let bestMax = Infinity;
      for (const s of pool) {
        const d = distOf(s);
        let mx = 0;
        for (const v of group) if (d[v] > mx) mx = d[v];
        if (mx < bestMax) { bestMax = mx; best = s; }
      }
      return best;
    });
    return { stations, districtOf, districtCount: members.length };
  }

  APO.greedySetCover = greedySetCover;
  APO.greedyMaxCoverage = greedyMaxCoverage;
  APO.greedyPCenter = greedyPCenter;
  APO.kruskalDistricts = kruskalDistricts;
})(typeof window !== 'undefined' ? window : globalThis);
