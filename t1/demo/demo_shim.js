/* TinyLaser live demo: a pretend engraver in the browser behind the real web page (after TinyMakerWiFi's
   scripts/dev/demo_shim.js). build_demo.py puts this before the page's own scripts. It answers the page's
   fetch() calls (TF card, materials) and its WebSocket commands (status, Home, moves, Frame, Test fire, jobs,
   update check) the way the T1 Pro does, slowed to be watchable. Nothing leaves the browser except the
   release list read from GitHub. __FILES__ and __VERSION__ are filled in by build_demo.py. */
let LASTJOB = 'null';
window.PFILES = __FILES__;
window.FW = { state: 'Alarm', x: 0, y: 0, sd: '', s: 0, job: null, jog: null };
localStorage.setItem('tlSkipWifi', '1');
if (!localStorage.getItem('tlJobs')) localStorage.setItem('tlJobs', JSON.stringify([{ n: 'square-10mm.nc', t: Date.now() - 3600e3, s: 151, r: 'finished' }]));
const _f = window.fetch;
window.fetch = async (u, o) => {
  u = String(u);
  if (/^https:/.test(u)) return _f(u, o);  // GitHub: release list, dates and notes
  const m = (o && o.method) || 'GET';
  if (u.startsWith('/upload')) return new Response(JSON.stringify({ files: Object.keys(PFILES).map(n => ({ name: n, size: String(PFILES[n].length) })), total: '3.69 GB', used: '608 KB' }));
  if (u.startsWith('/sd/')) {
    const n = decodeURIComponent(u.slice(4));
    if (m === 'DELETE') { delete PFILES[n]; return new Response(''); }
    if (m === 'PUT') { PFILES[n] = o.body; return new Response('', { status: 201 }); }
    return PFILES[n] != null ? new Response(PFILES[n]) : new Response('', { status: 404 });
  }
  if (u.startsWith('/flash/tinylaser-last')) { if (m === 'PUT') LASTJOB = o.body; return new Response(LASTJOB, { status: m === 'PUT' ? 201 : 200 }); }  // Repeat
  if (u.startsWith('/flash/')) return m === 'GET' ? new Response(u.includes('config') ? 'name: Hanboost T1 (TinyLaser)\n' : '[]') : new Response('', { status: 201 });
  if (u.startsWith('/updatefw')) return new Response('{"status":"3"}');
  return new Response('', { status: 404 });
};
// Files → Upload sends the file with XMLHttpRequest (for its progress bar): kept on the pretend TF card
const _X = window.XMLHttpRequest;
window.XMLHttpRequest = function () {
  const x = new _X(), o = x.open.bind(x), s = x.send.bind(x);
  let put = null;
  let fw = false;
  x.open = (m, u, ...r) => { fw = m === 'POST' && String(u).startsWith('/updatefw'); put = m === 'PUT' && String(u).startsWith('/sd/') ? decodeURIComponent(String(u).slice(4)) : null; if (!put && !fw) o(m, u, ...r); };
  x.send = (b) => {
    if (fw) { Object.defineProperty(x, 'status', { value: 200 }); Object.defineProperty(x, 'responseText', { value: '{"status":"3"}' });
      let p = 0; const iv = setInterval(() => { p += .2; x.upload.onprogress && x.upload.onprogress({ loaded: p, total: 1 }); if (p >= 1) { clearInterval(iv); x.onload && x.onload(); setTimeout(() => WSI.onopen && WSI.onopen(), 2500); } }, 300); return; }
    if (put == null) return s(b);
    Object.defineProperty(x, 'status', { value: 201 }); Object.defineProperty(x, 'responseText', { value: '' });
    (b && b.text ? b.text() : Promise.resolve(String(b))).then((t) => { PFILES[put] = t; x.onload && x.onload(); });
  };
  return x;
};
class FakeWS {
  constructor() { this.readyState = 1; window.WSI = this; setTimeout(() => this.onopen && this.onopen(), 10); this.iv = setInterval(() => this.tick(), 250); }
  emit(l) { this.onmessage && this.onmessage({ data: l + '\n' }); }
  tick() {
    const j = FW.job;
    if (FW.jog) { const g = FW.jog, dx = g.x - FW.x, dy = g.y - FW.y, d = Math.hypot(dx, dy), st = g.f / 60 * .25; if (d <= st) { FW.x = g.x; FW.y = g.y; FW.jog = null; FW.state = 'Idle'; } else { FW.x += dx / d * st; FW.y += dy / d * st; } }
    if (j && FW.state === 'Run') {
      j.i = Math.min(j.seg.length - 1, j.i + Math.max(1, Math.round(j.seg.length / 80))); const s = j.seg[j.i]; FW.x = (s[0] + s[2]) / 2; FW.y = (s[1] + s[3]) / 2; FW.s = 800;
      FW.sd = (100 * j.i / (j.seg.length - 1)).toFixed(1) + ',/' + j.name;
      if (j.i >= j.seg.length - 1) {
        if (FW.runs && FW.runs.length) { FW.sd = '100.0,/' + FW.outer; this.start(FW.runs.shift()); }  // a file of $SD/Run lines: the next one
        else { FW.job = null; FW.runs = null; FW.sd = ''; FW.state = 'Idle'; FW.s = 0; FW.x = 0; FW.y = 0; }
      }
    }
    this.emit('<' + FW.state + '|MPos:' + FW.x.toFixed(3) + ',' + FW.y.toFixed(3) + ',0.000|FS:' + (FW.job ? 500 : 0) + ',' + FW.s + (FW.sd ? '|SD:' + FW.sd : '') + '>');
  }
  send(c) {
    if (c === '\x18') { FW.runs = null; FW.job = null; FW.jog = null; FW.sd = ''; FW.s = 0; FW.state = 'Alarm'; setTimeout(() => { this.emit('ALARM:3'); this.emit('Grbl 4.1 [FluidNC]'); }, 100); return; }
    if (c === '!') { if (FW.job) FW.state = 'Hold:0'; FW.s = 0; return; }
    if (c === '~') { if (FW.job) FW.state = 'Run'; return; }
    if (c === '?' || c.charCodeAt(0) >= 0x80) return;
    c = c.trim();
    const ok = (ms) => setTimeout(() => this.emit('ok'), ms || 5);
    if (c.startsWith('$H')) { FW.state = 'Home'; setTimeout(() => { FW.state = 'Idle'; FW.x = 0; FW.y = 0; this.emit('[MSG:Homed:XY]'); this.emit('ok'); }, 1200); return; }
    if (c.startsWith('$I')) { setTimeout(() => { this.emit('[VER:4.1 FluidNC v4.1.1 (demo) (esp32-wifi) :]'); this.emit('[MSG:Mode=STA:SSID=Home:Status=Connected:IP=192.168.1.146:MAC=x]'); this.emit('ok'); }, 5); return; }
    if (c.startsWith('$ST')) { setTimeout(() => { for (const l of ['run_s=7380', 'laser_s=3120', 'jobs=12', 'jobs_s=6900', 'boots=41', 'uptime_s=3725', 'reset=power-on', 'rssi=-58', 'heap=82000', 'heap_min=46000', 'heap_block=73000']) this.emit('[MSG:Stats: ' + l + ']'); this.emit('ok'); }, 5); return; }
    if (c.startsWith('$TE')) { if (c[3] === '=') FW.tele = c[4] !== '0'; setTimeout(() => { this.emit('[MSG:Telemetry: ' + (FW.tele === false ? 'off' : 'on') + ']'); this.emit('ok'); }, 5); return; }
    if (c.startsWith('$FW/Expect=')) { ok(); setTimeout(() => this.emit('[MSG:INFO: FW: expect ok version=' + c.slice(11).split(',')[0] + ']'), 300); return; }
    if (c.startsWith('$SD/Run=')) { const n = decodeURIComponent(c.slice(9)), runs = (PFILES[n] || '').split('\n').map(l => l.trim()).filter(l => l.startsWith('$SD/Run=')).map(l => decodeURIComponent(l.slice(9)));
      if (runs.length) { FW.outer = n; FW.runs = runs; this.start(FW.runs.shift()); } else { FW.runs = null; this.start(n); } ok(); return; }
    let m = c.match(/^\$J=G9([01]) G21 (.*)/);
    if (m) { const g = { x: FW.x, y: FW.y, f: +((m[2].match(/F([\d.]+)/) || [0, 1000])[1]) }; for (const w of m[2].matchAll(/([XY])(-?[\d.]+)/g)) { const v = +w[2], k = w[1].toLowerCase(); g[k] = Math.max(0, Math.min(55, m[1] === '0' ? v : FW[k] + v)); } FW.jog = g; FW.state = 'Jog'; ok(); return; }
    if (c.startsWith('M3')) FW.s = 10;
    if (c.startsWith('M5')) FW.s = 0;
    m = c.match(/^G0 X([\d.]+) Y([\d.]+)/); if (m) { FW.x = +m[1]; FW.y = +m[2]; }
    if (c.includes('G91')) FW.rel = 1;
    if (c.includes('G90')) FW.rel = 0;
    m = c.match(/^G1 (?:X(-?[\d.]+))? ?(?:Y(-?[\d.]+))?/); if (m && !FW.rel) { if (m[1]) FW.x = +m[1]; if (m[2]) FW.y = +m[2]; }  // Frame traces the box
    ok(c.startsWith('G4') ? 500 : c.startsWith('G1') ? 300 : 5);
  }
  start(n) { FW.job = { name: n, seg: parse(PFILES[n] || '').seg, i: 0 }; FW.state = 'Run'; }
  close() {}
}
window.WebSocket = FakeWS;
