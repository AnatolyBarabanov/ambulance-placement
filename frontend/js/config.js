/*
 * config.js — App settings.
 *
 * API_BASE: where Alex's FastAPI backend runs. When the page comes from the server itself
 * (http://localhost:8000), it uses that same address. Override without editing code:
 *   index.html?api=http://localhost:9000      use another address
 *   index.html?api=off                        force offline sample-data mode
 */
(function (root) {
  const APO = (root.APO = root.APO || {});
  const params = new URLSearchParams(root.location ? root.location.search : '');

  APO.config = {
    API_BASE: params.get('api') || (root.location && root.location.protocol.startsWith('http') ? root.location.origin : 'http://127.0.0.1:8000'),
    API_TIMEOUT_MS: 2500, // how long to wait for /health before using offline mode
    DEFAULTS: { size: 500, seed: 42, p: 5, T: 8, traffic: 'normal', ambulances: 2, algorithm: 'pcenter' },
    // Response-time colour bands (minutes) used by the map and legend.
    BANDS: [
      { max: 4, label: '≤ 4' },
      { max: 6, label: '4 – 6' },
      { max: 8, label: '6 – 8' },
      { max: 10, label: '8 – 10' },
      { max: Infinity, label: '> 10' },
    ],
    // Plain-language name shown first, technical name in brackets.
    ALGORITHM_NAMES: {
      setcover: 'Fewest stations to reach everyone',
      maxcover: 'Reach the most people',
      pcenter: 'Help the worst-served area',
      kruskal: 'Split into districts',
      today: "Today's real EMS stations",
    },
    ALGORITHM_TECH: {
      setcover: 'greedy set cover',
      maxcover: 'greedy maximal coverage',
      pcenter: 'greedy p-center',
      kruskal: "Kruskal's MST",
      today: 'Montgomery County data',
    },
  };
})(typeof window !== 'undefined' ? window : globalThis);
