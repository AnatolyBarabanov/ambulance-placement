/*
 * export.js — Download helpers: SVG map → PNG, tables → CSV.
 */
(function (root) {
  const APO = (root.APO = root.APO || {});

  function download(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /** rows: array of arrays. Values are quoted when needed. */
  function downloadCsv(rows, filename) {
    const esc = (v) => {
      const s = v === null || v === undefined ? '' : String(v);
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    const text = rows.map((r) => r.map(esc).join(',')).join('\n');
    download(new Blob([text], { type: 'text/csv;charset=utf-8' }), filename);
  }

  /** Renders an <svg> element to a PNG at 2× resolution. All colours must be inline attributes. */
  function downloadSvgAsPng(svgEl, filename, background) {
    const vb = svgEl.viewBox.baseVal;
    const clone = svgEl.cloneNode(true);
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    clone.setAttribute('width', vb.width);
    clone.setAttribute('height', vb.height);
    const bg = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    bg.setAttribute('x', vb.x);
    bg.setAttribute('y', vb.y);
    bg.setAttribute('width', vb.width);
    bg.setAttribute('height', vb.height);
    bg.setAttribute('fill', background);
    clone.insertBefore(bg, clone.firstChild);

    const xml = new XMLSerializer().serializeToString(clone);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = vb.width * 2;
      canvas.height = vb.height * 2;
      const ctx = canvas.getContext('2d');
      ctx.scale(2, 2);
      ctx.drawImage(img, 0, 0);
      canvas.toBlob((blob) => download(blob, filename), 'image/png');
    };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml);
  }

  APO.downloadCsv = downloadCsv;
  APO.downloadSvgAsPng = downloadSvgAsPng;
})(typeof window !== 'undefined' ? window : globalThis);
