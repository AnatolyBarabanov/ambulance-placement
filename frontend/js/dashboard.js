/*
 * dashboard.js — Dashboard controller.
 *
 * Rule: the CURRENT RUN is the single source of truth for the map, overlays and the
 * four tiles. Placements A and B are frozen snapshots used only by the comparison table.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});
  const $ = (id) => document.getElementById(id);

  const S = {
    engine: null,
    map: null,
    mainIds: new Set(),
    rows: new Map(), // station id -> travel row for the current view
    view: 'normal', // which traffic the map/tiles show
    run: null, // { algorithm, stations, districtOf, runtimeMs, placedWith, T, p, manualFrom, history, ghost, notCoverable }
    ev: null, // evaluation of the current run
    A: null,
    B: null,
    theme: 'light',
    busy: false,
    focus: null, // the station whose service area is highlighted (after clicking it)
    real: false, // true while the real Montgomery County is loaded
    realEngine: null,
  };

  // The real county always runs in the browser on Bello's data; generated counties use the server if it's running.
  const eng = () => (S.real ? S.realEngine : S.engine);
  const isReal = () => $('cfgSize').value === 'real';

  // ---------------- Controls ----------------
  function controls() {
    return {
      size: $('cfgSize').value, // a number of neighborhoods, or "real"
      seed: Math.max(1, Math.floor(+$('cfgSeed').value || 1)),
      p: +$('cfgP').value,
      T: +$('cfgT').value,
      traffic: document.querySelector('input[name="traffic"]:checked').value,
      ambulances: +$('cfgAmb').value,
      algorithm: document.querySelector('input[name="algo"]:checked').value,
      // Only "Reach the most people" uses weights, so the option only counts there.
      vulnerable: $('cfgVuln').checked && document.querySelector('input[name="algo"]:checked').value === 'maxcover',
      overlays: {
        districts: $('ovDistricts').checked,
        slowest: $('ovSlowest').checked,
        closest: $('ovClosest').checked,
        unreach: $('ovUnreach').checked,
        sites: $('ovSites').checked,
      },
    };
  }

  function updatePField() {
    const { algorithm } = controls();
    const sel = $('cfgP');
    const keep = sel.dataset.value || String(APO.config.DEFAULTS.p);
    sel.innerHTML = '';
    if (algorithm === 'setcover') {
      sel.add(new Option('Chosen automatically', '0'));
      sel.disabled = true;
    } else {
      const max = isReal() ? 60 : 12;
      for (let i = 1; i <= max; i++) sel.add(new Option(String(i), String(i)));
      sel.value = Number(keep) <= max ? keep : String(APO.config.DEFAULTS.p);
      sel.disabled = false;
    }
    $('pLabel').textContent = algorithm === 'kruskal' ? 'Number of districts' : 'Number of stations';
    $('vulnRow').classList.toggle('hidden', algorithm !== 'maxcover');
  }

  function markStale() {
    if (!S.run) return;
    const c = controls();
    const hint = $('runHint');
    if (S.run.algorithm === 'today' && !S.run.manualFrom) {
      hint.textContent = 'Showing today\'s 40 real stations (saved as Plan A). Pick a method and press "Place stations" to compare.';
      hint.classList.remove('stale');
      return;
    }
    const changed =
      c.algorithm !== S.run.algorithm ||
      (c.algorithm !== 'setcover' && c.p !== S.run.p) ||
      (c.traffic === 'rush') !== (S.run.placedWith === 'rush') ||
      c.vulnerable !== !!S.run.vulnerable ||
      ((c.algorithm === 'setcover' || c.algorithm === 'maxcover') && c.T !== S.run.T);
    hint.textContent = changed ? 'Settings changed. Press "Place stations" to update the map.' : '';
    hint.classList.toggle('stale', changed);
  }

  // ---------------- Data flow ----------------
  async function loadMap() {
    const c = controls();
    S.real = c.size === 'real';
    setRealMode();
    setBusy(true, 'Building the county…');
    $('mapLoading').classList.remove('hidden');
    await new Promise((r) => setTimeout(r, 30)); // let the browser show the message first
    try {
      const map = await eng().getMap({ n: Number(c.size), seed: c.seed });
      S.map = map;
      S.mainIds = new Set(map.nodes.filter((v) => map.componentOf[v.id] === 0).map((v) => v.id));
      S.mapView.setMap(map);
      S.A = null;
      S.B = null;
      if (S.real) await showToday();
      else await runPlacement();
    } catch (err) {
      toast('Could not load the map: ' + err.message);
    } finally {
      setBusy(false);
      $('mapLoading').classList.add('hidden');
    }
  }

  /** Real county only: show today's 40 real EMS stations and save them as Plan A. */
  /** keepCompare: the reset button puts today's stations back without overwriting a saved Plan A. */
  async function showToday(keepCompare = false) {
    const c = controls();
    const placedWith = c.traffic === 'rush' ? 'rush' : 'normal';
    S.run = {
      algorithm: 'today', stations: S.map.today.slice(), districtOf: null, runtimeMs: undefined, baseRuntimeMs: undefined,
      notCoverable: [], placedWith, T: c.T, p: c.p, manualFrom: null, history: [], ghost: null,
    };
    S.view = placedWith;
    syncViewSwitch();
    await refresh();
    if (!keepCompare) S.A = snapshot();
    renderCompare();
    markStale();
  }

  /** Switching between the real county and generated ones: station limits, districts, hints. */
  function setRealMode() {
    const sel = $('cfgP');
    if (S.real) sel.dataset.value = '40';
    else if (Number(sel.dataset.value) > 12) sel.dataset.value = String(APO.config.DEFAULTS.p);
    const kruskal = document.querySelector('input[name="algo"][value="kruskal"]');
    kruskal.disabled = S.real;
    kruskal.closest('.method').classList.toggle('disabled', S.real);
    kruskal.closest('.method').title = S.real ? 'Needs a road network between all neighborhoods; available on generated counties.' : '';
    if (S.real && kruskal.checked) document.querySelector('input[name="algo"][value="pcenter"]').checked = true;
    $('mapHint').textContent = S.real
      ? 'Drag a station onto a small ring (a possible site). Scroll to zoom.'
      : 'Drag a station to try another spot. Scroll to zoom.';
    $('seedRow').classList.toggle('hidden', S.real);
    $('mapWrap').classList.toggle('tall', S.real);
    updatePField();
  }

  async function runPlacement() {
    const c = controls();
    const placedWith = c.traffic === 'rush' ? 'rush' : 'normal';
    setBusy(true, 'Placing stations…');
    try {
      const pl = await eng().place({ algorithm: c.algorithm, T: c.T, p: c.p, traffic: placedWith, mainIds: S.mainIds, vulnerable: c.vulnerable });
      S.run = {
        algorithm: c.algorithm,
        vulnerable: c.vulnerable,
        stations: pl.stations.slice(),
        districtOf: pl.districtOf,
        runtimeMs: pl.runtimeMs,
        baseRuntimeMs: pl.runtimeMs,
        notCoverable: pl.notCoverable || [],
        placedWith,
        T: c.T,
        p: c.p,
        manualFrom: null,
        history: [],
        ghost: null,
      };
      S.view = placedWith;
      if (!pl.districtOf && $('ovDistricts').checked) $('ovDistricts').checked = false;
      syncViewSwitch();
      await refresh();
      markStale();
    } catch (err) {
      toast('Placement failed: ' + err.message);
    } finally {
      setBusy(false);
    }
  }

  /** Re-evaluates the current run (after a run, a drag, a T change or a view switch). */
  async function refresh() {
    if (!S.run) return;
    const c = controls();
    S.rows = new Map();
    await Promise.all(
      S.run.stations.map(async (s) => S.rows.set(s, await eng().travelFrom(s, S.view)))
    );
    if (!S.run.stations.includes(S.focus)) S.focus = null;
    S.ev = APO.evaluatePlacement({ map: S.map, stations: S.run.stations, rowOf: (s) => S.rows.get(s), T: c.T, mainIds: S.mainIds });
    renderMap();
    renderTiles();
    renderRunLabel();
    renderCompare();
  }

  function renderMap() {
    if (!S.ev) return;
    const c = controls();
    S.mapView.render({
      resp: S.ev.resp,
      stations: S.run.stations,
      districtOf: S.run.districtOf,
      showDistricts: c.overlays.districts && !!S.run.districtOf,
      slowest: S.ev.slowest,
      closest: S.ev.closest,
      unreachable: S.ev.unreachable,
      showSlowest: c.overlays.slowest,
      showClosest: c.overlays.closest,
      showUnreach: c.overlays.unreach,
      ghost: S.run.ghost,
      showSites: S.real && c.overlays.sites,
      focus: S.focus,
      nearest: S.ev.nearest,
      routes: S.focus === null ? null : routesFrom(S.focus),
    });
    $('mapViewLabel').textContent = c.overlays.districts && S.run.districtOf ? '(service districts)' : '(minutes for an ambulance to arrive)';
    renderLegend();
    renderFairness();
  }

  /**
   * The roads a station's ambulances use to reach the neighborhoods it serves: Dijkstra's shortest-path
   * tree from the station, keeping only the branches that lead to its own neighborhoods.
   * Returns null when the map has no road graph (real county), so the map falls back to straight lines.
   */
  function routesFrom(station) {
    if (!S.map.edges || !S.map.edges.length) return null;
    const key = S.view === 'rush' ? 'rush' : 'normal';
    S.adjCache = S.adjCache && S.adjCache.map === S.map ? S.adjCache : { map: S.map };
    if (!S.adjCache[key]) S.adjCache[key] = APO.buildAdjacency(S.map, key);
    const { prev } = APO.dijkstraTree(S.adjCache[key], station);
    const used = new Set();
    const roads = [];
    for (const v of S.map.nodes) {
      if (S.ev.nearest[v.id] !== station) continue;
      // Walk back along the route until we meet a road already drawn (or the station).
      for (let u = v.id; prev[u] !== -1; u = prev[u]) {
        const k = u < prev[u] ? u + '-' + prev[u] : prev[u] + '-' + u;
        if (used.has(k)) break;
        used.add(k);
        roads.push([prev[u], u]);
      }
    }
    return roads;
  }

  /** Small table under the map: how city, suburbs and countryside are served by the current plan. */
  function renderFairness() {
    const T = controls().T;
    const areas = ['urban', 'suburban', 'rural'];
    let rows = '';
    for (const a of areas) {
      const group = S.map.nodes.filter((v) => v.area === a && !v.siteOnly && Number.isFinite(S.ev.resp[v.id]));
      if (!group.length) continue;
      const people = group.reduce((sum, v) => sum + v.population, 0);
      const reached = group.reduce((sum, v) => sum + (S.ev.resp[v.id] <= T ? v.population : 0), 0);
      const avg = group.reduce((sum, v) => sum + S.ev.resp[v.id] * v.population, 0) / people;
      const worst = Math.max(...group.map((v) => S.ev.resp[v.id]));
      const pct = (100 * reached) / people;
      const vTotal = group.reduce((sum, v) => sum + v.population * (v.vulnerability || 0), 0);
      const vReached = group.reduce((sum, v) => sum + (S.ev.resp[v.id] <= T ? v.population * (v.vulnerability || 0) : 0), 0);
      const vPct = vTotal ? (100 * vReached) / vTotal : NaN;
      rows += `<tr><td>${a[0].toUpperCase() + a.slice(1)}</td><td>${people.toLocaleString()}</td>
        <td class="${pct < 90 ? 'low' : ''}">${pct.toFixed(1)}%</td><td class="${vPct < 90 ? 'low' : ''}">${Number.isFinite(vPct) ? vPct.toFixed(1) + '%' : '—'}</td><td>${fmtMin(avg)}</td><td>${fmtMin(worst)}</td></tr>`;
    }
    $('fairness').innerHTML = `<h3>City, suburbs and countryside <span class="info" data-tip="Neighborhoods are grouped by how many people live per square mile. Red marks a group where fewer than 90% are reached in time.">i</span></h3>
      <table class="data compact"><tr><th>Area</th><th>People</th><th>Reached in time</th><th>Vulnerable reached <span class="info" data-tip="Older and uninsured residents reached within the time goal.">i</span></th><th>Average response</th><th>Longest wait</th></tr>${rows}</table>`;
  }

  // ---------------- Rendering helpers ----------------
  const fmtMin = (m) => (Number.isFinite(m) ? m.toFixed(1) + ' min' : '—');
  // null = stations moved by hand; undefined = no algorithm ran (today's real stations)
  const fmtRt = (ms) => (ms === undefined ? '—' : ms === null ? 'by hand' : ms < 1000 ? ms.toFixed(1) + ' ms' : (ms / 1000).toFixed(2) + ' s');
  const viewName = (v) => (v === 'rush' ? 'rush hour' : 'normal traffic');
  const algoName = (a) => APO.config.ALGORITHM_NAMES[a] || a;
  const algoTech = (a) => APO.config.ALGORITHM_TECH[a] || '';

  function runName(run) {
    const name = algoName(run.manualFrom || run.algorithm) + (run.vulnerable ? ', vulnerable first' : '');
    return run.manualFrom ? `Edited by hand (started from "${name}")` : name;
  }

  function renderTiles() {
    const m = S.ev.metrics;
    const T = controls().T;
    $('kpiCov').textContent = m.coveredPct.toFixed(1) + '%';
    $('kpiCovSub').textContent = `within ${T} min, ${viewName(S.view)}`;
    $('kpiVuln').textContent = Number.isFinite(m.vulnPct) ? `${m.vulnPct.toFixed(1)}% of vulnerable residents` : '';
    $('kpiAvg').textContent = fmtMin(m.avg);
    $('kpiWorst').textContent = fmtMin(m.worst);
    $('kpiWorstSub').textContent = S.ev.slowest.length ? `in neighborhood #${S.ev.slowest[0]}` : '';
    $('kpiRt').textContent = fmtRt(S.run.runtimeMs);
    $('kpiRtSub').textContent = S.run.manualFrom ? 'stations moved by hand' : S.run.algorithm === 'today' ? 'real station locations, nothing to compute' : `${algoTech(S.run.algorithm)}, ${eng().mode === 'online' ? 'on the server' : 'in your browser'}`;
  }

  function renderRunLabel() {
    const r = S.run;
    const name = r.manualFrom ? `<span class="manual">${runName(r)}</span>` : `<b>${runName(r)}</b> (${algoTech(r.algorithm)})`;
    const count = `${r.stations.length} station${r.stations.length === 1 ? '' : 's'}${r.algorithm === 'setcover' && !r.manualFrom ? ', chosen automatically' : ''}`;
    const extra = r.notCoverable.length ? `. ${r.notCoverable.length} neighborhoods can't be reached within ${r.T} min from any possible site.` : '';
    const where = r.algorithm === 'today' && !r.manualFrom ? 'in Montgomery County today' : `placed for ${viewName(r.placedWith)}`;
    $('runLabel').innerHTML = `${name}: ${count}, ${where}${extra}`;
    $('undoBtn').classList.toggle('hidden', !r.history.length);
    // Real county: a way back to today's stations once the plan differs from them (placed or moved by hand).
    $('todayBtn').classList.toggle('hidden', !(S.real && (r.algorithm !== 'today' || r.manualFrom)));
  }

  function syncViewSwitch() {
    const both = controls().traffic === 'both';
    $('viewSwitch').classList.toggle('hidden', !both);
    for (const b of $('viewSwitch').querySelectorAll('button')) b.classList.toggle('on', b.dataset.view === S.view);
  }

  function snapshot() {
    return {
      label: runName(S.run),
      sub: `${controls().T}-min goal, ${viewName(S.view)}`,
      metrics: { ...S.ev.metrics },
      runtimeMs: S.run.manualFrom ? null : S.run.runtimeMs,
    };
  }

  // tip = the one-sentence explanation shown when hovering the small "i"
  const CMP_ROWS = [
    { label: 'Stations', get: (s) => s.metrics.stations, fmt: (v) => v, better: null },
    { label: 'People reached in time', tip: 'Share of residents reached within the time goal.', get: (s) => s.metrics.coveredPct, fmt: (v) => v.toFixed(1) + '%', better: 'max' },
    { label: 'Vulnerable residents reached', tip: 'Share of older and uninsured residents reached within the time goal.', get: (s) => s.metrics.vulnPct, fmt: (v) => (Number.isFinite(v) ? v.toFixed(1) + '%' : '—'), better: 'max' },
    { label: 'Average response', tip: 'Average minutes to arrive, weighted by population.', get: (s) => s.metrics.avg, fmt: fmtMin, better: 'min' },
    { label: 'Longest wait', tip: 'Minutes to reach the hardest-to-reach neighborhood.', get: (s) => s.metrics.worst, fmt: fmtMin, better: 'min' },
    { label: 'Half reached within', tip: 'The median: half of all neighborhoods are reached at least this fast.', get: (s) => s.metrics.median, fmt: fmtMin, better: 'min' },
    { label: '9 in 10 reached within', tip: 'The 90th percentile: 9 in 10 neighborhoods are reached at least this fast.', get: (s) => s.metrics.p90, fmt: fmtMin, better: 'min' },
    { label: 'Computation time', tip: 'How long the algorithm took to choose the stations.', get: (s) => s.runtimeMs, fmt: fmtRt, better: 'min' },
  ];

  function renderCompare() {
    $('labelA').textContent = S.A ? `${S.A.label}, ${S.A.sub}` : 'not saved yet';
    $('labelB').textContent = S.B ? `${S.B.label}, ${S.B.sub}` : 'not saved yet';
    let html = '<tr><th></th><th>A</th><th>B</th></tr>';
    for (const row of CMP_ROWS) {
      const a = S.A ? row.get(S.A) : null;
      const b = S.B ? row.get(S.B) : null;
      let winA = false;
      let winB = false;
      if (row.better && a !== null && b !== null && Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) > 1e-9) {
        winA = row.better === 'max' ? a > b : a < b;
        winB = !winA;
      }
      const cell = (v, win) => (v === null ? '<td class="empty">—</td>' : `<td class="${win ? 'win' : ''}">${row.fmt(v)}</td>`);
      const info = row.tip ? ` <span class="info" data-tip="${row.tip}">i</span>` : '';
      html += `<tr><td>${row.label}${info}</td>${cell(a, winA)}${cell(b, winB)}</tr>`;
    }
    $('cmpTable').innerHTML = html;
  }

  /** Slim legend bar under the map: colour scale (or districts) + symbol keys. */
  function renderLegend() {
    const P = APO.MAP_PALETTES[S.theme] || APO.MAP_PALETTES.light;
    const c = controls();
    let html = '';
    if (c.overlays.districts && S.run && S.run.districtOf) {
      const count = Math.max(...S.run.districtOf) + 1;
      let chips = '';
      for (let d = 0; d < count; d++) chips += `<span class="chip" style="background:${P.districts[d % P.districts.length]}">${d + 1}</span>`;
      html += `<div class="scale"><b>Districts</b><span class="chips">${chips}</span></div>`;
    } else {
      const bands = APO.config.BANDS;
      const chips = bands.map((b, i) => `<span class="chip${i === 2 || i === 3 ? ' light' : ''}" style="background:${P.bands[i]}">${b.label}</span>`).join('');
      html += `<div class="scale"><b>Minutes to arrive</b><span class="chips">${chips}</span></div>`;
    }
    const key = (svg, text) => `<span class="key"><svg viewBox="0 0 22 16">${svg}</svg>${text}</span>`;
    html += key(`<rect x="2" y="2" width="18" height="12" rx="3" fill="${P.station}"/><path d="M7 8h8M11 4v8" stroke="#fff" stroke-width="2"/>`, 'Station');
    if (c.overlays.slowest) html += key(`<circle cx="11" cy="8" r="5" fill="#fff" stroke="${P.slow}" stroke-width="2.5"/>`, '10 slowest neighborhoods');
    if (c.overlays.closest) html += key(`<path d="M1 8h20" stroke="${P.pairLine}" stroke-width="2" stroke-dasharray="4 3"/>`, 'Two closest stations');
    if (S.real && c.overlays.sites) html += key(`<circle cx="11" cy="8" r="4" fill="none" stroke="${P.site}" stroke-width="1.5"/>`, 'Possible station site');
    if (c.overlays.unreach) html += key(`<circle cx="11" cy="8" r="5" fill="${P.unreachable}" stroke="#fff" stroke-width="1.5"/>`, 'Unreachable by road');
    $('legend').innerHTML = html;
  }

  // ---------------- Tooltip & detail ----------------
  function nodeInfoHtml(id) {
    const v = S.map.nodes[id];
    const r = S.ev.resp[id];
    const reachable = S.mainIds.has(id);
    let html = `<div class="kv"><span>Area</span><span>${v.area}</span></div>`;
    html += `<div class="kv"><span>People</span><span>${v.population.toLocaleString()}</span></div>`;
    if (v.vulnerability !== undefined && !v.siteOnly) html += `<div class="kv"><span>Older or uninsured</span><span>${Math.round(v.vulnerability * 100)}%</span></div>`;
    if (!reachable) {
      html += `<div class="kv"><span>Status</span><span>${v.siteOnly ? "today's EMS station" : 'unreachable by road'}</span></div>`;
    } else {
      html += `<div class="kv"><span>Ambulance arrives in</span><span>${fmtMin(r)}</span></div>`;
      html += `<div class="kv"><span>Nearest station</span><span>at #${S.ev.nearest[id]}</span></div>`;
    }
    if (S.run.districtOf && S.run.districtOf[id] >= 0) html += `<div class="kv"><span>District</span><span>${S.run.districtOf[id] + 1}</span></div>`;
    if (v.is_candidate) html += `<div class="kv"><span>Can host a station</span><span>yes</span></div>`;
    return html;
  }

  function stationStats(id) {
    let count = 0;
    let pop = 0;
    let within = 0;
    let far = 0;
    const T = controls().T;
    for (const v of S.map.nodes) {
      if (S.ev.nearest[v.id] !== id) continue;
      count++;
      pop += v.population;
      const r = S.ev.resp[v.id];
      if (r <= T) within += v.population;
      if (r > far) far = r;
    }
    return { count, pop, withinPct: pop ? (100 * within) / pop : 0, far };
  }

  function stationInfoHtml(id) {
    const st = stationStats(id);
    return (
      `<div class="kv"><span>Neighborhoods served</span><span>${st.count}</span></div>` +
      `<div class="kv"><span>People served</span><span>${st.pop.toLocaleString()}</span></div>` +
      `<div class="kv"><span>Reached in time</span><span>${st.withinPct.toFixed(1)}%</span></div>` +
      `<div class="kv"><span>Farthest neighborhood</span><span>${fmtMin(st.far)}</span></div>`
    );
  }

  /** "Cheltenham Township EMS" for a real station, otherwise a numbered neighborhood. */
  function placeName(hit) {
    const v = S.map.nodes[hit.id];
    if (hit.type === 'station') return v.name || `Station at neighborhood #${hit.id}`;
    return v.geoid ? `Block group ${v.geoid}` : `Neighborhood #${hit.id}`;
  }

  function onHover(hit, evt) {
    const tip = $('tooltip');
    if (!hit || !S.ev) { tip.classList.add('hidden'); return; }
    const title = placeName(hit);
    const body = hit.type === 'station' ? stationInfoHtml(hit.id) : nodeInfoHtml(hit.id);
    tip.innerHTML = `<b>${title}</b>${body}${hit.type === 'station' ? '<div class="kv"><span>Tip</span><span>drag to move it</span></div>' : ''}`;
    tip.classList.remove('hidden');
    const wrap = $('mapWrap').getBoundingClientRect();
    let x = evt.clientX - wrap.left + 14;
    let y = evt.clientY - wrap.top + 14;
    if (x + tip.offsetWidth > wrap.width - 8) x = evt.clientX - wrap.left - tip.offsetWidth - 14;
    if (y + tip.offsetHeight > wrap.height - 8) y = evt.clientY - wrap.top - tip.offsetHeight - 14;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
  }

  /**
   * Backup station: if this station's ambulances are all busy, calls from its area go to the
   * next-nearest station. Reports the most common backup and the extra minutes it adds (population-weighted).
   */
  function backupInfoHtml(id) {
    const others = S.run.stations.filter((s) => s !== id);
    if (!others.length) return '<div class="kv"><span>Backup station</span><span>none</span></div>';
    const count = new Map();
    let extra = 0;
    let people = 0;
    for (const v of S.map.nodes) {
      if (S.ev.nearest[v.id] !== id || v.siteOnly) continue;
      let backup = -1;
      let t = Infinity;
      for (const s of others) {
        const m = S.rows.get(s)[v.id];
        if (m < t) { t = m; backup = s; }
      }
      if (backup < 0 || !Number.isFinite(t)) continue;
      count.set(backup, (count.get(backup) || 0) + v.population);
      extra += (t - S.ev.resp[v.id]) * v.population;
      people += v.population;
    }
    if (!people) return '';
    const main = [...count.entries()].sort((a, b) => b[1] - a[1])[0][0];
    const name = S.map.nodes[main].name || `station at #${main}`;
    return `<div class="kv"><span>Backup station</span><span>${name}</span></div>` +
      `<div class="kv"><span>Extra wait if busy</span><span>+${fmtMin(extra / people)}</span></div>`;
  }

  async function onClick(hit) {
    const box = $('detail');
    // Clicking a station highlights the area it serves; clicking anywhere else clears it.
    const newFocus = hit && hit.type === 'station' ? hit.id : null;
    if (newFocus !== S.focus) { S.focus = newFocus; renderMap(); }
    if (!hit || !S.ev) { box.classList.add('hidden'); return; }
    $('tooltip').classList.add('hidden');
    const isStation = hit.type === 'station';
    const v = S.map.nodes[hit.id];
    let html = `<h3>${placeName(hit)}<button id="detailClose" aria-label="Close">×</button></h3>`;
    html += `<span class="tag">${v.siteOnly ? "today's EMS station" : v.area + (v.is_candidate ? ', can host a station' : '')}</span>`;
    if (v.address) html += `<div class="kv"><span>Address</span><span>${v.address}</span></div>`;
    html += isStation ? stationInfoHtml(hit.id) + backupInfoHtml(hit.id) : nodeInfoHtml(hit.id);
    html += v.lat
      ? `<div class="kv"><span>Location</span><span>${v.lat.toFixed(4)}, ${v.lon.toFixed(4)}</span></div>`
      : `<div class="kv"><span>Position</span><span>${v.x.toFixed(0)}, ${v.y.toFixed(0)}</span></div>`;
    html += '<div id="detailOther"></div>';
    if (isStation) {
      html += S.map.edges && S.map.edges.length
        ? '<p class="detail-note">Red roads are the fastest routes from this station to the neighborhoods it reaches first (Dijkstra\'s shortest-path tree). Click an empty spot to clear.</p>'
        : '<p class="detail-note">Lines point to the neighborhoods this station reaches first. They are straight lines: the real road network is not included in the browser data. Click an empty spot to clear.</p>';
    }
    box.innerHTML = html;
    // Open the panel on the side of the map away from what was clicked, so it doesn't cover it.
    const mid = S.mapView.tx + (S.map.width / 2) * S.mapView.k;
    box.classList.toggle('right', S.mapView.tx + v.x * S.mapView.k < mid);
    box.classList.remove('hidden');
    $('detailClose').onclick = () => {
      box.classList.add('hidden');
      if (S.focus !== null) { S.focus = null; renderMap(); }
    };

    // Neighborhoods: also show the other traffic condition's response time.
    if (!isStation && S.mainIds.has(hit.id)) {
      const other = S.view === 'rush' ? 'normal' : 'rush';
      const rows = await Promise.all(S.run.stations.map((s) => eng().travelFrom(s, other)));
      let best = Infinity;
      for (const row of rows) if (row[hit.id] < best) best = row[hit.id];
      const slot = document.getElementById('detailOther');
      if (slot) slot.innerHTML = `<div class="kv"><span>In ${other === 'rush' ? 'rush hour' : 'normal traffic'}</span><span>${fmtMin(best)}</span></div>`;
    }
  }

  // ---------------- Dragging stations ----------------
  async function onDrop(stationId, nodeId) {
    const r = S.run;
    if (nodeId < 0 || nodeId === stationId) { renderMap(); return; }
    if (r.stations.includes(nodeId)) { toast('There is already a station there. Drop it on another neighborhood.'); renderMap(); return; }
    r.history.push({ stations: r.stations.slice(), ghost: r.ghost });
    r.stations = r.stations.map((s) => (s === stationId ? nodeId : s));
    r.manualFrom = r.manualFrom || r.algorithm;
    r.runtimeMs = null;
    r.ghost = stationId;
    $('detail').classList.add('hidden');
    await refresh(); // one Dijkstra run from the new spot (cached), then O(p · n) re-evaluation
  }

  async function undo() {
    const r = S.run;
    const prev = r.history.pop();
    if (!prev) return;
    r.stations = prev.stations;
    r.ghost = prev.ghost;
    if (!r.history.length) { r.manualFrom = null; r.runtimeMs = r.baseRuntimeMs; r.ghost = null; }
    await refresh();
  }

  // ---------------- Exports ----------------
  function exportMapPng() {
    const c = controls();
    APO.downloadSvgAsPng($('mapSvg'), `county-map_seed${c.seed}_${S.run.manualFrom ? 'manual' : S.run.algorithm}_${S.view}.png`, APO.MAP_PALETTES[S.theme].background);
  }

  function exportMapCsv() {
    const c = controls();
    const rows = [['neighborhood_id', 'x', 'y', 'area', 'population', 'vulnerability', 'candidate_site', 'reachable', `response_min_${S.view}`, 'nearest_station', 'district', `within_${c.T}_min`]];
    for (const v of S.map.nodes) {
      const r = S.ev.resp[v.id];
      rows.push([
        v.id, v.x, v.y, v.area, v.population, v.vulnerability ?? '', v.is_candidate ? 1 : 0, S.mainIds.has(v.id) ? 1 : 0,
        Number.isFinite(r) ? r.toFixed(2) : '', S.ev.nearest[v.id] >= 0 ? S.ev.nearest[v.id] : '',
        S.run.districtOf && S.run.districtOf[v.id] >= 0 ? S.run.districtOf[v.id] + 1 : '',
        r <= c.T ? 1 : 0,
      ]);
    }
    APO.downloadCsv(rows, `neighborhoods_seed${c.seed}_${S.run.manualFrom ? 'manual' : S.run.algorithm}${S.run.vulnerable ? '_vulnerable' : ''}_${S.view}.csv`);
  }

  function exportCompareCsv() {
    const cur = snapshot();
    const rows = [['Metric', 'Placement A', 'Placement B', 'Current run']];
    rows.push(['Placement', S.A ? S.A.label : '', S.B ? S.B.label : '', cur.label]);
    rows.push(['Settings', S.A ? S.A.sub : '', S.B ? S.B.sub : '', cur.sub]);
    for (const row of CMP_ROWS) {
      const f = (s) => (s ? row.fmt(row.get(s)) : '');
      rows.push([row.label, f(S.A), f(S.B), f(cur)]);
    }
    APO.downloadCsv(rows, `placement-comparison_seed${controls().seed}.csv`);
  }

  // ---------------- Misc ----------------
  function setBusy(on, text) {
    S.busy = on;
    const btn = $('runBtn');
    btn.disabled = on;
    btn.textContent = on ? text || 'Working…' : 'Place stations';
  }

  let toastTimer = null;
  function toast(msg) {
    let t = document.querySelector('.toast');
    if (!t) { t = document.createElement('div'); t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.remove(), 3200);
  }

  function setTheme(theme) {
    S.theme = theme;
    if (S.mapView) {
      S.mapView.setTheme(theme);
      if (S.ev) renderMap();
    }
  }

  async function init(engine, theme) {
    S.engine = engine;
    if (APO.REAL_COUNTY) {
      S.realEngine = new APO.RealEngine(APO.REAL_COUNTY);
      S.realSites = new Set(S.realEngine.siteIds);
    } else {
      $('cfgSize').querySelector('option[value="real"]').remove(); // data file missing
    }
    S.theme = theme;
    const d = APO.config.DEFAULTS;
    $('cfgP').dataset.value = String(d.p);
    updatePField();

    S.mapView = new APO.CountyMap($('mapSvg'), {
      onHover,
      onClick,
      onDrop,
      // Real county: only sites with Bello's travel tables. Generated: any reachable neighborhood.
      canHostStation: (id) => (S.real ? S.realSites.has(id) : S.mainIds.has(id)),
    });
    S.mapView.setTheme(theme);

    $('cfgSize').addEventListener('change', loadMap);
    $('seedReload').addEventListener('click', loadMap);
    $('cfgSeed').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadMap(); });
    $('seedNew').addEventListener('click', () => { $('cfgSeed').value = 1 + Math.floor(Math.random() * 99999); loadMap(); });
    $('cfgP').addEventListener('change', () => { $('cfgP').dataset.value = $('cfgP').value; markStale(); });
    $('cfgT').addEventListener('change', async () => { await refresh(); markStale(); });
    $('cfgVuln').addEventListener('change', markStale);
    for (const r of document.querySelectorAll('input[name="algo"]')) r.addEventListener('change', () => { updatePField(); markStale(); });
    for (const r of document.querySelectorAll('input[name="traffic"]')) {
      r.addEventListener('change', async () => {
        const t = controls().traffic;
        if (t !== 'both') S.view = t;
        syncViewSwitch();
        await refresh();
        markStale();
      });
    }
    for (const b of $('viewSwitch').querySelectorAll('button')) {
      b.addEventListener('click', async () => { S.view = b.dataset.view; syncViewSwitch(); await refresh(); });
    }
    $('ovDistricts').addEventListener('change', () => {
      if ($('ovDistricts').checked && !(S.run && S.run.districtOf)) {
        $('ovDistricts').checked = false;
        toast('Choose "Split into districts" and press "Place stations" to see districts.');
      }
      renderMap();
    });
    for (const id of ['ovSlowest', 'ovClosest', 'ovUnreach', 'ovSites']) $(id).addEventListener('change', renderMap);
    $('runBtn').addEventListener('click', runPlacement);
    $('undoBtn').addEventListener('click', undo);
    $('todayBtn').addEventListener('click', () => showToday(true));
    $('saveA').addEventListener('click', () => { if (S.ev) { S.A = snapshot(); renderCompare(); } });
    $('saveB').addEventListener('click', () => { if (S.ev) { S.B = snapshot(); renderCompare(); } });
    $('zoomIn').addEventListener('click', () => S.mapView.zoomBy(1.4));
    $('zoomOut').addEventListener('click', () => S.mapView.zoomBy(1 / 1.4));
    $('zoomReset').addEventListener('click', () => S.mapView.resetZoom());
    $('exportMapPng').addEventListener('click', exportMapPng);
    $('exportMapCsv').addEventListener('click', exportMapCsv);
    $('exportCmpCsv').addEventListener('click', exportCompareCsv);

    await loadMap();
  }

  APO.dashboard = { init, setTheme, state: S, runPlacement, undo, runName };
})(typeof window !== 'undefined' ? window : globalThis);
