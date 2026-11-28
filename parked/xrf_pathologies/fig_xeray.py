"""XeRay in the shootout: where it wins, and how its error bars fail (scratch figures)."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C                               # noqa: E402
import matplotlib                                # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                  # noqa: E402
import xrf_walkthrough as W                      # noqa: E402

F = C.F
OUT = os.path.join(HERE, 'out')
os.makedirs(OUT, exist_ok=True)
F.style()
XC, RC = F.COLOR['xeray'], F.COLOR['p1p2p3']
READER_BEST = 'p1p2p3'


def run(name, reps=range(100)):
    """Every spectrum of the run for XeRay and the reader's best, calibrated."""
    c, spec, truth, series = C.draws(name, reps)
    est = {'xeray': [], READER_BEST: []}
    err = {'xeray': [], READER_BEST: []}
    for counts in series:
        for m in est:
            r = C.xs.run_method(m, c, [spec] * c.series, counts)
            for v in r:
                est[m].append(np.nan if v is None else v[0] / C.K[(name, m)])
                err[m].append(np.nan if v is None else v[1] / C.K[(name, m)])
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
    area, err, x, yy, curve, base, a, _ = C.xeray_fit(c, e, y)
    k = C.K[(name, 'xeray')]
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
            mu = r.model(xx) * C.xs.SCALE
            s2 = (xx >= lo) & (xx <= hi)
            ax.plot(xx[s2], mu[s2], color=RC, lw=1.4, label='reader: Poisson fit + fixed width + escapes removed')
            step = float(np.median(np.abs(np.diff(xx))))
            kr = C.K[(name, READER_BEST)]
            txt += ';  reader %.0f ± %.0f' % (r.peaks[0].area / step * C.xs.SCALE / kr,
                                              r.peaks[0].area_err / step * C.xs.SCALE / kr)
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
        s = C.score(est[m], err[m], truth)
        a2.hist(s['pull'], bins=bins, density=True, color=col, alpha=0.5,
                label='%s: pull SD %.2f' % (lab, s['pull_sd']))
    a2.plot(g, np.exp(-g ** 2 / 2) / math.sqrt(2 * math.pi), color=F.INK, lw=1, label='honest error bars: N(0, 1)')
    a2.set_xlabel('pull = (estimate − truth) / its own error bar')
    a2.set_title('(b) Pulls over all 1000 spectra:\nXeRay\'s are wider than the bell', loc='left', fontsize=9)
    a2.legend(fontsize=7.5)
    rows = []
    for m, col, lab in (('xeray', XC, 'XeRay'), (READER_BEST, RC, 'reader')):
        s = C.score(est[m], err[m], truth)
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
    return {m: C.score(est[m], err[m], truth) for m in est}


def fig_fails():
    fig = plt.figure(figsize=(16, 9.6))
    gs = fig.add_gridspec(2, 3, height_ratios=(1, 1))
    out = {}
    for col_i, name in enumerate(('hard', 'br_14keV')):
        c, spec, truth, series, est, err = run(name)
        out[name] = {m: C.score(est[m], err[m], truth) for m in est}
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
    wins = {r['condition']: r for r in csv.DictReader(open(os.path.join(C.RUN, '..', 'wins.csv'), encoding='utf-8'))}
    for m, col, lab in (('xeray', XC, 'XeRay'), (READER_BEST, RC, 'reader: Poisson fit + fixed width + escapes removed')):
        X, Y, won = [], [], []
        for n in C.ORDER:
            r = C.SCORES.get((n, m))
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


if __name__ == '__main__':
    import json
    w = fig_wins()
    f = fig_fails()
    print(json.dumps({'wins': {m: {k: v for k, v in s.items() if k not in ('rel', 'pull')} for m, s in w.items()},
                      'fails': {n: {m: {k: v for k, v in s.items() if k not in ('rel', 'pull')} for m, s in d.items()}
                                for n, d in f.items()}}, indent=1))
