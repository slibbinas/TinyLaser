// Checks t1/web/img2gcode.js against nuotrauka2gcode.py (dumps from parity_dump.py).
//   node t1/web/test/parity.js <dump_dir>
// 1) G-code: Python levels -> JS gcode() must equal the Python G-code line for line.
// 2) Whole chain from the same prepared grey image: JS levels() -> JS gcode() must equal the Python G-code,
//    so the blur (Pillow box blur), dither (Pillow integer Floyd-Steinberg) and rounding must match exactly.
'use strict';
const fs = require('fs'), path = require('path');
const T = require(path.join(__dirname, '..', 'img2gcode.js'));
const dir = process.argv[2];
let failed = 0;
for (const mode of ['threshold', 'dither', 'lines', 'gray', 'halftone']) {
  const j = JSON.parse(fs.readFileSync(path.join(dir, mode + '.json'), 'utf8'));
  const p = Object.assign({ mode }, j.params);
  const nx = j.prepared.w;

  const lines = T.gcode(j.levels, nx, p);
  let firstDiff = -1;
  const n = Math.max(lines.length, j.lines.length);
  for (let i = 0; i < n; i++) if (lines[i] !== j.lines[i]) { firstDiff = i; break; }
  const gOk = firstDiff < 0;

  const g = { w: j.prepared.w, h: j.prepared.h, d: Float32Array.from(j.prepared.d) };
  const L = T.levels(g, p);
  let same = 0, all = 0;
  for (let r = 0; r < j.levels.length; r++) for (let c = 0; c < nx; c++) { all++; if (L[r][c] === j.levels[r][c]) same++; }
  const share = 100 * same / all;
  const chain = T.gcode(L, nx, p);
  const lOk = share === 100 && chain.length === j.lines.length && chain.every((l, i) => l === j.lines[i]);

  console.log(`${mode.padEnd(9)} gcode ${gOk ? 'SAME' : 'DIFF at line ' + (firstDiff + 1) + ': JS "' + lines[firstDiff] + '" vs PY "' + j.lines[firstDiff] + '"'}` +
              ` (${j.lines.length} lines) | image->gcode ${lOk ? 'SAME' : 'DIFF'} (levels ${share.toFixed(2)} % equal)`);
  if (!gOk || !lOk) failed++;
}
process.exit(failed ? 1 : 0);
