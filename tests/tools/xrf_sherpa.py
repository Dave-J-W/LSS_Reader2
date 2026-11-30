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
  blank is the background data set (Sherpa's ``DataPHA`` with ``set_background``), the line alone the source
  model, so W needs ``bkg=template`` (``bkg=poly`` with ``wstat`` is refused: ``ValueError``). W's background
  must be counts, so it is given **the blank's raw counts** (``xrf_template_source.template_parts``: integer
  Poisson counts, or a binomial thinning of a measured blank), never the resampled template: on the synthetic
  bench the blank is on the data's channels already; on the real blanks the partner's channels are mapped to the
  data's by nearest energy (``raw_on``), whole channels only, no interpolation. That is an approximation where
  the two calibrations differ: over the box (± 2 FWHM: 54-161 channels on the real blanks' lines, 57-139 on each
  blank's first line) the partners are offset by under a channel, but E6.1-a's and E6.1-b's channel widths
  differ by 1.7 %, so about one channel in 60 is repeated or skipped there. A blank channel holds the counts of
  the blank's channel width, not the data's, so the ratio carries the data's channel width over the blank's
  (``channel_width_ratio``; 1 on the synthetic bench): without it the background in the box was off by that
  ratio (raw_on's box sum over the resampled template's, on the first line: E6.1-a 1.017, E6.1-b 0.981, E6.1-c
  1.006, E6.1-d 0.992; up to 1.9 % over every blank, line and level); with it, within 1.0 % on every one, the
  rest being the repeated or skipped channels (measured 2026-11-30). The scale goes into the
  exposure ratio (the blank's exposure is the data's over the ratio).
  **The ratio** is the one the design states (``xrf_template_source.stated_ratio``: 1 on both benches, since the
  blank has the data's exposure), times that width ratio. The ratio is of exposures, not of scatter: where the
  blank's sample scatters more or less per second than the data's, W is biased by it (the 10 keV pair of real
  blanks: E10-f's box holds 1.87 x E10-k's counts at the same live time; the other pairs 0.81-1.18 x). Only
  where none is stated (a real blank whose data's thinning is not given) is it the scale of the blank found by
  the Cash fit with the template (``bkg=template``: of the series' sum with ``series=1``, of the spectrum itself
  with ``series=0``; times the width ratio too), and then held fixed: ``conf``'s error leaves out that ratio's
  own uncertainty.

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


def raw_on(t_energy, raw, energy):
    """The blank's raw counts on the data's channels, whole channels only: each data channel takes the blank's
    channel nearest in energy (unchanged where the grids are the same); a data channel beyond the blank's range
    by more than half a channel gets NaN. 1-D, or 2-D by row."""
    te = np.asarray(t_energy, float)
    e = np.asarray(energy, float)
    raw = np.asarray(raw, float)
    if len(te) == len(e) and np.allclose(te, e, rtol=0, atol=1e-9):
        return raw.copy()
    pos = np.interp(e, te, np.arange(len(te), dtype=float))
    j = np.clip(np.rint(pos), 0, len(te) - 1).astype(int)
    half = 0.5 * float(np.median(np.abs(np.diff(te))))
    out = raw[..., j].astype(float)
    out[..., (e < te[0] - half) | (e > te[-1] + half)] = np.nan
    return out


def _blank_counts(cond, energy, n):
    """(the blank's raw counts on the data's channels, one row per spectrum; the stated exposure ratio or None;
    the scale ``template_for`` applied) or None."""
    import xrf_template_source as ts
    got = ts.template_parts(cond, None)
    if got is None:
        return None
    t = raw_on(got[0], got[1], energy)
    rows = [t] * n if t.ndim == 1 else list(t)
    if len(rows) != n:
        return None
    stated = ts.stated_ratio(cond, None)
    width = channel_width_ratio(got[0], energy)
    return rows, (None if stated is None else stated * width), float(got[2]) * width


def channel_width_ratio(t_energy, energy):
    """The data's channel width over the blank's: each grid's mean step, its span over its channels (1 where the
    grids are the same). The mean, not the median: the blanks' energy columns are rounded to 0.1 eV, so their
    steps are quantised (E10-k's and E10-f's median steps are equal, their widths differ by 0.17 %). A blank
    channel mapped whole onto a data channel (``raw_on``) holds the blank's counts over the blank's width, so
    W's ratio carries this factor for the background to be the data's per channel."""
    te = np.asarray(t_energy, float)
    e = np.asarray(energy, float)
    if len(te) == len(e) and np.allclose(te, e, rtol=0, atol=1e-9):
        return 1.0
    return float(abs(e[-1] - e[0]) / (len(e) - 1) / (abs(te[-1] - te[0]) / (len(te) - 1)))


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


def _wstat(S, x, y, B, ratio, mdl):
    """W: the line alone as the source, the blank's raw counts ``B`` the background, its exposure 1 / ratio of the
    data's (the data's expected scatter is ``ratio`` x the blank's counts)."""
    B = np.asarray(B, float)
    if not np.all(np.isfinite(B)):
        return None
    src = S['DataPHA']('y', x, np.asarray(y, float), exposure=1.0, backscal=1.0)
    src.set_background(S['DataPHA']('blank', x, B, exposure=1.0 / ratio, backscal=1.0))
    mdl.start(np.asarray(y, float) - ratio * B)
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
    if stat == 'wstat':
        got = _blank_counts(cond, e, n)
        if got is None:
            return [None] * n
        raws, stated, scale = got
        raws = [np.asarray(r, float)[box] for r in raws]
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
        ratio = None
        if stat == 'wstat':      # the stated ratio; else the blank's fitted scale (on template_for's scale)
            ratio = stated if stated is not None else mdl.back.ampl.val * scale
        line = _Model(S, ch0, fw_ch, None if stat == 'wstat' else bkg)
        line.line.pos.val, line.line.fwhm.val = pos, width
        line.hold_shape(True)
        for k, y in enumerate(ys):
            try:
                if stat == 'wstat':
                    out.append(_wstat(S, x, y, raws[k], ratio, line) if ratio and ratio > 0 else None)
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
            r = _cash(S, x, y, m, rows[k], error=False)     # the starting centre and width, and the ratio
            if r is None:                                    # where none is stated
                out.append(None)
                continue
            ratio = stated if stated is not None else m.back.ampl.val * scale
            w = _Model(S, ch0, fw_ch, None)
            w.line.pos.val, w.line.fwhm.val = m.line.pos.val, m.line.fwhm.val
            out.append(_wstat(S, x, y, raws[k], ratio, w) if ratio > 0 else None)
        except Exception:
            out.append(None)
    return out
