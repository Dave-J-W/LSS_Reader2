"""#448: is a burn's faint frame read honestly? The stretched reading before and after the fix, on synthetic frames.

Each frame: 40 points, a Gaussian peak of FWHM 6 points (the reference shape known) on a flat background, Poisson
counts, normalised by a monitor (×3.7e-6, as a real frame is, so the fit sees the reader's scale), the errors the
reader gives (sqrt(counts) × the same factor). Truth: the peak's counts. Two readings of every frame:

  before  burn._stretch_fit as it was: weights 1/s with s = sqrt(observed counts), the stretch w and shift delta
          free, A >= 0;
  after   burn._frame_fit: on a frame with fewer than FEW_COUNTS counts in some point, weights from the fitted
          model; where the peak is below HOLD_Z standard errors, w and delta held at 1 and 0 and A free in sign.

Slide 1: what each reads, as a fraction of the truth (at a true 0: the counts read). Slide 2: how often I +- sigma
holds the truth (aim 68.3 %). Rows of 3 backgrounds; peaks of 0-1000 counts; truths of w = 1 and of a real
stretch (w = 1.4, delta = 1 point). Writes coverage.csv beside them.

    python tests/tools/burn_faint_study.py [--repeats 1000] [--out DIR]"""
import argparse
import csv
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from lss_core import burn                                   # noqa: E402

OUT = os.path.join(ROOT, 'docs', 'studies', 'burn_faint')
N, FWHM, GAIN = 40, 6.0, 3.7e-6
BACKGROUNDS = (1.0, 10.0, 100.0)
PEAKS = (0, 3, 10, 30, 100, 300, 1000)
TRUTHS = ((1.0, 0.0), (1.4, 1.0))


def reading(p, pe, cov, area):
    aw = p[0] * p[2]
    aw_e = math.sqrt(max((p[2] * pe[0]) ** 2 + (p[0] * pe[2]) ** 2 + 2 * p[0] * p[2] * cov[0, 2], 0.0))
    return aw * area, aw_e * area


def run(repeats, seed=448):
    x = np.arange(N, dtype=float)
    c = (N - 1) / 2
    sig0 = FWHM / 2.3548
    shape = np.exp(-0.5 * ((x - c) / sig0) ** 2)
    area = float(shape.sum())
    rng = np.random.default_rng(seed)
    rows = []
    for b in BACKGROUNDS:
        for peak in PEAKS:
            for w, d in TRUTHS:
                if peak == 0 and w != 1.0:
                    continue
                true = np.exp(-0.5 * ((x - c - d) / (sig0 * w)) ** 2)
                lam = peak / true.sum() * true + b
                got = {'before': ([], []), 'after': ([], [])}
                held = 0
                for _ in range(repeats):
                    n = rng.poisson(lam).astype(float)
                    y, s = n * GAIN, np.sqrt(n) * GAIN
                    s = np.where(s > 0, s, np.nan)
                    s = np.where(np.isfinite(s), s, np.nanmax(s))
                    try:
                        I, Ie = reading(*burn._stretch_fit(x, y, s, x, shape, c)[0:2],
                                        burn._stretch_fit(x, y, s, x, shape, c)[3], area)
                        got['before'][0].append(I / GAIN)
                        got['before'][1].append(Ie / GAIN)
                    except (RuntimeError, ValueError):
                        pass
                    p, pe, _chi, cov, h = burn._frame_fit(x, y, s, shape, c)
                    I, Ie = reading(p, pe, cov, area)
                    got['after'][0].append(I / GAIN)
                    got['after'][1].append(Ie / GAIN)
                    held += h
                for tag, (est, sig) in got.items():
                    est, sig = np.array(est), np.array(sig)
                    rows.append(dict(
                        reading=tag, background=b, peak=peak, w=w, delta=d, frames=len(est),
                        mean=float(est.mean()), sem=float(est.std() / math.sqrt(len(est))),
                        ratio=float(est.mean() / peak) if peak else float('nan'),
                        coverage=float(100 * np.mean(np.abs(est - peak) <= sig)),
                        sigma_over_spread=float(np.median(sig) / est.std()) if est.std() else float('nan'),
                        held=float(held / repeats) if tag == 'after' else float('nan')))
    return rows


def draw(rows, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colours = {'before': '#c0392b', 'after': '#1f5fa8'}
    for slide, (key, title, ylab) in enumerate((
            ('ratio', 'What the stretched reading reads: mean over the frames / the truth', 'read / true'),
            ('coverage', 'How often I ± σ holds the truth (aim 68.3 %)', 'coverage (%)')), start=1):
        fig, axes = plt.subplots(len(TRUTHS), len(BACKGROUNDS), figsize=(13, 7.2), sharex=True, squeeze=False)
        for i, (w, d) in enumerate(TRUTHS):
            for j, b in enumerate(BACKGROUNDS):
                ax = axes[i][j]
                for tag in ('before', 'after'):
                    sel = [r for r in rows if r['reading'] == tag and r['background'] == b and r['w'] == w
                           and r['peak'] > 0]
                    xs = [r['peak'] for r in sel]
                    ys = [r[key] for r in sel]
                    ax.plot(xs, ys, 'o-', color=colours[tag], label='%s the fix' % tag)
                    if key == 'ratio':
                        zero = [r for r in rows if r['reading'] == tag and r['background'] == b and r['peak'] == 0]
                        if zero and w == 1.0:
                            ax.annotate('true 0: reads %+.1f' % zero[0]['mean'], xy=(0.03, 0.92 - 0.08 *
                                        ('before', 'after').index(tag)), xycoords='axes fraction',
                                        color=colours[tag], fontsize=9)
                ax.set_xscale('log')
                if key == 'ratio':
                    ax.axhline(1.0, color='0.4', lw=0.8)
                    ax.set_ylim(0, 3)
                else:
                    ax.axhline(68.27, color='0.4', lw=0.8)
                    ax.set_ylim(0, 100)
                ax.set_title('background %g counts a point; true w %.1f, δ %g pt' % (b, w, d), fontsize=9)
                if i == len(TRUTHS) - 1:
                    ax.set_xlabel('true peak (counts)')
                if j == 0:
                    ax.set_ylabel(ylab)
        axes[0][0].legend(fontsize=9, loc='upper right')
        fig.suptitle('#448 burn, faint frames: %s\nsynthetic Poisson frames (40 points, FWHM 6), %d per point; '
                     'before = _stretch_fit, after = _frame_fit' % (title, rows[0]['frames']), fontsize=11)
        fig.tight_layout()
        name = 'slide%d_%s.png' % (slide, 'what_it_reads' if key == 'ratio' else 'is_the_error_honest')
        fig.savefig(os.path.join(out, name), dpi=110)
        plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--repeats', type=int, default=1000)
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rows = run(a.repeats)
    with open(os.path.join(a.out, 'coverage.csv'), 'w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        for r in rows:
            wr.writerow({k: ('%.5g' % v if isinstance(v, float) else v) for k, v in r.items()})
    draw(rows, a.out)
    for r in rows:
        if r['w'] == 1.0:
            print('%-6s bkg %5g peak %5g: %s, coverage %5.1f %%' % (
                r['reading'], r['background'], r['peak'],
                ('read/true %.3f' % r['ratio']) if r['peak'] else ('reads %+.1f' % r['mean']), r['coverage']))


if __name__ == '__main__':
    main()
