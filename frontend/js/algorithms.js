/*
 * algorithms.js — The Algorithms tab.
 *
 * Left: list of algorithms grouped by team member.
 * Right: the selected algorithm's card and a step-by-step viewer for its toy example.
 * The cards and steps live in toy-examples.js (plain data), so this file only draws them.
 *
 * An example's "kind" decides how a step is drawn:
 *   table  → an HTML table (current row highlighted, earlier picks marked)
 *   graph  → a small SVG of nodes and roads
 *   array  → rows of number boxes
 */
(function () {
  const $ = (id) => document.getElementById(id);
  const cards = APO.ALGORITHM_CARDS;
  let current = null; // the selected card
  let step = 0;
  const lecture = (c) => c.lecture.replace(' · ', ': '); // "Lecture 11 · Greedy" → "Lecture 11: Greedy"

  // ---------- left list ----------
  function drawList() {
    let html = '';
    for (const owner of ['Anatoly', 'Bello', 'Alex']) {
      html += `<h4>${owner}</h4>`;
      for (const c of cards.filter((c) => c.owner === owner)) {
        html += `<button class="algo-item" data-id="${c.id}">${c.name}<small>${lecture(c)}</small></button>`;
      }
    }
    $('algoList').innerHTML = html;
    for (const b of $('algoList').querySelectorAll('.algo-item')) {
      b.addEventListener('click', () => select(b.dataset.id));
    }
  }

  function select(id) {
    current = cards.find((c) => c.id === id);
    step = 0;
    for (const b of $('algoList').querySelectorAll('.algo-item')) b.classList.toggle('on', b.dataset.id === id);
    drawCard();
    drawStep();
  }

  // ---------- card ----------
  function drawCard() {
    const c = current;
    $('algoCard').innerHTML = `
      <div class="algo-title"><h2>${c.name}</h2><span class="owner ${c.owner.toLowerCase()}">${c.owner}</span></div>
      <p class="muted">${lecture(c)}. Code: <code>${c.file}</code></p>
      <dl>
        <dt>Problem</dt><dd>${c.problem}</dd>
        <dt>Input</dt><dd>${c.input}</dd>
        <dt>Output</dt><dd>${c.output}</dd>
        <dt>Design</dt><dd>${c.design}</dd>
        <dt>Time</dt><dd><b>${c.complexity}</b></dd>
      </dl>`;
    $('viewer').classList.toggle('hidden', !c.example);
    $('noExample').classList.toggle('hidden', !!c.example);
    if (c.example) $('exTitle').textContent = 'Toy example: ' + c.example.title;
  }

  // ---------- one step ----------
  function drawStep() {
    const ex = current.example;
    if (!ex) return;
    const s = ex.steps[step];
    $('exStep').textContent = `Step ${step + 1} of ${ex.steps.length}`;
    $('exText').textContent = s.text;
    $('exPrev').disabled = step === 0;
    $('exNext').disabled = step === ex.steps.length - 1;
    if (ex.kind === 'table') $('exVisual').innerHTML = tableView(s);
    if (ex.kind === 'graph') $('exVisual').innerHTML = graphView(ex, s);
    if (ex.kind === 'array') $('exVisual').innerHTML = arrayView(s);
  }

  function tableView(s) {
    const head = s.columns.map((c) => `<th>${c}</th>`).join('');
    const body = s.rows
      .map((r, i) => {
        const cls = s.hi.includes(i) ? 'hi' : s.done.includes(i) ? 'done' : '';
        return `<tr class="${cls}">${r.map((v) => `<td>${v}</td>`).join('')}</tr>`;
      })
      .join('');
    return `<table class="ex-table"><tr>${head}</tr>${body}</table>`;
  }

  // Graph coordinates are in a 100 × 60 box.
  function graphView(ex, s) {
    const pos = {};
    for (const n of ex.nodes) pos[n.id] = n;
    const has = (list, u, v) => (list || []).some(([a, b]) => (a == u && b == v) || (a == v && b == u));
    // Crop the drawing to the nodes (plus room for labels), so one-row examples aren't tiny.
    const xs = ex.nodes.map((n) => n.x);
    const ys = ex.nodes.map((n) => n.y);
    const x0 = Math.min(...xs) - 9;
    const y0 = Math.min(...ys) - 13;
    const w = Math.max(...xs) - Math.min(...xs) + 23; // extra room on the right for value labels
    const h = Math.max(...ys) - Math.min(...ys) + 21;
    let svg = `<svg viewBox="${x0} ${y0} ${w} ${h}" class="ex-graph">`;

    if (s.strip) svg += `<rect x="${s.strip[0]}" y="${y0}" width="${s.strip[1] - s.strip[0]}" height="${h}" class="g-strip"/>`;
    if (s.vline !== undefined) svg += `<line x1="${s.vline}" x2="${s.vline}" y1="${y0}" y2="${y0 + h}" class="g-vline"/>`;

    for (const e of ex.edges) {
      const a = pos[e.u];
      const b = pos[e.v];
      let cls = 'g-edge';
      if (has(s.badEdges, e.u, e.v)) cls += ' bad';
      else if (has(s.hiEdges, e.u, e.v)) cls += ' hi';
      else if (has(s.doneEdges, e.u, e.v)) cls += ' done';
      else if (has(s.skipEdges, e.u, e.v)) cls += ' skip';
      svg += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" class="${cls}"/>`;
      if (e.w !== undefined) svg += `<text x="${(a.x + b.x) / 2}" y="${(a.y + b.y) / 2 - 1.5}" class="g-w">${e.w}</text>`;
    }
    for (const [u, v] of s.pairs || []) {
      svg += `<line x1="${pos[u].x}" y1="${pos[u].y}" x2="${pos[v].x}" y2="${pos[v].y}" class="g-pair"/>`;
    }
    for (const n of ex.nodes) {
      let cls = 'g-node';
      if ((s.hiNodes || []).includes(n.id)) cls += ' hi';
      else if ((s.doneNodes || []).includes(n.id)) cls += ' done';
      const group = s.groups ? s.groups[n.id] : undefined;
      if (group !== undefined && !cls.includes('hi')) cls += ' grp' + group;
      if ((s.stations || []).includes(n.id)) {
        svg += `<rect x="${n.x - 5}" y="${n.y - 5}" width="10" height="10" rx="2" class="g-station"/>`;
      } else {
        svg += `<circle cx="${n.x}" cy="${n.y}" r="4.2" class="${cls}"/>`;
      }
      svg += `<text x="${n.x}" y="${n.y + 1.4}" class="g-label">${n.label}</text>`;
      if (s.labels && s.labels[n.id] !== undefined) {
        // value in a small pill above-right of the node, so it never sits on a road line
        svg += `<rect x="${n.x + 3.5}" y="${n.y - 10.5}" width="7" height="5" rx="1.5" class="g-pill"/>`;
        svg += `<text x="${n.x + 7}" y="${n.y - 6.9}" class="g-value">${s.labels[n.id]}</text>`;
      }
    }
    return svg + '</svg>';
  }

  function arrayView(s) {
    return s.rows
      .map((row) => {
        const boxes = row.values
          .map((v, i) => {
            let cls = 'box';
            if ((row.hi || []).includes(i)) cls += ' hi';
            if ((row.done || []).includes(i)) cls += ' done';
            const mark = row.marks && row.marks[i] ? `<small>${row.marks[i]}</small>` : '';
            if (mark) cls += ' marked';
            return `<div class="${cls}">${v}${mark}</div>`;
          })
          .join('');
        return `<div class="arr-row"><span class="arr-label">${row.label}</span><div class="boxes">${boxes}</div></div>`;
      })
      .join('');
  }

  // ---------- controls ----------
  function go(delta) {
    if (!current || !current.example) return;
    step = Math.max(0, Math.min(current.example.steps.length - 1, step + delta));
    drawStep();
  }

  $('exPrev').addEventListener('click', () => go(-1));
  $('exNext').addEventListener('click', () => go(1));
  $('exReset').addEventListener('click', () => { step = 0; drawStep(); });
  // Arrow keys work while the Algorithms tab is open (handy for the demo video).
  document.addEventListener('keydown', (e) => {
    if (!$('page-algorithms').classList.contains('active')) return;
    if (e.key === 'ArrowRight') go(1);
    if (e.key === 'ArrowLeft') go(-1);
  });

  drawList();
  select(cards[0].id);
})();
