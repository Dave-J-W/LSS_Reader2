"""What "a join that misses" means (DATA_NEEDS 17c): one figure, from public data and a pooled table.

    python tests/tools/join_miss_explainer.py [--out docs/studies/excess_remedy_real/joins]

A. A real join of the NX school series (public): the two scans where they overlap, the later one put on the
   earlier one's scale by the factor the reader's joint fit finds.
B. That factor with its stated error against the truth, the step the calibrated foils give: the pull
   z = (fitted − truth) / √(σ_fit² + σ_foils²). A hit.
C. The same join with the later scan's values raised by 5 % (constructed: what a change of the sample or beam
   between the two scans does, the size 17c measured above Qz 0.25). The fit follows the data, the foils do not
   move, and z passes 3: a miss.
D. The pulls of 825 steady real joins of the owner's later beamtimes (the pooled counts in
   ``pull_hist.csv``, made by the private generator) against an honest Gaussian, and the share beyond ±3.

Reads only. Run from the repository root.
"""
import argparse
import csv
import math
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT,) if p not in sys.path]

from lss_core import absorbers, patching                     # noqa: E402

OUT = os.path.join('docs', 'studies', 'excess_remedy_real', 'joins')
NX = os.path.join('sample_data', 'NX_school', '2026sep', '20260923')
SCANS = (6, 7, 8, 9)
JOIN = 3                      # the third join of the series: overlap at Qz 0.17
CHANGE = 0.05                 # C: the later scan's values × 1.05
INK = '#222222'


def the_join(join=JOIN, change=0.0):
    """(a, b, fit, ln truth, σ truth, order) of one NX join; ``change`` raises b's values by that fraction."""
    from lss_core.experiment import Experiment
    exp = Experiment(NX)
    r = exp.reflectivity(list(SCANS))
    sc = patching.scans_from_reflectivity(r, r.order)
    a, b = sc[join - 1], sc[join]
    if change:
        b = patching.Scan(b.q, b.y * (1 + change), b.sigma * (1 + change))
    na = exp.scans[r.order[join - 1]].parameters.get('Absorber')
    nb = exp.scans[r.order[join]].parameters.get('Absorber')
    foils = absorbers.calibrated(absorbers.energy_kev(exp.scans[r.order[0]].parameters['Wavelength']))
    ratio, rel = foils.step(na, nb, qz=float(b.q.min()))
    return a, b, patching.joint_factor(a, b), math.log(ratio), rel, r.order


def pulls_table(path):
    rows = []
    with open(path, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            rows.append((r['group'], float(r['z_from']), float(r['z_to']), int(r['joins'])))
    return rows


def number_line(ax, fit, truth, s_truth, title):
    s = math.hypot(fit.err, s_truth)
    z = (fit.delta - truth) / s
    d = 100 * (fit.delta - truth)
    for k, alpha in ((3, 0.12), (1, 0.3)):
        ax.axvspan(100 * (fit.delta - k * s - truth), 100 * (fit.delta + k * s - truth), color='#2a78d6', alpha=alpha, lw=0)
    ax.plot([d], [0], 'o', color='#2a78d6', ms=9, zorder=3)
    ax.axvline(0, color=INK, lw=2)
    ax.text(0, -0.92, ' truth (the foils)', ha='left', va='bottom', fontsize=8.5, color=INK)
    ax.text(d, 0.12, 'fitted', ha='center', va='bottom', fontsize=8.5, color='#2a78d6')
    lim = max(4.2 * 100 * s, abs(d) + 1.5 * 100 * s)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-1, 1.25)
    ax.set_yticks([])
    ax.set_xlabel('fitted ln factor − ln truth, % (dark band: ±1 error, pale: ±3)')
    verdict = 'a hit (within ±1 error)' if abs(z) < 1 else ('a hit (within ±3 errors)' if abs(z) < 3 else 'A MISS (beyond ±3 errors)')
    ax.set_title(title, fontsize=10, loc='left')
    ax.text(0.02, 0.97, 'step error d = %+.2f %%\nstated error σ = √(σ_fit² + σ_foils²) = %.2f %%\npull z = d / σ = %+.1f  →  %s'
            % (d, 100 * s, z, verdict), transform=ax.transAxes, fontsize=8.5, va='top', color=INK,
            bbox=dict(facecolor='white', edgecolor='#cccccc', boxstyle='round,pad=0.3'))
    for side in ('left', 'top', 'right'):
        ax.spines[side].set_visible(False)
    return z


def figure(out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.6})
    warnings.simplefilter('ignore')
    a, b, fit, truth, s_truth, order = the_join()
    a2, b2, fit2, _, _, _ = the_join(change=CHANGE)
    rows = pulls_table(os.path.join(out, 'pull_hist.csv'))
    steady = [r for r in rows if r[0] == 'steady']
    n = sum(r[3] for r in steady)
    beyond = sum(r[3] for r in steady if r[2] <= -3 or r[1] >= 3) / n

    fig = plt.figure(figsize=(13.5, 9.6))
    fig.text(0.04, 0.975, 'A join "misses" when its fitted scale factor lies more than 3 of its stated errors from the truth:\n'
             '%.0f %% of steady real joins do, against 0.27 %% if the errors were honest' % (100 * beyond),
             fontsize=12, weight='bold', color=INK, va='top')
    fig.text(0.04, 0.915, 'A join puts the next scan on the curve\'s scale. Where the truth is known (the calibrated absorber '
             'foils, or 1 when both scans have the same absorber) the join can be scored.', fontsize=9.5, color='#444', va='top')
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.98, top=0.85, bottom=0.1, hspace=0.42, wspace=0.22)

    ax = fig.add_subplot(gs[0, 0])
    lo, hi = float(b.q.min()) - 0.02, float(a.q.max()) + 0.02
    ka, kb = (a.q >= lo) & (a.q <= hi), (b.q >= lo) & (b.q <= hi)
    f = fit.factor
    ax.errorbar(a.q[ka], a.y[ka], a.sigma[ka], fmt='o', ms=4, color=INK, label='earlier scan (scan %s)' % order[JOIN - 1])
    ax.errorbar(b.q[kb], b.y[kb], b.sigma[kb], fmt='s', ms=3.5, color='#bbbbbb', mfc='none',
                label='later scan as measured (more absorber taken out)')
    ax.errorbar(b.q[kb], b.y[kb] * f, b.sigma[kb] * f, fmt='s', ms=4, color='#2a78d6',
                label='later scan × fitted factor %.4f' % f)
    ax.axvspan(float(b.q.min()), float(a.q.max()), color='#f3d9a8', alpha=0.5, lw=0, label='the overlap')
    ax.set_yscale('log')
    ax.set(xlabel='Qz (Å⁻¹)', ylabel='R (per monitor, before normalising)')
    ax.set_title('A. One real join (public NX school data, join %d of 3)' % JOIN, fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='upper right')

    ax = fig.add_subplot(gs[0, 1])
    number_line(ax, fit, truth, s_truth, 'B. Score it: fitted factor against the foils\' factor')

    ax = fig.add_subplot(gs[1, 0])
    number_line(ax, fit2, truth, s_truth, 'C. Constructed: the later scan %.0f %% brighter (a change between the scans)'
                % (100 * CHANGE))
    ax.text(0.56, 0.55, 'The fit follows the data, so the\nfactor moves by %.1f %%; the foils\nhave not changed. 17c found steps\n'
            'of this size above Qz 0.25 on\njoins where no slit moved and\nthe monitor stayed steady.'
            % (100 * (fit2.delta - fit.delta)), transform=ax.transAxes, fontsize=8, color='#444', va='center')

    ax = fig.add_subplot(gs[1, 1])
    lo_ = np.array([r[1] for r in steady]); hi_ = np.array([r[2] for r in steady]); cnt = np.array([r[3] for r in steady], float)
    mid = 0.5 * (lo_ + hi_)
    w = hi_ - lo_
    ax.bar(mid, cnt / n / w, width=w, color='#888', edgecolor='white', label='%d steady real joins (pooled)' % n)
    x = np.linspace(-10.5, 10.5, 400)
    ax.plot(x, np.exp(-x * x / 2) / math.sqrt(2 * math.pi), color=INK, lw=1.3, ls='--', label='honest errors: N(0, 1)')
    for s in (-3, 3):
        ax.axvline(s, color='#d23', lw=1.2)
    ax.text(3.2, 0.25, 'beyond ±3:\n%.1f %% of joins\n(honest: 0.27 %%)' % (100 * beyond), fontsize=8.5, color='#d23', va='top')
    ax.set_yscale('log')
    ax.set_ylim(1e-4, 1)
    ax.set_xlim(-10.6, 10.6)
    ax.set(xlabel='pull z = (fitted − truth) / stated error (the end bars hold everything beyond ±10)',
           ylabel='share of joins per unit z')
    ax.set_title('D. Every steady real join scored the same way', fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='upper left')

    fig.text(0.04, 0.02, 'Steady: no slit blade moved and Monc/Monp within 3 % across the join (joins across a slit change '
             'cannot be scored against the foils: the beam itself changed). Fit: the reader\'s joint fit '
             '(patching.joint_factor). Foils: absorbers.calibrated(10 keV).step. D: docs/studies/excess_remedy_real/joins/'
             'pull_hist.csv (pooled counts from the private generator).', fontsize=7.5, color='#666', wrap=True)
    path = os.path.join(out, 'C0_what_is_a_miss.png')
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if not os.path.exists(os.path.join(a.out, 'pull_hist.csv')):
        src = os.path.join(OUT, 'pull_hist.csv')
        if os.path.exists(src) and os.path.abspath(src) != os.path.abspath(os.path.join(a.out, 'pull_hist.csv')):
            import shutil
            shutil.copy(src, a.out)
    print(figure(a.out))


if __name__ == '__main__':
    main()
