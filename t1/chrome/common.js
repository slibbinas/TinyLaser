/* Shared by the background worker, the popup and the options page: where the engraver is and how to read it.
   The extension holds no site access when installed: the options page asks for the engraver's address only.
   Only status is read ("?", "$I", "$ST"); no command that moves the head, fires the laser or changes a setting. */
const DEFAULT_HOST = 'tinylaser.local';
// The page burns several passes by running this file of "$SD/Run=<file>" lines: it is not the picture's name
const PASS_FILE = 'tinylaser-passes.nc';

async function getHost() {
  const { host } = await chrome.storage.local.get('host');
  return (host || DEFAULT_HOST).trim();
}

// The permission pattern for the engraver. Match patterns take no port, so a port in the address is dropped.
function originFor(host) {
  return 'http://' + host.replace(/:\d+$/, '') + '/*';
}

async function hasAccess(host) {
  try { return await chrome.permissions.contains({ origins: [originFor(host)] }); }
  catch (e) { return false; }
}

// Theme is chosen in the options; the popup only obeys it. 'system' (default) = follow the OS.
async function getTheme() {
  const { theme } = await chrome.storage.local.get('theme');
  return (theme === 'light' || theme === 'dark') ? theme : 'system';
}
function applyTheme(t) {
  if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t);
  else document.documentElement.removeAttribute('data-theme');
}

async function get(url, timeoutMs) {
  return fetch(url, { cache: 'no-store', credentials: 'omit', signal: AbortSignal.timeout(timeoutMs || 6000) });
}

/* A command over HTTP. While the head moves the firmware answers 503 to every one of them: null = it is moving. */
async function command(host, cmd) {
  const r = await get('http://' + host + '/command?plain=' + encodeURIComponent(cmd));
  if (r.status === 503) return null;
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.text();
}

/* One status report over a WebSocket - the only way to read the progress of a burn. The engraver keeps one connection
   per browser and closes the older one; "independent_session" makes this one separate, so an open TinyLaser page
   keeps its own. Closed as soon as the report is in. */
function liveReport(host) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket('ws://' + host + '/?independent_session=1', ['arduino']);
    ws.binaryType = 'arraybuffer';
    let rx = '', ended = false;
    const end = (fn, v) => { if (ended) return; ended = true; clearTimeout(t); try { ws.close(); } catch (e) {} fn(v); };
    const t = setTimeout(() => end(reject, new Error('no report')), 5000);
    ws.onopen = () => ws.send('?');
    ws.onmessage = e => {
      rx += typeof e.data === 'string' ? e.data : new TextDecoder().decode(e.data);
      const m = rx.match(/<[^<>\n]+>/);
      if (m) end(resolve, m[0]);
    };
    ws.onerror = ws.onclose = () => end(reject, new Error('no live connection'));
  });
}

/* <State|MPos:x,y,z|FS:f,s|SD:percent,file> */
function parseReport(l) {
  const m = String(l).match(/<([^<>\n]+)>/);
  if (!m) throw new Error('This address does not answer like TinyLaser');
  const p = m[1].split('|'), s = { state: p[0].split(':')[0], file: '', pct: 0 };
  for (const f of p.slice(1)) {
    if (!f.startsWith('SD:')) continue;
    const v = f.slice(3), i = v.indexOf(',');
    s.pct = Math.max(0, Math.min(100, parseFloat(v) || 0));
    s.file = i < 0 ? '' : v.slice(i + 1).replace(/^.*\//, '');
  }
  return s;
}

async function readStatus(host) {
  const r = await command(host, '?');
  if (r !== null) return parseReport(r);
  try { return parseReport(await liveReport(host)); }
  catch (e) { return { state: 'Run', file: '', pct: 0, blind: true }; }  // moving, but no details this time
}

/* One word for what the engraver is doing. A file being run is a burn; a move without a file (Home, Frame, hand moves)
   is not. "Alarm" is also the normal state after power-on: the position is not known until Home. */
function phase(s) {
  if (!s) return 'offline';
  if (s.state === 'Alarm') return 'alarm';
  if (s.file || (s.blind && s.inJob)) return s.state === 'Hold' ? 'paused' : 'burning';
  if (s.state === 'Idle') return 'idle';
  return 'moving';
}

function fmtTime(sec) {
  sec = Math.max(0, Math.round(sec));
  const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), x = String(sec % 60).padStart(2, '0');
  return h ? h + ':' + String(m).padStart(2, '0') + ':' + x : m + ':' + x;
}

/* The engraver reports only how much of the file is read, so the time left comes from the speed seen so far in this
   pass. Nothing until there is enough to go by. */
function timeLeft(job) {
  if (!job) return null;
  const d = job.pct - job.pct0;
  return d >= 2 && job.run >= 45 ? job.run * (100 - job.pct) / d : null;
}
