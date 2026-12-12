"""Files: the TF card list, upload, removing a file."""
import failai

KRYZIUKAS = '#fList .file:has(.n:text-is("kvadratas.nc")) .x'


def test_sarasas(pultas):
    """Sąraše matomi kortelės failai ir laisva vieta."""
    p = pultas
    p.tab('files')
    p.until("document.querySelectorAll('#fList .file').length>0")
    assert 'used' in p.text('#fFree')
    assert p.js("files.length") == int(p.text('#sCard').split()[0])


def test_lapavimas(pultas, g):
    """Daugiau nei 8 failai: lapuojama, mygtukai pirmame ir paskutiniame lape užgęsta."""
    p = pultas
    for i in range(20):
        g.kortele['darbas-%02d.nc' % i] = failai.eilutes(5, 5, 5, 2)
    p.tab('files')
    p.until("document.querySelector('#fList .pager')")
    f = '#fList .pager '
    assert p.text(f + 'span') == '1 / 4' and not p.enabled(f + 'button:first-child')
    for _ in range(3):
        p.click(f + 'button:last-child')
    assert p.text(f + 'span') == '4 / 4' and not p.enabled(f + 'button:last-child')


def test_ikelimas(pultas, g, tmp_path):
    """Upload įrašo failą į kortelę nepakeistą ir atidaro jį Control."""
    p = pultas
    t = failai.eilutes(1, 2, 3, 4)
    f = tmp_path / 'naujas darbas.nc'
    f.write_bytes(t.encode())
    p.tab('files')
    p.give_file('#upFile', f)
    p.until("sel&&document.querySelector('#p-ctl').classList.contains('on')")
    assert g.kortele['naujas darbas.nc'] == t
    assert p.text('#jName') == 'naujas darbas.nc'


def test_ikelimas_nepavyko(pultas, g, tmp_path):
    """Kortelei atmetus įrašymą, parašoma „Upload failed“."""
    p = pultas
    f = tmp_path / 'x.nc'
    f.write_text('G21\n')
    g.atsisakyti = {'/sd/': 507}
    p.tab('files')
    p.give_file('#upFile', f)
    p.toast('Upload failed (507)')


def test_trynimas(pultas, g):
    """✕ paklausia; „Cancel“ palieka, „Delete“ ištrina tik tą failą."""
    p = pultas
    kiti = sorted(set(g.kortele) - {'kvadratas.nc'})
    p.tab('files')
    p.click(KRYZIUKAS)
    p.question('kvadratas.nc?')
    p.no()
    assert 'kvadratas.nc' in g.kortele
    p.click(KRYZIUKAS)
    p.question('kvadratas.nc?')
    p.yes()
    p.until("!files.some(f=>f.name==='kvadratas.nc')")
    assert sorted(g.kortele) == kiti


def test_istrintas_pasirinktas(pultas, g):
    """Ištrynus pasirinktą failą, Control jo nebesiūlo paleisti."""
    p = pultas
    p.choose('kvadratas.nc')
    p.tab('files')
    p.click(KRYZIUKAS)
    p.question('kvadratas.nc?')
    p.yes()
    p.until("!sel")
    p.tab('ctl')
    p.wait(300)
    assert p.text('#jName') == 'No file chosen' and not p.enabled('#bRun')


def test_kortele_neskaitoma(pultas, g):
    """Kortelei neatsakant, parašoma „TF card not readable“; vėl atsiradusi perskaitoma su „Refresh“."""
    p = pultas
    g.atsisakyti = {'/upload': 500}
    p.tab('files')
    p.until("document.querySelector('#fList').textContent.includes('not readable')")
    g.atsisakyti = {}
    p.click('#bReload')
    p.until("document.querySelectorAll('#fList .file').length>0")
