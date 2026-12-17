"""Control: homing, moves, the modes Move / Beam / Calibrate, Frame, alarms. What counts is what the engraver got."""
import json

import pytest

neparuostas = pytest.mark.neparuostas
JOG = ".jog button[data-j='%s']"


def arti(a, b, d=0.06):
    return abs(a - b) <= d


def rezimas(p, m):
    p.click("#modes button[data-m='%s']" % m)


@neparuostas
def test_juosta_home(pultas, g):
    """Ką tik įjungus geltona juosta siūlo „Home now“; paspaudus galva grįžta į 0 / 0 ir juosta dingsta."""
    p = pultas
    assert 'Home now' in p.text('#bnr')
    p.click('#bnr')
    p.toast('Homed')
    p.until("S.state==='Idle'")
    assert not p.visible('#bnr')
    assert g.gauta('$H') == ['$H']


@neparuostas
def test_judesys_neparuostas(pultas, g):
    """Nepadarius Home niekas nejuda aklai: rodyklės ir centras neaktyvūs, būsena „Not homed“, graveris nieko negauna."""
    p = pultas
    assert not p.enabled(JOG % 'X1') and not p.enabled('#bCenter')
    p.js("document.querySelector(\"%s\").click()" % (JOG % 'X1'))
    p.wait(600)
    assert g.gauta('$X') == [] and g.gauta('$J') == []
    assert 'Home first' in p.text('#mSay')
    assert 'Home first' in p.text('#bHome') and p.visible('#bHome')


@neparuostas
def test_atrakintas_be_home_darbo_nevykdo(pultas, g):
    """Atrakinus ($X) be Home, failas nepaleidžiamas iš niekur: graveris sustoja su Alarm 14, neišdeginęs nieko."""
    p = pultas
    p.js("send('$X').then(()=>send('$SD/Run=/kvadratas.nc'))&&0")
    p.until("S.state.startsWith('Alarm')&&S.lastAlarm===14&&!S.sd")
    assert g.degimai == [] and (g.x, g.y) == (0, 0) and not g.on


@neparuostas
def test_atrakino_kitas_puslapis(pultas, g):
    """Graverį atrakino kita programa ar telefonas: šis puslapis tai sužino ir prieš darbą pasiūlo Home."""
    p = pultas
    p.js("send('$X').then(()=>localStorage.removeItem('tlNoHome'))&&0")
    p.until("S.state==='Idle'&&needHome()", timeout=8000)
    p.choose('kvadratas.nc')
    assert 'Home' in p.text('#bRun')
    p.click('#bHome')
    p.toast('Homed')
    p.wait(3500)
    assert not p.js('needHome()')


@neparuostas
def test_test_fire_be_home(pultas, g):
    """Test fire veikia ir be Home: dega vietoje 1 % galia, po jo lazeris išjungtas."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.wait(1500)
    p.click('#bFire')
    p.until('!firing')
    p.wait(500)
    assert g.state == 'Idle' and not g.on and g.gauta('$H') == []
    assert g.degimai and {d[4] for d in g.degimai} == {10}
    assert g.x == 0 and max(abs(d[2]) for d in g.degimai) <= 0.26


@pytest.mark.parametrize('zingsnis,laukta', [('0.1', 0.1), ('1', 1), ('10', 10)])
def test_zingsniai(pultas, g, zingsnis, laukta):
    """Rodyklė X+ pajudina lygiai pasirinktą žingsnį."""
    p = pultas
    p.click("#steps button[data-s='%s']" % zingsnis)
    p.click(JOG % 'X1')
    p.wait(1200)
    assert arti(g.x, laukta, 0.001) and g.y == 0


def test_krastas_ir_centras(pultas, g):
    """„Edge“ nuveda į lauko kraštą (55 mm), ⌖ - į vidurį (27,5 / 27,5)."""
    p = pultas
    p.click("#steps button[data-s='edge']")
    p.click(JOG % 'Y1')
    p.until("S.state==='Idle'&&S.y>54.9", timeout=20000)
    p.click('#bCenter')
    p.until("S.state==='Idle'&&Math.abs(S.x-27.5)<.01&&Math.abs(S.y-27.5)<.01", timeout=20000)


def test_galva_tempiant(pultas, g):
    """Patempus galvos žymeklį, galva nuvažiuoja ten, kur paleista, be lazerio."""
    p = pultas
    x, y = p.mm('#jCv', 1, 1)
    tx, ty = p.mm('#jCv', 30, 20)
    p.drag(x, y, tx - x, ty - y)
    p.until("S.state==='Idle'&&!handGoing&&S.x>5", timeout=20000)
    assert arti(g.x, 30, 1) and arti(g.y, 20, 1)
    assert not g.gauta('M3') and g.degimai == []


def test_beam_rezimas(pultas, g):
    """Move režime rodyklės, Beam on, Frame ir Home; kol šviečia, kitas režimas ir Job užrakinti (vienu metu vienas
    veiksmas, V 2026-12-15); Beam off - viskas vėl atsirakina."""
    p = pultas
    assert p.enabled('#bFrame') and p.enabled('#bFire') and p.enabled('#bHome')
    assert p.js("document.querySelectorAll('#modes button').length") == 2
    rezimas(p, 'move')
    assert not p.js("document.querySelector('#cJob').open"), 'dirbant su galvute darbo blokas susiskleidžia'
    p.click('#bFire')
    p.until('S.fs[1]>0')
    assert p.js("document.querySelector('#bFire').classList.contains('lit')&&document.querySelector('#cMode').classList.contains('lit')")
    assert not p.enabled('#bHome'), 'kol šviečia, Home neveikia'
    assert not p.enabled("#modes button[data-m='cal']") and p.js("$('#cJob').inert"), 'kol šviečia, kitas režimas ir Job užrakinti'
    assert p.js("$('#cJob .stN').matches('details.locked .stN')"), 'užrakintos dalies numeris pilkas'
    p.click('#bFire')
    p.until('!firing')
    p.wait(500)
    assert not g.on and 'M5' in g.komandos
    assert p.enabled("#modes button[data-m='cal']") and not p.js("$('#cJob').inert")
    rezimas(p, 'cal')
    p.choose('kvadratas.nc')
    assert p.js("document.querySelector('#cJob').open"), 'pasirinkus failą darbo blokas vėl atsiveria'


def test_frame_apeina_darba(pultas, g):
    """Frame apeina tikslų darbo kraštą 1 % galia ir pabaigoje išjungia lazerį."""
    p = pultas
    p.choose('kvadratas.nc')
    g.komandos.clear()
    rezimas(p, 'move')
    p.click('#bFrame')
    p.until('!framing', timeout=30000)
    k = [c for c in g.komandos if c[0] in 'GM']
    assert k == ['G90 G21', 'G0 X10 Y20 F3000', 'M3 S10', 'G1 X20 Y20 F1500', 'G1 Y30', 'G1 X10', 'G1 Y20', 'M5']
    assert {d[4] for d in g.degimai} == {10}, 'Frame galia turi būti 1 %'
    p.wait(300)
    assert not g.on


def test_frame_nutrauktas_stop(pultas, g):
    """Stop frame per Frame: pirma pristabdo (!), sustojus Ctrl-X - lazeris išjungtas, vieta lieka, Home nereikia
    (K2, V 2026-12-17). Job tuo metu užrakintas."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFrame')
    p.until('S.fs[1]>0')
    assert p.js("$('#cJob').inert")
    p.click('#bFrame')
    p.until("S.state==='Idle'&&!framing", timeout=3000)
    rt = ''.join(g.realtime)
    assert '!' in rt and '\x18' in rt and rt.index('!') < rt.rindex('\x18') and not g.on
    assert g.namai and not p.js('needHome()')
    # po Stop niekas nelieka užrakinta: Frame ir Home veikia iš karto (2026-12-12 graveryje buvo užstrigę 30 s)
    assert p.enabled('#bFrame') and p.enabled('#bHome') and p.js("$('#bHome').classList.contains('sec')")


def test_home_nutrauktas_stop(pultas, g):
    """Stop per Home - pats Home mygtukas (raudonas Stop); Job Stop tuo metu pilkas (S3, V 2026-12-17).
    Home vėl spaudžiamas iš karto."""
    p = pultas
    p.click('#bHome')
    p.until("S.state.startsWith('Home')")
    assert not p.enabled('#bStop')
    p.click('#bHome')
    p.until("S.state.startsWith('Alarm')&&!homing", timeout=3000)
    p.click('#bHome')
    p.toast('Homed')
    assert g.state == 'Idle'


def test_frame_ilgesnis_nei_30s(pultas, g):
    """Frame, kuris trunka ilgiau nei 30 s (daug ratų), nenutraukiamas: lazeris išjungiamas tik apėjus."""
    p = pultas
    sena, g.greitis = g.greitis, 0.24
    try:
        rezimas(p, 'move')
        p.click('#bFrame')
        p.until('framing')
        p.wait(32000)
        assert p.js('framing') and g.state == 'Run'
        p.until('!framing', timeout=30000)
        assert g.gauta('M5') == ['M5'] and not g.on and g.state == 'Idle'
    finally:
        g.greitis = sena


@neparuostas
def test_frame_pirma_home(pultas, g):
    """Nepadarius Home, Frame pirma grįžta į namus, tik tada įjungia lazerį."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFrame')
    p.until('!framing&&!homing&&S.state==="Idle"', timeout=40000)
    k = [c for c in g.komandos if c[0] in 'GM' or c == '$H']
    assert k[0] == '$H' and k.index('$H') < k.index('M3 S10') and k[-1] == 'M5'


def test_test_fire(pultas, g):
    """Test fire degina 1 % galia vietoje, antras paspaudimas išjungia."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('firing')
    p.until('S.fs[1]>0')
    assert 'Beam off' in p.text('#bFire')
    p.click('#bFire')
    p.until('!firing')
    p.wait(1500)
    assert not g.on and g.komandos[-1] != 'M3 S10'
    assert 'M5' in g.komandos
    assert {d[4] for d in g.degimai} == {10}
    assert max(abs(d[2]) for d in g.degimai) <= 0.26, 'galva nuvažiavo tolyn'


def test_test_fire_nemirga(pultas, g):
    """Per Test fire puslapis nemirga: būsena, mygtukų vieta ir užraktai nesikeičia, nors graveris vis persijungia Idle / Jog."""
    p = pultas
    p.start('kvadratas.nc')                     # the last job is known: the line with its count stands above the buttons
    p.until('S.sd', timeout=20000)
    p.until("!S.sd&&S.state==='Idle'", timeout=40000)
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.js("""window.matyta={b:new Set(),v:new Set()};window.seka=setInterval(()=>{const q=s=>document.querySelector(s);
        matyta.b.add(S.state);
        matyta.v.add([q('#sState').textContent,q('#bStop').getBoundingClientRect().top,
            ...['#bRun','#bStop','#bHome','#bFrame','#bUpload','#imSave','#bRep1','#bFw'].map(s=>q(s).disabled),
            q('#bRun').textContent,q('#bRun').className,q('#bHome').className].join('|'))},10)&&0""")
    p.wait(3000)
    assert set(p.js("clearInterval(seka),[...matyta.b]")) == {'Idle', 'Jog'}
    v = p.js("[...matyta.v]")
    assert len(v) == 1, v
    assert p.text('#sState') == 'Beam on'
    # the end: Start and Home come back once, when the laser is off, not for a moment between the last strokes
    p.js("""window.eiga=[];window.seka=setInterval(()=>{const v=['#bRun','#bStop','#bHome'].map(s=>document.querySelector(s).disabled).join();
        if(eiga[eiga.length-1]!==v)eiga.push(v)},5)&&0""")
    p.click('#bFire')
    p.until('!firing')
    p.wait(800)
    assert p.js("clearInterval(seka),eiga") == ['true,true,true', 'false,true,false']
    assert not g.on


def i_taska(p, x, y):
    """Home, Laser aim, Test fire, and the head marker dragged to a place on the field."""
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    a, b = p.mm('#jCv', 1, 1), p.mm('#jCv', x, y)
    p.drag(a[0], a[1], b[0] - a[0], b[1] - a[1])
    p.until('!handGoing&&S.x>%f' % (x - 1), timeout=20000)


def test_rodykles_per_test_fire(pultas, g):
    """Per Test fire galvą galima pastumti „Move head“ rodyklėmis su įjungtu spinduliu; greiti paspaudimai susideda."""
    p = pultas
    i_taska(p, 20, 20)
    x, y = p.js('[S.x,S.y]')
    p.click("#steps button[data-s='1']")
    for _ in range(3):
        p.click(JOG % 'X1')
    p.click("#steps button[data-s='0.1']")
    p.click(JOG % 'Y-1')
    p.until('!handGoing&&S.x>%f' % (x + 2.5))
    assert p.js('!!firing') and g.on
    assert abs(g.x - x - 3) <= 0.3 and abs(g.y - y + 0.1) <= 0.02
    assert p.js('Date.now()-fireT<3000'), 'judesys 60 s skaičiuoja iš naujo'
    assert not p.enabled('#bStop') and p.enabled('#bFire')   # one stop button: Beam off
    p.click('#bFire')
    p.until('!firing')
    p.wait(500)
    assert not g.on and {d[4] for d in g.degimai} == {10}


@neparuostas
def test_rodykles_be_home(pultas, g):
    """Beam on be Home: galvos vieta nežinoma, rodyklės užrakintos, užrašas sako kodėl."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.wait(600)
    assert not p.enabled(JOG % 'X1') and 'Home first' in p.text('#mSay')
    p.click('#bFire')
    p.until('!firing')


def test_padeklo_kalibravimas(pultas, g):
    """Calibrate: skylutę pasirenki paveiksle, galva ten nuvažiuoja, spindulio pati nejungia - jį įjungi „Beam on“; rodyklėmis įvedus į tikrą skylutę
    „Save“ perstumia piešinį; lieka graveryje; Reset grąžina. Kitą skylutę renkiesi tiesiog paspaudęs. Padėklas rodomas tik šiame režime."""
    p = pultas
    rezimas(p, 'cal')
    assert p.js('trayOn()')
    assert 'Tap a hole' in p.text('#calS') and not p.visible('#bCal0')
    x, y = p.mm('#jCv', 30, 30)
    p.page.mouse.click(x, y)
    p.until("CAL.h&&CAL.h[0]===30&&CAL.h[1]===30&&S.state==='Idle'&&S.x>29.5", timeout=20000)
    p.wait(800)
    assert arti(g.x, 30, .3) and arti(g.y, 30, .01)
    assert not g.on and not p.js('!!firing'), 'pasirinkus skylutę spindulys pats neįsijungia'
    assert 'Press Beam on' in p.text('#mSay') and p.enabled('#bFire')
    p.click('#bFire')
    p.until('!!firing&&S.fs[1]>0')
    y2 = p.mm('#jCv', 20, 20)                  # another hole: just tap it, the beam goes out
    p.page.mouse.click(*y2)
    p.until("CAL.h&&CAL.h[0]===20&&!firing&&S.state==='Idle'&&S.x<20.5", timeout=20000)
    assert p.js('!UI.tray') and not p.visible('#bCalX')
    p.page.mouse.click(x, y)
    p.until("CAL.h&&CAL.h[0]===30&&S.state==='Idle'&&S.x>29.5", timeout=20000)
    p.click('#bFire')
    p.until('!!firing&&S.fs[1]>0')
    p.click("#steps button[data-s='1']")       # our place: the beam is in the hole 30 / 30 at 33 / 27
    for j in ('X1', 'X1', 'X1', 'Y-1', 'Y-1', 'Y-1'):
        p.click(JOG % j)
    p.until('!handGoing&&S.x>32.5&&S.y<27.5', timeout=20000)
    assert 'beam is in hole 30 / 30' in p.text('#calS')
    p.click('#bCal')
    assert 'Save hole 30 / 30' in p.text('#askT')
    p.click('#askYes')
    p.until('!firing&&UI.tray')
    p.wait(500)
    assert not g.on
    t = json.loads(g.flash['tinylaser-ui.json'])['tray']
    assert abs(t['x'] + 3) < 0.4 and abs(t['y'] - 3) < 0.4
    p.page.reload()
    p.ready()
    assert p.js('[tray().x,tray().y]') == [t['x'], t['y']]
    rezimas(p, 'cal')
    p.click('#bCal0')
    p.until('!UI.tray')
    p.wait(500)
    assert 'tray' not in json.loads(g.flash['tinylaser-ui.json']) and not p.visible('#bCal0')
    rezimas(p, 'move')
    assert not p.js('trayOn()')


def test_kitas_skirtukas_isjungia(pultas, g):
    """Išėjus iš Control į kitą skirtuką spindulys užgęsta, režimas grįžta į Move, padėklas pasislepia."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.tab('img')
    p.until('!firing')
    p.wait(500)
    assert not g.on and p.js("MODE") == 'move'
    p.tab('ctl')
    rezimas(p, 'cal')
    assert p.js('trayOn()')
    p.tab('img')
    assert not p.js('trayOn()') and p.js("MODE") == 'move'


def test_stop_per_test_fire(pultas, g):
    """Stop degant Test fire: lazeris išjungiamas, galva nebejuda, Home iškart spaudžiamas ir po jo brūkšniai netęsiami."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.js("resetNow()&&0")
    p.until('!firing')
    p.wait(500)
    assert not g.on
    p.click('#bHome')
    p.toast('Homed')
    g.komandos.clear()
    p.wait(1500)
    assert g.gauta('$J') == [] and not g.on


def test_test_fire_tempiant(pultas, g):
    """Degant Test fire galvą galima patempti su įjungtu lazeriu (rankinis rėminimas)."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    x, y = p.mm('#jCv', 1, 1)
    p.drag(x, y, 150, -150)
    p.until('S.x>5', timeout=20000)
    # nuvažiavus tikslo žiedas dingsta per kelias sekundes, nors galvutė šviečiant juda po 0,25 mm (V 2026-12-16:
    # antras violetinis apskritimas šalia galvutės laikėsi iki 30 s)
    p.until('!handGoing&&!handTgt', timeout=5000)
    assert p.js('!!firing')
    p.click('#bFire')
    p.until('!firing')
    p.wait(1500)
    assert not g.on


@pytest.mark.parametrize('nr,tekstas', [(13, 'tilted'), (1, 'limit switch')])
def test_kritinis_aliarmas(pultas, g, nr, tekstas):
    """Pakrypus ar atsitrenkus į ribą, juosta pasako kodėl; vienas Home paspaudimas atstato ir grįžta į namus."""
    p = pultas
    g.sukelti(nr)
    p.until("S.state.startsWith('Alarm')")
    assert tekstas in p.text('#bnr')
    p.shot('Aliarmas')
    g.komandos.clear()
    p.click('#bHome')
    p.toast('Homed')
    assert '\x18' in g.realtime and g.gauta('$H') == ['$H']
    assert g.state == 'Idle'


def test_aliarmas_stabdo_darba(pultas, g):
    """Pakrypus darbo viduryje: darbas istorijoje pažymimas „stopped“, o ne „finished“."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>5', timeout=20000)
    g.sukelti(13)
    p.until("S.state.startsWith('Alarm')&&!S.jobStart")
    assert p.js("history()[0].r") == 'stopped'
    assert not g.on


@neparuostas
def test_auto_home_isjungtas(pultas, g):
    """Išjungus „Auto home“, Start be Home nepaleidžia, o paprašo paspausti Home."""
    p = pultas
    p.tab('set')
    p.click('#swAuto')
    p.wait(400)
    p.choose('kvadratas.nc')
    p.click('#bRun')
    p.toast('press Home first')
    p.wait(500)
    assert g.darbai == [] and g.gauta('$H') == []


def test_uzraktai_darbo_metu(pultas, g):
    """Vienu metu vienas veiksmas: kol vyksta darbas, Head and beam suskleistas ir užrakintas, Settings, TF kortelės
    sąrašas ir Image Save laukia, prie kiekvieno parašyta kodėl; sustabdžius viskas atsirakina."""
    p = pultas
    p.start('ilgas.nc')
    p.until("S.state==='Run'", timeout=20000)
    p.wait(800)
    assert p.js("$('#cMode').inert&&!$('#cMode').open&&$('#cJob').open")
    assert 'running' not in p.text('#svMode'), 'prie užrakintos dalies teksto nėra'
    assert not p.enabled("#modes button[data-m='cal']") and not p.enabled('#bEdit')
    p.click('#cJob > summary')
    p.wait(300)
    assert p.js("$('#cJob').open"), 'Job darbo metu nesuskleidžiamas'
    assert p.js("[...document.querySelectorAll('#p-set .card')].every(c=>c.inert)")
    assert 'Settings are locked while a job runs' in p.js("$('#setLock').textContent")
    assert p.js("[...document.querySelectorAll('#p-files .card')].every(c=>c.inert)") and 'Recent jobs' in p.js("$('#filesLock').textContent")
    assert p.js("$('#p-img .imSet').inert&&$('#p-img .imPv').inert") and 'Image is locked' in p.js("$('#imgLock').textContent")
    p.click('#bStop')
    p.question('Stop the job?')
    p.yes()
    p.until("!S.sd&&!$('#cMode').inert", timeout=10000)
    assert not p.js("[...document.querySelectorAll('#p-set .card')].some(c=>c.inert)")
    assert p.js("$('#setLock').textContent+$('#filesLock').textContent+$('#imgLock').textContent") == ''
    assert not p.js("$('#fList').closest('.card').inert||$('#p-img .imSet').inert||$('#cJob').classList.contains('pinned')")


def test_move_isdestymas_antrastes(pultas):
    """Move: rodyklės ir žingsnio mygtukai 50 px; kompiuteryje žingsniai 2 x 2 - 0.1 ir 1 lygiai su X- / X+, 10 ir Edge
    lygiai su Y-. Akordeono antraštės nesilaužo į dvi eilutes (V 2026-12-16)."""
    p = pultas
    rezimas(p, 'move')
    box = lambda s: p.page.locator(s).bounding_box()
    assert abs(box("#cMode .jog button[data-j='X1']")['height'] - 50) < 1
    s01, s1, s10, se = (box('#steps button[data-s="%s"]' % s) for s in ('0.1', '1', '10', 'edge'))
    xm, ym = box("#cMode .jog button[data-j='X-1']"), box("#cMode .jog button[data-j='Y-1']")
    assert abs(s01['y'] - xm['y']) < 2 and abs(s1['y'] - xm['y']) < 2, (s01, xm)
    assert abs(s10['y'] - ym['y']) < 2 and abs(se['y'] - ym['y']) < 2, (s10, ym)
    assert abs(s01['height'] - 50) < 1
    for d in ('#cMode', '#cJob'):
        h = box(d + ' > summary')['height']
        assert h < 34, (d, h)


def test_po_pakrypimo_home_first_iskart(pultas, g):
    """Pakrypus Home mygtukas iš karto oranžinis „Home first“ ir aktyvus; „Home“ metu jis pats yra „Stop“, Job
    neatsidaro (V 2026-12-16: atrodė, kad prasidėjo darbas); Stop sustabdo Home."""
    p = pultas
    rezimas(p, 'move')
    g.sukelti(13)
    p.until("S.state.startsWith('Alarm')")
    p.wait(400)
    assert p.enabled('#bHome') and 'Home first' in p.text('#bHome')
    assert not p.js("$('#bHome').classList.contains('sec')"), 'Home first oranžinis iš karto'
    job = p.js("$('#cJob').open")
    g.greitis = 1
    p.click('#bHome')
    p.until("$('#bHome').classList.contains('stopping')")
    assert p.text('#bHome').endswith('Stop') and p.js("$('#cJob').open") == job, 'Home metu Job lieka, koks buvo'
    p.click('#bHome')
    p.until("!homing&&!$('#bHome').classList.contains('stopping')", timeout=8000)
    assert '\x18' in g.realtime


def test_kalibravimo_skyle_pulsuoja(pultas):
    """Calibrate: kol skylė nepasirinkta, ties 30 / 10 pulsuoja oranžinis žiedas; pasirinkus - dingsta."""
    p = pultas
    rezimas(p, 'cal')
    p.wait(300)
    assert p.visible('#calPulse')
    T = p.js('tray()')
    p.page.mouse.click(*p.mm('#jCv', 30 - T['x'], 10 - T['y']))
    p.until('CAL.h')
    p.wait(300)
    assert not p.visible('#calPulse')


def test_kalibravimo_skyles_zymeklis(pultas, g):
    """Calibrate: pasirinkta skylė oranžinė, kol galvutė važiuoja; galvutei atvažiavus oranžinis žymėjimas dingsta
    (lieka rodyklytė ir violetinė galvutė) (V 2026-12-16)."""
    p = pultas
    rezimas(p, 'cal')
    T = p.js('tray()')
    p.page.mouse.click(*p.mm('#jCv', 40 - T['x'], 10 - T['y']))
    p.until('CAL.h&&CAL.h[0]===40')
    assert not p.js('calThere()'), 'kol važiuoja - oranžinis tikslas'
    p.until('calThere()', timeout=15000)


def test_pakrypus_per_frame(pultas, g):
    """Pakrypus per Frame: Frame baigiasi iš karto, Home first oranžinis ir aktyvus (V 2026-12-16: mygtukai liko pilki
    ir „Stop frame“, kol praėjo 30 s laukimas atsakymo)."""
    p = pultas
    g.greitis = 1
    p.choose('kvadratas.nc')
    rezimas(p, 'move')
    p.click('#bFrame')
    p.until('S.fs[1]>0')
    g.sukelti(13)
    p.until("S.state.startsWith('Alarm')")
    p.until('!framing', timeout=3000)
    p.wait(300)
    # pranešimas nesiunčia prie mygtuko, kurio nebėra (Clear alarm išimtas 0.1.18)
    assert 'Clear alarm' not in p.text('#toast') and 'press Home' in p.text('#toast')
    assert p.enabled('#bHome') and not p.js("$('#bHome').classList.contains('sec')")
    assert 'Stop frame' not in p.text('#bFrame')


def test_kelias_i_skyle_stop(pultas, g):
    """Važiuojant į kalibravimo skylę Home tampa raudonu Stop (S2); Stop nutraukia važiavimą be aliarmo, vieta lieka,
    skylė renkama iš naujo (K2, V 2026-12-17)."""
    p = pultas
    sena, g.greitis = g.greitis, 0.3
    try:
        rezimas(p, 'cal')
        assert not p.js('needHome()')
        T = p.js('tray()')
        p.page.mouse.click(*p.mm('#jCv', 50 - T['x'], 50 - T['y']))
        p.until("S.state==='Jog'")
        assert p.js("$('#bHome').classList.contains('stopping')") and not p.enabled('#bStop')
        p.click('#bHome')
        p.until("S.state==='Idle'&&!handGoing", timeout=3000)
        assert g.namai and not p.js('needHome()') and p.js('!CAL.h') and '\x85' in ''.join(g.realtime)
    finally:
        g.greitis = sena


def test_frame_zingsniai_pilki(pultas, g):
    """Frame metu žingsnių mygtukai pilki kartu su rodyklėmis (S1, V 2026-12-17)."""
    p = pultas
    rezimas(p, 'move')
    assert p.js("[...document.querySelectorAll('#steps button')].every(b=>!b.disabled)")
    p.click('#bFrame')
    p.until('framing&&S.fs[1]>0')
    assert p.js("[...document.querySelectorAll('#steps button')].every(b=>b.disabled)")
    p.click('#bFrame')
    p.until("!framing", timeout=3000)


def test_spindulio_pranesimas_pagal_tema(pultas, g):
    """Šviečiant spindulio pranešimas tamsioje temoje tamsus, šviesioje šviesus, su violetiniu rėmeliu (V 2026-12-18)."""
    p = pultas
    rezimas(p, 'move')
    p.click('#bFire')
    p.until("document.querySelector('#cMode').classList.contains('lit')")
    fonas = {}
    for th in ('dark', 'light'):
        p.js("document.documentElement.setAttribute('data-theme','%s')" % th)
        p.wait(100)
        s = p.js("(()=>{const c=getComputedStyle(document.querySelector('#mSay'));return [c.color,c.borderTopColor]})()")
        assert s[1] == 'rgb(124, 58, 237)', s
        fonas[th] = s[0]
    assert fonas['dark'] != fonas['light']
    p.click('#bFire')


def test_frame_violetinis(pultas, g):
    """Frame šviečia 1 %: „Stop frame“ violetinis, pranešimas su violetiniu rėmeliu ir sako apie spindulį (V 2026-12-18)."""
    p = pultas
    sena, g.greitis = g.greitis, 0.05
    try:
        rezimas(p, 'move')
        p.click('#bFrame')
        p.until('framing&&S.fs[1]>0')
        assert p.js("$('#bFrame').classList.contains('lit')&&$('#cMode').classList.contains('lit')")
        assert 'beam at 1 %' in p.text('#mSay') and 'beam on' in p.text('#svMode')
        p.click('#bFrame')
        p.until('!framing', timeout=3000)
        p.wait(300)
        assert not p.js("$('#bFrame').classList.contains('lit')||$('#cMode').classList.contains('lit')")
    finally:
        g.greitis = sena
