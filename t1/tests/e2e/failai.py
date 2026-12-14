"""Test files with exactly known content: G-code jobs, pictures, an SVG, firmware."""
import hashlib

from PIL import Image, ImageDraw

FW = b'\xe9' + b'TinyLaser 9.9.9 bandymas' * 400


def eilutes(x0, y0, w, n, zingsnis=1.0, f=500, s=400):
    """n burnt lines of w mm, one above another."""
    out = ['G21', 'G90', 'M3 S0']
    for i in range(n):
        out += ['G0 X%.3f Y%.3f' % (x0, y0 + i * zingsnis), 'G1 X%.3f S%d F%d' % (x0 + w, s, f)]
    return '\n'.join(out + ['M5 S0', '']) + '\n'


def kortele():
    """The TF card every case starts with."""
    return {
        'kvadratas.nc': eilutes(10, 20, 10, 11),                # 10 x 10 mm at 10..20 / 20..30
        'ilgas.nc': eilutes(5, 5, 40, 40, f=1000),              # long enough to pause, reload, stop
        'uz-lauko.nc': eilutes(40, 10, 30, 3),                  # runs to X70, the field ends at 55
        'isibegejimas.nc': 'G21\nG90\nM3 S0\nG0 X-1 Y10\nG1 X0 S0 F500\nG1 X55 S300\nG0 X56\nM5 S0\n',  # only the run-up is past the field
        'ilga-eilute.nc': 'G21\n; ' + 'x' * 140 + '\nM3 S0\nG0 X5 Y5\nG1 X9 S300 F500\nM5 S0\n',
        'be-lazerio.nc': 'G21\nG90\nG0 X5 Y5\nG0 X9 Y9\n',
    }


def paveikslas(p):
    """400 x 300: black disc, grey square, thin lines, on white."""
    im = Image.new('RGB', (400, 300), 'white')
    d = ImageDraw.Draw(im)
    d.ellipse([30, 60, 180, 210], fill=(0, 0, 0))
    d.rectangle([220, 60, 360, 200], fill=(140, 140, 140))
    for i in range(5):
        d.line([(30, 230 + i * 12), (370, 232 + i * 12)], fill=(0, 0, 0), width=3)
    im.save(p)
    return p


def svg(p):
    p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><rect x="5" y="5" width="40" height="40" fill="none" '
                 'stroke="black"/><circle cx="75" cy="25" r="20" fill="none" stroke="black"/></svg>', encoding='utf-8')
    return p


def manifestas(v, sig='GERAS', data=FW):
    return dict(version=v, sha256=hashlib.sha256(data).hexdigest(), sig=sig)
