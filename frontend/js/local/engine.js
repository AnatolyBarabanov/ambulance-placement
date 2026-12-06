/*
 * engine.js — LocalEngine: runs everything in the browser when the backend is offline.
 *
 * It exposes the SAME async methods as the real API client (js/api.js), so the UI
 * does not care which one it talks to:
 *   getMap({n, seed})                         → Map + connectivity info
 *   place({algorithm, T, p, traffic, vulnerable}) → Placement
 *   travelFrom(nodeId, traffic)               → travel minutes from nodeId to every neighborhood
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  class LocalEngine {
    constructor() {
      this.mode = 'offline';
      this.map = null;
      this.adj = {};
      this.cache = { normal: new Map(), rush: new Map() };
    }

    async getMap({ n, seed }) {
      this.map = APO.generateMap(n, seed);
      this.adj = { normal: APO.buildAdjacency(this.map, 'normal'), rush: APO.buildAdjacency(this.map, 'rush') };
      this.cache = { normal: new Map(), rush: new Map() };
      const { compOf, components } = APO.bfsComponents(this.adj.normal);
      return { ...this.map, componentOf: Array.from(compOf), componentCount: components.length };
    }

    distOf(s, traffic) {
      const t = traffic === 'rush' ? 'rush' : 'normal';
      let d = this.cache[t].get(s);
      if (!d) { d = APO.dijkstra(this.adj[t], s); this.cache[t].set(s, d); }
      return d;
    }

    async travelFrom(nodeId, traffic) {
      return this.distOf(nodeId, traffic);
    }

    async place({ algorithm, T, p, traffic, mainIds, vulnerable }) {
      const map = this.map;
      const t = traffic === 'rush' ? 'rush' : 'normal';
      const distOf = (s) => this.distOf(s, t);
      const candidates = map.nodes.filter((v) => v.is_candidate && mainIds.has(v.id)).map((v) => v.id);
      const ids = Array.from(mainIds);
      const population = map.nodes.map((v) => v.population);
      // "Vulnerable first": count older and uninsured residents instead of everyone.
      const weight = vulnerable ? map.nodes.map((v) => v.population * (v.vulnerability || 0)) : population;
      // Precompute the candidate rows first so the timer measures the algorithm, not Dijkstra.
      for (const s of candidates) distOf(s);

      const t0 = performance.now();
      let result;
      if (algorithm === 'setcover') result = APO.greedySetCover(ids, candidates, distOf, T);
      else if (algorithm === 'maxcover') result = APO.greedyMaxCoverage(ids, candidates, distOf, T, p, weight);
      else if (algorithm === 'pcenter') result = APO.greedyPCenter(ids, candidates, distOf, p);
      else if (algorithm === 'kruskal') result = APO.kruskalDistricts(map, ids, candidates, distOf, p, t);
      else throw new Error('Unknown algorithm ' + algorithm);
      const runtimeMs = performance.now() - t0;

      return {
        algorithm,
        stations: result.stations,
        districtOf: result.districtOf ? Array.from(result.districtOf) : null,
        notCoverable: result.notCoverable || [],
        runtimeMs,
      };
    }
  }

  APO.LocalEngine = LocalEngine;
})(typeof window !== 'undefined' ? window : globalThis);
