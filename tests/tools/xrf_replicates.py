"""Replicates with fits (#144): what each method's fit looks like on the same spectra, three replicates per case,
on synthetic spectra and on real blanks with a synthetic line (the owner, 2026-11-29: "I'd appreciate some
pictures of replicates with fits").

    python tests/tools/xrf_replicates.py --out docs/studies/xrf_shootout/replicates [--cases a,b]

Run from the repository root in the shootout's environment (``docs/studies/xrf_shootout/README.md``).

**What is drawn.** For each case, one figure: a row per method, a column per replicate (replicates 0, 1 and 2
of the committed runs' own seeds, the first spectrum of each series of 10). Each panel:

- the spectrum's counts per channel (dots, ±√counts);
- the truth: the true background under the line (grey dotted) and background + line (grey solid). On a real
  blank the background is the thinned blank's mean, its counts × the thinning fraction;
- the method's fitted curve (colour) and, where it has one, its line component (colour, dotted);
- under it, the misses: (counts − fit) / √fit, per channel.

The y axis follows the box (the main line ± 2 FWHM, shaded), so the line can be seen; the scatter's rise
beyond it is clipped.

The title gives the method's calibrated answer for that spectrum against the true photons (each method
calibrated on its clean twin, as the shootout does). The reader's methods fit the box with escapes stripped,
so their curve is drawn against the stripped counts they fitted; the dots are always the raw counts.

**The methods:** the reader's default (*Poisson fit + escapes removed*) and its fixed-width option; XeRay;
PyMca with its shootout setting (SNIP 30) and the real-scatter pick (SNIP 15); PyXRF; Larch (series path).
Each is set up exactly as in the shootout (``xrf_shootout.py``, ``xrf_tune.py``).

**The cases:** two synthetic (the hard case; Zn at 100 photons) and two real blanks the tuning never saw (La L
on the 6.1 keV blank c, where PyMca wins; Zn K on the 10 keV blank f, where the reader wins), each with a line
of as many photons as background counts in the box (1000). Synthetic lines only; the blanks are the
committed public ones. Outputs: ``R1_<case>.png``…, ``numbers.json``; with every library taking its
shapes from the series' sum (``--mode series``), ``S1_<case>.png``…, ``numbers_series.json``.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import argparse
import json
import math
import sys
import warnings

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(REPO)
for _p in (REPO, os.path.join(REPO, 'tests'), os.path.join(REPO, 'tests', 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib                                # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                  # noqa: E402

import xrf_shootout as xs                        # noqa: E402
import xrf_shootout_figures as F                 # noqa: E402
import xrf_tune as T                             # noqa: E402  (its dispatch: 'pymca:tails=0/bg=s15')
import xrf_blanks as xb                          # noqa: E402
import xrf_walkthrough as W                      # noqa: E402
from lss_core.fitcore import fluorescence as fluo        # noqa: E402

OUT = 'docs/studies/xrf_shootout/replicates'
REPS = (0, 1, 2)
METHODS = [('p1p3', "reader: Poisson fit + escapes removed (the default)", F.COLOR['p1p3']),
           ('p1p2p3', 'reader: + fixed width', F.COLOR['p1p2p3']),
           ('xeray', 'XeRay (Gaussian + straight line, unweighted)', F.COLOR['xeray']),
           ('pymca', 'PyMca, SNIP 30 (as in the shootout)', F.COLOR['pymca']),
           ('pymca:tails=0/bg=s15', 'PyMca, SNIP 15 (the real-scatter pick)', '#a33d10'),
           ('pyxrf', 'PyXRF (series, as for a map)', F.COLOR['pyxrf']),
           ('larch', 'Larch (series path, beam in keV)', F.COLOR['larch'])]
# Every library with the series step (the owner, 2026-11-29: "why not compare all libraries on the same
# conditions? That is, summing the multiple spectra to get constraints before struggling to fit the low signal
# ones"): figures S1-S4, the same cases, XeRay and PyMca now taking their shapes from the series' sum as the
# reader, PyXRF and Larch already do (xrf_tune.xeray_series, pymca_series).
METHODS_SERIES = [METHODS[0], METHODS[1],
                  ('xeray:series=1', 'XeRay, shape from the sum', F.COLOR['xeray']),
                  ('pymca:tails=0/bg=s30/series=1', 'PyMca SNIP 30, shapes from the sum', F.COLOR['pymca']),
                  ('pymca:tails=0/bg=s15/series=1', 'PyMca SNIP 15, shapes from the sum', '#a33d10'),
                  METHODS[5], METHODS[6]]
CASES = {
    'hard': ('synthetic', 'hard', 'Synthetic: the hard case (Zn K under a 10 keV beam, hard scatter)'),
    'counts_100': ('synthetic', 'counts_100', 'Synthetic: Zn K alone, 100 line photons'),
    'blank_LaL_6keV': ('blank', 'E6.1-c|La L|1000|1', 'Real blank (6.1 keV, blank c, never seen in tuning) + La L, '
                       '1000 line photons on 1000 background counts in the box'),
    'blank_Zn_10keV': ('blank', 'E10-f|Zn K|1000|1', 'Real blank (10 keV, blank f, never seen in tuning) + Zn K, '
                       '1000 line photons on 1000 background counts in the box'),
}


def case(key):
    """(cond, spec, background mean, true line, truth photons, [series of rep r])."""
    kind, name, _ = CASES[key]
    if kind == 'synthetic':
        conds = xs.conditions()
        c = conds[name]
        ci = list(conds).index(name)
        spec = c.spectrum()
        line = spec.part([c.target])
        series = []
        for rep in REPS:
            rng = np.random.default_rng([xs.COMMITTED_SEED, ci, rep])
            series.append([spec.draw(rng) for _ in range(c.series)])
        return c, spec, spec.expected - line, line, xs.mm.family_photons(spec, c.target), series
    conds = xb.design()
    bc = conds[name]
    ci = list(conds).index(name)
    spec = bc.spectra()
    series = []
    for rep in REPS:
        rng = np.random.default_rng([20261125, 13, ci, rep])
        series.append([bc.draw(spec, rng) for _ in range(bc.cond.series)])
    return bc.cond, spec, bc.blank['counts'] * bc.p, spec.expected, xs.mm.family_photons(spec, bc.cond.target), series


# ---- each method's fit, kept for drawing: dict(x, fit, line, y, raw) for spectrum 0 of a series ----------------

def fit_reader(m, c, spec, counts):
    x, data, ref, each = W._reader_fit(m, c, spec, counts)
    if not each or each[0] is None or not each[0].ok:
        return None
    r = each[0]
    lo, hi = c.box_range()
    s = (x >= lo) & (x <= hi)
    fit = r.model(x[s]) * xs.SCALE
    return dict(x=x[s], fit=fit, line=fit - r.background_at(x[s]) * xs.SCALE, y=data[0][s, 1] * xs.SCALE,
                raw=xs.reader(m, c, [spec] * len(counts), counts)[0])


def fit_xeray(c, spec, counts):
    e = spec.energy
    lo, hi = c.box_range()
    box = (e >= lo) & (e <= hi)
    x, y = e[box], counts[0][box].astype(float)
    r = xs.xeray(c, [spec], [counts[0]])[0]
    if r is None:
        return None
    from scipy.optimize import least_squares          # the same fit, kept for its curve
    step = float(np.median(np.diff(e)))
    peak, base, rng = c.line, np.mean([np.mean(y[:5]), np.mean(y[-5:])]), float(np.ptp(y))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(y))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf, max(float(np.mean(y)), float(np.min(y)) + 1e-9)])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base]), lb + 1e-9 * span, ub - 1e-9 * span)
    a = least_squares(lambda p: p[0] * np.exp(-((x - p[1]) / p[2]) ** 2 / 2) + p[3] * x + p[4] - y, a0,
                      bounds=(lb, ub), method='trf').x
    g = a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2)
    return dict(x=x, fit=g + a[3] * x + a[4], line=g, y=y, raw=r)


def fit_pymca(m_name, c, spec, counts):
    tails, bg = '0', 's30'
    if ':' in m_name:
        o = T.parse(m_name)[1]
        tails, bg = o.get('tails', '0'), o.get('bg', 's30')
    background = (1, int(bg[1:]), 0)
    m, xmin, xmax = T._pymca_theory_t(c, tails == '1', background, 'fixed', 'full')
    y = counts[0].astype(float)
    a, b, _ = c.calib
    m.setData(np.arange(1, len(y) + 1, dtype=float), y, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
    m.estimate()
    m.startfit(digest=0)
    r = m.digestresult()
    group = '%s %s' % tuple(c.target.split())
    en = np.asarray(r['energy'])
    return dict(x=en, fit=np.asarray(r['yfit']), line=np.asarray(r['y' + group]), y=np.asarray(r['ydata']),
                raw=(float(r[group]['fitarea']), float(r[group]['sigmaarea'])))


def fit_pyxrf(c, spec, counts):
    from skbeam.core.fitting import xrf_model as xm
    from skbeam.core.fitting.background import snip_method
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
    xm.update_parameter_dict(p, ms.model_fit(ch, tot - bg, weights=1 / np.sqrt(np.maximum(tot, 1))))
    y = counts[0][sel].astype(float)
    _, comp, area = xm.linear_spectrum_fitting(ch, y, p, elemental_lines=names, weights=1 / np.maximum(y, 1))
    b0 = snip_method(y, p['e_offset']['value'], p['e_linear']['value'], 0.0,
                     width=p['non_fitting_values']['background_width'])
    total = np.sum([np.asarray(v) for v in comp.values()], axis=0) + b0
    t = c.target.replace(' ', '_')
    return dict(x=e[sel], fit=total, line=np.asarray(comp.get(t, np.zeros_like(total))), y=y,
                raw=(float(area.get(t, 0.0)), math.nan))


def fit_larch(c, spec, counts):
    e = spec.energy
    m, _ = xs._larch_fit(c, e, np.sum(counts, axis=0))
    j = list(m.eigenvalues.keys()).index(c.target.split()[0])
    lo, hi = c.fit_range()
    ee = xs._larch_pad(e, e)[0]
    sel = (ee >= lo) & (ee <= hi)
    Tm = np.asarray(m.transfer_matrix, float)[sel]
    yy = np.asarray(xs._larch_pad(e, counts[0])[1], float)[sel]
    w = 1.0 / np.sqrt(np.maximum(yy, 1.0))
    coef = np.linalg.lstsq(Tm * w[:, None], yy * w, rcond=None)[0]
    return dict(x=ee[sel], fit=Tm @ coef, line=Tm[:, j] * coef[j], y=yy, raw=(float(coef[j]), math.nan))


def fit_xeray_series(c, spec, counts):
    """xrf_tune.xeray_series for spectrum 0, kept for its curve."""
    from scipy.optimize import least_squares, lsq_linear
    e = spec.energy
    lo, hi = c.box_range()
    box = (e >= lo) & (e <= hi)
    x = e[box]
    tot = np.sum(np.asarray(counts, float), axis=0)[box]
    peak, base, rng = c.line, np.mean([np.mean(tot[:5]), np.mean(tot[-5:])]), float(np.ptp(tot))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(tot))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf, max(float(np.mean(tot)), float(np.min(tot)) + 1e-9)])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base]), lb + 1e-9 * span, ub - 1e-9 * span)
    a = least_squares(lambda q: q[0] * np.exp(-((x - q[1]) / q[2]) ** 2 / 2) + q[3] * x + q[4] - tot, a0,
                      bounds=(lb, ub), method='trf').x
    g = np.exp(-((x - a[1]) / a[2]) ** 2 / 2)
    A = np.column_stack([g, x, np.ones_like(x)])
    y = counts[0][box].astype(float)
    coef = lsq_linear(A, y, bounds=(np.array([0.0, -np.inf, float(np.min(y))]),
                                    np.array([np.inf, np.inf, max(float(np.mean(y)), float(np.min(y)) + 1e-9)]))).x
    return dict(x=x, fit=A @ coef, line=coef[0] * g, y=y, raw=T.xeray_series(c, [spec] * len(counts), counts)[0])


def fit_pymca_series(m_name, c, spec, counts):
    """xrf_tune.pymca_series (continuum fixed) for spectrum 0, kept for its curve."""
    o = T.parse(m_name)[1]
    m, xmin, xmax = T._pymca_theory_t(c, o.get('tails', '0') == '1', (1, int(o.get('bg', 's30')[1:]), 0), 'fixed', 'full')
    a, b, _ = c.calib
    tot = np.sum(np.asarray(counts, float), axis=0)
    m.setData(np.arange(1, len(tot) + 1, dtype=float), tot, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
    m.estimate()
    m.startfit(digest=0)
    r = m.digestresult()
    group = '%s %s' % tuple(c.target.split())
    groups = list(r['groups'])
    j = groups.index(group)
    comps = [np.asarray(r['y' + g], float) for g in groups]
    cont = np.asarray(r['continuum'], float)
    rest = np.asarray(r['yfit'], float) - np.sum(comps, axis=0) - cont
    if np.max(np.abs(rest)) > 1e-6 * np.max(np.asarray(r['yfit'], float)):
        comps.append(rest)
    A = np.column_stack(comps)
    idx = np.asarray(r['xdata'], int) - 1
    y = counts[0].astype(float)[idx]
    share = float(np.sum(y)) / float(np.sum(tot[idx]))
    bb = cont * share
    coef, _ = T._linear_step(A, y - bb, 1 / np.sqrt(np.maximum(np.asarray(r['yfit'], float) * share, 0.5)))
    coef, _ = T._linear_step(A, y - bb, 1 / np.sqrt(np.maximum(A @ coef + bb, 0.5)))
    return dict(x=np.asarray(r['energy']), fit=A @ coef + bb, line=coef[j] * A[:, j], y=y,
                raw=T.pymca_t(c, [spec] * len(counts), counts, **o)[0])


def fit_one(m, c, spec, counts):
    try:
        if m == 'xeray:series=1':
            return fit_xeray_series(c, spec, counts)
        if m.startswith('pymca') and 'series=1' in m:
            return fit_pymca_series(m, c, spec, counts)
        if m in ('p1p3', 'p1p2p3'):
            return fit_reader(m, c, spec, counts)
        if m == 'xeray':
            return fit_xeray(c, spec, counts)
        if m.startswith('pymca'):
            return fit_pymca(m, c, spec, counts)
        if m == 'pyxrf':
            return fit_pyxrf(c, spec, counts)
        if m == 'larch':
            return fit_larch(c, spec, counts)
    except Exception as exc:                  # a failed fit is drawn as such
        return dict(error='%s: %s' % (type(exc).__name__, exc))
    raise ValueError(m)


def figure(key, out, methods=METHODS, prefix='R'):
    c, spec, bgr, line, truth, series = case(key)
    _, ks = xs.calibrate(key, c, [m for m, _, _ in methods])
    e = spec.energy
    lo, hi = c.box_range()
    zlo, zhi = lo - 0.4, hi + 0.4
    z = (e >= zlo) & (e <= zhi)
    nm, nr = len(methods), len(REPS)
    fig = plt.figure(figsize=(4.6 * nr, 2.55 * nm + 1.2))
    gs = fig.add_gridspec(2 * nm, nr, height_ratios=[3, 1] * nm, hspace=0.55, wspace=0.18,
                          left=0.06, right=0.99, top=1 - 1.0 / (2.55 * nm + 1.2), bottom=0.03)
    nums = {}
    for i, (m, label, col) in enumerate(methods):
        k = ks[m][0]
        for jr, counts in enumerate(series):
            ax = fig.add_subplot(gs[2 * i, jr])
            rx = fig.add_subplot(gs[2 * i + 1, jr], sharex=ax)
            y0 = counts[0].astype(float)
            ax.errorbar(e[z], y0[z], yerr=np.sqrt(np.maximum(y0[z], 1)), fmt='.', ms=2.5, color=F.INK,
                        ecolor=F.MUTED, elinewidth=0.5, zorder=3, label='counts (±√counts)')
            ax.plot(e[z], bgr[z], color=F.INK2, lw=1.1, ls=':', zorder=4, label='true background')
            ax.plot(e[z], (bgr + line)[z], color=F.INK2, lw=1.1, alpha=0.8, zorder=4, label='true background + line')
            ax.axvspan(lo, hi, color=F.GRID, alpha=0.35, lw=0, zorder=0)
            inbox = (e >= lo) & (e <= hi)       # the y range follows the box, so the line is visible; curves clip
            top = 1.5 * max(float(np.max(y0[inbox] + np.sqrt(np.maximum(y0[inbox], 1)))), float(np.max((bgr + line)[inbox])))
            ax.set_ylim(min(0.0, float(np.min((bgr)[z]))), top)
            r = fit_one(m, c, spec, counts)
            if r is None or 'error' in r or r.get('raw') is None:
                why = 'refused (no answer)' if r is None or r.get('raw') is None else r['error'][:60]
                ax.set_title('%s\n%s' % (label, why), loc='left', fontsize=7.5)
                nums.setdefault(m, []).append(None)
                rx.set_yticks([])
                continue
            s = (r['x'] >= zlo) & (r['x'] <= zhi)
            ax.plot(r['x'][s], r['fit'][s], color=col, lw=1.5, label='its fit')
            if r.get('line') is not None:
                ax.plot(r['x'][s], r['line'][s], color=col, lw=1.0, ls='--', label='its line')
            est = r['raw'][0] / k if np.isfinite(k) and k > 0 else math.nan
            nums.setdefault(m, []).append(est)
            ax.set_title('%s\n%.0f for a true %.0f (%+.0f %%)' % (label if jr == 0 else '', est, truth,
                                                                  100 * (est / truth - 1)),
                         loc='left', fontsize=7.5)
            miss = (r['y'][s] - r['fit'][s]) / np.sqrt(np.maximum(r['fit'][s], 1))
            rx.axhline(0, color=F.INK2, lw=0.5)
            rx.bar(r['x'][s], miss, width=float(np.median(np.diff(r['x']))) * 0.9, color=col, alpha=0.85)
            lim = max(3.0, float(np.nanmax(np.abs(miss))) if len(miss) else 3.0)
            rx.set_ylim(-lim, lim)
            if jr == 0:
                rx.set_ylabel('miss / √fit', fontsize=6.5)
                ax.set_ylabel('counts / channel', fontsize=7)
            if i == 0 and jr == nr - 1:
                ax.legend(fontsize=6, loc='upper right')
            ax.tick_params(labelsize=6.5)
            rx.tick_params(labelsize=6)
            if i == nm - 1:
                rx.set_xlabel('energy (keV); shaded: the box, main line ± 2 FWHM', fontsize=7)
    for jr, rep in enumerate(REPS):
        fig.text(0.06 + (0.93 / nr) * (jr + 0.5), 1 - 0.55 / (2.55 * nm + 1.2), 'replicate %d (spectrum 1 of its series)'
                 % rep, ha='center', fontsize=9, color=F.INK2)
    fig.suptitle(CASES[key][2], x=0.06, ha='left', y=1 - 0.12 / (2.55 * nm + 1.2), fontsize=11, fontweight='bold')
    path = os.path.join(out, '%s%d_%s.png' % (prefix, list(CASES).index(key) + 1, key))
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return dict(truth=truth, estimates=nums, k={m: ks[m][0] for m, _, _ in methods})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--cases', default=','.join(CASES))
    ap.add_argument('--mode', default='each,series',
                    help="'each' (R1-R4: XeRay and PyMca each spectrum alone, as in the shootout), 'series' (S1-S4)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    xs._quiet()
    warnings.filterwarnings('ignore')
    F.style()
    for mode, methods, prefix, fn in (('each', METHODS, 'R', 'numbers.json'),
                                      ('series', METHODS_SERIES, 'S', 'numbers_series.json')):
        if mode not in a.mode.split(','):
            continue
        nums = {}
        for key in a.cases.split(','):
            nums[key] = figure(key, a.out, methods, prefix)
            print(prefix, key, {m: [None if v is None else round(v) for v in vs]
                                for m, vs in nums[key]['estimates'].items()}, 'truth %.0f' % nums[key]['truth'], flush=True)
        with open(os.path.join(a.out, fn), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(nums, f, indent=1, default=float)
            f.write('\n')


if __name__ == '__main__':
    main()
