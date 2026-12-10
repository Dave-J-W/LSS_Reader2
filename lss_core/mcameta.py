"""The series the MCA tab's "Element checks" pages draw (#570, the owner's meta tabs), from a per-element result
(``mcaelements_store.ElementsData``). GUI-free; no fit is made here: every number is one the fits already gave.

``element_checks(d, rows)`` returns, per point (the result's points, in order):

- ``x``: the three x axes, ``frame``, ``q`` (Qz) and ``energy``;
- ``offset_ev``: per element, its fitted centre minus the sum's free centre (fitbench's ``centre_offset``), in eV;
- ``fwhm_ev``, ``chi2``: per element, its fitted FWHM (eV) and reduced chi2;
- ``sum_fwhm_ev``, ``sum_chi2``: the same two of fitbench's free fit of the sum;
- ``marked``: per element, True where fitbench's words for the point say a parameter sat at its bound or was pulled
  (words that begin 'at its bound' or 'pulled', e.g. 'at its bound: fwhm');
- ``words``: per element, fitbench's words per point (empty lists after a reopen: the workbook does not keep them);
- ``loss_elements``: (combined I - the sum's free I) / the sum's free dI: what fitting the elements one by one changes,
  in the sum's errors;
- ``loss_sum``: (the sum's free I - Fit lines' I) / Fit lines' dI, with Fit lines' I and dI the columns 3 and 4 of
  ``rows`` (the window's ``mcaIntData``); NaN when ``rows`` is None or not of the result's points;
- ``summing_cost``: fitbench's summing cost (one array, the same for every element);
- ``missing``: True when the kept centre, FWHM and chi2 are NaN everywhere (a result saved before they were kept):
  the pages then ask for Fit lines again.

A division by zero or by NaN gives NaN, silently.

The "Alternative fits" pages draw fitbench's candidate shapes (``lss_core.fitcore.shapes.fit_candidates_series``,
run by the worker job ``lss_core.procjob.fit_alternatives_job``): ``alternatives_available()`` says whether the shapes
are there yet (they come by gidder's sync from xrf-fitbench; until then ``WAITS`` is what the GUI says), and
``build_alternatives`` turns the job's ``CandidateSeries`` into an ``AlternativesData``, whose helpers are the
pages' series. No stand-in numbers are made here: without fitbench's result there is nothing to draw.
"""
import dataclasses
import importlib

import numpy as np

from .mcaelements_store import _arr

MARK_WORDS = ('at its bound', 'pulled')   #: the beginnings of fitbench's words that mark a point


def _get(g, key, P):
    """``g[key]`` as a (P,) array (``mcaelements_store._arr``): NaN when absent or of another length."""
    return _arr(g.get(key) if g is not None else None, P)


def _total(d, name, P):
    """``d.<name>`` as a (P,) array, as ``_get``."""
    return _arr(getattr(d, name, None), P)


def _words(g, P):
    w = (g or {}).get('words') or []
    out = [list(x) if x is not None else [] for x in list(w)[:P]]
    return out + [[] for _ in range(P - len(out))]


def is_marked(words):
    """True when any of one point's ``words`` begins with a word of ``MARK_WORDS``."""
    return any(str(w).startswith(MARK_WORDS) for w in words or ())


def element_checks(d, rows=None):
    """The Element checks series of ``d`` (module docs); ``rows``: Fit lines' rows (``mcaIntData``) or None."""
    P = len(d.frame)
    out = dict(x=dict(frame=np.asarray(d.frame, float), q=np.asarray(d.q, float),
                      energy=np.asarray(d.energy, float)),
               offset_ev={}, fwhm_ev={}, chi2={}, marked={}, words={})
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        cost = np.full(P, np.nan)
        kept_any = False
        for e in d.elements:
            g = d.each.get(e) or {}
            out['offset_ev'][e] = _get(g, 'centre_offset', P) * 1000.0
            out['fwhm_ev'][e] = _get(g, 'fwhm', P) * 1000.0
            out['chi2'][e] = _get(g, 'chi2_dof', P)
            words = _words(g, P)
            out['words'][e] = words
            out['marked'][e] = np.array([is_marked(w) for w in words], bool)
            kept_any = kept_any or any(np.isfinite(_get(g, k, P)).any() for k in ('centre', 'fwhm', 'chi2_dof'))
            c = _get(g, 'summing_cost', P)
            if not np.isfinite(cost).any() and np.isfinite(c).any():
                cost = c
        out['summing_cost'] = cost
        tc, tf, tx = (_total(d, n, P) for n in ('total_centre', 'total_fwhm', 'total_chi2'))
        kept_any = kept_any or any(np.isfinite(a).any() for a in (tc, tf, tx))
        out['sum_fwhm_ev'] = tf * 1000.0
        out['sum_chi2'] = tx
        tI, tdI = _total(d, 'total_I', P), _total(d, 'total_dI', P)
        out['loss_elements'] = (np.asarray(d.combined_I, float) - tI) / tdI
        loss_sum = np.full(P, np.nan)
        if rows is not None:
            r = np.asarray(rows, float)
            if r.ndim == 2 and len(r) == P and r.shape[1] > 4:
                loss_sum = (tI - r[:, 3]) / r[:, 4]
        out['loss_sum'] = loss_sum
    for k in ('loss_elements', 'loss_sum'):
        a = out[k]
        a[~np.isfinite(a)] = np.nan             # +-inf of a zero error: NaN, as the module says
    out['missing'] = not kept_any
    return out


# ---- the Alternative fits (fitbench's candidate shapes) -------------------------------------------------------------

SHAPES_MODULE = 'lss_core.fitcore.shapes'
WAITS = "waits for fitbench's fit_candidates_series (xrf-fitbench, gidder's sync)"


RATE_PARAMS = ('tail_share', 'tail_length', 'step_over_peak', 'broad_share')   # page 5, against the summed rate;
# voigt_gamma is held (not fitted), so it is not plotted against rate

import_error = None       #: why the last import of the shapes module failed with an error other than ImportError,
#:                            or None (the last attempt succeeded, or failed with a plain ImportError: not synced yet)


def shapes_module():
    """fitbench's ``lss_core.fitcore.shapes`` with its ``fit_candidates_series``, or None while it is not there
    (imported only when asked: never at this module's import). A module that raises anything else at import is
    taken as not there too, so that the window stays up and says ``WAITS``; its error is kept in ``import_error``,
    which always says what the last attempt gave (None after a success or a plain ImportError)."""
    global import_error
    try:
        m = importlib.import_module(SHAPES_MODULE)
    except ImportError:
        import_error = None
        return None
    except Exception as e:                       # a broken sync: off, and say why
        import_error = '%s: %s' % (type(e).__name__, e)
        return None
    import_error = None
    return m if callable(getattr(m, 'fit_candidates_series', None)) else None


def alternatives_available():
    """True when ``lss_core.fitcore.shapes`` imports and has ``fit_candidates_series``; else the Alternative fits
    are off, and say ``WAITS``."""
    return shapes_module() is not None


def _nan_series(P):
    return np.full(P, np.nan)


@dataclasses.dataclass
class AlternativesData:
    """What the Alternative fits pages draw: fitbench's ``CandidateSeries`` (``fit_candidates_series``) of the points
    Fit lines fitted, kept with what the pages compare it to. Made by ``build_alternatives``; nothing in it is a fit
    made here, and no stand-in numbers are made: a point the job did not reach (it stopped before it) is None, and
    its series values NaN. A shape that failed at a point is not None: fitbench gives its best try with
    ``converged`` False and why in ``words[0]`` (gidder, 2026-12-10: a fit never refuses); its values are kept and
    the pages draw them pale (``unconverged``).

    - ``kinds``, ``names``: the shapes, fitbench's keys and their display names (same order);
    - ``frame`` (P,), ``x``: the points and their x axes (a dict like ``element_checks``' ``'x'``);
    - ``points``: per point, a dict kind -> ShapeFit, or None for a kind not fitted at that point;
    - ``sum``: kind -> ShapeFit of the sum of the points;
    - ``fitlines_I`` (P,): Fit lines' I of each point; ``rates`` (P,): the summed rate per point (Mcps), or None;
    - ``norm`` (P,): each point's factor from raw counts to the normalised spectrum Fit lines fitted (1.0 when Fit
      lines fitted raw counts); ``step``: the channel width of the energy axis (keV);
    - ``seconds``: fitbench's time; ``key``: what the result is of (set by the window); ``stopped``: Stop was
      pressed and the job's result came back (the window says); ``partial``: True only when the job was stopped and
      some point has no fit; ``unfitted``: the points where some shape has no fit, whatever the reason (without a
      stop: fitbench gave none there, "no fit at k points"); ``unconverged``: the points where some shape's fit
      did not converge (``converged`` False);
    - ``rate_curve``: fitbench's ``CandidateSeries.rate_curve``, kind -> key -> (rates, values), the curve against
      the summed rate its series fit uses (1-D arrays on a grid); {} when fitbench gives none (fewer than 5 points
      free): the pages then draw the points only.
    """
    kinds: tuple
    names: tuple
    frame: np.ndarray
    x: dict
    points: list
    sum: dict
    fitlines_I: np.ndarray
    rates: object
    norm: np.ndarray
    step: float
    seconds: float = float('nan')
    key: object = None
    partial: bool = False
    stopped: bool = False
    unfitted: int = 0
    unconverged: int = 0
    rate_curve: dict = dataclasses.field(default_factory=dict)

    def curve(self, kind, key):
        """(rates, values) of fitbench's rate curve of ``kind``'s ``key``, finite pairs only and in rate order, or None
        where it has none (or one that is not two 1-D arrays of one length with two finite pairs)."""
        c = (self.rate_curve.get(kind) or {}).get(key) if isinstance(self.rate_curve, dict) else None
        if c is None:
            return None
        try:
            r, v = (np.asarray(a, float).reshape(-1) for a in c)
        except (TypeError, ValueError):
            return None
        if len(r) != len(v):
            return None
        ok = np.isfinite(r) & np.isfinite(v)
        if ok.sum() < 2:
            return None
        order = np.argsort(r[ok])
        return r[ok][order], v[ok][order]

    @property
    def P(self):
        return len(self.frame)

    def fit(self, i, kind):
        """Point ``i``'s ShapeFit of ``kind``, or None."""
        pt = self.points[i] if 0 <= i < len(self.points) else None
        return None if pt is None else pt.get(kind)

    def converged(self, i, kind):
        """False where point ``i``'s fit of ``kind`` is fitbench's best try that did not converge (``converged``
        False); True for a converged fit, and for a fit without the field (one made before fitbench had it); None
        where there is no fit."""
        f = self.fit(i, kind)
        return None if f is None else _converged(f)

    def unconverged_mask(self, kind):
        """True per point where the fit of ``kind`` did not converge (P,) bool; False where there is no fit."""
        return np.array([self.converged(i, kind) is False for i in range(self.P)], bool)

    def why_unconverged(self, i, kind):
        """fitbench's reason point ``i``'s fit of ``kind`` did not converge (its first words), '' when it did."""
        if self.converged(i, kind) is not False:
            return ''
        w = getattr(self.fit(i, kind), 'words', None)
        w = list(w) if w is not None else []
        return str(w[0]) if w else 'no converged fit'

    def _attr(self, kind, name):
        """``name`` of each point's ShapeFit of ``kind`` (P,), NaN where there is none."""
        out = _nan_series(self.P)
        for i in range(self.P):
            f = self.fit(i, kind)
            if f is not None:
                v = getattr(f, name, None)
                try:
                    out[i] = float(v) if v is not None else np.nan
                except (TypeError, ValueError):
                    pass
        return out

    def param(self, kind, key):
        """``params[key]`` of each point's fit of ``kind`` (P,). fitbench's ``ShapeFit.params`` is one flat dict of
        floats (lengths in keV); a key is absent when the shape has no such part, and is then NaN here, as is a value
        that is not a number. The keys: tail_share, tail_length; step_height, step_over_peak; broad_share,
        broad_width_ratio; high_tail_share, high_tail_length; voigt_gamma (held, not fitted)."""
        out = _nan_series(self.P)
        for i in range(self.P):
            f = self.fit(i, kind)
            params = getattr(f, 'params', None) if f is not None else None
            if params and key in params and params[key] is not None:
                try:
                    out[i] = float(params[key])
                except (TypeError, ValueError):
                    pass
        return out

    def param_at_bound(self, kind, key):
        """True per point where the fit of ``kind`` has ``key`` at its bound (``at_bound`` lists the same key names
        as ``params``); False where there is no fit (P,) bool."""
        out = np.zeros(self.P, bool)
        for i in range(self.P):
            f = self.fit(i, kind)
            b = getattr(f, 'at_bound', None) if f is not None else None
            out[i] = b is not None and key in list(b)
        return out

    def area(self, kind):
        """The shape's area on raw counts (fitbench's ``area``) per point."""
        return self._attr(kind, 'area')

    def area_pct(self, kind):
        """The shape's area against Fit lines' I, in %: ``100 * (area / step * norm) / fitlines_I - 100``. fitbench's
        ``area`` is the shape's integral over keV on the raw summed counts (counts × keV, as fitbench reports); over
        the channel width ``step`` it is counts, and times ``norm`` it is in the normalised units of the spectrum Fit
        lines fitted, so it is compared to Fit lines' I of the same point. NaN where either is missing."""
        with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
            a = self.area(kind) / float(self.step) * np.asarray(self.norm, float)
            out = 100.0 * a / np.asarray(self.fitlines_I, float) - 100.0
        out[~np.isfinite(out)] = np.nan
        return out

    def area_median_pct(self, kind):
        """The shape's area over its own median along the scan, in %: ``100 * (a / median(a) - 1)`` (the median of the
        finite areas)."""
        a = self.area(kind)
        ok = np.isfinite(a)
        if not ok.any():
            return _nan_series(self.P)
        with np.errstate(divide='ignore', invalid='ignore'):
            out = 100.0 * (a / np.median(a[ok]) - 1.0)
        out[~np.isfinite(out)] = np.nan
        return out

    def chi2_dof(self, kind):
        """chi2 / dof per point."""
        with np.errstate(divide='ignore', invalid='ignore'):
            out = self._attr(kind, 'chi2') / self._attr(kind, 'dof')
        out[~np.isfinite(out)] = np.nan
        return out

    def r1(self, kind):
        """The lag-1 autocorrelation of the residuals per point (fitbench's ``r1``)."""
        return self._attr(kind, 'r1')

    def tail_share(self, kind):
        """The tail's share per point: ``param(kind, 'tail_share')``; NaN for a shape without a tail."""
        return self.param(kind, 'tail_share')

    def tail_length_kev(self, kind):
        """The tail's length (keV) per point: ``param(kind, 'tail_length')``; NaN for a shape without a tail."""
        return self.param(kind, 'tail_length')

    def top_counts(self, i, kind=None):
        """The top of point ``i``'s model (counts): of ``kind``, or with ``kind`` None the highest of its shapes'
        tops; NaN where there is no fit."""
        kinds = self.kinds if kind is None else (kind,)
        tops = []
        for k in kinds:
            f = self.fit(i, k)
            m = getattr(f, 'model', None) if f is not None else None
            if m is not None:
                m = np.asarray(m, float)
                if m.size and np.isfinite(m).any():
                    tops.append(float(np.nanmax(m)))
        return max(tops) if tops else float('nan')

    def tops(self, kind=None):
        """``top_counts`` of every point (P,)."""
        return np.array([self.top_counts(i, kind) for i in range(self.P)], float)

    def err_pct(self, kind):
        """The area's stated error, in % of the area: ``100 * area_err / |area|`` (positive also for a shape whose area
        went negative); NaN where fitbench could not state it (``area_err`` NaN)."""
        with np.errstate(divide='ignore', invalid='ignore'):
            out = 100.0 * self._attr(kind, 'area_err') / np.abs(self.area(kind))
        out[~np.isfinite(out)] = np.nan
        return out

    def missing_err(self, kind):
        """How many points have a finite area but no stated error (``area_err`` NaN)."""
        a, e = self.area(kind), self._attr(kind, 'area_err')
        return int(np.sum(np.isfinite(a) & ~np.isfinite(e)))

    def at_bound_share(self, kind):
        """The share of the points with a finite area whose fit has a parameter at its bound (a non-empty
        ``at_bound``); NaN when no point has a finite area."""
        a = self.area(kind)
        n = hit = 0
        for i in range(self.P):
            if not np.isfinite(a[i]):
                continue
            n += 1
            b = getattr(self.fit(i, kind), 'at_bound', None)
            hit += b is not None and len(b) > 0          # a list or an array alike
        return hit / n if n else float('nan')


def _converged(f):
    """fitbench's ``converged`` of a ShapeFit as a bool; True when the fit has no such field."""
    c = getattr(f, 'converged', True)
    return True if c is None else bool(c)


def _per_point(v, P, fill):
    if v is None:
        return np.full(P, fill, float)
    a = np.asarray(v, float).reshape(-1)
    if a.size == 1:
        return np.full(P, float(a[0]))
    if len(a) != P:
        raise ValueError('%d values for %d points' % (len(a), P))
    return a.copy()


def build_alternatives(cs, frame, x, fitlines_I, rates=None, norm=None, step=1.0, stopped=False):
    """An ``AlternativesData`` from fitbench's ``CandidateSeries`` ``cs`` of the P points ``frame``, with their x axes
    ``x`` (a dict), Fit lines' I per point, the summed rate per point (Mcps, or None), ``norm`` (per point, or one
    number; None: 1.0) and ``step`` (keV). ``stopped``: Stop was pressed (the window knows; the result cannot say),
    and only then are missing points ``partial``. Points ``cs`` does not have (the job stopped before them) are None;
    more points than ``frame``, or ``names`` not one per kind, raise ValueError (the window passed other spectra).
    No fit is made and no stand-in number: everything is ``cs``'s."""
    frame = np.asarray(frame, float).reshape(-1)
    P = len(frame)
    pts = list(getattr(cs, 'points', None) or [])
    if len(pts) > P:
        raise ValueError('%d fitted points for %d frames' % (len(pts), P))
    pts = [dict(p) if p is not None else None for p in pts] + [None] * (P - len(pts))
    kinds = tuple(getattr(cs, 'kinds', ()) or ())
    names = tuple(getattr(cs, 'names', ()) or kinds)
    if len(names) != len(kinds):
        raise ValueError('%d names for %d shapes' % (len(names), len(kinds)))
    unfitted = sum(1 for p in pts if p is None or any(p.get(k) is None for k in kinds))
    unconverged = sum(1 for p in pts if p is not None and any(p.get(k) is not None and not _converged(p[k])
                                                               for k in kinds))
    seconds = getattr(cs, 'seconds', None)
    curves = getattr(cs, 'rate_curve', None) or {}
    curves = {k: dict(v) for k, v in dict(curves).items() if isinstance(v, dict)} if isinstance(curves, dict) else {}
    return AlternativesData(
        rate_curve=curves,
        kinds=kinds, names=names, frame=frame, x=dict(x or {}), points=pts, sum=dict(getattr(cs, 'sum', None) or {}),
        fitlines_I=_per_point(fitlines_I, P, np.nan), rates=None if rates is None else _per_point(rates, P, np.nan),
        norm=_per_point(norm, P, 1.0), step=float(step), seconds=float('nan') if seconds is None else float(seconds),
        partial=bool(stopped) and unfitted > 0, stopped=bool(stopped), unfitted=int(unfitted),
        unconverged=int(unconverged))
