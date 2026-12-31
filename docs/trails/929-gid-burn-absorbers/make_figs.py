"""The figure of the GID-burn trail (the pre-reduction refactor #929, the stage-1 note's finding 2), from public data.

    python docs/trails/929-gid-burn-absorbers/make_figs.py        # from the repository root

s01a: the nine NX school scans the burn test takes in reflectivity geometry, each burnt with its absorbers kept in
      (the GID page before) and divided by T(n) (the absorbers badge's default): s01a1 the ratio of the two runs'
      intensities, its smallest and largest over the frames; s01a2 the 5 % change time of each run.
s02a: NX scan 7's burn with its intensities and errors times factors from 1e-3 to 1e9, its 5 % change time with the
      trend fitters before #944 and after (``python docs/trails/929-gid-burn-absorbers/make_figs.py s02``).
"""
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.getcwd())
import matplotlib                                        # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                          # noqa: E402

from lss_core.experiment import Experiment               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NX = 'sample_data/NX_school/2026sep/20260923'
SCANS = [4, 5, 6, 7, 8, 9, 10, 13]                       # scan 3 has no non-zero intensity
INK, MUTED, ACCENT = '#1f2328', '#8c959f', '#bc4c00'


def _label(fig, text):
    fig.text(0.01, 0.985, text, fontsize=18, fontweight='bold', va='top', ha='left')


def measure():
    exp = Experiment(NX)
    rows = []
    for scan in SCANS:
        kept, out = exp.burn(scan), exp.burn(scan, absorbers_out=True)
        v0, v1 = kept.values['intensity'][0], out.values['intensity'][0]
        ok = v0 != 0
        r = v1[ok] / v0[ok]
        t0, t1 = kept.trends['intensity'], out.trends['intensity']
        rows.append((scan, r.min(), r.max(), t0.change.best, t1.change.best, t0.best, t1.best))
    return rows


def s01a(rows):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2), dpi=150)
    _label(fig, 's01a')
    x = np.arange(len(rows))
    lo = np.array([r[1] for r in rows])
    hi = np.array([r[2] for r in rows])
    a1.vlines(x, lo, hi, color=INK, lw=2)
    a1.plot(x, lo, 'o', ms=8, color=INK, mec='white', mew=2)
    a1.set_yscale('log')
    a1.set_xticks(x, ['%d' % r[0] for r in rows])
    a1.set_xlabel('NX scan')
    a1.set_ylabel('intensity, absorbers out / kept in')
    a1.set_title('s01a1  1/T(n): one constant per scan', loc='left', fontsize=10)
    seen = set()
    for k, (s, l_, h, *_r) in enumerate(rows):
        key = '%.3g' % l_
        if key in seen:                                  # the same setting again: labelled once
            continue
        seen.add(key)
        a1.annotate(key, (k, l_), textcoords='offset points', xytext=(0, 9), ha='center', fontsize=8, color=INK)
    a1.set_ylim(300, 3e9)
    a1.set_xlim(-0.9, len(rows) - 0.2)
    c0 = np.array([r[3] for r in rows])
    c1 = np.array([r[4] for r in rows])
    lim = (min(c0.min(), c1.min()) / 2, max(c0.max(), c1.max()) * 2)
    a2.plot(lim, lim, color=MUTED, lw=1)
    moved = np.abs(c1 / c0 - 1) > 1e-4
    a2.plot(c0[~moved], c1[~moved], 'o', ms=8, color=INK, mec='white', mew=2, label='same model, same time')
    a2.plot(c0[moved], c1[moved], 'o', ms=9, color=ACCENT, mec='white', mew=2, label='model flips (#944)')
    offsets = {10: (-16, 4), 13: (-4, -14), 6: (7, 4)}  # the three near 1 s apart
    for s, a, b, ma, mb in [(r[0], r[3], r[4], r[5], r[6]) for r in rows]:
        flip = abs(b / a - 1) > 1e-4
        a2.annotate('%d: %s -> %s' % (s, ma, mb) if flip else '%d' % s, (a, b), textcoords='offset points',
                    xytext=(8, -12) if flip else offsets.get(s, (6, 4)), fontsize=8, color=INK)
    a2.set_xscale('log')
    a2.set_yscale('log')
    a2.set_xlim(lim)
    a2.set_ylim(lim)
    a2.set_xlabel('5 % change time, absorbers kept in (s)')
    a2.set_ylabel('5 % change time, absorbers out (s)')
    a2.set_title('s01a2  the change time follows on 7 of 8', loc='left', fontsize=10)
    a2.legend(frameon=False, fontsize=8, loc='upper left')
    for a in (a1, a2):
        a.spines[['top', 'right']].set_visible(False)
        a.grid(True, which='major', color='#d0d7de', lw=0.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(HERE, 'figs', 's01a-gid-burn-absorbers.png'))
    plt.close(fig)




# ---- s02a: the trend fit made scale-invariant (#944) ----------------------------------------------------------------

def scale_sweep(factors):
    """NX scan 7's burn (absorbers kept in) analysed as the burn test does (burn.analyse) with its intensities and
    errors times each factor: the model chosen and the 5 % change time with the fitters before #944 (no rescaling of
    y) and after (y and σ divided by a power of two near their median)."""
    from lss_core import burn as burnmod, trends
    exp = Experiment(NX)
    res = exp.burn(7)
    y, s = (np.asarray(a, float) for a in res.values['intensity'])
    new = dict(trends.FITTERS)
    old = dict(new, **{'exponential': trends._rescaled(trends._fit_exponential),
                       'double exponential': trends._rescaled(trends._fit_double)})
    rows = []
    for c in factors:
        row = [c]
        for fitters in (old, new):
            trends.FITTERS.clear()
            trends.FITTERS.update(fitters)
            t = burnmod.analyse(res.x, {'intensity': (y * c, s * c)}, errors='given')['intensity']
            row += [t.best, float(t.change.best)]
        rows.append(row)
    trends.FITTERS.clear()
    trends.FITTERS.update(new)
    return rows


def s02a(rows):
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    _label(fig, 's02a')
    c = np.array([r[0] for r in rows])
    before = np.array([r[2] for r in rows])
    after = np.array([r[4] for r in rows])
    ax.plot(c, before, 'o-', ms=6, lw=1.5, color=MUTED, mec='white', mew=1.5, label='before #944')
    ax.plot(c, after, 'o-', ms=6, lw=2, color=INK, mec='white', mew=1.5, label='after: y and σ / 2^k')
    ax.axvline(146005.0, color=ACCENT, lw=1, ls='--')
    ax.annotate('1/T(n) of scan 7', (146005.0, after.max()), textcoords='offset points', xytext=(4, 4), fontsize=8,
                color=INK)
    flipped = [r for r in rows if r[1] != rows[0][1]]
    if flipped:                                       # one label, at the first factor where the model flips
        ax.annotate('before: %s from x%.3g' % (flipped[0][1], flipped[0][0]), (flipped[0][0], flipped[0][2]),
                    textcoords='offset points', xytext=(8, 8), fontsize=8, color=INK)
    ax.set_xscale('log')
    ax.set_xlabel("factor on scan 7's intensities and errors")
    ax.set_ylabel('5 % change time (s)')
    ax.set_title("s02a  the change time at every scale: before, the model flips at some; after, one value", loc='left',
                 fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc='lower left')
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(True, which='major', color='#d0d7de', lw=0.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(HERE, 'figs', 's02a-trend-scale.png'))
    plt.close(fig)


def main_s02():
    factors = [10.0 ** e for e in np.arange(-3, 9.5, 0.5)] + [146005.0]
    rows = sorted(scale_sweep(factors))
    for r in rows:
        print('x%-10.4g before %-20s %.7g  after %-20s %.7g' % tuple(r))
    s02a(rows)


if __name__ == '__main__':
    warnings.simplefilter('ignore')
    if 's02' in sys.argv[1:]:
        main_s02()
    else:
        rows = measure()
        for r in rows:
            print('scan %2d  ratio %.6g..%.6g  change %.7g -> %.7g  %s -> %s' % r)
        s01a(rows)
