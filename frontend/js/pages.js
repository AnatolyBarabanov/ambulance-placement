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
  };

  function speedPage() {
    const names = Array.from(new Set(R.runtime.map((r) => r.algorithm)));
    const series = names.map((name) => ({
      name,
      points: R.runtime.filter((r) => r.algorithm === name).map((r) => ({ x: r.n, y: r.mean_ms })),
    }));
    const sizes = Array.from(new Set(R.runtime.map((r) => r.n))).sort((a, b) => a - b);
    const lo = sizes[0], hi = sizes[sizes.length - 1];
    const at = (name, n) => R.runtime.find((r) => r.algorithm === name && r.n === n);

    let rows = '';
    for (const name of names) {
      const a = at(name, lo), b = at(name, hi);
      const measured = b.mean_ms / a.mean_ms;
      const predicted = b.theory / a.theory;
      rows += `<tr><td>${name}</td><td>${BIG_O[name] || ''}</td><td>${a.mean_ms.toFixed(3)} ms</td><td>${b.mean_ms.toFixed(3)} ms</td>
        <td>${measured.toFixed(1)}×</td><td>${predicted.toFixed(1)}×</td></tr>`;
    }

    $('page-experiments').innerHTML = `
      <div class="page-head">
        <h2>Speed tests</h2>
        <p>How long each of Bello's algorithms takes as the county grows from ${lo} to ${hi} neighborhoods (average of 30 runs each).
        Both axes are logarithmic, so a steeper line means faster growth.</p>
      </div>
      <section class="card">${APO.charts.lineChart({ series, xLabel: 'Neighborhoods in the county', yLabel: 'Time (milliseconds)', logX: true, logY: true })}</section>
      <section class="card">
        <h3>Does the measured growth match the theory?</h3>
        <p class="muted">Going from ${lo} to ${hi} neighborhoods, how many times longer each algorithm takes, next to what its time complexity predicts.
        Measured growth is usually below the prediction: Big-O is an upper bound, and at these sizes fixed costs
        (Python function calls, setting up lists) still make up much of the time, so the curves only start to bend upward at larger sizes.
        Very small times (under about 0.1 ms) are also noisy.</p>
        <table class="data">
          <tr><th>Algorithm</th><th>Time complexity</th><th>${lo} neighborhoods</th><th>${hi} neighborhoods</th><th>Measured growth</th><th>Theory predicts</th></tr>
          ${rows}
        </table>
      </section>`;
  }

  // ---------------------------------------------------------------- Tests
  const WORDS = { bfs: 'BFS', dfs: 'DFS', pcenter: 'p-center', dijkstra: 'Dijkstra', mst: 'MST', ems: 'EMS', csv: 'CSV' };
  const pretty = (name) => {
    const s = name.replace(/^test_/, '').replace(/\[.*\]$/, '').split('_').map((w) => WORDS[w] || w).join(' ');
    const param = (name.match(/\[(.*)\]$/) || [])[1];
    return s.charAt(0).toUpperCase() + s.slice(1) + (param !== undefined ? ` (case ${param})` : '');
  };
  const FILE_NAMES = {
    test_placement: 'Station placement algorithms',
    test_graph: 'Map generator and graph algorithms',
    test_real_county: 'Real Montgomery County data and optimization',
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

  // ---------------------------------------------------------------- Analysis
  function analysisPage() {
    const real = R.real;
    const plans = real.plans;

    // Table: today vs. our algorithms. Best value in each column highlighted.
    const cols = [
      { label: 'Stations', get: (m, p) => p.count, fmt: (v) => v, better: 'min' },
      { label: 'People reached in time', get: (m) => m.covered_pct, fmt: (v) => v.toFixed(1) + '%', better: 'max', tip: `Share of residents an ambulance reaches within ${real.T} minutes.` },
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

      <section class="card waiting">
        <h3>Which station matters most if one closes?</h3>
        <p class="muted">Alex's station-closure ranking will appear here once his server is running: each station removed in turn, ranked by how much coverage and the longest wait suffer.</p>
      </section>`;
  }

  // ---------------------------------------------------------------- Simulation (waits for Alex)
  function simulationPage() {
    $('page-simulation').innerHTML = `
      <div class="page-head">
        <h2>Simulation</h2>
        <p>Tests a plan with random emergency calls, where an ambulance that is already out on a call can't take the next one.</p>
      </div>
      <section class="card waiting">
        <h3>Waiting for the server</h3>
        <p class="muted">This page fills in when Alex's server is running (<code>uvicorn backend.api.main:app</code>). It will show:</p>
        <ul class="plain">
          <li>How many calls had to wait because every nearby ambulance was busy</li>
          <li>The median and 90th-percentile response time (median-of-medians selection)</li>
          <li>The distribution of response times, for normal traffic and rush hour</li>
        </ul>
      </section>`;
  }

  if (R) {
    speedPage();
    testsPage();
    analysisPage();
  }
  simulationPage();
})();
