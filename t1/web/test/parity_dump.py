"""Runs HanboostT1Pro/tools/nuotrauka2gcode.py on a generated test picture, for every mode,
and dumps what the JS port must reproduce: the prepared grey image, the levels grid and
the G-code lines.  parity.js then checks img2gcode.js against these files.

    python t1/web/test/parity_dump.py <out_dir>
"""
import json
import os
import runpy
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, '..', '..', '..', '..', 'HanboostT1Pro', 'tools', 'nuotrauka2gcode.py')
out_dir = sys.argv[1]
os.makedirs(out_dir, exist_ok=True)

# Test picture: grey ramp, a dark disc, a mid-grey square, thin lines - no photo needed.
src = os.path.join(out_dir, 'test.png')
im = Image.new('RGB', (400, 520), (255, 255, 255))
d = ImageDraw.Draw(im)
for x in range(400):
    d.line([(x, 0), (x, 120)], fill=(255 - x * 255 // 399,) * 3)
d.ellipse([40, 160, 220, 340], fill=(30, 30, 30))
d.rectangle([240, 170, 370, 330], fill=(150, 150, 150))
for i in range(8):
    d.line([(40, 370 + i * 18), (360, 380 + i * 18)], fill=(60, 60, 60), width=1 + i)
im.save(src)

MODES = {
    'threshold': ['--thresh', '90', '--blur', '1.2', '--step', '0.065', '--feed', '800', '--power', '700'],
    'dither': ['--power', '900'],
    'lines': ['--power', '800'],
    'gray': ['--levels', '6'],
    'halftone': ['--cell', '0.5'],
}
for mode, extra in MODES.items():
    base = os.path.join(out_dir, mode)
    sys.argv = ['nuotrauka2gcode.py', src, '--mode', mode, '--w', '28', '--h', '36.4', '--hole-mm', '0',
                '--out', base] + extra
    g = runpy.run_path(SCRIPT, run_name='__main__')
    a = g['a']
    gimg = g['g']
    nx, ny = gimg.size
    json.dump({
        'mode': mode,
        'params': {'w': a.w, 'h': a.h, 'cx': a.cx, 'cy': a.cy, 'step': a.step, 'feed': a.feed, 'power': a.power,
                   'pmin': a.pmin, 'white': a.white, 'grayLevels': a.levels, 'overscan': a.overscan, 'thresh': a.thresh,
                   'blur': a.blur, 'tones': a.tones, 'sparsePower': a.sparse_power, 'cell': a.cell, 'cmin': a.cmin},
        'prepared': {'w': nx, 'h': ny, 'd': list(gimg.getdata())},
        'levels': g['levels'],
        'lines': g['lines'],
    }, open(base + '.json', 'w'))
    print(mode, nx, 'x', ny, len(g['lines']), 'lines')
