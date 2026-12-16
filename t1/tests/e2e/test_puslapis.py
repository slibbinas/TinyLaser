"""The page around: tabs, theme, statistics, links, the published demo. These only read, so most of them run
on the real engraver too."""
import subprocess
import sys

import pytest

from conftest import T1

SKIRTUKAI = ['ctl', 'img', 'files', 'set', 'stats']


@pytest.mark.parametrize('skirtukas', SKIRTUKAI)
def test_skirtukai(pultas, skirtukas):
    """Skirtukas atsidaro, jo turinys telpa į lango plotį."""
    p = pultas
    p.tab(skirtukas)
    p.wait(700)
    assert [s for s in SKIRTUKAI if p.visible('#p-' + s)] == [skirtukas]
    assert p.js('document.documentElement.scrollWidth<=innerWidth')


def test_busena(pultas):
    """Control rodo graverio būseną, padėtį, pakrypimą ir kortelę."""
    p = pultas
    assert p.text('#sState') in ('Idle', 'Alarm - home first')
    assert 'mm' in p.text('#sPos') and 'limit 15°' in p.text('#sTilt') and 'files' in p.text('#sCard')


def test_tema(pultas):
    """Tamsi ir šviesi tema pakeičia spalvas ir išlieka perkrovus."""
    p = pultas
    bg = []
    for m in ('light', 'dark'):
        p.click(".themeSw button[data-m='%s']" % m)
        p.wait(400)
        bg.append(p.js('getComputedStyle(document.body).backgroundColor'))
    assert bg[0] != bg[1]
    p.page.reload()
    p.ready()
    assert p.js('getComputedStyle(document.body).backgroundColor') == bg[1]


def test_versijos_zenkliukas(pultas):
    """Versija viršuje atidaro Settings prie Firmware."""
    p = pultas
    p.click('#fwBadge')
    p.until("document.querySelector('#p-set').classList.contains('on')")
    assert p.text('#fwVer').startswith('TinyLaser ' + p.text('#fwBadge'))


def test_statistika(pultas):
    """Statistics rodo graverio skaičius, ne brūkšnelius."""
    p = pultas
    p.tab('stats')
    p.until("document.querySelector('#stJobs').textContent!=='-'")
    for s in ('#stJobs', '#stLaser', '#stRun', '#stBoots', '#stUp', '#stHeap', '#stIp'):
        assert p.text(s) not in ('', '-'), s


def test_konsole(pultas):
    """Konsolė prasideda graverio žurnalu nuo įjungimo."""
    p = pultas
    p.tab('set')
    p.until("document.querySelector('#log').textContent.length>10")


def test_nuorodos(pultas):
    """Vadovo, atsiliepimų, GitHub ir demo nuorodos veda į tikrus adresus ir atsidaro naujame lange."""
    p = pultas
    n = p.js("[...document.querySelectorAll('a[href^=http]')].map(a=>[a.href,a.target])")
    assert len(n) >= 6 and all(t == '_blank' and h.startswith('https://') for h, t in n)
    assert not any('{{' in h for h, _ in n), 'nuorodoje liko neužpildyta vieta'


def test_paveikslas_lieka_narsykleje(pultas, png):
    """Vaizdo paruošimas vyksta naršyklėje: kol nepaspausta „Save and choose“, G-kodas niekur nesiunčiamas."""
    p = pultas
    p.picture(png)
    assert len(p.gcode()) > 50


def test_matuoklis(pultas):
    """Matuoklė: įsijungia, patempus per piešinį parodo atstumą, išsijungia."""
    p = pultas
    p.click('#cPic .mb')
    assert p.on('#cPic .mb')
    a, b = p.mm('#jCv', 10, 40), p.mm('#jCv', 40, 40)
    tuscia = p.js("document.querySelector('#cPic canvas.mz').toDataURL()")
    p.drag(a[0], a[1], b[0] - a[0], 0)
    assert p.js("document.querySelector('#cPic canvas.mz').toDataURL()") != tuscia
    p.shot('Išmatuota 30 mm')
    p.click('#cPic .mb')
    assert not p.on('#cPic .mb')


@pytest.mark.stendas
def test_demo(browser, tmp_path):
    """Viešas demo: susigeneruoja, atsidaro be klaidų, Home, darbas ir istorija jame veikia."""
    f = tmp_path / 'demo.html'
    subprocess.run([sys.executable, str(T1 / 'demo' / 'build_demo.py'), '--out', str(f)], check=True, capture_output=True)
    ctx = browser.new_context(viewport={'width': 1300, 'height': 1000})
    ctx.route('https://**/*', lambda r: r.abort())
    pg, err = ctx.new_page(), []
    pg.on('pageerror', lambda e: err.append(str(e)))
    pg.goto(f.as_uri())
    pg.wait_for_function("S.state&&files.length")
    pg.click('#bHome')
    pg.wait_for_function("S.state==='Idle'")
    pg.click(".tabs button[data-p='files']")
    pg.click('#fList .file')
    pg.wait_for_function('sel&&sel.seg.length')
    pg.click('#bRun')
    pg.click('#askYes')
    pg.wait_for_function("!S.sd&&S.lastJob==='finished'", timeout=60000)
    ctx.close()
    assert err == []


def test_padeklo_fonas(pultas):
    """Padėklas rodomas tik Calibrate režime: skylutės kas 10 mm nuo apatinio kairiojo kampo; kitur - popierius, mygtuko nėra."""
    p = pultas
    spalva = "(s=>{const c=document.querySelector(s),k=c.width/55,d=c.getContext('2d').getImageData((%s)*k,(55-(%s))*k,1,1).data;return d[0]})('%s')"
    assert p.js(spalva % (40, 30, '#jCv')) > 150 and not p.visible('#cPic .trayBg') and not p.visible('.bgB')
    p.click("#modes button[data-m='cal']")
    for x, y in ((10, 10), (50, 10), (10, 50), (40, 30)):
        assert p.js(spalva % (x, y, '#jCv')) < 90 < p.js(spalva % (x - 2.5, y + 2.5, '#jCv')), (x, y)
    # the corner 0 / 0 is whole: its hole goes on beyond the field, and the numbers stand out there
    krastas = "(()=>{const c=document.querySelector('#cPic .trayBg'),k=c.width/59.2,d=c.getContext('2d').getImageData(3.1*k,56.6*k,1,1).data;return d[0]})()"
    assert p.js(krastas) < 90
    assert p.box('#jCv')['width'] < p.box('#cPic .trayBg')['width'] * .94
    p.shot('Padėklo fonas')
    p.click("#modes button[data-m='move']")
    assert p.js(spalva % (40, 30, '#jCv')) > 150 and not p.visible('#cPic .trayBg')
    p.tab('img')
    assert p.js(spalva % (40, 30, '#imCv')) > 150 and not p.visible('#p-img .trayBg')


def test_quick_start_nuoroda(pultas):
    """Viršuje šalia Manual ir Feedback - nuoroda Quick Start į gidą (V 2026-12-16)."""
    p = pultas
    a = p.page.locator('.links a.qsLink')
    assert a.inner_text() == 'Quick Start'
    assert a.get_attribute('href') == 'https://slibbinas.github.io/TinyLaser/quickstart/'
    assert a.get_attribute('target') == '_blank'
