"""The state table: in each state of the engraver every control of the page is as the table says
(busenos.json, agreed with V). BUSENOS_RASYTI=<file> writes what the page shows instead of checking it."""
import json
import os
import pathlib

import pytest

from busenos import read

neparuostas = pytest.mark.neparuostas
SPEC = pathlib.Path(__file__).with_name('busenos.json')


def rezimas(p, m):
    if not p.js("$('#cMode').open"):
        p.click('#cMode > summary')
    p.click("#modes button[data-m='%s']" % m)


def hole(p, x, y):
    T = p.js('tray()')
    p.page.mouse.click(*p.mm('#jCv', x - T['x'], y - T['y']))


def st_nezino(p, g):
    pass


def st_stovi(p, g):
    pass


def st_failas(p, g):
    p.choose('kvadratas.nc')


def st_home(p, g):
    g.namu_laikas = 8
    p.click('#bHome')
    p.until("homing||S.state.startsWith('Home')")


def st_sviecia(p, g):
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')


def st_kalibravimas(p, g):
    rezimas(p, 'cal')


def st_i_skyle(p, g):
    g.greitis = 0.3
    rezimas(p, 'cal')
    hole(p, 50, 50)
    p.until("S.state==='Jog'")


def st_kal_sviecia(p, g):
    rezimas(p, 'cal')
    hole(p, 30, 10)
    p.until('calThere()', timeout=15000)
    p.click('#bFire')
    p.until('S.fs[1]>0')


def st_frame(p, g):
    g.greitis = 1
    p.choose('kvadratas.nc')
    p.js('UI.laps=8')
    rezimas(p, 'move')
    p.click('#bFrame')
    p.until('S.fs[1]>0')


def st_darbas(p, g):
    p.start('ilgas.nc')
    p.until("S.state==='Run'", timeout=20000)


def st_pauze(p, g):
    st_darbas(p, g)
    p.click('#bRun')
    p.until("S.state.startsWith('Hold')")


def st_pakrypo(p, g):
    g.sukelti(13)
    p.until("S.state.startsWith('Alarm')")


def st_riba(p, g):
    g.sukelti(1)
    p.until("S.state.startsWith('Alarm')")


def st_be_rysio(p, g):
    g.nutraukti()
    p.wait(1500)


STATES = [
    pytest.param('nezino', st_nezino, marks=neparuostas),
    ('stovi', st_stovi), ('failas', st_failas), ('home', st_home), ('sviecia', st_sviecia),
    ('kalibravimas', st_kalibravimas), ('i_skyle', st_i_skyle), ('kal_sviecia', st_kal_sviecia),
    ('frame', st_frame), ('darbas', st_darbas), ('pauze', st_pauze), ('pakrypo', st_pakrypo), ('riba', st_riba),
    ('be_rysio', st_be_rysio),
]


@pytest.mark.parametrize('name,setup', STATES)
def test_busena(pultas, g, name, setup):
    p = pultas
    setup(p, g)
    p.wait(700)
    got = read(p)
    out = os.environ.get('BUSENOS_RASYTI')
    if out:
        f = pathlib.Path(out)
        d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
        d[name] = got
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        return
    want = json.loads(SPEC.read_text(encoding='utf-8'))['busenos'][name]
    bad = ['%s: %s, turi būti %s' % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]
    assert not bad, name + ': ' + '; '.join(bad)


def ev_pakrypo(p, g):
    g.sukelti(13)


def ev_stop(p, g):
    """The Stop of what runs: its own button (Home, Frame, Beam), else Job Stop."""
    for s in ('#bHome.stopping', '#bFrame', '#bFire'):
        if p.js("(e=>!!e&&!e.disabled&&/Stop|Beam off/.test(e.textContent))(document.querySelector(%r))" % s):
            p.click(s)
            return
    p.click('#bStop')
    p.wait(300)
    if p.js("!!document.querySelector('#ovAsk.show')"):
        p.yes()


def ev_skirtukas(p, g):
    p.tab('img')
    p.wait(500)
    p.tab('ctl')


def ev_perkrauta(p, g):
    p.page.reload()
    p.wait(2500)


ACTIONS = [('home', st_home), ('sviecia', st_sviecia), ('i_skyle', st_i_skyle), ('frame', st_frame),
           ('darbas', st_darbas)]
EVENTS = [('pakrypo', ev_pakrypo), ('stop', ev_stop), ('skirtukas', ev_skirtukas), ('perkrauta', ev_perkrauta)]


@pytest.mark.parametrize('ev,event', EVENTS)
@pytest.mark.parametrize('act,setup', ACTIONS)
def test_ivykis(pultas, g, act, setup, ev, event):
    p = pultas
    setup(p, g)
    event(p, g)
    p.wait(1500)
    got = read(p)
    got['busy'] = p.js("[homing&&'homing',framing&&'framing',firing&&'firing',S.sd&&'job',handGoing&&'moving'].filter(Boolean).join(' ')||'-'")
    got['state'] = p.js("S.state")
    name = act + '+' + ev
    out = os.environ.get('BUSENOS_RASYTI')
    if out:
        f = pathlib.Path(out)
        d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
        d[name] = got
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        return
    want = json.loads(SPEC.read_text(encoding='utf-8'))['ivykiai'][name]
    bad = ['%s: %s, turi būti %s' % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]
    assert not bad, name + ': ' + '; '.join(bad)
