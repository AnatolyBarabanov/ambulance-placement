/*
 * real.js — RealEngine: runs the placement algorithms on Bello's real Montgomery County data
 * (frontend/data/montgomery.js). It has the same methods as LocalEngine and the API client.
 *
 * Travel times come from Bello's precomputed Dijkstra tables, so stations can only be placed
 * on the 188 sites that have a table: 148 candidate sites + today's 40 real stations.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  class RealEngine {
    constructor(data) {
      this.mode = 'offline';
      this.data = data;
      this.rows = { normal: new Map(), rush: new Map() };
      const n = data.nodes.length;
      for (const traffic of ['normal', 'rush']) {
        for (const [id, row] of Object.entries(data.rows[traffic])) {
          const minutes = new Float64Array(n).fill(Infinity); // station-only points get Infinity
          row.forEach((v, i) => { if (v !== null) minutes[i] = v; });
          this.rows[traffic].set(Number(id), minutes);
        }
      }
      this.siteIds = Array.from(this.rows.normal.keys());
    }

    async getMap() {
      const d = this.data;
      return {
        ...d,
        real: true,
        seed: 0,
        edges: [],
        boundary: [],
        siteIds: this.siteIds,
        // 0 = a block group to serve; 1 = a station-only point (not a neighborhood)
        componentOf: d.nodes.map((v) => (v.siteOnly ? 1 : 0)),
        componentCount: 2,
      };
    }

    distOf(site, traffic) {
      const row = this.rows[traffic === 'rush' ? 'rush' : 'normal'].get(site);
      if (!row) throw new Error('There are no travel times from that spot.');
      return row;
    }

    async travelFrom(site, traffic) {
      return this.distOf(site, traffic);
    }

    async place({ algorithm, T, p, traffic, mainIds, vulnerable }) {
      if (algorithm === 'kruskal') {
        throw new Error('"Split into districts" needs roads between every pair of neighborhoods, which the real data does not include. Use a generated county for districts.');
      }
      const t = traffic === 'rush' ? 'rush' : 'normal';
      const distOf = (s) => this.distOf(s, t);
      const ids = Array.from(mainIds);
      const population = this.data.nodes.map((v) => v.population);
      const weight = vulnerable ? this.data.nodes.map((v) => v.population * (v.vulnerability || 0)) : population;

      const t0 = performance.now();
      let result;
      if (algorithm === 'setcover') result = APO.greedySetCover(ids, this.siteIds, distOf, T);
      else if (algorithm === 'maxcover') result = APO.greedyMaxCoverage(ids, this.siteIds, distOf, T, p, weight);
      else if (algorithm === 'pcenter') result = APO.greedyPCenter(ids, this.siteIds, distOf, p);
      else throw new Error('Unknown method ' + algorithm);
      const runtimeMs = performance.now() - t0;

      return { algorithm, stations: result.stations, districtOf: null, notCoverable: result.notCoverable || [], runtimeMs };
    }
  }

  APO.RealEngine = RealEngine;
})(typeof window !== 'undefined' ? window : globalThis);
