/*
 * map.js — Interactive county map drawn as SVG.
 *
 * Layers (bottom → top): response-time / district shading (clipped to the county),
 * county outline, roads, neighborhoods, unreachable markers, top-10 slowest,
 * closest-pair line, ambulance stations.
 *
 * Interactions: hover (tooltip), click (detail panel), wheel zoom, drag to pan,
 * drag a station and drop it on any neighborhood (the dashboard recalculates).
 *
 * All colours are written as attributes (not CSS) so the PNG export looks identical.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});
  const NS = 'http://www.w3.org/2000/svg';
  const CELL = 8; // shading grid cell size in map units

  // Colours are written as SVG attributes (not CSS) so the PNG export looks identical.
  const LIGHT = {
    background: '#f8fafc',
    county: '#e9eef5',
    outline: '#8a9ab3',
    road: 'rgba(21,35,59,0.22)',
    node: '#ffffff',
    nodeStroke: '#15233b',
    // minutes for an ambulance to arrive: up to 4, 4-6, 6-8, 8-10, over 10
    bands: ['#2459b3', '#5b8fd9', '#b9d0f0', '#f3a6a6', '#c8102e'],
    shadeOpacity: 0.72,
    shapeLine: 'rgba(255,255,255,0.75)',
    roadMajor: '#2b3850',
    site: '#15233b',
    unreachable: '#8b95a5',
    station: '#c8102e',
    stationStroke: '#ffffff',
    slow: '#c8102e',
    slowFill: '#ffffff',
    pairLine: '#15233b',
    labelBg: '#ffffff',
    labelText: '#15233b',
    districts: ['#2f6bd8', '#c27803', '#17734a', '#7c3aed', '#c8102e', '#0e7c74', '#be185d', '#4d7c0f', '#c2410c', '#4338ca', '#0f766e', '#a16207'],
  };
  const DARK = {
    background: '#1b2740',
    county: '#22304a',
    outline: '#5d7099',
    road: 'rgba(232,237,245,0.22)',
    node: '#e8edf5',
    nodeStroke: '#0f1726',
    bands: ['#2f6bd8', '#4f86e0', '#8fb3ec', '#e98a8a', '#e0344b'],
    shadeOpacity: 0.8,
    shapeLine: 'rgba(15,23,38,0.7)',
    roadMajor: '#dfe6f1',
    site: '#e8edf5',
    unreachable: '#6b7589',
    station: '#e0344b',
    stationStroke: '#ffffff',
    slow: '#f0475b',
    slowFill: '#ffffff',
    pairLine: '#f8fafc',
    labelBg: '#162033',
    labelText: '#e8edf5',
    districts: LIGHT.districts,
  };
  const PALETTES = { light: LIGHT, dark: DARK };


  function el(name, attrs = {}, parent) {
    const node = document.createElementNS(NS, name);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(node);
    return node;
  }

  function bandIndex(minutes) {
    const bands = APO.config.BANDS;
    for (let i = 0; i < bands.length; i++) if (minutes <= bands[i].max) return i;
    return bands.length - 1;
  }

  class CountyMap {
    constructor(svg, handlers) {
      this.svg = svg;
      this.h = handlers; // { onHover(hit, evt), onClick(hit), onDrop(stationId, nodeId) }
      this.k = 1;
      this.tx = 0;
      this.ty = 0;
      this.palette = PALETTES.light;
      this.view = null;
      this.bindEvents();
    }

    setTheme(theme) {
      this.palette = PALETTES[theme] || PALETTES.light;
      if (this.map) { this.drawStatic(); if (this.view) this.render(this.view); }
    }

    /** Called once per county: builds the layers that don't change between runs. */
    setMap(map) {
      this.map = map;
      this.svg.setAttribute('viewBox', `0 0 ${map.width} ${map.height}`);
      if (map.shapes) {
        // Real county: block groups have real outlines, so no shading grid is needed.
        this.resetZoom(false);
        this.drawStatic();
        return;
      }
      // For each shading cell, the nearest neighborhood (a Voronoi-style grid).
      const cols = Math.ceil(map.width / CELL);
      const rows = Math.ceil(map.height / CELL);
      this.grid = { cols, rows, owner: new Int32Array(cols * rows) };
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const x = c * CELL + CELL / 2;
          const y = r * CELL + CELL / 2;
          let best = 0;
          let bestD = Infinity;
          for (const v of map.nodes) {
            const d = (v.x - x) ** 2 + (v.y - y) ** 2;
            if (d < bestD) { bestD = d; best = v.id; }
          }
          this.grid.owner[r * cols + c] = best;
        }
      }
      this.resetZoom(false);
      this.drawStatic();
    }

    drawStatic() {
      const { map, palette: P } = this;
      this.svg.innerHTML = '';
      if (map.shapes) return this.drawStaticReal();
      const defs = el('defs', {}, this.svg);
      const clip = el('clipPath', { id: 'countyClip' }, defs);
      const outline = map.boundary.map((p) => p.join(',')).join(' ');
      el('polygon', { points: outline }, clip);

      this.viewport = el('g', { class: 'viewport' }, this.svg);
      el('polygon', { points: outline, fill: P.county }, this.viewport);
      this.shade = el('g', { 'clip-path': 'url(#countyClip)', opacity: P.shadeOpacity }, this.viewport);
      el('polygon', { points: outline, fill: 'none', stroke: P.outline, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, this.viewport);

      let d = '';
      for (const e of map.edges) {
        const a = map.nodes[e.u];
        const b = map.nodes[e.v];
        d += `M${a.x} ${a.y}L${b.x} ${b.y}`;
      }
      this.roads = el('path', { d, stroke: P.road, 'stroke-width': 1.3, fill: 'none', 'stroke-linecap': 'round' }, this.viewport);
      this.nodeLayer = el('g', {}, this.viewport);
      this.overlay = el('g', {}, this.viewport);
      this.stationLayer = el('g', {}, this.viewport);
      this.applyTransform();
    }

    /** Real county: one outline per block group, plus motorways, trunk and primary roads. */
    drawStaticReal() {
      const { map, palette: P } = this;
      this.viewport = el('g', { class: 'viewport' }, this.svg);
      const shapes = el('g', { stroke: P.shapeLine, 'stroke-width': 0.5 }, this.viewport);
      this.shapeEls = map.shapes.map((d) => el('path', { d, fill: P.county }, shapes));
      const roads = el('g', { fill: 'none', stroke: P.roadMajor, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, this.viewport);
      el('path', { d: map.roads.primary, 'stroke-width': 0.8, opacity: 0.55 }, roads);
      el('path', { d: map.roads.trunk, 'stroke-width': 1.4, opacity: 0.7 }, roads);
      el('path', { d: map.roads.motorway, 'stroke-width': 2.2, opacity: 0.85 }, roads);
      this.nodeLayer = el('g', {}, this.viewport);
      this.overlay = el('g', {}, this.viewport);
      this.stationLayer = el('g', {}, this.viewport);
      this.applyTransform();
    }

    /** view = { resp, stations, districtOf, showDistricts, slowest, closest, showSlowest, showClosest, showUnreach, unreachable, showSites } */
    render(view) {
      this.view = view;
      this.drawShade();
      this.drawMarkers();
    }

    drawShade() {
      const { view, grid, palette: P } = this;
      if (this.map.shapes) {
        // Real county: colour each block group by its response time.
        const P2 = this.palette;
        const focused = view.focus !== null && view.focus !== undefined;
        this.shapeEls.forEach((elm, id) => {
          const r = view.resp[id];
          const mine = !focused || view.nearest[id] === view.focus;
          elm.setAttribute('fill', Number.isFinite(r) ? P2.bands[bandIndex(r)] : P2.unreachable);
          elm.setAttribute('fill-opacity', mine ? P2.shadeOpacity : 0.12); // fade areas served by other stations
        });
        return;
      }
      const focused = view.focus !== null && view.focus !== undefined;
      const colorOf = (id) => {
        if (focused && view.nearest[id] !== view.focus) return P.county; // fade areas served by other stations
        if (view.showDistricts && view.districtOf) {
          const dist = view.districtOf[id];
          return dist < 0 ? P.unreachable : P.districts[dist % P.districts.length];
        }
        const r = view.resp[id];
        return Number.isFinite(r) ? P.bands[bandIndex(r)] : P.unreachable;
      };
      // One pixel per grid cell on a small canvas, stretched over the county as an <image>.
      // Smooth scaling softens region borders into a heat-map look, and the PNG export keeps it.
      const canvas = document.createElement('canvas');
      canvas.width = grid.cols;
      canvas.height = grid.rows;
      const ctx = canvas.getContext('2d');
      const img = ctx.createImageData(grid.cols, grid.rows);
      const rgbCache = new Map();
      const rgb = (hex) => {
        if (!rgbCache.has(hex)) rgbCache.set(hex, [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)));
        return rgbCache.get(hex);
      };
      for (let i = 0; i < grid.owner.length; i++) {
        const [r, g, b] = rgb(colorOf(grid.owner[i]));
        img.data[4 * i] = r;
        img.data[4 * i + 1] = g;
        img.data[4 * i + 2] = b;
        img.data[4 * i + 3] = 255;
      }
      ctx.putImageData(img, 0, 0);
      this.shade.innerHTML = '';
      el('image', {
        href: canvas.toDataURL('image/png'),
        x: 0,
        y: 0,
        width: grid.cols * CELL,
        height: grid.rows * CELL,
        preserveAspectRatio: 'none',
      }, this.shade);
    }

    /** Markers keep a readable size when zoomed in (scaled by 1/√k). */
    drawMarkers() {
      const { map, view, palette: P } = this;
      if (!view) return;
      const s = 1 / Math.sqrt(this.k);
      const unreach = new Set(view.unreachable);

      let nodes = '';
      if (map.shapes) {
        // Real county: block groups are shapes, so draw only the possible station sites (small rings).
        if (view.showSites) {
          const taken = new Set(view.stations);
          for (const id of map.siteIds) {
            if (taken.has(id)) continue;
            const v = map.nodes[id];
            nodes += `<circle cx="${v.x}" cy="${v.y}" r="${(2.6 * s).toFixed(2)}" fill="none" stroke="${P.site}" stroke-width="${(1 * s).toFixed(2)}" opacity="0.7"/>`;
          }
        }
      }
      for (const v of map.shapes ? [] : map.nodes) {
        if (unreach.has(v.id) && view.showUnreach) continue;
        const r = (v.population > 2000 ? 3.6 : v.population > 600 ? 3 : 2.4) * s;
        nodes += `<circle cx="${v.x}" cy="${v.y}" r="${r.toFixed(2)}" fill="${P.node}" stroke="${P.nodeStroke}" stroke-width="${(0.8 * s).toFixed(2)}"/>`;
      }
      this.nodeLayer.innerHTML = nodes;

      let over = '';
      const focused = view.focus !== null && view.focus !== undefined;
      if (focused) {
        const st = map.nodes[view.focus];
        if (view.routes) {
          // Generated county: draw the actual roads of the fastest routes (shortest-path tree).
          let d = '';
          for (const [a, b] of view.routes) d += `M${map.nodes[a].x} ${map.nodes[a].y}L${map.nodes[b].x} ${map.nodes[b].y}`;
          over += `<path d="${d}" fill="none" stroke="${P.station}" stroke-width="${(2.4 * s).toFixed(2)}" stroke-linecap="round" opacity="0.85"/>`;
        }
        for (const v of map.nodes) {
          if (view.nearest[v.id] !== view.focus || v.siteOnly || v.id === view.focus) continue;
          if (!view.routes) {
            // Real county: no road graph in the browser, so a dashed straight line instead.
            over += `<line x1="${st.x}" y1="${st.y}" x2="${v.x}" y2="${v.y}" stroke="${P.station}" stroke-width="${(1.1 * s).toFixed(2)}" stroke-dasharray="${3 * s} ${2.5 * s}" opacity="0.6"/>`;
          }
          over += `<circle cx="${v.x}" cy="${v.y}" r="${(2.6 * s).toFixed(2)}" fill="${P.station}" opacity="0.85"/>`;
        }
        over += `<circle cx="${st.x}" cy="${st.y}" r="${(20 * s).toFixed(2)}" fill="none" stroke="${P.station}" stroke-width="${(2 * s).toFixed(2)}" opacity="0.5"/>`;
      }
      if (view.showUnreach && !focused) {
        for (const id of view.unreachable) {
          const v = map.nodes[id];
          over += `<circle cx="${v.x}" cy="${v.y}" r="${(7 * s).toFixed(2)}" fill="${P.unreachable}" stroke="${P.node}" stroke-width="${(2 * s).toFixed(2)}"/>`;
        }
      }
      if (view.showSlowest && !focused) {
        for (const id of view.slowest) {
          const v = map.nodes[id];
          over += `<circle cx="${v.x}" cy="${v.y}" r="${(7 * s).toFixed(2)}" fill="${P.slowFill}" stroke="${P.slow}" stroke-width="${(3.5 * s).toFixed(2)}"/>`;
        }
      }
      if (view.showClosest && view.closest && !focused) {
        const a = map.nodes[view.closest.a];
        const b = map.nodes[view.closest.b];
        const mx = (a.x + b.x) / 2;
        const my = (a.y + b.y) / 2;
        const label = `${view.closest.miles.toFixed(1)} mi`;
        over += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${P.pairLine}" stroke-width="${(3 * s).toFixed(2)}" stroke-dasharray="${8 * s} ${6 * s}" stroke-linecap="round"/>`;
        // label sits well above the line's midpoint so station markers don't cover it
        over += `<g transform="translate(${mx},${my - 24 * s}) scale(${s})"><rect x="-26" y="-11" width="52" height="20" rx="6" fill="${P.labelBg}" stroke="${P.pairLine}" stroke-width="1"/><text x="0" y="4" text-anchor="middle" font-size="12" font-weight="700" font-family="Segoe UI, Arial, sans-serif" fill="${P.labelText}" stroke="none">${label}</text></g>`;
      }
      this.overlay.innerHTML = over;

      let st = '';
      for (const id of view.stations) {
        const v = map.nodes[id];
        st += this.stationMarkup(id, v.x, v.y, s, false);
      }
      if (view.ghost !== undefined && view.ghost !== null) {
        const g = map.nodes[view.ghost];
        st = this.stationMarkup(-1, g.x, g.y, s, true) + st;
      }
      this.stationLayer.innerHTML = st;
    }

    stationMarkup(id, x, y, s, ghost) {
      const P = this.palette;
      const op = ghost ? 0.35 : 1;
      return `<g class="station" data-id="${id}" transform="translate(${x},${y}) scale(${(1.15 * s).toFixed(3)})" opacity="${op}">` +
        `<rect x="-14" y="-10" width="28" height="20" rx="5" fill="${P.station}" stroke="${P.stationStroke}" stroke-width="1.8"/>` +
        `<path d="M-8 4V-4h7l4 4h5v4z" fill="${P.stationStroke}" stroke="none"/>` +
        `<path d="M-5 -1.5h4M-3 -3.5v4" stroke="${P.station}" stroke-width="1.4"/>` +
        `<circle cx="-4.5" cy="5" r="1.8" fill="${P.station}" stroke="${P.stationStroke}" stroke-width="1"/>` +
        `<circle cx="4.5" cy="5" r="1.8" fill="${P.station}" stroke="${P.stationStroke}" stroke-width="1"/></g>`;
    }

    // ---------------- Zoom & pan ----------------
    applyTransform() {
      if (this.viewport) this.viewport.setAttribute('transform', `translate(${this.tx},${this.ty}) scale(${this.k})`);
    }

    clampPan() {
      const W = this.map ? this.map.width : 1000;
      const H = this.map ? this.map.height : 640;
      this.tx = Math.min(0, Math.max(W * (1 - this.k), this.tx));
      this.ty = Math.min(0, Math.max(H * (1 - this.k), this.ty));
    }

    zoomAt(factor, cx, cy) {
      const k2 = Math.min(8, Math.max(1, this.k * factor));
      this.tx = cx - ((cx - this.tx) * k2) / this.k;
      this.ty = cy - ((cy - this.ty) * k2) / this.k;
      this.k = k2;
      this.clampPan();
      this.applyTransform();
      this.drawMarkers();
    }

    zoomBy(factor) {
      this.zoomAt(factor, (this.map ? this.map.width : 1000) / 2, (this.map ? this.map.height : 640) / 2);
    }

    resetZoom(redraw = true) {
      this.k = 1;
      this.tx = 0;
      this.ty = 0;
      this.applyTransform();
      if (redraw) this.drawMarkers();
    }

    // ---------------- Coordinates & hit testing ----------------
    svgPoint(evt) {
      const pt = this.svg.createSVGPoint();
      pt.x = evt.clientX;
      pt.y = evt.clientY;
      return pt.matrixTransform(this.svg.getScreenCTM().inverse());
    }

    mapPoint(evt) {
      const p = this.svgPoint(evt);
      return { x: (p.x - this.tx) / this.k, y: (p.y - this.ty) / this.k };
    }

    nearestNode(x, y, maxDist = Infinity, filter = null) {
      let best = -1;
      let bestD = maxDist * maxDist;
      for (const v of this.map.nodes) {
        if (filter && !filter(v.id)) continue;
        const d = (v.x - x) ** 2 + (v.y - y) ** 2;
        if (d < bestD) { bestD = d; best = v.id; }
      }
      return best;
    }

    hitTest(evt) {
      if (!this.map || !this.view) return null;
      const { x, y } = this.mapPoint(evt);
      const stR = 16 / Math.sqrt(this.k);
      let bestS = -1;
      let bestD = stR * stR;
      for (const s of this.view.stations) {
        const v = this.map.nodes[s];
        const d = (v.x - x) ** 2 + (v.y - y) ** 2;
        if (d < bestD) { bestD = d; bestS = s; }
      }
      if (bestS >= 0) return { type: 'station', id: bestS };
      const reach = (this.map.shapes ? 30 : 12) / Math.sqrt(this.k); // real block groups are larger
      const n = this.nearestNode(x, y, reach, (id) => !this.map.nodes[id].siteOnly);
      return n >= 0 ? { type: 'node', id: n } : null;
    }

    // ---------------- Events ----------------
    bindEvents() {
      const svg = this.svg;
      let mode = null; // 'pan' | 'drag'
      let start = null;
      let moved = false;
      let dragId = null;
      let dragEl = null;

      svg.addEventListener('wheel', (evt) => {
        if (!this.map) return;
        evt.preventDefault();
        const p = this.svgPoint(evt);
        this.zoomAt(evt.deltaY < 0 ? 1.2 : 1 / 1.2, p.x, p.y);
      }, { passive: false });

      svg.addEventListener('pointerdown', (evt) => {
        if (!this.map || evt.button !== 0) return;
        const hit = this.hitTest(evt);
        start = { x: evt.clientX, y: evt.clientY, tx: this.tx, ty: this.ty };
        moved = false;
        svg.setPointerCapture(evt.pointerId);
        if (hit && hit.type === 'station') {
          mode = 'drag';
          dragId = hit.id;
          dragEl = this.stationLayer.querySelector(`.station[data-id="${hit.id}"]`);
        } else {
          mode = 'pan';
        }
        this.h.onHover(null, evt);
      });

      svg.addEventListener('pointermove', (evt) => {
        if (!this.map) return;
        if (!mode) { this.h.onHover(this.hitTest(evt), evt); return; }
        if (Math.hypot(evt.clientX - start.x, evt.clientY - start.y) > 4) moved = true;
        if (!moved) return;
        if (mode === 'pan') {
          svg.classList.add('panning');
          // Screen-pixel delta converted to viewBox units.
          const ctm = svg.getScreenCTM();
          this.tx = start.tx + (evt.clientX - start.x) / ctm.a;
          this.ty = start.ty + (evt.clientY - start.y) / ctm.d;
          this.clampPan();
          this.applyTransform();
        } else if (mode === 'drag' && dragEl) {
          const { x, y } = this.mapPoint(evt);
          dragEl.setAttribute('transform', `translate(${x},${y}) scale(${(1.3 / Math.sqrt(this.k)).toFixed(3)})`);
        }
      });

      const finish = (evt) => {
        if (!mode) return;
        svg.classList.remove('panning');
        if (!moved) {
          this.h.onClick(this.hitTest(evt));
        } else if (mode === 'drag') {
          const { x, y } = this.mapPoint(evt);
          const target = this.nearestNode(x, y, Infinity, this.h.canHostStation);
          this.h.onDrop(dragId, target);
        }
        mode = null;
        dragId = null;
        dragEl = null;
      };
      svg.addEventListener('pointerup', finish);
      svg.addEventListener('pointercancel', () => { mode = null; svg.classList.remove('panning'); if (this.view) this.drawMarkers(); });
      svg.addEventListener('pointerleave', (evt) => { if (!mode) this.h.onHover(null, evt); });
    }
  }

  APO.CountyMap = CountyMap;
  APO.MAP_PALETTES = PALETTES;
  APO.bandIndex = bandIndex;
})(typeof window !== 'undefined' ? window : globalThis);
