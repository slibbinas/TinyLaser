"""Control: homing, moves, Laser aim with Frame and Test fire, alarms. What counts is what the engraver got."""
import json

import pytest

neparuostas = pytest.mark.neparuostas
JOG = ".jog button[data-j='%s']"


def arti(a, b, d=0.06):
    return abs(a - b) <= d


def atverti_judesius(p):
    if not p.js("document.querySelector('#cMove').open"):
        p.click('#cMove > summary')
        p.wait(400)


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
    """Nepadarius Home, žingsnio rodyklė pirma atrakina graverį ($X) ir pajuda 1 mm."""
    p = pultas
    atverti_judesius(p)
    p.click(JOG % 'X1')
    p.until("S.state==='Idle'")
    assert g.gauta('$X') and g.gauta('$J') == ['$J=G91 G21 X1 F1000']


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
    p.click('#swLaser')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.wait(1500)
    p.click('#bFire')
    p.until('!firing&&!armed')
    p.wait(500)
    assert g.state == 'Idle' and not g.on and g.gauta('$H') == []
    assert g.degimai and {d[4] for d in g.degimai} == {10}
    assert g.x == 0 and max(abs(d[2]) for d in g.degimai) <= 0.26


@pytest.mark.parametrize('zingsnis,laukta', [('0.1', 0.1), ('1', 1), ('10', 10)])
def test_zingsniai(pultas, g, zingsnis, laukta):
    """Rodyklė X+ pajudina lygiai pasirinktą žingsnį."""
    p = pultas
    atverti_judesius(p)
    p.click("#steps button[data-s='%s']" % zingsnis)
    p.click(JOG % 'X1')
    p.wait(1200)
    assert arti(g.x, laukta, 0.001) and g.y == 0


def test_krastas_ir_centras(pultas, g):
    """„Edge“ nuveda į lauko kraštą (55 mm), ⌖ - į vidurį (27,5 / 27,5)."""
    p = pultas
    atverti_judesius(p)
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


def test_laser_aim_uzraktas(pultas, g):
    """Kol Laser aim išjungtas, Frame ir Test fire nespaudžiami; po vieno Frame jis išsijungia pats."""
    p = pultas
    assert not p.enabled('#bFrame') and not p.enabled('#bFire')
    p.click('#swLaser')
    assert p.enabled('#bFrame') and p.enabled('#bFire')
    p.click('#bFrame')
    p.until('!framing&&!armed', timeout=30000)
    assert not p.enabled('#bFrame')


def test_frame_apeina_darba(pultas, g):
    """Frame apeina tikslų darbo kraštą 1 % galia ir pabaigoje išjungia lazerį."""
    p = pultas
    p.choose('kvadratas.nc')
    g.komandos.clear()
    p.click('#swLaser')
    p.click('#bFrame')
    p.until('!framing', timeout=30000)
    k = [c for c in g.komandos if c[0] in 'GM']
    assert k == ['G90 G21', 'G0 X10 Y20 F3000', 'M3 S10', 'G1 X20 Y20 F1500', 'G1 Y30', 'G1 X10', 'G1 Y20', 'M5']
    assert {d[4] for d in g.degimai} == {10}, 'Frame galia turi būti 1 %'
    p.wait(300)
    assert not g.on


def test_frame_nutrauktas_stop(pultas, g):
    """Stop per Frame: graveris iškart gauna Ctrl-X, lazeris išjungtas."""
    p = pultas
    p.click('#swLaser')
    p.click('#bFrame')
    p.until('S.fs[1]>0')
    p.click('#bStop')
    p.question('Stop the job?')
    p.yes()
    p.wait(500)
    assert '\x18' in g.realtime and not g.on
    # po Stop niekas nelieka užrakinta: Clear alarm ir Home veikia iš karto (2026-12-12 graveryje buvo užstrigę 30 s)
    p.until("S.state.startsWith('Alarm')&&!framing", timeout=3000)
    assert p.enabled('#bHome')
    g.komandos.clear()
    p.click('#bHome')
    p.toast('Homed')
    assert g.gauta('$H') == ['$H'] and not g.gauta('M5') and g.state == 'Idle'


def test_home_nutrauktas_stop(pultas, g):
    """Stop per Home: Home vėl spaudžiamas iš karto."""
    p = pultas
    p.click('#bHome')
    p.until("S.state.startsWith('Home')")
    p.click('#bStop')
    p.yes()
    p.until("S.state.startsWith('Alarm')&&!homing", timeout=3000)
    p.click('#bHome')
    p.toast('Homed')
    assert g.state == 'Idle'


def test_frame_ilgesnis_nei_30s(pultas, g):
    """Frame, kuris trunka ilgiau nei 30 s (daug ratų), nenutraukiamas: lazeris išjungiamas tik apėjus."""
    p = pultas
    sena, g.greitis = g.greitis, 0.24
    try:
        p.click('#swLaser')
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
    p.click('#swLaser')
    p.click('#bFrame')
    p.until('!framing&&!homing&&S.state==="Idle"', timeout=40000)
    k = [c for c in g.komandos if c[0] in 'GM' or c == '$H']
    assert k[0] == '$H' and k.index('$H') < k.index('M3 S10') and k[-1] == 'M5'


def test_test_fire(pultas, g):
    """Test fire degina 1 % galia vietoje, antras paspaudimas išjungia."""
    p = pultas
    p.click('#swLaser')
    p.click('#bFire')
    p.until('firing')
    p.until('S.fs[1]>0')
    assert 'Stop fire' in p.text('#bFire')
    p.click('#bFire')
    p.until('!firing&&!armed')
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
    p.click('#swLaser')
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
    assert p.text('#sState') == 'Test fire'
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
    p.click('#swLaser')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    a, b = p.mm('#jCv', 1, 1), p.mm('#jCv', x, y)
    p.drag(a[0], a[1], b[0] - a[0], b[1] - a[1])
    p.until('!handGoing&&S.x>%f' % (x - 1), timeout=20000)


def test_rodykles_per_test_fire(pultas, g):
    """Per Test fire galvą galima pastumti „Move head“ rodyklėmis su įjungtu spinduliu; greiti paspaudimai susideda."""
    p = pultas
    i_taska(p, 20, 20)
    atverti_judesius(p)
    x, y = p.js('[S.x,S.y]')
    p.click("#steps button[data-s='1']")
    for _ in range(3):
        p.click(JOG % 'X1')
    p.click("#steps button[data-s='0.1']")
    p.click(JOG % 'Y-1')
    p.until('!handGoing&&S.x>%f' % (x + 2.5))
    assert p.js('!!firing') and g.on
    assert abs(g.x - x - 3) <= 0.3 and abs(g.y - y + 0.1) <= 0.02
    assert p.enabled('#bStop')                  # Move head folds Before start away, so Stop stops it
    p.js("document.querySelector('#cPrep').open=true")
    p.until("document.querySelector('#bStop').disabled&&!document.querySelector('#bFire').disabled")    # one button: Stop fire
    p.js("document.querySelector('#cPrep').open=false")
    p.until("!document.querySelector('#bStop').disabled")
    p.click('#bStop')
    p.until('!firing')
    p.wait(500)
    assert not g.on and {d[4] for d in g.degimai} == {10}


@neparuostas
def test_rodykles_be_home(pultas, g):
    """Test fire be Home: galvos vieta nežinoma, rodyklės ir kalibravimas tuo metu užrakinti."""
    p = pultas
    p.click('#swLaser')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    p.wait(600)
    assert not p.enabled(JOG % 'X1')
    assert not p.enabled('#bCal')
    p.click('#bFire')
    p.until('!firing')


def test_padeklo_kalibravimas(pultas, g):
    """„Beam is in the hole“: piešinys pasislenka taip, kad artimiausia skylutė būtų ten, kur spindulys; lieka graveryje; Reset grąžina."""
    p = pultas
    atverti_judesius(p)
    assert not p.enabled('#bCal') and not p.visible('#bCal0')
    # the help is not cut off by the card it opens in
    assert p.js("getComputedStyle(document.querySelector('#cMove'),'::details-content').overflowY") == 'visible'
    p.js("document.querySelector('#cPrep').open=true")
    p.wait(400)
    i_taska(p, 33, 27)                          # our place: the hole 30 / 30 is at 31.8 / 25.6
    atverti_judesius(p)
    p.click('#bCal')
    p.question('hole 30 / 30')
    p.no()
    assert p.js('!!firing&&!UI.tray'), 'atsisakius niekas nesikeičia'
    p.click('#bCal')
    p.question('hole 30 / 30')
    p.yes()
    p.until('!firing&&UI.tray')
    p.wait(500)
    assert not g.on
    t = json.loads(g.flash['tinylaser-ui.json'])['tray']
    assert abs(t['x'] + 3) < 0.4 and abs(t['y'] - 3) < 0.4
    p.page.reload()
    p.ready()
    assert p.js('[tray().x,tray().y]') == [t['x'], t['y']]
    atverti_judesius(p)
    p.click('#bCal0')
    p.until('!UI.tray')
    p.wait(500)
    assert 'tray' not in json.loads(g.flash['tinylaser-ui.json']) and not p.visible('#bCal0')


def test_stop_per_test_fire(pultas, g):
    """Stop degant Test fire: lazeris išjungiamas, galva nebejuda, Home iškart spaudžiamas ir po jo brūkšniai netęsiami."""
    p = pultas
    p.click('#swLaser')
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
    p.click('#swLaser')
    p.click('#bFire')
    p.until('S.fs[1]>0')
    x, y = p.mm('#jCv', 1, 1)
    p.drag(x, y, 150, -150)
    p.until('!handGoing&&S.x>5', timeout=20000)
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
