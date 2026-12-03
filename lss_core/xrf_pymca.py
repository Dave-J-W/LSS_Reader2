"""PyMca's area of a fluorescence line, beside the reader's fit (an option; the owner, 2026-11-29, #144).

The tuned XRF shootout (C78, ``docs/studies/xrf_shootout/tuning.md``) found PyMca with a SNIP background of
15 channels (instead of its 30) as accurate as the reader's default fit on real scatter (25 of 96 conditions on
unseen blanks each), better with real line shapes (22 against 19) and at 6.1 keV, worse at 10 keV (0 of 16), with
error bars up to ~1.4× too small. On synthetic spectra the reader's fit leads (16 of 43 against 7). The owner chose
to report it beside the reader's fit "as an option only": the reader's fit stays the value plotted, merged and
exported, and this one is shown and saved beside it when the preference is on.

**The setting** is the shootout's ``pymca`` with ``background=(1, 15, 0)`` (``tests/tools/xrf_shootout.py``):
``ClassMcaTheory`` over the fit window, the element's whole line family at PyMca's ratios, Rayleigh and Compton at
the beam energy, Si escapes, SNIP strip of ``SNIP`` channels, Poisson weights. Two differences, where the reader
does not know what the shootout's known truth gave it:

- the detector's noise and Fano factor are fitted (``noise_kev``, ``fano`` hold them fixed when given, as the
  shootout did with the true values). The shootout's fairness probe found this better on real blanks (C82,
  ``docs/studies/xrf_shootout/fairness.md``): 30 of 96 unseen conditions accurate with the width free, against 25
  fixed, the most of any method; 10 keV from 0 to 5 of 16; pull SD 0.83–1.43. On synthetic spectra, where the
  stated width is exact, freeing it costs 2 of 43;
- the reader's spectra are normalised (counts × absorber / monitor, with dead time), so each spectrum is turned
  into effective counts (y/σ)² for PyMca's Poisson weights and the area and its error are scaled back by the
  spectrum's σ²/y. That is exact for Poisson counts times one factor per spectrum.

**Two modes** (the owner, 2026-11-29, after the like-for-like shootout #251, C83: "Offer both, series step as the
option's default"):

- ``'series'`` (the default): the series step every series method gets. PyMca's full fit of the series' sum gives
  each component's curve (the element's lines at their ratios, Rayleigh, Compton) and its continuum. Each
  spectrum is then the components' amplitudes, by least squares with Poisson weights from the sum's model scaled
  to that spectrum (two passes). The continuum, which PyMca subtracts rather than fits, is the sum's, scaled by
  the spectrum's share of the counts and held fixed. On unseen real blanks: 30 of 96 accurate, pull SD 0.88–1.10,
  half the reader's false signal; at 10 keV 7 of 16. Caveats: worse on XFNTR-like series, where the line changes
  a lot across the series (worst point 27 %), and on a sparse sum the SNIP strip runs low (+13 % at 100 photons).
- ``'each'``: each spectrum fitted alone, as the tuned shootout scored it (C78): 25 of 96 on real blanks, the
  worst XFNTR point 9 %. For series where the line changes a lot.

**Through the critical angle** (#352; measured 2026-12-02 on the shootout's synthetic XFNTR series, scatter
growing ×46 through Qc, 4 replicates): the series step reads the line 0.93–1.0 of the truth below the edge, then
lower and lower above it, 0.63–0.80 at Qz 0.05, with pull SDs of 5–8 (its errors far too small). The cause is the
shapes and continuum taken from the sum, which is dominated by the spectra above the edge: a free continuum
amplitude does not help, and a SNIP of 30 turns the deficit into +18 to +54 %. So when a series' counts in the fit
window change by more than ``SCATTER_CHANGE`` (max / min), the series step says so in its notes and points at
``'each'``. 'each' is not right there either (0.73–0.90 above the edge), but its worst point is better (0.25–0.27
off against 0.36 on the hard series). It is a warning, not a switch: the owner chose the series step as the default
(C83). **'each' mode's constant factor** below the edge (0.85–0.91 of the truth on these series, the same for a
fixed or a free width) is the SNIP strip of 15 channels taking part of the line: with 30 it reads 0.99–1.05.

PyMca: V. A. Solé et al., Spectrochim. Acta B 62, 63 (2007), https://github.com/silx-kit/pymca. Not needed by the
reader otherwise; ``available()`` says whether it can be imported.
"""
import math

import numpy as np

SNIP = 15                 # channels: the tuned shootout's pick for real scatter (C78)
LINE_TOLERANCE_KEV = 0.15
MODES = ('series', 'each')    # the series step (default, C83) or each spectrum alone (C78)
# window counts max / min across a series above which the series step warns (#352): steady series (blanks, time
# series) stay within ×1–2, an XFNTR through Qc goes ×40–50. An assumption between the two, not a fitted value
SCATTER_CHANGE = 5.0


def available():
    """True when PyMca5 can be imported."""
    try:
        from PyMca5.PyMcaPhysics.xrf import ClassMcaTheory  # noqa: F401
        return True
    except ImportError:
        return False


def line_group(centre_kev, tolerance=LINE_TOLERANCE_KEV):
    """('Zn K', note): the element and line family whose main line (Kα1, or Lα1) is nearest ``centre_kev``,
    from PyMca's element table; (None, reason) when none lies within ``tolerance``. Close pairs (As Kα 10.54,
    Pb Lα 10.55) are told apart only by the nearest; give the element where that matters."""
    from PyMca5.PyMcaPhysics import Elements
    best = None
    for el in Elements.ElementList:
        e = Elements.Element.get(el) or {}
        for group, line in (('K', 'KL3'), ('L', 'L3M5')):
            try:
                energy = float(e[line]['energy'])
            except (KeyError, TypeError, ValueError):
                continue
            d = abs(energy - centre_kev)
            if best is None or d < best[0]:
                best = (d, '%s %s' % (el, group), energy)
    if best is None or best[0] > tolerance:
        return None, 'no K or L main line within %.2f keV of %.3f keV' % (tolerance, centre_kev)
    return best[1], '%s (main line %.3f keV, %.3f from the line fitted)' % (best[1], best[2], best[0])


def _theory(group, beam_kev, calib, xmin, xmax, snip, noise_kev, fano):
    from PyMca5.PyMcaPhysics.xrf import ClassMcaTheory
    m = ClassMcaTheory.McaTheory()
    c = m.configure()
    el, fam = group.split()
    c['peaks'] = {el: fam}
    c['fit'].update(energy=[float(beam_kev)], energyweight=[1.0], energyflag=[1], energyscatter=[1], scatterflag=1,
                    escapeflag=1, sumflag=0, stripflag=1, stripalgorithm=1, snipwidth=int(snip), continuum=0,
                    linpolorder=5, hypermetflag=1, fitweight=1, xmin=int(xmin), xmax=int(xmax))
    for k in c['attenuators']:
        c['attenuators'][k][0] = 0
    a, b = calib
    c['detector'].update(zero=a, gain=b, fixedzero=0, fixedgain=0,
                         fixednoise=int(noise_kev is not None), fixedfano=int(fano is not None))
    if noise_kev is not None:
        c['detector']['noise'] = float(noise_kev)
    if fano is not None:
        c['detector']['fano'] = float(fano)
    m.configure(c)
    return m


def _counts(d):
    """(effective counts, k) of a normalised spectrum: y = k × counts for Poisson counts times one factor."""
    y, s = np.asarray(d[:, 1], float), np.asarray(d[:, 2], float)
    ok = (y > 0) & (s > 0) & np.isfinite(y) & np.isfinite(s)
    if not ok.any():
        return None, None
    k = float(np.median(s[ok] ** 2 / y[ok]))
    return np.where(np.isfinite(y), np.clip(y, 0, None), 0.0) / k, k


def _linear_step(A, y, w):
    """Weighted least squares of y on the columns of A (weights w = 1/σ): coefficients and covariance."""
    Aw = A * w[:, None]
    coef = np.linalg.lstsq(Aw, y * w, rcond=None)[0]
    return coef, np.linalg.pinv(Aw.T @ Aw)


def _series_step(m, ch, xmin, xmax, a, b, group, ns, ks):
    """The series step (module docstring): the sum's fit fixes the components and the continuum; each spectrum's
    amplitudes by Poisson-weighted least squares, two passes. Returns [(area, error) or None]."""
    tot = np.sum([n for n in ns if n is not None], axis=0)
    m.setData(ch, tot, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
    m.estimate()
    m.startfit(digest=0)
    r = m.digestresult()
    groups = list(r['groups'])
    j = groups.index(group)
    comps = [np.asarray(r['y' + g], float) for g in groups]
    cont = np.asarray(r['continuum'], float)
    yfit = np.asarray(r['yfit'], float)
    rest = yfit - np.sum(comps, axis=0) - cont
    if np.max(np.abs(rest)) > 1e-6 * np.max(yfit):
        comps.append(rest)
    A = np.column_stack(comps)
    idx = np.asarray(r['xdata'], int) - 1
    area = float(r[group]['fitarea'])
    total = float(np.sum(tot[idx]))
    out = []
    for n, k in zip(ns, ks):
        if n is None:
            out.append(None)
            continue
        y = n[idx]
        try:
            share = float(np.sum(y)) / total if total > 0 else 1.0 / len(ns)
            base = cont * share                       # PyMca subtracts its continuum: the sum's share, held fixed
            coef, cov = _linear_step(A, y - base, 1 / np.sqrt(np.maximum(yfit * share, 0.5)))
            coef, cov = _linear_step(A, y - base, 1 / np.sqrt(np.maximum(A @ coef + base, 0.5)))
            out.append((float(coef[j] * area) * k, float(math.sqrt(max(cov[j, j], 0.0)) * area) * k))
        except (ValueError, np.linalg.LinAlgError):
            out.append(None)
    return out


def fit_series(data, x_range, beam_kev, group, snip=SNIP, noise_kev=None, fano=None, mode='series'):
    """PyMca's area of line family ``group`` ('Zn K') in each of ``data`` (normalised spectra: arrays of energy
    (keV, uniform), y, σ, as the reader's), fitted over ``x_range`` (keV) with the beam at ``beam_kev``; ``mode``
    'series' (the series step, the default) or 'each' (module docstring). Returns ([(area, error) or None per
    spectrum], notes); the area in the units of y × channels, as the reader's areas (its fit's area / step)."""
    if not available():
        raise RuntimeError('PyMca5 is not installed (pip install PyMca5)')
    if mode not in MODES:
        raise ValueError('mode: %s' % ', '.join(MODES))
    x = np.asarray(data[0], float)[:, 0]
    b = float(np.median(np.diff(x)))
    a = float(x[0]) - b * 1.0                       # channel 1 first, as the shootout
    lo, hi = float(min(x_range)), float(max(x_range))
    xmin, xmax = int(round((lo - a) / b)), int(round((hi - a) / b))
    m = _theory(group, beam_kev, (a, b), xmin, xmax, snip, noise_kev, fano)
    ch = np.arange(1, len(x) + 1, dtype=float)
    out, notes, failed, warn = [], [], 0, None
    if mode == 'series':
        ns, ks = zip(*[_counts(d) for d in data])
        win = (x >= lo) & (x <= hi)
        sums = [float(np.sum(n[win])) for n in ns if n is not None]
        change = max(sums) / min(sums) if sums and min(sums) > 0 else None
        try:
            out = _series_step(m, ch, xmin, xmax, a, b, group, list(ns), list(ks))
        except Exception as e:                          # PyMca's fit of the sum failed: said, never raised
            out = [None] * len(data)
            notes.append('PyMca\'s fit of the sum failed (%s)' % e)
        if change is not None and change > SCATTER_CHANGE:
            warn = ('the counts in the fit window change x%.0f across the series (scatter through the critical '
                    'angle?): the series step\'s shapes from the sum misread the spectra far from it (synthetic '
                    'XFNTR: up to -35 %% above the edge); compare mode=\'each\'' % change)
        failed = sum(v is None for v in out)
        data = []                                       # done: skip the each-spectrum loop below
    for d in data:
        y, s = np.asarray(d[:, 1], float), np.asarray(d[:, 2], float)
        ok = (y > 0) & (s > 0) & np.isfinite(y) & np.isfinite(s)
        if not ok.any():
            out.append(None)
            failed += 1
            continue
        k = float(np.median(s[ok] ** 2 / y[ok]))        # y = k × counts for Poisson counts times one factor
        n = np.where(np.isfinite(y), np.clip(y, 0, None), 0.0) / k
        try:
            m.setData(ch, n, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
            m.estimate()
            m.startfit(digest=0)
            r = m.digestresult()
            area, err = float(r[group]['fitarea']) * k, float(r[group]['sigmaarea']) * k
            out.append((area, err) if math.isfinite(area) else None)
        except Exception:                               # a PyMca failure is reported, never raised
            out.append(None)
            failed += 1
    notes.append('PyMca %s, SNIP %d channels, %s, %.2f-%.2f keV, beam %.2f keV%s' % (
        group, snip, 'shapes from the series\' sum' if mode == 'series' else 'each spectrum alone', lo, hi,
        beam_kev, '' if noise_kev is None else ', noise and Fano fixed'))
    if failed:
        notes.append('PyMca failed on %d of %d spectra' % (failed, len(out)))
    if warn:
        notes.append(warn)
    return out, notes


def main_line(group):
    """The main line's energy (keV) of ``group`` ('Zn K': Kα1, 'Pb L': Lα1) from PyMca's table."""
    from PyMca5.PyMcaPhysics import Elements
    el, fam = group.split()
    return float(Elements.Element[el]['KL3' if fam == 'K' else 'L3M5']['energy'])


def fit_range(group, beam_kev, x):
    """The range the tuned setting was scored on (the shootout's ``fit_range``): 1.5 keV below the main line
    (not below 1 keV) to 0.6 keV above the beam, within the spectrum's energies ``x``."""
    lo, hi = max(1.0, main_line(group) - 1.5), float(beam_kev) + 0.6
    return max(lo, float(np.min(x))), min(hi, float(np.max(x)))


def fit_spectra(data, energies, centre_kev=None, group=None, snip=SNIP, mode='series'):
    """PyMca beside the reader's line fit, as the MCA tab's option (the owner, 2026-11-29): each spectrum of
    ``data`` (normalised: energy, y, σ) at its beam energy ``energies`` (keV; spectra at one energy share a fit
    model, so an energy scan works), for ``group`` or the family whose main line is nearest ``centre_kev``;
    ``mode`` 'series' (default) or 'each'. Returns dict(fits=[(area, error) or None], group, notes, mode)."""
    notes = []
    if group is None:
        if centre_kev is None:
            return dict(fits=[None] * len(data), group=None, notes=['no line energy to name the element by'])
        group, how = line_group(centre_kev)
        notes.append(how)
        if group is None:
            return dict(fits=[None] * len(data), group=None, notes=notes)
    fits = [None] * len(data)
    e = [float(v) for v in energies]
    x = np.asarray(data[0], float)[:, 0]
    for beam in sorted(set(e)):
        idx = [k for k, v in enumerate(e) if v == beam]
        out, n = fit_series([data[k] for k in idx], fit_range(group, beam, x), beam, group, snip, mode=mode)
        for k, f in zip(idx, out):
            fits[k] = f
        notes += n
    return dict(fits=fits, group=group, notes=notes, mode=mode)
