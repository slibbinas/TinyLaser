/* Once a minute: read the engraver's status and paint the toolbar badge. The popup asks for the same reading when it
   opens, so there is one reader and one place that follows the job. */
importScripts('common.js');

const COLORS = { burning: '#e8720c', paused: '#d69e2e', done: '#2fbf4f', alarm: '#c93b45', offline: '#777777' };
let running = null;

function tick(details) {
  if (!running) running = read(details).finally(() => { running = null; });
  return running;
}

async function read(details) {
  const host = await getHost();
  // Without access to the engraver's address a fetch only fails; say what is missing instead.
  if (!(await hasAccess(host))) {
    await chrome.storage.local.set({ last: null, lastErr: 'no-access' });
    paint('setup');
    return;
  }
  const st = await chrome.storage.local.get(['job', 'done', 'stopped', 'lost', 'lastJob', 'facts']);
  let s = null, err = '';
  try { s = await readStatus(host); } catch (e) { err = e.name === 'TimeoutError' ? 'timeout' : String(e.message || e); }
  let job = st.job || null, done = !!st.done, stopped = !!st.stopped, lost = !!st.lost, lastJob = st.lastJob || null;
  if (s) s.inJob = !!job;
  const p = phase(s), now = Date.now();

  if (p === 'burning' || p === 'paused') {
    if (s.blind) { if (job) job.at = now; }
    else job = follow(job, s, now);
    done = stopped = lost = false;
  } else if (p === 'offline') {
    if (job && !lost) { lost = true; notify('lost', 'Engraver stopped answering', name(job) + ' was burning a moment ago - check the engraver.'); }
  } else if (p !== 'moving' && job) {
    // the file is not running any more: an alarm stopped it, or it ended (or was stopped) between two readings
    if (p === 'alarm') { stopped = true; notify('alarm', 'Engraving stopped', name(job) + ' - open TinyLaser to see why.'); }
    else { done = true; notify('done', 'Engraving ended', name(job) + ' is no longer running.'); }
    lastJob = { file: job.file, at: now, alarm: p === 'alarm' };
    job = null; lost = false;
  }
  if (p === 'idle') stopped = false;

  let facts = st.facts && st.facts.host === host ? st.facts : null;
  if (details && s && (p === 'idle' || p === 'alarm')) facts = await readFacts(host, facts);
  await chrome.storage.local.set({ last: s, lastErr: err, job, done, stopped, lost, lastJob, facts });
  paint(p, job, done, stopped);
}

// The job across the readings: run = seconds burning (pauses left out) in this pass, pct0 = where the count began.
function follow(job, s, now) {
  if (s.file === PASS_FILE) return job ? { ...job, at: now, state: s.state } : null;  // between two passes
  if (!job || job.file !== s.file) return { file: s.file, pass: 1, pct0: s.pct, pct: s.pct, run: 0, at: now, state: s.state };
  const j = { ...job };
  if (s.pct < j.pct - 5) { j.pass++; j.pct0 = s.pct; j.run = 0; }   // the same file from its start: the next pass
  else if (j.state !== 'Hold') j.run += (now - j.at) / 1000;
  j.pct = s.pct; j.at = now; j.state = s.state;
  return j;
}
const name = job => (job && job.file) || 'The job';

// Firmware version, signal and counters - only for an open popup, and only while the head stands.
async function readFacts(host, old) {
  const f = { ...(old || {}), host };
  try {
    const st = await command(host, '$ST') || '';
    for (const m of st.matchAll(/Stats: (rssi|jobs|laser_s)=(-?\d+)/g)) f[m[1]] = +m[2];
    const b = (await command(host, '$I') || '').match(/\(([\w.-]+-[0-9a-f]{7,8}[\w-]*)\)/);
    // "$I" names the build, not the TinyLaser version: that is in the page, read once for each new build.
    if (b && b[1] !== f.build) {
      const v = (await (await get('http://' + host + '/', 15000)).text()).match(/id="fwBadge"[^>]*>([\w.-]+)</);
      f.version = v ? v[1] : ''; f.build = b[1];
    }
  } catch (e) {}
  return f;
}

// Opt-in: 'notifications' is an optional permission, granted only by the options toggle.
async function notify(id, title, message) {
  try {
    if (!(await chrome.permissions.contains({ permissions: ['notifications'] }))) return;
    chrome.notifications.create('tl-' + id, { type: 'basic', iconUrl: 'icons/128.png', title: 'TinyLaser - ' + title, message });
  } catch (e) {}
}

function paint(p, job, done, stopped) {
  let text = '', color = COLORS.offline, title = 'Idle';
  if (p === 'burning') { text = job ? Math.floor(job.pct) + '%' : '...'; color = COLORS.burning; title = 'Burning ' + (job ? job.file : ''); }
  else if (p === 'paused') { text = 'II'; color = COLORS.paused; title = 'Paused ' + (job ? job.file : ''); }
  else if (p === 'offline') { text = '!'; title = 'Engraver not answering'; }
  else if (p === 'setup') { text = '?'; title = 'Set the engraver address'; }
  else if (stopped) { text = '!!'; color = COLORS.alarm; title = 'Engraving stopped by an alarm'; }
  else if (done) { text = '✓'; color = COLORS.done; title = 'Engraving ended'; }
  else if (p === 'alarm') title = 'Needs Home';
  else if (p === 'moving') title = 'Moving';
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color });
  chrome.action.setBadgeTextColor({ color: '#ffffff' });
  chrome.action.setTitle({ title: 'TinyLaser - ' + title });
}

// A fresh install has no access to any engraver: open the address field straight away.
chrome.runtime.onInstalled.addListener(d => {
  chrome.alarms.create('tick', { periodInMinutes: 1 }); tick();
  if (d.reason === 'install') chrome.runtime.openOptionsPage();
});
chrome.runtime.onStartup.addListener(() => { chrome.alarms.create('tick', { periodInMinutes: 1 }); tick(); });
chrome.permissions.onAdded.addListener(() => tick());
chrome.permissions.onRemoved.addListener(() => tick());
chrome.alarms.onAlarm.addListener(a => { if (a.name === 'tick') tick(); });
chrome.runtime.onMessage.addListener((m, _s, reply) => {
  if (m === 'read') { tick(true).then(() => reply(true), () => reply(false)); return true; }
  // popup opened: what ended has been seen
  if (m === 'seen') { chrome.storage.local.set({ done: false, stopped: false }).then(() => reply(true)); return true; }
  // another address: nothing known about the old engraver counts
  if (m === 'moved') {
    chrome.storage.local.remove(['last', 'job', 'done', 'stopped', 'lost', 'lastJob', 'facts']).then(() => tick(true)).then(() => reply(true));
    return true;
  }
});
