"""Builds the TinyLaser user manual: docs/manual/index.html from body.html + style.css (the TinyMakerWiFi manual
look), with the version from t1/t1.ini and the pictures from docs/img copied to docs/manual/images.

    python docs/manual/build_manual.py            -> docs/manual/index.html
    python docs/manual/build_manual.py --out DIR  -> DIR/index.html + DIR/images (gh-pages manual/)
"""
import argparse
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
IMAGES = ["t1-pro.webp", "control.png", "image.png", "files.png", "settings.png", "statistics.png", "flasher.png", "calibration-grid.jpg"]

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TinyLaser - User Manual</title>
<meta name="description" content="Install and use TinyLaser, the open firmware for the Hanboost T1 / T1 Pro laser engraver: Wi-Fi, framing, picture to job, materials, cutting, updates.">
<meta property="og:type" content="website">
<meta property="og:site_name" content="TinyLaser">
<meta property="og:title" content="TinyLaser - User Manual">
<meta property="og:url" content="https://slibbinas.github.io/TinyLaser/manual/">
<link rel="canonical" href="https://slibbinas.github.io/TinyLaser/manual/">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><path d='M12.2 7.9a5.6 5.6 0 0 1 7.6 0' fill='none' stroke='%234da3ff' stroke-width='1.8' stroke-linecap='round'/><rect x='10.8' y='10.3' width='10.4' height='4' rx='1' fill='%23e8720c'/><path d='M16 14v10' stroke='%237db2ff' stroke-width='1.6' stroke-linecap='round'/><rect x='9' y='24' width='14' height='2.4' rx='1' fill='%23e8720c'/></svg>">
{style}
</head>
<body>
<script>
// Light by default; ?theme=dark (the engraver page's Manual link) opens dark to match it.
(function(){{try{{var p=new URLSearchParams(location.search).get('theme');var t=(p==='light'||p==='dark')?p:localStorage.getItem('tlTheme');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();
function tlWireSw(){{var sw=document.querySelector('.themeSw');if(!sw)return;function mode(){{var d=document.documentElement.getAttribute('data-theme');return d==='light'||d==='dark'?d:'system';}}function mark(){{var m=mode();sw.querySelectorAll('button').forEach(function(b){{b.setAttribute('aria-pressed',String(b.dataset.m===m));}});}}sw.addEventListener('click',function(e){{var b=e.target.closest('button[data-m]');if(!b)return;var m=b.dataset.m;if(m==='system'){{document.documentElement.removeAttribute('data-theme');try{{localStorage.removeItem('tlTheme');}}catch(_){{}}}}else{{document.documentElement.setAttribute('data-theme',m);try{{localStorage.setItem('tlTheme',m);}}catch(_){{}}}}mark();}});mark();}}
window.addEventListener('DOMContentLoaded',tlWireSw);
</script>
<div class="frame">
<div class="topBar">
  <p style="margin:0" class="tmcrumb"><a href="https://github.com/slibbinas/TinyLaser">TinyLaser</a> &rsaquo; Manual</p>
  <div class="themeSw" role="group" aria-label="Theme"><button data-m="system" title="System" aria-label="System theme"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/></svg></button><button data-m="light" title="Light" aria-label="Light theme"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.2"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8"/></svg></button><button data-m="dark" title="Dark" aria-label="Dark theme"><svg viewBox="0 0 24 24"><path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a6.6 6.6 0 0 0 9.8 9.8z"/></svg></button></div>
</div>
"""

TAIL = """</div>
<p class="tmclose" hidden><a href="#" onclick="window.close();return false;">Close</a></p>
<script>/* Opened from the engraver's own page (a local address): a Close link, and the crumb leads back to it. */
(function(){{try{{var h=document.referrer?new URL(document.referrer).hostname:"";var lan=/^(10\\.|192\\.168\\.|172\\.(1[6-9]|2\\d|3[01])\\.|127\\.)/.test(h)||/\\.local$/.test(h);if(!lan)return;document.querySelectorAll(".tmclose").forEach(function(e){{e.hidden=false;}});var a=document.querySelector(".tmcrumb a");if(a){{var o=new URL(document.referrer).origin+"/";a.textContent="Engraver";a.href=o;a.title="Back to the engraver page";}}}}catch(e){{}}}})();</script>
<footer>
  <p>TinyLaser · User Manual · v{version} · by Viktoras Šidlauskas · <a href="https://github.com/slibbinas/TinyLaser">github.com/slibbinas/TinyLaser</a><br>
  Built on <a href="https://github.com/bdring/FluidNC">FluidNC</a>. GPL-3.0. Not affiliated with Hanboost.</p>
</footer>
</body>
</html>
"""


def version():
    m = re.search(r'TINYLASER_VERSION=\\"([0-9.]+)\\"', (ROOT / "t1" / "t1.ini").read_text(encoding="utf-8"))
    return m.group(1)


def build(out):
    v = version()
    style = (HERE / "style.css").read_text(encoding="utf-8")
    body = (HERE / "body.html").read_text(encoding="utf-8").replace("{{VERSION}}", v)
    html = HEAD.format(style=style) + body + TAIL.format(version=v)
    for bad in ("—", "–", "&mdash;", "&ndash;"):
        assert bad not in html, "long dash in the manual: " + bad
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8", newline="\n")
    (out / "images").mkdir(exist_ok=True)
    for name in IMAGES:
        shutil.copyfile(ROOT / "docs" / "img" / name, out / "images" / name)
    return out / "index.html"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE)
    print(build(ap.parse_args().out))
