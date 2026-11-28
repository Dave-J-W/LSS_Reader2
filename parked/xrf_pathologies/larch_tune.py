"""Larch in the XRF shootout: what makes it work better? (parked; not in the repository before 2.0)

Variants of the shootout's Larch setup (``xrf_shootout._larch_model`` / ``larch``), each calibrated on
its own clean twin exactly as the shootout does, and scored on the run's own spectra and seeds:

  base   the shootout's setup (it gives Larch the beam in eV; Larch's model wants keV: a 10 MeV beam
         excites every edge, so lines the real beam cannot excite are modelled)
  kev    the beam in keV
  init   + each element's starting amplitude from the counts under its line (Larch starts at 1e6)
  pin    the Compton peak's centre held within ±0.3 keV of the Compton energy (Larch's default range
         is 0.5–1.25 × it: on a clean twin with no scatter it can wander onto the lines)
  wt     + Poisson weights in the nonlinear fit: 1/√(smoothed counts) instead of Larch's
         1/(0.1 + smoothed (counts+1)^(2/3))
  ml     + the series' per-spectrum step by Poisson likelihood (the shootout's step is least squares
         weighted by each spectrum's own counts)

    python larch_tune.py [--reps 20] [--each-reps 5] [--conditions a,b] [--variants base,pin,wt,ml]
"""
import argparse
import csv
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

_OFF = dict(kev=False, init=False, pin=False, wt=False, ml=False, c2=False, bg=False, narrow=False)
SPEC = {
    'base': {},
    'kev': dict(kev=True),
    'init': dict(kev=True, init=True),
    'pin': dict(kev=True, init=True, pin=True),
    'wt': dict(kev=True, init=True, pin=True, wt=True),
    'ml': dict(kev=True, init=True, pin=True, wt=True, ml=True),
    # the scatter model (from 'init'):
    'c2': dict(kev=True, init=True, c2=True),                  # + the GUI's second Compton peak
    'bg': dict(kev=True, init=True, bg=True),                  # + Larch's xrf_background, its amplitude fitted
    'c2bg': dict(kev=True, init=True, c2=True, bg=True),
    'narrow': dict(kev=True, init=True, bg=True, narrow=True),  # line ± 1 keV only, no scatter peaks, background
    'narrow_wt': dict(kev=True, init=True, bg=True, narrow=True, wt=True),
}
VARIANTS = tuple(SPEC)
TEST = ('clean', 'counts_30', 'counts_100', 'counts_1000', 'smooth', 'hard', 'hard_12keV', 'hard_14keV', 'fe_easy',
        'co_by_fe', 'zn_cu_1', 'er_L_10keV', 'lu_L_10keV', 'br_14keV', 'as_by_pb')


def opts(v):
    o = dict(_OFF)
    o.update(SPEC[v])
    return o


def fit_range(xs, cond, o):
    """The shootout's range (1.5 keV below the lowest line to 0.6 keV above the beam), or with
    ``narrow`` the target's lines ± 1 keV, kept 0.3 keV below the beam."""
    lo, hi = cond.fit_range()
    if not o['narrow']:
        return lo, hi
    ls = [e for _, e, w in xs.mm.family_lines(cond.target, cond.beam.energy) if w > 0.02]
    return max(lo, min(ls) - 1.0), min(max(ls) + 1.0, cond.beam.energy - 0.3)


def start_amplitudes(xs, cond, m, energy, y):
    """Start each element's amplitude from the data: the net counts within ±2 FWHM of its main line
    (a straight line between the window's edges taken off) over its model's counts there at amplitude 1.
    Larch starts every element at 1e6, which with the beam in keV is ~1e5 x too much."""
    for k in cond.elements:
        sym = k.split()[0]
        m.params['amp_%s' % sym.lower()].value = 1.0
    m.fit_in_progress = False
    m.calc_spectrum(energy, params=m.params)
    for k in cond.elements:
        sym = k.split()[0]
        line = xs.mm.main_line(k, cond.beam.energy)[0]
        fw = cond.detector.fwhm(line)
        w = (energy >= line - 2 * fw) & (energy <= line + 2 * fw)
        if w.sum() < 3:
            continue
        yy = y[w]
        edge = np.linspace(np.mean(yy[:3]), np.mean(yy[-3:]), len(yy))
        net = max(float(np.sum(yy - edge)), 0.05 * float(np.sum(yy)), 1.0)
        unit = float(np.sum(m.comps[sym][w]))
        if unit > 0:
            m.params['amp_%s' % sym.lower()].value = net / unit


def model(xs, cond, o, e_first=None):
    from larch.xrf.xrf_model import xrf_model
    lo, hi = fit_range(xs, cond, o)
    a, b, _ = cond.calib
    m = xrf_model(xray_energy=(1.0 if o['kev'] else 1000.0) * cond.beam.energy, count_time=1.0, energy_min=lo,
                  energy_max=hi)
    m.set_detector(thickness=0.45, material='Si', cal_offset=a + b if e_first is None else e_first, cal_slope=b,
                   vary_cal_offset=False, vary_cal_slope=False, peak_step=1e-3, vary_peak_step=True, peak_tail=0.01,
                   vary_peak_tail=True, noise=cond.detector.noise / (2 * math.sqrt(2 * math.log(2))), vary_noise=False)
    if not o['narrow']:
        m.add_scatter_peak(name='elastic', center=cond.beam.energy, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.0,
                           vary_center=False)
        m.add_scatter_peak(name='compton1', center=cond.beam.compton, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.5)
    if o['c2']:                       # Larch's GUI: a second, wider Compton peak at 0.95 x the beam energy
        m.add_scatter_peak(name='compton2', center=0.95 * cond.beam.energy, amplitude=1e5, step=0.025, tail=0.25,
                           beta=2.5, sigmax=2.0, vary_center=True, vary_step=False, vary_tail=False,
                           vary_sigmax=False, vary_beta=False)
    if o['pin']:
        p = m.params['compton1_center']
        p.min, p.max = cond.beam.compton - 0.3, cond.beam.compton + 0.3
    for k in cond.elements:
        m.add_element(k.split()[0])
    m.add_escape(scale=1.0, vary=True)
    if o['wt']:
        from larch.math import savitzky_golay
        from larch.xafs.xafsft import ftwindow

        def poisson_weight(energy, counts, emin, emax, ewid=0.050, _m=m):
            _m.fit_window = ftwindow(energy, xmin=emin, xmax=emax, dx=ewid, window='hanning')
            _m.fit_weight = 1.0 / np.sqrt(np.maximum(savitzky_golay(np.asarray(counts, float), 15, 1), 1.0))
        m.set_fit_weight = poisson_weight
    return m


def fit(xs, cond, energy, y, o):
    energy, y, n0 = xs._larch_pad(energy, y)
    m = model(xs, cond, o, energy[0] if n0 else None)
    lo, hi = fit_range(xs, cond, o)
    if o['bg']:
        from larch.xrf import xrf_background
        w = (energy >= lo) & (energy <= hi)
        bgr = np.zeros(len(energy))
        bgr[w] = xrf_background(energy[w], np.asarray(y, float)[w])    # Larch's default width: the range / 4
        m.add_background(bgr, vary=True)
    if o['init']:
        start_amplitudes(xs, cond, m, energy, np.asarray(y, float))
    m.fit_spectrum(SimpleNamespace(energy=energy, counts=y), energy_min=lo, energy_max=hi, max_nfev=3000)
    return m


def poisson_lstsq(T, y, coef0, iters=30):
    """Non-negative-free Poisson ML for y ≈ T·c by iteratively reweighted least squares from coef0."""
    c = np.array(coef0, float)
    for _ in range(iters):
        mu = np.maximum(T @ c, 1e-6)
        w = 1.0 / np.sqrt(mu)
        c_new = np.linalg.lstsq(T * w[:, None], (y - mu + T @ c) * w, rcond=None)[0]
        if np.allclose(c_new, c, rtol=1e-7, atol=1e-9):
            c = c_new
            break
        c = c_new
    return c


def larch_series(xs, cond, spectra, counts, o, each=False):
    e = spectra[0].energy
    sym = 'amp_' + cond.target.split()[0].lower()
    if each:
        out = []
        for y in counts:
            try:
                m = fit(xs, cond, e, y, o)
                out.append(float(m.result.params[sym].value))
            except Exception:
                out.append(None)
        return out
    try:
        m = fit(xs, cond, e, np.sum(counts, axis=0), o)
    except Exception:
        return [None] * len(counts)
    key = cond.target.split()[0]
    j = list(m.eigenvalues.keys()).index(key)
    lo, hi = fit_range(xs, cond, o)
    ee, _, n0 = xs._larch_pad(e, e)
    sel = (ee >= lo) & (ee <= hi)
    T = np.asarray(m.transfer_matrix, float)[sel]
    out = []
    for y in counts:
        yy = np.asarray(xs._larch_pad(e, y)[1], float)[sel]
        try:
            w = 1.0 / np.sqrt(np.maximum(yy, 1.0))
            coef = np.linalg.lstsq(T * w[:, None], yy * w, rcond=None)[0]
            if o['ml']:
                coef = poisson_lstsq(T, yy, coef)
            out.append(float(coef[j]))
        except Exception:
            out.append(None)
    return out


def task(args):
    name, v, reps, each_reps = args
    import common as C
    xs = C.xs
    xs._quiet()
    o = opts(v)
    c, spec, truth, series = C.draws(name, range(max(reps, each_reps)))
    t0 = time.time()
    tw = c.twin()
    ts = tw.spectrum()
    k = {}
    for each in (False, True):
        try:
            r = larch_series(xs, tw, [ts] * 3, [ts.expected.copy() for _ in range(3)], o, each=each)
            v_ = [x for x in r if x is not None]
            k[each] = float(np.mean(v_)) / xs.TWIN_PHOTONS if v_ else math.nan
        except Exception:
            k[each] = math.nan
    rows = []
    for each, nrep in ((False, reps), (True, each_reps)):
        for rep in range(nrep):
            r = larch_series(xs, c, [spec] * c.series, series[rep], o, each=each)
            for jj, x in enumerate(r):
                rows.append(dict(condition=name, variant=v, method='larch_each' if each else 'larch', rep=rep,
                                 spectrum=jj, estimate=(x / k[each]) if x is not None and k[each] > 0 else None,
                                 truth=truth, k=k[each]))
    return rows, time.time() - t0


def summarise(rows):
    by = {}
    for r in rows:
        by.setdefault((r['condition'], r['method'], r['variant']), []).append(r)
    out = []
    for key, rr in by.items():
        est = np.array([r['estimate'] if r['estimate'] is not None else np.nan for r in rr], float)
        t = rr[0]['truth']
        ok = np.isfinite(est)
        rel = est[ok] / t - 1
        out.append(dict(condition=key[0], method=key[1], variant=key[2], n=len(rr), failed=int((~ok).sum()),
                        k=rr[0]['k'], bias=float(rel.mean()) if ok.sum() > 2 else math.nan,
                        bias_se=float(rel.std(ddof=1) / math.sqrt(ok.sum())) if ok.sum() > 2 else math.nan,
                        sd=float(rel.std(ddof=1)) if ok.sum() > 2 else math.nan))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reps', type=int, default=20)
    ap.add_argument('--each-reps', type=int, default=5)
    ap.add_argument('--conditions', default=','.join(TEST))
    ap.add_argument('--variants', default=','.join(VARIANTS))
    ap.add_argument('--jobs', type=int, default=14)
    ap.add_argument('--tag', default='tune')
    a = ap.parse_args()
    jobs = [(n, v, a.reps, a.each_reps) for n in a.conditions.split(',') for v in a.variants.split(',')]
    rows = []
    t0 = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, (r, dt) in enumerate(ex.map(task, jobs)):
            rows += r
            print('%d/%d %s %s %.0f s' % (i + 1, len(jobs), jobs[i][0], jobs[i][1], dt), flush=True)
    s = summarise(rows)
    with open(os.path.join(HERE, 'out', 'larch_%s.json' % a.tag), 'w') as f:
        json.dump(s, f, indent=1)
    print('done in %.0f s' % (time.time() - t0))


if __name__ == '__main__':
    main()
