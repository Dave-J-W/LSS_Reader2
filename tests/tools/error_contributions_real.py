"""The error contributions of real reflectivity runs (#213, #241): the Reflectivity tab's split on released data.

    python tests/tools/error_contributions_real.py [--out docs/studies/error_contributions_real]

Reads the small public CSVs beside the figure, made by the owner's PC's private generator
(``sample_data/private/old/scripts/error_budget_released.py``) from four released series of before 2019
(A-D, the C63 series; anonymous under the owner's ruling) with ``lss_core.error_budget.reflectivity``:

- ``breakdown_A.csv``: series A's points, the errors and every part (units of R), under the reader's defaults,
  and the between-scan part and total with ``reflectivity(between_scans=True)`` (17c, off by default);
- ``shares.csv``: per series and Qz band, the median share of the total variance of each part.

``G1_real_error_contributions.png``:
  A. series A, defaults: each part of σ/R against Qz (what the window's Figure 1 shows for NX);
  B. series A, between_scans on: the same, with the step error between scans;
  C. series A-D, by Qz band: the median share of the total variance of each part, defaults (left bar of a pair)
     and between_scans on (right bar).

Reads only. Run from the repository root.
"""
import argparse
import csv
import os
import sys
import textwrap

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join('docs', 'studies', 'error_contributions_real')
PARTS = ('counting_signal', 'counting_background', 'excess', 'monitor', 'patch', 'between_scans')
LABELS = {'counting_signal': 'counting, signal box', 'counting_background': 'counting, background boxes',
          'excess': 'within-scan excess (× 1.12)', 'monitor': 'monitor', 'patch': 'patch scale factors',
          'between_scans': 'between scans (17c step error)'}
COLOURS = {'counting_signal': '#2a78d6', 'counting_background': '#7fb8e8', 'excess': '#f28e2b', 'monitor': '#59a14f',
           'patch': '#c0392b', 'between_scans': '#8e6bbf'}
INK = '#222222'


def read(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def verdict(rows):
    """The headline: which part dominates above Qz 0.1 under the defaults, and what between_scans does there."""
    hi = [r for r in rows if r['mode'] == 'default' and float(r['q_lo']) >= 0.1]
    on = [r for r in rows if r['mode'] == 'between_scans' and float(r['q_lo']) >= 0.25
          and float(r['share_between_scans']) > 0]       # series with a join above 0.25
    patch = np.median([float(r['share_patch']) for r in hi])
    step = np.median([float(r['share_between_scans']) for r in on])
    return ('Real runs: above Qz 0.1 the patch\'s scale factors carry %.0f %% of the variance (median); '
            'with the 17c step error on, that error is %.0f %% above Qz 0.25 (series %s)'
            % (100 * patch, 100 * step, ', '.join(r['series'] for r in on)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    src = os.path.join(ROOT, OUT)
    pts = read(os.path.join(src, 'breakdown_A.csv'))
    rows = read(os.path.join(src, 'shares.csv'))
    q = np.array([float(p['qz']) for p in pts])
    r = np.abs(np.array([float(p['R']) for p in pts]))
    col = {k: np.array([float(p[k]) for p in pts]) for k in pts[0] if k != 'qz'}
    plt.rcParams.update({'font.family': 'sans-serif', 'font.size': 9, 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.grid': True, 'grid.alpha': 0.3})
    fig = plt.figure(figsize=(11, 9.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.38, wspace=0.22, left=0.07, right=0.98, top=0.88,
                          bottom=0.13)
    for k, (mode, title) in enumerate((('default', 'A. Series A, the reader\'s defaults: each part of σ/R'),
                                       ('on', 'B. Series A, between_scans on (17c): the step error joins in'))):
        ax = fig.add_subplot(gs[0, k])
        for p in PARTS:
            y = col['between_scans_on'] if (p == 'between_scans' and mode == 'on') else col[p]
            if p == 'between_scans' and mode == 'default':
                continue
            if mode == 'on' and p == 'patch':
                # the patch part without the step error is the same as under the defaults
                pass
            ax.plot(q, 100 * y / r, '.-', ms=3, lw=1, color=COLOURS[p], label=LABELS[p])
        tot = col['sigma_total_between_scans_on'] if mode == 'on' else col['sigma_total']
        ax.plot(q, 100 * tot / r, '-', lw=1.8, color=INK, label='total (√ diag C)')
        ax.plot(q, 100 * col['sigma_file'] / r, ':', lw=1.2, color='#777777', label='the file\'s error column')
        ax.set_yscale('log')
        ax.set_ylim(1e-3, 30)
        ax.set_xlabel('Qz (Å⁻¹)')
        ax.set_ylabel('σ / R (%)')
        ax.set_title(title, loc='left', fontsize=9.5, color=INK)
        if k == 0:
            ax.legend(fontsize=7.5, loc='lower right', frameon=False, ncol=2)
    ax = fig.add_subplot(gs[1, :])
    series = sorted({rw['series'] for rw in rows})
    bands = sorted({(float(rw['q_lo']), float(rw['q_hi'])) for rw in rows})
    x = 0.0
    ticks, labels = [], []
    for s in series:
        for lo, hi in bands:
            pair = [next((rw for rw in rows if rw['series'] == s and rw['mode'] == m and float(rw['q_lo']) == lo), None)
                    for m in ('default', 'between_scans')]
            if pair[0] is None:
                continue
            for j, rw in enumerate(pair):
                bottom = 0.0
                for p in PARTS:
                    h = float(rw['share_' + p])
                    ax.bar(x + 0.42 * j, h, 0.4, bottom=bottom, color=COLOURS[p], edgecolor='white', lw=0.3)
                    bottom += h
            ticks.append(x + 0.21)
            labels.append('%s\n%.2f–%.2f\n(%s j)' % (s, lo, hi if hi < 1 else 0.6, pair[0]['joins']))
            x += 1.1
        x += 0.5
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylabel('median share of the total variance')
    ax.set_ylim(0, 1.25)
    ax.set_title('C. Series A–D by Qz band (Å⁻¹; j = joins): defaults (left of each pair), between_scans on (right)',
                 loc='left', fontsize=9.5, color=INK)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLOURS[p]) for p in PARTS]
    ax.legend(handles, [LABELS[p] for p in PARTS], fontsize=7.5, ncol=6, loc='upper center', frameon=False)
    fig.text(0.07, 0.975, textwrap.fill(verdict(rows), 105), fontsize=12, color=INK, weight='bold', va='top')
    fig.text(0.07, 0.915, 'lss_core.error_budget.reflectivity on four released real series (before 2019, anonymous): '
             'the parts of each point\'s error, which add in quadrature to its total exactly.', fontsize=9, color=INK)
    fig.text(0.07, 0.015, textwrap.fill('Parts: counting, signal box √N_S/M; background boxes √(N_L+N_R)/2M; excess √(1.12²−1) × '
             'counting; monitor 0.04 % of the frame\'s net sum; patch y·√(WΣWᵀ)ᵢᵢ from the joins\' covariance; '
             'between scans: the joins\' step error X (0 below Qz 0.05, 0.8 % at 0.05–0.25 for joins ≥ 1 min apart, 5.6 % above '
             '0.25;\nBETWEEN_SCANS_17C), folded into the factors\' covariance. Series C and D: their three joins were under 1 min apart and none starts above Qz 0.25, so the term is 0 and their pairs match. '
             'Data: breakdown_A.csv, shares.csv (private generator sample_data/private/old/scripts/error_budget_released.py).', 195),
             fontsize=7, color='#666666')
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, 'G1_real_error_contributions.png')
    fig.savefig(path, dpi=200)
    print(path)


if __name__ == '__main__':
    sys.exit(main())
