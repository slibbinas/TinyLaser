"""Firmware update from the browser: the signed manifest, the hash, a refusal, no internet, a file."""
import failai


def beta(p):
    p.tab('set')
    p.click("#fwCh button[data-c='beta']")
    p.until("fwState.latest==='9.9.9'")


def diegti(p):
    p.click('#fwInstLatest')
    p.question('Install 9.9.9')
    p.yes()


def zinute(p, t):
    p.until("document.querySelector('#fwMsg').textContent.includes('%s')" % t)


def test_naujausia(pultas, g):
    """Stable kanale ta pati versija: „up to date“, diegti nesiūloma."""
    p = pultas
    p.tab('set')
    zinute(p, 'up to date')
    assert not p.enabled('#fwInstLatest')


def test_diegimas(pultas, g):
    """Beta 9.9.9: parašas patikrinamas, failas nusiunčiamas nepakeistas, graveris ir puslapis persikrauna, parašoma „Updated“."""
    p = pultas
    beta(p)
    diegti(p)
    p.page.wait_for_function("document.querySelector('#toast').textContent.includes('Updated: TinyLaser')", timeout=30000)
    assert [(d, w[0]) for d, w in g.idiegta] == [(failai.FW, '9.9.9')]
    assert p.text('#fwBadge') == '9.9.9'
    p.ready()


def test_blogas_parasas(pultas, g):
    """Svetimas parašas: graveris atmeta dar prieš siuntimą, į jį nieko nerašoma."""
    p = pultas
    p.github.files['update-beta.json'] = failai.manifestas('9.9.9', sig='SVETIMAS')
    beta(p)
    diegti(p)
    zinute(p, 'signature does not match')
    assert g.idiegta == [] and g.http == []
    assert p.enabled('#fwInstLatest')


def test_pakeistas_failas(pultas, g):
    """Atsiųstas failas ne tas, kuris pasirašytas: graveris jo neįdiegia, versija lieka sena."""
    p = pultas
    p.github.files['firmware-9.9.9.bin'] = failai.FW + b'x'
    beta(p)
    diegti(p)
    zinute(p, 'refused')
    assert g.idiegta == []


def test_be_interneto(pultas, g):
    """Be interneto: parašoma, kad GitHub nepasiekiamas, puslapis veikia toliau."""
    p = pultas
    p.github.offline = True
    p.tab('set')
    p.click("#fwCh button[data-c='beta']")
    zinute(p, 'cannot reach GitHub')


def test_is_failo(pultas, g, tmp_path):
    """„Update from file“: failas nusiunčiamas nepakeistas, puslapis palaukia graverio ir persikrauna."""
    p = pultas
    f = tmp_path / 'firmware.bin'
    f.write_bytes(failai.FW)
    p.tab('set')
    p.give_file('#fwFile', f)
    p.question('Install firmware.bin?')
    with p.page.expect_navigation(timeout=30000):
        p.yes()
    p.ready()
    assert g.idiegta[0][0] == failai.FW


def test_per_darba_negalima(pultas, g):
    """Darbui einant atnaujinti negalima."""
    p = pultas
    beta(p)
    p.start('ilgas.nc')
    p.until('S.sd', timeout=20000)
    p.tab('set')
    p.wait(400)
    assert not p.enabled('#fwInstLatest') and not p.enabled('#bFw')
