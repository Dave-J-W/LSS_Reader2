"""The candidates side by side (s06), at their own pixels: A pyqtgraph as shipped, E pyqtgraph antialiased with 1 px
lines, C matplotlib tuned, each grabbed from its own window (race.py picture, Windows Qt, 1500 x 480 px). Two
pictures, each one row per candidate: the window as drawn (not rescaled), and beside it 4x the 200 x 110 px around
the top of the 6.1 keV line (found from the coloured pixels), so the line edges can be compared.

python look.py <out prefix>   writes <prefix>-8.png (8 spectra, zoomed on the line: markers, a legend entry each)
                              and <prefix>-100.png (100 spectra, zoomed: 1 px lines, the legend collapsed)"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CANDS = [('A', 'A  pyqtgraph as shipped'), ('E', 'E  pyqtgraph, antialiased, 1 px lines'),
         ('C', 'C  matplotlib, tuned')]
ZOOM = '5600:6800'
CW, CH, K = 200, 110, 4              # the crop and its enlargement


def shot(cand, n, tmp):
    png = os.path.join(tmp, '%s-%d.png' % (cand, n))
    subprocess.run([sys.executable, os.path.join(HERE, 'race.py'), 'picture', cand, str(n), png, ZOOM],
                   check=True, timeout=300)
    return np.asarray(Image.open(png).convert('RGB'))


def crop(img):
    """The 200 x 110 px around the top of the line: the highest strongly coloured pixel in the middle half."""
    f = img.astype(float) / 255.0
    sat = f.max(axis=2) - f.min(axis=2)
    h, w = sat.shape
    band = np.zeros_like(sat, bool)
    band[int(0.2 * h):int(0.9 * h), int(0.25 * w):int(0.75 * w)] = True      # below the title, left of the legend
    rows, cols = np.nonzero((sat > 0.35) & band)
    r, c = rows.min(), int(np.median(cols[rows <= rows.min() + 3]))
    y0 = max(0, r - 15)
    x0 = min(max(0, c - CW // 2), w - CW)
    piece = img[y0:y0 + CH, x0:x0 + CW]
    return np.repeat(np.repeat(piece, K, axis=0), K, axis=1)


def sheet(n, out, tmp):
    font = ImageFont.truetype('arial.ttf', 22) if os.name == 'nt' else ImageFont.load_default()
    rows = []
    for c, name in CANDS:
        img = shot(c, n, tmp)
        big = crop(img)
        hgt = max(img.shape[0], big.shape[0]) + 40
        canvas = Image.new('RGB', (img.shape[1] + big.shape[1] + 30, hgt), 'white')
        canvas.paste(Image.fromarray(img), (0, 40))
        canvas.paste(Image.fromarray(big), (img.shape[1] + 30, 40))
        d = ImageDraw.Draw(canvas)
        d.text((5, 8), name, fill='black', font=font)
        d.text((img.shape[1] + 30, 8), '%dx, around the top of the line' % K, fill='black', font=font)
        rows.append(canvas)
    W = max(r.width for r in rows)
    title = 40
    sheet = Image.new('RGB', (W, title + sum(r.height + 20 for r in rows)), 'white')
    ImageDraw.Draw(sheet).text((5, 8), '%d synthetic spectra, zoomed to %s eV, as drawn on screen (Windows Qt, '
                                       '1500 x 480 px window); nothing rescaled' % (n, ZOOM.replace(':', '-')),
                               fill='black', font=font)
    y = title
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 20
    sheet.save(out)


if __name__ == '__main__':
    tmp = tempfile.mkdtemp()
    for n in (8, 100):
        sheet(n, '%s-%d.png' % (sys.argv[1], n), tmp)
    print('ok')
