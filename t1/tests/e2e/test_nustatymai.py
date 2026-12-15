"""Settings: Wi-Fi, switches, materials, backup."""
import json

import pytest


def test_wifi_prijungimas(pultas, g):
    """Wi-Fi: sąraše tinklai be pasikartojimų; pasirinkus ir įvedus slaptažodį graveris gauna tinklą ir persikrauna."""
    p = pultas
    p.tab('set')
    p.click('#bWifi')
    p.until("document.querySelectorAll('#nets .net').length===3")
    assert not p.enabled('#wJoin')
    p.click('#nets .net:has-text("Kaimynas")')
    p.type_into('#wPass', 'bandymas 1')
    p.click('#wJoin')
    p.question('joins Kaimynas')
    p.yes()
    p.wait(600)
    k = [c for c in g.komandos if c.startswith(('$Sta', '$WiFi', '$Bye'))]
    assert [c.split('=')[0] for c in k] == ['$Sta/SSID', '$Sta/Password', '$WiFi/Mode', '$Bye']
    assert g.sta == {'SSID': 'Kaimynas', 'Password': 'bandymas 1'}


def test_wifi_zenklai_slaptazodyje(pultas, g):
    """Tinklo varde ir slaptažodyje ženklai ! ? ~ % ir lietuviškos raidės graverį pasiekia nepakitę, be atsitiktinių komandų."""
    p = pultas
    vardas, slapt = "Namų ~ tinklas!", " 100% ar?! ~á(š)*'#=;+ "
    g.tinklai = [(vardas, 80, '1')]
    p.tab('set')
    p.click('#bWifi')
    p.until("document.querySelectorAll('#nets .net').length===1")
    p.click('#nets .net')
    p.type_into('#wPass', slapt)
    g.realtime.clear()
    p.click('#wJoin')
    p.question('joins ' + vardas)
    assert g.sta == {'SSID': vardas, 'Password': slapt}
    assert g.realtime == []
    p.yes()


def test_wifi_savas_tinklas(pultas, g):
    """Graveriui dirbant savo tinkle, puslapis pats pasiūlo prisijungti prie namų Wi-Fi; „Skip“ įsimenamas."""
    p = pultas
    g.rezimas, g.ssid = 'AP', 'TinyLaser-0000'
    p.page.reload()
    p.page.wait_for_selector('#ovWifi.show')
    p.click('#wSkip')
    p.page.reload()
    p.ready()
    p.wait(500)
    assert not p.js("document.querySelector('#ovWifi').classList.contains('show')")


@pytest.mark.parametrize('jungiklis,raktas', [('#swPose', 'wifi_by_pose'), ('#swReset', 'reset_by_pose')])
def test_jungikliai(pultas, g, jungiklis, raktas):
    """Jungiklis įrašo reikšmę į graverį ir išsaugo config.yaml; perkrovus lieka."""
    p = pultas
    p.tab('set')
    assert p.on(jungiklis)
    p.click(jungiklis)
    p.toast('Saved')
    assert g.cfg[raktas] == 'false' and '$CD=config.yaml' in g.komandos
    p.page.reload()
    p.ready()
    p.wait(500)
    assert not p.on(jungiklis)


def test_frame_laps(pultas, g):
    """„Frame laps“ = 3: rėmelis apeinamas tris kartus; reikšmė lieka graveryje."""
    p = pultas
    p.tab('set')
    p.select('#uiLaps', '3')
    assert json.loads(g.flash['tinylaser-ui.json'])['laps'] == 3
    p.choose('kvadratas.nc')
    p.click("#modes button[data-m='beam']")
    p.click('#bFrame')
    p.until('!framing', timeout=40000)
    assert len(g.gauta('G1')) == 12


def test_medziagos_importas_eksportas(pultas, g, tmp_path):
    """Importas prideda medžiagas (netinkamus įrašus praleidžia), eksportas grąžina tas pačias."""
    p = pultas
    f = tmp_path / 'm.json'
    f.write_text(json.dumps([dict(name='Ąžuolas 4 mm', mode='threshold', feed=450, power=80, step=0.1), dict(name='bloga')]),
                 encoding='utf-8')
    p.tab('set')
    p.give_file('#matFile', f)
    p.toast('Imported 1 materials')
    assert [m['name'] for m in json.loads(g.flash['materials.json'])] == ['Ąžuolas 4 mm']
    with p.page.expect_download() as d:
        p.click('#matExp')
    assert json.loads(d.value.path().read_text(encoding='utf-8'))[0]['feed'] == 450


def test_blogas_importas(pultas, g, tmp_path):
    """Ne tas failas: „Import failed“, graveryje nieko nepakeista."""
    p = pultas
    f = tmp_path / 'm.json'
    f.write_text('{"a":1}')
    p.tab('set')
    p.give_file('#matFile', f)
    p.toast('Import failed')
    assert 'materials.json' not in g.flash


def test_sava_medziaga(pultas, g, png):
    """„Save as a material“ išsaugo pakeistas reikšmes nauju vardu ir ją galima pasirinkti."""
    p = pultas
    p.picture(png)
    p.step(5)
    p.type_into('#imPow', 33)
    p.page.once('dialog', lambda d: d.accept('Klevas 2 mm'))
    p.click('#imMat')
    p.toast('Material saved')
    m = json.loads(g.flash['materials.json'])[0]
    assert (m['mat'], m['power']) == ('Klevas 2 mm', 33)
    assert p.value('#imMatSel') == 'Klevas 2 mm'


def test_atsargine_kopija(pultas, g, tmp_path):
    """Atsarginė kopija: atsisiųsta ir po „Reset to defaults“ atkurta - nustatymai ir medžiagos tokie pat kaip prieš tai."""
    p = pultas
    g.flash['config.yaml'] += '# mano pakeitimas\n'
    g.flash['materials.json'] = json.dumps([dict(name='Mano', mode='threshold', feed=500, power=50)])
    p.page.reload()
    p.ready()
    p.wait(500)
    before = g.flash['config.yaml']
    p.tab('set')
    with p.page.expect_download() as d:
        p.click('#bkSave')
    f = tmp_path / 'k.json'
    d.value.save_as(f)
    p.click('#bkReset')
    p.question('Reset to defaults?')
    p.yes()
    p.toast('Done - restarting')
    assert '# mano' not in g.flash['config.yaml'] and json.loads(g.flash['materials.json']) == []
    p.until('!ws')
    p.until('ws&&ws.readyState===1', timeout=20000)
    p.ready()
    p.give_file('#bkFile', f)
    p.question('Restore the backup')
    p.yes()
    p.toast('Done - restarting')
    assert g.flash['config.yaml'] == before and json.loads(g.flash['materials.json'])[0]['name'] == 'Mano'


def test_kopija_i_kortele(pultas, g):
    """„Backup to SD“ įrašo kopiją, bet tarp darbų ji nerodoma; kai kopijos nėra, „Restore from SD“ tai pasako."""
    p = pultas
    p.tab('set')
    p.click('#bkSdLoad')
    p.toast('no tinylaser-backup.json')
    p.click('#bkSd')
    p.toast('Saved to the TF card')
    assert 'config' in json.loads(g.kortele['tinylaser-backup.json'])
    p.tab('files')
    p.wait(600)
    assert 'tinylaser-backup' not in p.text('#fList')


def test_svetima_kopija(pultas, g, tmp_path):
    """Ne TinyLaser kopija atmetama, graverio nustatymai nepaliesti."""
    p = pultas
    before = g.flash['config.yaml']
    f = tmp_path / 'k.json'
    f.write_text('{"kitas":"failas"}')
    p.tab('set')
    p.give_file('#bkFile', f)
    p.toast('not a TinyLaser backup')
    assert g.flash['config.yaml'] == before


def test_telemetrija(pultas, g):
    """Anoniminio skaitiklio jungiklis išjungia siuntimą graveryje."""
    p = pultas
    p.tab('set')
    p.until("document.querySelector('#swTele').classList.contains('on')")
    p.click('#swTele')
    p.until("!document.querySelector('#swTele').classList.contains('on')")
    assert g.tele is False
