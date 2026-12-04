/*
 * charts.js — Two small SVG chart helpers (no library needed, works offline, follows the theme).
 *
 *   lineChart({ series, xLabel, yLabel, logX, logY })     one line per series, e.g. runtime vs. size
 *   scatterChart({ points, xLabel, yLabel, frontier })     labelled points, best ones joined by a line
 *
 * Both return an SVG string. Colours come from CSS classes (.s0 … .s5) so dark mode works.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});
  const W = 720, H = 360, L = 64, R = 150, T = 20, B = 52; // size and margins (R leaves room for labels)

  const log10 = Math.log10;
  const fmt = (v) => (v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v >= 1 ? v.toFixed(1) : v >= 0.1 ? v.toFixed(2) : v.toFixed(3));

  /** Linear or log scale from [lo, hi] to pixels [a, b]. */
  function scale(lo, hi, a, b, log) {
    const f = log ? log10 : (v) => v;
    const l = f(lo), h = f(hi);
    return (v) => a + ((f(v) - l) / (h - l || 1)) * (b - a);
  }

  /** "Nice" tick values: powers of ten for log axes, round steps for linear ones. */
  function ticks(lo, hi, log) {
    if (log) {
      const out = [];
      for (let e = Math.floor(log10(lo)); e <= Math.ceil(log10(hi)); e++) out.push(10 ** e);
      return out.filter((v) => v >= lo / 1.001 && v <= hi * 1.001);
    }
    const step = [1, 2, 5, 10].map((m) => m * 10 ** Math.floor(log10((hi - lo) / 5))).find((s) => (hi - lo) / s <= 6);
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(6));
    return out;
  }

  function axes(xs, ys, xTicks, yTicks, xLabel, yLabel) {
    let s = '';
    for (const t of yTicks) s += `<line x1="${L}" x2="${W - R}" y1="${ys(t)}" y2="${ys(t)}" class="grid"/><text x="${L - 8}" y="${ys(t) + 4}" class="tick" text-anchor="end">${fmt(t)}</text>`;
    for (const t of xTicks) s += `<text x="${xs(t)}" y="${H - B + 18}" class="tick" text-anchor="middle">${fmt(t)}</text>`;
    s += `<line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" class="axis"/>`;
    s += `<text x="${(L + W - R) / 2}" y="${H - 10}" class="axis-label" text-anchor="middle">${xLabel}</text>`;
    s += `<text x="14" y="${(T + H - B) / 2}" class="axis-label" text-anchor="middle" transform="rotate(-90 14 ${(T + H - B) / 2})">${yLabel}</text>`;
    return s;
  }

  function lineChart({ series, xLabel, yLabel, logX = false, logY = false }) {
    const all = series.flatMap((s) => s.points);
    const xLo = Math.min(...all.map((p) => p.x)), xHi = Math.max(...all.map((p) => p.x));
    let yLo = Math.min(...all.map((p) => p.y)), yHi = Math.max(...all.map((p) => p.y));
    if (logY) { yLo = 10 ** Math.floor(log10(yLo)); yHi = 10 ** Math.ceil(log10(yHi)); }
    const xs = scale(xLo, xHi, L, W - R, logX);
    const ys = scale(yLo, yHi, H - B, T, logY);
    let svg = `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="${yLabel} by ${xLabel}">`;
    svg += axes(xs, ys, Array.from(new Set(all.map((p) => p.x))).sort((a, b) => a - b), ticks(yLo, yHi, logY), xLabel, yLabel);
    // Place series labels at the right end, nudged apart so they don't overlap.
    const ends = series.map((s, i) => ({ i, y: ys(s.points[s.points.length - 1].y) })).sort((a, b) => a.y - b.y);
    for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 15) ends[k].y = ends[k - 1].y + 15;
    series.forEach((s, i) => {
      const d = s.points.map((p, k) => `${k ? 'L' : 'M'}${xs(p.x).toFixed(1)} ${ys(p.y).toFixed(1)}`).join('');
      svg += `<path d="${d}" class="line s${i}"/>`;
      for (const p of s.points) svg += `<circle cx="${xs(p.x)}" cy="${ys(p.y)}" r="3.5" class="dot s${i}"><title>${s.name}: ${fmt(p.y)} at ${p.x}</title></circle>`;
      const last = s.points[s.points.length - 1];
      const ly = ends.find((e) => e.i === i).y;
      svg += `<text x="${xs(last.x) + 10}" y="${ly + 4}" class="series-label s${i}">${s.name}</text>`;
    });
    return svg + '</svg>';
  }

  function scatterChart({ points, xLabel, yLabel, frontier = [] }) {
    const pad = (lo, hi) => [lo - (hi - lo) * 0.12 - 0.1, hi + (hi - lo) * 0.12 + 0.1];
    const [xLo, xHi] = pad(Math.min(...points.map((p) => p.x)), Math.max(...points.map((p) => p.x)));
    const [yLo, yHi] = pad(Math.min(...points.map((p) => p.y)), Math.max(...points.map((p) => p.y)));
    const xs = scale(xLo, xHi, L, W - R, false);
    const ys = scale(yLo, yHi, H - B, T, false);
    let svg = `<svg viewBox="0 0 ${W} ${H}" class="chart" role="img" aria-label="${yLabel} against ${xLabel}">`;
    svg += axes(xs, ys, ticks(xLo, xHi, false), ticks(yLo, yHi, false), xLabel, yLabel);
    if (frontier.length > 1) {
      const d = frontier.map((p, k) => `${k ? 'L' : 'M'}${xs(p.x).toFixed(1)} ${ys(p.y).toFixed(1)}`).join('');
      svg += `<path d="${d}" class="line frontier"/>`;
    }
    for (const p of points) {
      svg += `<circle cx="${xs(p.x)}" cy="${ys(p.y)}" r="${p.best ? 6 : 4.5}" class="dot ${p.best ? 'best' : 'other'}"><title>${p.title}</title></circle>`;
      if (p.label) svg += `<text x="${xs(p.x) + 9}" y="${ys(p.y) - 8}" class="point-label${p.best ? ' best' : ''}">${p.label}</text>`;
    }
    return svg + '</svg>';
  }

  APO.charts = { lineChart, scatterChart };
})(typeof window !== 'undefined' ? window : globalThis);
