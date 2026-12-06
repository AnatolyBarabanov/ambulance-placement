/*
 * pages.js — The Speed tests, Tests, Analysis and Simulation tabs.
 *
 * Everything comes from data/results.js, made by scripts/make_results_data.py
 * (Bello's speed measurements, the automated test results, and the real-county comparison).
 */
(function () {
  const $ = (id) => document.getElementById(id);
  const R = APO.RESULTS;
  const min = (v) => `${v.toFixed(1)} min`;

  // ---------------------------------------------------------------- Speed tests
  const BIG_O = {
    'Map Generator': 'O(n² log n)',
    BFS: 'O(V + E)',
    DFS: 'O(V + E)',
    Dijkstra: 'O((V + E) log V)',
    'Travel-Time Matrix': 'O(k (V + E) log V)',
    'Greedy P-Center': 'O(k · n + p (k + n))',
    'Greedy Set Cover': 'O(k · n · s)',
    'Greedy Max Coverage': 'O(p · k · n)',
    'Kruskal Districts': 'O(E log E + k · n)',
    'Trade-off (one lambda)': 'O(p · k · n log n)',
    'Heap Simulation': 'O(c log c + c · s)',
    'Hash Coverage Index': 'O(s · n) to build',
    'Closest Pair': 'O(n log n)',
    'Randomized QuickSort': 'O(n log n) expected',
    'Median of Medians': 'O(n)',
    'Station Closure Resilience': 'O(s · n + s log s)',
  };
  const ANATOLY = new Set(['Greedy Set Cover', 'Greedy Max Coverage', 'Kruskal Districts', 'Trade-off (one lambda)']);
  const ALEX = new Set(['Heap Simulation', 'Hash Coverage Index', 'Closest Pair', 'Randomized QuickSort', 'Median of Medians', 'Station Closure Resilience']);
  const ownerOf = (name) => (ANATOLY.has(name) ? 'Anatoly' : ALEX.has(name) ? 'Alex' : 'Bello');

  function speedPage() {
    const names = Array.from(new Set(R.runtime.map((r) => r.algorithm)));
    const seriesOf = (list) => list.map((name) => ({
      name,
      points: R.runtime.filter((r) => r.algorithm === name).map((r) => ({ x: r.n, y: r.mean_ms })),
    }));
    const sizes = Array.from(new Set(R.runtime.map((r) => r.n))).sort((a, b) => a - b);
    const lo = sizes[0], hi = sizes[sizes.length - 1];
    const at = (name, n) => R.runtime.find((r) => r.algorithm === name && r.n === n);

    let rows = '';
    for (const name of names) {
      const a = at(name, lo), b = at(name, hi);
      if (!a || !b) continue;
      const measured = b.mean_ms / a.mean_ms;
      const predicted = b.theory / a.theory;
      rows += `<tr><td>${name}<small>${ownerOf(name)}</small></td><td>${BIG_O[name] || ''}</td><td>${a.mean_ms.toFixed(3)} ms</td><td>${b.mean_ms.toFixed(3)} ms</td>
        <td>${measured.toFixed(1)}×</td><td>${predicted.toFixed(1)}×</td></tr>`;
    }

    const groups = [
      { title: 'Graph algorithms', who: 'Bello', list: names.filter((n) => ownerOf(n) === 'Bello'),
        note: 'Building the county, finding connected areas, and computing travel times.' },
      { title: 'Station placement', who: 'Anatoly', list: names.filter((n) => ownerOf(n) === 'Anatoly'),
        note: 'Travel times are computed before the timer starts, so these numbers are the placement algorithm alone. 10 stations, 8-minute target.' },
      { title: 'Simulation and analysis', who: 'Alex', list: names.filter((n) => ownerOf(n) === 'Alex'),
        note: 'Also measured with travel times ready. The simulation runs 10 × n calls with 10 stations and 2 ambulances each; closest pair uses the candidate sites as points.' },
    ].filter((g) => g.list.length);
    const charts = groups.map((g) => `
      <section class="card">
        <h3>${g.title} <small class="muted">(${g.who})</small></h3>
        <p class="muted">${g.note}</p>
        ${APO.charts.lineChart({ series: seriesOf(g.list), xLabel: 'Neighborhoods in the county', yLabel: 'Time (milliseconds)', logX: true, logY: true })}
      </section>`).join('');

    $('page-experiments').innerHTML = `
      <div class="page-head">
        <h2>Speed tests</h2>
        <p>How long each algorithm takes as the county grows from ${lo} to ${hi} neighborhoods, on the same maps for everyone.
        Both axes are logarithmic, so a steeper line means faster growth.</p>
      </div>
      ${charts}
      <section class="card">
        <h3>Does the measured growth match the theory?</h3>
        <p class="muted">Going from ${lo} to ${hi} neighborhoods, how many times longer each algorithm takes, next to what its time complexity predicts
        (n neighborhoods or values, E roads, k candidate sites, p stations, s stations (for set cover: the number it ends up choosing), c emergency calls).
        Measured growth is usually below the prediction for the fast graph algorithms: Big-O is an upper bound, and at these sizes fixed costs
        (Python function calls, setting up lists) still make up much of the time. Very small times (under about 0.1 ms) are also noisy.
        The trade-off can grow faster than its greedy part predicts, because larger maps need more swap passes before no swap helps.</p>
        <table class="data">
          <tr><th>Algorithm</th><th>Time complexity</th><th>${lo} neighborhoods</th><th>${hi} neighborhoods</th><th>Measured growth</th><th>Theory predicts</th></tr>
          ${rows}
        </table>
      </section>`;
  }

  // ---------------------------------------------------------------- Tests
  const WORDS = { bfs: 'BFS', dfs: 'DFS', pcenter: 'p-center', dijkstra: 'Dijkstra', mst: 'MST', ems: 'EMS', csv: 'CSV', api: 'API', cors: 'CORS', quicksort: 'QuickSort', rng: 'RNG' };
  const pretty = (name) => {
    const s = name.replace(/^test_/, '').replace(/\[.*\]$/, '').split('_').map((w) => WORDS[w] || w).join(' ');
    const param = (name.match(/\[(.*)\]$/) || [])[1];
    return s.charAt(0).toUpperCase() + s.slice(1) + (param !== undefined ? ` (case ${param})` : '');
  };
  const FILE_NAMES = {
    test_placement: 'Station placement algorithms',
    test_graph: 'Map generator and graph algorithms',
    test_real_county: 'Real Montgomery County data and optimization',
    test_analysis: 'Simulation, sorting, selection and closest pair',
    test_analysis_service: 'Simulation and station closure on generated counties',
    test_api: 'Server endpoints',
    test_simulation: 'Simulation and statistics',
  };

  function testsPage() {
    const files = Object.entries(R.tests);
    const all = files.flatMap(([, f]) => f.cases);
    const passed = all.filter((c) => c.status === 'passed').length;
    const byOwner = {};
    for (const [, f] of files) {
      byOwner[f.owner] = byOwner[f.owner] || { passed: 0, total: 0 };
      byOwner[f.owner].total += f.cases.length;
      byOwner[f.owner].passed += f.cases.filter((c) => c.status === 'passed').length;
    }

    let sections = '';
    files.forEach(([file, f], i) => {
      const groups = {};
      for (const c of f.cases) (groups[c.group] = groups[c.group] || []).push(c);
      let list = '';
      for (const [group, cases] of Object.entries(groups)) {
        // "TestRealOptimization" → "Real Optimization"; files without test classes get no heading
        const heading = group.replace(/^Test/, '').replace(/([a-z])([A-Z])/g, '$1 $2');
        list += `${heading ? `<h4>${heading}</h4>` : ''}<ul class="tests">`;
        for (const c of cases) list += `<li class="${c.status}"><span class="mark">${c.status === 'passed' ? '✓' : c.status === 'skipped' ? '–' : '✗'}</span>${pretty(c.name)}</li>`;
        list += '</ul>';
      }
      const ok = f.cases.filter((c) => c.status === 'passed').length;
      sections += `
        <details class="card test-file" ${i === 0 ? 'open' : ''}>
          <summary><span><b>${FILE_NAMES[file] || file}</b><small>${file}.py, by ${f.owner}${f.source !== 'this run' ? ` (from ${f.source})` : ''}</small></span>
          <span class="pill ${ok === f.cases.length ? 'good' : 'bad'}">${ok} of ${f.cases.length} passed</span></summary>
          ${list}
        </details>`;
    });

    $('page-tests').innerHTML = `
      <div class="page-head">
        <h2>Tests</h2>
        <p>Every algorithm is checked automatically: the hand-worked toy examples from the report, plus random inputs compared with brute force or Python's own results.</p>
      </div>
      <div class="readout small-readout">
        <div class="stat"><span class="stat-label">All tests</span><b>${passed} of ${all.length}</b><small>passed</small></div>
        ${Object.entries(byOwner).map(([o, v]) => `<div class="stat"><span class="stat-label">${o}</span><b>${v.passed} of ${v.total}</b><small>passed</small></div>`).join('')}
      </div>
      ${sections}
      <p class="muted small">Results from ${R.generated}. To refresh: <code>python scripts/make_results_data.py</code></p>`;
  }

  /** Vulnerability weighting: max coverage counting everyone vs. counting older and uninsured residents first. */
  function weightingCard(real) {
    if (!real.weighting) return '';
    const pct = (v) => v.toFixed(1) + '%';
    let rows = '';
    let helped = 0;
    for (const w of real.weighting) {
      const gain = w.vulnerable.vuln_pct - w.everyone.vuln_pct;
      if (gain > 0.05) helped++;
      const cost = w.vulnerable.covered_pct - w.everyone.covered_pct;
      const sign = (d) => (d > 0.05 ? '+' : d < -0.05 ? '−' : '±') + Math.abs(d).toFixed(1);
      rows += `<tr><td>${w.p}</td>
        <td>${pct(w.everyone.covered_pct)}</td><td>${pct(w.everyone.vuln_pct)}</td>
        <td>${pct(w.vulnerable.covered_pct)}</td><td class="${gain > 0.05 ? 'win' : ''}">${pct(w.vulnerable.vuln_pct)}</td>
        <td>${sign(gain)} vulnerable, ${sign(cost)} everyone</td></tr>`;
    }
    return `
      <section class="card">
        <h3>Putting vulnerable residents first</h3>
        <p class="muted">"Reach the most people" normally counts every resident the same. With vulnerability weighting it counts each block group's
        older and uninsured residents instead (Census data), so it prefers sites near them. With 40 stations almost everyone is reached either way,
        so the table uses smaller budgets. Weighting reached more vulnerable residents in ${helped} of ${real.weighting.length} budgets, usually for a small
        loss in total coverage. Greedy is only approximate, so the weighted version is not guaranteed to win every time.</p>
        <table class="data">
          <tr><th rowspan="2">Stations</th><th colspan="2">Counting everyone</th><th colspan="2">Vulnerable first</th><th rowspan="2">Change (points)</th></tr>
          <tr><th>Everyone reached</th><th>Vulnerable reached</th><th>Everyone reached</th><th>Vulnerable reached</th></tr>
          ${rows}
        </table>
      </section>`;
  }

  // ---------------------------------------------------------------- Analysis
  function analysisPage() {
    const real = R.real;
    const plans = real.plans;

    // Table: today vs. our algorithms. Best value in each column highlighted.
    const cols = [
      { label: 'Stations', get: (m, p) => p.count, fmt: (v) => v, better: 'min' },
      { label: 'People reached in time', get: (m) => m.covered_pct, fmt: (v) => v.toFixed(1) + '%', better: 'max', tip: `Share of residents an ambulance reaches within ${real.T} minutes.` },
      { label: 'Vulnerable residents reached', get: (m) => m.vuln_pct, fmt: (v) => (v === undefined ? '—' : v.toFixed(1) + '%'), better: 'max', tip: `Share of older and uninsured residents (Census data) reached within ${real.T} minutes.` },
      { label: 'Average response', get: (m) => m.avg, fmt: min, better: 'min', tip: 'Average minutes for an ambulance to arrive, weighted by how many people live in each block group.' },
      { label: 'Longest wait', get: (m) => m.worst, fmt: min, better: 'min', tip: 'Minutes to reach the hardest-to-reach block group.' },
      { label: 'Slowest 10% average', get: (m) => m.worst10_avg, fmt: min, better: 'min', tip: 'Average wait in the 10% of block groups that wait longest. Used as the fairness score.' },
    ];
    const best = cols.map((c) => {
      const vals = plans.map((p) => c.get(p.metrics, p));
      return c.better === 'max' ? Math.max(...vals) : Math.min(...vals);
    });
    let table = `<tr><th>Plan</th>${cols.map((c) => `<th>${c.label}${c.tip ? ` <span class="info" data-tip="${c.tip}">i</span>` : ''}</th>`).join('')}</tr>`;
    for (const p of plans) {
      table += `<tr><td><b>${p.name}</b><small>${p.tech}${p.owner ? `, ${p.owner}` : ''}</small></td>`;
      cols.forEach((c, i) => {
        const v = c.get(p.metrics, p);
        table += `<td class="${Math.abs(v - best[i]) < 1e-9 ? 'win' : ''}">${c.fmt(v)}</td>`;
      });
      table += '</tr>';
    }

    // Who waits: % reached in time by area type, today vs. each algorithm (HTML bars).
    const areas = ['urban', 'suburban', 'rural'];
    let bars = '';
    for (const a of areas) {
      bars += `<div class="bar-group"><div class="bar-title">${a[0].toUpperCase() + a.slice(1)}<small>${plans[0].metrics.by_area[a].people.toLocaleString()} people</small></div>`;
      plans.forEach((p, i) => {
        const v = p.metrics.by_area[a].covered_pct;
        bars += `<div class="bar-row"><span class="bar-label">${p.name}</span><span class="bar"><span class="fill s${i}" style="width:${v}%"></span></span><span class="bar-value">${v.toFixed(1)}%</span></div>`;
      });
      bars += '</div>';
    }
    const today = plans[0].metrics.by_area.rural.covered_pct;
    const bestRural = Math.max(...plans.slice(1).map((p) => p.metrics.by_area.rural.covered_pct));

    // Trade-off: merge λ values that gave the same placement, mark the best (Pareto) points.
    const merged = [];
    for (const pt of real.curve) {
      const same = merged.find((m) => Math.abs(m.x - pt.covered_pct) < 1e-6 && Math.abs(m.y - pt.worst) < 1e-6);
      if (same) same.lams.push(pt.lam);
      else merged.push({ x: pt.covered_pct, y: pt.worst, lams: [pt.lam] });
    }
    for (const p of merged) {
      p.best = !merged.some((q) => q !== p && q.x >= p.x && q.y <= p.y && (q.x > p.x || q.y < p.y));
      const l = p.lams;
      const name = `λ ${l.length > 1 ? `${l[0]}–${l[l.length - 1]}` : l[0]}`;
      p.label = p.best ? name : ''; // only the best points get a printed label; the rest show it on hover
      p.title = `${name}: ${p.x.toFixed(1)}% reached, longest wait ${p.y.toFixed(1)} min`;
    }
    const frontier = merged.filter((p) => p.best).sort((a, b) => a.x - b.x);
    const f0 = frontier[0], f1 = frontier[1] || frontier[0], fN = frontier[frontier.length - 1];

    $('page-analysis').innerHTML = `
      <div class="page-head">
        <h2>Analysis</h2>
        <p>Results on the real Montgomery County: ${plans[0].metrics.people.toLocaleString()} residents in 594 block groups, an ambulance goal of ${real.T} minutes, normal traffic.</p>
      </div>

      <section class="card">
        <h3>Today's stations vs. our algorithms</h3>
        <p class="muted">Each algorithm gets the same budget as today (${real.p} stations), except "Fewest stations", which picks its own number.</p>
        <table class="data plans">${table}</table>
      </section>

      <section class="card">
        <h3>Who is reached in time: city, suburbs and countryside</h3>
        <p class="muted">Today, ${today.toFixed(1)}% of rural residents are reached within ${real.T} minutes. With the same number of stations in better places, that rises to ${bestRural.toFixed(1)}%.</p>
        <div class="bars">${bars}</div>
      </section>

      <section class="card">
        <h3>The trade-off between reaching the most people and helping the worst-off area</h3>
        <p class="muted">If the county could afford only ${real.curve_p} stations, the weight λ decides what to favour (0 = the worst-off area, 1 = the most people).
        Going from ${f0.x.toFixed(1)}% to ${f1.x.toFixed(1)}% of people reached costs ${(f1.y - f0.y).toFixed(1)} extra minutes of longest wait${fN !== f1 ? `; the last step to ${fN.x.toFixed(1)}% costs ${(fN.y - f1.y).toFixed(1)} more` : ''}.
        Larger dots joined by the line are the best choices: no other point beats them on both goals.</p>
        ${APO.charts.scatterChart({ points: merged, frontier, xLabel: 'People reached in time (%)', yLabel: 'Longest wait (minutes)' })}
      </section>

      ${weightingCard(real)}

${closureCard(real)}`;
  }

  // ---------------------------------------------------------------- Simulation (waits for Alex)
  // ---------------------------------------------------------------- Station closure (Alex)
  const people = (n) => Math.round(n).toLocaleString();

  /** Ranking table for one plan: which closures hurt most. */
  function closureTable(ranking, baseline, top = 5) {
    let rows = '';
    for (const x of ranking.slice(0, top)) {
      rows += `<tr><td>${x.name || 'Station at #' + x.station}</td>
        <td>${x.people_lost !== undefined ? people(x.people_lost) : x.areas_lost.length + ' areas'}</td>
        <td>${(baseline.coverage - x.coverage_drop).toFixed(1)}%</td><td>${x.worst_after.toFixed(1)} min</td></tr>`;
    }
    return `<table class="data">
      <tr><th>If this station closes</th><th>People no longer reached in time</th><th>Reached in time after</th><th>Longest wait after</th></tr>
      ${rows}</table>`;
  }

  function closureCard(real) {
    if (!real.closure) return '';
    const parts = real.closure.map((c) => {
      const critical = c.ranking.filter((x) => x.coverage_drop >= 1).length;
      return `<div>
        <h4>${c.plan} <small class="muted">(${c.count} stations, ${c.baseline.coverage.toFixed(1)}% reached now)</small></h4>
        <p class="muted">${critical} of ${c.count} stations each protect at least 1% of residents on their own. The worst single closure leaves
        ${people(c.ranking[0].people_lost)} people outside ${real.T} minutes.</p>
        ${closureTable(c.ranking, c.baseline)}
      </div>`;
    });
    return `
      <section class="card">
        <h3>Which station matters most if one closes?</h3>
        <p class="muted">Each station is closed in turn and the plan is checked again (Alex's station closure analysis, using a hash coverage index
        and randomized QuickSort for the ranking). A station matters most when many residents are reached in time by it and no other station.</p>
        <div class="closure-grid">${parts.join('')}</div>
      </section>`;
  }

  // ---------------------------------------------------------------- Simulation (Alex)
  /** Share of calls in each response-time band, one bar per plan. */
  const HIST_CAP = 30; // minutes: everything slower goes into one "over 30 min" row

  /** Alex's 2-minute bins, with everything over HIST_CAP merged into one row. */
  const HIST_STEP = 4; // minutes per row (Alex's bins are 2 minutes wide; two are added together)
  function capBins(histogram) {
    const out = [];
    for (let from = 0; from < HIST_CAP; from += HIST_STEP) {
      const to = Math.min(from + HIST_STEP, HIST_CAP);
      out.push({ from, to, count: histogram.filter((b) => b.from >= from && b.to <= to).reduce((a, b) => a + b.count, 0) });
    }
    out.push({ from: HIST_CAP, to: null, count: histogram.filter((b) => b.to > HIST_CAP).reduce((a, b) => a + b.count, 0) });
    return out;
  }

  function histogramBars(list, names) {
    const capped = list.map((sim) => capBins(sim.histogram));
    const share = capped.map((bins) => { const t = bins.reduce((a, b) => a + b.count, 0) || 1; return bins.map((b) => (100 * b.count) / t); });
    const top = Math.max(...share.flat(), 1); // the longest bar fills the row
    let html = '';
    capped[0].forEach((bin, i) => {
      html += `<div class="hist-row"><span class="bar-label">${bin.to === null ? `over ${bin.from} min` : `${bin.from}–${bin.to} min`}</span><span class="hist-bars">`;
      capped.forEach((bins, k) => {
        const pct = share[k][i];
        html += `<span class="bar-row"><span class="bar"><span class="fill s${k}" style="width:${(100 * pct) / top}%"></span></span><span class="bar-value">${pct.toFixed(1)}%</span></span>`;
      });
      html += '</span></div>';
    });
    const key = names.map((n, k) => `<span><i class="swatch s${k}"></i>${n}</span>`).join('');
    return `<div class="hist-key">${key}</div><div class="hist">${html}</div>`;
  }

  const dur = (m) => (m >= 120 ? `${(m / 60).toFixed(0)} hours` : `${m.toFixed(1)} min`);

  function simStats(sim) {
    return `<div class="readout small-readout">
      <div class="stat"><span class="stat-label">Half of calls reached within</span><b>${dur(sim.median_min)}</b><small>median</small></div>
      <div class="stat"><span class="stat-label">9 in 10 reached within</span><b>${dur(sim.p90_min)}</b><small>90th percentile</small></div>
      <div class="stat"><span class="stat-label">Calls that waited</span><b>${sim.waited.toLocaleString()}</b><small>every ambulance busy</small></div>
      <div class="stat"><span class="stat-label">Simulated calls</span><b>${sim.calls.toLocaleString()}</b><small>${sim.runtimeMs !== undefined ? sim.runtimeMs.toFixed(0) + ' ms on the server' : 'precomputed'}</small></div>
    </div>`;
  }

  function realSimulationCards(real) {
    if (!real || !real.simulation) return '';
    const sims = real.simulation;
    const plans = Array.from(new Set(sims.map((x) => x.plan)));
    const scenarios = Array.from(new Set(sims.map((x) => x.scenario)));
    const find = (plan, sc, amb) => sims.find((x) => x.plan === plan && x.scenario === sc && x.ambulances === amb);
    let rows = '';
    for (const sc of scenarios) {
      for (const amb of [1, 2]) {
        const cells = plans.map((p) => { const x = find(p, sc, amb); return `<td>${x.median_min.toFixed(1)} min</td><td>${x.p90_min.toFixed(1)} min</td>`; }).join('');
        const gap = find(plans[0], sc, amb).mean_gap;
        rows += `<tr><td>${sc}<small>a call every ${gap} min on average</small></td><td>${amb}</td>${cells}</tr>`;
      }
    }
    const nobodyWaited = sims.every((x) => x.waited === 0);
    const busy = scenarios[scenarios.length - 1];
    const a = find(plans[0], busy, 1), b = find(plans[1], busy, 1);
    return `
      <section class="card">
        <h3>Montgomery County: today's stations vs. reaching the most people</h3>
        <p class="muted">${real.sim_calls.toLocaleString()} random calls, more likely where more people live. The closest station with a free ambulance
        responds; an ambulance is busy for the trip, 10–30 minutes on scene and the trip back. Same random calls for both plans.</p>
        <table class="data">
          <tr><th rowspan="2">Scenario</th><th rowspan="2">Ambulances per station</th>${plans.map((p) => `<th colspan="2">${p}</th>`).join('')}</tr>
          <tr>${plans.map(() => '<th>Half reached within</th><th>9 in 10 within</th>').join('')}</tr>
          ${rows}
        </table>
        <p class="muted">${nobodyWaited ? 'No caller had to wait for an ambulance to come free: with 40 stations one is always free somewhere. But it may be much farther away, which is what pushes the times up on busy days. ' : ''}
        Today's stations answer faster than the plan that reaches the most people within ${real.T} minutes, even though that plan covers more of the county:
        maximum coverage spreads stations out to reach the edges, while today's stations sit closer to where most calls come from.
        Coverage on a map and response times under load are different goals.</p>
      </section>
      <section class="card">
        <h3>Response times on a very busy day <small class="muted">(1 ambulance per station, share of calls)</small></h3>
        ${histogramBars([a, b], plans)}
      </section>`;
  }

  function simulationPage() {
    const real = R && R.real;
    $('page-simulation').innerHTML = `
      <div class="page-head">
        <h2>Simulation</h2>
        <p>Tests a plan with random emergency calls over time, where an ambulance that is already out on a call can't take the next one
        (Alex's discrete event simulation with a heap; the median and 9-in-10 times use median-of-medians selection).</p>
      </div>
      ${realSimulationCards(real)}
      <section class="card" id="liveSim">
        <h3>Run it on your plan</h3>
        <p class="muted" id="liveStatus"></p>
        <div class="live-form">
          <label class="field"><span>Ambulances per station</span><select id="simAmb"><option>1</option><option selected>2</option><option>3</option></select></label>
          <label class="field"><span>A call every</span><select id="simGap"><option value="2">2 minutes (very busy)</option><option value="5" selected>5 minutes</option><option value="15">15 minutes (quiet)</option></select></label>
          <label class="field"><span>Number of calls</span><select id="simCalls"><option>1000</option><option selected>3000</option><option>10000</option></select></label>
          <label class="field"><span>Traffic</span><select id="simTraffic"><option value="normal">Normal</option><option value="rush">Rush hour</option></select></label>
          <button class="btn primary" id="simRun">Run simulation</button>
        </div>
        <div id="liveResult"></div>
      </section>`;

    const d = () => APO.dashboard && APO.dashboard.state;
    function status() {
      const S = d();
      if (!S || !(S.engine instanceof APO.ApiClient)) return { ok: false, msg: 'Needs the server. In a terminal in the project folder, run <code>uvicorn backend.api.main:app</code>, then open <a href="http://localhost:8000">http://localhost:8000</a>.' };
      if (!S.run || !S.run.stations.length) return { ok: false, msg: 'Place stations on "Plan stations" first.' };
      const where = S.real ? 'in Montgomery County' : `on a generated county of ${S.map.nodes.length} neighborhoods`;
      return { ok: true, msg: `Current plan: <b>${APO.dashboard.runName(S.run)}</b>, ${S.run.stations.length} stations ${where}. Change it on "Plan stations".` };
    }
    function showStatus() {
      const st = status();
      $('liveStatus').innerHTML = st.msg;
      $('simRun').disabled = !st.ok;
    }
    showStatus();
    document.querySelector('.tab[data-tab="simulation"]').addEventListener('click', showStatus);

    $('simRun').addEventListener('click', async () => {
      const S = d();
      if (!status().ok) return showStatus();
      const btn = $('simRun');
      btn.disabled = true;
      btn.textContent = 'Running…';
      const traffic = $('simTraffic').value;
      const county = S.real ? 'real' : 'generated';
      const stationName = (id) => (S.map.nodes[id] && S.map.nodes[id].name) || (S.real ? `New site (block group #${id})` : `Station at neighborhood #${id}`);
      try {
        const [sim, closure] = await Promise.all([
          S.engine.simulate({ stations: S.run.stations, ambulances_per_station: +$('simAmb').value, calls: +$('simCalls').value,
            traffic, rng_seed: 1, mean_gap: +$('simGap').value, county }),
          S.engine.resilience({ stations: S.run.stations, T: S.run.T, traffic, county }),
        ]);
        const overloaded = sim.waited > sim.calls / 2;
        $('liveResult').innerHTML = `${overloaded ? `<p class="error">More calls than these ambulances can handle: ${sim.waited.toLocaleString()} of ${sim.calls.toLocaleString()} callers waited, and the waiting line keeps growing. Add ambulances or stations, or choose fewer calls.</p>` : ''}
          ${simStats(sim)}
          <h4>Response times</h4>${histogramBars([sim], ['This plan'])}
          <h4>If one station closes <small class="muted">(${closure.baseline.coverage.toFixed(1)}% reached in time now)</small></h4>
          ${closureTable(closure.ranking.map((x) => ({ ...x, name: stationName(x.station), people_lost: x.areas_lost.reduce((sum, v) => sum + S.map.nodes[v].population, 0) })), closure.baseline)}`;
      } catch (e) {
        $('liveResult').innerHTML = `<p class="error">The server could not run this: ${e.message}</p>`;
      } finally {
        btn.textContent = 'Run simulation';
        showStatus();
      }
    });
  }

  if (R) {
    speedPage();
    testsPage();
    analysisPage();
  }
  simulationPage();
})();
