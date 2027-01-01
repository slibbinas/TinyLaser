/* Image -> raster G-code for the TinyLaser page (D3).
   A port of HanboostT1Pro/tools/nuotrauka2gcode.py (bench-tested recipes):
     threshold - dark below `thresh` after a `blur` burns at `power` (portrait recipe: 90, 1.2, 0.065 mm, F800 S700)
     dither    - Floyd-Steinberg dots at `power`
     lines     - tone from line spacing: dark every line, mid every 2nd, light every 4th (`sparsePower`)
     gray      - power from darkness, `pmin` for the lightest burnt tone, white above `white`
     halftone  - print raster: cells of `cell` mm, a dot grows from the centre with darkness
     sketch    - pencil outlines: grey / blur(grey) ("colour dodge"), burnt below 150 + `sketch` (0-100)
     jarvis, stucki - error diffusion over 12 neighbours (smoother than Floyd-Steinberg; LightBurn and
                 LaserPecker suggest them for photos)
   cutGcode() follows polylines (an SVG's lines) at `power`, `passes` times; repeat() runs any G-code `passes` times.
   Before any mode the picture can be inverted and get `bright` and `contrast` (-100..100), like the
   THXYLaser app's Brightness / Contrast / Invert; at 0 / 0 / off the picture is as before.
   gcode() is line-for-line the same as the Python generator (tested by t1/web/test/parity.js);
   the image preparation (resize, unsharp mask, blur) is close but not identical to PIL.
   Works in the browser and in node (module.exports). */
(function (root) {
  'use strict';
  const T = {};

  // ---- grey-image helpers: {w, h, d: Float32Array 0..255} ----

  // Pillow ImageFilter.GaussianBlur(radius): three extended box blurs on 8-bit data
  // (libImaging/BoxBlur.c), reproduced with the same integer and float32 arithmetic.
  function pilBoxLine(line, n, fr) {
    const fround = Math.fround, radius = Math.trunc(fr);
    const ww = Math.trunc(fround(16777216 / fround(fround(fr * 2) + 1)));
    const fw = Math.trunc((16777216 - (radius * 2 + 1) * ww) / 2);
    const lastx = n - 1, edgeA = Math.min(radius + 1, n), edgeB = Math.max(n - radius - 1, 0);
    const out = new Uint8Array(n);
    let acc = line[0] * (radius + 1);
    for (let x = 0; x < edgeA - 1; x++) acc += line[x];
    acc += line[lastx] * (radius - edgeA + 1);
    const save = (x, bulk) => { out[x] = Math.floor((bulk + 8388608) / 16777216); };
    const step = (x, sub, add, l, r) => { acc += line[add] - line[sub]; save(x, acc * ww + (line[l] + line[r]) * fw); };
    if (edgeA <= edgeB) {
      for (let x = 0; x < edgeA; x++) step(x, 0, x + radius, 0, x + radius + 1);
      for (let x = edgeA; x < edgeB; x++) step(x, x - radius - 1, x + radius, x - radius - 1, x + radius + 1);
      for (let x = edgeB; x <= lastx; x++) step(x, x - radius - 1, lastx, x - radius - 1, lastx);
    } else {
      for (let x = 0; x < edgeB; x++) step(x, 0, x + radius, 0, x + radius + 1);
      for (let x = edgeB; x < edgeA; x++) step(x, 0, lastx, 0, lastx);
      for (let x = edgeA; x <= lastx; x++) step(x, x - radius - 1, lastx, x - radius - 1, lastx);
    }
    return out;
  }
  function pilGauss(img, radius) {
    if (!(radius > 0)) return img;
    const fround = Math.fround, passes = 3;
    const sigma2 = fround(fround(radius * radius) / passes);
    const L = fround(Math.sqrt(12.0 * sigma2 + 1.0)), l = fround(Math.floor((L - 1.0) / 2.0));
    let a = fround((2 * l + 1) * (l * (l + 1) - 3 * sigma2));
    a = fround(a / (6 * (sigma2 - (l + 1) * (l + 1))));
    const fr = fround(l + a), { w, h } = img;
    let rows = [];
    for (let y = 0; y < h; y++) { let line = new Uint8Array(w); for (let x = 0; x < w; x++) line[x] = Math.round(img.d[y * w + x]); for (let i = 0; i < passes; i++) line = pilBoxLine(line, w, fr); rows.push(line); }
    const out = new Float32Array(w * h);
    for (let x = 0; x < w; x++) { let col = new Uint8Array(h); for (let y = 0; y < h; y++) col[y] = rows[y][x]; for (let i = 0; i < passes; i++) col = pilBoxLine(col, h, fr); for (let y = 0; y < h; y++) out[y * w + x] = col[y]; }
    return { w, h, d: out };
  }
  T.pilGauss = pilGauss;

  // PIL ImageFilter.UnsharpMask(radius=2, percent=80, threshold=3), on Pillow's own blur
  function unsharp(img, radius, percent, threshold) {
    const b = pilGauss(img, radius), out = new Float32Array(img.d.length);
    for (let i = 0; i < out.length; i++) {
      const diff = img.d[i] - b.d[i];
      out[i] = Math.abs(diff) >= threshold ? Math.min(255, Math.max(0, img.d[i] + diff * percent / 100)) : img.d[i];
    }
    return { w: img.w, h: img.h, d: out };
  }
  T.unsharp = unsharp;

  // PIL ImageOps.autocontrast(cutoff=1)
  function autocontrast(img, cutoff) {
    const hist = new Array(256).fill(0), n = img.d.length;
    for (let i = 0; i < n; i++) hist[Math.round(img.d[i])]++;
    const cut = n * cutoff / 100;
    let lo = 0, acc = 0; while (lo < 255 && acc + hist[lo] <= cut) { acc += hist[lo]; lo++; }
    let hi = 255; acc = 0; while (hi > 0 && acc + hist[hi] <= cut) { acc += hist[hi]; hi--; }
    if (hi <= lo) return img;
    const out = new Float32Array(n), sc = 255 / (hi - lo);
    for (let i = 0; i < n; i++) out[i] = Math.min(255, Math.max(0, Math.round((img.d[i] - lo) * sc)));
    return { w: img.w, h: img.h, d: out };
  }
  T.autocontrast = autocontrast;

  // ---- levels: rows top-down, each row nx powers (0 = off) ----
  T.levels = function (g, p) {
    const { w: nx, h: ny } = g, L = [];
    const px = (img, c, r) => img.d[r * nx + c];
    if (p.mode === 'threshold') {
      const b = pilGauss(g, p.blur);
      for (let r = 0; r < ny; r++) { const row = []; for (let c = 0; c < nx; c++) row.push(px(b, c, r) < p.thresh ? p.power : 0); L.push(row); }
    } else if (p.mode === 'lines') {
      const b = pilGauss(g, p.blur), [light, mid, dark] = p.tones;
      for (let r = 0; r < ny; r++) {
        const row = [];
        for (let c = 0; c < nx; c++) {
          const v = px(b, c, r);
          if (v < dark) { row.push(p.power); continue; }
          const every = v < mid ? 2 : v < light ? 4 : 0;
          row.push(every && r % every === 0 ? p.sparsePower : 0);
        }
        L.push(row);
      }
    } else if (p.mode === 'dither') {
      // Pillow convert('1') (libImaging/Convert.c tobilevel): integer Floyd-Steinberg, the same rounding
      const errors = new Int32Array(nx + 1), clip8 = v => v < 0 ? 0 : v > 255 ? 255 : v;
      for (let r = 0; r < ny; r++) {
        const row = [];
        let l = 0, l0 = 0, l1 = 0;
        for (let c = 0; c < nx; c++) {
          l = clip8(Math.round(g.d[r * nx + c]) + Math.trunc((l + errors[c + 1]) / 16));
          const out = l > 128 ? 255 : 0;
          row.push(out === 0 ? p.power : 0);
          l -= out;
          const l2 = l, d2 = l + l;
          l += d2; errors[c] = l + l0;
          l += d2; l0 = l + l1; l1 = l2;
          l += d2;
        }
        errors[nx] = l0;
        L.push(row);
      }
    } else if (p.mode === 'jarvis' || p.mode === 'stucki') {
      // [dx, dy, weight]: Jarvis-Judice-Ninke (sum 48) and Stucki (sum 42)
      const K = p.mode === 'jarvis'
        ? [[1, 0, 7], [2, 0, 5], [-2, 1, 3], [-1, 1, 5], [0, 1, 7], [1, 1, 5], [2, 1, 3], [-2, 2, 1], [-1, 2, 3], [0, 2, 5], [1, 2, 3], [2, 2, 1]]
        : [[1, 0, 8], [2, 0, 4], [-2, 1, 2], [-1, 1, 4], [0, 1, 8], [1, 1, 4], [2, 1, 2], [-2, 2, 1], [-1, 2, 2], [0, 2, 4], [1, 2, 2], [2, 2, 1]];
      const sum = K.reduce((a, k) => a + k[2], 0), e = Float32Array.from(g.d);
      for (let r = 0; r < ny; r++) {
        const row = [];
        for (let c = 0; c < nx; c++) {
          const v = e[r * nx + c], o = v < 128 ? 0 : 255, err = (v - o) / sum;
          row.push(o === 0 ? p.power : 0);
          for (const [dx, dy, w] of K) { const x = c + dx, y = r + dy; if (x >= 0 && x < nx && y < ny) e[y * nx + x] += err * w; }
        }
        L.push(row);
      }
    } else if (p.mode === 'sketch') {
      // flat areas come out white, edges dark, whatever their own tone: lines about 0.6 mm wide;
      // a light pre-blur and the +24 offset keep grain in dark areas from turning into dots
      const s0 = pilGauss(g, 1), b = pilGauss(g, Math.max(2, Math.round(0.6 / p.step))), cut = 150 + p.sketch;
      for (let r = 0; r < ny; r++) {
        const row = [];
        for (let c = 0; c < nx; c++) { const i = r * nx + c, s = 255 * (s0.d[i] + 24) / (b.d[i] + 24); row.push(s < cut ? p.power : 0); }
        L.push(row);
      }
    } else if (p.mode === 'halftone') {
      const cp = Math.max(1, Math.round(p.cell / p.step)), order = [];
      for (let i = 0; i < cp; i++) for (let j = 0; j < cp; j++) order.push([(i + 0.5 - cp / 2) ** 2 + (j + 0.5 - cp / 2) ** 2, i, j]);
      order.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
      const rank = {}; order.forEach((o, k) => { rank[o[1] + ',' + o[2]] = k; });
      const n = cp * cp;
      for (let r = 0; r < ny; r++) {
        const row = [];
        for (let c = 0; c < nx; c++) {
          const v = px(g, c, r);
          if (v >= p.white) { row.push(0); continue; }
          const cov = p.cmin + (1 - p.cmin) * (255 - v) / 255;
          row.push(rank[(c % cp) + ',' + (r % cp)] < Math.ceil(cov * n - 1e-9) ? p.power : 0);
        }
        L.push(row);
      }
    } else { // gray
      for (let r = 0; r < ny; r++) {
        const row = [];
        for (let c = 0; c < nx; c++) {
          const v = px(g, c, r);
          if (v >= p.white) { row.push(0); continue; }
          let dk = (255 - v) / 255;
          if (p.grayLevels > 0) dk = Math.min(p.grayLevels - 1, Math.floor(dk * p.grayLevels)) / Math.max(1, p.grayLevels - 1);
          row.push(pyRound(p.pmin + (p.power - p.pmin) * dk));
        }
        L.push(row);
      }
    }
    return L;
  };

  // Python round(): half to even
  function pyRound(x) { const f = Math.floor(x), d = x - f; if (d > 0.5) return f + 1; if (d < 0.5) return f; return f % 2 === 0 ? f : f + 1; }

  // Python f'{v:.2f}' (round half to even on the exact binary value)
  function f2(v) {
    const a = Math.abs(v).toFixed(20), frac = a.split('.')[1];
    let s = v.toFixed(2);                               // JS: ties go up
    if (frac.slice(2) === '5' + '0'.repeat(17) && (+frac[1]) % 2 === 0) {  // exact binary tie: Python rounds to even
      s = (v < 0 ? '-' : '') + a.split('.')[0] + '.' + frac.slice(0, 2);
    }
    return s === '-0.00' ? '0.00' : s;
  }
  T.f2 = f2;

  // The run-up beside a line (overscan) ends at the edge of the work area: past it the engraver stops with a soft limit alarm
  const FIELD = 55, inField = (x) => Math.min(FIELD, Math.max(0, x));

  // ---- G-code, the same as nuotrauka2gcode.py ----
  T.gcode = function (levels, nx, p) {
    const x0 = p.cx - p.w / 2, yTop = p.cy + levels.length * p.step / 2, lines = ['G21', 'G90', 'M3 S0'];
    levels.forEach((row, r) => {
      const y = yTop - (r + 0.5) * p.step;
      let segs = [], c = 0;
      while (c < nx) { const s = row[c], st = c; while (c < nx && row[c] === s) c++; segs.push([st, c, s]); }
      const burn = segs.filter(sg => sg[2] > 0);
      if (!burn.length) return;
      const first = burn[0][0], last = burn[burn.length - 1][1];
      segs = segs.filter(sg => sg[0] >= first && sg[1] <= last);
      const fwd = r % 2 === 0;
      if (!fwd) segs = segs.slice().reverse().map(([st, e, s]) => [e, st, s]);
      const dd = fwd ? 1 : -1;
      lines.push('G0 X' + f2(inField(x0 + segs[0][0] * p.step - dd * p.overscan)) + ' Y' + f2(y), 'G1 X' + f2(x0 + segs[0][0] * p.step) + ' F' + p.feed + ' S0');
      for (const [, e, s] of segs) lines.push(s > 0 ? 'G1 X' + f2(x0 + e * p.step) + ' S' + s : 'G0 X' + f2(x0 + e * p.step));
      lines.push('G0 X' + f2(inField(x0 + segs[segs.length - 1][1] * p.step + dd * p.overscan)));
    });
    lines.push('M5 S0', 'G0 X' + f2(p.cx) + ' Y' + f2(p.cy));
    return lines;
  };

  // ---- outlines of the burnt areas, as polylines in mm: marching squares over the pixel centres (so a slanted edge is
  // a slanted line, not a staircase), the pieces joined into loops, then thinned (Ramer-Douglas-Peucker, tol mm).
  T.contours = function (levels, nx, p, tol) {
    const ny = levels.length, x0 = p.cx - p.w / 2, yTop = p.cy + ny * p.step / 2;
    const on = (r, c) => r >= 0 && r < ny && c >= 0 && c < nx && levels[r][c] > 0 ? 1 : 0;
    // a point on the grid of pixel centres and edge midpoints, as an integer key: (2*row+1, 2*col+1) are centres
    const key = (R, C) => R * 4 * (nx + 2) + C;
    const segs = new Map();                      // endpoint key -> list of [other end key]
    const seen = new Set();
    const add = (a, b) => { (segs.get(a) || segs.set(a, []).get(a)).push(b); (segs.get(b) || segs.set(b, []).get(b)).push(a); };
    for (let r = -1; r < ny; r++) for (let c = -1; c < nx; c++) {
      const tl = on(r, c), tr = on(r, c + 1), br = on(r + 1, c + 1), bl = on(r + 1, c);
      const idx = tl * 8 + tr * 4 + br * 2 + bl;
      if (idx === 0 || idx === 15) continue;
      // edge midpoints of the cell between the four centres, in half-pixel units (+2 so -1 rows stay positive)
      const R = 2 * r + 2, C = 2 * c + 2;
      const T_ = key(R, C + 1), Rt = key(R + 1, C + 2), B = key(R + 2, C + 1), L_ = key(R + 1, C);
      const cases = { 1: [[L_, B]], 2: [[B, Rt]], 3: [[L_, Rt]], 4: [[T_, Rt]], 5: [[L_, T_], [B, Rt]], 6: [[T_, B]], 7: [[L_, T_]],
                      8: [[L_, T_]], 9: [[T_, B]], 10: [[T_, Rt], [L_, B]], 11: [[T_, Rt]], 12: [[L_, Rt]], 13: [[B, Rt]], 14: [[L_, B]] };
      // the outline runs through the centres of the burnt pixels next to the edge, not on the edge itself: the
      // dot is as wide as a row, so traced on the edge it burnt half a dot outside and thickened small letters
      const ctr = { [T_]: tl ? key(R, C) : key(R, C + 2), [Rt]: tr ? key(R, C + 2) : key(R + 2, C + 2),
                    [B]: bl ? key(R + 2, C) : key(R + 2, C + 2), [L_]: tl ? key(R, C) : key(R + 2, C) };
      for (const [a, b] of cases[idx]) {         // the cells on both sides of a pixel row give the same piece: once
        const u = ctr[a], v = ctr[b], k2 = u < v ? u + ':' + v : v + ':' + u;
        if (u !== v && !seen.has(k2)) { seen.add(k2); add(u, v); }
      }
    }
    const toMm = (k) => { const W = 4 * (nx + 2), R = Math.floor(k / W), C = k % W;
      return [x0 + ((C - 2) / 2 + 0.5) * p.step, yTop - ((R - 2) / 2 + 0.5) * p.step]; };
    const polys = [];
    for (const start of segs.keys()) {
      if (!segs.get(start).length) continue;
      const pts = [start];
      let cur = start;
      for (;;) {
        const nb = segs.get(cur);
        if (!nb.length) break;
        const nxt = nb.pop();
        const back = segs.get(nxt); back.splice(back.indexOf(cur), 1);
        pts.push(nxt); cur = nxt;
        if (nxt === start) break;
      }
      if (pts.length < 3) continue;
      const mm = pts.map(toMm), e = tol || 0.04;
      if (pts[pts.length - 1] === start) {        // a closed loop: thin its two halves, split at the farthest point
        let far = 1, fd = -1;
        for (let i = 1; i < mm.length - 1; i++) { const d = Math.hypot(mm[i][0] - mm[0][0], mm[i][1] - mm[0][1]); if (d > fd) { fd = d; far = i; } }
        polys.push(rdp(mm.slice(0, far + 1), e).concat(rdp(mm.slice(far), e).slice(1)));
      } else polys.push(rdp(mm, e));
    }
    return polys;
  };
  function rdp(pts, tol) {
    if (pts.length < 3) return pts;
    const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1;
    const st = [[0, pts.length - 1]];
    while (st.length) {
      const [a, b] = st.pop(); let m = -1, md = tol;
      const [ax, ay] = pts[a], [bx, by] = pts[b], dx = bx - ax, dy = by - ay, l = Math.hypot(dx, dy) || 1e-9;
      for (let i = a + 1; i < b; i++) { const d = Math.abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / l; if (d > md) { md = d; m = i; } }
      if (m > 0) { keep[m] = 1; st.push([a, m], [m, b]); }
    }
    return pts.filter((_, i) => keep[i]);
  }

  // ---- G-code object by object: the picture is split into separate objects (a logo, a line of text, an icon) and
  // each is filled on its own, row by row back and forth, before the head goes to the nearest next one - instead of
  // every row running across the whole picture and jumping over the empty space between objects.
  // Burnt runs closer than p.join mm in a row belong together (the letters of a word); runs on neighbouring rows
  // that overlap belong together. The rows, powers and overscan are those of gcode(), only their order differs.
  T.gcodeObjects = function (levels, nx, p) {
    const x0 = p.cx - p.w / 2, yTop = p.cy + levels.length * p.step / 2, lines = ['G21', 'G90', 'M3 S0'];
    const join = Math.max(1, Math.round((p.join || 2) / p.step));
    const runs = [], rowRuns = [];               // runs of burnt pixels: [row, start, end)
    levels.forEach((row, r) => {
      const rr = [];
      let c = 0;
      while (c < nx) {
        if (row[c] > 0) { const a = c; while (c < nx && row[c] > 0) c++; rr.push(runs.length); runs.push([r, a, c]); }
        else c++;
      }
      rowRuns.push(rr);
    });
    const par = runs.map((_, i) => i);
    const find = (i) => { while (par[i] !== i) { par[i] = par[par[i]]; i = par[i]; } return i; };
    const join2 = (i, j) => { i = find(i); j = find(j); if (i !== j) par[j] = i; };
    rowRuns.forEach((rr, r) => {
      for (let k = 1; k < rr.length; k++) if (runs[rr[k]][1] - runs[rr[k - 1]][2] <= join) join2(rr[k - 1], rr[k]);
      if (r === 0) return;
      const up = rowRuns[r - 1];
      let u = 0;
      for (const i of rr) {                       // overlap with a run of the row above (both lists go left to right)
        while (u < up.length && runs[up[u]][2] <= runs[i][1]) u++;
        for (let v = u; v < up.length && runs[up[v]][1] < runs[i][2]; v++) join2(i, up[v]);
      }
    });
    const objs = new Map();                      // root -> Map(row -> [run indexes])
    runs.forEach((rn, i) => {
      const k = find(i);
      if (!objs.has(k)) objs.set(k, new Map());
      const m = objs.get(k);
      if (!m.has(rn[0])) m.set(rn[0], []);
      m.get(rn[0]).push(i);
    });
    const left = [...objs.values()].map((m) => [...m.keys()].sort((a, b) => a - b).map((r) => [r, m.get(r)]));
    let hx = p.cx;                                // start from the middle
    const outl = p.outline ? T.contours(levels, nx, p) : null;   // outline + fill, as a 3D printer's perimeter
    const X = (px) => x0 + px * p.step, Yr = (r) => yTop - (r + 0.5) * p.step;
    // top to bottom, and left to right among the objects that start on the same rows (within 1 mm), like reading
    const band = Math.max(1, Math.round(1 / p.step)), lx = (rows) => runs[rows[0][1][0]][1];
    left.sort((u, v) => (Math.floor(u[0][0] / band) - Math.floor(v[0][0] / band)) || (lx(u) - lx(v)));
    for (const rows of left) {
      const [r0, i0] = rows[0], a = X(runs[i0[0]][1]), b = X(runs[i0[i0.length - 1]][2]);
      let fwd = Math.abs(a - hx) <= Math.abs(b - hx);   // start from the end nearer to the head
      const rTop = rows[0][0], rBot = rows[rows.length - 1][0];
      let cMin = Infinity, cMax = -1, sMax = 0;
      for (const [r, idx] of rows) for (const i of idx) { cMin = Math.min(cMin, runs[i][1]); cMax = Math.max(cMax, runs[i][2]);
        for (let c = runs[i][1]; c < runs[i][2]; c++) sMax = Math.max(sMax, levels[r][c]); }
      for (const [r, idx] of rows) {
        const row = levels[r], y = Yr(r), first = runs[idx[0]][1], last = runs[idx[idx.length - 1]][2];
        let segs = [];
        for (let k = 0; k < idx.length; k++) {   // this object's runs split by power, the gaps between them as moves
          const [, a, e] = runs[idx[k]];
          if (k) segs.push([runs[idx[k - 1]][2], a, 0]);
          let c = a;
          while (c < e) { const s = row[c], st = c; while (c < e && row[c] === s) c++; segs.push([st, c, s]); }
        }
        if (!fwd) segs = segs.slice().reverse().map(([st, e, s]) => [e, st, s]);
        const dd = fwd ? 1 : -1, sx = fwd ? first : last;
        lines.push('G0 X' + f2(inField(X(sx) - dd * p.overscan)) + ' Y' + f2(y), 'G1 X' + f2(X(sx)) + ' F' + p.feed + ' S0');
        for (const [, e, s] of segs) lines.push(s > 0 ? 'G1 X' + f2(X(e)) + ' S' + s : 'G0 X' + f2(X(e)));
        hx = inField(X(segs[segs.length - 1][1]) + dd * p.overscan);
        lines.push('G0 X' + f2(hx));
        fwd = !fwd;
      }
      if (outl) {                                 // then its outlines, at the object's power: sharp edges
        const bx0 = X(cMin) - p.step, bx1 = X(cMax) + p.step, by1 = Yr(rTop) + p.step, by0 = Yr(rBot) - p.step;
        for (let k = outl.length - 1; k >= 0; k--) {
          const pl = outl[k], [px, py] = pl[0];
          if (px < bx0 || px > bx1 || py < by0 || py > by1) continue;
          outl.splice(k, 1);
          lines.push('G0 X' + f2(px) + ' Y' + f2(py), 'G1 X' + f2(pl[1][0]) + ' Y' + f2(pl[1][1]) + ' F' + p.feed + ' S' + sMax);
          for (let i = 2; i < pl.length; i++) lines.push('G1 X' + f2(pl[i][0]) + ' Y' + f2(pl[i][1]));
          lines.push('G1 S0');
          hx = pl[pl.length - 1][0];
        }
      }
    }
    lines.push('M5 S0', 'G0 X' + f2(p.cx) + ' Y' + f2(p.cy));
    return lines;
  };

  // G-code made `passes` times one after the other (cutting, deeper burns)
  T.repeat = function (lines, passes) { let out = []; for (let i = 0; i < Math.max(1, passes || 1); i++) out = out.concat(lines); return out; };

  // cutting: each polyline [[x, y] mm, ...] at `power` (S) and `feed`, all of them `passes` times;
  // M4 (dynamic power) keeps the burn even where the head slows down in corners
  T.cutGcode = function (polys, p) {
    const lines = ['G21', 'G90', 'M4 S0'];
    for (let n = 0; n < Math.max(1, p.passes || 1); n++) {
      for (const pl of polys) {
        if (pl.length < 2) continue;
        lines.push('G0 X' + f2(pl[0][0]) + ' Y' + f2(pl[0][1]));
        lines.push('G1 X' + f2(pl[1][0]) + ' Y' + f2(pl[1][1]) + ' F' + p.feed + ' S' + p.power);
        for (let i = 2; i < pl.length; i++) lines.push('G1 X' + f2(pl[i][0]) + ' Y' + f2(pl[i][1]));
      }
    }
    lines.push('M5 S0');
    return lines;
  };

  // minutes, as the Python estimate (G0 at 1000 mm/min)
  T.minutes = function (lines, feed) {
    let t = 0, x = null, y = null;
    for (const l of lines) {
      let nx = null, ny = null;
      for (const tok of l.split(' ')) { if (tok[0] === 'X') nx = parseFloat(tok.slice(1)); else if (tok[0] === 'Y') ny = parseFloat(tok.slice(1)); }
      nx = nx === null ? x : nx; ny = ny === null ? y : ny;
      if (x !== null && nx !== null && ny !== null) t += Math.hypot(nx - x, ny - y) / (l.startsWith('G0') ? 1000 : feed);
      x = nx; y = ny;
    }
    return t;
  };

  // ---- browser only: picture -> prepared grey image nx x ny ----
  T.prepare = function (source, p) {
    const sw = source.naturalWidth || source.width, sh = source.naturalHeight || source.height;
    const nx = Math.round(p.w / p.step), ny = Math.round(p.h / p.step);
    const c1 = document.createElement('canvas'); c1.width = sw; c1.height = sh;
    const x1 = c1.getContext('2d'); x1.fillStyle = '#fff'; x1.fillRect(0, 0, sw, sh); x1.drawImage(source, 0, 0); // transparent -> white
    const full = x1.getImageData(0, 0, sw, sh).data, g0 = new Float32Array(sw * sh);
    for (let i = 0; i < sw * sh; i++) g0[i] = Math.floor((full[i * 4] * 299 + full[i * 4 + 1] * 587 + full[i * 4 + 2] * 114) / 1000); // Pillow L
    let g = autocontrast({ w: sw, h: sh, d: g0 }, 1);
    if (p.gamma && p.gamma !== 1) g = { w: g.w, h: g.h, d: g.d.map(v => Math.floor(255 * Math.pow(v / 255, p.gamma))) };
    if (p.invert || p.bright || p.contrast) {
      const C = (p.contrast || 0) * 2.55, f = 259 * (C + 255) / (255 * (259 - C)), B = (p.bright || 0) * 2.55;
      g = { w: g.w, h: g.h, d: g.d.map(v => Math.min(255, Math.max(0, Math.round(f * ((p.invert ? 255 - v : v) - 128) + 128 + B)))) };
    }
    const c2 = document.createElement('canvas'); c2.width = sw; c2.height = sh;
    const x2 = c2.getContext('2d'), id = x2.createImageData(sw, sh);
    for (let i = 0; i < sw * sh; i++) { id.data[i * 4] = id.data[i * 4 + 1] = id.data[i * 4 + 2] = g.d[i]; id.data[i * 4 + 3] = 255; }
    x2.putImageData(id, 0, 0);
    const c3 = document.createElement('canvas'); c3.width = nx; c3.height = ny;
    const x3 = c3.getContext('2d'); x3.imageSmoothingEnabled = true; x3.imageSmoothingQuality = 'high'; x3.drawImage(c2, 0, 0, nx, ny);
    const small = x3.getImageData(0, 0, nx, ny).data, d = new Float32Array(nx * ny);
    for (let i = 0; i < nx * ny; i++) d[i] = small[i * 4];
    const u = unsharp({ w: nx, h: ny, d }, 2, 80, 3);
    for (let i = 0; i < u.d.length; i++) u.d[i] = Math.round(u.d[i]);
    return u;
  };

  // browser only: text lines as levels rows (burnt at power), bold in the given font family; the rows are shared equally,
  // all lines in one size. align: left, center (default) or right; mirror: for a flipped picture
  T.textRows = function (text, family, nx, rows, power, align, mirror) {
    const ls = text.split('\n'), n = ls.length, sc = n > 1 ? 4 : 8, W = nx * sc, H = rows * sc, lh = H / n, c = document.createElement('canvas'); c.width = W; c.height = H;
    const x = c.getContext('2d'); let size = lh; align = align || 'center';
    const fits = () => ls.every(t => { const m = x.measureText(t); return m.width <= W * 0.92 && m.actualBoundingBoxAscent + m.actualBoundingBoxDescent <= lh * 0.95; });
    for (; size > 4; size -= 2) { x.font = 'bold ' + size + 'px ' + family; if (fits()) break; }
    x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); if (mirror) { x.translate(W, 0); x.scale(-1, 1); }
    x.fillStyle = '#000'; x.textAlign = align; x.textBaseline = 'middle';
    ls.forEach((t, i) => x.fillText(t, align === 'left' ? W * 0.04 : align === 'right' ? W * 0.96 : W / 2, lh * (i + 0.5)));
    const s = document.createElement('canvas'); s.width = nx; s.height = rows; const sx = s.getContext('2d'); sx.imageSmoothingQuality = 'high'; sx.drawImage(c, 0, 0, nx, rows);
    const d = sx.getImageData(0, 0, nx, rows).data, out = [];
    for (let r = 0; r < rows; r++) { const row = []; for (let cc = 0; cc < nx; cc++) row.push(d[(r * nx + cc) * 4] < 140 ? power : 0); out.push(row); }
    return out;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = T; else root.TLImg = T;
})(this);
