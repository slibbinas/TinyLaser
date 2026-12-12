"""Phone: a 412 x 915 touch window; on level telefonas the phone's own Chrome."""
import pytest

from test_puslapis import SKIRTUKAI


@pytest.mark.parametrize('skirtukas', SKIRTUKAI)
def test_telpa(telefonas, skirtukas):
    """Telefone skirtukas telpa į ekrano plotį, nereikia slinkti į šoną."""
    p = telefonas
    p.tab(skirtukas)
    p.wait(700)
    w = p.js("[document.documentElement.scrollWidth,innerWidth]")
    assert w[0] <= w[1], 'puslapis %d px, ekranas %d px' % tuple(w)


@pytest.mark.parametrize('skirtukas', SKIRTUKAI)
def test_mygtukai_pirstui(telefonas, skirtukas):
    """Telefone mygtukai bent 32 px aukščio, kad pataikytų pirštas."""
    p = telefonas
    p.tab(skirtukas)
    p.wait(700)
    m = p.js("[...document.querySelectorAll('#p-%s button,.tabs button')].filter(b=>b.offsetWidth&&getComputedStyle(b).visibility!=='hidden')"
             ".map(b=>[b.id||b.getAttribute('aria-label')||b.title||b.textContent.trim().slice(0,20),Math.round(b.getBoundingClientRect().height)])"
             ".filter(b=>b[1]<32)" % skirtukas)
    assert m == [], 'per maži: %s' % m


def test_darbas_pirstu(telefonas, g):
    """Telefone: pasirinkti failą, Start, patvirtinti - darbas išdeginamas."""
    p = telefonas
    p.start('kvadratas.nc')
    p.until("!S.sd&&S.lastJob==='finished'", timeout=40000)
    assert g.darbai == ['kvadratas.nc']


def test_galva_pirstu(telefonas, g):
    """Telefone pirštu tempiant žymeklį galva nuvažiuoja, o puslapis neslenka."""
    p = telefonas
    x, y = p.mm('#jCv', 1, 1)
    s = p.js('scrollY')
    p.finger_drag(x, y, 120, -120)
    p.until('!handGoing&&S.x>5', timeout=20000)
    assert p.js('scrollY') == s


def test_slinkimas_pirstu(telefonas):
    """Telefone pirštu braukiant per piešinį puslapis slenka (piešinys nesulaiko piršto)."""
    p = telefonas
    b = p.page.locator('#jCv').bounding_box()
    s = p.js('scrollY')
    p.finger_drag(b['x'] + b['width'] * .6, b['y'] + b['height'] * .6, 0, -180, steps=15)
    p.wait(500)
    assert p.js('scrollY') > s + 50


def test_nuotrauka_telefone(telefonas, g, png):
    """Telefone paruošus nuotrauką, „Save and choose“ matomas ekrane neslenkant."""
    p = telefonas
    p.picture(png)
    p.shot('Paruošta nuotrauka')
    b = p.page.locator('#imSave').bounding_box()
    assert b and b['y'] + b['height'] <= p.js('innerHeight') + 1


def test_repeat_telefone(telefonas, g):
    """Telefone po darbo Start virsta „Repeat“ ir telpa į ekraną."""
    p = telefonas
    p.start('kvadratas.nc')
    p.until("!S.sd&&S.lastJob==='finished'", timeout=40000)
    p.wait(500)
    p.shot('Repeat telefone')
    b = p.page.locator('#bRun').bounding_box()
    assert p.text('#bRun') == 'Repeat' and p.enabled('#bRun') and b['height'] >= 32 and b['x'] + b['width'] <= p.js('innerWidth')
