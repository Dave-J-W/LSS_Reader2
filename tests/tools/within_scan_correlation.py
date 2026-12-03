"""Correlated error within a reflectivity scan: what C63's 6-point differences can and cannot see (#380, ask 2).

C63 (``excess_scatter.py``) found the stated σ about 12 % too small within scans, from the variance of
6-point differences d_i = Σ_k w_ik ln(y_k / R_F,k), whose weights cancel a smooth curve's local shape. #380
asks whether part of that excess is an error shared by neighbouring points (a drift), which neither
``sigma_meas`` nor the stitch term models. This tool checks, on known truth, what a within-scan test can
tell.

**Three checks.** Every synthetic case has the same total excess as C63: 0.254 of the stated σ² (s = 1.12).
- *The lag pattern.* Two windows ℓ points apart share 6 − ℓ points, so their d's are correlated even for
  independent errors, by Σ_k w_ik w_jk v_k / √(a_i a_j) (v_k the stated variance of ln y_k, a_i = Σ w² v).
  The mean products z_i z_j (z = d / √a) by lag ℓ = 0 … 10, divided by lag 0, are compared with that
  prediction. A correlated error would change the ratios.
- *What C63's estimator reads.* The mean of z² over the windows: s² if the excess is independent.
- *Spaced windows.* The same 6-point difference over every k-th point (k = 1, 2, 3): its passband moves to
  slower changes. For an independent error s² does not depend on k; a correlated one rises with k.

Part of the excess is correlated (an AR(1) of correlation ρ between neighbouring points, in measurement
order, with an amplitude proportional to each point's counting error, as C63's scale is). Windows near a
wild one (|z| > 5 robust σ) are left out with every window that shares a point with it.

**The answer on known truth** (the study's ``summary.md``): the ratios are the same within their spread
whether the excess is independent or correlated, while lag 0 falls (the filter removes most of a
correlated error), and spacing the windows lets the curve's own shape in as fast as a correlated error.
So a within-scan test cannot measure a correlated error, and C63's s counts only the independent part.

    python tests/tools/within_scan_correlation.py --out <dir> [--trials 10] [--series 300] [--workers 6]

Writes ``known_truth.csv`` (each case and estimate: the mean z² at k = 1, 2, 3 and the lag ratios),
``known_truth_lags.csv`` (the mean ratio by lag, with the prediction), ``numbers.json`` and figure
``C1_known_truth.png``. The real-data run (private) imports ``windows``, ``moments``, ``lag_summary``,
``spaced_s2`` and ``figure_real`` from here, so its numbers come from the code checked here.
"""
import argparse
import csv
import json
import math
import os
import sys
import zlib
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))

import excess_scatter as E     # noqa: E402  (C63's window rules and synthetic curves)

LAGS = 10
SKIPS = (1, 2, 3)
TRIM = 5.0                     # a window beyond 5 robust σ is wild: it and every window sharing a point go
MAD = 0.6744897501960817       # median |z| of a unit Gaussian


# ---------------------------------------------------------------------------------------- the estimators
def windows(q, y, s, qc=E.QC_WATER, order=E.DIFF_ORDER):
    """C63's 6-point windows of one scan (``excess_scatter.curvature_terms``: the same points, the same
    weights) with the weight matrix ``Wm`` (window × kept point), each window's first point ``start``, the
    kept points' stated variances ``v`` of ln y, and ``d`` and ``a``. None if there is no window."""
    q, y, s = map(lambda x: np.asarray(x, float), (q, y, s))
    o = np.argsort(q, kind='stable')
    q, y, s = q[o], y[o], s[o]
    ok = E._ok(y, s) & (q >= E.Q_MIN)
    q, y, s = q[ok], y[ok], s[ok]
    n = order + 1
    if len(q) < n:
        return None
    ly = np.log(y / E._fresnel(q, qc))
    v = (s / y) ** 2
    rows, start = [], []
    for i in range(len(q) - order):
        qq = q[i:i + n]
        h = np.diff(qq)
        if np.any(h <= 0) or h.max() > 2.5 * h.min():
            continue
        x = (qq - qq.mean()) / np.ptp(qq)
        w = np.linalg.svd(np.vstack([x ** m for m in range(order)]))[2][-1]
        w = w / np.linalg.norm(w)
        r = np.zeros(len(q))
        r[i:i + n] = w
        rows.append(r)
        start.append(i)
    if not rows:
        return None
    Wm = np.array(rows)
    return dict(Wm=Wm, d=Wm @ ly, a=(Wm ** 2) @ v, start=np.array(start), v=v)


def robust_scale(ts):
    """The pooled robust σ of z = d / √a over every window of ``ts``."""
    z = np.concatenate([t['d'] / np.sqrt(t['a']) for t in ts if t is not None] or [np.ones(1)])
    return float(np.median(np.abs(z)) / MAD)


def _kept(t, scale, trim=TRIM):
    z = t['d'] / np.sqrt(t['a'])
    keep = np.ones(len(z), bool)
    for w0 in t['start'][np.abs(z) > trim * scale]:
        keep &= np.abs(t['start'] - w0) > E.DIFF_ORDER
    return keep, z


def moments(t, scale, lags=LAGS):
    """One scan's sums by lag ℓ = 0 … ``lags``: pairs ``n``, products ``P`` and their squares ``P2``, and the
    prediction for independent errors ``W`` (Σ w_i w_j v / √(a_i a_j): 1 at lag 0)."""
    L1 = lags + 1
    out = dict(n=np.zeros(L1), P=np.zeros(L1), P2=np.zeros(L1), W=np.zeros(L1))
    if t is None:
        return out
    keep, z = _kept(t, scale)
    if not keep.any():
        return out
    Wm, a, st, z = t['Wm'][keep], t['a'][keep], t['start'][keep], z[keep]
    lag = st[None, :] - st[:, None]
    P = np.outer(z, z)
    Wh = (Wm * t['v']) @ Wm.T / np.sqrt(np.outer(a, a))
    for ell in range(L1):
        sel = lag == ell
        if sel.any():
            out['n'][ell] += sel.sum()
            out['P'][ell] += P[sel].sum()
            out['P2'][ell] += (P[sel] ** 2).sum()
            out['W'][ell] += Wh[sel].sum()
    return out


def add(ms):
    """The sum of several scans' ``moments``."""
    tot = {k: np.zeros_like(v) for k, v in ms[0].items()}
    for m in ms:
        for k in tot:
            tot[k] += m[k]
    return tot


def lag_summary(M):
    """Pooled moments -> the mean z² (``s2``: what C63's variance reads), the observed ratios
    mean(z_i z_j) / mean(z²) by lag, and the ratios independent errors predict."""
    n = np.maximum(M['n'], 1)
    Pm, Wm = M['P'] / n, M['W'] / n
    se = np.sqrt(np.maximum(M['P2'] / n - Pm ** 2, 0) / n) / Pm[0]
    return dict(s2=float(Pm[0]), ratio=(Pm / Pm[0]).tolist(), predicted=(Wm / Wm[0]).tolist(),
                pairs=M['n'].astype(int).tolist(), se=se.tolist())


def spaced_s2(scans, ks=SKIPS):
    """Mean z² of the 6-point difference over every k-th point of each scan (all k offsets), wild windows
    left out as above: {k: (mean z², windows)}. ``scans``: (q, y, σ) of each scan."""
    out = {}
    for k in ks:
        ts = []
        for q, y, s in scans:
            q, y, s = map(lambda x: np.asarray(x, float), (q, y, s))
            o = np.argsort(q, kind='stable')
            for off in range(k):
                i = o[off::k]
                ts.append(windows(q[i], y[i], s[i]))
        ts = [t for t in ts if t is not None]
        if not ts:
            out[k] = (math.nan, 0)
            continue
        sc = robust_scale(ts)
        z2 = []
        for t in ts:
            keep, z = _kept(t, sc)
            z2.append(z[keep] ** 2)
        z2 = np.concatenate(z2)
        out[k] = (float(z2.mean()) if len(z2) else math.nan, int(len(z2)))
    return out


def estimate(scans):
    """Every scan of a list -> (lag_summary, spaced_s2)."""
    ts = [windows(*sc) for sc in scans]
    sc = robust_scale([t for t in ts if t is not None])
    return lag_summary(add([moments(t, sc) for t in ts])), spaced_s2(scans)


# ---------------------------------------------------------------------------------------- known truth
S_TRUE = 1.12
EXCESS = S_TRUE ** 2 - 1                     # C63's excess variance, in units of the stated σ²: 0.254
MONO = (0, 1)                                # water and DPPC: a bare or monolayer-covered surface
FILM = (2,)                                  # a 100 Å film: its fringes leak through the 6-point weights
CASES = {          # name: (s, B, ρ, slow drift, outlier share, curves); every case has s² + B² = 1.12²
    'independent (σ × 1.12)': (S_TRUE, 0.0, 0.0, 0.0, 0.0, MONO),
    'half the excess correlated, ρ 0.5': (math.sqrt(1 + EXCESS / 2), math.sqrt(EXCESS / 2), 0.5, 0.0, 0.0, MONO),
    'all the excess correlated, ρ 0.5': (1.0, math.sqrt(EXCESS), 0.5, 0.0, 0.0, MONO),
    'all the excess correlated, ρ 0.8': (1.0, math.sqrt(EXCESS), 0.8, 0.0, 0.0, MONO),
    'independent + drift 2 % across each scan': (S_TRUE, 0.0, 0.0, 0.02, 0.0, MONO),
    'independent + 0.3 % outliers': (S_TRUE, 0.0, 0.0, 0.0, E.REAL_OUTLIER_SHARE, MONO),
    '100 Å film, independent': (S_TRUE, 0.0, 0.0, 0.0, 0.0, FILM),
}

_TRUTH = None


def _truth():
    global _TRUTH
    if _TRUTH is None:
        from synthetic import xrr
        grids = E._grids()
        grids = grids + [grids[3]]
        _TRUTH = [[(q, xrr.smear(q, lambda z, p=prof: xrr.parratt(z, p), E.RES)) for q in grids]
                  for prof in E._curves().values()]
    return _TRUTH


def ar1(n, rho, rng):
    """A stationary AR(1) series of unit variance."""
    u = np.empty(n)
    u[0] = rng.standard_normal()
    e = rng.standard_normal(n) * math.sqrt(max(1 - rho * rho, 0.0))
    for k in range(1, n):
        u[k] = rho * u[k - 1] + e[k]
    return u


def synth_scans(rng, B=0.0, rho=0.0, drift=0.0, outliers=0.0, s=S_TRUE, curve=None, curves=MONO):
    """One synthetic series (C63's grids; water and DPPC, or a 100 Å film): Poisson counts with the stated
    σ too small by ``s`` (independent), times exp(B·σ_k·u_k) with σ_k the point's relative counting error
    and u an AR(1) of correlation ``rho`` in measurement order, a sine drift of ``drift`` across each scan,
    and a share ``outliers`` of points off by exp(0.4·z)."""
    truth = _truth()
    scans = truth[curve if curve is not None else curves[rng.integers(len(curves))]]
    out = []
    for q, rt in scans:
        expo = E.TOP_COUNTS / rt[0]
        mu0 = rt * expo
        ln_mult = np.zeros(len(q))
        if B:
            ln_mult += B * ar1(len(q), rho, rng) / np.sqrt(mu0)
        if drift:
            ln_mult += np.log1p(drift * np.sin(2 * np.pi * (q - q[0]) / (np.ptp(q) + 1e-12) + rng.uniform(0, 6.3)))
        if outliers:
            bad = rng.random(len(q)) < outliers
            ln_mult += np.where(bad, E.OUTLIER_SCALE * rng.standard_normal(len(q)), 0.0)
        mu = mu0 * np.exp(ln_mult)
        # σ too small by s: the counts scatter s times the stated √c (Gaussian on top of Poisson)
        c = rng.poisson(mu) + math.sqrt(max(s * s - 1, 0.0)) * np.sqrt(mu) * rng.standard_normal(len(q))
        c = np.maximum(c, 1.0)
        out.append((q, c / expo, np.sqrt(c) / expo))
    return out


def _one(args):
    case, trial, nseries = args
    s, B, rho, drift, outl, curves = CASES[case]
    rng = np.random.default_rng(zlib.crc32(('%s|%d' % (case, trial)).encode()))
    scans = [sc for _ in range(nseries) for sc in synth_scans(rng, B, rho, drift, outl, s=s, curves=curves)]
    return case, trial, estimate(scans)


INK, GREY = '#1a1a1a', '#808080'
CASE_COLOURS = ['#1f5fa8', '#d9a400', '#8f1d5c', '#00701a', '#7a52c7', '#e0702a', '#5aa9e6']


def figure(rows, lagrows, path):
    """C1: (a) the lag ratios of every case against independent errors; (b) what C63's mean z² reads
    against the true total; (c) the mean z² of spaced windows."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cases = list(CASES)
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(15.5, 5.6), constrained_layout=True,
                                     gridspec_kw=dict(width_ratios=[1.05, 1.1, 0.9]))
    lag = np.arange(1, LAGS + 1)
    for i, case in enumerate(cases):
        lr = sorted([r for r in lagrows if r['case'] == case], key=lambda r: r['lag'])
        a1.plot(lag + (i - 3) * 0.06, [r['ratio'] for r in lr][1:], 'o', ms=4.5, color=CASE_COLOURS[i],
                label=case)
    p = sorted([r for r in lagrows if r['case'] == cases[0]], key=lambda r: r['lag'])
    a1.plot(lag, [r['predicted'] for r in p][1:], '-', color=GREY, lw=2.2, zorder=0,
            label='independent errors (prediction from the weights)')
    a1.axhline(0, color=GREY, lw=0.6)
    a1.set_xlabel('lag ℓ (windows ℓ points apart)')
    a1.set_ylabel('mean z_i z_j / mean z²')
    a1.set_title('(a) neighbouring windows: one pattern for every\ncase on water and DPPC (the film departs)',
                 fontsize=10)
    h, l = a1.get_legend_handles_labels()
    fig.legend(h, l, loc='outside lower center', ncol=4, frameon=False, fontsize=8.5)
    # (b) what C63's 6-point variance reads
    s2 = [np.mean([r['s2_k1'] for r in rows if r['case'] == c]) for c in cases]
    sd = [np.std([r['s2_k1'] for r in rows if r['case'] == c]) for c in cases]
    y = np.arange(len(cases))[::-1]
    a2.barh(y, s2, xerr=sd, color=CASE_COLOURS[:len(cases)], height=0.62, edgecolor='white', linewidth=2)
    a2.axvline(S_TRUE ** 2, color=INK, lw=1.2, ls='--')
    a2.text(S_TRUE ** 2 + 0.02, -0.75, 'true total 1.254', fontsize=8.5, color=INK, va='bottom')
    a2.axvline(1.0, color=GREY, lw=0.8)
    for yy, v, e in zip(y, s2, sd):
        a2.text(v + e + 0.03, yy, '%.3f' % v, va='center', fontsize=8.5, color=INK)
    a2.set_ylim(-0.9, len(cases) - 0.4)
    a2.set_yticks(y)
    a2.set_yticklabels([c.replace('independent + ', '+ ') for c in cases], fontsize=8)
    a2.set_xlim(0.9, 2.5)
    a2.set_xlabel('mean z² of the 6-point differences (C63\'s s²)')
    a2.set_title('(b) a correlated excess is filtered out of C63\'s s', fontsize=10)
    # (c) spaced windows
    for i, case in enumerate(cases[:-1]):
        m = [np.mean([r['s2_k%d' % k] for r in rows if r['case'] == case]) for k in SKIPS]
        a3.plot(SKIPS, m, 'o-', color=CASE_COLOURS[i], ms=4.5, lw=1.4)
    a3.axhline(S_TRUE ** 2, color=INK, lw=1.0, ls='--')
    a3.set_xticks(SKIPS)
    a3.set_xlabel('k: the difference over every k-th point')
    a3.set_ylabel('mean z² (colours as in the key)')
    fm = [np.mean([r['s2_k%d' % k] for r in rows if r['case'] == cases[-1]]) for k in SKIPS]
    a3.set_title('(c) spaced windows: every case rises, the\ncurve\'s shape with it (film, off scale: %s)' %
                 ', '.join('%.0f' % v if v > 3 else '%.2f' % v for v in fm), fontsize=10)
    fig.suptitle('Known truth: every case has C63\'s total excess, 0.254 of the stated σ² (s = 1.12), on water '
                 'and DPPC (the film is its own case)', fontsize=11)
    fig.savefig(path, dpi=110)
    plt.close(fig)


REL_LAGS = (1, 2, 3, 4)       # where the prediction is far enough from 0 to divide by


def figure_real(real, truth_rows, truth_lags, path, boot=None):
    """The real data's lag ratios over their own prediction for independent errors, beside the known
    truth's (left), and the mean z² of spaced windows relative to k = 1, real against known truth (right)."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 5.0), constrained_layout=True)
    lag = np.array(REL_LAGS)
    cases = list(CASES)
    a1.axhline(1.0, color=GREY, lw=2.2, label='independent errors (the prediction)')
    for i, name in enumerate(cases):
        lr = {int(r['lag']): r for r in truth_lags if r['case'] == name}
        rel = [float(lr[ell]['ratio']) / float(lr[ell]['predicted']) for ell in lag]
        a1.plot(lag + (i - 3) * 0.045, rel, 'D-', ms=4, lw=0.8, color=CASE_COLOURS[i], alpha=0.85,
                label='known truth: %s' % name)
    pred = np.array([real['predicted'][ell] for ell in lag])
    rr = np.array([real['ratio'][ell] for ell in lag]) / pred
    err = np.abs(np.array([(boot['ratio_se'] if boot is not None else real['se'])[ell] for ell in lag]) / pred)
    a1.errorbar(lag, rr, yerr=err, fmt='s-', ms=6.5, lw=2, color=INK, capsize=3,
                label='real (%s)' % ('68 %, bootstrap over runs' if boot is not None else 'standard error'))
    a1.set_xticks(lag)
    a1.set_ylim(0.2, 1.8)
    a1.set_xlabel('lag ℓ (windows ℓ points apart)')
    a1.set_ylabel('observed ratio / predicted ratio')
    a1.set_title('Neighbouring windows, each over its own prediction (1 = independent)', fontsize=10)
    a1.legend(frameon=False, fontsize=7.2, loc='upper left', ncol=2)
    for i, case in enumerate(cases[:4]):
        m = [np.mean([r['s2_k%d' % k] for r in truth_rows if r['case'] == case]) for k in SKIPS]
        a2.plot(SKIPS, np.array(m) / m[0], 'o-', color=CASE_COLOURS[i], ms=4, lw=1.2, alpha=0.85,
                label='known truth: ' + case)
    rk = [real['spaced'][str(k)][0] / real['spaced']['1'][0] for k in SKIPS]
    if boot is not None and 'spaced_68' in boot:
        lo, hi = np.array(boot['spaced_68']).T
        a2.errorbar(SKIPS, rk, yerr=[np.array(rk) - lo, hi - np.array(rk)], fmt='none', ecolor=INK, capsize=3)
    a2.plot(SKIPS, rk, 's-', color=INK, ms=6, lw=2, label='real (68 %, bootstrap over runs)')
    a2.set_xticks(SKIPS)
    a2.set_xlabel('k: the difference over every k-th point')
    a2.set_ylabel('mean z² relative to k = 1')
    a2.set_title('Spaced windows: real against known truth\n(every curve rises; the real one within them)',
                 fontsize=10)
    a2.legend(frameon=False, fontsize=7.6)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--trials', type=int, default=10)
    ap.add_argument('--series', type=int, default=300)
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    jobs = [(c, k, a.series) for c in CASES for k in range(a.trials)]
    if a.workers > 1:
        with Pool(a.workers) as p:
            res = p.map(_one, jobs)
    else:
        res = [_one(j) for j in jobs]
    rows, lagrows, numbers = [], [], {}
    for case in CASES:
        s, B, rho = CASES[case][:3]
        got = [(lg, sp) for c, _, (lg, sp) in res if c == case]
        for k, (lg, sp) in enumerate(got):
            row = dict(case=case, trial=k, s_true=round(s, 4), B2_true=round(B * B, 4), rho_true=rho)
            row.update({'s2_k%d' % kk: sp[kk][0] for kk in SKIPS})
            row.update({'ratio_%d' % ell: lg['ratio'][ell] for ell in range(1, 6)})
            rows.append(row)
        ratio = np.array([lg['ratio'] for lg, _ in got])
        pred = np.array([lg['predicted'] for lg, _ in got])
        for ell in range(LAGS + 1):
            lagrows.append(dict(case=case, lag=ell, ratio=float(ratio[:, ell].mean()), spread=float(ratio[:, ell].std()),
                                predicted=float(pred[:, ell].mean())))
        numbers[case] = dict(s2_k=[float(np.mean([sp[kk][0] for _, sp in got])) for kk in SKIPS],
                             s2_k_sd=[float(np.std([sp[kk][0] for _, sp in got])) for kk in SKIPS],
                             max_ratio_dev=float(np.max(np.abs(ratio.mean(0) - pred.mean(0))[1:6])),
                             ratio_sd=float(ratio[:, 1:6].std(0).max()), s_true=s, B2_true=B * B, rho_true=rho,
                             windows=int(np.median([lg['pairs'][0] for lg, _ in got])))
    with open(os.path.join(a.out, 'known_truth.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, 'known_truth_lags.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(lagrows[0]))
        w.writeheader()
        w.writerows(lagrows)
    json.dump(dict(trials=a.trials, series=a.series, excess=EXCESS, skips=list(SKIPS), cases=numbers),
              open(os.path.join(a.out, 'numbers.json'), 'w', encoding='utf-8'), indent=1)
    figure(rows, lagrows, os.path.join(a.out, 'C1_known_truth.png'))
    for case, v in numbers.items():
        print('%-42s mean z² k=1,2,3: %s   lag ratios off the prediction by ≤ %.4f (spread %.4f)' % (
            case, ' '.join('%.3f±%.3f' % (m, e) for m, e in zip(v['s2_k'], v['s2_k_sd'])), v['max_ratio_dev'],
            v['ratio_sd']))


if __name__ == '__main__':
    main()
