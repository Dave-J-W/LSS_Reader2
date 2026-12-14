"""A 7-element MCA scan on disk with a known truth, for the per-element fit (#570, lss_core.fitcore.elements).

The 7-element Xspress3's file layout, as ``tests/test_exafs.py``'s ``_seven_elements``: one block per element and
point, ``#@CHANNEL``, ``#@CHANN`` (the first channel 0, as the real files), ``#@CALIB`` (0.01 keV per channel),
``#@CTIME`` (the detector corrects its own dead time). Each
element's line is a Gaussian whose centre and width differ a little from the others', as on the owner's real
scans (#531: the sum lays shifted lines side by side), on a straight background, with Poisson counts. The line's
area grows along the scan.

    path, truth = write(root, n=12, seed=0)

``truth``: ``area`` (elements x points, counts of each element's line), ``centre`` and ``fwhm`` (keV, per element),
``window`` (keV), ``monitor`` (per point).
"""
import math
import os

import numpy as np

NAME = 'seven'
CHANNELS = 1000
STEP_KEV = 0.01
LINE_KEV = 5.0
WINDOW = (4.5, 5.5)
SHIFTS_KEV = np.array([-5.0, 3.0, 6.0, 0.0, -4.0, -2.0, 4.0]) * 1e-3
FWHM_KEV = np.array([0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157])
SHARES = np.array([0.18, 0.12, 0.10, 0.16, 0.16, 0.12, 0.16])
BACKGROUND = (3.0, -0.4)          # counts per channel of all elements at the line, and its slope per keV
G = 4 * math.log(2)


def _survival(R, tau):
    """r / R where the recorded rate r = R exp(-tau r) (counts per second, the count time being 1 s)."""
    r = R
    for _ in range(60):
        r = R * math.exp(-tau * r)
    return r / R if R > 0 else 1.0


def write(root, n=12, seed=0, area=40000.0, background=BACKGROUND, dt=None, tau_s=None):
    """A SPEC file ``seven`` with one hklscan of ``n`` points and its MCA file in vortex/; returns (path, truth).
    ``dt``: per element, the Xspress3's dead-time factor f: the detector counts Poisson events at the rate / f and
    writes them times f (not integers), with a ``#@DCT a 0 f Enable`` line, as real files; the counts keep their
    mean and their variance is f times it. None: no ``#@DCT`` line, integer counts. ``tau_s``: a pile-up loss per
    event (seconds, #421): every element's spectrum, line and background alike, is drawn times the survival r / R,
    with R its expected rate and r = R exp(-tau r) the recorded one (the form lss_core.pileup corrects); the truth
    stays the line before the loss."""
    import synth
    rng = np.random.default_rng(seed)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    x = np.arange(CHANNELS) * STEP_KEV
    mon = np.rint(1e5 * (1 + 0.05 * np.sin(np.arange(n)))).astype(int)
    qz = np.round(0.01 + 0.002 * np.arange(n), 6)
    truth = np.zeros((len(SHARES), n))
    out, block = ['#F ./vortex/%s_1_mca' % NAME, '#E 0', '#D (date removed)', ''], 1
    for p in range(n):
        a = area * (0.3 + p / n)
        for e in range(len(SHARES)):
            c, w = LINE_KEV + SHIFTS_KEV[e], FWHM_KEV[e]
            h = SHARES[e] * a * STEP_KEV / (w * math.sqrt(math.pi / G))
            bg = SHARES[e] * np.maximum(background[0] + background[1] * (x - LINE_KEV), 0.0)
            mu = h * np.exp(-G * (x - c) ** 2 / w ** 2) + bg
            if tau_s:
                mu = mu * _survival(float(mu.sum()), float(tau_s))
            f = 1.0 if dt is None else float(dt[e])
            y = rng.poisson(mu / f) * f
            truth[e, p] = h * w * math.sqrt(math.pi / G) / STEP_KEV
            out += ['#S %d mca_save_point Point:%d Scan:1 Datafile:%s' % (block, p, NAME), '#Monc %d 0' % mon[p],
                    '#Q 0 0 %g' % qz[p], '#@CHANNEL %d' % (e + 1), '#@CHANN %d 0 %d 1' % (CHANNELS, CHANNELS - 1),
                    '#@CTIME 1 1 1', '#@CALIB 0 %g 0' % STEP_KEV]
            if dt is not None:
                out.append('#@DCT %g 0 %.4f Enable' % (round(float(y.sum()), 1), f))
            out.append('#Energy 10')
            vals = [str(int(v)) for v in y] if dt is None else ['%.4f' % v for v in y]
            chunks = [vals[i:i + 32] for i in range(0, len(vals), 32)]
            out += [('@A ' if i == 0 else '') + ' '.join(ch) + ('\\' if i < len(chunks) - 1 else '')
                    for i, ch in enumerate(chunks)] + ['']
            block += 1
    with open(os.path.join(root, 'vortex', '%s_1_mca' % NAME), 'w', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    rows = np.column_stack([np.zeros(n), np.zeros(n), qz, np.ones(n), mon, np.zeros(n)])
    head, body = synth.spec_scan(1, NAME, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                                 command='hklscan 0 0 0 0 %g %g %d 1' % (qz[0], qz[-1], n - 1),
                                 image=False).split('\n', 1)
    path = synth.write_spec(os.path.join(root, NAME),
                            [head + '\n#V vortex data:./vortex/%s_1_mca\n' % NAME + body])
    return path, dict(area=truth, centre=LINE_KEV + SHIFTS_KEV, fwhm=FWHM_KEV, window=WINDOW, monitor=mon,
                      dt=None if dt is None else np.asarray(dt, float))
