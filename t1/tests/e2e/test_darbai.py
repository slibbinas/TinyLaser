"""Jobs: what starts, what the engraver burns, pause, stop, passes, material, history, locks."""
import asyncio

import pytest


def baigesi(p, timeout=40000):
    p.until("!S.sd&&!S.jobStart&&S.state==='Idle'&&S.lastJob", timeout=timeout)


def test_start_klausia(pultas, g):
    """Start parodo failą, trukmę ir dydį; „Cancel“ nieko nepaleidžia."""
    p = pultas
    p.choose('kvadratas.nc')
    p.click('#bRun')
    q = p.question('Start kvadratas.nc?')
    assert '10.0 x 10.0 mm' in q
    p.no()
    p.wait(800)
    assert g.darbai == [] and p.text('#sState') == 'Idle'


def test_darbas_isdegina_faila(pultas, g):
    """Darbas išdegina lygiai tai, kas faile, ir istorijoje atsiranda „finished“."""
    p = pultas
    p.start('kvadratas.nc')
    baigesi(p)
    assert g.darbai == ['kvadratas.nc']
    assert len(g.degimai) == 11
    assert g.degimai[0] == (10, 20, 20, 20, 400, 500) and g.degimai[-1] == (10, 30, 20, 30, 400, 500)
    assert 'finished' in p.text('#jName')
    assert p.js("history()[0].n+' '+history()[0].r") == 'kvadratas.nc finished'
    p.tab('files')
    assert 'kvadratas.nc' in p.text('#jHist')


def test_pauze_ir_tesimas(pultas, g):
    """Pause sustabdo ir užgesina lazerį, Resume tęsia iki galo nieko nepraleidęs."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>5', timeout=20000)
    p.click('#bRun')
    p.until("S.state.startsWith('Hold')")
    assert 'Resume' in p.text('#bRun')
    a = (g.x, g.y)
    p.wait(1200)
    assert (g.x, g.y) == a and p.js('S.fs[1]') == 0
    p.click('#bRun')
    baigesi(p, 60000)
    assert len(g.degimai) == 40


def test_stop(pultas, g):
    """Stop paklausia ir sustabdo: pirma pristabdo (!), sustojus Ctrl-X, lazeris išjungtas, vieta lieka (K2,
    V 2026-12-17), istorijoje „stopped“."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>5', timeout=20000)
    p.click('#bStop')
    p.question('Stop the job?')
    p.yes()
    p.until("S.state==='Idle'&&!S.jobStart")
    rt = ''.join(g.realtime)
    assert rt.rindex('!') < rt.rindex('\x18') and g.namai and not p.js('needHome()')
    n = len(g.degimai)
    p.wait(800)
    assert not g.on and len(g.degimai) == n < 40
    assert p.js('history()[0].r') == 'stopped'


def test_stop_atsauktas(pultas, g):
    """Stop, tada „Cancel“: darbas degina toliau."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>3', timeout=20000)
    p.click('#bStop')
    p.question('Stop the job?')
    p.no()
    p.wait(500)
    assert p.js('!!S.sd') and '\x18' not in g.realtime


@pytest.mark.neparuostas
def test_home_ir_start(pultas, g):
    """Nepadarius Home mygtukas vadinasi „Home + Start“: pirma namai, tada darbas."""
    p = pultas
    p.choose('kvadratas.nc')
    assert 'Home + Start' in p.text('#bRun')
    p.click('#bRun')
    p.question('Not homed')
    p.yes()
    p.until('S.sd', timeout=20000)
    k = [c for c in g.komandos if c == '$H' or c.startswith('$SD/Run')]
    assert k == ['$H', '$SD/Run=/kvadratas.nc']


def test_ejimai(pultas, g):
    """3 ėjimai: graveris pats kartoja failą 3 kartus, puslapis rodo „pass 2 / 3“, istorijoje vienas įrašas."""
    p = pultas
    p.choose('kvadratas.nc')
    p.type_into('#mPass', 3)
    p.click('#bRun')
    p.question('3 passes')
    p.yes()
    p.until("document.querySelector('#jName').textContent.includes('pass 2 / 3')", timeout=30000)
    baigesi(p, 60000)
    assert [d for d in g.darbai if d == 'kvadratas.nc'] == ['kvadratas.nc'] * 3
    assert len(g.degimai) == 33
    assert p.js('history()[0].n') == 'kvadratas.nc · 3 passes'
    p.tab('files')
    assert 'tinylaser-passes' not in p.text('#fList'), 'pagalbinis failas neturi būti rodomas'


def test_medziaga_keicia_galia(pultas, g):
    """Pasirinkus medžiagą svetimam failui, greitis ir galia perskaičiuojami į jos reikšmes."""
    p = pultas
    p.choose('kvadratas.nc')                      # F500, 40 %
    p.select('#mSel', str(p.js("allMats().findIndex(m=>m.feed===800&&m.power===70)")))
    assert 'F800 (160 %' in p.text('#mInfo')
    p.click('#bRun')
    p.question('F800')
    p.yes()
    p.until('S.sd', timeout=20000)
    assert g.ov == [160, 100, 175]


def test_medziaga_nelieka(pultas, g):
    """Po darbo su medžiaga kitas darbas be jos degina 100 % greičiu ir galia."""
    p = pultas
    p.choose('kvadratas.nc')
    p.select('#mSel', str(p.js("allMats().findIndex(m=>m.feed===800&&m.power===70)")))
    p.start()
    baigesi(p)
    p.start('kvadratas.nc')
    p.until('S.sd', timeout=20000)
    assert g.ov == [100, 100, 100]


@pytest.mark.parametrize('failas,tekstas', [('uz-lauko.nc', 'Outside the 55 x 55 mm field'),
                                           ('isibegejimas.nc', 'run past the 55 x 55 mm field'),
                                            ('ilga-eilute.nc', 'longer than 127')])
def test_netinkamas_failas(pultas, g, failas, tekstas):
    """Failas už lauko ribų ar su per ilga eilute: parašoma kodėl, Start neveikia."""
    p = pultas
    p.choose(failas)
    assert tekstas in p.text('#jInfo')
    assert not p.enabled('#bRun')


def test_failas_be_lazerio(pultas, g):
    """Failas be lazerio judesių: „no laser moves“, Start neveikia."""
    p = pultas
    p.choose('be-lazerio.nc')
    assert 'no laser moves' in p.text('#jFs') and not p.enabled('#bRun')


def test_uzraktai_per_darba(pultas, g):
    """Darbui einant TF kortelė neliečiama: įkelti, trinti ir išsaugoti negalima, Home neveikia."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd', timeout=20000)
    assert not p.enabled('#bHome') and not p.enabled('#mSel')
    p.tab('files')
    p.wait(400)
    assert not p.enabled('#bUpload') and not p.enabled('#fList .x')
    p.tab('img')
    assert not p.enabled('#imSave')
    # Repeat darbą įsimena prieš paleidžiant, kol graveris stovi; degant nerašoma nieko
    assert g.http == [('PUT', '/flash/tinylaser-last.json')] and g.http_busena == ['Idle']


def test_kito_paleistas_darbas(pultas, g):
    """Darbą paleido kitas langas ar telnet: puslapis pats parodo failą, eigą ir piešinį."""
    p = pultas
    asyncio.run_coroutine_threadsafe(g._job('ilgas.nc'), g.loop)
    p.until("S.sd&&jobPv&&jobPv.seg.length===40", timeout=20000)
    assert 'ilgas.nc' in p.text('#jName')


def test_istorijos_valymas(pultas, g):
    """Darbų sąraše ✕ išima vieną įrašą, „Clear the list“ paklausia ir išvalo viską; failai lieka."""
    p = pultas
    for klausimas in ('Start ', 'Repeat '):
        p.start('kvadratas.nc', klausimas)
        baigesi(p)
    p.tab('files')
    p.click('#jHist .x')
    assert p.js('history().length') == 1
    p.click('#bHistClr')
    p.question('Clear the list')
    p.yes()
    assert p.js('history().length') == 0 and 'kvadratas.nc' in g.kortele


# ---------- Repeat: Start virsta „Repeat“, kol pasirinktas paskutinis darbas ----------
def ar_repeat(p, tekstas='Repeat'):
    p.until("document.querySelector('#bRun').textContent==='%s'&&!document.querySelector('#bRun').disabled" % tekstas)


def kartoti(p, klausimas='Repeat kvadratas.nc?'):
    ar_repeat(p)
    p.click('#bRun')
    q = p.question(klausimas)
    p.yes()
    return q


def test_repeat_kartoja_ir_skaiciuoja(pultas, g):
    """Po darbo Start virsta „Repeat“, skaitiklis didėja; graveris paskutinį darbą prisimena po puslapio perkrovimo."""
    p = pultas
    p.choose('kvadratas.nc')
    assert p.text('#bRun') == 'Start' and not p.visible('#jRep')
    p.start()
    p.until('!!S.sd')
    assert not p.visible('#jRep')
    baigesi(p)
    pirmas = list(g.degimai)
    ar_repeat(p)
    assert p.text('#repC') == '1 done'
    g.degimai.clear()
    assert 'Piece 2' in kartoti(p)
    p.until('!!S.sd')
    baigesi(p)
    assert g.degimai == pirmas and g.darbai == ['kvadratas.nc'] * 2
    p.page.reload()
    p.ready()
    ar_repeat(p)
    assert p.text('#repC') == '2 done' and p.text('#jName') == 'kvadratas.nc'
    g.degimai.clear()
    assert 'Piece 3' in kartoti(p)
    p.until('!!S.sd')
    baigesi(p)
    assert g.degimai == pirmas
    p.shot('Repeat')
    p.click('#bRep1')
    p.until("document.querySelector('#repC').textContent==='0 done'")
    assert not p.visible('#bRep1')


def test_repeat_tik_tam_paciam(pultas, g):
    """Pasirinkus kitą failą ar pakeitus ėjimus mygtukas vėl „Start“ ir skaičiuojama iš naujo."""
    p = pultas
    p.start('kvadratas.nc')
    p.until('!!S.sd')
    baigesi(p)
    ar_repeat(p)
    p.js("(()=>{document.querySelector('#mPass').value=2;render()})()")
    assert p.text('#bRun') == 'Start' and not p.visible('#jRep')
    p.js("(()=>{document.querySelector('#mPass').value=1;render()})()")
    assert p.text('#bRun') == 'Repeat'
    p.choose('ilgas.nc')
    assert p.text('#bRun') == 'Start' and not p.visible('#jRep')
    p.choose('kvadratas.nc')
    assert p.text('#bRun') == 'Repeat' and p.text('#repC') == '1 done'


def test_repeat_ejimai_ir_medziaga(pultas, g):
    """Perkrovus puslapį Repeat pakartoja ir ėjimus, ir medžiagos greičio bei galios pataisas."""
    p = pultas
    p.choose('kvadratas.nc')
    p.select('#mSel', '1')
    p.js("(()=>{document.querySelector('#mPass').value=2;render()})()")
    p.click('#bRun')
    p.yes()
    p.until('!!S.sd')
    baigesi(p)
    pirmas = list(g.degimai)
    g.degimai.clear()
    p.page.reload()
    p.ready()
    kartoti(p, 'Repeat kvadratas.nc · 2 passes?')
    p.until('!!S.sd')
    baigesi(p)
    assert g.degimai == pirmas and g.darbai.count('kvadratas.nc') == 4


def test_repeat_po_stop(pultas, g):
    """Sustabdytas gabalas neskaičiuojamas ir kartojamas tuo pačiu numeriu."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>5', timeout=20000)
    p.click('#bStop')
    p.yes()
    p.until("S.state==='Idle'&&S.lastJob==='stopped'")
    ar_repeat(p, 'Repeat')
    assert p.text('#repC') == '0 done'
    p.click('#bRun')
    assert 'Piece 1' in p.question('Repeat ilgas.nc?')
    p.no()
    assert p.text('#repC') == '0 done'


@pytest.mark.parametrize('namai', [True, False], ids=['vieta_zinoma', 'reikia_home'])
def test_repeat_po_stop_perkrovus(pultas, g, namai):
    """Puslapis perkrautas degant, tada darbas sustabdytas: Repeat (ar Home + Repeat) aktyvus ir paleidžia tą patį
    failą (V 2026-12-26: po Stop buvo aktyvus tik Home)."""
    p = pultas
    p.start('ilgas.nc')
    p.until('S.sd&&S.sd.pct>5', timeout=20000)
    p.page.reload()
    p.until("S.sd&&S.state==='Run'", timeout=20000)
    p.wait(1500)
    if namai:
        p.click('#bStop')
        p.yes()
    else:
        g.sukelti(3)
    p.until("!S.sd&&S.lastJob==='stopped'")
    p.until("!document.querySelector('#bRun').disabled")
    assert p.text('#bRun').endswith('Repeat' if namai else 'Home + Repeat')
    n = len(g.darbai)
    p.click('#bRun')
    p.question('Repeat ilgas.nc?' if namai else 'Not homed')
    p.yes()
    p.until('!!S.sd', timeout=20000)
    assert g.darbai[n:] == ['ilgas.nc']


def test_repeat_pakeistas_failas(pultas, g):
    """Jei failas tuo pačiu vardu kortelėje pakeistas, Repeat jo nedegina; ištrynus failą, nieko nesiūloma."""
    p = pultas
    p.start('kvadratas.nc')
    p.until('!!S.sd')
    baigesi(p)
    g.kortele['kvadratas.nc'] += 'G0 X0 Y0\n'
    n = len(g.darbai)
    p.page.reload()
    p.ready()
    ar_repeat(p)
    p.click('#bRun')
    p.toast('has changed since')
    p.wait(500)
    assert len(g.darbai) == n and not p.visible('#ovAsk') and p.text('#bRun') == 'Start'
    del g.kortele['kvadratas.nc']
    p.page.reload()
    p.ready()
    p.until("files.length&&document.querySelector('#jName').textContent==='No file chosen'")
    assert not p.enabled('#bRun')


@pytest.mark.parametrize('ejimai', [1, 2])
@pytest.mark.parametrize('vardas', ['Kalėdos šaka.nc', 'kaina 50%!~.nc', 'a%41 #1.nc'])
def test_failo_vardas_su_zenklais(pultas, g, vardas, ejimai):
    """Failas su lietuviškomis raidėmis ar ženklais ! ~ % # varde pasileidžia, ir kartojant ėjimus; atsitiktinių komandų nėra."""
    p = pultas
    g.kortele[vardas] = g.kortele['kvadratas.nc']
    p.choose(vardas)
    if ejimai > 1:
        p.type_into('#mPass', ejimai)
    g.realtime.clear()
    p.start(klausimas=vardas)
    p.until('S.sd', timeout=20000)
    assert not {'!', '~', '?'} & set(g.realtime)
    baigesi(p, 60000)
    assert [d for d in g.darbai if d == vardas] == [vardas] * ejimai


def test_mygtuku_spalva(pultas, g):
    """Veikiantis pilkas mygtukas - oranžinis tekstas, išjungtas - pilkas; darbo metu užrakintos kortelės mygtukai
    atrodo išjungti (V 2026-12-17)."""
    p = pultas
    spalva = "getComputedStyle(document.querySelector(%s)).color"
    oranz = 'rgb(232, 114, 12)'
    p.tab('ctl')
    assert p.enabled('#bHome') and p.js(spalva % "'#bHome'") == oranz
    assert p.js(spalva % "'[data-j=\"X1\"]'") == oranz
    p.start('ilgas.nc')
    p.until("S.state==='Run'")
    assert not p.enabled('#bFrame') and p.js(spalva % "'#bFrame'") != oranz
    p.tab('files')
    assert p.js(spalva % "'#bReload'") != oranz
    assert float(p.js("getComputedStyle(document.querySelector('#bReload')).opacity")) < 1
