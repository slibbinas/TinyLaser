# TinyLaser automatiniai testai (e2e)

Tikras graverio puslapis (`t1/web`) bandomas per Chrome be lango, tikra pelės, piršto ir klaviatūros įvestimi. Sandara perimta iš TinyMakerWiFi `tests/e2e`. Firmware dėl testų nekeičiamas.

Skirtumas nuo TinyMaker: netikras graveris yra atskiras serveris ([graveris.py](graveris.py)), o ne kodas pačiame puslapyje. Todėl bandomas ir ryšys: tikras HTTP ir WebSocket, kurį galima nutraukti, nutildyti ar paversti aliarmu. Graveris užrašo kiekvieną gautą komandą ir kiekvieną „išdegintą“ brūkšnį, ir testai tikrina būtent tai.

| Failas | Sritis |
|---|---|
| `test_rysys` | Keli langai, nutrūkęs ryšys per Home, Test fire ar tempimą, tylintis graveris, perkrovimas darbo viduryje |
| `test_valdymas` | Home, žingsniai, galvos tempimas, režimai Move / Beam / Calibrate, Frame, aliarmai |
| `test_darbai` | Start, Pause, Stop, ėjimai, medžiagos, netinkami failai, užraktai, istorija |
| `test_failai` | TF kortelės sąrašas, įkėlimas, trynimas |
| `test_vaizdas` | Visi vaizdo režimai, tvarka, SVG, piešimas, bandymo raštai; kiekvieno G-kodas tikrinamas |
| `test_nustatymai` | Wi-Fi, jungikliai, medžiagos, atsarginė kopija |
| `test_firmware` | Atnaujinimas: parašas, pakeistas failas, be interneto, iš failo |
| `test_puslapis` | Skirtukai, tema, statistika, konsolė, nuorodos, viešas demo |
| `test_telefonas` | Telefono dydžio langas |

## Paleidimas

```powershell
powershell -File t1\tests\e2e\run.ps1
```

| Ką paleisti | Komanda |
|---|---|
| Visas rinkinys (~10 min) | `run.ps1` |
| Viena sritis ar atvejis | `run.ps1 -Tik rysys` |
| Tikras graveris, tik skaitymas | `run.ps1 -Lygis gyvas` |
| Tikras telefonas, tik skaitymas | `run.ps1 -Lygis telefonas` |
| Kita puslapio versija | `run.ps1 -Web <aplankas su index.html ir img2gcode.js>` |
| Matyti naršyklę | `run.ps1 -Headed` |

Vienkartinis paruošimas: `python -m pip install pytest playwright pillow aiohttp` (Chrome naudojamas jau įdiegtas). Ataskaita - `t1/tests/e2e/ataskaita/index.html`, `run.ps1` ją atidaro pats. Netikrą graverį galima apžiūrėti ir ranka: `python t1/tests/e2e/graveris.py`.

## Tikras graveris: du užraktai

Lygiuose `gyvas` ir `telefonas` nieko nejudinama, nedeginama ir neįrašoma:

1. Iš puslapio išleidžiamos tik klausiančios komandos (sąrašas `LEIDZIAMA` faile [conftest.py](conftest.py)), visi HTTP įrašymai sustabdomi. Jei puslapis bando siųsti ką nors kita, tai neišsiunčiama ir atvejis nepraeina.
2. Atvejis, kuriam reikia netikro graverio (`g`), ten praleidžiamas. Jei graveris dirba, testai iškart sustoja.

## Taisyklės rašant atvejus

- **Veiksmas - tik įvestis** (`Pultas.click`, `drag`, `finger_drag`, `type_into` faile [pultas.py](pultas.py)). `js()` - tik skaityti, puslapio funkcijų nekviesti.
- Tikrinti, ką **gavo graveris** (`g.komandos`, `g.degimai`, `g.kortele`), ne tik ką rodo ekranas.
- Puslapio klaida ar klaida konsolėje = atvejis nepraėjo.
- `@pytest.mark.neparuostas` - graveris ką tik įjungtas (Alarm, be Home).
- Žinomas, bet netaisytas radinys - `@pytest.mark.xfail(reason='radinys N: ...')`. Pataisius ataskaita primins nuimti žymą.
- `docstring` - lietuviškai: tai ataskaitos eilutė.
- Pataisius klaidą puslapyje, pridėti atvejį, kuris su senu puslapiu (`-Web`) nepraeina.

## Ko šis rinkinys neaptinka

Firmware ir geležies klaidų: variklių, lazerio, jutiklio, TF kortelės, Wi-Fi, atminties. Netikras graveris elgiasi taip, kaip mes suprantame tikrą; jei supratome klaidingai, testas to nepastebės. Graverio judėjimą ir degimą tikrina V.
