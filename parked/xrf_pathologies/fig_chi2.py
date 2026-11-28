"""Does χ² give XeRay's bad fits away? (scratch figure, from chi2_rows.csv)"""
import csv
import json
import os
import sys

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C                               # noqa: E402
import matplotlib                                # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                  # noqa: E402
import fig_xeray as X                            # noqa: E402

F = C.F
F.style()
S = json.load(open(os.path.join(HERE, 'out', 'chi2_summary.json')))
OVERLAP = {'co_by_fe', 'as_by_pb', 'fe_by_mn', 'ga_by_zn', 'zn_cu_0.3', 'zn_cu_1', 'zn_cu_3'}


def chi2_of(c, spec, y):
    area, err, x, yy, curve, base, a, _ = C.xeray_fit(c, spec.energy, y.astype(float))
    import chi2_all
    ch = chi2_all.dev(yy, np.maximum(curve, 1e-3))
    dof = len(yy) - 5
    return ch / dof, stats.chi2.sf(ch, dof)


def example(fig, cell, name, letter, note, flagged=False):
    c, spec, truth, series = C.draws(name, range(5))
    cand = [(chi2_of(c, spec, series[r][k])[1], r, k) for r in range(5) for k in range(c.series)]
    if flagged:                       # a spectrum the misfit test does flag, near the middle of the flagged ones
        cand = sorted(t for t in cand if t[0] < 0.01)
        _, rep, j = cand[len(cand) // 2]
    else:                             # a typical spectrum: its p nearest the median of the 50
        cand = sorted(cand)
        _, rep, j = cand[len(cand) // 2]
    g = cell.subgridspec(2, 1, height_ratios=(2.4, 1), hspace=0.06)
    ax, rx = fig.add_subplot(g[0]), fig.add_subplot(g[1])
    est = X.draw_one(ax, rx, c, spec, series[rep], j, name, truth, show_reader=False)
    cd, p = chi2_of(c, spec, series[rep][j])
    s = [d for d in S if d['condition'] == name][0]
    ax.set_title('(%s) %s\none spectrum: XeRay %.0f for a true %.0f, misfit %.2f per dof (p = %.2g).\n'
                 'Over 1000 spectra: bias %+.0f %%, flagged (p < 0.01) in %.0f %%. %s'
                 % (letter, F.cond_name(name), est, truth, cd, p, 100 * s['xbias'], 100 * s['xflag'], note),
                 loc='left', fontsize=8.5)
    ax.legend(fontsize=6.5, loc='upper left')
    ax.set_ylabel('counts per channel')
    plt.setp(ax.get_xticklabels(), visible=False)


def main():
    fig = plt.figure(figsize=(18, 7.4))
    gs = fig.add_gridspec(1, 3, width_ratios=(1.15, 1, 1), wspace=0.25)
    a = fig.add_subplot(gs[0])
    groups = [('caught: the scatter fools it', lambda d: d['xflag'] > 0.9, F.COLOR['xeray'], 'o'),
              ('missed: a neighbouring line', lambda d: d['condition'] in OVERLAP and d['xflag'] <= 0.9, '#6250d6', 's'),
              ('missed: few counts', lambda d: d['condition'].startswith('counts_') and abs(d['xbias']) > 0.02
               and d['xflag'] <= 0.9, '#eda100', 'D'),
              ('right answer, quiet misfit', lambda d: abs(d['xbias']) <= 0.02 and d['xflag'] <= 0.1, F.COLOR['p1p2p3'], 'o'),
              ('right answer, false alarm', lambda d: abs(d['xbias']) <= 0.02 and d['xflag'] > 0.1, F.MUTED, '^')]
    done = set()
    for lab, sel, col, mk in groups:
        D = [d for d in S if sel(d) and d['condition'] not in done]
        done |= {d['condition'] for d in D}
        if not D:
            continue
        a.scatter([d['xchi'] for d in D], [max(abs(d['xbias']), 3e-4) for d in D], s=40, color=col, marker=mk,
                  label='%s (%d)' % (lab, len(D)), zorder=3, edgecolor='white', lw=0.5)
        for d in D:
            if lab.startswith('missed') or lab.endswith('alarm'):
                a.annotate(F.cond_name(d['condition']), (d['xchi'], max(abs(d['xbias']), 3e-4)), fontsize=6.5,
                           xytext=(5, 2), textcoords='offset points', color=F.INK2)
    rest = [d for d in S if d['condition'] not in done]
    if rest:
        a.scatter([d['xchi'] for d in rest], [max(abs(d['xbias']), 3e-4) for d in rest], s=25, color=F.AXIS,
                  label='other (%d)' % len(rest), zorder=2)
    dof = 70
    a.axvline(stats.chi2.isf(0.01, dof) / dof, color=F.INK2, lw=0.8, ls='--')
    a.text(stats.chi2.isf(0.01, dof) / dof * 1.03, 12, 'p = 0.01\n(~70 channels)', fontsize=7, color=F.INK2,
           va='bottom')
    a.axhline(0.02, color=F.INK2, lw=0.6, ls=':')
    a.text(30, 0.023, '2 %', fontsize=7, color=F.INK2)
    a.set_xscale('log')
    a.set_yscale('log')
    a.set_xlabel("XeRay's misfit: median Poisson deviance per degree of freedom, 1000 spectra (1 = noise only)")
    a.set_ylabel("XeRay's |bias| (fraction of the truth)")
    a.set_title('(a) All 40 synthetic conditions, one dot each.\nRight of the dashed line, the misfit gives the bad fit away',
                loc='left', fontsize=9)
    a.legend(fontsize=7, loc='lower right')
    example(fig, gs[1], 'co_by_fe', 'b', '\nThe fit looks perfect: the Gaussian takes in Fe Kβ, 0.13 keV away')
    example(fig, gs[2], 'counts_10000', 'c', '\nThe answer is right, but the misfit test rejects it. Likely (reasoned): Kα1 and Kα2,\n'
            '23 eV apart, are not one Gaussian, and 10⁴ photons show it', flagged=True)
    fig.suptitle('Does χ² give XeRay away? Mostly yes: every scatter failure has a misfit of 4–55 per degree of freedom. '
                 'Not when a neighbouring line or few counts are the problem, and it also flags right answers at '
                 'high counts', x=0.01, ha='left', fontsize=10.5, fontweight='bold')
    fig.subplots_adjust(left=0.05, right=0.99, top=0.83, bottom=0.08)
    fig.savefig(os.path.join(HERE, 'out', 'PX4_xeray_chi2.png'), dpi=140)
    plt.close(fig)


if __name__ == '__main__':
    main()
