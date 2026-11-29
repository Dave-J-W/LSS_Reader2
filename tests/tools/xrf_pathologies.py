"""XRF shootout pathologies (#144): figures of the bad fits, and whether a misfit test gives them away.

    python tests/tools/xrf_pathologies.py --out docs/studies/xrf_shootout/pathologies [--parts all] [--jobs 14]

Parts (``--parts``, comma-separated; default all):

- ``check``: the run's own seeds reproduce the committed scores (XeRay and the reader's best at 14 keV and Br 14 keV);
- ``xeray``: ``PX1_xeray_wins.png`` (XeRay accurate, its error bars 20 % too small) and
  ``PX2_xeray_fails.png`` (+529 %, +1032 %);
- ``gallery``: ``PX3_gallery.png``, six bad fits of other methods, one spectrum each;
- ``chi2``: the misfit (Poisson deviance in the line window) of XeRay and the reader on all spectra of the
  run (``chi2_rows.csv``, about 3 MB), its summary per condition (``chi2_summary.json``) and
  ``PX4_xeray_chi2.png``: does the misfit give XeRay away?

**Inputs are public:** the committed synthetic run (``docs/studies/xrf_shootout/run/``: conditions,
calibration, scores; ``wins.csv``) and the synthetic generator, through ``xrf_shootout``. The spectra are
redrawn from the run's own seeds: series ``rep`` of a condition is ``np.random.default_rng([20261125, ci,
rep])``, with ``ci`` the condition's row in ``run/conditions.csv``. Needs the shootout's environment
(PyMca5, scikit-beam and xraylarch for the gallery; ``README.md`` of the study) and ``PYTHONUTF8=1``.

**Which spectra the figures show:** PX1 and PX2, the spectrum whose XeRay estimate is the median of the 1000;
PX3, series 0 spectrum 0 of each condition; PX4, among series 0–4, the spectrum with the median p-value
and the middle one of those flagged.

Ported from the XRF session's prototypes (``parked/xrf_pathologies/``, 2026-11-26, on the branch
``claude/local-data-xrf-pathologies``; its ``HANDOFF.md`` has runtimes and what was learned). The figure
code is theirs, unchanged but for paths; ``docs/studies/xrf_shootout/pathologies.md`` reads the figures.
"""
import argparse
import csv
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(REPO)
for _p in (REPO, os.path.join(REPO, 'tests'), os.path.join(REPO, 'tests', 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib                                # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                  # noqa: E402
from scipy import stats                          # noqa: E402

import xrf_shootout as xs                        # noqa: E402
import xrf_shootout_figures as F                 # noqa: E402
import xrf_walkthrough as W                      # noqa: E402

OUT = 'docs/studies/xrf_shootout/pathologies'

# ---- the run and its seeds (common.py)
RUN = 'docs/studies/xrf_shootout/run'
CONDS = xs.conditions()
ORDER = [r['condition'] for r in csv.DictReader(open(os.path.join(RUN, 'conditions.csv'), encoding='utf-8'))]
K = {(r['condition'], r['method']): float(r['k']) for r in csv.DictReader(open(os.path.join(RUN, 'calibration.csv'),
                                                                               encoding='utf-8'))}
SCORES = {(r['condition'], r['method']): r for r in csv.DictReader(open(os.path.join(RUN, 'scores.csv'), encoding='utf-8'))}
# Larch with the beam in keV (#144) has its own run: its calibration factors are in other units
RUN_KEV = 'docs/studies/xrf_shootout/run_larch_kev'
K_KEV = {(r['condition'], r['method']): float(r['k'])
         for r in csv.DictReader(open(os.path.join(RUN_KEV, 'calibration.csv'), encoding='utf-8'))}
SCORES_KEV = {(r['condition'], r['method']): r
              for r in csv.DictReader(open(os.path.join(RUN_KEV, 'scores.csv'), encoding='utf-8'))}


def draws(name, reps):
    """The run's own series: (spec, truth, [counts of rep r]) with its seeds."""
    c = CONDS[name]
    ci = ORDER.index(name)
    spec = c.spectrum()
    truth = xs.mm.family_photons(spec, c.target)
    out = []
    for rep in reps:
        rng = np.random.default_rng([20261125, ci, rep])
        out.append([spec.draw(rng) for _ in range(c.series)])
    return c, spec, truth, out


def xeray_fit(cond, e, y):
    """xs.xeray for one spectrum, keeping the fitted curve: (area, err, x, curve, line, params)."""
    from scipy.optimize import least_squares
    lo, hi = cond.box_range()
    box = (e >= lo) & (e <= hi)
    x = e[box]
    step = float(np.median(np.diff(e)))
    yy = y[box]
    peak = cond.line
    base = np.mean([np.mean(yy[:5]), np.mean(yy[-5:])])
    rng = float(np.ptp(yy))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(yy))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf,
                   max(float(np.mean(yy)), float(np.min(yy)) + 1e-9)])
    a0 = np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(a0, lb + 1e-9 * span, ub - 1e-9 * span)

    def f(a):
        return a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2) + a[3] * x + a[4] - yy
    a = least_squares(f, a0, bounds=(lb, ub), method='trf').x
    area = a[0] * a[2] * math.sqrt(2 * math.pi) / step
    curve = f(a) + yy
    line = a[3] * x + a[4]
    return float(area), float(math.sqrt(max(np.sum(yy), 1.0))), x, yy, curve, line, a, (lb, ub)


def score(est, err, truth):
    est, err = np.asarray(est, float), np.asarray(err, float)
    ok = np.isfinite(est)
    rel = est[ok] / truth - 1
    pull = (est[ok] - truth) / err[ok]
    return dict(n=int(ok.sum()), bias=float(rel.mean()), sd=float(rel.std(ddof=1)),
                pull_mean=float(pull.mean()), pull_sd=float(pull.std(ddof=1)), rel=rel, pull=pull)


# ---- check (check.py)
def check_part():
    """Reproduce the committed XeRay and reader scores from the run's seeds."""
    for name in ('hard_14keV', 'br_14keV'):
        c, spec, truth, series = draws(name, range(100))
        for m in ('xeray', 'p1p2p3'):
            est, err = [], []
            for counts in series:
                r = xs.run_method(m, c, [spec] * c.series, counts)
                for v in r:
                    est.append(np.nan if v is None else v[0] / K[(name, m)])
                    err.append(np.nan if v is None else v[1] / K[(name, m)])
            s = score(est, err, truth)
            ref = SCORES[(name, m)]
            print('%-11s %-7s bias %+.4f (run %+.4f)  pull sd %.3f (run %.3f)  n %d' % (
                name, m, s['bias'], float(ref['bias']), s['pull_sd'], float(ref['pull_sd']), s['n']))


# ---- XeRay: where it wins, and how its error bars fail (fig_xeray.py)
XC, RC = F.COLOR['xeray'], F.COLOR['p1p2p3']
READER_BEST = 'p1p2p3'


def run(name, reps=range(100)):
    """Every spectrum of the run for XeRay and the reader's best, calibrated."""
    c, spec, truth, series = draws(name, reps)
    est = {'xeray': [], READER_BEST: []}
    err = {'xeray': [], READER_BEST: []}
    for counts in series:
        for m in est:
            r = xs.run_method(m, c, [spec] * c.series, counts)
            for v in r:
                est[m].append(np.nan if v is None else v[0] / K[(name, m)])
                err[m].append(np.nan if v is None else v[1] / K[(name, m)])
    return c, spec, truth, series, {m: np.array(est[m]) for m in est}, {m: np.array(err[m]) for m in err}


def pick(est, truth, q):
    """The index of the spectrum whose estimate sits at quantile q."""
    v = np.where(np.isfinite(est), est, np.inf)
    target = np.nanquantile(est, q)
    return int(np.argmin(abs(v - target)))


def draw_one(ax, rx, c, spec, counts, j, name, truth, show_reader=True):
    """Spectrum j of one series in the line window: data, XeRay's fit, the reader's fit, the true line."""
    e = spec.energy
    y = counts[j].astype(float)
    area, err, x, yy, curve, base, a, _ = xeray_fit(c, e, y)
    k = K[(name, 'xeray')]
    lo, hi = c.box_range()
    sel = (e >= lo) & (e <= hi)
    line_true = spec.part([c.target])[sel]
    scat_true = spec.expected[sel] - line_true
    ax.errorbar(x, yy, yerr=np.sqrt(np.maximum(yy, 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED, elinewidth=0.6,
                label='one spectrum (counts, ±√counts)', zorder=3)
    ax.plot(x, scat_true, color=F.MUTED, lw=1.0, ls=':', label='true scatter under the line')
    ax.plot(x, scat_true + line_true, color=F.MUTED, lw=1.2, label='true scatter + true line')
    ax.plot(x, curve, color=XC, lw=1.8, label='XeRay: Gaussian + straight line')
    ax.plot(x, base, color=XC, lw=1.0, ls='--', label="XeRay's straight line (its background)")
    txt = 'XeRay %.0f ± %.0f photons' % (area / k, err / k)
    if show_reader:
        xx, data, ref, each = W._reader_fit(READER_BEST, c, spec, counts)
        r = each[j] if each else None
        if r is not None:
            mu = r.model(xx) * xs.SCALE
            s2 = (xx >= lo) & (xx <= hi)
            ax.plot(xx[s2], mu[s2], color=RC, lw=1.4, label='reader: Poisson fit + fixed width + escapes removed')
            step = float(np.median(np.abs(np.diff(xx))))
            kr = K[(name, READER_BEST)]
            txt += ';  reader %.0f ± %.0f' % (r.peaks[0].area / step * xs.SCALE / kr,
                                              r.peaks[0].area_err / step * xs.SCALE / kr)
    ax.set_title('%s\n%s;  truth %.0f' % (F.cond_name(name), txt, truth), loc='left', fontsize=9)
    if rx is not None:
        rx.axhline(0, color=F.INK2, lw=0.6)
        rx.bar(x, (yy - curve) / np.sqrt(np.maximum(curve, 1)), width=float(np.median(np.diff(x))) * 0.8, color=XC,
               alpha=0.8)
        rx.set_ylabel("XeRay's miss /\nits noise", fontsize=8)
        rx.set_xlabel('energy (keV)')
    return area / k


def fig_wins():
    name = 'hard_14keV'
    c, spec, truth, series, est, err = run(name)
    fig = plt.figure(figsize=(16, 7.2))
    gs = fig.add_gridspec(2, 3, height_ratios=(2.4, 1), width_ratios=(1.35, 1, 1))
    ax, rx = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    j = pick(est['xeray'], truth, 0.5)
    draw_one(ax, rx, c, spec, series[j // c.series], j % c.series, name, truth)
    ax.legend(fontsize=6.8, loc='upper left')
    ax.set_ylabel('counts per channel')
    a2 = fig.add_subplot(gs[:, 1])
    a3 = fig.add_subplot(gs[:, 2])
    bins = np.linspace(-5, 5, 41)
    g = np.linspace(-5, 5, 200)
    for m, col, lab in (('xeray', XC, 'XeRay'), (READER_BEST, RC, 'reader')):
        s = score(est[m], err[m], truth)
        a2.hist(s['pull'], bins=bins, density=True, color=col, alpha=0.5,
                label='%s: pull SD %.2f' % (lab, s['pull_sd']))
    a2.plot(g, np.exp(-g ** 2 / 2) / math.sqrt(2 * math.pi), color=F.INK, lw=1, label='honest error bars: N(0, 1)')
    a2.set_xlabel('pull = (estimate − truth) / its own error bar')
    a2.set_title('(b) Pulls over all 1000 spectra:\nXeRay\'s are wider than the bell', loc='left', fontsize=9)
    a2.legend(fontsize=7.5)
    rows = []
    for m, col, lab in (('xeray', XC, 'XeRay'), (READER_BEST, RC, 'reader')):
        s = score(est[m], err[m], truth)
        stated = float(np.nanmedian(err[m])) / truth
        rows.append((lab, col, 100 * s['bias'], 100 * s['sd'], 100 * stated))
    xs_ = np.arange(len(rows))
    a3.bar(xs_ - 0.18, [r[3] for r in rows], 0.34, color=[r[1] for r in rows], label='real spread of the estimates (SD)')
    a3.bar(xs_ + 0.18, [r[4] for r in rows], 0.34, color=[r[1] for r in rows], alpha=0.4, hatch='//',
           label='error bar the method reports (median)')
    for i, r in enumerate(rows):
        a3.text(i - 0.18, r[3] + 0.1, '%.1f %%' % r[3], ha='center', fontsize=8)
        a3.text(i + 0.18, r[4] + 0.1, '%.1f %%' % r[4], ha='center', fontsize=8)
        a3.text(i, -0.9, 'bias %+.1f %%' % r[2], ha='center', fontsize=8, color=F.INK2)
    a3.set_xticks(xs_)
    a3.set_xticklabels([r[0] for r in rows])
    a3.set_ylim(-1.4, max(r[3] for r in rows) * 1.35)
    a3.axhline(0, color=F.INK2, lw=0.6)
    a3.set_ylabel('% of the true photons')
    a3.set_title('(c) Same accuracy, but XeRay says ±%.1f %%\nwhen its answers really scatter ±%.1f %%'
                 % (rows[0][4], rows[0][3]), loc='left', fontsize=9)
    a3.legend(fontsize=7.5, loc='upper right')
    fig.suptitle('XeRay wins: the hard case under a 14 keV beam. Both methods are unbiased (bias within 1 %), '
                 'but XeRay\'s error bars are too small', x=0.01, ha='left', fontsize=10.5, fontweight='bold')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'PX1_xeray_wins.png'), dpi=150)
    plt.close(fig)
    return {m: score(est[m], err[m], truth) for m in est}


def fig_fails():
    fig = plt.figure(figsize=(16, 9.6))
    gs = fig.add_gridspec(2, 3, height_ratios=(1, 1))
    out = {}
    for col_i, name in enumerate(('hard', 'br_14keV')):
        c, spec, truth, series, est, err = run(name)
        out[name] = {m: score(est[m], err[m], truth) for m in est}
        ax = fig.add_subplot(gs[0, col_i])
        j = pick(est['xeray'], truth, 0.5)
        draw_one(ax, None, c, spec, series[j // c.series], j % c.series, name, truth)
        ax.set_xlabel('energy (keV)')
        ax.set_ylabel('counts per channel')
        ax.set_title('(%s) ' % 'ab'[col_i] + ax.get_title(loc='left'), loc='left', fontsize=9)
        if col_i == 0:
            ax.legend(fontsize=6.5, loc='upper left')
        b = fig.add_subplot(gs[1, col_i])
        rel = 100 * (est['xeray'] / truth - 1)
        b.hist(np.clip(rel, -100, 3000), bins=60, color=XC, alpha=0.7, label='XeRay, 1000 spectra')
        rr = 100 * (est[READER_BEST] / truth - 1)
        b.hist(np.clip(rr[np.isfinite(rr)], -100, 3000), bins=60, color=RC, alpha=0.7, label='reader (same spectra)')
        st = 100 * float(np.nanmedian(err['xeray'])) / truth
        m0 = float(np.nanmedian(rel))
        yl = b.get_ylim()[1]
        b.errorbar([m0], [yl * 0.85], xerr=[st], fmt='o', color=F.INK, capsize=4,
                   label="XeRay's own error bar (±%.0f %%), drawn at its median" % st)
        b.set_xlabel('estimate / truth − 1 (%)')
        b.set_ylabel('spectra')
        nr = out[name][READER_BEST]['n']
        b.set_title('(%s) %s, all 1000 spectra. XeRay is off by %+.0f %% on average\n'
                    'and scatters ±%.0f %%, while its error bar says ±%.0f %%: its answers sit\n'
                    '%.0f of its own error bars from the truth (pull mean; 0 is right)%s'
                    % ('cd'[col_i], F.cond_name(name), 100 * out[name]['xeray']['bias'], 100 * out[name]['xeray']['sd'],
                       st, out[name]['xeray']['pull_mean'],
                       '' if nr == 1000 else '.\nThe reader fits %d of them and refuses the rest' % nr),
                    loc='left', fontsize=8.5)
        b.legend(fontsize=7)
    # (e) every condition: XeRay's pull SD against its |bias|
    a = fig.add_subplot(gs[:, 2])
    import csv
    wins = {r['condition']: r for r in csv.DictReader(open(os.path.join(RUN, '..', 'wins.csv'), encoding='utf-8'))}
    for m, col, lab in (('xeray', XC, 'XeRay'), (READER_BEST, RC, 'reader: Poisson fit + fixed width + escapes removed')):
        X, Y, won = [], [], []
        for n in ORDER:
            r = SCORES.get((n, m))
            if not r or r['pull_sd'] in ('', 'nan') or r['bias'] in ('', 'nan'):
                continue
            X.append(max(abs(float(r['bias'])), 1e-4))
            Y.append(float(r['pull_sd']))
            won.append(m == 'xeray' and wins.get(n, {}).get('other_best') == 'xeray')
        X, Y, won = np.array(X), np.array(Y), np.array(won)
        a.scatter(X[~won], Y[~won], s=22, color=col, alpha=0.85, label=lab, lw=0, zorder=3)
        if won.any():
            a.scatter(X[won], Y[won], s=60, facecolor='none', edgecolor=F.INK, lw=1.2,
                      label="XeRay's wins (the others' best method)")
    a.axhspan(0.9, 1.15, color=F.GRID, alpha=0.9, lw=0, zorder=0)
    a.axvline(0.02, color=F.INK2, lw=0.7, ls='--')
    a.text(0.021, 13, '2 %: "accurate"', fontsize=7, color=F.INK2)
    a.set_xscale('log')
    a.set_yscale('log')
    a.set_xlabel('|bias| (fraction of the truth), one dot per condition')
    a.set_ylabel('pull SD (1 = honest error bars; grey band 0.90–1.15)')
    a.set_title('(e) All 40 synthetic conditions: where XeRay is biased,\nits error bars are also far too small',
                loc='left', fontsize=9)
    a.legend(fontsize=7, loc='upper left')
    fig.suptitle('XeRay fails: the same unweighted fit, under harder scatter. It takes the scatter for line, '
                 'and its error bar (√ of all counts in the window) cannot show it', x=0.01, ha='left', fontsize=10.5,
                 fontweight='bold')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'PX2_xeray_fails.png'), dpi=150)
    plt.close(fig)
    return out



def xeray_part():
    w = fig_wins()
    f = fig_fails()
    res = {'wins': {m: {k: v for k, v in s.items() if k not in ('rel', 'pull')} for m, s in w.items()},
           'fails': {n: {m: {k: v for k, v in s.items() if k not in ('rel', 'pull')} for m, s in d.items()}
                     for n, d in f.items()}}
    print(json.dumps(res, indent=1))
    return res


# ---- a gallery of bad fits, one spectrum each (fig_gallery.py)
def run_bias(name, m):
    r = SCORES.get((name, m), {})
    b = r.get('bias', '')
    f = float(r.get('failed', 0) or 0) / max(float(r.get('n', 1) or 1), 1)
    return (float(b) if b not in ('', 'nan') else math.nan), f


def truth_parts(c, spec, lo, hi):
    e = spec.energy
    sel = (e >= lo) & (e <= hi)
    line = spec.part([c.target])
    return sel, line, spec.expected - line


def panel_frame(fig, cell):
    g = cell.subgridspec(2, 1, height_ratios=(2.4, 1), hspace=0.05)
    ax = fig.add_subplot(g[0])
    rx = fig.add_subplot(g[1], sharex=ax)
    plt.setp(ax.get_xticklabels(), visible=False)
    return ax, rx


def residuals(rx, x, y, mu, col):
    rx.axhline(0, color=F.INK2, lw=0.6)
    rx.bar(x, np.clip((y - mu) / np.sqrt(np.maximum(mu, 1)), -8, 8), width=float(np.median(np.diff(x))) * 0.9,
           color=col, alpha=0.8, lw=0)
    rx.set_ylim(-8, 8)
    rx.set_ylabel('miss /\nits noise', fontsize=7)
    rx.set_xlabel('energy (keV)')


def truth_lines(ax, x, scat, line):
    ax.plot(x, scat, color=F.MUTED, lw=1.0, ls=':', label='true scatter')
    ax.plot(x, scat + line, color=F.MUTED, lw=1.3, label='true scatter + true line')


def p_window(fig, cell):
    """(a) the window sum on the hard case: it counts the scatter as line."""
    name = 'hard'
    c, spec, truth, series = draws(name, [0])
    y = series[0][0].astype(float)
    lo, hi = c.box_range()
    sel, line, scat = truth_parts(c, spec, lo - 0.5, hi + 0.5)
    e = spec.energy
    ax = fig.add_subplot(cell)
    w = (e >= lo) & (e <= hi)
    ax.step(e[sel], y[sel], where='mid', color=F.INK, lw=0.7, label='one spectrum (counts)')
    ax.fill_between(e[w], 0, scat[w], step='mid', color=F.MUTED, alpha=0.35, lw=0, label='scatter inside the window')
    ax.fill_between(e[w], scat[w], scat[w] + line[w], step='mid', color=F.COLOR['p1'], alpha=0.6, lw=0,
                    label='line inside the window')
    est = y[w].sum() / K[(name, 'window')]
    b, _ = run_bias(name, 'window')
    ax.set_title('(a) Window sum, %s\none spectrum: %.0f "photons" for a true 1000; over the run %+.0f %%.\n'
                 'It adds up everything in the window: %.0f %% of it is scatter'
                 % (F.cond_name(name), est, 100 * b, 100 * scat[w].sum() / (scat[w].sum() + line[w].sum())),
                 loc='left', fontsize=8.5)
    ax.set_xlabel('energy (keV)')
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_refused(fig, cell):
    """(b) the reader's Poisson fit refuses most series of the hard case: an honest failure."""
    name = 'hard'
    c, spec, truth, series = draws(name, [0])
    counts = series[0]
    x, data, ref, each = W._reader_fit('p1', c, spec, counts)
    lo, hi = c.box_range()
    tot = np.sum(counts, axis=0).astype(float)
    e = spec.energy
    sel, line, scat = truth_parts(c, spec, lo, hi)
    ax = fig.add_subplot(cell)
    ax.errorbar(e[sel], tot[sel], yerr=np.sqrt(np.maximum(tot[sel], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='the series\' sum (10 spectra): what the reader fits first')
    truth_lines(ax, e[sel], 10 * scat[sel], 10 * line[sel])
    ax.axvline(c.line, color=F.COLOR['p1'], lw=0.8, ls=':', label='where the Zn Kα line is (%.2f keV)' % c.line)
    import re
    mm_ = re.search(r'peak at ([0-9.]+)', ref.message)
    if mm_:
        ax.axvline(float(mm_.group(1)), color=F.COLOR['p1'], lw=1.6,
                   label="where the reader's fit put the peak (%s keV): the window's edge" % mm_.group(1))
    b, f = run_bias(name, 'p1')
    msg = ref.message.split(': try')[0]
    ax.set_title('(b) Reader, Poisson fit (the default until 2026-11-26), %s\nrefused in %.0f %% of the series. Its reason here:\n"%s"'
                 % (F.cond_name(name), 100 * f, msg.replace('; ', ';\n ')), loc='left', fontsize=8.5)
    ax.text(0.98, 0.04, 'An honest failure: no number\nrather than a wrong one.\n'
            'Where it does fit (20 %% of series), %+.0f %%' % (100 * b), transform=ax.transAxes, ha='right',
            fontsize=7.5, color=F.INK2)
    ax.set_xlabel('energy (keV)')
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_pymca(fig, cell):
    """(c) PyMca on the hard case: its SNIP background takes part of the line."""
    name = 'hard'
    c, spec, truth, series = draws(name, [0])
    y = series[0][0].astype(float)
    m, xmin, xmax = xs._pymca_theory(c, False)
    xch = np.arange(1, len(y) + 1, dtype=float)
    a, b0, _ = c.calib
    m.setData(xch, y, xmin=xmin, xmax=xmax, calibration=[a, b0, 0.0])
    m.estimate()
    m.startfit(digest=0)
    r = m.digestresult()
    en = np.asarray(r['energy'])
    lo, hi = c.box_range()
    zoom = (en >= lo - 0.15) & (en <= hi + 0.15)
    ax, rx = panel_frame(fig, cell)
    yd, yf, cont = np.asarray(r['ydata']), np.asarray(r['yfit']), np.asarray(r['continuum'])
    ax.errorbar(en[zoom], yd[zoom], yerr=np.sqrt(np.maximum(yd[zoom], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    e = spec.energy
    sel = (e >= en[zoom].min()) & (e <= en[zoom].max())
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    col = F.COLOR['pymca']
    ax.plot(en[zoom], yf[zoom], color=col, lw=1.5, label='PyMca: whole-spectrum fit')
    ax.plot(en[zoom], cont[zoom], color=col, lw=1.0, ls='--', label='its SNIP background')
    ax.plot(en[zoom], cont[zoom] + np.asarray(r['yZn K'])[zoom], color=col, lw=1.0, ls=':',
            label='its background + its Zn K')
    residuals(rx, en[zoom], yd[zoom], yf[zoom], col)
    est = float(r['Zn K']['fitarea']) / K[(name, 'pymca')]
    bb, _ = run_bias(name, 'pymca')
    ax.set_title('(c) PyMca (default SNIP), %s\none spectrum: %.0f for a true 1000; over the run %+.0f %%.\n'
                 'Its scatter model runs low up the rising side (the misses climb to +5 σ):\n'
                 'its curve bends under the data there, and the line it reports is 20 %% short'
                 % (F.cond_name(name), est, 100 * bb),
                 loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_pyxrf(fig, cell):
    """(d) PyXRF on the hard case: the line goes to zero."""
    from skbeam.core.fitting import xrf_model as xm
    from skbeam.core.fitting.background import snip_method
    name = 'hard'
    c, spec, truth, series = draws(name, [0])
    counts = series[0]
    e = spec.energy
    lo, hi = c.fit_range()
    sel = (e >= lo) & (e <= hi)
    ch = np.arange(1, len(e) + 1, dtype=float)[sel]
    names = [k.replace(' ', '_') for k in c.elements]
    p = xs._sk_params(c)
    xm.set_parameter_bound(p, 'fit_with_tail')
    for k in ('e_offset', 'e_linear', 'e_quadratic', 'fwhm_offset', 'fwhm_fanoprime', 'coherent_sct_energy'):
        p[k]['bound_type'] = 'fixed'
    tot = np.sum(counts, axis=0)[sel]
    ms = xm.ModelSpectrum(p, names)
    ms.assemble_models()
    bg = snip_method(tot, p['e_offset']['value'], p['e_linear']['value'], 0.0,
                     width=p['non_fitting_values']['background_width'])
    rr = ms.model_fit(ch, tot - bg, weights=1 / np.sqrt(np.maximum(tot, 1)))
    xm.update_parameter_dict(p, rr)
    y = counts[0][sel].astype(float)
    _, comp, area = xm.linear_spectrum_fitting(ch, y, p, elemental_lines=names, weights=1 / np.maximum(y, 1))
    en = e[sel]
    blo, bhi = c.box_range()
    zoom = (en >= blo - 0.15) & (en <= bhi + 0.15)
    ax, rx = panel_frame(fig, cell)
    ax.errorbar(en[zoom], y[zoom], yerr=np.sqrt(np.maximum(y[zoom], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    line = spec.part([c.target])
    truth_lines(ax, en[zoom], (spec.expected - line)[sel][zoom], line[sel][zoom])
    col = F.COLOR['pyxrf']
    total = np.sum([np.asarray(v) for v in comp.values()], axis=0)
    ax.plot(en[zoom], total[zoom], color=col, lw=1.5, label='PyXRF: its model, all components')
    zn = np.asarray(comp.get(c.target.replace(' ', '_'), np.zeros_like(total)))
    ax.plot(en[zoom], zn[zoom], color=col, lw=1.0, ls=':', label='its Zn K component')
    residuals(rx, en[zoom], y[zoom], total[zoom], col)
    est = float(area.get(c.target.replace(' ', '_'), 0.0)) / K[(name, 'pyxrf')]
    bb, _ = run_bias(name, 'pyxrf')
    ax.set_title('(d) PyXRF, %s\none spectrum: %.0f for a true 1000; over the run %+.0f %%.\n'
                 'Its scatter shape, fitted to the whole series, sits above the data under the line;\n'
                 'its fit may not make Zn negative, so the best it can do is Zn = 0'
                 % (F.cond_name(name), est, 100 * bb), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_larch(fig, cell):
    """(e) Larch, each spectrum alone, on Lu L lines. Until the keV fix (#144) this showed a runaway
    amplitude (+8676 % over the run); it now shows what limits Larch: its scatter model."""
    name = 'lu_L_10keV'
    c, spec, truth, series = draws(name, [0])
    y = series[0][0].astype(float)
    m, res = xs._larch_fit(c, spec.energy, y)
    en = np.asarray(m.best_en) if hasattr(m, 'best_en') and m.best_en is not None else spec.energy
    bf = np.asarray(m.best_fit)
    lo, hi = c.box_range()
    zoom = (en >= lo - 1.0) & (en <= hi + 1.0)
    e = spec.energy
    sel = (e >= en[zoom].min()) & (e <= en[zoom].max())
    ax, rx = panel_frame(fig, cell)
    ax.errorbar(e[sel], y[sel], yerr=np.sqrt(np.maximum(y[sel], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    col = F.COLOR['larch']
    ax.plot(en[zoom], bf[zoom], color=col, lw=1.5, label='Larch: its best fit')
    lu = m.comps.get('Lu') if hasattr(m, 'comps') else None
    if lu is not None:
        lu = np.asarray(lu)
        ax.plot(en[zoom], lu[zoom], color=col, lw=1.0, ls=':', label='its Lu component')
    yy = np.interp(en[zoom], e, y)
    residuals(rx, en[zoom], yy, bf[zoom], col)
    # Larch now gets the beam in keV (#144): its calibration and scores are those of run_larch_kev/, not run/
    est = float(m.result.params['amp_lu'].value) / K_KEV[(name, 'larch_each')]
    bb = float(SCORES_KEV[(name, 'larch_each')]['bias'])
    ax.set_title('(e) Larch, each spectrum alone, %s (beam in keV, started from the counts)\n'
                 'one spectrum: %.0f for a true %.0f; over the run %+.0f %% (run_larch_kev).\n'
                 'Its scatter model cannot follow the rising scatter: the misses run from about -4 to\n'
                 'beyond +8 of its noise across the window, and the Lu amplitude trades against them'
                 % (F.cond_name(name), est, truth, 100 * bb), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')
    return lu is not None


def p_dataweights(fig, cell):
    """(f) the old data weights at low counts: the fit is pulled down onto the low channels."""
    name = 'counts_60'
    c, spec, truth, series = draws(name, [0])
    counts = series[0]
    lo, hi = c.box_range()
    ax, rx = panel_frame(fig, cell)
    j = 0
    cal = spec.calib
    data = [xs._normalise(cc, cal) for cc in counts]
    xx = data[0][:, 0]
    o = W.peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(c.line,), x_range=(lo, hi),
                           window=50.0)
    res = {}
    for wgt in ('data', 'poisson'):
        ref, each = W.peaks.fit_series(xx, [d[:, 1] for d in data], [d[:, 2] for d in data], o, weights=wgt)
        res[wgt] = each[j] if each else None
    s2 = (xx >= lo) & (xx <= hi)
    y = data[j][:, 1] * xs.SCALE
    ax.errorbar(xx[s2], y[s2], yerr=data[j][s2, 2] * xs.SCALE, fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum, with the error bars the data give (√counts; 1 for 0)')
    e = spec.energy
    sel = (e >= lo) & (e <= hi)
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    step = float(np.median(np.abs(np.diff(xx))))
    txt = []
    for wgt, col, lab in (('data', F.COLOR['fit_data'], 'fit weighted by the data\'s error bars (old)'),
                          ('poisson', F.COLOR['p1'], 'Poisson fit (the default until 2026-11-26)')):
        r = res[wgt]
        if r is None:
            continue
        mu = r.model(xx) * xs.SCALE
        ax.plot(xx[s2], mu[s2], color=col, lw=1.5, label=lab)
        k = K[(name, 'fit_data' if wgt == 'data' else 'p1')]
        txt.append('%s %.0f' % ('old weights' if wgt == 'data' else 'Poisson', r.peaks[0].area / step * xs.SCALE / k))
    mu = res['data'].model(xx) * xs.SCALE
    residuals(rx, xx[s2], y[s2], mu[s2], F.COLOR['fit_data'])
    bb, _ = run_bias(name, 'fit_data')
    bp, _ = run_bias(name, 'p1')
    ax.set_title('(f) Reader, fit with the old data weights, %s\none spectrum: %s, for a true %.0f; over the run '
                 '%+.0f %% (Poisson %+.0f %%).\nA channel with 1 count claims ±1: the low channels pull the curve down'
                 % (F.cond_name(name), ', '.join(txt), truth, 100 * bb, 100 * bp), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper right')


def gallery_part():
    fig = plt.figure(figsize=(19, 12.5))
    gs = fig.add_gridspec(2, 3, hspace=0.42, wspace=0.22)
    for cell, f in zip((gs[0, 0], gs[0, 1], gs[0, 2], gs[1, 0], gs[1, 1], gs[1, 2]),
                       (p_window, p_refused, p_pymca, p_pyxrf, p_larch, p_dataweights)):
        try:
            f(fig, cell)
        except Exception as exc:                   # keep the other panels
            import traceback
            traceback.print_exc()
            print('panel', f.__name__, 'failed:', exc)
    fig.suptitle('Pathological fits in the synthetic shootout: one spectrum each, the truth drawn in grey '
                 '(the run\'s own spectra and seeds; "over the run" is the committed bias)', x=0.01, ha='left',
                 fontsize=11, fontweight='bold')
    fig.subplots_adjust(left=0.05, right=0.99, top=0.9, bottom=0.05)
    fig.savefig(os.path.join(OUT, 'PX3_gallery.png'), dpi=140)
    plt.close(fig)




# ---- the misfit of XeRay and the reader on every spectrum (chi2_all.py)
def dev(y, mu):
    """Poisson deviance, 2 Σ [y ln(y/μ) − (y − μ)]: the misfit measure for counts. Unlike Pearson's
    Σ (y − μ)²/μ it does not blow up where the model is near 0 and a channel holds a count."""
    y = np.asarray(y, float)
    t = np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / mu), 0.0)
    return float(2 * np.sum(t - (y - mu)))


def _chi2_one(name):
    xs._quiet()
    c, spec, truth, series = draws(name, range(100))
    e = spec.energy
    lo, hi = c.box_range()
    rows = []
    kx = K[(name, 'xeray')]
    kr = K[(name, 'p1p2p3')]
    for rep, counts in enumerate(series):
        try:
            xx, data, ref, each = W._reader_fit('p1p2p3', c, spec, counts)
        except Exception:
            each = []
        step = None
        for j, y in enumerate(counts):
            y = y.astype(float)
            area, err, x, yy, curve, base, a, _ = xeray_fit(c, e, y)
            mu = np.maximum(curve, 1e-3)
            chx = dev(yy, mu)
            pear = float(np.sum((yy - mu) ** 2 / mu))
            n = len(yy)
            row = dict(condition=name, rep=rep, spectrum=j, truth=truth, n=n,
                       xeray=area / kx, xeray_err=err / kx, xeray_chi2=chx, xeray_pearson=pear, xeray_dof=n - 5)
            if each:
                r = each[j]
                s2 = (xx >= lo) & (xx <= hi)
                mr = np.maximum(r.model(xx)[s2] * xs.SCALE, 1e-3)
                yr = data[j][s2, 1] * xs.SCALE           # escapes removed: what the reader fitted
                step = float(np.median(np.abs(np.diff(xx))))
                row.update(reader=r.peaks[0].area / step * xs.SCALE / kr,
                           reader_err=r.peaks[0].area_err / step * xs.SCALE / kr,
                           reader_chi2=dev(yr, mr), reader_pearson=float(np.sum((yr - mr) ** 2 / mr)),
                           reader_dof=int(s2.sum()) - 4)
            rows.append(row)
    return rows



def chi2_rows_part(jobs):
    names = list(ORDER)
    out = []
    with ProcessPoolExecutor(jobs) as ex:
        for rows in ex.map(_chi2_one, names):
            out += rows
            print(rows[0]['condition'], len(rows), flush=True)
    keys = []
    for r in out:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(os.path.join(OUT, 'chi2_rows.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in out:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else v) for k, v in r.items()})


# ---- per condition: XeRay's misfit, the share flagged, its bias (chi2_summary.py)
def chi2_summary_part():
    R = list(csv.DictReader(open(os.path.join(OUT, 'chi2_rows.csv'), encoding='utf-8')))
    f = lambda v: float(v) if v not in ('', None) else np.nan
    by = {}
    for r in R:
        by.setdefault(r['condition'], []).append(r)
    wins = {r['condition']: r for r in csv.DictReader(open('docs/studies/xrf_shootout/wins.csv', encoding='utf-8'))}
    out = []
    print('%-14s %8s %6s %6s %6s | %6s %6s | %6s %7s' % ('condition', 'xbias', 'xchi', 'xflag', 'rchi', 'rflag', 'x>r*1.5',
                                                         'kept', 'keptbias'))
    for name in ORDER:
        rows = by[name]
        t = f(rows[0]['truth'])
        xe = np.array([f(r['xeray']) for r in rows])
        xc = np.array([f(r['xeray_chi2']) / f(r['xeray_dof']) for r in rows])
        xp = np.array([stats.chi2.sf(f(r['xeray_chi2']), f(r['xeray_dof'])) for r in rows])
        rc = np.array([f(r.get('reader_chi2')) / f(r.get('reader_dof')) if r.get('reader_chi2') else np.nan for r in rows])
        rp = np.array([stats.chi2.sf(f(r['reader_chi2']), f(r['reader_dof'])) if r.get('reader_chi2') else np.nan
                       for r in rows])
        flag = xp < 0.01
        rel = xe / t - 1
        kept = ~flag
        both = np.isfinite(rc)
        worse = (xc > 1.5 * rc)[both] if both.any() else np.array([])
        d = dict(condition=name, xbias=float(np.mean(rel)), xchi=float(np.median(xc)), xflag=float(np.mean(flag)),
                 rchi=float(np.nanmedian(rc)) if both.any() else np.nan,
                 rflag=float(np.nanmean(rp[both] < 0.01)) if both.any() else np.nan,
                 worse=float(np.mean(worse)) if worse.size else np.nan, kept=float(np.mean(kept)),
                 keptbias=float(np.mean(rel[kept])) if kept.any() else np.nan,
                 won=wins.get(name, {}).get('other_best') == 'xeray', n=len(rows))
        out.append(d)
        print('%-14s %+8.3f %6.2f %6.2f %6.2f | %6.2f %6.2f | %6.2f %+7.3f %s' % (
            name, d['xbias'], d['xchi'], d['xflag'], d['rchi'], d['rflag'], d['worse'], d['kept'], d['keptbias'],
            'WON' if d['won'] else ''))
    json.dump(out, open(os.path.join(OUT, 'chi2_summary.json'), 'w'), indent=1)
    return out


# ---- does the misfit give XeRay away? (fig_chi2.py)
S = []
OVERLAP = {'co_by_fe', 'as_by_pb', 'fe_by_mn', 'ga_by_zn', 'zn_cu_0.3', 'zn_cu_1', 'zn_cu_3'}


def chi2_of(c, spec, y):
    area, err, x, yy, curve, base, a, _ = xeray_fit(c, spec.energy, y.astype(float))
    ch = dev(yy, np.maximum(curve, 1e-3))
    dof = len(yy) - 5
    return ch / dof, stats.chi2.sf(ch, dof)


def example(fig, cell, name, letter, note, flagged=False):
    c, spec, truth, series = draws(name, range(5))
    cand = [(chi2_of(c, spec, series[r][k])[1], r, k) for r in range(5) for k in range(c.series)]
    if flagged:                       # a spectrum the misfit test does flag, near the middle of the flagged ones
        cand = sorted(t for t in cand if t[0] < 0.01)
        _, rep, j = cand[len(cand) // 2]
    else:                             # a typical spectrum: its p nearest the median of the 50
        cand = sorted(cand)
        _, rep, j = cand[len(cand) // 2]
    g = cell.subgridspec(2, 1, height_ratios=(2.4, 1), hspace=0.06)
    ax, rx = fig.add_subplot(g[0]), fig.add_subplot(g[1])
    est = draw_one(ax, rx, c, spec, series[rep], j, name, truth, show_reader=False)
    cd, p = chi2_of(c, spec, series[rep][j])
    s = [d for d in S if d['condition'] == name][0]
    ax.set_title('(%s) %s\none spectrum: XeRay %.0f for a true %.0f, misfit %.2f per dof (p = %.2g).\n'
                 'Over 1000 spectra: bias %+.0f %%, flagged (p < 0.01) in %.0f %%. %s'
                 % (letter, F.cond_name(name), est, truth, cd, p, 100 * s['xbias'], 100 * s['xflag'], note),
                 loc='left', fontsize=8.5)
    ax.legend(fontsize=6.5, loc='upper left')
    ax.set_ylabel('counts per channel')
    plt.setp(ax.get_xticklabels(), visible=False)


def chi2_fig_part():
    global S
    S = json.load(open(os.path.join(OUT, 'chi2_summary.json')))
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
    fig.savefig(os.path.join(OUT, 'PX4_xeray_chi2.png'), dpi=140)
    plt.close(fig)




PARTS = ('check', 'xeray', 'gallery', 'chi2')


def main(argv=None):
    global OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--parts', default='all', help='comma-separated: check, xeray, gallery, chi2 (default all)')
    ap.add_argument('--jobs', type=int, default=max(1, min(14, (os.cpu_count() or 2) - 2)),
                    help='workers for the chi2 part')
    a = ap.parse_args(argv)
    OUT = a.out
    os.makedirs(OUT, exist_ok=True)
    want = PARTS if a.parts == 'all' else tuple(a.parts.split(','))
    unknown = set(want) - set(PARTS)
    if unknown:
        ap.error('unknown parts: %s' % ', '.join(sorted(unknown)))
    F.style()
    xs._quiet()
    if 'check' in want:
        check_part()
    if 'xeray' in want:
        xeray_part()
    if 'gallery' in want:
        gallery_part()
    if 'chi2' in want:
        chi2_rows_part(a.jobs)
        chi2_summary_part()
        chi2_fig_part()


if __name__ == '__main__':
    main()
