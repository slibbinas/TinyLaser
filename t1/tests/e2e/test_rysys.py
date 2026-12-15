"""The connection: several tabs, a cut connection, an engraver that does not answer. These are the faults
fixed in 0.1.11-0.1.15; each one left the page with dead buttons."""

def test_du_skirtukai(pultas, g):
    """Du skirtukai, pirmas paslėptas: prisijungia vieną kartą ir nebesistumdo."""
    p = pultas
    p.hide()
    q = p.kitas()
    q.ready()
    n = g.jungtys
    q.wait(5000)
    assert g.jungtys == n, 'per 5 s dar %d prisijungimai' % (g.jungtys - n)
    assert p.js('taken&&!ws') and q.js('ws.readyState') == 1


def test_du_langai_matomi(pultas, g):
    """Du matomi langai greta: nesistumdo; spustelėtas perima ryšį, o kitas parašo, kad TinyLaser atidarytas kitur."""
    p = pultas
    q = p.kitas()
    q.ready()
    n = g.jungtys
    q.wait(5000)
    assert g.jungtys == n
    p.toast('open in another tab or window')
    p.click('.logo')
    p.until('ws&&ws.readyState===1')
    q.until('!ws&&taken')
    p.ready()
    assert p.text('#sState') == 'Idle'


def test_grizus_i_skirtuka(pultas, g):
    """Grįžus į paslėptą skirtuką, jis pats prisijungia."""
    p = pultas
    p.hide()
    q = p.kitas()
    q.ready()
    q.hide()
    p.hide(False)
    p.until('ws&&ws.readyState===1')
    p.ready()


def test_nutruko_per_home(pultas, g):
    """Ryšys nutrūksta per Home: mygtukai neužstringa, prisijungus Home vėl veikia."""
    p = pultas
    g.nutildyta = ('$H',)
    p.click('#bHome')
    p.until('homing')
    g.nutraukti()
    p.until('!homing')
    g.nutildyta = ()
    p.until("ws&&ws.readyState===1&&!document.querySelector('#bHome').disabled")
    p.ready()
    n = len(g.gauta('$H'))
    p.click('#bHome')
    p.toast('Homed')
    assert len(g.gauta('$H')) == n + 1


def test_nutruko_tempiant(pultas, g):
    """Ryšys nutrūksta tempiant galvą: Home ir Stop neužstringa."""
    p = pultas
    g.nutildyta = ('$J=',)
    x, y = p.mm('#jCv', 1, 1)
    p.drag(x, y, 120, -120)
    p.until('handGoing')
    g.nutraukti()
    p.until('!handGoing')
    g.nutildyta = ()
    p.until("ws&&ws.readyState===1&&!document.querySelector('#bHome').disabled")


def test_nutruko_per_test_fire(pultas, g):
    """Ryšys nutrūksta degant Test fire: vėl prisijungęs puslapis pirmiausia išjungia lazerį."""
    p = pultas
    p.click("#modes button[data-m='beam']")
    p.click('#bFire')
    p.wait(700)
    assert g.on, 'lazeris neįsijungė'
    g.komandos.clear()
    g.nutraukti()
    p.until('!firing')
    p.until('ws&&ws.readyState===1')
    p.wait(2500)
    assert 'M5' in g.komandos and 'G90' in g.komandos
    assert not g.on


def test_be_rysio_start_nelaukia(pultas, g):
    """Be ryšio paspaustas Start atmetamas ir vėliau pats nepasileidžia."""
    p = pultas
    p.choose('kvadratas.nc')
    g.isjungta = True
    g.nutraukti()
    p.until('!ws||ws.readyState!==1')
    p.click('#bRun')
    p.question('Start kvadratas.nc')
    p.yes()
    p.toast('not connected')
    g.isjungta = False
    p.until('ws&&ws.readyState===1', timeout=20000)
    p.wait(1500)
    assert g.darbai == [], 'darbas pasileido pats'


def test_tylintis_graveris(pultas, g):
    """Graveris neatsako 30 s: pranešama „timeout“, Home vėl galima spausti."""
    p = pultas
    g.nutildyta = ('$H',)
    p.click('#bHome')
    p.toast('timeout', timeout=35000)
    g.nutildyta = ()
    p.until("!document.querySelector('#bHome').disabled")
    p.click('#bHome')
    p.toast('Homed')


def test_perkrovus_per_darba(pultas, g):
    """Perkrovus puslapį darbo viduryje: darbas tęsiasi, praėjęs laikas nenusinulina, peržiūra rodo, kas jau išdeginta."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>15', timeout=30000)
    t0 = p.js('S.jobStart')
    p.page.reload()
    p.until('S.sd&&S.jobStart', timeout=30000)
    assert p.js('S.jobStart') == t0
    assert 'ilgas.nc' in p.text('#jName')
    p.until('jobPv&&jobPv.hi>0')
    assert g.darbai == ['ilgas.nc']


def test_nereikalingos_uzklausos(pultas, g):
    """Ramybėje puslapis graverio neapkrauna: signalo stiprumo ($ST) klausia kas 30 s, ne su kiekviena būsena."""
    p = pultas
    g.komandos.clear()
    p.wait(8000)
    assert len(g.gauta('$ST')) <= 1, '$ST per 8 s: %d' % len(g.gauta('$ST'))
