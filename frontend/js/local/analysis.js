/*
 * analysis.js — Statistics algorithms (offline fallback for Alex's simulation/*.py)
 *
 *   closestPair(points)         divide and conquer, O(n log n)   (lectures 3–4)
 *   quickSort(arr, cmp, rng)    random pivot, O(n log n) expected (lecture 5)
 *   select(values, k)           median-of-medians, O(n) worst     (lecture 6)
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  /** Closest pair of points. points: [{id, x, y}]. Returns {a, b, dist} or null. */
  function closestPair(points) {
    if (points.length < 2) return null;
    const px = points.slice().sort((p, q) => p.x - q.x);
    const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);

    function brute(arr) {
      let best = { a: null, b: null, dist: Infinity };
      for (let i = 0; i < arr.length; i++)
        for (let j = i + 1; j < arr.length; j++) {
          const d = dist(arr[i], arr[j]);
          if (d < best.dist) best = { a: arr[i], b: arr[j], dist: d };
        }
      return best;
    }

    // T(n) = 2T(n/2) + O(n log n) here (strip sorted each level); O(n log n) with presorting by y.
    function solve(arr) {
      if (arr.length <= 3) return brute(arr);
      const mid = arr.length >> 1;
      const midX = arr[mid].x;
      const left = solve(arr.slice(0, mid));
      const right = solve(arr.slice(mid));
      let best = left.dist < right.dist ? left : right;
      const strip = arr.filter((p) => Math.abs(p.x - midX) < best.dist).sort((p, q) => p.y - q.y);
      for (let i = 0; i < strip.length; i++)
        for (let j = i + 1; j < strip.length && strip[j].y - strip[i].y < best.dist; j++) {
          const d = dist(strip[i], strip[j]);
          if (d < best.dist) best = { a: strip[i], b: strip[j], dist: d };
        }
      return best;
    }
    return solve(px);
  }

  /** In-place QuickSort with a random pivot (Lomuto partition). */
  function quickSort(arr, cmp, rng = Math.random) {
    function sort(lo, hi) {
      while (lo < hi) {
        const pi = lo + Math.floor(rng() * (hi - lo + 1));
        [arr[pi], arr[hi]] = [arr[hi], arr[pi]];
        const pivot = arr[hi];
        let i = lo;
        for (let j = lo; j < hi; j++) {
          if (cmp(arr[j], pivot) < 0) { [arr[i], arr[j]] = [arr[j], arr[i]]; i++; }
        }
        [arr[i], arr[hi]] = [arr[hi], arr[i]];
        // Recurse on the smaller side, loop on the larger (keeps stack depth O(log n)).
        if (i - lo < hi - i) { sort(lo, i - 1); lo = i + 1; } else { sort(i + 1, hi); hi = i - 1; }
      }
    }
    sort(0, arr.length - 1);
    return arr;
  }

  /** k-th smallest (0-based) value using median-of-medians. Worst case O(n). */
  function select(values, k) {
    let arr = values.slice();
    for (;;) {
      if (arr.length <= 10) return arr.slice().sort((a, b) => a - b)[k];
      const medians = [];
      for (let i = 0; i < arr.length; i += 5) {
        const g = arr.slice(i, i + 5).sort((a, b) => a - b);
        medians.push(g[g.length >> 1]);
      }
      const pivot = select(medians, medians.length >> 1);
      const lows = arr.filter((v) => v < pivot);
      const pivots = arr.filter((v) => v === pivot);
      if (k < lows.length) arr = lows;
      else if (k < lows.length + pivots.length) return pivot;
      else { k -= lows.length + pivots.length; arr = arr.filter((v) => v > pivot); }
    }
  }

  /** Percentile (0–100) via selection, nearest-rank method. */
  function percentile(values, pct) {
    if (!values.length) return NaN;
    const k = Math.min(values.length - 1, Math.max(0, Math.ceil((pct / 100) * values.length) - 1));
    return select(values, k);
  }

  APO.closestPair = closestPair;
  APO.quickSort = quickSort;
  APO.select = select;
  APO.percentile = percentile;
})(typeof window !== 'undefined' ? window : globalThis);
