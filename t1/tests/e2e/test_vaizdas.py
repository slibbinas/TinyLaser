"""Image: from a picture to G-code. Every mode must give a file the engraver takes: lines of at most 127
characters, inside the 55 x 55 mm field, power at most 100 %, the laser off at the end."""
import json
import re

import pytest
from PIL import Image

REZIMAI = ['threshold', 'jarvis', 'stucki', 'dither', 'halftone', 'lines', 'gray', 'sketch']
CONTROL = "sel&&document.querySelector('#p-ctl').classList.contains('on')"


def tikrinti(lines, power=1000):
    """Returns the burnt strokes; fails on anything the engraver must not get."""
    assert max(len(l) for l in lines) <= 127, 'eilutė ilgesnė nei 127 ženklai'
    x = y = s = 0.0
    on, rapid, strokes = False, True, []
    for l in lines:
        l = re.sub(r';.*', '', l).strip()
        if not l:
            continue
        w = re.findall(r'([A-Z])(-?[\d.]+)', l)
        assert ''.join(a + b for a, b in w) == l.replace(' ', ''), 'nesuprantama eilutė: ' + l
        d = {}
        for a, b in w:
            d.setdefault(a, []).append(float(b))
        assert 91 not in d.get('G', []), 'santykiniai judesiai faile'
        on = True if 3 in d.get('M', []) or 4 in d.get('M', []) else False if 5 in d.get('M', []) else on
        s = d['S'][0] if 'S' in d else s
        assert 0 <= s <= power, 'galia %s' % s
        assert 'F' not in d or 0 < d['F'][0] <= 3000
        rapid = True if 0 in d.get('G', []) else False if 1 in d.get('G', []) else rapid
        if 'X' in d or 'Y' in d:
            nx, ny = d.get('X', [x])[0], d.get('Y', [y])[0]
            assert -0.001 <= nx <= 55.001 and -0.001 <= ny <= 55.001, 'už lauko: ' + l
            if on and s > 0 and not rapid:
                strokes.append((x, y, nx, ny, s))
            x, y = nx, ny
    assert not on, 'failo gale lazeris neišjungtas'
    return strokes


def ribos(st):
    xs = [v for q in st for v in (q[0], q[2])]
    ys = [v for q in st for v in (q[1], q[3])]
    return min(xs), min(ys), max(xs), max(ys)


@pytest.mark.parametrize('rezimas', REZIMAI)
def test_rezimai(pultas, png, rezimas):
    """Kiekvienas vaizdo režimas duoda tinkamą G-kodą: lauke, iki 100 % galios, eilutės iki 127 ženklų."""
    p = pultas
    p.picture(png)
    p.step(3)
    p.select('#imMode', rezimas)
    p.size()
    p.type_into('#imW', 30)
    p.wait(1200)
    st = tikrinti(p.gcode())
    assert len(st) > 50
    x0, y0, x1, y1 = ribos(st)
    assert 20 < x1 - x0 <= 30.2 and y1 - y0 <= 22.8


@pytest.mark.parametrize('tvarka', ['rows', 'objects', 'outline'])
def test_tvarka(pultas, png, tvarka):
    """„Order“ eilėmis, objektais ir su kontūru: piešinys toje pačioje vietoje, prie pasirinkimo rodoma trukmė."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 30)
    p.step(5)
    p.until("document.querySelector('#imOrder').options[0].textContent.includes('·')")
    p.select('#imOrder', tvarka)
    p.wait(1500)
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    assert abs((x0 + x1) / 2 - 27.5) < 0.8 and 24 < x1 - x0 < 30.3
    assert re.search(r'· \d+:\d\d', p.js("document.querySelector('#imOrder').selectedOptions[0].textContent"))


def test_ejimai_ir_galia(pultas, png):
    """Galia, greitis ir ėjimai iš laukelių patenka į G-kodą; 3 ėjimai - trigubai judesių."""
    p = pultas
    p.picture(png)
    p.step(5)
    p.type_into('#imPow', 55)
    p.type_into('#imFeed', 640)
    p.wait(800)
    one = tikrinti(p.gcode(), 550)
    assert {q[4] for q in one} == {550} and any('F640' in l for l in p.gcode())
    p.type_into('#imPass', 3)
    p.wait(1200)
    assert len(tikrinti(p.gcode(), 550)) == 3 * len(one)


@pytest.mark.parametrize('tvarka', ['rows', 'objects', 'outline'])
def test_per_visa_lauka(pultas, g, tmp_path, tvarka):
    """Paveikslas, deginamas nuo krašto iki krašto (55 mm): įsibėgėjimas neišeina už lauko, darbas baigiamas be aliarmo."""
    p = pultas
    f = tmp_path / 'pilnas.png'
    Image.new('RGB', (400, 40), 'black').save(f)
    p.picture(f)
    p.size()
    p.click('#imFitB')
    p.step(5)
    p.select('#imOrder', tvarka)
    p.wait(1200)
    x0, _, x1, _ = ribos(tikrinti(p.gcode()))
    assert x0 < 0.2 and x1 > 54.8
    p.click('#imSave')
    p.until(CONTROL, timeout=15000)
    assert not p.js('!!sel.out')


def test_uz_lauko_neissaugoma(pultas, png):
    """Iš dalies už lauko: deginama tik lauko dalis, G-kodas lieka lauke. Visas už lauko - „OUTSIDE“, išsaugoti negalima."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 30)
    p.type_into('#imCx', 5)
    p.wait(800)
    assert p.js('imNote').startswith('Burns only the part inside the field') and p.enabled('#imSave')
    assert 'burns only' not in p.text('#imInfo').lower(), 'įspėjimas ant lauko, ne prie Result (V 2026-12-18)'
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    assert x0 >= -0.01 and x1 <= 20.01 + 0.2, (x0, x1)
    p.type_into('#imCx', -40)
    p.wait(800)
    assert 'OUTSIDE' in p.text('#imInfo') and not p.enabled('#imSave')


def test_issaugoti_ir_pasirinkti(pultas, g, png):
    """„Save and choose“: failas kortelėje sutampa su paruoštu G-kodu, atsidaro Control su „Made with“ ir „Edit picture“."""
    p = pultas
    p.picture(png)
    k = p.gcode()
    p.click('#imSave')
    p.until(CONTROL)
    n = p.text('#jName')
    assert n == 'Bandymo-nuotrauka.nc'
    assert g.kortele[n] == '\n'.join(k) + '\n'
    assert p.text('#jMadeT').startswith('Made with: ') and p.visible('#bEdit')
    assert not p.visible('#mWrap'), 'savo failui medžiagos keitimas nerodomas'


def test_nuo_svg_iki_degimo(pultas, g, svg):
    """Nuo SVG iki degimo: Cut failas išsaugomas, paleidžiamas ir išdeginamas iki galo, be aliarmo."""
    p = pultas
    p.tab('img')
    p.give_file('#imFile', svg)
    p.until('imSvg')
    p.step(3)
    p.select('#imMode', 'cut')
    p.size()
    p.type_into('#imW', 20)
    p.step(5)
    p.type_into('#imFeed', 900)
    p.type_into('#imPass', 1)
    p.wait(800)
    st = tikrinti(p.gcode())
    p.click('#imSave')
    p.until(CONTROL)
    p.start()
    p.until("!S.sd&&!S.jobStart&&S.lastJob", timeout=90000)
    assert p.js('S.lastJob') == 'finished' and len(g.degimai) == len(st)


def test_svg_cut(pultas, svg):
    """Cut eina SVG linijomis: du kontūrai, dydis toks, koks nustatytas."""
    p = pultas
    p.tab('img')
    p.give_file('#imFile', svg)
    p.until('imSvg')
    assert p.js('imSvg.polys.length') == 2
    p.step(3)
    p.select('#imMode', 'cut')
    p.size()
    p.type_into('#imW', 40)
    p.wait(800)
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    assert abs(x1 - x0 - 40) < 0.2 and abs((x0 + x1) / 2 - 27.5) < 0.1


def test_edit_picture(pultas, g, png):
    """„Edit picture“ grąžina paveikslą ir nustatymus, kuriais failas padarytas, net perkrovus puslapį."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 31)
    p.step(5)
    p.type_into('#imPow', 45)
    p.wait(700)
    k = p.gcode()
    p.click('#imSave')
    p.until(CONTROL)
    p.page.reload()
    p.ready()
    p.choose('Bandymo-nuotrauka.nc')
    p.click('#bEdit')
    p.until("document.querySelector('#p-img').classList.contains('on')&&imOut")
    p.wait(800)
    assert (p.value('#imW'), p.value('#imPow')) == ('31.0', '45')
    # the picture is kept as a JPEG, so a few dots may differ
    assert abs(len(p.gcode()) - len(k)) < 0.02 * len(k)


def test_pakeisti_esama(pultas, g, png):
    """Tokiu pat vardu išsaugant paklausiama; „Cancel“ seno failo nepakeičia."""
    p = pultas
    g.kortele['Bandymo-nuotrauka.nc'] = 'senas\n'
    p.tab('files')
    p.until("files.some(f=>f.name==='Bandymo-nuotrauka.nc')")
    p.picture(png)
    p.click('#imSave')
    p.question('Replace Bandymo-nuotrauka.nc?')
    p.no()
    p.wait(300)
    assert g.kortele['Bandymo-nuotrauka.nc'] == 'senas\n'


def test_issaugoti_nepavyko(pultas, g, png):
    """Kortelei atmetus įrašymą, parašoma „Save failed“ ir mygtukas vėl veikia."""
    p = pultas
    p.picture(png)
    g.atsisakyti = {'/sd/': 507}
    p.click('#imSave')
    p.toast('Save failed')
    assert p.enabled('#imSave')


@pytest.mark.parametrize('mygtukas,vardas', [('#tGrid', 'test-power-speed'), ('#tLine', 'test-line-spacing')])
def test_bandymo_rastai(pultas, mygtukas, vardas):
    """Medžiagos bandymo raštai telpa į lauką ir yra tinkamas G-kodas."""
    p = pultas
    p.tab('img')
    p.click('#st1 details > summary')
    p.click(mygtukas)
    p.toast('Test pattern ready')
    assert p.value('#imName') == vardas + '.nc'
    st = tikrinti(p.gcode())
    if vardas == 'test-power-speed':
        assert {200, 400, 600, 800, 1000} <= {q[4] for q in st}


def test_piesimas(pultas):
    """Tuščiame lauke pele nupieštas stačiakampis tampa G-kodu; Undo jį pašalina, Redo grąžina."""
    p = pultas
    p.tab('img')
    p.click('#dOpen')
    p.click("#dBar button[data-t='rect']")
    a, b = p.mm('#imCv', 22, 33), p.mm('#imCv', 33, 22)
    p.drag(a[0], a[1], b[0] - a[0], b[1] - a[1])
    p.until('dObjs.length===1&&imOut')
    p.wait(600)
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    assert abs(x0 - 22) < 1 and abs(x1 - 33) < 1 and abs(y0 - 22) < 1 and abs(y1 - 33) < 1
    p.click('#dOpen')
    p.click('#dUndo')
    p.until('dObjs.length===0')
    p.click('#dRedo')
    p.until('dObjs.length===1')


def test_tekstas_po_paveikslu(pultas, png):
    """Tekstas po paveikslu prideda eilučių apačioje."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 30)
    p.wait(700)
    a = ribos(tikrinti(p.gcode()))
    p.step(6)
    p.type_into('#imText', 'Labas 2026')
    p.wait(1000)
    b = ribos(tikrinti(p.gcode()))
    assert (b[3] - b[1]) - (a[3] - a[1]) > 3


def test_ne_paveikslas(pultas, tmp_path):
    """Pasirinkus ne paveikslą, parašoma, kad failo atidaryti nepavyko."""
    p = pultas
    f = tmp_path / 'ne.png'
    f.write_text('ne paveikslas')
    p.tab('img')
    p.give_file('#imFile', f)
    p.toast('This file cannot be opened')


def test_medziaga_uzpildo(pultas):
    """Pasirinkus medžiagą ir ką daryti, jos režimas, galia ir greitis atsiranda laukeliuose."""
    p = pultas
    p.tab('img')
    p.step(2)
    p.select('#imMatSel', 'Birch plywood 3 mm')
    p.page.locator('#imRecipe').select_option(label='Black and white, portrait')
    p.wait(400)
    assert [p.value(s) for s in ('#imMode', '#imPow', '#imFeed', '#imStep')] == ['threshold', '70', '800', '0.065']


def test_ilgas_medziagos_vardas(pultas, g, png):
    """Labai ilgas medžiagos vardas: pirma failo eilutė vis tiek telpa į 127 ženklus ir yra skaitomas įrašas."""
    p = pultas
    v = 'Ąžuolas ' * 11
    g.flash['materials.json'] = json.dumps([dict(name=v, mat=v, purpose='fill', mode='threshold', feed=500, power=50, step=0.1)])
    p.page.reload()
    p.ready()
    p.picture(png)
    p.step(2)
    p.select('#imMatSel', v)
    p.wait(900)
    l = p.gcode()[0]
    assert len(l) <= 127 and json.loads(l.replace('; TinyLaser image ', ''))['p'] == 50


def test_paveikslas_tempiamas(pultas, png):
    """Tempiamas paveikslas padedamas ten, kur paleistas; už krašto gali išeiti, bet bent 1 mm lieka lauke."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 20)                     # 20 x 15 mm
    p.until('imArea&&imArea.w===20')
    p.wait(400)

    def tempti(x, y):
        a, b = p.mm('#imCv', *p.js('[imArea.x,imArea.y]')), p.mm('#imCv', x, y)
        p.drag(a[0], a[1], b[0] - a[0], b[1] - a[1])
        p.wait(600)
        return p.js("[+document.querySelector('#imCx').value,+document.querySelector('#imCy').value]")
    x, y = tempti(21.2, 20.8)
    assert abs(x - 21.2) < 0.3 and abs(y - 20.8) < 0.3
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    assert 10.9 <= x0 and x1 <= 31.5 and 12.9 <= y0 and y1 <= 28.5
    assert tempti(70, 70) == [64, 61.5]         # 1 mm of it stays in the field (55 + 10 - 1, 55 + 7.5 - 1)


def test_snap(pultas, g, png):
    """Snap po paveikslu: Grid kraštą ar vidurį pritraukia prie 5 mm linijos; Pins prispaudžia prie pagaliukų
    (kraštas 0,875 mm nuo skylės centro), pagaliukai įrašomi į failą ir rodomi Control; Off palieka vietoje."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 18)
    p.type_into('#imCx', 23.3)
    p.type_into('#imCy', 21.7)
    p.wait(800)
    p.snap('grid')
    p.wait(800)
    a = p.js("imArea")
    on = lambda v: min(abs(v - round(v / 5) * 5), 1) < .01
    assert on(a['x'] - a['w'] / 2) or on(a['x']) or on(a['x'] + a['w'] / 2), a
    assert on(a['y'] - a['h'] / 2) or on(a['y']) or on(a['y'] + a['h'] / 2), a
    p.snap('pins')
    p.wait(800)
    a = p.js("imArea")
    pin = lambda v: min(abs((v - .875) - round((v - .875) / 10) * 10), abs((v + .875) - round((v + .875) / 10) * 10)) < .01
    assert pin(a['x'] - a['w'] / 2) or pin(a['x'] + a['w'] / 2), a
    assert pin(a['y'] - a['h'] / 2) or pin(a['y'] + a['h'] / 2), a
    assert p.text('#imPins').startswith('Pins in holes '), p.text('#imPins')
    k = p.gcode()
    assert k[1].startswith('; TinyLaser pins '), k[:2]
    p.click('#imSave')
    p.until(CONTROL)
    assert 'Pins in holes ' in p.text('#jMadeT') and 'part' not in p.text('#jMadeT')
    p.until("sel&&sel.pins&&sel.pins.length>0")
    p.tab('img')
    p.snap('off')
    p.wait(800)
    assert p.text('#imPins') == '' and not p.gcode()[1].startswith('; TinyLaser pins ')


def test_testo_rastai(pultas, g, png):
    """Testo raštai: visada lauko centre (ir po Snap, kai paveikslas buvo kampe); paspaudus išdegtą kvadratą jo
    reikšmės ateina į 5 žingsnį, „Undo changes“ jas grąžina; Grey ramp du paspaudimai nustato Brightness / Contrast."""
    p = pultas
    p.picture(png)
    p.js("$('#imCx').value=9;$('#imCy').value=46;imRun()")
    p.wait(600)
    p.js("$('#tGrid').click()")
    p.until("imTest&&imTest.cells")
    assert 'OUTSIDE' not in p.text('#imInfo') and p.enabled('#imSave')
    c = p.js("imTest.cells.find(q=>q.v.power===60&&q.v.feed===400)")
    p.page.mouse.click(*p.mm('#imCv', (c['x0'] + c['x1']) / 2, (c['y0'] + c['y1']) / 2))
    p.wait(400)
    assert (p.value('#imPow'), p.value('#imFeed')) == ('60', '400')
    assert 'Picked: 60 %, F400' in p.text('#imPins') and p.visible('#imUndo')
    pw0 = p.js("String(allMats()[+$('#imRecipe').value].power)")
    p.click('#imUndo')
    p.wait(400)
    assert p.value('#imPow') == pw0 and not p.visible('#imUndo')
    p.js("$('#tLine').click()")
    p.until("imTest&&imTest.cells&&imTest.cells.length===5")
    c = p.js("imTest.cells[3]")
    p.page.mouse.click(*p.mm('#imCv', (c['x0'] + c['x1']) / 2, (c['y0'] + c['y1']) / 2))
    p.wait(400)
    assert p.value('#imStep') == '0.150'
    p.js("$('#tRamp').click()")
    p.until("imRamp&&imArea&&imOut")
    p.wait(600)
    a = p.js("imArea")
    for patch in (2, 7):
        p.page.mouse.click(*p.mm('#imCv', a['x'] - a['w'] / 2 + a['w'] * (patch + .5) / 10, a['y']))
        p.wait(400)
    assert (p.value('#imBr'), p.value('#imCo')) != ('0', '0'), (p.value('#imBr'), p.value('#imCo'))


def test_pastovi_nekeiciama_sava_trinama(pultas, g, png):
    """Pastovios medžiagos vardu išsaugoti neleidžiama; sava medžiaga turi „Delete“, kuris ją ištrina."""
    p = pultas
    p.picture(png)
    p.step(2)
    p.js("imPickMat('Birch plywood 3 mm')")
    assert not p.visible('#imDel'), 'pastovi medžiaga neištrinama'
    p.step(5)
    p.type_into('#imPow', 55)
    p.click('#imMat')
    p.answer('birch plywood 3 mm', 'Save as a material')
    p.toast('is built in and stays as it is')
    assert 'materials.json' not in g.flash or json.loads(g.flash['materials.json']) == []
    p.click('#imMat')
    p.answer('Oak 4 mm', 'Save as a material')
    p.toast('Material saved')
    p.step(2)
    assert p.value('#imMatSel') == 'Oak 4 mm' and p.visible('#imDel')
    p.click('#imDel')
    p.question('Delete Oak 4 mm')
    p.yes()
    p.toast('Deleted')
    assert json.loads(g.flash['materials.json']) == []
    assert 'Oak 4 mm' not in p.js("[...$('#imMatSel').options].map(o=>o.value)")


def test_langeliai_uzsidaro(pultas, png):
    """Snap langelis užsidaro pasirinkus; Size - paspaudus šalia, paveikslas tada nepajuda; keičiant skirtuką užsidaro viskas."""
    p = pultas
    p.picture(png)
    p.until('imArea')
    p.click('#tSnapI')
    p.click('#pSnapI button[data-s="grid"]')
    p.wait(300)
    assert p.js("$('#pSnapI').hidden"), 'pasirinkus Snap langelis užsidaro'
    p.click('#tSize')
    a = p.js('imArea')
    x, y = p.mm('#imCv', a['x'], a['y'])
    p.page.mouse.click(x, y)
    p.wait(400)
    assert p.js("$('#pSize').hidden") and p.js('imArea') == a, 'paspaudus šalia - tik užsidaro'
    p.click('#tSize')
    p.click('#dOpen')
    p.tab('ctl')
    p.tab('img')
    assert p.js("$('#pSize').hidden&&$('#dBar').hidden")


def test_blank_atsaukiamas_teksto_dydis(pultas, png):
    """Undo grąžina paveikslą, kurį pakeitė Blank; teksto po paveikslu aukštis keičiamas slankikliu."""
    p = pultas
    p.picture(png)
    p.until('imArea')
    base = p.js('imBase.width')
    p.click('#dOpen')
    p.click('#dBlank')
    p.question('Start on an empty field')
    p.yes()
    p.wait(400)
    assert p.js('imBase.width') == 1200 and p.enabled('#dUndo')
    p.click('#dUndo')
    p.wait(400)
    assert p.js('imBase.width') == base and not p.enabled('#dUndo')
    p.click('#dOpen')
    p.step(6)
    p.type_into('#imText', 'TEST')
    p.wait(700)
    h1 = p.js('imArea.h')
    p.js("$('#imTxtH').value=3;$('#imTxtH').dispatchEvent(new Event('input'))")
    p.wait(700)
    assert p.js('imArea.h') < h1 and p.text('#imTxtHV') == '3.0 mm'


def test_irankiu_eile(pultas, png):
    """V 2026-12-19: Image pirmas pieštukas, vienoje eilėje su savo mygtukais; Snap ir Measure Control ir Image tame pačiame
    aukštyje; toliau - paveikslo įrankiai."""
    p = pultas
    col = """(cv=>{const w=document.querySelector(cv).closest('.pvw'),t=w.getBoundingClientRect().top;
        return [...w.querySelectorAll('.tools>button')].map(b=>[b.getAttribute('aria-label'),Math.round(b.getBoundingClientRect().top-t)])})('%s')"""
    p.tab('ctl')
    ctl = p.js(col % '#cPic .pvw')
    p.picture(png)
    im = p.js(col % '#imCv')
    assert [x[0] for x in ctl] == ['Snap', 'Measure'], ctl
    assert [x[0] for x in im] == ['Drawing tools', 'Snap', 'Measure', 'Size and place', 'Rotate 90°', 'Flip', 'Crop'], im
    assert im[1:3] == ctl, (im, ctl)
    assert im[3][1] - im[2][1] > im[2][1] - im[1][1], im
    p.click('#dOpen')
    a, b = p.box('#dOpen'), p.box("#dBar button[data-t='pen']")
    assert abs(a['y'] + a['height'] / 2 - b['y'] - b['height'] / 2) < 1, (a, b)


def test_irankiai_ant_paveikslo(pultas, png):
    """Įrankiai stulpeliu paveikslo kampe; vienu metu atviras vienas langelis; naujas paveikslas per pusę lauko centre;
    tempiant kampą keičiasi dydis, priešingas kampas lieka vietoje; Fit field - per visą lauką."""
    p = pultas
    p.picture(png)
    p.until('imArea')
    a = p.js('imArea')
    assert abs(max(a['w'], a['h']) - 27.5) < 0.2 and abs(a['x'] - 27.5) < 0.01 and abs(a['y'] - 27.5) < 0.01, a
    assert p.js("[...document.querySelectorAll('#imCv').values()][0].parentNode.querySelectorAll('.tools>button').length") == 7
    p.click('#tSize')
    assert not p.js("$('#pSize').hidden") and p.on('#tSize')
    p.click('#tSnapI')
    assert p.js("$('#pSize').hidden") and not p.js("$('#pSnapI').hidden")
    p.page.keyboard.press('Escape')
    assert p.js("$('#pSnapI').hidden&&$('#pSize').hidden")
    x0, y1 = a['x'] - a['w'] / 2, a['y'] + a['h'] / 2
    sx, sy = p.mm('#imCv', a['x'] + a['w'] / 2, y1)
    p.page.mouse.move(sx, sy)
    p.page.mouse.down()
    ex, ey = p.mm('#imCv', a['x'] + a['w'] / 2 + 5, y1)
    p.page.mouse.move(ex, ey, steps=6)
    p.page.mouse.up()
    p.wait(700)
    b = p.js('imArea')
    assert abs(b['w'] - (a['w'] + 5)) < 0.3 and abs((b['x'] - b['w'] / 2) - x0) < 0.3 and abs((b['y'] - b['h'] / 2) - (a['y'] - a['h'] / 2)) < 0.3, (a, b)
    p.size()
    p.click('#imFitB')
    p.wait(600)
    c = p.js('imArea')
    assert abs(max(c['w'], c['h']) - 55) < 0.2, c


def test_snap_galvutei(pultas, g):
    """Control: Snap Pins nuveda galvutę į artimiausios padėklo skylės centrą, Grid - prie 5 mm linijos, Off - kur paleista."""
    p = pultas
    p.click('#bHome')
    p.toast('Homed')
    p.snap('pins', 'C')
    assert p.on('#tSnapC') or p.js("$('#tSnapC').classList.contains('set')")
    T = p.js('tray()')
    hx, hy = 30 - T['x'], 20 - T['y']
    assert p.js("snapHead(%f,%f)" % (hx + 1.1, hy + 1.2)) == [hx, hy], 'arčiau nei 2 mm - į skylės centrą'
    assert p.js("snapHead(%f,%f)" % (hx + 3, hy + 3)) == [hx + 3, hy + 3], 'toliau - lieka, kur paleista' 
    p.snap('grid', 'C')
    assert p.js("snapHead(30.6,22.4)") == [30, 22.4]
    p.snap('off', 'C')
    assert p.js("snapHead(31.2,22.4)") == [31.2, 22.4]


def test_plotis_slankikliu_skaiciu_formatas(pultas, png):
    """Pločio slankiklis keičia plotį ir rodo tą patį skaičių; nesveiki skaičiai visada su dalimi po kablelio,
    ir keičiant rodyklėmis („23.0“, ne „23“) - kursorius nešokinėja (V 2026-12-16)."""
    p = pultas
    p.picture(png)
    p.until('imArea')
    p.size()
    p.js("$('#imWr').value=20;$('#imWr').dispatchEvent(new Event('input'))")
    p.until("imArea&&Math.abs(imArea.w-20)<.01")
    assert p.value('#imW') == '20.0'
    p.click('#imW')
    p.page.keyboard.press('ArrowUp')
    p.page.keyboard.press('ArrowUp')
    assert p.value('#imW') == '21.0'
    p.page.keyboard.press('ArrowDown')
    assert p.value('#imW') == '20.5'
    p.page.keyboard.press('Escape')
    p.wait(500)
    assert p.value('#imWr') == '20.5'


def test_draw_juosta_virsuje(pultas, png):
    """Draw juosta stovi paveikslo viršuje, ant jo, ir neišlenda už paveikslo krašto (V 2026-12-16)."""
    p = pultas
    p.picture(png)
    p.click('#dOpen')
    b = p.page.locator('#dBar').bounding_box()
    c = p.page.locator('#imCv').bounding_box()
    assert c['y'] <= b['y'] < c['y'] + c['height'] / 3 and b['y'] + b['height'] <= c['y'] + c['height'], (b, c)
    assert c['x'] <= b['x'] and b['x'] + b['width'] <= c['x'] + c['width'], (b, c)


def test_blank_be_paveikslo(pultas):
    """Be paveikslo: 1 „Picture“ → „Blank“ atveria tuščią lauką ir piešimo įrankius, klausimo nėra (V 2026-12-18)."""
    p = pultas
    p.tab('img')
    assert not p.js('!!imBase')
    p.click('#imBlank')
    p.until("!!imBase&&!document.querySelector('#dBar').hidden")
    assert p.js('imBase.width') == 1200 and p.js('dTool') == 'pen' and p.value('#imName') == 'drawing.nc'


def test_be_narsykles_langu(pultas):
    """Vardą ar tekstą klausia pulto langas, ne naršyklės „says“ langelis; piešimo tekstas įvedamas jame (V 2026-12-18)."""
    p = pultas
    assert not re.search(r'[^.\w]prompt\(', p.page.content()), 'liko naršyklės prompt()'
    p.tab('img')
    p.click('#imBlank')
    p.until("!!imBase&&!document.querySelector('#dBar').hidden")
    p.click("#dBar button[data-t='text']")
    x, y = p.mm('#imCv', 20, 30)
    p.drag(x, y, 60, 30)
    p.type_into('#txIn', 'AB')
    p.click('#txYes')
    p.until("dObjs.some(o=>o.t==='text'&&o.str==='AB')")


def test_ispejimas_virs_piesimo_juostos(pultas, png):
    """Užrašas „Burns only the part…“ ant lauko matomas ir atidarius piešimo juostą: juosta nusileidžia po juo (V 2026-12-18)."""
    p = pultas
    p.picture(png)
    p.size()
    p.type_into('#imW', 30)
    p.type_into('#imCx', 5)
    p.wait(800)
    assert p.visible('#fNote') and p.text('#fNote').startswith('Burns only the part inside the field')
    p.click('#dOpen')
    n, b = p.box('#fNote'), p.box('#dBar')
    assert n['y'] + n['height'] <= b['y'], (n, b)
    p.type_into('#imCx', 27.5)
    p.wait(800)
    assert not p.visible('#fNote')


def test_klausimas_be_laukelio(pultas, png):
    """V 2026-12-18: po Save and choose klausime „Start / Repeat“ buvo tuščias teksto laukelis (.inp display:block nugalėjo [hidden])."""
    p = pultas
    p.picture(png)
    p.click('#imSave')
    p.until("document.querySelector('#p-ctl').classList.contains('on')&&sel", timeout=15000)
    p.click('#bRun')
    p.question('Start ')
    assert not p.visible('#askIn'), 'the Start question shows a text field'
    p.no()


def test_piesimo_juosta_pasislepia(pultas, png):
    """V 2026-12-19: pradėjus piešti juosta pasislepia, įrankis lieka, pieštukas oranžinis; jis juostą grąžina, o atvirą
    uždaro ir baigia piešimą. Liniuotė įjungta kartu su pieštuku: linija ir nupiešiama, ir išmatuojama."""
    p = pultas
    p.picture(png)
    p.click('#dOpen')
    p.click("#dBar button[data-t='line']")
    x, y = p.mm('#imCv', 10, 15)
    p.drag(x, y, 60, 0, release=False)
    assert p.js("$('#dBar').hidden"), 'the bar hides as the drawing starts'
    p.page.mouse.up()
    p.until('dObjs.length===1')
    assert p.js('dTool') == 'line' and p.on('#dOpen') and p.js("$('#dBar').hidden")
    p.drag(x, y - 20, 60, 0)
    p.until('dObjs.length===2')
    p.click('#p-img .mb')
    p.drag(x, y - 40, 60, 0)
    p.until('dObjs.length===3')
    assert p.js("(()=>{const o=document.querySelector('#p-img .mz');return o.getContext('2d').getImageData(0,0,o.width,o.height).data.some(v=>v)})()"), 'the ruler measured nothing'
    p.click('#p-img .mb')
    p.click('#dOpen')
    assert p.visible('#dBar') and p.js('dTool') == 'line'
    p.click('#dOpen')
    assert not p.visible('#dBar') and p.js('dTool') == '' and not p.on('#dOpen')
    p.click('#dOpen')
    p.click("#dBar button[data-t='line']")
    p.drag(x, y, 60, 0)
    p.tab('ctl')
    p.tab('img')
    assert p.js('dTool') == '' and not p.on('#dOpen'), 'leaving the tab ends drawing'


def test_piesimo_mygtukai(pultas):
    """V 2026-12-19: juosta kirto liniuotės skaičius. Mygtukai be rėmelio, žemiau skaičių, visi vienodo aukščio; tarp jų
    piešiama; Fill - mygtukas, įjungtas užpildo stačiakampį."""
    p = pultas
    p.tab('img')
    p.click('#dOpen')
    h = p.js("[...document.querySelectorAll('#dBar>*')].map(e=>e.getBoundingClientRect().height)")
    assert len(h) == 11 and set(h) == {30}, h
    assert p.box('#dBar')['y'] - p.box('#imCv')['y'] >= 32, 'the buttons stand on the numbers'
    assert p.js("getComputedStyle($('#dBar')).borderTopWidth") == '0px'
    p.click("#dBar button[data-t='rect']")
    x, y = p.mm('#imCv', 20, 35)
    p.drag(x, y, 60, 60)
    p.until('dObjs.length===1')
    p.click('#dOpen')
    p.click('#dFill')
    assert p.on('#dFill')
    p.drag(x, y, 60, 60)
    p.until('dObjs.length===2')
    assert p.js('dObjs.map(o=>o.fill)') == [False, True]


def test_dydis_ir_pasukimas_be_objekto(pultas, png):
    """V 2026-12-19: tuščiame lauke Size ir Rotate neaktyvūs; atsiradus objektui įsijungia, jam dingus - vėl išsijungia."""
    p = pultas
    abu = "[$('#tSize').disabled,$('#tRot').disabled]"
    p.tab('img')
    assert p.js(abu) == [True, True]
    p.click('#imBlank')
    p.until('!!imBase')
    p.wait(300)
    assert p.js(abu) == [True, True], 'an empty white field is not an object'
    p.click("#dBar button[data-t='line']")
    x, y = p.mm('#imCv', 15, 20)
    p.drag(x, y, 60, 0)
    p.until('dObjs.length===1')
    p.wait(300)
    assert p.js(abu) == [False, False]
    p.click('#tRot')
    p.wait(500)
    p.click('#dOpen')
    p.click('#dUndo')
    p.until('dObjs.length===0')
    p.wait(300)
    assert p.js(abu) == [True, True], 'Undo took the last object'
    p.click('#dRedo')
    p.wait(500)
    assert p.js(abu) == [False, False]
    p.picture(png)
    assert p.js(abu) == [False, False]
    p.click('#tSize')
    p.step(1)
    p.click('#imBlank')
    p.question('Start on an empty field')
    p.yes()
    p.wait(500)
    assert p.js(abu) == [True, True] and p.js("$('#pSize').hidden"), 'Blank removed the picture'


def test_pasukti_paveiksla(pultas, png):
    """V 2026-12-19: vaizdo nebuvo galima pasukti šonu. Vienas paspaudimas - 90° pagal laikrodžio rodyklę, centras ir mastelis
    lieka, netelpantis sumažinamas, keturi paspaudimai grąžina tą patį; bandymo raštas nesukamas."""
    p = pultas
    p.tab('img')
    assert not p.enabled('#tRot'), 'nothing to rotate yet'
    p.picture(png)
    a, pries = p.js('imArea'), ribos(tikrinti(p.gcode()))
    # juodas skritulys (kairėje viršuje) pasukus turi būti dešinėje viršuje
    juoda = "(()=>{const c=imPic.getContext('2d'),f=(u,v)=>c.getImageData(Math.round(u*imPic.width),Math.round(v*imPic.height),1,1).data[0]<60;return[f(.26,.45),f(.55,.26)]})()"
    assert p.js(juoda) == [True, False]
    p.click('#tRot')
    p.wait(700)
    b = p.js('imArea')
    assert p.js(juoda) == [False, True]
    assert abs(b['w'] - a['h']) < 0.11 and abs(b['h'] - a['w']) < 0.11 and abs(b['x'] - a['x']) < 0.01 and abs(b['y'] - a['y']) < 0.01, (a, b)
    po = ribos(tikrinti(p.gcode()))
    assert abs((po[2] - po[0]) - (pries[3] - pries[1])) < 0.5 and abs((po[3] - po[1]) - (pries[2] - pries[0])) < 0.5, (pries, po)
    for _ in range(3):
        p.click('#tRot')
        p.wait(500)
    c = p.js('imArea')
    assert p.js(juoda) == [True, False] and abs(c['w'] - a['w']) < 0.11, (a, c)
    p.click('#tRot')
    p.size()
    p.type_into('#imW', 55)   # stačias 55 x 73 mm: pasuktas būtų 73 mm pločio
    p.wait(700)
    p.click('#tRot')
    p.wait(700)
    d = p.js('imArea')
    assert abs(d['w'] - 55) < 0.11 and d['h'] < 55, d
    p.js("$('#tGrid').onclick()")
    p.wait(500)
    g = p.gcode()
    p.click('#tRot')
    p.wait(500)
    assert p.gcode() == g


def test_pasukti_piesini_ir_undo(pultas, png):
    """Pasukus kartu pasisuka piešinys ir tekstas, o Undo ir Redo veikia toliau."""
    p = pultas
    p.picture(png)
    p.js("dObjs=[{t:'rect',a:[20,20],b:[60,30],pts:[[20,20]],lw:2,fill:true},{t:'text',a:[40,150],b:[40,150],pts:[],lw:2,str:'HHHHHH',size:40}];imCompose();imRun()")
    p.wait(500)
    tamsu = ("(()=>{const d=imPic.getContext('2d').getImageData(0,0,imPic.width,imPic.height).data;let n=0;"
             "for(let i=0;i<d.length;i+=4)if(d[i]<60)n++;return n})()")
    dydis, n = p.js('[imPic.width,imPic.height]'), p.js(tamsu)
    p.click('#tRot')
    p.wait(500)
    assert p.js('[imPic.height,imPic.width]') == dydis and p.js('dObjs.length') == 2
    h = dydis[1]
    assert p.js("imPic.getContext('2d').getImageData(%d,40,1,1).data[0]" % (h - 25)) < 60, 'the drawn rectangle did not turn'
    assert abs(p.js(tamsu) - n) < n * 0.02, 'the text did not turn with the picture'
    p.js("$('#dUndo').onclick()")
    assert p.js('dObjs.length') == 1 and p.js(tamsu) < n
    p.js("$('#dRedo').onclick()")
    assert abs(p.js(tamsu) - n) < n * 0.02


def test_pasukti_svg_cut(pultas, svg):
    """Cut linijos pasisuka kartu: gulsčias 2 x 1 brėžinys tampa stačias, to paties mastelio."""
    p = pultas
    p.tab('img')
    p.give_file('#imFile', svg)
    p.until('imSvg')
    p.step(3)
    p.select('#imMode', 'cut')
    p.size()
    p.type_into('#imW', 40)
    p.wait(800)
    x0, y0, x1, y1 = ribos(tikrinti(p.gcode()))
    p.click('#tRot')
    p.wait(800)
    u0, v0, u1, v1 = ribos(tikrinti(p.gcode()))
    assert abs((v1 - v0) - (x1 - x0)) < 0.3 and abs((u1 - u0) - (y1 - y0)) < 0.3 and abs((u0 + u1) / 2 - 27.5) < 0.1


JUODA = "(()=>{const c=imPic.getContext('2d'),f=(u,v)=>c.getImageData(Math.round(u*imPic.width),Math.round(v*imPic.height),1,1).data[0]<60;return[f(.26,.45),f(.74,.45),f(.26,.55)]})()"


def test_apversti(pultas, png):
    """V 2027-01-02: paveikslas apverčiamas į abi puses, vieta ir dydis lieka, du kartus - tas pats; piešinys ir tekstas
    po paveikslu apsiverčia kartu; bandymo raštas neverčiamas."""
    p = pultas
    p.tab('img')
    assert not p.enabled('#tFlip') and not p.enabled('#tCrop'), 'nothing on the field yet'
    p.picture(png)
    a, g0 = p.js('imArea'), p.gcode()
    p.js("window.q0=(()=>{const c=imPic,d=c.getContext('2d').getImageData(0,0,c.width,c.height);return d})()")
    veid = """(v=>{const a=q0,b=imPic.getContext('2d').getImageData(0,0,imPic.width,imPic.height);let bad=0;
        for(let y=0;y<a.height;y+=7)for(let x=0;x<a.width;x+=7){const s=(y*a.width+x)*4,t=((v?a.height-1-y:y)*a.width+(v?x:a.width-1-x))*4;if(Math.abs(a.data[s]-b.data[t])>2)bad++}return bad})(%s)"""
    for sel, v in (('#fH', 'false'), ('#fV', 'true')):
        p.click('#tFlip')
        p.click(sel)
        p.wait(600)
        assert p.js(veid % v) == 0, sel
        assert p.js('imArea') == a
        p.click(sel)
        p.wait(600)
        p.js('tClose()')
        assert p.gcode() == g0, 'flipped twice is the same picture'
    p.step(6)
    p.type_into('#imText', 'L')
    p.js("alSet('#imAl','left')||imRun()")
    p.wait(700)
    # kur tekstas: juodų taškų vidurkis apatinėse eilutėse
    vid = "(()=>{const c=$('#imCv'),k=c.width/W,y0=Math.round((H-imArea.y+imArea.h/2-4)*k),d=c.getContext('2d').getImageData(0,y0,c.width,Math.round(3*k)).data;let s=0,n=0;for(let i=0;i<d.length;i+=4)if(d[i+2]<90){s+=(i/4)%c.width;n++}return s/n/k-imArea.x})()"
    k = p.js(vid)
    p.js('imFlip(false)')
    p.wait(700)
    d = p.js(vid)
    assert k < -3 and d > 3, (k, d)
    p.js("$('#tGrid').onclick()")
    p.wait(500)
    g = p.gcode()
    p.js('imFlip(false)')
    p.wait(400)
    assert p.gcode() == g


def test_apkirpti(pultas, png):
    """V 2027-01-02: rėmelis ant paveikslo, patraukus kampą lieka tik ta dalis - savo vietoje ir to paties mastelio;
    Cancel nieko nekeičia, Undo ir Whole picture grąžina visą."""
    p = pultas
    p.picture(png)
    a, g0 = p.js('imArea'), p.gcode()
    p.click('#tCrop')
    assert p.visible('#cFrame') and not p.visible('#cAll')
    p.click('#cNo')
    p.wait(300)
    assert not p.visible('#cFrame') and p.gcode() == g0

    def kirpti():
        p.click('#tCrop')
        b = p.box("#cFrame i[data-c='lt']")
        f = p.box('#cFrame')
        p.drag(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2, f['width'] / 2, f['height'] / 4)
        r = p.js('crop.r')
        assert abs(r[0] - .5) < .03 and abs(r[1] - .25) < .03 and r[2:] == [1, 1], r
        p.click('#cYes')
        p.wait(700)
    kirpti()
    b = p.js('imArea')
    assert abs(b['w'] - a['w'] / 2) < .6 and abs(b['h'] - a['h'] * .75) < .6, (a, b)
    assert abs(b['x'] + b['w'] / 2 - a['x'] - a['w'] / 2) < .15, 'the right edge stays'
    assert abs(b['y'] - b['h'] / 2 - a['y'] + a['h'] / 2) < .15, 'the bottom edge stays'
    po, pries = ribos(tikrinti(p.gcode())), a
    assert po[0] >= pries['x'] - .2, po
    p.click('#tCrop')
    assert p.visible('#cAll')
    p.click('#cAll')
    p.wait(700)
    assert p.js('imArea') == a and p.gcode() == g0
    kirpti()
    p.click('#dOpen')
    p.click('#dUndo')
    p.wait(700)
    assert p.js('imArea') == a and p.gcode() == g0
    p.click('#tCrop')
    p.tab('ctl')
    p.tab('img')
    assert not p.visible('#cFrame'), 'another tab ends the crop'


def test_teksto_eilutes(pultas, png):
    """V 2027-01-02: tekstas po paveikslu - kelios eilutės, šriftas, lygiavimas; grįžus su Edit picture jie tie patys."""
    p = pultas
    p.picture(png)
    h0 = p.js('imArea.h')
    p.step(6)
    p.type_into('#imText', 'VIENA')
    p.wait(700)
    h1 = p.js('imArea.h')
    p.type_into('#imText', 'VIENA')
    p.page.keyboard.press('Enter')
    p.page.keyboard.type('du')
    p.wait(1000)
    h2 = p.js('imArea.h')
    eil = p.js("+$('#imTxtH').value")
    assert h1 - h0 > eil and abs(h2 - h1 - eil) < .2, (h0, h1, h2)
    assert p.text('#sv6') == 'VIENA +1'
    g = p.gcode()
    p.page.select_option('#imFont', 'monospace')
    p.wait(800)
    g2 = p.gcode()
    p.click("#imAl [data-a='right']")
    p.wait(800)
    g3 = p.gcode()
    tikrinti(g3)
    assert g != g2 != g3, 'the font and the alignment change the job'
    p.js("picKeep('x.nc');$('#imText').value='';$('#imFont').value='serif';alSet('#imAl','left')")
    p.js("picBack('x.nc')")
    p.wait(1200)
    assert p.js("[$('#imText').value,$('#imFont').value,alOf('#imAl')]") == ['VIENA\ndu', 'monospace', 'right']


def test_teksto_irankis(pultas):
    """V 2027-01-02: pieštuko T - tas pats langas: eilutės, šriftas, lygiavimas; Cancel nieko neprideda."""
    p = pultas
    p.tab('img')
    p.click('#imBlank')
    p.until('!!imBase')
    p.click("#dBar button[data-t='text']")
    x, y = p.mm('#imCv', 20, 35)
    p.drag(x, y, 60, 50)
    assert p.visible('#txIn')
    p.click('#txNo')
    p.wait(300)
    assert p.js('dObjs.length') == 0
    p.drag(x, y, 60, 50)
    p.type_into('#txIn', 'Ona')
    p.page.keyboard.press('Enter')
    p.page.keyboard.type('ir Jonas')
    p.page.select_option('#txFont', 'serif')
    p.click("#txAl [data-a='center']")
    p.click('#txYes')
    p.until('dObjs.length===1')
    assert p.js('[dObjs[0].str,dObjs[0].font,dObjs[0].al]') == ['Ona\nir Jonas', 'serif', 'center']
    p.wait(500)
    tikrinti(p.gcode())
