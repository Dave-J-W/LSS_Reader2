"""XRF shootout, tuned (#144): each library given a small grid of settings, the best chosen on a
separate draw of spectra, and the choice scored on the committed run's own seeds.

    python tests/tools/xrf_tune.py --out docs/studies/xrf_shootout/tune [--stage tune,test] [--jobs 28]

Run from the repository root in the shootout's environment (``docs/studies/xrf_shootout/README.md``:
PyMca5, scikit-beam, xraylarch). The owner (2026-11-26): "I don't believe each library/method was
optimized enough." So each library gets the settings its own documentation offers, and one fixed setting
per library is picked the same way for all.

**The variants** are method names ``library:key=value/...`` added to ``xrf_shootout``'s methods (the
committed ones are untouched):

- ``xeray:win=W/wt=0|1``: XeRay's Gaussian on a straight line over the main line ± W FWHM (XeRay's own
  box is 2); ``wt=1`` refits with Poisson weights from the first fit's curve. The error is the fit's own
  (from its covariance, scaled by the misfit when unweighted) instead of √(all counts in the window).
- ``pymca:tails=0|1/bg=B``: PyMca with Gaussian or Hypermet peaks; ``bg`` is ``sN`` (SNIP strip of
  N channels) or ``cN`` (no strip, PyMca's continuum N: 2 linear, 3 parabolic, 4 linear polynomial).
- ``pyxrf:bgw=W/wt=data|model``: PyXRF's SNIP width W (its parameter ``background_width``; 0.5 is its
  default) and weights from the data (as PyXRF) or from the first fit's curve; errors from the weighted
  linear step's covariance.
- ``larch:scatter=full|c2|narrow/each=0|1``: Larch's model as the shootout builds it (beam in keV,
  amplitudes started from the data), with the GUI's second Compton peak, or the narrow fit (the target's
  lines ± 1 keV, Larch's background, no scatter peaks); the series path or each spectrum alone.
- the reader's own options (``window``, ``fit_data``, ``p1``, ``p1p2``, ``p1p3``, ``p1p2p3``).
- phase 4's engines, each in its own module: ``template:win=W/series=0|1/exp=E/smooth=S/terr=0|1``
  (``xrf_template.template_t``: a measured blank as the excitation scatter's shape), ``sherpa:stat=cash|wstat/
  bkg=poly|template/win=W/series=0|1`` (``xrf_sherpa.sherpa_t``; Sherpa runs in its own environment, and its ids
  are skipped where it does not import) and ``bayes:win=W/series=0|1/prior=flat|jeffreys/width=sum|detector/
  esc=0|1`` (``xrf_bayes.bayes_t``: the posterior of the line's photons).
- phase 6's hybrid recommender, ``recommender:type=time_series|single_spectrum|xfntr|detection_limit``
  (``xrf_recommend.recommend_t``): it recognises the conditions, looks up the committed rule table and runs the
  methods it names through ``run_method``. With it among the methods, the workers run it inside
  ``xrf_recommend.context`` (each method it runs calibrated as the bench calibrates every engine), and the stage
  'grid' writes its choices to ``recommend_log.csv`` beside the scores.

**Tune.** Every variant on every condition, 100 spectra each, drawn with seed 20261129 (the committed
run's is 20261125). Per library the pick is the variant accurate (|bias| < 2 %) in the most conditions,
ties broken by the median |bias|. **Test.** The picks, and the committed methods for reference, on
the committed seeds: 1000 spectra per condition and the XFNTR series, as ``run/``.

**On real scatter** (``--bench blanks``; the owner, 2026-11-29: "Use the real scatter examples we have and
combine with synthetic fluorescence lines to test fitting"): the same grid on ``xrf_blanks``' design, synthetic
lines of known photons in the ten clean real blanks (the blanks study: three beam energies, two detectors).
Tuned on half the blanks, one or two per energy (``TUNE_BLANKS``), 200 spectra per condition, thinning seed
20261129; the pick by the same rule. Tested on all ten blanks with the committed seeds (as ``run_blanks/``):
the picks from both benches and the untuned settings, scored on the blanks the tuning never saw
(``HELD_OUT``) and on all ten, with the false signal on the bare blanks. Stage ``line`` reruns that test with
the line-shape study's real line shapes (``--line-shape line``; Larch each spectrum left out); stage ``cross``
(synthetic bench) scores the real-scatter picks on the synthetic test.

**Stage ``types``** (fitbench phase 5; ``fitbench.grid.types_command``): the given methods (``--methods``, a grid
part's bases and one-factor changes, ``fitbench.grid.methods``) on each experiment type's own series, by its own
tool: ``xrf_trend.py`` (a line that decays over a series: ``--trend-replicates`` series of ``--trend-points``),
``xrf_detect.py`` (the detection limit: ``--detect-replicates`` replicates of 10 spectra per condition and level)
and, on the synthetic bench only, ``xrf_exafs.py`` (``--exafs-replicates`` scans of 80 points across a K edge)
and the XFNTR curves again (``xrf_shootout.py``, the series design alone, ``--series-replicates`` repeats, with
``--robust``: their pulls per point, series_robust.csv; the same draws as the grid's curves). On the real blanks
the trend and the detection limit run on the held-out blanks (``HELD_OUT``, or ``--blanks``). A slice of the
synthetic bench (``--conditions``) is passed on, each tool getting the names it knows (``types_slice``). Each tool
writes into its own sub-folder ``trend``, ``detect``, ``exafs``, ``xfntr`` of ``--types-name``; each keeps its own
seed stream (the committed seed, 20261125, for the trend, the detection limit and the curves; xrf_exafs' own).

Outputs: ``tune/scores.csv``, ``picks.json``, ``test/scores.csv`` and ``series_scores.csv``; with
``--bench blanks`` ``blanks_tune/``, ``picks_blanks.json``, ``blanks_test/`` (``scores.csv``, ``zero.csv``);
``log.txt`` in each. Synthetic lines; the blanks are the committed public ones.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import argparse
import contextlib
import json
import math
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))
import xrf_shootout as xs        # noqa: E402
# phase 4's engines, at module level since the workers re-import this module. None of them needs Sherpa to
# import: xrf_sherpa imports it inside sherpa_t (sherpa_modules), so this module loads without it.
import xrf_bayes                 # noqa: E402
import xrf_sherpa                # noqa: E402
import xrf_template              # noqa: E402
import xrf_template_source         # noqa: E402
import xrf_recommend             # noqa: E402  (phase 6: the hybrid recommender; it imports this module lazily)

TUNE_SEED = 20261129
ROBUST_ARGS = []                 # ['--robust'] when asked: passed on to every xs.main / xb.main call
ACCURATE = 0.02

VARIANTS = {
    'reader': ['window', 'fit_data', 'p1', 'p1p2', 'p1p3', 'p1p2p3'],
    'xeray': ['xeray:win=%s/wt=%d' % (w, t) for w in ('1.5', '2', '3') for t in (0, 1)],
    'pymca': ['pymca:tails=%d/bg=%s' % (t, b) for t in (0, 1) for b in ('s15', 's30', 's60', 's100', 'c2', 'c4')],
    'pyxrf': ['pyxrf:bgw=%s/wt=%s' % (w, t) for w in ('0.5', '1', '2', '4') for t in ('data', 'model')],
    'larch': ['larch:scatter=%s/each=%d' % (s, e) for s in ('full', 'c2', 'narrow') for e in (0, 1)],
}
REFERENCE = ['p1', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pyxrf', 'larch', 'larch_each']
# Fairness probes (2026-11-29, the owner: "Are we using the same constraints or assumptions with every fit
# library? Do some have an unfair advantage?"): each takes away one asymmetry of the shootout's setup; run on
# both benches' test seeds with stage 'probe', beside the picks.
PROBES = ['readereach:m=p1p3', 'readereach:m=p1p2p3',
          'pymca:tails=0/bg=s15/width=free', 'pymca:tails=0/bg=s30/width=free',
          'pymca:tails=0/bg=s15/range=narrow', 'pyxrf:bgw=0.5/wt=data/range=narrow']
# Found in the replicate figures (xrf_replicates.py): the shootout's Larch model has no continuum, so its curve
# drops to zero past its last line; this probe gives it Larch's own background (stage 'probe2')
PROBES2 = ['larch:scatter=full/each=0/bg=1']
# Every library with the series step (the owner, 2026-11-29: "why not compare all libraries on the same
# conditions? That is, summing the multiple spectra to get constraints before struggling to fit the low signal
# ones"): XeRay and PyMca fitted each spectrum alone; the reader, PyXRF and Larch already took the shape from the
# sum. Stage 'series' (and 'series_line' on the blanks), both benches.
SERIES = ['xeray:series=1', 'xeray:win=1.5/series=1',
          'pymca:tails=0/bg=s30/series=1', 'pymca:tails=0/bg=s30/series=1/cont=free',
          'pymca:tails=0/bg=s15/series=1', 'pymca:tails=0/bg=s15/series=1/cont=free',
          'pymca:tails=0/bg=s15/width=free/series=1', 'pymca:tails=0/bg=s15/width=free/series=1/cont=free']
TUNE_BLANKS = ('E10-k', 'E9.2-a', 'E9.2-b', 'E6.1-a', 'E6.1-b')
HELD_OUT = ('E10-f', 'E9.2-c', 'E9.2-d', 'E6.1-c', 'E6.1-d')
REFERENCE_BLANKS = ['p1', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pyxrf', 'larch', 'larch_each']


def parse(method):
    lib, _, rest = method.partition(':')
    o = {}
    for kv in filter(None, rest.split('/')):
        k, v = kv.split('=')
        o[k] = v
    return lib, o


# ---- XeRay -----------------------------------------------------------------------------

def _linear_step(A, y, w):
    """Weighted least squares of y on the columns of A (weights w = 1/sigma): coefficients and covariance."""
    Aw = A * w[:, None]
    coef = np.linalg.lstsq(Aw, y * w, rcond=None)[0]
    return coef, np.linalg.pinv(Aw.T @ Aw)


def xeray_series(cond, spectra, counts, win='2'):
    """XeRay with the series step every series method gets (the owner, 2026-11-29: "summing the multiple spectra
    to get constraints before struggling to fit the low signal ones"): XeRay's own fit (Gaussian on a straight
    line, unweighted, its bounds) of the series' sum fixes the centre and width; each spectrum is then the
    Gaussian's height and the straight line, unweighted, as XeRay fits. Error from that fit's covariance, scaled
    by its misfit."""
    from scipy.optimize import least_squares
    e = spectra[0].energy
    half = float(win) * cond.fwhm
    box = (e >= cond.line - half) & (e <= cond.line + half)
    x = e[box]
    step = float(np.median(np.diff(e)))
    tot = np.sum(np.asarray(counts, float), axis=0)[box]
    peak, base, rng = cond.line, np.mean([np.mean(tot[:5]), np.mean(tot[-5:])]), float(np.ptp(tot))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(tot))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf,
                   max(float(np.mean(tot)), float(np.min(tot)) + 1e-9)])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base]), lb + 1e-9 * span, ub - 1e-9 * span)
    try:
        a = least_squares(lambda p: p[0] * np.exp(-((x - p[1]) / p[2]) ** 2 / 2) + p[3] * x + p[4] - tot, a0,
                          bounds=(lb, ub), method='trf').x
    except Exception:
        return [None] * len(counts)
    from scipy.optimize import lsq_linear
    g = np.exp(-((x - a[1]) / a[2]) ** 2 / 2)
    A = np.column_stack([g, x, np.ones_like(x)])
    unit = a[2] * math.sqrt(2 * math.pi) / step
    out = []
    for c in counts:
        y = np.asarray(c[box], float)
        try:
            # XeRay's own bounds, as it applies them to each spectrum: height >= 0, intercept between the
            # spectrum's minimum and its mean (its lsqnonlin bounds), slope free
            lo_b = np.array([0.0, -np.inf, float(np.min(y))])
            hi_b = np.array([np.inf, np.inf, max(float(np.mean(y)), float(np.min(y)) + 1e-9)])
            r = lsq_linear(A, y, bounds=(lo_b, hi_b))
            coef = r.x
            cov = np.linalg.pinv(A.T @ A)
            s2 = float(np.sum((y - A @ coef) ** 2)) / max(len(y) - 3, 1)
            out.append((float(coef[0] * unit), float(math.sqrt(max(cov[0, 0] * s2, 0.0)) * unit)))
        except Exception:
            out.append(None)
    return out


def xeray_t(cond, spectra, counts, win='2', wt='0', series='0'):
    if series == '1':
        return xeray_series(cond, spectra, counts, win)
    from scipy.optimize import least_squares
    e = spectra[0].energy
    half = float(win) * cond.fwhm
    box = (e >= cond.line - half) & (e <= cond.line + half)
    x = e[box]
    step = float(np.median(np.diff(e)))
    out = []
    for c in counts:
        y = np.asarray(c[box], float)
        peak = cond.line
        base = np.mean([np.mean(y[:5]), np.mean(y[-5:])])
        rng = float(np.ptp(y))
        lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(y))])
        ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf,
                       max(float(np.mean(y)), float(np.min(y)) + 1e-9)])
        a0 = np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base])
        span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
        a0 = np.clip(a0, lb + 1e-9 * span, ub - 1e-9 * span)

        def curve(a):
            return a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2) + a[3] * x + a[4]
        try:
            r = least_squares(lambda a: curve(a) - y, a0, bounds=(lb, ub), method='trf')
            w = np.ones_like(y)
            if wt == '1':
                w = 1.0 / np.sqrt(np.maximum(curve(r.x), 1.0))
                a1 = np.clip(r.x, lb + 1e-9 * span, ub - 1e-9 * span)
                r = least_squares(lambda a: (curve(a) - y) * w, a1, bounds=(lb, ub), method='trf')
            a = r.x
            area = a[0] * a[2] * math.sqrt(2 * math.pi) / step
            J = r.jac
            cov = np.linalg.pinv(J.T @ J)
            if wt != '1':                                   # unweighted: scale by the misfit
                cov *= float(np.sum(r.fun ** 2)) / max(len(y) - len(a), 1)
            g = np.array([a[2], 0.0, a[0], 0.0, 0.0]) * math.sqrt(2 * math.pi) / step
            out.append((float(area), float(math.sqrt(max(g @ cov @ g, 0.0)))))
        except Exception:
            out.append(None)
    return out


# ---- PyMca -----------------------------------------------------------------------------

def narrow_range(cond):
    """The target's lines (weight > 2 %) ± 1 keV, kept 0.3 keV below the beam and inside the shootout's range:
    the window Larch's narrow fit uses, offered to every full-spectrum library (fairness probe)."""
    lo, hi = cond.fit_range()
    ls = [en for _, en, w in xs.mm.family_lines(cond.target, cond.beam.energy) if w > 0.02]
    return max(lo, min(ls) - 1.0), min(max(ls) + 1.0, cond.beam.energy - 0.3)


_PYMCA_T = {}


def _pymca_theory_t(cond, tails, background, width, rng):
    """xrf_shootout._pymca_theory with two fairness options: ``width`` 'free' lets PyMca refine the detector's
    noise and Fano factor (the shootout holds them at the stated detector's), ``rng`` 'narrow' fits only
    ``narrow_range``."""
    if width == 'fixed' and rng == 'full':
        return xs._pymca_theory(cond, tails, background)
    from PyMca5.PyMcaPhysics.xrf import ClassMcaTheory
    key = (tuple(sorted(cond.elements)), cond.beam.energy, cond.detector.noise, cond.detector.fano, tails,
           cond.fit_range(), background, tuple(cond.calib), width, rng)
    if key in _PYMCA_T:
        return _PYMCA_T[key]
    m = ClassMcaTheory.McaTheory()
    c = m.configure()
    c['peaks'] = {k.split()[0]: k.split()[1] for k in cond.elements}
    lo, hi = cond.fit_range() if rng == 'full' else narrow_range(cond)
    a, b, _ = cond.calib
    xmin, xmax = int(round((lo - a) / b)), int(round((hi - a) / b))
    c['fit'].update(energy=[cond.beam.energy], energyweight=[1.0], energyflag=[1], energyscatter=[1], scatterflag=1,
                    escapeflag=1, sumflag=0, stripflag=background[0], stripalgorithm=1, snipwidth=background[1],
                    continuum=background[2], linpolorder=5,
                    hypermetflag=15 if tails else 1, fitweight=1, xmin=xmin, xmax=xmax)
    for k in c['attenuators']:
        c['attenuators'][k][0] = 0
    free = 0 if width == 'free' else 1
    c['detector'].update(zero=a, gain=b, noise=cond.detector.noise, fano=cond.detector.fano, fixednoise=free,
                         fixedfano=free, fixedzero=0, fixedgain=0)
    m.configure(c)
    _PYMCA_T[key] = (m, xmin, xmax)
    return _PYMCA_T[key]


def pymca_series(cond, spectra, counts, tails, background, width, rng, cont='fixed'):
    """PyMca with the series step, as its batch tools fit a map with the shapes fixed: PyMca's full fit of the
    series' sum gives every component's curve (each element's lines at their ratios, the Rayleigh and Compton
    peaks) and its continuum; each spectrum is then their amplitudes, by least squares weighted with Poisson
    weights from the sum's model scaled to that spectrum (two passes). The continuum, which PyMca
    subtracts rather than fits, is the sum's, scaled by the spectrum's share of the series' counts and held fixed
    (``cont`` 'fixed'); or its amplitude is fitted with the components' (``cont`` 'free'). Measured: on sparse
    spectra PyMca's own fit of the sum reads the line high (SNIP strips too little of a near-flat background of
    a few counts: +13 % at 100 photons, +38 % at 30), and a fixed continuum carries that into every spectrum."""
    m, xmin, xmax = _pymca_theory_t(cond, tails, background, width, rng)
    group = '%s %s' % tuple(cond.target.split())
    a, b, _ = cond.calib
    n = len(counts)
    tot = np.sum(np.asarray(counts, float), axis=0)
    try:
        m.setData(np.arange(1, len(tot) + 1, dtype=float), tot, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
        m.estimate()
        m.startfit(digest=0)
        r = m.digestresult()
        groups = list(r['groups'])
        j = groups.index(group)
        comps = [np.asarray(r['y' + g], float) for g in groups]
        cont_shape = np.asarray(r['continuum'], float)
        rest = np.asarray(r['yfit'], float) - np.sum(comps, axis=0) - cont_shape
        if np.max(np.abs(rest)) > 1e-6 * np.max(np.asarray(r['yfit'], float)):
            comps.append(rest)
        A = np.column_stack(comps)
        idx = np.asarray(r['xdata'], int) - 1
        area = float(r[group]['fitarea'])
        total = float(np.sum(tot[idx]))
    except Exception:
        return [None] * n
    out = []
    for c in counts:
        y = np.asarray(c, float)[idx]
        try:
            # PyMca subtracts its continuum (the SNIP strip), it does not fit it: the sum's continuum, scaled by
            # this spectrum's share of the series' counts, is held fixed; the components' amplitudes are fitted
            share = float(np.sum(y)) / total if total > 0 else 1.0 / n
            mu0 = np.asarray(r['yfit'], float) * share
            if cont == 'free':
                b, Am = 0.0, np.column_stack([A, cont_shape])
            else:
                b, Am = cont_shape * share, A
            coef, cov = _linear_step(Am, y - b, 1 / np.sqrt(np.maximum(mu0, 0.5)))
            coef, cov = _linear_step(Am, y - b, 1 / np.sqrt(np.maximum(Am @ coef + b, 0.5)))
            out.append((float(coef[j] * area), float(math.sqrt(max(cov[j, j], 0.0)) * area)))
        except Exception:
            out.append(None)
    return out


def pymca_t(cond, spectra, counts, tails='0', bg='s30', width='fixed', range='full', series='0', cont='fixed'):
    if bg.startswith('s'):
        background = (1, int(bg[1:]), 0)
    else:
        background = (0, 30, int(bg[1:]))
    if series == '1':
        return pymca_series(cond, spectra, counts, tails == '1', background, width, range, cont)
    if width == 'fixed' and range == 'full':
        return xs.pymca(cond, spectra, counts, tails=tails == '1', background=background)
    m, xmin, xmax = _pymca_theory_t(cond, tails == '1', background, width, range)
    group = '%s %s' % tuple(cond.target.split())
    a, b, _ = cond.calib
    x = np.arange(1, len(counts[0]) + 1, dtype=float)
    out = []
    for y in counts:
        try:
            m.setData(x, y, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
            m.estimate()
            m.startfit(digest=0)
            r = m.digestresult()
            out.append((float(r[group]['fitarea']), float(r[group]['sigmaarea'])))
        except Exception:
            out.append(None)
    return out


def reader_each(cond, spectra, counts, m='p1p3'):
    """Fairness probe: the reader's fit with each spectrum alone (a series of one), as XeRay, PyMca and Larch
    each fit, instead of the width and centre from the series' sum."""
    out = []
    for s, c in zip(spectra, counts):
        try:
            out += xs.reader(m, cond, [s], [c])
        except Exception:
            out.append(None)
    return out


# ---- PyXRF -----------------------------------------------------------------------------

def _sk_escape(xm, snip_method, e, y, sel, p, bgw):
    """The Si escape shadow of one spectrum at ratio 1, on the fit range: the spectrum less its SNIP continuum
    (taken over the whole spectrum), moved down by the Si Ka energy with scikit-beam's compute_escape_peak.
    PyXRF subtracts such a shadow, times its escape ratio, before fitting."""
    y = np.asarray(y, float)
    net = y - snip_method(y, p['e_offset']['value'], p['e_linear']['value'], 0.0, width=float(bgw))
    cal = {'e_offset': {'value': float(e[0])}, 'e_linear': {'value': float(e[-1] - e[0]) / (len(e) - 1)},
           'e_quadratic': {'value': 0.0}}
    xe, ye = xm.compute_escape_peak(net, 1.0, cal)
    return np.interp(e[sel], xe, ye, left=0.0, right=0.0)


def pyxrf_t(cond, spectra, counts, bgw='0.5', wt='data', range='full', esc='0'):
    """``esc=1``: model the Si escape peaks, as PyXRF does with scikit-beam's ``si_escape`` parameter. scikit-beam's
    ModelSpectrum leaves that parameter out of its model, so the escape is handled as PyXRF handles it: a shadow of
    the data moved down by the Si Ka energy (``_sk_escape``), times a ratio, subtracted before each fit. The ratio
    is fitted once, on the series' sum (a free non-negative column beside the lines, capped at ``si_escape``'s
    bound of 0.5 in scikit-beam's full parameter list; its default set leaves the parameter out), stored in
    ``si_escape``, and the sum refitted with the escape taken away. When the ratio clamps to 0 the first fit's
    parameters, lines and matrix are kept (no second ``model_fit``), so the estimates are those of ``esc=0``.
    ``esc=0`` (the default) leaves today's numbers exactly as they were."""
    from skbeam.core.fitting import xrf_model as xm
    from skbeam.core.fitting.background import snip_method
    e = spectra[0].energy
    lo, hi = cond.fit_range() if range == 'full' else narrow_range(cond)
    sel = (e >= lo) & (e <= hi)
    ch = np.arange(1, len(e) + 1, dtype=float)[sel]
    names = [k.replace(' ', '_') for k in cond.elements]
    target = cond.target.replace(' ', '_')
    p = xs._sk_params(cond)
    p['non_fitting_values']['energy_bound_low']['value'] = lo
    p['non_fitting_values']['energy_bound_high']['value'] = hi
    p['non_fitting_values']['background_width'] = float(bgw)
    xm.set_parameter_bound(p, 'fit_with_tail')
    for k in ('e_offset', 'e_linear', 'e_quadratic', 'fwhm_offset', 'fwhm_fanoprime', 'coherent_sct_energy'):
        p[k]['bound_type'] = 'fixed'
    tot = np.sum(counts, axis=0)[sel]
    try:
        ms = xm.ModelSpectrum(p, names)
        ms.assemble_models()
        bg = snip_method(tot, p['e_offset']['value'], p['e_linear']['value'], 0.0, width=float(bgw))
        r = ms.model_fit(ch, tot - bg, weights=1 / np.sqrt(np.maximum(tot, 1)))
        xm.update_parameter_dict(p, r)
        lines, matv, element_area = xm.construct_linear_model(ch, p, names)
        ratio = 0.0
        if esc == '1':
            from skbeam.core.fitting.base.parameter_data import para_dict
            p['si_escape'] = dict(para_dict['si_escape'], bound_type='fixed')    # not in get_para()'s set
            es_tot = _sk_escape(xm, snip_method, e, np.sum(counts, axis=0), sel, p, bgw)
            c, _ = xm.nnls_fit(tot - bg, np.column_stack([matv, es_tot]), weights=1 / np.maximum(tot, 1))
            ratio = float(min(max(c[-1], 0.0), p['si_escape']['max']))
            p['si_escape']['value'] = ratio
            if ratio > 0:       # a ratio clamped to 0 takes nothing away: keep the first fit, no refit
                r = ms.model_fit(ch, tot - bg - ratio * es_tot, weights=1 / np.sqrt(np.maximum(tot, 1)))
                xm.update_parameter_dict(p, r)
                lines, matv, element_area = xm.construct_linear_model(ch, p, names)
    except Exception:
        return [None] * len(counts)
    j = lines.index(target) if target in lines else None
    out = []
    for y in counts:
        try:
            yy = np.asarray(y[sel], float)
            b = snip_method(yy, p['e_offset']['value'], p['e_linear']['value'], 0.0, width=float(bgw))
            net = yy - b
            if esc == '1' and ratio > 0:
                net = net - ratio * _sk_escape(xm, snip_method, e, y, sel, p, bgw)
            w = 1 / np.maximum(yy, 1)
            coef, _ = xm.nnls_fit(net, matv, weights=w)
            if wt == 'model':
                w = 1 / np.maximum(matv @ coef + b, 1)
                coef, _ = xm.nnls_fit(net, matv, weights=w)
            if j is None:
                out.append((0.0, math.nan))
                continue
            A = matv * np.sqrt(w)[:, None]
            cov = np.linalg.pinv(A.T @ A)
            scale = element_area.get(target, 1.0) if isinstance(element_area, dict) else 1.0
            out.append((float(coef[j] * scale), float(math.sqrt(max(cov[j, j], 0.0)) * scale)))
        except Exception:
            out.append(None)
    return out


# ---- Larch -----------------------------------------------------------------------------

def _larch_range(cond, narrow):
    lo, hi = cond.fit_range()
    if not narrow:
        return lo, hi
    ls = [en for _, en, w in xs.mm.family_lines(cond.target, cond.beam.energy) if w > 0.02]
    return max(lo, min(ls) - 1.0), min(max(ls) + 1.0, cond.beam.energy - 0.3)


def _larch_fit_t(cond, energy, y, scatter, bg='0', width='fixed'):
    from larch.xrf.xrf_model import xrf_model
    energy, y, n0 = xs._larch_pad(energy, y)
    narrow = scatter == 'narrow'
    lo, hi = _larch_range(cond, narrow)
    a, b, _ = cond.calib
    m = xrf_model(xray_energy=cond.beam.energy, count_time=1.0, energy_min=lo, energy_max=hi)
    m.set_detector(thickness=0.45, material='Si', cal_offset=energy[0] if n0 else a + b, cal_slope=b,
                   vary_cal_offset=False, vary_cal_slope=False, peak_step=1e-3, vary_peak_step=True, peak_tail=0.01,
                   vary_peak_tail=True, noise=cond.detector.noise / (2 * math.sqrt(2 * math.log(2))), vary_noise=width == 'free')
    if not narrow:
        m.add_scatter_peak(name='elastic', center=cond.beam.energy, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.0,
                           vary_center=False)
        m.add_scatter_peak(name='compton1', center=cond.beam.compton, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.5)
    if scatter == 'c2':
        m.add_scatter_peak(name='compton2', center=0.95 * cond.beam.energy, amplitude=1e5, step=0.025, tail=0.25,
                           beta=2.5, sigmax=2.0, vary_center=True, vary_step=False, vary_tail=False,
                           vary_sigmax=False, vary_beta=False)
    for k in cond.elements:
        m.add_element(k.split()[0])
    m.add_escape(scale=1.0, vary=True)
    if narrow or bg == '1':             # bg: Larch's own continuum (xrf_background) in the full model too
        from larch.xrf import xrf_background
        w = (energy >= lo) & (energy <= hi)
        bgr = np.zeros(len(energy))
        bgr[w] = xrf_background(energy[w], np.asarray(y, float)[w])
        m.add_background(bgr, vary=True)
    xs._larch_start(cond, m, energy, np.asarray(y, float))
    m.fit_spectrum(SimpleNamespace(energy=energy, counts=y), energy_min=lo, energy_max=hi, max_nfev=3000)
    return m


def larch_t(cond, spectra, counts, scatter='full', each='0', bg='0', width='fixed'):
    """``width=free``: Larch refines the detector's width (its electronic noise, ``vary_noise``) in the nonlinear
    fit, from the detector's value as the start; ``width=fixed`` (the default) holds it at the detector's value
    and leaves today's numbers exactly as they were."""
    e = spectra[0].energy
    sym = 'amp_' + cond.target.split()[0].lower()
    if each == '1':
        out = []
        for y in counts:
            try:
                m = _larch_fit_t(cond, e, y, scatter, bg, width)
                p = m.result.params[sym]
                out.append((float(p.value), float(p.stderr) if p.stderr else math.nan))
            except Exception:
                out.append(None)
        return out
    try:
        m = _larch_fit_t(cond, e, np.sum(counts, axis=0), scatter, bg, width)
    except Exception:
        return [None] * len(counts)
    j = list(m.eigenvalues.keys()).index(cond.target.split()[0])
    lo, hi = _larch_range(cond, scatter == 'narrow')
    ee = xs._larch_pad(e, e)[0]
    sel = (ee >= lo) & (ee <= hi)
    T = np.asarray(m.transfer_matrix, float)[sel]
    out = []
    for y in counts:
        try:
            yy = np.asarray(xs._larch_pad(e, y)[1], float)[sel]
            w = 1.0 / np.sqrt(np.maximum(yy, 1.0))
            A = T * w[:, None]
            coef = np.linalg.lstsq(A, yy * w, rcond=None)[0]
            cov = np.linalg.pinv(A.T @ A)
            out.append((float(coef[j]), float(math.sqrt(max(cov[j, j], 0.0)))))
        except Exception:
            out.append(None)
    return out


# ---- dispatch --------------------------------------------------------------------------

_ORIGINAL = xs.run_method
TUNED = {'xeray': xeray_t, 'pymca': pymca_t, 'pyxrf': pyxrf_t, 'larch': larch_t, 'readereach': reader_each,
         'template': xrf_template.template_t, 'sherpa': xrf_sherpa.sherpa_t, 'bayes': xrf_bayes.bayes_t,
         'recommender': xrf_recommend.recommend_t}


def run_method(method, cond, spectra, counts):
    if ':' not in method:
        return _ORIGINAL(method, cond, spectra, counts)
    lib, o = parse(method)
    return TUNED[lib](cond, spectra, counts, **o)


xs.run_method = run_method       # xs.calibrate and xs.run_block look it up by name: workers re-import this module
_available = xs.available


# a tuned library's packages are checked through the plain id that needs the same ones; the template fit and the
# Bayesian fit need only numpy and scipy (as the reader's p1). So does the recommender itself: it checks each method
# it delegates to as it runs it (one whose packages do not import here gives no number, and it falls back)
_PLAIN_OF = {'xeray': 'xeray', 'pymca': 'pymca', 'pyxrf': 'pyxrf', 'larch': 'larch', 'readereach': 'p1',
             'template': 'p1', 'bayes': 'p1', 'recommender': 'p1'}


def _sherpa_imports():
    try:
        xrf_sherpa.sherpa_modules()
    except Exception as exc:          # pragma: no cover - depends on the environment
        return exc
    return None


def available(methods):
    """The methods whose packages import, and a note for each library that does not. Sherpa runs in its own
    environment (docs/notes/2026-11-30-sherpa-environment.md): its ids are dropped where it does not import. A
    tuned id of a library this function does not know (not in ``_PLAIN_OF``, nor Sherpa) raises ValueError
    rather than being dropped or run unchecked."""
    tuned = [parse(m)[0] if ':' in m else None for m in methods]
    unknown = sorted({lib for lib in tuned if lib is not None and lib != 'sherpa' and lib not in _PLAIN_OF})
    if unknown:
        raise ValueError('available: no package check for the tuned librar%s %s (add %s to _PLAIN_OF)'
                         % ('y' if len(unknown) == 1 else 'ies', ', '.join(unknown),
                            'it' if len(unknown) == 1 else 'them'))
    plain = [m if lib is None else _PLAIN_OF.get(lib) for m, lib in zip(methods, tuned)]
    ok, notes = _available(sorted({p for p in plain if p}))
    sherpa_ok = True
    if 'sherpa' in tuned:
        exc = _sherpa_imports()
        if exc is not None:
            sherpa_ok = False
            notes.append('%s skipped: sherpa does not import (%s)'
                         % (', '.join(m for m, lib in zip(methods, tuned) if lib == 'sherpa'), exc))
    return [m for m, p, lib in zip(methods, plain, tuned) if (p in ok if lib != 'sherpa' else sherpa_ok)], notes


xs.available = available


# ---- the replicate, for the measured blank -------------------------------------------------------------------
# The tuned functions are told only the condition, but the template fit's and Sherpa's measured blank is one per
# replicate series (xrf_template_source: its seed stream is [SEED, TEMPLATE_OFFSET + ci, rep]). So the benches'
# workers are wrapped: each replicate is run alone, inside xrf_template_source.replicate(rep). The draws are seeded
# per replicate ([SEED, ci, rep]), so running them one at a time draws the same spectra: no committed number moves.
_ORIGINAL_BLOCK = xs.run_block
_ORIGINAL_SERIES = xs.run_series
_ORIGINAL_BLANK = []             # xrf_blanks.run_blank, once blanks() has wrapped it
# the tuned libraries whose fits read the replicate (the measured blank's; the recommender may delegate to them, and
# logs the replicate); a call with none of them runs whole
_RECOMMENDER = 'recommender:'
_BY_REPLICATE = ('template:', 'sherpa:', _RECOMMENDER)
_ORIGINAL_CALIBRATE = xs.calibrate
_K = {}                          # this process's calibrations for the recommender: (condition, method) -> k


def _k_of(name, cond):
    """The bench's calibration of any method on the condition (xrf_shootout.calibrate, exactly as the bench
    calibrates each engine), for the recommender, which divides each method it runs by that method's k."""
    def k(method):
        if (name, method) not in _K:
            _K[(name, method)] = _ORIGINAL_CALIBRATE(name, cond, [method])[1][method][0]
        return _K[(name, method)]
    return k


def _recommends(methods):
    return any(str(m).startswith(_RECOMMENDER) for m in methods)


def _condition_of(item):
    """The XCond of a worker's item: a condition, an XFNTR curve (SeriesCond) or a real-blank condition (BlankCond)."""
    return item if isinstance(item, xs.XCond) else item.cond


def _each_replicate(run, args):
    """``run(args)`` one replicate at a time, each inside ``replicate(rep)``, where a method of the call reads the
    replicate (``_BY_REPLICATE``); else once with every replicate, which builds the expected spectra once. The rows
    are the same either way (the originals loop replicates outermost, methods within), but for the seconds. With a
    recommender among the methods, each replicate also runs inside ``xrf_recommend.context`` (the condition and
    replicate for its log, and the bench's calibration of the methods it runs)."""
    name, cond, methods, reps, ci = args
    if not any(str(m).startswith(_BY_REPLICATE) for m in methods):
        return run(args)
    rec = _recommends(methods)
    k = _k_of(name, _condition_of(cond)) if rec else None
    rows = []
    for rep in reps:
        with xrf_template_source.replicate(rep), (
                xrf_recommend.context(condition=name, replicate=rep, purpose='data', k_of=k) if rec
                else contextlib.nullcontext()):
            rows += run((name, cond, methods, [rep], ci))
    return rows


def calibrate(name, cond, methods):
    """xrf_shootout.calibrate; with a recommender among the methods, inside ``xrf_recommend.context`` (so the
    recommender divides each method it runs on the twin by that method's own k, and its own k is 1)."""
    if not _recommends(methods):
        return _ORIGINAL_CALIBRATE(name, cond, methods)
    with xrf_recommend.context(condition=name, replicate='', purpose='calibration', k_of=_k_of(name, cond)):
        return _ORIGINAL_CALIBRATE(name, cond, methods)


@contextlib.contextmanager
def recommend_context(name, cond, rep, methods):
    """For the experiment types' tools (xrf_trend, xrf_detect), around one replicate's fits of condition ``name``
    (``cond``: what the methods are told): with a recommender among ``methods``, ``xrf_recommend.context`` (the
    condition and replicate for its log, and the bench's calibration of each method it runs on ``cond``'s clean
    twin, as the grid's workers give it); else nothing, so no other method's numbers can move."""
    if not _recommends(methods):
        yield
        return
    with xrf_recommend.context(condition=name, replicate=rep, purpose='data', k_of=_k_of(name, cond)):
        yield


# the experiment type a types tool scores, for the recommender's ids (``tool_methods``): EXAFS has no recommender type
TOOL_TYPE = {'trend': 'time_series', 'detect': 'detection_limit', 'exafs': None, 'xfntr': 'xfntr'}


def tool_methods(methods, tool):
    """``methods`` (comma separated) for one types tool: every id but a recommender's of another type than the
    tool scores (``TOOL_TYPE``), so a held-out types run fits each recommender only on its own type's series."""
    keep = []
    for m in str(methods or '').split(','):
        if not m:
            continue
        if m.startswith(_RECOMMENDER):
            typ = dict(kv.partition('=')[::2] for kv in m[len(_RECOMMENDER):].split('/')).get('type')
            if typ != TOOL_TYPE[tool]:
                continue
        keep.append(m)
    return ','.join(keep)


@contextlib.contextmanager
def recommend_log(folder, methods):
    """With a recommender among ``methods`` (comma separated): the workers' log parts go to ``folder``
    (xrf_recommend.LOG_ENV), joined into its recommend_log.csv at the end; else nothing."""
    if not _recommends(str(methods or '').split(',')):
        yield
        return
    os.makedirs(folder, exist_ok=True)
    xrf_recommend.clear_parts(folder)
    old = os.environ.get(xrf_recommend.LOG_ENV)
    os.environ[xrf_recommend.LOG_ENV] = os.path.abspath(folder)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(xrf_recommend.LOG_ENV, None)
        else:
            os.environ[xrf_recommend.LOG_ENV] = old
        xrf_recommend.merge_logs(folder)


def run_block(args):
    """xrf_shootout.run_block, one replicate at a time, each inside ``xrf_template_source.replicate``."""
    return _each_replicate(_ORIGINAL_BLOCK, args)


def run_series(args):
    """xrf_shootout.run_series, the same."""
    return _each_replicate(_ORIGINAL_SERIES, args)


def run_blank(args):
    """xrf_blanks.run_blank, the same (in a worker, xrf_blanks' own function is the original)."""
    import xrf_blanks as xb
    return _each_replicate(_ORIGINAL_BLANK[0] if _ORIGINAL_BLANK else xb.run_blank, args)


def _wrap_blanks(xb):
    if xb.run_blank is not run_blank:
        _ORIGINAL_BLANK[:] = [xb.run_blank]
        xb.run_blank = run_blank


xs.run_block = run_block         # xs.main submits them by name; the workers re-import this module
xs.run_series = run_series
xs.calibrate = calibrate         # xs.main and xrf_blanks.main map it by name too


def library(method):
    if ':' in method:
        return parse(method)[0]
    if method in VARIANTS['reader']:
        return 'reader'
    return method.split('_')[0]


def pick(rows):
    """Per library: the variant accurate in the most conditions, ties by the median |bias|."""
    by = {}
    for r in rows:
        try:
            b = float(r['bias'])
        except (KeyError, TypeError, ValueError):
            b = math.nan
        by.setdefault(r['method'], []).append(b)
    table, picks = [], {}
    for lib, vs in VARIANTS.items():
        best = None
        for v in vs:
            b = np.array(by.get(v, []), float)
            if not len(b):
                continue
            ok = np.isfinite(b)
            n_acc = int(np.sum(np.abs(b[ok]) < ACCURATE))
            med = float(np.median(np.abs(np.where(ok, b, 10.0))))       # a failed condition counts as 1000 %
            table.append(dict(library=lib, variant=v, accurate=n_acc, conditions=len(b), median_abs_bias=med))
            if best is None or (n_acc, -med) > (best[1], -best[2]):
                best = (v, n_acc, med)
        if best:
            picks[lib] = dict(variant=best[0], accurate=best[1], median_abs_bias=best[2])
    return picks, table


def read_csv(path):
    import csv
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def tuned_blanks(asked):
    """The tuning blanks a run uses: all of TUNE_BLANKS, or those of them asked for, in TUNE_BLANKS' order."""
    if not asked:
        return TUNE_BLANKS
    asked = set(asked.split(','))
    return tuple(b for b in TUNE_BLANKS if b in asked)


def blanks(a):
    import xrf_blanks as xb
    _wrap_blanks(xb)
    os.makedirs(a.out, exist_ok=True)
    libs = a.libraries.split(',')
    stages = a.stage.split(',')
    only = ['--blanks', a.blanks] if a.blanks else []      # a slice: the draws follow the full ten-blank design
    tune_blanks = tuned_blanks(a.blanks)
    if 'tune' in stages:
        methods = [v for lib in libs for v in VARIANTS[lib]]
        os.environ['XRF_BLANKS_SEED'] = str(TUNE_SEED)
        xb.SEED = TUNE_SEED
        xb.main(['--out', os.path.join(a.out, 'blanks_tune'), '--replicates', str(a.blank_tune_replicates),
                 '--chunk', '1', '--jobs', str(a.jobs), '--blanks', ','.join(tune_blanks),
                 '--seed-index', a.seed_index,
                 '--methods', ','.join(methods)] + ROBUST_ARGS)
        picks, table = pick(read_csv(os.path.join(a.out, 'blanks_tune', 'scores.csv')))
        xs.write_csv(os.path.join(a.out, 'blanks_tune', 'variants.csv'), table)
        with open(os.path.join(a.out, 'picks_blanks.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(dict(seed=TUNE_SEED, accurate=ACCURATE, blanks=tune_blanks, picks=picks), f, indent=1)
            f.write('\n')
    methods = []
    if 'test' in stages or 'line' in stages:
        for fn in ('picks.json', 'picks_blanks.json'):
            with open(os.path.join(a.out, fn), encoding='utf-8') as f:
                methods += [p['variant'] for p in json.load(f)['picks'].values()]
        methods = list(dict.fromkeys(methods + REFERENCE_BLANKS))
        os.environ['XRF_BLANKS_SEED'] = '20261125'
        xb.SEED = 20261125
    if 'test' in stages:
        xb.main(['--out', os.path.join(a.out, 'blanks_test'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--methods', ','.join(methods)] + only + ROBUST_ARGS)
    if 'probe' in stages:
        xb.main(['--out', os.path.join(a.out, 'probe_blanks'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--methods', ','.join(PROBES)] + only + ROBUST_ARGS)
    if 'probe2' in stages:
        xb.main(['--out', os.path.join(a.out, 'probe2_blanks'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--methods', ','.join(PROBES2)] + only + ROBUST_ARGS)
    if 'series' in stages:
        xb.main(['--out', os.path.join(a.out, 'series_blanks'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--methods', ','.join(SERIES)] + only + ROBUST_ARGS)
    if 'series_line' in stages:
        xb.main(['--out', os.path.join(a.out, 'series_blanks_line'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--line-shape', 'line', '--methods', ','.join(SERIES)] + only + ROBUST_ARGS)
    if 'line' in stages:
        # the line-shape study's real line shapes injected instead of the elastic's; Larch each spectrum left out
        # (hours)
        quick = [m for m in methods if m != 'larch_each' and 'each=1' not in m]
        xb.main(['--out', os.path.join(a.out, 'blanks_line'), '--replicates', str(a.blank_replicates),
                 '--jobs', str(a.jobs), '--line-shape', 'line', '--methods', ','.join(quick)] + only + ROBUST_ARGS)
    if 'grid' in stages:
        # the equal-terms grid (fitbench.grid): the given methods on the held-out blanks (or the asked-for ones),
        # with the committed seed; the draws follow the full ten-blank design
        os.environ['XRF_BLANKS_SEED'] = '20261125'
        xb.SEED = 20261125
        out = os.path.join(a.out, a.grid_name or 'grid_blanks')
        with recommend_log(out, a.methods):     # a recommender's choices: recommend_log.csv beside the scores
            xb.main(['--out', out, '--replicates', str(a.blank_replicates), '--jobs', str(a.jobs),
                     '--methods', a.methods] + (only or ['--blanks', ','.join(HELD_OUT)]) + ROBUST_ARGS)
    if 'types' in stages:
        types(a, 'blanks')


def types_slice(conditions):
    """{tool: [names] or None} of a synthetic slice ``conditions`` (comma separated, as --conditions; None: the
    whole design, every tool's None). Each tool gets the names it knows: the trend a trend name or its first
    field (smooth, smooth|tau1x), the detection limit its own conditions (xrf_detect.CONDITIONS), EXAFS its scans
    (cu_300, ...), the XFNTR curves the shootout's series (xfntr_smooth, ...). A tool that knows none is not run
    (an empty list). A base name the slice also asks for as a full trend name (``hard`` beside ``hard|tau3x``: the
    detection limit's condition and a trend series) selects no other trend series of that base."""
    if not conditions:
        return dict(trend=None, detect=None, exafs=None, xfntr=None)
    import xrf_trend
    import xrf_detect
    import xrf_exafs
    want = [w for w in conditions.split(',') if w]
    trend = list(xrf_trend.synthetic_design())
    full = [w for w in want if w in trend]
    named = {w.split('|')[0] for w in full}
    bases = {n.split('|')[0] for n in trend} - named
    return dict(trend=[w for w in want if w in full or w in bases], detect=[w for w in want if w in xrf_detect.CONDITIONS],
                exafs=[w for w in want if w in xrf_exafs.conditions()],
                xfntr=[w for w in want if w in xs.series_conditions()])


def types(a, bench):
    """The stage 'types' (module docstring): the trend, the detection limit and (synthetic bench) EXAFS tools on
    ``a.methods``, each into its own sub-folder of ``a.out``/``a.types_name``, with the committed seed; on the
    synthetic bench also the XFNTR curves again (the shootout's series design alone, with ``--robust``) into the
    sub-folder ``xfntr``, for their pulls per point (series_robust.csv). A slice (``--conditions`` on the synthetic
    bench, ``--blanks`` on the blanks) is passed on, each tool getting only the names it knows (``types_slice``)."""
    import xrf_trend
    import xrf_detect
    out = os.path.join(a.out, a.types_name or 'types_' + bench)
    jobs = ['--jobs', str(a.jobs)]
    os.environ['XRF_SHOOTOUT_SEED'] = os.environ['XRF_BLANKS_SEED'] = str(xs.COMMITTED_SEED)
    xs.SEED = xs.COMMITTED_SEED
    only = []
    sl = dict(trend=None, detect=None, exafs=None, xfntr=None)
    if bench == 'blanks':
        import xrf_blanks as xb
        xb.SEED = xs.COMMITTED_SEED
        only = ['--blanks', a.blanks or ','.join(HELD_OUT)]
    else:
        sl = types_slice(a.conditions)

    def cond(tool):
        names = sl[tool]
        return [] if names is None else ['--conditions', ','.join(names)]

    def run(tool, main, args):
        """One tool with its own methods (``tool_methods``: a recommender only on its own type's series), its
        choices in recommend_log.csv in its sub-folder; a tool left with no method is not run."""
        ms = tool_methods(a.methods, tool)
        if not ms:
            return
        sub = os.path.join(out, tool)
        with recommend_log(sub, ms):
            main(['--out', sub, '--methods', ms] + args)
    if sl['trend'] != []:
        run('trend', xrf_trend.main, ['--bench', bench, '--replicates', str(a.trend_replicates), '--points',
                                      str(a.trend_points)] + jobs + only + cond('trend'))
    if sl['detect'] != []:
        run('detect', xrf_detect.main, ['--bench', bench, '--replicates', str(a.detect_replicates)] + jobs + only
            + cond('detect'))
    if bench == 'synthetic':
        import xrf_exafs
        if sl['exafs'] != []:
            run('exafs', xrf_exafs.main, ['--replicates', str(a.exafs_replicates)] + jobs + cond('exafs'))
        if sl['xfntr'] != []:
            run('xfntr', xs.main, ['--design', 'series', '--series-replicates', str(a.series_replicates),
                                   '--robust'] + jobs + cond('xfntr'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--stage', default='tune,test')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--tune-replicates', type=int, default=10, help='series of 10 spectra per condition')
    ap.add_argument('--replicates', type=int, default=100)
    ap.add_argument('--series-replicates', type=int, default=40)
    ap.add_argument('--libraries', default=','.join(VARIANTS))
    ap.add_argument('--conditions', default=None)
    ap.add_argument('--seed-index', default='full', choices=('full', 'filtered'),
                    help="passed to the tools; 'filtered' remakes the committed real-blank tuning draw")
    ap.add_argument('--robust', action='store_true', help='passed to the tools: also write robust.csv')
    ap.add_argument('--methods', default=None,
                    help="stage 'grid' only: the methods to run (comma separated), e.g. fitbench.grid.methods")
    ap.add_argument('--grid-name', default=None,
                    help="stage 'grid' only: the sub-folder of --out it writes (default grid_synthetic or "
                         "grid_blanks), e.g. fitbench.grid.folder(bench, part=2)")
    ap.add_argument('--types-name', default=None,
                    help="stage 'types' only: the sub-folder of --out it writes (default types_synthetic or "
                         "types_blanks), e.g. fitbench.grid.types_folder(bench, part=2)")
    ap.add_argument('--trend-replicates', type=int, default=20, help="stage 'types': trend series per condition")
    ap.add_argument('--trend-points', type=int, default=10, help="stage 'types': spectra per trend series")
    ap.add_argument('--detect-replicates', type=int, default=20,
                    help="stage 'types': detection-limit replicates of 10 spectra per condition and level")
    ap.add_argument('--exafs-replicates', type=int, default=20,
                    help="stage 'types', synthetic bench: EXAFS scans of 80 points per condition")
    ap.add_argument('--bench', default='synthetic', help="'synthetic' (the shootout's conditions) or 'blanks'")
    ap.add_argument('--blank-replicates', type=int, default=50, help='series of 10 per blank condition (test)')
    ap.add_argument('--blank-tune-replicates', type=int, default=20)
    ap.add_argument('--blanks', default=None,
                    help='blanks bench only: run just these blanks (blank ids, comma separated, e.g. E10-k). '
                         'Their draws are the same as in the full run. The tune stage uses those of them it '
                         'tunes on (%s); its draws match the committed run only with --seed-index filtered and '
                         'a leading part of that list' % ', '.join(TUNE_BLANKS))
    a = ap.parse_args(argv)
    ROBUST_ARGS[:] = ['--robust'] if a.robust else []
    if a.blanks and a.bench != 'blanks':
        ap.error('--blanks is for the blanks bench only (--bench blanks)')
    if a.blanks and 'tune' in a.stage.split(',') and not tuned_blanks(a.blanks):
        ap.error('the tune stage tunes only on %s; none of %s is one of them'
                 % (', '.join(TUNE_BLANKS), a.blanks))
    for st in ('grid', 'types'):
        if st in a.stage.split(',') and not a.methods:
            ap.error("the stage '%s' needs --methods" % st)
    if a.bench == 'blanks':
        return blanks(a)
    os.makedirs(a.out, exist_ok=True)
    libs = a.libraries.split(',')
    stages = a.stage.split(',')
    cond = ['--conditions', a.conditions] if a.conditions else []
    if 'tune' in stages:
        methods = [v for lib in libs for v in VARIANTS[lib]]
        os.environ['XRF_SHOOTOUT_SEED'] = str(TUNE_SEED)
        xs.SEED = TUNE_SEED
        xs.main(['--out', os.path.join(a.out, 'tune'), '--design', 'conditions', '--replicates',
                 str(a.tune_replicates), '--jobs', str(a.jobs), '--chunk', '1', '--methods', ','.join(methods)] + cond + ROBUST_ARGS)
        picks, table = pick(read_csv(os.path.join(a.out, 'tune', 'scores.csv')))
        xs.write_csv(os.path.join(a.out, 'tune', 'variants.csv'), table)
        with open(os.path.join(a.out, 'picks.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(dict(seed=TUNE_SEED, accurate=ACCURATE, picks=picks), f, indent=1)
            f.write('\n')
    if 'test' in stages:
        with open(os.path.join(a.out, 'picks.json'), encoding='utf-8') as f:
            picks = json.load(f)['picks']
        methods = []
        for m in [p['variant'] for p in picks.values()] + REFERENCE:
            if m not in methods:
                methods.append(m)
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        xs.main(['--out', os.path.join(a.out, 'test'), '--replicates', str(a.replicates), '--series-replicates',
                 str(a.series_replicates), '--jobs', str(a.jobs), '--methods', ','.join(methods)] + cond + ROBUST_ARGS)
    if 'probe' in stages:
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        xs.main(['--out', os.path.join(a.out, 'probe_synthetic'), '--replicates', str(a.replicates),
                 '--series-replicates', str(a.series_replicates), '--jobs', str(a.jobs),
                 '--methods', ','.join(PROBES)] + cond + ROBUST_ARGS)
    if 'series' in stages:
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        xs.main(['--out', os.path.join(a.out, 'series_synthetic'), '--replicates', str(a.replicates),
                 '--series-replicates', str(a.series_replicates), '--jobs', str(a.jobs),
                 '--methods', ','.join(SERIES)] + cond + ROBUST_ARGS)
    if 'probe2' in stages:
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        xs.main(['--out', os.path.join(a.out, 'probe2_synthetic'), '--replicates', str(a.replicates),
                 '--series-replicates', str(a.series_replicates), '--jobs', str(a.jobs),
                 '--methods', ','.join(PROBES2)] + cond + ROBUST_ARGS)
    if 'grid' in stages:            # the equal-terms grid (fitbench.grid): the given methods, as the test stage
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        out = os.path.join(a.out, a.grid_name or 'grid_synthetic')
        with recommend_log(out, a.methods):     # a recommender's choices: recommend_log.csv beside the scores
            xs.main(['--out', out, '--replicates', str(a.replicates), '--series-replicates',
                     str(a.series_replicates), '--jobs', str(a.jobs), '--methods', a.methods] + cond + ROBUST_ARGS)
    if 'types' in stages:           # the experiment types' own series (fitbench.grid.types_command)
        types(a, 'synthetic')
    if 'cross' in stages:           # the real-blank picks on the synthetic test (those not already in test/)
        with open(os.path.join(a.out, 'picks.json'), encoding='utf-8') as f:
            done = {p['variant'] for p in json.load(f)['picks'].values()} | set(REFERENCE)
        with open(os.path.join(a.out, 'picks_blanks.json'), encoding='utf-8') as f:
            methods = [p['variant'] for p in json.load(f)['picks'].values() if p['variant'] not in done]
        os.environ['XRF_SHOOTOUT_SEED'] = str(xs.COMMITTED_SEED)
        xs.SEED = xs.COMMITTED_SEED
        xs.main(['--out', os.path.join(a.out, 'test_blank_picks'), '--replicates', str(a.replicates),
                 '--series-replicates', str(a.series_replicates), '--jobs', str(a.jobs),
                 '--methods', ','.join(methods)] + cond + ROBUST_ARGS)


if __name__ == '__main__':
    main()
