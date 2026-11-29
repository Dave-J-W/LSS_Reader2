"""What "a join that misses" means (DATA_NEEDS 17c): two figures, from public data and pooled tables.

    python tests/tools/join_miss_explainer.py [--out docs/studies/excess_remedy_real/joins]

``C0_what_is_a_miss.png``, the clean test: a join whose two scans have the **same absorber**, so the true factor
is exactly 1 and no foil enters the truth.
  A. a released real join (before 2019, public under the owner's ruling; ``released_join.csv``): the two scans
     where they overlap, the later one × the factor the reader's joint fit finds;
  B. that factor against 1: the pull z = ln(fitted) / σ_fit, a hit;
  C. the same join with the later scan's values raised by 5 % (constructed: what a change of the sample or beam
     between the two scans does, the size 17c measured above Qz 0.25): a miss;
  D. the pulls of the steady same-absorber real joins of the owner's later beamtimes (pooled counts,
     ``pull_hist.csv``, made by the private generator) against an honest Gaussian.

``C0b_scored_against_the_foils.png``, the weaker test: a join **across an absorber change**, scored against the
step the calibrated foils predict.
  A. a real NX school join (public) and its fitted factor;
  B. that factor against the foils' step: z = (ln fitted − ln step) / √(σ_fit² + σ_foils²);
  C. how certain the foils are: each foil's thickness error (the fit's and its run-to-run spread), and what a
     step between two settings is known to (lss_core.absorbers; docs/handoff_out/03-answer/ABSORBER_RATIOS.md),
     fitted on the same kind of joins it is now used to score;
  D. the pulls of the steady foil joins against those of the same-absorber joins.

Reads only. Run from the repository root.
"""
import argparse
import csv
import math
import os
import shutil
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
JOIN = 3                      # the NX series' third join: overlap at Qz 0.17
CHANGE = 0.05                 # C: the later scan's values × 1.05
INK = '#222222'
BLUE, GREY, RED = '#2a78d6', '#888888', '#d23'
INPUTS = ('pull_hist.csv', 'released_join.csv', 'step_term_same.csv', 'step_term_foils.csv')


def released_join(path, change=0.0):
    """(a, b, fit) of the released same-absorber join; ``change`` raises b's values by that fraction."""
    rows = list(csv.DictReader(open(path, newline='', encoding='utf-8')))

    def scan(lab, k=1.0):
        q, y, s = (np.array([float(r[c]) for r in rows if r['scan'] == lab]) for c in ('qz', 'R', 'sigma'))
        return patching.Scan(q, y * k, s * k)
    a, b = scan('earlier'), scan('later', 1 + change)
    return a, b, patching.joint_factor(a, b)


def nx_join(join=JOIN):
    """(a, b, fit, ln step, σ step, n_a, n_b) of one NX join and the foils' step."""
    from lss_core.experiment import Experiment
    exp = Experiment(NX)
    r = exp.reflectivity(list(SCANS))
    sc = patching.scans_from_reflectivity(r, r.order)
    a, b = sc[join - 1], sc[join]
    na = exp.scans[r.order[join - 1]].parameters.get('Absorber')
    nb = exp.scans[r.order[join]].parameters.get('Absorber')
    foils = absorbers.calibrated(absorbers.energy_kev(exp.scans[r.order[0]].parameters['Wavelength']))
    ratio, rel = foils.step(na, nb, qz=float(b.q.min()))
    return a, b, patching.joint_factor(a, b), math.log(ratio), rel, na, nb


def pulls(path, group):
    rows = [r for r in csv.DictReader(open(path, newline='', encoding='utf-8')) if r['group'] == group]
    lo = np.array([float(r['z_from']) for r in rows]); hi = np.array([float(r['z_to']) for r in rows])
    n = np.array([int(r['joins']) for r in rows], float)
    return lo, hi, n


def beyond3(lo, hi, n):
    return float(n[(hi <= -3) | (lo >= 3)].sum() / n.sum())


def style(plt):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.6})


def overlap_panel(ax, a, b, fit, title, lab_a, lab_b):
    lo, hi = float(b.q.min()) - 0.03, float(a.q.max()) + 0.03
    ka, kb = (a.q >= lo) & (a.q <= hi), (b.q >= lo) & (b.q <= hi)
    f = fit.factor
    ax.axvspan(float(b.q.min()), float(a.q.max()), color='#f3d9a8', alpha=0.5, lw=0, label='the overlap')
    ax.errorbar(a.q[ka], a.y[ka], a.sigma[ka], fmt='o', ms=4, color=INK, label=lab_a)
    if abs(f - 1) > 0.05:
        ax.errorbar(b.q[kb], b.y[kb], b.sigma[kb], fmt='s', ms=3.5, color='#bbbbbb', mfc='none', label=lab_b)
    ax.errorbar(b.q[kb], b.y[kb] * f, b.sigma[kb] * f, fmt='s', ms=4, color=BLUE, label='later scan × fitted factor %.4f' % f)
    ax.set_yscale('log')
    ax.set(xlabel='Qz (Å⁻¹)', ylabel='R (per monitor, before normalising)')
    ax.set_title(title, fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='upper right')


def number_line(ax, delta, err, truth, s_truth, title, truth_label):
    s = math.hypot(err, s_truth)
    z = (delta - truth) / s
    d = 100 * (delta - truth)
    for k, alpha in ((3, 0.12), (1, 0.3)):
        ax.axvspan(d - 100 * k * s, d + 100 * k * s, color=BLUE, alpha=alpha, lw=0)
    ax.plot([d], [0], 'o', color=BLUE, ms=9, zorder=3)
    ax.axvline(0, color=INK, lw=2)
    ax.text(0, -0.92, ' ' + truth_label, ha='left', va='bottom', fontsize=8.5, color=INK)
    ax.text(d, 0.12, 'fitted', ha='center', va='bottom', fontsize=8.5, color=BLUE)
    lim = max(4.2 * 100 * s, abs(d) + 1.5 * 100 * s)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-1, 1.25)
    ax.set_yticks([])
    ax.set_xlabel('ln(fitted factor) − ln(truth), % (dark band: ±1 stated error, pale: ±3)')
    verdict = 'a hit (within ±1 error)' if abs(z) < 1 else ('a hit (within ±3 errors)' if abs(z) < 3 else 'A MISS (beyond ±3 errors)')
    err_txt = ('stated error σ = σ_fit = %.2f %%' % (100 * s)) if s_truth == 0 else (
        'stated error σ = √(σ_fit² + σ_foils²) = √(%.2f² + %.2f²) = %.2f %%' % (100 * err, 100 * s_truth, 100 * s))
    ax.text(0.02, 0.97, 'step error d = %+.2f %%\n%s\npull z = d / σ = %+.1f  →  %s' % (d, err_txt, z, verdict),
            transform=ax.transAxes, fontsize=8.5, va='top', color=INK,
            bbox=dict(facecolor='white', edgecolor='#cccccc', boxstyle='round,pad=0.3'))
    ax.set_title(title, fontsize=10, loc='left')
    for side in ('left', 'top', 'right'):
        ax.spines[side].set_visible(False)
    return z


def hist_panel(ax, groups, title):
    x = np.linspace(-10.5, 10.5, 400)
    for (lo, hi, n), col, lab, kind in groups:
        mid, w = 0.5 * (lo + hi), hi - lo
        if kind == 'bar':
            ax.bar(mid, n / n.sum() / w, width=w, color=col, edgecolor='white', label='%s (%d joins; %.1f %% beyond ±3)'
                   % (lab, n.sum(), 100 * beyond3(lo, hi, n)))
        else:
            ax.step(mid, n / n.sum() / w, where='mid', color=col, lw=1.6, label='%s (%d joins; %.1f %% beyond ±3)'
                    % (lab, n.sum(), 100 * beyond3(lo, hi, n)))
    ax.plot(x, np.exp(-x * x / 2) / math.sqrt(2 * math.pi), color=INK, lw=1.3, ls='--', label='honest errors: N(0, 1); 0.27 % beyond ±3')
    for s in (-3, 3):
        ax.axvline(s, color=RED, lw=1.2)
    ax.set_yscale('log')
    ax.set_ylim(1e-4, 3)
    ax.set_xlim(-10.6, 10.6)
    ax.set(xlabel='pull z (the end bars hold everything beyond ±10)', ylabel='share of joins per unit z')
    ax.set_title(title, fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='upper left')


def figure_same(out, plt):
    a, b, fit = released_join(os.path.join(out, 'released_join.csv'))
    _, _, fit2 = released_join(os.path.join(out, 'released_join.csv'), CHANGE)
    same = pulls(os.path.join(out, 'pull_hist.csv'), 'steady, same absorber')
    fig = plt.figure(figsize=(13.5, 9.6))
    fig.text(0.04, 0.975, 'A join "misses" when its fitted scale factor lies more than 3 of its stated errors from the truth.\n'
             'With the same absorber on both scans the truth is exactly 1: %.0f %% of steady real joins miss (honest: 0.27 %%)'
             % (100 * beyond3(*same)), fontsize=12, weight='bold', color=INK, va='top')
    fig.text(0.04, 0.905, 'A join puts the next scan on the curve\'s scale. When no absorber changes between the two scans, '
             'nothing should change the scale: the true factor is 1, known exactly.', fontsize=9.5, color='#444', va='top')
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.98, top=0.84, bottom=0.1, hspace=0.42, wspace=0.22)
    overlap_panel(fig.add_subplot(gs[0, 0]), a, b, fit, 'A. A real join with the same absorber on both scans '
                  '(a released run before 2019)', 'earlier scan', 'later scan as measured')
    number_line(fig.add_subplot(gs[0, 1]), fit.delta, fit.err, 0.0, 0.0, 'B. Score it: the fitted factor against exactly 1',
                'truth: 1 (same absorber)')
    ax = fig.add_subplot(gs[1, 0])
    number_line(ax, fit2.delta, fit2.err, 0.0, 0.0, 'C. Constructed: the later scan %.0f %% brighter (a change between the '
                'scans)' % (100 * CHANGE), 'truth: 1 (same absorber)')
    ax.text(0.56, 0.5, 'The fit follows the data, so the\nfactor moves by %+.1f %%; nothing\nshould have changed it. 17c found\n'
            'steps of this size above Qz 0.25\non same-absorber joins where no\nslit moved and the monitor\nstayed steady.'
            % (100 * (fit2.delta - fit.delta)), transform=ax.transAxes, fontsize=8, color='#444', va='center')
    hist_panel(fig.add_subplot(gs[1, 1]), [(same, GREY, 'steady same-absorber real joins', 'bar')],
               'D. Every steady same-absorber real join scored the same way')
    fig.text(0.04, 0.02, 'Steady: no slit blade moved and Monc/Monp within 3 % across the join. Fit: the reader\'s joint fit '
             '(patching.joint_factor). A: released_join.csv (the two scans\' Qz, R, σ; released for figures, owner, 2026-11-25). '
             'D: pull_hist.csv, pooled counts of the owner\'s later beamtimes (private generator). The weaker test against the '
             'foils: C0b.', fontsize=7.5, color='#666', wrap=True)
    path = os.path.join(out, 'C0_what_is_a_miss.png')
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def figure_foils(out, plt):
    a, b, fit, truth, s_truth, na, nb = nx_join()
    foils = absorbers.calibrated(10.0)
    same = pulls(os.path.join(out, 'pull_hist.csv'), 'steady, same absorber')
    foil = pulls(os.path.join(out, 'pull_hist.csv'), 'steady, foils')
    fig = plt.figure(figsize=(13.5, 9.6))
    hi_s = [r for r in csv.DictReader(open(os.path.join(out, 'step_term_same.csv'), encoding='utf-8')) if r['cls'].startswith('Qz ≥')][0]
    hi_f = [r for r in csv.DictReader(open(os.path.join(out, 'step_term_foils.csv'), encoding='utf-8')) if r['cls'].startswith('Qz ≥')][0]
    fig.text(0.04, 0.975, 'The weaker test: across an absorber change the truth is the step the foils predict, fitted on the '
             'owner\'s own joins.\nLike for like it gives the same answer: above Qz 0.25 steady joins need %.1f %% more error '
             '(same absorber: %.1f %%)' % (float(hi_f['X68_pct']), float(hi_s['X68_pct'])), fontsize=12, weight='bold',
             color=INK, va='top')
    fig.text(0.04, 0.905, 'The foils are "calibrated" by fitting six foil thicknesses to the steps at shared Qz of the owner\'s '
             'own joins (409 clean joins of one year, 10 keV).', fontsize=9.5, color='#444', va='top')
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.98, top=0.84, bottom=0.1, hspace=0.42, wspace=0.22)
    overlap_panel(fig.add_subplot(gs[0, 0]), a, b, fit, 'A. A real join across an absorber change (public NX school data)',
                  'earlier scan (absorber %s)' % na, 'later scan as measured (absorber %s: foils out)' % nb)
    number_line(fig.add_subplot(gs[0, 1]), fit.delta, fit.err, truth, s_truth, 'B. Score it against the foils\' step',
                'truth: the foils\' step')

    ax = fig.add_subplot(gs[1, 0])
    k = np.arange(6)
    mu = foils.mu_per_um
    fit_e = 100 * mu * np.array(absorbers.CAL_FOILS_FIT_ERR_UM)
    run_e = 100 * mu * np.array(absorbers.CAL_FOILS_RUN_UM)
    ax.bar(k - 0.2, fit_e, 0.38, color=GREY, label='the fit\'s own error')
    ax.bar(k + 0.2, run_e, 0.38, color=BLUE, label='run-to-run spread (leave one run out)')
    for i in k:
        ax.text(i + 0.2, run_e[i] + 0.03, '%.1f µm' % absorbers.CAL_FOILS_RUN_UM[i], ha='center', fontsize=7, color='#444')
    ax.axhline(100 * absorbers.CAL_STEP_SCATTER, color=INK, ls='--', lw=1)
    ax.text(5.45, 100 * absorbers.CAL_STEP_SCATTER + 0.03, 'scatter of one step: 0.5 %', ha='right', fontsize=7.5, color=INK)
    ax.set_xticks(k)
    ax.set_xticklabels(['foil %d\n%.0f µm' % (i, t) for i, t in zip(k, absorbers.CAL_FOILS_UM)], fontsize=7.5)
    ax.set(ylabel='error in transmission, %% (1 µm of Al = %.2f %%)' % (100 * mu), ylim=(0, 2.3))
    ax.set_title('C. How certain are the foils? Each foil, and one step', fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='center right', bbox_to_anchor=(1.0, 0.55))
    ax.text(0.02, 0.97, 'A step between two settings (stated error used here):\n'
            '  √(run-to-run of the foils that differ)² ⊕ 0.5 %%, about 0.6–1.2 %%;\n'
            '  × %.1f above Qz 0.25, where single steps scatter more.\n'
            'Tested by predicting runs left out: ±0.6 %% (68 %%) and ±1.6 %% (95 %%)\n'
            'below Qz 0.25; ±3.0 %% (68 %%) above it.\n'
            'The foils and the ×%.1f were fitted on the owner\'s own joins:\n'
            'scoring joins against them is not an independent test.'
            % (absorbers.CAL_HIGH_QZ_SCALE, absorbers.CAL_HIGH_QZ_SCALE), transform=ax.transAxes, fontsize=7.5, va='top',
            color=INK, bbox=dict(facecolor='white', edgecolor='#cccccc', boxstyle='round,pad=0.3'))

    ax = fig.add_subplot(gs[1, 1])
    st = {k: {r['cls']: r for r in csv.DictReader(open(os.path.join(out, 'step_term_%s.csv' % k), newline='', encoding='utf-8'))}
          for k in ('same', 'foils')}
    classes = [c for c in st['foils'] if c in st['same']]
    x = np.arange(len(classes))
    for off, key, col, lab in ((-0.2, 'same', INK, 'same absorber (truth exactly 1)'), (0.2, 'foils', BLUE, 'across an absorber change (foils)')):
        v = [float(st[key][c]['X68_pct']) for c in classes]
        ax.bar(x + off, v, 0.38, color=col, label=lab)
        for i, c in enumerate(classes):
            r = st[key][c]
            ax.text(i + off, v[i] + 0.15, '%s joins\n%.0f %% miss' % (r['n'], 100 * float(r['wild'] or 'nan')), ha='center',
                    fontsize=7.5, color='#444')
    ax.set_xticks(x)
    ax.set_xticklabels(['steady, ' + ('Qz ' if not c.startswith('Qz') else '') + c.replace(' (all ≥ 2 min)', '')
                        for c in classes], fontsize=8)
    ax.set(ylabel='extra step error needed for 68 % inside 1σ, %', ylim=(0, 8.5))
    ax.set_title('D. Like for like, both tests need the same extra error between the scans', fontsize=10, loc='left')
    ax.legend(fontsize=7.5, frameon=False, loc='upper left')
    ax.text(0.02, 0.8, 'Fewer foil joins miss above 0.25\nonly because the foils\' stated\nerror is scaled × %.1f there;\n'
            'the extra error needed\nis the same.' % absorbers.CAL_HIGH_QZ_SCALE, transform=ax.transAxes, fontsize=7.5,
            color='#444', va='top')
    fig.text(0.04, 0.02, 'Steady: no slit blade moved and Monc/Monp within 3 % across the join. Foils: lss_core.absorbers '
             '(CAL_FOILS_UM, CAL_FOILS_FIT_ERR_UM, CAL_FOILS_RUN_UM, CAL_STEP_SCATTER, CAL_HIGH_QZ_SCALE); '
             'docs/handoff_out/03-answer/ABSORBER_RATIOS.md. D: step_term_same.csv and step_term_foils.csv (pooled, private generator).',
             fontsize=7.5, color='#666', wrap=True)
    path = os.path.join(out, 'C0b_scored_against_the_foils.png')
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for name in INPUTS:                      # the committed inputs, when writing elsewhere
        src, dst = os.path.join(OUT, name), os.path.join(a.out, name)
        if not os.path.exists(dst) and os.path.exists(src):
            shutil.copy(src, dst)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    style(plt)
    warnings.simplefilter('ignore')
    print(figure_same(a.out, plt))
    print(figure_foils(a.out, plt))


if __name__ == '__main__':
    main()
