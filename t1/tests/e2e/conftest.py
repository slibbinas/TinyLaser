"""One suite, three targets (--lygis), as in TinyMakerWiFi tests/e2e:

  stendas   - the real page of this checkout + a pretend engraver on this PC (graveris.py), in Chrome
              without a window. No engraver needed. Default; CI.
  gyvas     - the page served by the real engraver (--graveris), read-only. Two locks: only commands that
              read are let out of the page (LEIDZIAMA), and every HTTP write is stopped. Anything else the
              page tries to send is not sent and fails the case. Stops at once if the engraver is working.
  telefonas - the same in the phone's own Chrome (ADB, --cdp port); the phone cases only.

A case that needs the fixture `g` (the pretend engraver) runs only on the stand.
"""
import json
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

import failai
from ataskaita import Report, git_head
import graveris as graveris_mod
from graveris import Graveris, versija
from pultas import Pultas

T1 = Path(__file__).resolve().parents[2]
DESKTOP = {'width': 1300, 'height': 1000}
PHONE = {'width': 412, 'height': 915}
LEVELS = ('stendas', 'gyvas', 'telefonas')
PAGES = 'https://slibbinas.github.io/TinyLaser/'
# what the page may send to a real engraver: questions only
LEIDZIAMA = ['?', '$I', '$Tilt/Show', '$LG', '$ST', '$A', '$E', '$/tilt', '$TE', '$Report/Interval=300']
UZRAKTAS = """(()=>{const ok=new Set(%s),send=WebSocket.prototype.send;window.__sulaikyta=[];
  WebSocket.prototype.send=function(c){const t=String(c).replace(/\\n$/,'');
    if(ok.has(t))return send.call(this,c);window.__sulaikyta.push(t)}})();""" % json.dumps(LEIDZIAMA)
# a page of a browser without a window is never hidden; the cases of the connection need that
SLEPIMAS = "Object.defineProperty(document,'hidden',{get:()=>window.__hidden||false,configurable:true})"


def pytest_addoption(parser):
    parser.addoption('--lygis', default='stendas', choices=LEVELS)
    parser.addoption('--graveris', default='192.168.1.146', help='engraver address for gyvas / telefonas')
    parser.addoption('--cdp', default='9334', help='local port forwarded to the phone Chrome (adb forward)')
    parser.addoption('--web', default='', help='stendas: folder with another index.html and img2gcode.js')
    parser.addoption('--headed', action='store_true', help='show the browser window')


def level(config):
    return config.getoption('--lygis')


def busena(addr):
    with urllib.request.urlopen('http://%s/command?plain=%%3F' % addr, timeout=10) as r:
        return r.read().decode('utf-8', 'replace').strip()


def patikrinti_laisvas(addr):
    s = busena(addr)
    if not s.startswith(('<Idle', '<Alarm')):
        pytest.exit('the engraver is working (%s) - nothing touched' % s[:60], returncode=3)


@pytest.fixture(scope='session')
def netikras():
    return Graveris()


@pytest.fixture
def g(netikras):
    """The pretend engraver, to look at what it got and to make it misbehave."""
    return netikras


@pytest.fixture(scope='session')
def browser(request):
    with sync_playwright() as pw:
        if level(request.config) == 'telefonas':
            b = pw.chromium.connect_over_cdp('http://127.0.0.1:%s' % request.config.getoption('--cdp'))
            REPORT.meta['telefonas'] = b.version
            yield b
        else:
            b = pw.chromium.launch(channel='chrome', headless=not request.config.getoption('--headed'))
            yield b
            b.close()


class Github:
    """What the page reads from the internet on the stand: our GitHub pages, releases, the install count."""
    def __init__(self):
        v = versija()
        self.files = {'update.json': failai.manifestas(v), 'update-beta.json': failai.manifestas('9.9.9'),
                      'firmware-9.9.9.json': failai.manifestas('9.9.9'), 'firmware-9.9.9.bin': failai.FW,
                      'versions.txt': '9.9.9\n%s\n0.1.0\n' % v}
        self.offline = False

    def route(self, r):
        u = r.request.url.split('?')[0]
        head = {'Access-Control-Allow-Origin': '*'}
        if self.offline:
            return r.abort()
        if u.startswith(PAGES) and u[len(PAGES):] in self.files:
            b = self.files[u[len(PAGES):]]
            return r.fulfill(body=b if isinstance(b, (bytes, str)) else json.dumps(b), headers=head)
        if u.startswith('https://api.github.com/'):
            return r.fulfill(json=[dict(tag_name='v9.9.9', published_at='2027-01-02T00:00:00Z', html_url='https://example.invalid/9', prerelease=True)], headers=head)
        if 'workers.dev/stats' in u:
            return r.fulfill(json=dict(lasers=7, lasers_by_version={'0.1.15': 5, '0.1.13': 2}), headers=head)
        return r.fulfill(status=404, body='', headers=head)


def _url(request, netikras=None):
    return 'http://127.0.0.1:%d/' % netikras.port if netikras else 'http://%s/' % request.config.getoption('--graveris')


def _page(ctx, p_args, request, gh):
    page = ctx.new_page()
    p = Pultas(page, **p_args)
    p.github = gh
    return p


def _window(browser, request, mobile):
    lv = level(request.config)
    paruostas = request.node.get_closest_marker('neparuostas') is None
    gh = Github()
    if lv == 'stendas':
        net = request.getfixturevalue('netikras')
        net.pradeti(failai.kortele(), paruostas)
        url = _url(request, net)
    else:
        patikrinti_laisvas(request.config.getoption('--graveris'))
        url = _url(request)
    if lv == 'telefonas':
        tabs = [pg for c in browser.contexts for pg in c.pages if pg.url.startswith(url)]
        if not tabs:
            pytest.exit('no TinyLaser tab open in the phone Chrome (run.ps1 -Lygis telefonas opens one)', returncode=2)
        ctx, page = None, tabs[0]
        page.bring_to_front()
        p = Pultas(page, mobile=True, remote=True)
    else:
        ctx = browser.new_context(viewport=PHONE if mobile else DESKTOP, is_mobile=mobile, has_touch=mobile,
                                  device_scale_factor=2 if mobile else 1, accept_downloads=True)
        p = None
    if lv == 'stendas':
        ctx.add_init_script(SLEPIMAS)
        ctx.route('https://**/*', gh.route)
    else:
        tgt = ctx or page
        tgt.add_init_script(UZRAKTAS)
        rasymai = []
        tgt.route(url + '**', lambda r: r.continue_() if r.request.method in ('GET', 'HEAD') else (rasymai.append(r.request.method + ' ' + r.request.url), r.abort()))
    p = p or _page(ctx, dict(mobile=mobile), request, gh)
    p.url = url
    if lv == 'stendas':
        def kitas():
            """One more tab of the same browser."""
            q = _page(ctx, dict(mobile=mobile), request, gh)
            q.url, q.errors = url, p.errors
            q.page.goto(url)
            return q
        p.kitas = kitas
    p.page.goto(url)
    p.ready()
    yield p
    try:
        p.shot('Pabaiga')
    except Exception:
        pass
    if lv != 'stendas':
        bad = rasymai + p.js('window.__sulaikyta||[]')
        if bad:
            p.errors.append('the page tried to write to the real engraver (stopped): %s' % bad)
    c = REPORT.case(request.node)
    c['shots'], c['errors'] = p.shots, p.errors
    if ctx:
        ctx.close()
    else:
        p.detach()
        p.page.unroute_all()
    assert not p.errors, 'browser errors: %s' % p.errors


@pytest.fixture
def pultas(browser, request):
    """Computer window, the engraver homed and idle (marker neparuostas: just powered on, Alarm)."""
    yield from _window(browser, request, False)


@pytest.fixture
def telefonas(browser, request):
    """Phone: a 412 x 915 touch window, or the real phone on level telefonas."""
    yield from _window(browser, request, True)


@pytest.fixture(scope='session')
def png(tmp_path_factory):
    return failai.paveikslas(tmp_path_factory.mktemp('f') / 'Bandymo nuotrauka.png')


@pytest.fixture(scope='session')
def svg(tmp_path_factory):
    return failai.svg(tmp_path_factory.mktemp('f') / 'formos.svg')


# ---------- which cases run where ----------
def pytest_collection_modifyitems(config, items):
    lv = level(config)
    for it in items:
        if lv != 'stendas' and ('g' in it.fixturenames or it.get_closest_marker('stendas') or it.get_closest_marker('neparuostas')):
            it.add_marker(pytest.mark.skip(reason='tik stende: rašo į graverį arba jam reikia netikro graverio'))
        elif lv == 'telefonas' and 'telefonas' not in it.fixturenames:
            it.add_marker(pytest.mark.skip(reason='kompiuterio lango atvejis'))


# ---------- report ----------
REPORT = None


def pytest_configure(config):
    global REPORT
    config.addinivalue_line('markers', 'stendas: runs only on the stand')
    config.addinivalue_line('markers', 'neparuostas: the engraver was just powered on (Alarm, not homed)')
    REPORT = Report(level(config))
    if config.getoption('--web'):
        graveris_mod.WEB_DIR[0] = Path(config.getoption('--web'))
        REPORT.meta['puslapis iš'] = config.getoption('--web')
    if level(config) == 'stendas':
        REPORT.meta['puslapis'] = versija() + ' · ' + git_head(T1.parent)
    else:
        REPORT.meta['graveris'] = config.getoption('--graveris')
    if config.option.keyword:
        REPORT.meta['tik atvejai'] = config.option.keyword


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    rep = (yield).get_result()
    REPORT.add(item, rep)


def pytest_sessionfinish(session):
    if REPORT and REPORT.cases:
        out = REPORT.write()
        session.config.pluginmanager.get_plugin('terminalreporter').write_line('Ataskaita: %s' % out)
