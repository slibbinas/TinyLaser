const $ = id => document.getElementById(id);

function row(k, v) {
  if (v === undefined || v === null || v === '') return;
  const tr = document.createElement('tr');
  for (const x of [k, v]) { const td = document.createElement('td'); td.textContent = x; tr.append(td); }
  $('facts').append(tr);
}
const clock = ms => new Date(ms).toTimeString().slice(0, 5);

async function render() {
  const host = await getHost();
  const { last: s, lastErr: err, job, lastJob, facts } = await chrome.storage.local.get(['last', 'lastErr', 'job', 'lastJob', 'facts']);
  const p = phase(s), f = facts && facts.host === host ? facts : {};
  $('host').textContent = host;
  $('ver').textContent = f.version ? 'v' + f.version : '';
  $('facts').textContent = '';
  const setup = err === 'no-access', burn = p === 'burning' || p === 'paused';
  $('err').style.display = !s && err ? 'block' : 'none';
  $('err').textContent = setup
    ? 'Press "Engraver address" below, check the address and Save - Chrome then lets the extension read the engraver.'
    : err === 'timeout' || /failed to fetch/i.test(err || '') ? 'Switched off, or on another network?' : (err || '');
  $('state').textContent = !s ? (setup ? 'Not set up yet' : err ? 'Not answering' : '...')
    : p === 'burning' ? 'Burning' : p === 'paused' ? 'Paused' : p === 'idle' ? 'Idle'
    : p === 'alarm' ? (lastJob && lastJob.alarm ? 'Stopped by an alarm' : 'Needs Home')
    : s.state === 'Home' ? 'Homing' : 'Moving';
  $('job').style.display = burn && job ? 'block' : 'none';
  if (!s) return;
  if (burn && job) {
    $('model').textContent = job.file;
    $('fill').style.width = job.pct + '%';
    const left = timeLeft(job);
    row('Progress', Math.floor(job.pct) + ' %');
    if (job.pass > 1) row('Pass', job.pass);
    row(job.pass > 1 ? 'Left in this pass' : 'Time left',
      left === null ? 'counting...' : '~' + fmtTime(left) + (p === 'paused' ? '' : ' · ~' + clock(Date.now() + left * 1000)));
  } else if (lastJob) {
    row('Last job', lastJob.file);
    row(lastJob.alarm ? 'Stopped' : 'Ended', clock(lastJob.at));
  }
  row('Jobs', f.jobs);
  row('Laser time', f.laser_s === undefined ? '' : (f.laser_s / 3600).toFixed(1) + ' h');
  row('WiFi', f.rssi === undefined ? '' : f.rssi + ' dBm');
}

async function load() {
  $('refresh').disabled = true;
  try { await chrome.runtime.sendMessage('read'); } catch (e) {}
  $('refresh').disabled = false;
  await render();
}

/* An open TinyLaser tab is brought forward instead of opening another one. `url` is readable because of the
   engraver's host permission. */
$('open').addEventListener('click', async () => {
  const host = (await getHost()).toLowerCase();
  const tabs = await chrome.tabs.query({});
  const tab = tabs.find(t => { try { const u = new URL(t.url || ''); return u.protocol === 'http:' && u.host === host; } catch (e) { return false; } });
  if (tab) {
    await chrome.tabs.update(tab.id, { active: true });
    await chrome.windows.update(tab.windowId, { focused: true });
    window.close();
  } else chrome.tabs.create({ url: 'http://' + host + '/' });
});
$('refresh').addEventListener('click', load);
$('opts').addEventListener('click', e => { e.preventDefault(); chrome.runtime.openOptionsPage(); });

// a popup left open follows the minute readings, as the icon does
chrome.storage.onChanged.addListener(render);
chrome.runtime.sendMessage('seen').catch(() => {}).then(render).then(load);
