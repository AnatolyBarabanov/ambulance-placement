/*
 * mapgen.js — Synthetic county generator (offline fallback for Bello's generator.py)
 *
 * Builds a county with a dense urban core, suburbs and sparse rural edges.
 * Output follows the team's shared Map format:
 *   { seed, width, height, boundary:[[x,y]...],
 *     nodes: [{id, x, y, population, area, is_candidate, vulnerability}],
 *     edges: [{u, v, minutes, rush_minutes}] }
 *
 * The same seed always produces the same map, so results are repeatable.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  // ---- Seeded random number generator (mulberry32) ----
  function makeRng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const WIDTH = 1000;
  const HEIGHT = 640;
  const CX = 500;
  const CY = 320;
  const MILES_PER_UNIT = 0.03; // 1000 map units across ≈ 30 miles
  const SPEED_MPH = { urban: 28, suburban: 40, rural: 55 };
  const RUSH_FACTOR = { urban: 1.8, suburban: 1.4, rural: 1.1 };

  // Irregular county outline: radius varies smoothly with angle.
  function makeBoundary(rng) {
    const waves = [];
    for (let i = 0; i < 4; i++) {
      waves.push({ k: 2 + i, amp: 0.05 + rng() * 0.07, phase: rng() * Math.PI * 2 });
    }
    const radius = (theta) => {
      let r = 1;
      for (const w of waves) r += w.amp * Math.sin(w.k * theta + w.phase);
      return r;
    };
    const pts = [];
    const STEPS = 72;
    for (let i = 0; i < STEPS; i++) {
      const th = (i / STEPS) * Math.PI * 2;
      const r = radius(th);
      pts.push([CX + Math.cos(th) * 430 * r, CY + Math.sin(th) * 255 * r]);
    }
    return { pts, radius };
  }

  // Ray-casting point-in-polygon test.
  function inside(poly, x, y) {
    let hit = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, yi] = poly[i];
      const [xj, yj] = poly[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  }

  function areaFor(normDist) {
    if (normDist < 0.3) return 'urban';
    if (normDist < 0.62) return 'suburban';
    return 'rural';
  }

  function populationFor(area, rng) {
    if (area === 'urban') return Math.round(2000 + rng() * 4000);
    if (area === 'suburban') return Math.round(600 + rng() * 1400);
    return Math.round(50 + rng() * 450);
  }

  /**
   * generateMap(n, seed) → Map object
   * Time: O(n^2) for the nearest-neighbour road building (fine for n ≤ 1000).
   */
  function generateMap(n, seed) {
    const rng = makeRng(seed);
    const { pts: boundary, radius } = makeBoundary(rng);

    // 1. Place neighborhoods: denser near the centre (radius skewed toward 0).
    const nodes = [];
    let guard = 0;
    while (nodes.length < n && guard < n * 200) {
      guard++;
      const th = rng() * Math.PI * 2;
      const t = Math.pow(rng(), 0.75); // < 1 exponent keeps rural areas populated
      const r = radius(th) * t * 0.97;
      const x = CX + Math.cos(th) * 430 * r;
      const y = CY + Math.sin(th) * 255 * r;
      if (!inside(boundary, x, y)) continue;
      // Keep a minimum spacing so dots don't overlap.
      const minGap = t < 0.3 ? 9 : 14;
      let ok = true;
      for (const p of nodes) {
        if ((p.x - x) ** 2 + (p.y - y) ** 2 < minGap * minGap) { ok = false; break; }
      }
      if (!ok) continue;
      const area = areaFor(t);
      nodes.push({ id: nodes.length, x: +x.toFixed(1), y: +y.toFixed(1), population: populationFor(area, rng), area, is_candidate: false, _t: t });
    }

    // 2. Candidate station sites: about 25% of neighborhoods.
    for (const node of nodes) node.is_candidate = rng() < 0.25;

    // 3. Roads: connect each neighborhood to its 3 nearest neighbours.
    const edgeKey = new Set();
    const edges = [];
    const addEdge = (a, b) => {
      const key = a < b ? a + '-' + b : b + '-' + a;
      if (a === b || edgeKey.has(key)) return;
      edgeKey.add(key);
      const A = nodes[a];
      const B = nodes[b];
      const miles = Math.hypot(A.x - B.x, A.y - B.y) * MILES_PER_UNIT;
      // Road type follows the "more rural" endpoint (rural roads are faster).
      const area = A._t > B._t ? A.area : B.area;
      const minutes = (miles / SPEED_MPH[area]) * 60;
      edges.push({ u: a, v: b, minutes: +minutes.toFixed(2), rush_minutes: +(minutes * RUSH_FACTOR[area]).toFixed(2) });
    };
    for (const A of nodes) {
      const near = nodes
        .filter((B) => B.id !== A.id)
        .map((B) => ({ id: B.id, d: (A.x - B.x) ** 2 + (A.y - B.y) ** 2 }))
        .sort((p, q) => p.d - q.d)
        .slice(0, 3);
      for (const b of near) addEdge(A.id, b.id);
    }

    // 4. An isolated pair at the far edge (e.g. cut off by a river),
    //    so the BFS/DFS unreachable check has something to find.
    const outer = nodes.slice().sort((p, q) => q._t - p._t);
    if (outer.length > 10) {
      const a = outer[0].id;
      const b = nodes
        .filter((B) => B.id !== a)
        .sort((p, q) => (p.x - nodes[a].x) ** 2 + (p.y - nodes[a].y) ** 2 - ((q.x - nodes[a].x) ** 2 + (q.y - nodes[a].y) ** 2))[0].id;
      const keep = edges.filter((e) => !(e.u === a || e.v === a || e.u === b || e.v === b));
      edges.length = 0;
      edges.push(...keep);
      edgeKey.clear();
      for (const e of keep) edgeKey.add(e.u < e.v ? e.u + '-' + e.v : e.v + '-' + e.u);
      addEdge(a, b);
      nodes[a].is_candidate = false;
      nodes[b].is_candidate = false;
    }

    // 5. Vulnerability: share of older and uninsured residents (0–1), higher in the countryside,
    //    with the same ranges as Bello's generator.py. A separate random stream keeps the
    //    rest of the map identical to before this was added.
    const vrng = makeRng(seed * 7919 + 1);
    const RANGE = { urban: { elderly: [0.08, 0.18], uninsured: [0.05, 0.15] },
                    suburban: { elderly: [0.10, 0.22], uninsured: [0.03, 0.12] },
                    rural: { elderly: [0.18, 0.35], uninsured: [0.10, 0.25] } };
    const pick = ([lo, hi]) => lo + vrng() * (hi - lo);
    for (const node of nodes) {
      const r = RANGE[node.area];
      node.vulnerability = +((pick(r.elderly) + pick(r.uninsured)) / 2).toFixed(3);
    }

    for (const node of nodes) delete node._t;
    return { seed, width: WIDTH, height: HEIGHT, milesPerUnit: MILES_PER_UNIT, boundary, nodes, edges };
  }

  APO.makeRng = makeRng;
  APO.generateMap = generateMap;
})(typeof window !== 'undefined' ? window : globalThis);
