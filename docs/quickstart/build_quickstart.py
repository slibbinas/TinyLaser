"""Builds docs/quickstart/index.html: the one-page TinyLaser Quick Start with ten black and white drawings.

The drawings are SVG, drawn from photos of a real T1 Pro (2026-12-16) and the TinyLaser web page.
Every step links to its section of the User Manual, which holds the details.
Run: python docs/quickstart/build_quickstart.py
"""
import pathlib

import qrcode
import qrcode.image.svg

HERE = pathlib.Path(__file__).parent
MANUAL = "https://slibbinas.github.io/TinyLaser/manual/"
DEMO = "https://slibbinas.github.io/TinyLaser/demo/"
FLASHER = "https://flash.tinyowllabs.com/tinylaser"

# Which way "Pick Wi-Fi by tilting" leans for its own network, seen from the front (degrees, minus = to the left;
# V checked on a T1 Pro 2026-12-16: to the left).
AP_TILT = -12


def svg(body):
    return f'<svg viewBox="0 4 400 182" role="img">{body}</svg>'


def front(x, y, s=1.0, rot=0):
    """The engraver from the front: frame, big window with the gantry and the head, the bar below it."""
    r = f" rotate({rot} 60 120)" if rot else ""
    return (f'<g transform="translate({x} {y}) scale({s}){r}">'
            '<rect class="g" x="0" y="0" width="120" height="120" rx="4"/>'
            '<rect class="w" x="14" y="9" width="86" height="82" rx="1"/>'
            '<line class="l" x1="14" y1="30" x2="100" y2="30" style="stroke-width:2"/>'
            '<rect class="hl" x="50" y="30" width="12" height="26" rx="2"/>'
            '<rect class="w" x="14" y="94" width="86" height="18" rx="1"/></g>')


def beep(cx, y, kind, label):
    if kind == "long":
        arcs = f'<path class="l" d="M{cx-48} {y} q48 -22 96 0"/>'
    else:
        arcs = "".join(f'<path class="l" d="M{c-17} {y} q17 -12 34 0"/>' for c in (cx - 22, cx + 22))
    return arcs + f'<text class="tb" x="{cx}" y="{y-18}" text-anchor="middle">{label}</text>'


def phone(x, y, body, s=1.0):
    return (f'<g transform="translate({x} {y}) scale({s})">'
            '<rect class="g" x="0" y="0" width="104" height="176" rx="14"/>'
            '<rect class="w" x="8" y="14" width="88" height="148" rx="3"/>' + body + '</g>')


def laptop(x, y, w, h, body):
    return (f'<g transform="translate({x} {y})">'
            f'<rect class="g" x="0" y="0" width="{w}" height="{h}" rx="6"/>'
            f'<rect class="w" x="8" y="8" width="{w-16}" height="{h-16}" rx="2"/>'
            f'<path class="w" d="M-14 {h+2} H{w+14} l-10 9 H-4 Z"/>' + body + '</g>')


def button(x, y, w, h, text, dark=True, size=None):
    st = f' style="font-size:{size}px"' if size else ""
    cls = "hl" if dark else "w"
    tcls = "tb inv" if dark else "tb"
    return (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{min(h/2, 5)}"/>'
            f'<text class="{tcls}" x="{x+w/2}" y="{y+h/2+3.5}" text-anchor="middle"{st}>{text}</text>')


def arrow(x1, y1, x2, y2):
    return f'<path class="arr" d="M{x1} {y1} L{x2} {y2}"/>'


def wifi(cx, cy, crossed=False):
    s = (f'<g class="l"><path d="M{cx-17} {cy-12} c10 -12 24 -12 34 0"/><path d="M{cx-11} {cy-6} c6 -7 16 -7 22 0"/>'
         f'<circle cx="{cx}" cy="{cy}" r="2"/></g>')
    if crossed:
        s += f'<line class="l" x1="{cx-18}" y1="{cy+4}" x2="{cx+18}" y2="{cy-26}"/>'
    return s


def doc(x, y, label):
    return (f'<path class="w" d="M{x} {y} h24 l10 10 v40 h-34 Z"/><path class="l" d="M{x+24} {y} v10 h10"/>'
            f'<text class="tb" x="{x+17}" y="{y+34}" text-anchor="middle">{label}</text>')


def page_tabs(x, y, w, n=5, sel=0):
    g = 3
    bw = (w - g * (n - 1)) / n
    return "".join(f'<rect class="{"hl" if i == sel else "w"}" x="{x+i*(bw+g):.1f}" y="{y}" width="{bw:.1f}" height="10" rx="2"/>'
                   for i in range(n))


# 1 - the two cables, drawn from the side of a real T1 Pro: vents, the tab, the port plate and the switch
vents = "".join(f'<line x1="{32.5+i*8.4:.1f}" y1="{yy}" x2="{32.5+i*8.4:.1f}" y2="{yy+7}"/>'
                for i in range(11) for yy in [78 + (i % 2) * 5 + k * 13 for k in range(5)] if yy + 7 <= 135)
S1 = svg(
    '<path class="g" d="M10 174 V48 a14 14 0 0 1 14 -14 H147 a3 3 0 0 1 3 3 V171 a3 3 0 0 1 -3 3 Z"/>'
    f'<g class="l" style="stroke-width:3.2">{vents}</g>'
    '<rect class="g" x="126" y="54" width="25" height="21" rx="2"/>'
    '<rect class="w" x="127" y="85" width="18" height="37" rx="2"/>'
    '<rect class="hl" x="131" y="90" width="4.5" height="11" rx="2"/><rect class="hl" x="131" y="106" width="4.5" height="11" rx="2"/>'
    '<rect class="w" x="124" y="130" width="12" height="23" rx="2"/><rect class="hl" x="127" y="133" width="6" height="17" rx="3"/>'
    '<text class="t" x="119" y="139" text-anchor="end">ON</text>'
    '<circle class="l" cx="136" cy="103" r="25" style="stroke-width:2"/>'
    '<line class="l" x1="148" y1="81" x2="232" y2="33" style="stroke-width:1.6"/>'
    '<line class="l" x1="148" y1="125" x2="232" y2="177" style="stroke-width:1.6"/>'
    '<circle class="w" cx="255" cy="105" r="75"/>'
    '<rect class="g" x="226" y="46" width="58" height="118" rx="5"/>'
    '<path class="l" d="M249 68 C285 68 300 40 340 42"/>'
    '<path class="l" d="M249 144 C285 144 305 166 352 166"/>'
    '<rect class="hl" x="231" y="62" width="18" height="38" rx="6"/><rect class="hl" x="231" y="112" width="18" height="38" rx="6"/>'
    '<rect class="w" x="262" y="76" width="16" height="10" rx="1"/><line class="l" x1="259" y1="89" x2="281" y2="89"/>'
    '<path class="d" d="M273 112 l-8 13 h6 l-4 12 l10 -15 h-6 l4 -10z"/>'
    '<rect class="w" x="342" y="20" width="50" height="32" rx="3"/><path class="w" d="M334 56 h66 l-5 6 h-56z"/>'
    '<rect class="g" x="352" y="150" width="34" height="32" rx="4"/>'
    '<line class="l" x1="386" y1="158" x2="396" y2="158"/><line class="l" x1="386" y1="174" x2="396" y2="174"/>'
    '<text class="tb" x="344" y="78">DATA</text><text class="t" x="344" y="90">computer</text>'
    '<text class="tb" x="344" y="132">POWER</text><text class="t" x="344" y="144">5 V / 2 A</text>')

# 2 - back up: the flasher in Chrome or Edge, Connect, Back up, two files to keep
FL_BAR = ('<rect class="w" x="16" y="16" width="198" height="15" rx="7"/>'
          '<text class="t" x="24" y="27" style="font-size:8.5px">flash.tinyowllabs.com/tinylaser</text>')


def fl_tabs(sel):
    return "".join(button(22 + i * 64, 62, 60, 15, t, i == sel, 8.5) for i, t in enumerate(("Back up", "Install", "Restore")))


S2 = svg(
    laptop(20, 16, 230, 138,
           FL_BAR + button(22, 38, 56, 16, "Connect", True, 9)
           + '<text class="t" x="84" y="50" style="font-size:8.5px">USB CH340 &#10003;</text>'
           + fl_tabs(0) + button(22, 90, 90, 20, "Back up", True, 10))
    + arrow(268, 90, 298, 90)
    + doc(304, 50, ".bin") + doc(346, 58, ".json")
    + '<text class="tb" x="346" y="136" text-anchor="middle">KEEP BOTH</text>'
    + '<text class="t" x="346" y="150" text-anchor="middle">the only way back</text>')

# 3 - install: Install tab, Stable, progress; the engraver restarts with one long beep
S3 = svg(
    laptop(20, 16, 230, 138,
           FL_BAR + '<text class="t" x="22" y="50" style="font-size:8.5px">USB CH340 &#10003; connected</text>'
           + fl_tabs(1)
           + '<circle class="hl" cx="28" cy="92" r="4"/><text class="t" x="36" y="95">Stable</text>'
           + button(118, 84, 90, 17, "Install", True, 9.5)
           + '<rect class="w" x="22" y="108" width="186" height="10" rx="5"/><rect class="hl" x="22" y="108" width="120" height="10" rx="5"/>')
    + arrow(266, 110, 290, 110)
    + front(296, 70, 0.8)
    + beep(344, 58, "long", "one long beep"))

# 4 - join the engraver's own network
S4 = svg(
    phone(40, 7,
          '<text class="tb" x="14" y="30">Wi-Fi</text><line class="l" x1="8" y1="38" x2="96" y2="38"/>'
          '<rect class="hl" x="10" y="44" width="84" height="20" rx="3"/>'
          '<text class="tb inv" x="13" y="58" style="font-size:8.6px">TinyLaser-XXXX</text>'
          '<rect class="w" x="10" y="70" width="84" height="18" rx="3"/><text class="t" x="16" y="83">Password</text>'
          '<text class="tb" x="16" y="104">12345678</text><line class="l" x1="16" y1="108" x2="88" y2="108"/>'
          '<rect class="w" x="10" y="120" width="84" height="16" rx="3"/><rect class="w" x="10" y="142" width="84" height="16" rx="3"/>')
    + wifi(181, 112)
    + front(232, 62)
    + beep(292, 42, "long", "one long beep"))

# 5 - the page asks for the home network by itself (also: Settings - Wi-Fi - Change network)
S5 = svg(
    phone(40, 7,
          '<text class="tb" x="14" y="30" style="font-size:9.5px">Connect to</text>'
          '<text class="tb" x="14" y="42" style="font-size:9.5px">your Wi-Fi</text>'
          '<rect class="hl" x="10" y="50" width="84" height="18" rx="3"/><text class="tb inv" x="15" y="62" style="font-size:9.5px">Home Wi-Fi</text>'
          '<rect class="w" x="10" y="72" width="84" height="16" rx="3"/><rect class="w" x="10" y="92" width="84" height="16" rx="3"/>'
          '<rect class="w" x="10" y="114" width="84" height="18" rx="3"/><text class="t" x="16" y="127">Password</text>'
          + button(10, 138, 84, 18, "Connect", True, 10))
    + arrow(160, 112, 214, 112)
    + front(232, 62)
    + beep(292, 42, "two", "two beeps"))

# 6 - something went wrong: three ways back
S6 = svg(
    front(30, 66, 0.58)
    + wifi(65, 46, crossed=True)
    + '<text class="tb" x="65" y="152" text-anchor="middle">no home Wi-Fi</text>'
    + '<text class="t" x="65" y="165" text-anchor="middle">own network</text>'
    + front(165, 66, 0.58, AP_TILT)
    + '<line class="l" x1="150" y1="136" x2="250" y2="136"/>'
    + f'<path class="arr" d="M{200 + (-40 if AP_TILT > 0 else 40)} 48 q{12 if AP_TILT > 0 else -12} -18 {36 if AP_TILT > 0 else -36} -20"/>'
    + '<text class="tb" x="200" y="152" text-anchor="middle">on, tilted left</text>'
    + '<text class="t" x="200" y="165" text-anchor="middle">own network</text>'
    + '<rect class="g" x="290" y="88" width="90" height="44" rx="4"/><rect class="hl" x="290" y="124" width="90" height="8" rx="2"/>'
    + '<line class="l" x1="280" y1="136" x2="390" y2="136"/>'
    + '<text class="t" x="335" y="114" text-anchor="middle">front down</text>'
    + '<text class="tb" x="335" y="58" text-anchor="middle">&#215; 10 beeps</text>'
    + '<text class="tb" x="335" y="152" text-anchor="middle">on, front down</text>'
    + '<text class="t" x="335" y="165" text-anchor="middle">settings erased</text>')

# 7 - open the page from a computer or a phone
S7 = svg(
    laptop(24, 18, 220, 132,
           '<rect class="hl" x="16" y="16" width="120" height="15" rx="7"/>'
           '<text class="tb inv" x="24" y="27" style="font-size:9px">tinylaser.local</text>'
           + page_tabs(16, 38, 188)
           + '<rect class="w" x="16" y="54" width="74" height="62" rx="2"/><rect class="w" x="96" y="54" width="108" height="62" rx="2"/>'
           '<path class="l" d="M96 85 H204 M150 54 V116" style="stroke-width:1;stroke-dasharray:2 3"/>')
    + phone(288, 7,
            '<rect class="hl" x="12" y="20" width="80" height="14" rx="7"/>'
            '<text class="tb inv" x="52" y="30" text-anchor="middle" style="font-size:8.5px">tinylaser.local</text>'
            + page_tabs(12, 40, 80)
            + '<rect class="w" x="12" y="56" width="80" height="80" rx="2"/>'
            '<path class="l" d="M12 96 H92 M52 56 V136" style="stroke-width:1;stroke-dasharray:2 3"/>'))

# 8 - Home, then the Settings to check
S8 = svg(
    phone(20, 7,
          '<text class="t" x="14" y="30">State</text><text class="tb" x="14" y="42">Not homed</text>'
          + button(12, 50, 80, 20, "&#8962; Home", True, 10.5)
          + '<line class="l" x1="8" y1="80" x2="96" y2="80"/>'
          '<circle class="w" cx="20" cy="94" r="6"/><text class="tb" x="20" y="97" text-anchor="middle" style="font-size:8px">1</text>'
          '<text class="tb" x="30" y="97" style="font-size:7.6px">Head and beam</text>'
          '<circle class="w" cx="20" cy="116" r="6"/><text class="tb" x="20" y="119" text-anchor="middle" style="font-size:8px">2</text>'
          '<text class="tb" x="30" y="119" style="font-size:8.5px">Job</text>')
    + '<rect class="w" x="150" y="40" width="100" height="100"/>'
    + '<path class="l" d="M150 90 H250 M200 40 V140" style="stroke-width:1;stroke-dasharray:2 3"/>'
    + '<circle class="hl" cx="212" cy="74" r="6"/>' + arrow(206, 80, 160, 127)
    + '<circle class="hl" cx="154" cy="136" r="4"/><text class="tb" x="150" y="156">0 / 0</text>'
    + '<text class="t" x="200" y="32" text-anchor="middle">55 x 55 mm</text>'
    + '<rect class="w" x="272" y="30" width="118" height="128" rx="6"/>'
    + '<text class="tb" x="282" y="48">Settings</text>'
    + '<text class="t" x="282" y="70">Auto home</text><rect class="hl" x="356" y="61" width="24" height="12" rx="6"/>'
    + '<circle cx="374" cy="67" r="4" style="fill:#fff"/>'
    + '<text class="t" x="282" y="94">Frame laps</text><rect class="w" x="360" y="84" width="20" height="14" rx="3"/>'
    + '<text class="tb" x="370" y="95" text-anchor="middle">1</text>'
    + '<text class="t" x="282" y="118">Firmware</text>' + button(282, 126, 98, 18, "Stable", True, 9.5))

# 9 - calibrate: the power x speed grid on a scrap, tap the square you like
grid = ""
for r in range(5):
    for c in range(5):
        grid += f'<rect class="hl" x="{62+c*24}" y="{44+r*24}" width="17" height="17" rx="1"/>'
    grid += f'<text class="t" x="56" y="{57+r*24}" text-anchor="end" style="font-size:8px">{20+r*20}%</text>'
cols = "".join(f'<text class="t" x="{70+c*24}" y="38" text-anchor="middle" style="font-size:7.5px">F{200+c*200}</text>'
               for c in range(5))
pgrid = "".join(f'<rect class="hl" x="{18+c*14}" y="{40+r*14}" width="10" height="10"/>' for r in range(5) for c in range(5))
S9 = svg(
    '<path class="g" d="M14 18 H206 L200 176 H20 Z"/>'
    '<path class="l" d="M24 30 q40 -6 80 0 t90 0 M22 168 q40 6 80 0 t90 0" style="stroke-width:1.4"/>'
    + grid + cols
    + '<rect class="l" x="81" y="88" width="25" height="25" rx="3" style="stroke:#fff;stroke-width:3"/>'
    + '<rect class="l" x="79" y="86" width="29" height="29" rx="4"/>'
    + arrow(216, 98, 262, 98)
    + phone(282, 7,
            '<text class="tb" x="14" y="30" style="font-size:9px">Power x speed</text>' + pgrid
            + '<rect class="l" x="30" y="66" width="14" height="14" style="stroke-width:2.2"/>'
            '<circle class="l" cx="37" cy="73" r="13" style="stroke-width:1.6"/>'
            '<text class="tb" x="14" y="126" style="font-size:8.5px">Picked: 60 %,</text>'
            '<text class="tb" x="14" y="138" style="font-size:8.5px">F400</text>'))

# 10 - picture, Frame on the material, Start
S10 = svg(
    '<rect class="w" x="10" y="24" width="112" height="112" rx="3"/>'
    '<path class="l" d="M10 80 H122 M66 24 V136" style="stroke-width:1;stroke-dasharray:2 3"/>'
    '<path class="d" d="M66 104 C40 86 34 70 44 60 C52 52 62 56 66 64 C70 56 80 52 88 60 C98 70 92 86 66 104 Z"/>'
    '<rect class="l" x="36" y="48" width="60" height="62" style="stroke-dasharray:5 4;stroke-width:2"/>'
    '<rect class="hl" x="91" y="105" width="10" height="10"/>'
    + button(10, 146, 112, 20, "Save and choose", True, 9.5)
    + arrow(128, 90, 146, 90)
    + '<path class="g" d="M156 118 L196 64 H262 L246 118 Z"/>'
    + '<path class="l" d="M188 104 L206 78 H236 L226 104 Z" style="stroke-dasharray:5 4;stroke-width:2.4"/>'
    + '<circle class="hl" cx="206" cy="78" r="4"/>'
    + '<text class="tb" x="208" y="146" text-anchor="middle">Frame: where it burns</text>'
    + arrow(266, 90, 284, 90)
    + button(292, 70, 98, 30, "&#9654; Start", True, 13)
    + '<g transform="translate(304 118)"><rect class="w" x="0" y="8" width="30" height="20" rx="8"/>'
    '<rect class="w" x="44" y="8" width="30" height="20" rx="8"/><path class="l" d="M30 16 q7 -6 14 0"/>'
    '<path class="l" d="M0 14 l-8 -6 M74 14 l8 -6"/></g>'
    + '<text class="tb" x="341" y="166" text-anchor="middle">glasses on</text>')

STEPS = [
    (S1, "Two cables, don't mix them up",
     "Upper USB-C (computer sign): data to your computer. Lower USB-C (lightning sign): power. Switch it ON.",
     "install", "Installing"),
    (S2, "Back up the original firmware",
     f'Open <b>{FLASHER.split("//")[1]}</b> in Chrome or Edge, <b>Connect</b>, pick the USB CH340 port, '
     "<b>Back up</b>. Keep both files: they are the only way back.",
     "install", "Installing"),
    (S3, "Install TinyLaser",
     "Tab <b>Install</b>, Stable, <b>Install</b>. The engraver restarts and gives one long beep.",
     "install", "Installing"),
    (S4, "Join the engraver's Wi-Fi",
     "<b>TinyLaser-XXXX</b>, password <b>12345678</b>. No page opens? Go to <b>http://192.168.0.1</b>.",
     "wifi", "Wi-Fi"),
    (S5, "Add your home Wi-Fi",
     "The page asks by itself (later: Settings &rarr; Wi-Fi &rarr; Change network). Pick your network, "
     "type its password, <b>Connect</b>. Two beeps: it is on your Wi-Fi.",
     "wifi", "Wi-Fi"),
    (S6, "Something went wrong?",
     "No home Wi-Fi: it comes back as TinyLaser-XXXX. Switched on tilted left: its own network. "
     "Switched on lying on its front: 10 beeps, then all settings are erased - stand it up to cancel.",
     "wifi", "Wi-Fi"),
    (S7, "Open the page",
     "Any browser on the same Wi-Fi: <b>http://tinylaser.local</b>. On Android use its IP address "
     "(Settings &rarr; Wi-Fi, or your router).",
     "wifi", "Wi-Fi"),
    (S8, "Home, then the basics",
     "Control &rarr; <b>Home</b>: the head drives to 0 / 0. Settings: Auto home, Frame laps, "
     "Firmware channel Stable.",
     "settings", "Settings"),
    (S9, "Calibrate on a scrap",
     "Image &rarr; 1 Picture &rarr; Test patterns &rarr; <b>Power x speed</b>. Burn it, then tap the square "
     "you like: its power and feed are taken.",
     "materials", "Materials and calibration"),
    (S10, "Picture &rarr; Frame &rarr; Start",
     "Image: choose a picture (or <b>Blank</b> to draw), Material and What to make, drag it into place, <b>Save and choose</b>. "
     "Control: <b>Frame</b>, then <b>Start</b>.",
     "image", "Image"),
]


def qr(url):
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    s = img.to_string(encoding="unicode")
    return s[s.index("<svg"):]


def build():
    cells = "".join(
        f'<article class="step"><header><span class="num">{i}</span><h2>{title}</h2></header>{pic}'
        f'<p>{text} <a class="ref" href="{MANUAL}#{ref}">Manual: {refname} &rsaquo;</a></p></article>'
        for i, (pic, title, text, ref, refname) in enumerate(STEPS, 1))
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    out = (tpl.replace("{{STEPS}}", cells)
              .replace("{{QR_MANUAL}}", qr(MANUAL))
              .replace("{{QR_DEMO}}", qr(DEMO)))
    (HERE / "index.html").write_text(out, encoding="utf-8")
    print("docs/quickstart/index.html:", len(out), "bytes")


if __name__ == "__main__":
    build()
