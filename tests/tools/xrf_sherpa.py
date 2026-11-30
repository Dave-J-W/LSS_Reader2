"""Sherpa (fitbench phase 4): X-ray astronomy's fitting library, with the Cash and W statistics.

    sherpa_t(cond, spectra, counts, stat='cash', bkg='poly', win='2', series='1')
        -> [(estimate, error) | None] per spectrum

The tuned tools' signature (``xrf_tune``: ``name_t(cond, spectra, counts, **settings)``), estimates in counts as
the others. Sherpa (the Chandra X-ray Center's, github.com/sherpa/sherpa, GPL) is not in the fitting environment:
it runs in its own (``docs/notes/2026-11-30-sherpa-environment.md`` says how it is made), so that installing it
cannot move the fitting environment's numpy or scipy. This module imports without Sherpa; ``sherpa_t`` needs it.

**The window** is the main line ± ``win`` FWHM of the detector (the condition's stated line and resolution). The
fit works in channels: x is the channel's index on the spectrum, the line Sherpa's ``NormGauss1D`` (its
``ampl`` is the line's counts, since the channels are one unit wide), its centre within ± 0.5 FWHM of the stated
line and its FWHM within 0.5-2 x the stated resolution's (as the template fit). The line's counts may go
negative (no floor at zero, so the false signal on a bare blank is not pushed up); every model stays positive
in practice, and where it does not Sherpa truncates it.

**The background** (``bkg``):

- ``poly``: Sherpa's ``Polynom1D``, a quadratic about the stated line (the reader's model: a Gaussian on a
  quadratic);
- ``template``: the measured blank (``xrf_template_source.template_for(cond, None)``: on the synthetic bench an
  independent draw of the condition's excitation scatter, on the real-blanks bench another blank of the same beam
  energy), resampled onto the data's channels as the template fit does (``xrf_template.resample``), as Sherpa's
  ``FixedTableModel`` (its values per channel) with its scale free. Where there is no template every spectrum
  gets ``None`` (``xrf_template_source.template_reason`` says why).

**The statistic** (``stat``):

- ``cash``: Cash's C, the Poisson likelihood, with the background a model as above;
- ``wstat``: the W statistic (Cash with a measured background, its counts per channel profiled out). The
  template is the background data set (Sherpa's ``DataPHA`` with ``set_background``), the line alone the source
  model, so W needs ``bkg=template`` (``bkg=poly`` with ``wstat`` is refused: ``ValueError``). W needs the ratio of
  the data's exposure to the blank's. No engine is told it, so it is the scale of the blank found by the Cash fit
  with the template (``bkg=template``): of the series' sum with ``series=1``, of the spectrum itself with
  ``series=0``.

**The series step** (``series``): ``1`` (default): the centre and width from the fit of the series' sum, then
each spectrum is fitted for its amplitudes (the line's counts and the background's terms), centre and width held;
``0``: each spectrum alone, the centre and width free.

**The error**: Sherpa's ``conf`` (the profile likelihood, 1 sigma) on the line's counts, half the distance between
its lower and upper bounds; the one side found when the other is not; NaN when neither is.

The optimiser is Sherpa's Nelder-Mead simplex (``NelderMead``; its Levenberg-Marquardt works with chi-square
only), run twice from where it stopped, since a single run stops short of the minimum.

Reads only the condition's stated line, resolution and calibration (``cond.line``, ``cond.fwhm``, the spectra's
``energy``), the counts, and the blank.
"""
import logging
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STATS = ('cash', 'wstat')
BACKGROUNDS = ('poly', 'template')
POS_FWHM = 0.5                   # the centre within ± this many FWHM of the stated line
WIDTH = (0.5, 2.0)               # the FWHM within these multiples of the stated resolution's

_S = {}


def sherpa_modules():
    """Sherpa's classes (imported on first use, its warnings at import kept quiet: on Windows its
    multiprocessing has no 'fork', and the region library is not built). Raises ImportError without Sherpa."""
    if not _S:
        prev = logging.root.manager.disable
        logging.disable(logging.WARNING)
        try:
            import sherpa
            from sherpa.astro.data import DataPHA
            from sherpa.data import Data1D
            from sherpa.estmethods import Confidence
            from sherpa.fit import Fit
            from sherpa.models.basic import FixedTableModel, NormGauss1D, Polynom1D
            from sherpa.optmethods import NelderMead
            from sherpa.stats import Cash, WStat
        finally:
            logging.disable(prev)
        _S.update(version=sherpa.__version__, DataPHA=DataPHA, Data1D=Data1D, Confidence=Confidence, Fit=Fit,
                  NormGauss1D=NormGauss1D, Polynom1D=Polynom1D, FixedTableModel=FixedTableModel, NelderMead=NelderMead,
                  Cash=Cash, WStat=WStat)
    return _S


def _template(cond, energy, n):
    """The blank on the data's channels, one row per spectrum, or None."""
    import xrf_template_source as ts        # task 1's; imported late so this module loads without it
    from xrf_template import resample
    got = ts.template_for(cond, None)
    if got is None:
        return None
    t = resample(got[0], got[1], energy)
    rows = [t] * n if t.ndim == 1 else list(t)
    return rows if len(rows) == n else None


class _Model:
    """The line and its background for one window; reused for every spectrum of a series."""

    def __init__(self, S, ch0, fw_ch, bkg):
        self.S = S
        self.line = S['NormGauss1D']('line')
        self.line.pos.set(ch0, min=ch0 - POS_FWHM * fw_ch, max=ch0 + POS_FWHM * fw_ch)
        self.line.fwhm.set(fw_ch, min=WIDTH[0] * fw_ch, max=WIDTH[1] * fw_ch)
        self.line.ampl.set(0.0, min=-1e12, max=1e12)
        self.bkg = bkg
        if bkg == 'poly':
            self.back = S['Polynom1D']('quad')
            self.back.offset.set(ch0)
            self.back.offset.freeze()
            for p in (self.back.c1, self.back.c2):
                p.thaw()
        elif bkg == 'template':
            self.back = S['FixedTableModel']('blank')
        else:
            self.back = None

    def model(self):
        return self.line if self.back is None else self.line + self.back

    def start(self, y, T=None):
        """Starting values from the data: the edges' level for the background, the net counts for the line."""
        y = np.asarray(y, float)
        k = max(2, len(y) // 10)
        edge = 0.5 * (np.mean(y[:k]) + np.mean(y[-k:]))
        if self.bkg == 'poly':
            self.back.c0.val, self.back.c1.val, self.back.c2.val = float(edge), 0.0, 0.0
            net = float(np.sum(y) - edge * len(y))
        elif self.bkg == 'template':
            T = np.asarray(T, float)
            self.back.load(T)
            ends = np.r_[:k, len(y) - k:len(y)]
            a = float(np.sum(y[ends]) / max(np.sum(T[ends]), 1e-12))
            self.back.ampl.set(max(a, 1e-6), min=0.0, max=1e12)
            net = float(np.sum(y) - a * np.sum(T))
        else:
            net = float(np.sum(y))
        self.line.ampl.val = max(net, 1.0)

    def hold_shape(self, hold):
        for p in (self.line.pos, self.line.fwhm):
            p.freeze() if hold else p.thaw()


def _conf_error(fit, par):
    """Half the 1-sigma profile-likelihood interval of ``par`` (conf); one side alone when only one is found."""
    prev = logging.root.manager.disable
    logging.disable(max(prev, logging.INFO))            # conf logs every bound it finds
    try:
        r = fit.est_errors(parlist=(par,))
    except Exception:
        return math.nan
    finally:
        logging.disable(prev)
    lo, hi = r.parmins[0], r.parmaxes[0]
    lo = None if lo is None or not np.isfinite(lo) else abs(float(lo))
    hi = None if hi is None or not np.isfinite(hi) else abs(float(hi))
    if lo is not None and hi is not None:
        return 0.5 * (lo + hi)
    if lo is not None or hi is not None:
        return lo if hi is None else hi
    return math.nan


def _fit(S, data, mdl, stat, error=True):
    conf = S['Confidence']()
    conf.config.update(sigma=1, parallel=False, numcores=1)
    f = S['Fit'](data, mdl.model(), stat, S['NelderMead'](), conf)
    f.fit()
    r = f.fit()             # the simplex stops early (measured: 0.06 % short on a noise-free line); a restart ends it
    if not r.succeeded or not np.isfinite(mdl.line.ampl.val):
        return None
    return float(mdl.line.ampl.val), (_conf_error(f, mdl.line.ampl) if error else math.nan)


def _cash(S, x, y, mdl, T=None, error=True):
    mdl.start(y, T)
    return _fit(S, S['Data1D']('y', x, np.asarray(y, float)), mdl, S['Cash'](), error)


def _wstat(S, x, y, T, ratio, mdl):
    """W: the line alone as the source, the blank the background, its exposure 1 / ratio of the data's."""
    src = S['DataPHA']('y', x, np.asarray(y, float), exposure=1.0, backscal=1.0)
    src.set_background(S['DataPHA']('blank', x, np.asarray(T, float), exposure=1.0 / ratio, backscal=1.0))
    mdl.start(np.asarray(y, float) - ratio * np.asarray(T, float))
    return _fit(S, src, mdl, S['WStat']())


def sherpa_t(cond, spectra, counts, stat='cash', bkg='poly', win='2', series='1'):
    """Sherpa's fit of the line (the module's docstring): [(line counts, error) | None] per spectrum."""
    if stat not in STATS or bkg not in BACKGROUNDS or series not in ('0', '1'):
        raise ValueError('sherpa: stat %r, bkg %r, series %r' % (stat, bkg, series))
    if stat == 'wstat' and bkg != 'template':
        raise ValueError('sherpa: the W statistic takes the measured blank as its background (bkg=template)')
    S = sherpa_modules()
    n = len(counts)
    e = np.asarray(spectra[0].energy, float)
    fw = float(cond.fwhm)
    half = float(win) * fw
    box = (e >= cond.line - half) & (e <= cond.line + half)
    if box.sum() < 6:
        return [None] * n
    step = float(np.median(np.diff(e)))
    idx = np.arange(len(e), dtype=float)
    x = idx[box]
    ch0 = float(np.interp(cond.line, e, idx))
    fw_ch = fw / step
    ys = [np.asarray(c, float)[box] for c in counts]
    rows = None
    if bkg == 'template':
        rows = _template(cond, e, n)
        if rows is None:
            return [None] * n
        rows = [np.asarray(r, float)[box] for r in rows]
        if any(float(np.sum(r)) <= 0 for r in rows):
            return [None] * n
    mdl = _Model(S, ch0, fw_ch, bkg)
    out = []
    if series == '1':
        T_sum = None if rows is None else np.sum(rows, axis=0)
        try:
            ref = _cash(S, x, np.sum(ys, axis=0), mdl, T_sum, error=False)
        except Exception:
            ref = None
        if ref is None:
            return [None] * n
        pos, width = mdl.line.pos.val, mdl.line.fwhm.val
        ratio = mdl.back.ampl.val if bkg == 'template' else None     # the blank's scale, the same in each spectrum
        line = _Model(S, ch0, fw_ch, None if stat == 'wstat' else bkg)
        line.line.pos.val, line.line.fwhm.val = pos, width
        line.hold_shape(True)
        for k, y in enumerate(ys):
            try:
                if stat == 'wstat':
                    out.append(_wstat(S, x, y, rows[k], ratio, line) if ratio and ratio > 0 else None)
                else:
                    out.append(_cash(S, x, y, line, None if rows is None else rows[k]))
            except Exception:
                out.append(None)
        return out
    for k, y in enumerate(ys):
        try:
            m = _Model(S, ch0, fw_ch, bkg)
            if stat == 'cash':
                out.append(_cash(S, x, y, m, None if rows is None else rows[k]))
                continue
            r = _cash(S, x, y, m, rows[k], error=False)
            ratio = m.back.ampl.val if r is not None else 0.0
            w = _Model(S, ch0, fw_ch, None)
            w.line.pos.val, w.line.fwhm.val = m.line.pos.val, m.line.fwhm.val
            out.append(_wstat(S, x, y, rows[k], ratio, w) if ratio > 0 else None)
        except Exception:
            out.append(None)
    return out
