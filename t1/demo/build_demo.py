#!/usr/bin/env python3
"""Builds the TinyLaser live demo (after TinyMakerWiFi scripts/dev/build_demo.py): the real web page
(t1/web/index.html with its scripts inlined) plus demo_shim.js, a pretend engraver in the browser.

    python t1/demo/build_demo.py                 # -> .pio/demo/index.html
    python t1/demo/build_demo.py --out FILE      # anywhere else (the HanboostT1Pro plan keeps a copy)

t1/release.py publishes it to gh-pages as https://slibbinas.github.io/TinyLaser/demo/ with every release.
"""
import argparse
import base64
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WEB = ROOT / "t1" / "web"

BANNER = ('<div style="position:sticky;top:0;z-index:50;background:#7a3d00;color:#fff;font:600 13px system-ui,sans-serif;'
          'padding:7px 10px;text-align:center">LIVE DEMO - the real TinyLaser web page with a pretend engraver in your browser. '
          'Start with &#8962; Home. <a href="https://github.com/slibbinas/TinyLaser" target="_blank" rel="noopener" '
          'style="color:#ffd9b0">GitHub</a></div>\n')


def build(out):
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for js in sorted(WEB.glob("*.js")):
        html = html.replace(f'<script src="{js.name}"></script>', "<script>" + js.read_text(encoding="utf-8") + "</script>")
    ver = re.search(r'TINYLASER_VERSION=\\"([^"\\]+)', (ROOT / "t1" / "t1.ini").read_text(encoding="utf-8")).group(1)
    html = html.replace("{{TINYLASER_VERSION}}", ver)
    cfg = (ROOT / "t1" / "data" / "config.yaml").read_text(encoding="utf-8")
    html = html.replace("{{TINYLASER_CONFIG}}", cfg.replace("&", "&amp;").replace("<", "&lt;"))
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(HERE.glob("*.nc"))}
    shim = (HERE / "demo_shim.js").read_text(encoding="utf-8").replace("__FILES__", json.dumps(files)).replace("__VERSION__", ver)
    # a sample picture is already in Image, so modes, sliders and drawing can be tried at once
    pic = base64.b64encode((HERE / "sample.png").read_bytes()).decode()
    sample = ("<script>addEventListener('load',function go(){if(!document.querySelector('#imStep').value){setTimeout(go,100);return}"
              "const im=new Image();im.onload=()=>{const c=document.createElement('canvas');c.width=im.naturalWidth;c.height=im.naturalHeight;"
              "c.getContext('2d').drawImage(im,0,0);imSetBase(c);$('#imW').value=45;$('#imName').value='sample.nc';imRun()};"
              "im.src='data:image/png;base64," + pic + "'})</script>\n")
    html = html.replace("<body>\n", "<body>\n<script>\n" + shim + "</script>\n" + sample + BANNER, 1)
    html = html.replace("<title>TinyLaser</title>", "<title>TinyLaser - live demo</title>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / ".pio" / "demo" / "index.html")
    p = build(ap.parse_args().out)
    print(f"{p} {p.stat().st_size} B")
