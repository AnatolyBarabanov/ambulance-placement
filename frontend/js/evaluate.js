/*
 * evaluate.js — Turns a set of stations into everything the Dashboard shows.
 *
 * Runs in the browser in both online and offline mode, because dragging a station
 * must recalculate instantly. Needs one travel-time row per station.
 *
 *   evaluatePlacement({map, stations, rowOf, T, mainIds})
 *     → { resp, nearest, metrics, slowest, closest }
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  function evaluatePlacement({ map, stations, rowOf, T, mainIds }) {
    const n = map.nodes.length;
    const resp = new Float64Array(n).fill(Infinity);
    const nearest = new Int32Array(n).fill(-1);

    // Response time = travel time from the nearest station. O(p · n)
    for (const s of stations) {
      const row = rowOf(s);
      for (let v = 0; v < n; v++) {
        if (row[v] < resp[v]) { resp[v] = row[v]; nearest[v] = s; }
      }
    }

    let totalPop = 0;
    let coveredPop = 0;
    let reachPop = 0;
    let weighted = 0;
    let worst = 0;
    let vulnTotal = 0; // "vulnerable residents" = people × share who are older or uninsured
    let vulnCovered = 0;
    const reachTimes = [];
    for (const node of map.nodes) {
      totalPop += node.population;
      const vw = node.population * (node.vulnerability || 0);
      vulnTotal += vw;
      const r = resp[node.id];
      if (!Number.isFinite(r)) continue;
      reachPop += node.population;
      weighted += r * node.population;
      if (r > worst) worst = r;
      if (r <= T) { coveredPop += node.population; vulnCovered += vw; }
      reachTimes.push(r);
    }

    // Top 10 slowest neighborhoods: QuickSort by response time, slowest first.
    const ranked = map.nodes.filter((v) => Number.isFinite(resp[v.id])).map((v) => v.id);
    APO.quickSort(ranked, (a, b) => resp[b] - resp[a], APO.makeRng(map.seed));
    const slowest = ranked.slice(0, 10);

    // Closest pair of stations (divide and conquer), distance in miles.
    const pts = stations.map((s) => ({ id: s, x: map.nodes[s].x, y: map.nodes[s].y }));
    const cp = APO.closestPair(pts);
    const closest = cp ? { a: cp.a.id, b: cp.b.id, miles: cp.dist * map.milesPerUnit } : null;

    // Station-only points (real county) are not neighborhoods, so they're never "unreachable".
    const unreachable = map.nodes.filter((v) => !mainIds.has(v.id) && !v.siteOnly).map((v) => v.id);

    const metrics = {
      stations: stations.length,
      coveredPct: totalPop ? (100 * coveredPop) / totalPop : 0,
      vulnPct: vulnTotal ? (100 * vulnCovered) / vulnTotal : NaN,
      avg: reachPop ? weighted / reachPop : NaN,
      worst,
      median: APO.percentile(reachTimes, 50),
      p90: APO.percentile(reachTimes, 90),
      unreachable: unreachable.length,
    };
    return { resp, nearest, metrics, slowest, closest, unreachable };
  }

  APO.evaluatePlacement = evaluatePlacement;
})(typeof window !== 'undefined' ? window : globalThis);
