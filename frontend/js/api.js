/*
 * api.js — Talks to Alex's FastAPI backend, or falls back to the LocalEngine.
 *
 * Endpoints the backend must provide (JSON):
 *   GET  /health                                   → { status: "ok" }
 *   GET  /map?n=500&seed=42                        → Map (shared format) + componentOf[], componentCount
 *   POST /place  { algorithm, T, p, traffic, n, seed }
 *                                                  → { algorithm, stations[], districtOf[]|null, notCoverable[], runtimeMs }
 *   POST /travel-from { node_id, traffic, n, seed } → { minutes: [number|null, ...] }   (null = unreachable)
 *   POST /simulate { stations, ambulances_per_station, calls, traffic, rng_seed, mean_gap, county, n, seed }
 *                                                  → { calls, waited, unserved, median_min, p90_min, histogram[], runtimeMs }
 *   POST /resilience { stations, T, traffic, county, n, seed } → { baseline: {coverage, worst}, ranking: [...] }
 *   county is "generated" (n, seed) or "real" (Montgomery County, from frontend/data/montgomery.js)
 *
 * traffic is "normal" or "rush". algorithm is "setcover" | "maxcover" | "pcenter" | "kruskal".
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  async function fetchJson(url, options = {}, timeoutMs = 15000) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...options, signal: ctrl.signal });
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      return await res.json();
    } finally {
      clearTimeout(timer);
    }
  }

  class ApiClient {
    constructor(base) {
      this.mode = 'online';
      this.base = base.replace(/\/$/, '');
      this.n = null;
      this.seed = null;
      this.cache = { normal: new Map(), rush: new Map() };
    }

    async getMap({ n, seed }) {
      this.n = n;
      this.seed = seed;
      this.cache = { normal: new Map(), rush: new Map() };
      return fetchJson(`${this.base}/map?n=${n}&seed=${seed}`);
    }

    async place({ algorithm, T, p, traffic, vulnerable }) {
      return fetchJson(`${this.base}/place`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ algorithm, T, p, traffic, vulnerable: !!vulnerable, n: this.n, seed: this.seed }),
      });
    }

    /** Alex's heap event simulation on the current generated county. */
    async simulate(options) {
      return fetchJson(`${this.base}/simulate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...options, n: this.n, seed: this.seed }),
      }, 60000);
    }

    /** Alex's station closure analysis: remove each station in turn, biggest loss first. */
    async resilience({ stations, T, traffic, county }) {
      return fetchJson(`${this.base}/resilience`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stations, T, traffic, county, n: this.n, seed: this.seed }),
      }, 60000);
    }

    async travelFrom(nodeId, traffic) {
      const t = traffic === 'rush' ? 'rush' : 'normal';
      if (this.cache[t].has(nodeId)) return this.cache[t].get(nodeId);
      const data = await fetchJson(`${this.base}/travel-from`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ node_id: nodeId, traffic: t, n: this.n, seed: this.seed }),
      });
      const row = Float64Array.from(data.minutes, (m) => (m === null ? Infinity : m));
      this.cache[t].set(nodeId, row);
      return row;
    }
  }

  /** Returns an ApiClient if the backend answers /health quickly, otherwise a LocalEngine. */
  async function createEngine() {
    const { API_BASE, API_TIMEOUT_MS } = APO.config;
    if (API_BASE !== 'off') {
      try {
        const health = await fetchJson(`${API_BASE}/health`, {}, API_TIMEOUT_MS);
        if (health && health.status === 'ok') return new ApiClient(API_BASE);
      } catch (_) {
        /* backend not running: fall through to offline mode */
      }
    }
    return new APO.LocalEngine();
  }

  APO.ApiClient = ApiClient;
  APO.createEngine = createEngine;
})(typeof window !== 'undefined' ? window : globalThis);
