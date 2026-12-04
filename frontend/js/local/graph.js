/*
 * graph.js — Graph algorithms (offline fallback for Bello's traversal.py / dijkstra.py)
 *
 *   buildAdjacency(map, traffic)  adjacency list, weights = minutes or rush_minutes
 *   dijkstra(adj, source)         shortest travel time to every node   O((V+E) log V)
 *   dijkstraTree(adj, source)     same, plus prev[v] = the node before v on its shortest route
 *   bfsComponents(adj)            connected components via BFS         O(V + E)
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  function buildAdjacency(map, traffic) {
    const key = traffic === 'rush' ? 'rush_minutes' : 'minutes';
    const adj = map.nodes.map(() => []);
    for (const e of map.edges) {
      adj[e.u].push([e.v, e[key]]);
      adj[e.v].push([e.u, e[key]]);
    }
    return adj;
  }

  // Binary min-heap of [distance, node] pairs.
  class MinHeap {
    constructor() { this.a = []; }
    get size() { return this.a.length; }
    push(item) {
      const a = this.a;
      a.push(item);
      let i = a.length - 1;
      while (i > 0) {
        const p = (i - 1) >> 1;
        if (a[p][0] <= a[i][0]) break;
        [a[p], a[i]] = [a[i], a[p]];
        i = p;
      }
    }
    pop() {
      const a = this.a;
      const top = a[0];
      const last = a.pop();
      if (a.length) {
        a[0] = last;
        let i = 0;
        for (;;) {
          const l = 2 * i + 1;
          const r = l + 1;
          let m = i;
          if (l < a.length && a[l][0] < a[m][0]) m = l;
          if (r < a.length && a[r][0] < a[m][0]) m = r;
          if (m === i) break;
          [a[m], a[i]] = [a[i], a[m]];
          i = m;
        }
      }
      return top;
    }
  }

  /** Dijkstra from one source. Returns Float64Array of minutes (Infinity = unreachable). */
  function dijkstra(adj, source) {
    const dist = new Float64Array(adj.length).fill(Infinity);
    dist[source] = 0;
    const heap = new MinHeap();
    heap.push([0, source]);
    while (heap.size) {
      const [d, u] = heap.pop();
      if (d > dist[u]) continue; // stale entry
      for (const [v, w] of adj[u]) {
        const nd = d + w;
        if (nd < dist[v]) {
          dist[v] = nd;
          heap.push([nd, v]);
        }
      }
    }
    return dist;
  }

  /**
   * Dijkstra that also remembers how each node was reached (its shortest-path tree).
   * Following prev[] from any node back to the source gives the actual roads of its fastest route.
   */
  function dijkstraTree(adj, source) {
    const dist = new Float64Array(adj.length).fill(Infinity);
    const prev = new Int32Array(adj.length).fill(-1);
    dist[source] = 0;
    const heap = new MinHeap();
    heap.push([0, source]);
    while (heap.size) {
      const [d, u] = heap.pop();
      if (d > dist[u]) continue;
      for (const [v, w] of adj[u]) {
        if (d + w < dist[v]) {
          dist[v] = d + w;
          prev[v] = u;
          heap.push([d + w, v]);
        }
      }
    }
    return { dist, prev };
  }

  /** BFS connected components. Returns { compOf: Int32Array, components: [[ids]...] } largest first. */
  function bfsComponents(adj) {
    const compOf = new Int32Array(adj.length).fill(-1);
    const components = [];
    for (let s = 0; s < adj.length; s++) {
      if (compOf[s] !== -1) continue;
      const id = components.length;
      const queue = [s];
      compOf[s] = id;
      for (let qi = 0; qi < queue.length; qi++) {
        for (const [v] of adj[queue[qi]]) {
          if (compOf[v] === -1) { compOf[v] = id; queue.push(v); }
        }
      }
      components.push(queue);
    }
    // Relabel so component 0 is the largest (the "main" road network).
    const order = components.map((c, i) => i).sort((a, b) => components[b].length - components[a].length);
    const relabel = new Int32Array(components.length);
    order.forEach((old, nw) => (relabel[old] = nw));
    for (let i = 0; i < compOf.length; i++) compOf[i] = relabel[compOf[i]];
    return { compOf, components: order.map((i) => components[i]) };
  }

  APO.MinHeap = MinHeap;
  APO.buildAdjacency = buildAdjacency;
  APO.dijkstra = dijkstra;
  APO.dijkstraTree = dijkstraTree;
  APO.bfsComponents = bfsComponents;
})(typeof window !== 'undefined' ? window : globalThis);
