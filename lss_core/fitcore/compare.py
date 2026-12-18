"""Presets compared on one scan (LSS_Reader2 #636, the task that puts the MCA fit's options into presets, §4: the
compare view that replaces the Alternative fits tab). ``presets.compare`` is this module's ``compare``.

The owner, 2026-12-13: "Then we want to be able to compare fit models/presets on the scan, and view all the
diagnostic plots as well."

``compare`` fits the scan once per preset with the per-element fit (``elements.fit_elements``, the preset's options
from ``presets.to_options``) and gathers what the view's pages D1 to D9 draw:

- ``Comparison.rows``: one ``Row`` per preset, in the order given: the elements' areas added and their error per
  point (``ElementsFit.combined``), the elements' Pearson chi2 added over their dof added, the sum's centre and FWHM
  per point with their errors, each element's arrays, the words, the time, and whether it failed;
- ``Comparison.points[name]``: for each preset that gave a fit (a failed or stopped preset has no key), 'total' (the
  sum's fit) and 'elements' (one per element), each a dict of per-point arrays from ``point_stats``: chi2 (Pearson),
  deviance, dof, the number of fitted parameters, the residuals' lag-1 correlation and runs z, the area, the centre
  and FWHM with their errors, the shape's parameters, the polynomial background at the line's centre, the held
  scatter's sizes and shift, the parameters at a bound, the words;
- ``Comparison.curves(name, point, element=None)``: the data, the model and each of its components at one point
  (D1), and ``Comparison.curve(row, point, element=None)``, the short form ``(x, model, background)``;
- ``Comparison.delta(name)``: per point, the Pearson chi2 against the reference preset's and the difference in fitted
  parameters (D4), NaN where the two were fitted to different channels;
- ``Comparison.pairs``: one ``Pair`` per pair of presets ``presets.nested`` calls nested, with the F statistic and its
  p value per point (D4's line goes on these only);
- ``Comparison.recommended``, ``Comparison.reason``, ``Comparison.qaic`` (per preset ranked), ``Comparison.unranked``
  (per preset left out of the ranking, why): the preset the numbers favour, and why (below);
- ``Comparison.timing``, ``Comparison.results`` (each preset's ``ElementsFit``), ``Comparison.reference``,
  ``Comparison.stopped``, ``Comparison.words``; ``Comparison.scatter_source(name, element=None)``: where the held
  scatter's shape came from, and the shape (D7).

**Only the per-element fit is run.** Fit lines' fit of the window's sum (``fluorescence.fit_line_series``) is not.
A preset's sum section reaches the per-element fit through the series fit it is started from (its window, the pulls'
centre and FWHM, the starts): its shape, terms, half-width, fixed FWHM, peak search (n_peaks, max_peaks,
min_prominence) and fix_centres; its escape sets the per-element strip. Its width and noise reach only Fit lines' sum
fit, so two presets that differ only there compare equal here (the words say so). Without ``elements`` the sum's
series is fitted as one element, so that a one-channel detector's scan can be compared too.

**The scatter's shape is fitted once** for all the presets that hold it with the same sum section: the first such
preset fits it, and the rest are given it (``ElementsOptions.scatter_shapes``). Otherwise each would fit the shapes
again: about 10 to 17 s of the scatter's half minute on two real scans; the sizing, about 16 s, is each preset's own.
From reading the code, the shape depends only on the spectra, the window, the series' centre, the escape strip, the
beams, the edge and the dead-time factors, all fixed by the sum section and the scan; not on the line's model, its
background's terms or the rate blur (the blur is applied at each point's sizing). A test holds a given shape's numbers
equal to the preset fitted alone with the shape fit faked: it checks the sharing, not the shape's inputs, whose
independence rests on the code. ``scatter_source`` names the preset that fitted the shape.

**Stop** (``progress``'s Cancel) between presets or within one: the presets finished are kept, the one running and
those after it are listed as stopped rows (0 s for those not started), and ``Comparison.stopped`` is True. A preset
that raises anywhere in its fit or its statistics is kept as a failed row (``Row.failed``, the reason) and the rest
still run: a compare never refuses.

**The tests between presets** (D4). Each fit is Poisson maximum likelihood with a soft pull on the centre and FWHM,
on the counts value / k (k the count scale, ``ElementsFit.scale``); ``chi2_dof`` is the Pearson chi2 over the degrees
of freedom (the window's channels less the fitted parameters, at least 1; the pull's two residuals are left out).
For a pair where ``presets.nested(a, b)`` (``a``'s model is ``b``'s with some of ``b``'s fitted parameters at 0), per
point::

    F = ((D_a - D_b) / dk) / (X2_b / dof_b),    dk = dof_a - dof_b,    p = P(F(dk, dof_b) > F)

with D the deviance (the likelihood ratio's, on the counts as the fits take them) and X2 the Pearson chi2, each added
over the elements present: the quasi-likelihood F test (McCullagh and Nelder). The fits minimise the deviance plus
the pull's two terms, so the drop can come out a little below 0; F is then 0. Dividing by X2_b / dof_b allows for
scatter beyond Poisson, in proportion to the counts, that both models share: real scans' chi2_dof runs 1.2 to 4 by
count rate even for the best shape (``elements``' module docs), and the plain chi-squared reference would call nearly
every term warranted. The F reference is exact only for linear least squares with Gaussian noise. Where ``b``'s
misfit is structure, not noise, it is rough, and a term that takes up part of that structure can still read as
warranted. The held shapes are fitted with each preset's own background and shape, so ``a`` is ``b`` with terms at 0
only nearly (``presets.nested``).

Where ``b`` frees a shape parameter bounded below at 0 that ``a`` leaves out (the step, the tail's share), the plain
reference overstates p: by 2 for one such parameter, by more for several (dk counts them over the elements: a freed
step on seven elements is 7, and at the plain 5 % point the true p is then about 0.007). For those the test errs
toward the simpler model. A freed tail also brings its length, undefined at a tail of 0: then even the direction is
not known (a simulated reference would settle it). Background terms are unbounded, and the plain reference holds for
them. A held component (a held shape, the held scatter) adds no fitted parameter at a point, so ``presets.nested``
never pairs presets that differ there. A per-point test at 5 % crosses at about 5 % of the points by chance, so a
few crossings on D4's line are not evidence.

**The recommendation** ranks the presets fitted to the same counts as the reference (the same window and escape
strip; the others are listed in ``unranked``, since a narrower window has fewer channels and a smaller chi2 for
nothing) over the whole scan, nested or not, after Burnham and Anderson's QAIC (-2 log L / c + 2 K, c the global
model's chi2/dof), as ``D / c + 2 k`` with two stand-ins:

- the deviance D, added over the elements and the points, for -2 log L (they differ by a constant shared by fits of
  the same counts);
- c, the smallest pooled X2 / dof among the presets ranked, at least 1: the global model's where the most general
  preset fits best, but it changes with the set compared, so adding a preset can reorder the others. B&A's +1
  parameter for c is left out (the same for every preset). B&A read a c much above 4 as a structural misfit, not
  overdispersion.

k counts the elements' fitted parameters added over the points; each held shape's parameters once per element (they
are fitted on each element's own sum: ``fit_elements``' module docs); under the backgrounds 'scale' and 'held', the
sum's background terms they follow once per point (fitted at each point on the elements' counts added), and under
'held' each element's side-band share at each point. Not counted: the held scatter (its sizes and shift, 3 per element
and point, are fitted from max(E0 - 0.5, line + 0.45 keV) up, outside the line's window unless it reaches there; its
shape, 12 per element, on the below-edge points' sum over E0 - 2.4 to E0 + 0.6 keV, which takes in those points'
window channels, scored again, or with no point below the edge from 0.45 keV above the line); nor the pulls and the
FWHM bounds, so between presets that differ only there the QAIC leans toward the loosest. The preset of the lowest
QAIC is recommended, unless a preset with fewer parameters is within ``RECOMMEND_MARGIN`` (2) of it: then the one
with the fewest such parameters. The reason says which, by how much, and which presets were not ranked. It is the
numbers' advice for the view's summary (D9), not a rule the reader applies.
"""
import copy
import math
import time
from collections import namedtuple
from dataclasses import dataclass, field

import numpy as np

from . import elements as E
from . import presets as P
from ._deps import Cancelled, ensure
from .fluorescence import escape_mode, strip_escape

RECOMMEND_MARGIN = 2.0       # QAIC: a preset with fewer parameters within this of the lowest is recommended instead
LINE_P = 0.05                # D4's line: the 95 % point of the reference distribution

Pair = namedtuple('Pair', 'a b extra F p median_p')
Pair.__doc__ = """A nested pair (``presets.nested(a, b)``): ``a`` and ``b`` the presets' names, ``extra`` the fitted
parameters ``b`` adds per point (array, elements added), ``F`` and ``p`` per point (NaN where either fit is missing
or ``extra`` is not above 0; F is 0 where ``b``'s deviance is not below ``a``'s), ``median_p`` over the points."""

_STATS = ('chi2', 'deviance', 'dof', 'n_params', 'chi2_dof', 'n', 'r1', 'runs_z', 'area', 'area_err', 'centre',
          'centre_err', 'fwhm', 'fwhm_err', 'tail', 'tail_kev', 'step', 'eta', 'bg_at_centre', 'elastic', 'compton',
          'shift_kev', 'fitdev')


@dataclass
class Row:
    """One preset's results on the scan; arrays are per point (NaN where there is no number). ``areas``,
    ``errors``: the elements' areas added and the combined error (``ElementsFit.combined``); ``chi2_dof``: the
    elements' Pearson chi2 added over their dof added; ``centres``, ``centre_errs``, ``fwhms``, ``fwhm_errs``: the
    sum's fit's (``ElementsFit.total``); ``elements``: per element a dict of the same arrays (areas, errors, chi2_dof,
    centres, centre_errs, fwhms, fwhm_errs) and its dof, or [] for a failed or stopped preset; ``failed``: '' or why
    there is no fit ('stopped' where Stop came while it ran or before it started); ``fit``: the ``ElementsFit`` or
    None."""
    name: str
    preset: dict
    words: list
    failed: str
    seconds: float
    areas: np.ndarray
    errors: np.ndarray
    chi2_dof: np.ndarray
    centres: np.ndarray
    centre_errs: np.ndarray
    fwhms: np.ndarray
    fwhm_errs: np.ndarray
    elements: list = field(default_factory=list)
    fit: object = None


def _nan(n):
    return np.full(n, np.nan)


def runs_z(r):
    """The Wald-Wolfowitz runs test's z on the signs of ``r`` (zeros and NaN dropped): about 0 +- 1 for noise, below
    for runs too long (a misfit's shape). NaN with fewer than two of either sign."""
    s = np.sign(np.asarray(r, float))
    s = s[np.isfinite(s) & (s != 0)]
    npos, nneg = int(np.sum(s > 0)), int(np.sum(s < 0))
    n = npos + nneg
    if npos < 2 or nneg < 2:
        return math.nan
    runs = 1 + int(np.sum(s[1:] != s[:-1]))
    mu = 2.0 * npos * nneg / n + 1
    var = 2.0 * npos * nneg * (2.0 * npos * nneg - n) / (n * n * (n - 1))
    return (runs - mu) / math.sqrt(var) if var > 0 else math.nan


def lag1(r):
    """The residuals' lag-1 correlation, sum r_i r_i+1 / sum r_i^2 (NaN dropped): about 0 +- 1/sqrt(n) for noise. NaN
    under 3."""
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) < 3:
        return math.nan
    d = float(np.sum(r * r))
    return float(np.sum(r[1:] * r[:-1]) / d) if d > 0 else math.nan


def _strip_of(fit):
    """How a fit's spectra were prepared: 0.0 where the escape was not stripped (left, or fitted on the series' sum
    and free at each point, #739 step 5), else the factor on Reed's fraction it was stripped at
    (``ElementsOptions.escape_scale``, #548; 1.0 before)."""
    esc = (getattr(fit, 'series', None) or {}).get('escape')
    if escape_mode(fit.options.strip_escapes) == 'none' or (esc is not None and esc.get('used')):
        return 0.0
    return float(getattr(fit.options, 'escape_scale', 1.0))


def _window_data(d, window, strip):
    """(x, y, sigma) of spectrum ``d`` in ``window``, prepared as ``fit_elements`` prepared it (the escape stripped
    where it stripped, at its scale: ``strip`` is ``_strip_of``'s number, 0 for none)."""
    if d is None:
        return None
    a = strip_escape(np.asarray(d, float), float(strip)) if strip else np.asarray(d, float)
    m = (a[:, 0] >= window[0]) & (a[:, 0] <= window[1])
    return a[m, 0], a[m, 1], a[m, 2]


def pearson_residuals(y, model, k):
    """The fit's own Pearson residuals (y - model) / sqrt(k model) on every channel of its window (k its count
    scale; NaN where the model is not above 0). Squared and added they give the fit's chi2_dof x dof."""
    y, mu = np.asarray(y, float), np.asarray(model, float)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(mu > 0, (y - mu) / np.sqrt(k * np.where(mu > 0, mu, 1.0)), np.nan)


def deviance(y, model, k):
    """The Poisson deviance 2 sum(n ln(n / u) - (n - u)) on the counts as the fit takes them, n = y / k and
    u = model / k (n ln n taken as 0 where n is not above 0; channels whose model is not above 0 left out)."""
    n, u = np.asarray(y, float) / k, np.asarray(model, float) / k
    ok = u > 0
    n, u = n[ok], u[ok]
    with np.errstate(invalid='ignore', divide='ignore'):
        t = np.where(n > 0, n * np.log(np.where(n > 0, n, 1.0) / u), 0.0)
    return float(2.0 * np.sum(t - (n - u)))


def _bounds_named(words):
    out = []
    for w in words or ():
        if w.startswith('at its bound: '):
            out += [t.strip() for t in w[len('at its bound: '):].split(',')]
    return out


def point_stats(fits, dofs, data, window, strip, words=None, scales=None, fitted=None):
    """Per point, the statistics of a series of fits (``fits``: FitResult or None per point; ``dofs``: their dof;
    ``data``: the spectra fitted, unprepared; ``words``: each point's words, ``ElementsFit.flags`` for an element or
    ``point_flags`` for the sum; ``scales``, ``fitted``: each fit's count scale and fitted parameters,
    ``ElementsFit.scale`` and ``fitted``): a dict of arrays named as ``_STATS``, and 'at_bound' (names per point) and
    'words' (per point). 'chi2' is the Pearson chi2 itself (chi2_dof x dof), 'deviance' the fit's deviance on the
    same channels (``deviance``), 'n_params' the fitted parameters (the window's channels less the dof where they are
    not recorded); 'r1' and 'runs_z' are read from the fit's own Pearson residuals on every channel of its window
    (``pearson_residuals``); 'bg_at_centre' is the polynomial background alone (no held scatter); 'elastic',
    'compton' and 'shift_kev' are the held scatter's (in the fit's count units), NaN where none was held."""
    n = len(fits)
    out = {k: _nan(n) for k in _STATS}
    out['at_bound'] = [[] for _ in range(n)]
    out['words'] = [[] for _ in range(n)]
    for k, (r, dof) in enumerate(zip(fits, dofs)):
        if r is None:
            out['words'][k] = ['absent']
            continue
        p = r.peaks[0]
        out['chi2_dof'][k] = r.chi2_dof
        if dof is not None:
            out['dof'][k] = dof
            out['chi2'][k] = r.chi2_dof * dof
            nf = None if fitted is None else fitted[k]
            out['n_params'][k] = r.points - dof if nf is None else nf
        out['n'][k] = r.points
        for name, v in (('area', p.area), ('area_err', p.area_err), ('centre', p.centre), ('centre_err', p.centre_err),
                        ('fwhm', p.fwhm), ('fwhm_err', p.fwhm_err)):
            out[name][k] = v
        out['bg_at_centre'][k] = float(r.background_at(np.array([p.centre]))[0])
        ls = getattr(r, 'line_shape', None) or {}
        for name in ('tail', 'tail_kev', 'step', 'eta'):
            if name in ls:
                out[name][k] = float(ls[name])
        sc = getattr(r, 'scatter', None) or {}
        for name in ('elastic', 'compton', 'shift_kev', 'fitdev'):
            if sc.get(name) is not None:
                out[name][k] = float(sc[name])
        if words is not None:
            wk = [w for w in (words[k] or []) if w]
        else:
            wk = [w for w in (r.message.split('; ') if r.message else []) if w]
        out['words'][k] = wk
        out['at_bound'][k] = _bounds_named(wk)
        wd = _window_data(data[k], window, strip)
        kk = None if scales is None else scales[k]
        if wd is not None and len(wd[0]) and kk is not None:
            mu = r.model(wd[0])
            res = pearson_residuals(wd[1], mu, kk)
            out['r1'][k] = lag1(res)
            out['runs_z'][k] = runs_z(res)
            out['deviance'][k] = deviance(wd[1], mu, kk)
    return out


def _held_count(opt):
    """The held shape's parameters, fitted once on each element's own sum (``fit_elements``), with the width where it
    is held at that sum's fit (``ElementsOptions.width`` 'sum', #739 step 3; a width held at the detector's or a fixed
    one is fitted nowhere)."""
    pars = E._pars_of(opt.shape, getattr(opt, 'core', 'gaussian'))
    return len(pars) - len(E._free_names(opt)) + (getattr(opt, 'width', 'pulled') == 'sum')


def _background_extra(opt):
    """(per point, per element and point): the parameters the backgrounds 'scale' and 'held' take from elsewhere
    (module docs): the sum's terms they follow, and 'held''s side-band share."""
    powers = E._powers(opt.terms)
    kind = opt.background if powers else 'own'
    if kind == 'own':
        return 0, 0
    return len(powers), (1 if kind == 'held' else 0)


def _counts_key(fit):
    """What a fit's counts are: its window and the escape's strip (``_strip_of``: 0 for none)."""
    lo, hi = fit.window
    return (round(float(lo), 6), round(float(hi), 6), round(_strip_of(fit), 6))


class Comparison:
    """``compare``'s result (module docs)."""

    def __init__(self, rows, points, reference, data, words, stopped, shape_from=None):
        self.rows = rows
        self.points = points
        self.reference = reference
        self._data = data                     # (total, elements, strip) as fitted
        self.words = words
        self.stopped = stopped
        self.shape_from = dict(shape_from or {})   # preset -> the preset whose scatter shapes it was given
        self.timing = {r.name: r.seconds for r in rows}
        self.results = {r.name: r.fit for r in rows}
        self.pairs = self._pairs()
        self.recommended, self.reason, self.qaic, self.unranked = self._recommend()

    def row(self, name):
        for r in self.rows:
            if r.name == name:
                return r
        raise KeyError(name)

    def _n(self):
        return len(self._data[0])

    def _combined(self, name):
        """(Pearson chi2, deviance, dof, fitted parameters) per point, the elements' added (NaN where no element was
        fitted), or None where the preset has no fit."""
        st = self.points.get(name)
        if not st:
            return None
        els = st['elements']
        n = self._n()
        if not els:
            return tuple(_nan(n) for _ in range(4))
        out = []
        for key in ('chi2', 'deviance', 'dof', 'n_params'):
            v = np.nansum(np.asarray([s[key] for s in els], float), axis=0)
            v = np.asarray(v, float).reshape(-1) if np.ndim(v) else np.full(n, float(v))
            out.append(v)
        none = np.all([~np.isfinite(s['chi2']) for s in els], axis=0)
        for v in out:
            v[none] = np.nan
        return tuple(out)

    def _same_counts(self, a, b):
        ra, rb = self.results.get(a), self.results.get(b)
        return ra is not None and rb is not None and _counts_key(ra) == _counts_key(rb)

    def delta(self, name):
        """(Pearson chi2 of ``name`` less the reference's, its fitted parameters less the reference's), per point, the
        elements added (D4). NaN where either has no fit, and everywhere where the two were fitted to different
        channels (another window or escape strip: the chi2 then compares nothing)."""
        n = self._n()
        a, b = self._combined(name), self._combined(self.reference)
        if a is None or b is None or not self._same_counts(name, self.reference):
            return _nan(n), _nan(n)
        return a[0] - b[0], a[3] - b[3]

    def _pairs(self):
        from scipy import stats
        out = []
        ok = [r for r in self.rows if r.fit is not None]
        for a in ok:
            for b in ok:
                if a is b or not P.nested(a.preset, b.preset):
                    continue
                _xa, dva, da, _ka = self._combined(a.name)
                xb, dvb, db, _kb = self._combined(b.name)
                dk = da - db
                with np.errstate(invalid='ignore', divide='ignore'):
                    F = np.where(dk > 0, np.maximum(dva - dvb, 0.0) / dk / (xb / db), np.nan)
                    p = np.where(np.isfinite(F), stats.f.sf(F, np.where(dk > 0, dk, 1), np.where(db > 0, db, 1)),
                                 np.nan)
                med = float(np.nanmedian(p)) if np.any(np.isfinite(p)) else math.nan
                out.append(Pair(a.name, b.name, dk, F, p, med))
        return out

    def _recommend(self):
        ok = [r for r in self.rows if r.fit is not None]
        if not ok:
            return None, 'no preset gave a fit', {}, {}
        ref = self.reference if self.results.get(self.reference) is not None else ok[0].name
        key = _counts_key(self.results[ref])
        unranked = {}
        tot = {}
        for r in ok:
            if _counts_key(r.fit) != key:
                lo, hi, strip = _counts_key(r.fit)
                unranked[r.name] = ('fitted to other channels than %s (window %.4g to %.4g keV, the escape %s), so its '
                                    'chi2 and deviance are not comparable' %
                                    (ref, lo, hi, 'not stripped' if not strip else 'stripped' if strip == 1.0 else
                                     'stripped at %.2f x Reed\'s fraction' % strip))
                continue
            x2, dv, d, kp = self._combined(r.name)
            st = self.points[r.name]['elements']
            fitted_el = np.asarray([np.isfinite(s['chi2']) for s in st], bool) if st else np.zeros((0, self._n()))
            n_el = int(np.sum(fitted_el.any(axis=1))) if len(fitted_el) else 0
            n_pts = int(np.sum(fitted_el.any(axis=0))) if len(fitted_el) else 0
            per_pt, per_el_pt = _background_extra(r.fit.options)
            k = float(np.nansum(kp)) + _held_count(r.fit.options) * n_el + per_pt * n_pts + \
                per_el_pt * int(np.sum(fitted_el))
            tot[r.name] = (float(np.nansum(x2)), float(np.nansum(dv)), float(np.nansum(d)), k)
        c_hat = max(1.0, min(x2 / max(d, 1.0) for x2, _dv, d, _k in tot.values()))
        q = {nm: dv / c_hat + 2 * k for nm, (_x2, dv, _d, k) in tot.items()}
        best = min(q, key=q.get)
        near = [nm for nm in q if q[nm] - q[best] <= RECOMMEND_MARGIN and tot[nm][3] < tot[best][3]]
        if near:
            pick = min(near, key=lambda nm: (tot[nm][3], q[nm]))
            why = ('%s has the lowest QAIC, but %s, with %d fewer fitted parameters, is within %.3g of it '
                   '(%.1f against %.1f; c = %.3g)' % (best, pick, int(round(tot[best][3] - tot[pick][3])), RECOMMEND_MARGIN,
                                        q[pick], q[best], c_hat))
        else:
            pick = best
            rest = sorted(q, key=q.get)
            nxt = rest[1] if len(rest) > 1 else None
            why = ('the lowest QAIC (deviance / c + 2 k over the scan, c = %.3g the smallest chi2/dof)' % c_hat +
                   (', %.1f below %s' % (q[nxt] - q[best], nxt) if nxt else ''))
        if unranked:
            why += '; not ranked: %s (fitted to other channels than %s)' % (', '.join(unranked), ref)
        return pick, why, q, unranked

    def curves(self, name, point, element=None):
        """The one-point plot's arrays (D1) for preset ``name`` at ``point``, the sum's fit (``element`` None) or an
        element's: 'x', 'data', 'sigma' (as fitted: the escape stripped where the fit stripped it), 'model',
        'background' (the polynomial), 'held' (the held scatter, elastic and Compton together; zeros where none),
        'core', 'tail', 'step' (the line's parts; zeros where the shape has none), 'extra' (the family's line groups
        and the series' other peaks, #739 step 4, each of the line's shape; zeros where none), 'escape' (the Si escape's
        term where the fit fitted it, #739 step 5; zeros where none), 'pearson' (the fit's own Pearson
        residuals, (data - model) / sqrt(k model), k its count scale: squared and added they give its chi2_dof x
        dof). None where the preset or the point has no fit; KeyError for a name that is no preset of the compare."""
        r = self.row(name)
        if r.fit is None:
            return None
        total, els, _ = self._data
        strip = _strip_of(r.fit)
        res = r.fit.total[point] if element is None else r.fit.each[element][point]
        src = total[point] if element is None else els[element][point]
        if res is None or src is None:
            return None
        x, y, s = _window_data(src, r.fit.window, strip)
        p = res.peaks[0]
        bg = res.background_at(x)
        held = res.held_at(x) if hasattr(res, 'held_at') else np.zeros_like(x)
        ls = getattr(res, 'line_shape', None) or {'kind': 'gauss'}
        kind = ls.get('kind', 'gauss')
        line = E._line(x, p.height, p.centre, p.fwhm, kind, ls)
        core = E._line(x, p.height, p.centre, p.fwhm, 'gauss', ls)      # the line's core (#739 step 2: its own)
        step = np.zeros_like(x)
        if kind in E._STEPPED:
            t = float(ls.get('tail', 0.0)) if kind in E._TAILED else 0.0
            area = p.height * p.fwhm * E._unit_area(ls) / (1.0 - t)
            from scipy.special import erfc
            step = float(ls['step']) * area * 0.5 * erfc((x - p.centre) / (E._S2 * E._sigma_of(p.fwhm)))
        tail = line - core - step
        model = bg + line + held
        extra = np.zeros_like(x)
        for q in res.peaks[1:]:                         # #739 step 4: the family's groups and the other peaks
            extra = extra + E._line(x, q.height, q.centre, q.fwhm, kind, ls)
        if len(res.peaks) > 1:
            model = model + extra
        esc = res.escape_at(x) if getattr(res, 'escape', None) else np.zeros_like(x)
        if getattr(res, 'escape', None):                # #739 step 5: the escape fitted, a term of the model
            model = model + esc
        sc = r.fit.scale or {}
        kk = (sc.get('total') or [None] * (point + 1))[point] if element is None else \
            (sc.get('each') or [[None] * (point + 1)] * (element + 1))[element][point]
        if kk is None:
            kk = E._scale_k(y, s)
        return dict(x=x, data=y, sigma=s, model=model, background=bg, held=held, core=core, tail=tail, step=step,
                    extra=extra, escape=esc, pearson=pearson_residuals(y, model, kk))

    def curve(self, row, point, element=None):
        """``(x, model, background)`` at ``point`` for ``row`` (a Row or a name), the sum's fit or an element's; None
        where there is no fit."""
        c = self.curves(row.name if isinstance(row, Row) else row, point, element)
        return None if c is None else (c['x'], c['model'], c['background'])

    def scatter_source(self, name, element=None):
        """Where the held scatter's shape came from (words), the shape (``scatter.ScatterShape``) and the preset that
        fitted it ('fitted_by'), for the sum (``element`` None) or an element; None where the preset holds no
        scatter. A preset given the shapes of an earlier one with the same sum section reports that one's words."""
        r = self.row(name)
        if r.fit is None or not r.fit.scatter or not r.fit.scatter.get('sources'):
            return None
        i = 0 if element is None else element + 1
        by = self.shape_from.get(name, name)
        src = r.fit.scatter['sources'][i]
        if by != name:
            first = self.results.get(by)
            if first is not None and first.scatter and first.scatter.get('sources'):
                src = first.scatter['sources'][i]
            src = '%s (fitted once, by %s)' % (src, by)
        return dict(source=src, shape=r.fit.scatter['shapes'][i], fitted_by=by)


def _row_arrays(fit, n_pt):
    comb = fit.combined
    areas = np.array([c['area'] for c in comb], float)
    errors = np.array([c['area_err'] for c in comb], float)
    get = lambda rs, a: np.array([np.nan if r is None else getattr(r.peaks[0], a) for r in rs], float)  # noqa: E731
    tot = fit.total
    els = []
    for e, rs in enumerate(fit.each):
        dofs = (fit.dof.get('each') or [[None] * n_pt] * len(fit.each))[e]
        els.append(dict(areas=get(rs, 'area'), errors=get(rs, 'area_err'), centres=get(rs, 'centre'),
                        centre_errs=get(rs, 'centre_err'), fwhms=get(rs, 'fwhm'), fwhm_errs=get(rs, 'fwhm_err'),
                        chi2_dof=np.array([np.nan if r is None else r.chi2_dof for r in rs], float),
                        dof=np.array([np.nan if d is None else d for d in dofs], float)))
    with np.errstate(invalid='ignore'):
        if els:
            chi2 = np.nansum([e['chi2_dof'] * e['dof'] for e in els], axis=0)
            dof = np.nansum([e['dof'] for e in els], axis=0)
        else:
            chi2, dof = _nan(n_pt), _nan(n_pt)
        chi2_dof = np.where(dof > 0, chi2 / np.where(dof > 0, dof, 1), np.nan)
    return dict(areas=areas, errors=errors, chi2_dof=chi2_dof, centres=get(tot, 'centre'),
                centre_errs=get(tot, 'centre_err'), fwhms=get(tot, 'fwhm'), fwhm_errs=get(tot, 'fwhm_err'),
                elements=els)


def _points_of(fit, total, elements, n_pt):
    strip = _strip_of(fit)
    sc, nf, dof = fit.scale or {}, fit.fitted or {}, fit.dof or {}
    n_el = len(fit.each)
    none_e = [[None] * n_pt] * n_el
    return dict(
        total=point_stats(fit.total, dof.get('total') or [None] * n_pt, total, fit.window, strip,
                          words=fit.point_flags, scales=sc.get('total'), fitted=nf.get('total')),
        elements=[point_stats(fit.each[e], (dof.get('each') or none_e)[e], elements[e], fit.window, strip,
                              words=fit.flags[e], scales=(sc.get('each') or none_e)[e],
                              fitted=(nf.get('each') or none_e)[e])
                  for e in range(n_el)])


def _name_of(preset, i, words):
    name = (preset.get('meta') or {}).get('name') if isinstance(preset, dict) else None
    return str(name) if name else 'preset %d' % (i + 1)


def _one_element(dt_factors, rates, words):
    """The scan's dead-time factors and rates for the sum fitted as one element: several elements' factors averaged
    (no element spectra to weight them by), several elements' rates left out (the rate blur goes with each element's
    own rate, not the sum's)."""
    if dt_factors is not None:
        f = np.asarray(dt_factors, float)
        if f.ndim == 2 and f.shape[0] > 1:
            dt_factors = np.nanmean(f, axis=0)[None, :]
            words.append("the sum fitted as one element: the %d elements' dead-time factors averaged" % f.shape[0])
    if rates is not None:
        r = np.asarray(rates, float)
        if r.ndim == 2 and r.shape[0] > 1:
            rates = None
            words.append("the sum fitted as one element: the elements' rates left out (the rate blur goes with each "
                         "element's own rate)")
    return dt_factors, rates


# a preset of rung 0 (model 'fit-lines', LSS_Reader2 #739) fits no element: its row says so, and the rest still run
RUNG0 = "rung 0 (Fit lines' fit alone) fits no element: Compare presets compares the per-element fits"


def compare(presets, spectra, total=None, *, elements=None, line_options=None, beam_kev=None, edge_kev=None,
            rates=None, dt_factors=None, scatter_lines=None, reference=None, progress=None, escape_scale=1.0):
    """Fit the scan once per preset and compare (module docs). ``presets``: preset dicts or built-in ids or labels
    (``presets.built_in``); ``spectra``: the sum's series, normalised spectra (N, 3) (energy keV, value, sigma) as Fit
    lines takes them; only the default of ``total`` here, since Fit lines' sum fit is not run; ``total``: the sum's
    series for the per-element fit where it differs (None: ``spectra``); ``elements``: per element its series, as
    ``fit_elements`` takes them (None or empty: the sum fitted as one element, with several elements' dead-time
    factors averaged and their rates left out, the words say so); ``line_options``, ``beam_kev``, ``edge_kev``,
    ``rates``, ``dt_factors``, ``scatter_lines``, ``escape_scale``: the scan's, as ``presets.to_options`` takes them
    (``escape_scale``: the scan's own Si escape scale, which Fit lines strips at, #753; 1.0: Reed's); ``reference``: the
    reference preset's name (None or a name not among the presets: the first preset that gave a fit, the words say
    so); ``progress``: a ``Progress`` (one stage per preset; Stop keeps the presets finished). Returns a
    ``Comparison``."""
    prog = ensure(progress)
    total = spectra if total is None else total
    n_pt = len(total)
    words = []
    if not elements:
        elements = [list(total)]
        words.append('no elements given: the sum is fitted as one element')
        dt_factors, rates = _one_element(dt_factors, rates, words)
    items = []
    seen = set()
    for i, p in enumerate(presets):
        w = []
        if isinstance(p, str):
            got = P.built_in(p)
            if got is None:
                w.append('%r is not a built-in preset: today\'s fit (gauss) taken' % p)
                got = P.built_in(P.TODAY)
                got['meta']['name'] = p
            p = got
        p, vw = P.validate(p)
        name = _name_of(p, i, w)
        base, j = name, 2
        while name in seen:
            name = '%s (%d)' % (base, j)
            j += 1
        seen.add(name)
        items.append((name, p, w + list(vw)))
    shapes = {}                                   # the sum section's JSON -> (the scatter's shapes, who fitted them)
    shape_from = {}
    rows, points = [], {}
    stopped = False
    try:
        prog.start(max(len(items), 1), 'Comparing presets')
        for name, p, w in items:
            t0 = time.perf_counter()
            nothing = dict(areas=_nan(n_pt), errors=_nan(n_pt), chi2_dof=_nan(n_pt), centres=_nan(n_pt),
                           centre_errs=_nan(n_pt), fwhms=_nan(n_pt), fwhm_errs=_nan(n_pt), elements=[])
            if stopped:
                rows.append(Row(name, p, w, 'stopped', 0.0, **nothing))
                continue
            if p['fit']['model'] == 'fit-lines':
                rows.append(Row(name, p, w, RUNG0, 0.0, **nothing))
                continue
            key = json_sum(p)
            given = shapes.get(key)
            try:
                po = P.to_options(p, line_options, beam_kev=beam_kev, edge_kev=edge_kev, rates=rates,
                                  scatter_lines=scatter_lines, dt_factors=dt_factors,
                                  scatter_shapes=None if given is None else given[0], escape_scale=escape_scale)
                w = w + list(po.words)
                with prog.stage(1, text=name) as sp:
                    fit = E.fit_elements(elements, total, po.elements, progress=sp)
                arr = _row_arrays(fit, n_pt)
                pts = _points_of(fit, total, elements, n_pt)
            except Cancelled:
                stopped = True
                rows.append(Row(name, p, w, 'stopped', time.perf_counter() - t0, **nothing))
                continue
            except Exception as ex:                # never a refusal: a failed row, and the rest still run
                rows.append(Row(name, p, w, '%s: %s' % (type(ex).__name__, str(ex)[:120]),
                                time.perf_counter() - t0, **nothing))
                continue
            if po.elements.scatter != 'none':
                if given is not None:
                    shape_from[name] = given[1]
                elif fit.scatter.get('shapes') and any(s is not None for s in fit.scatter['shapes']):
                    shapes[key] = (list(fit.scatter['shapes']), name)
            if fit.notes:
                w = w + [fit.notes]
            rows.append(Row(name, p, w, '', time.perf_counter() - t0, fit=fit, **arr))
            points[name] = pts
    except Cancelled:                              # Stop before the first preset started
        stopped = True
        done = {r.name for r in rows}
        for name, p, w in items:
            if name not in done:
                rows.append(Row(name, p, w, 'stopped', 0.0, areas=_nan(n_pt), errors=_nan(n_pt),
                                chi2_dof=_nan(n_pt), centres=_nan(n_pt), centre_errs=_nan(n_pt), fwhms=_nan(n_pt),
                                fwhm_errs=_nan(n_pt), elements=[]))
    finally:
        prog.finish()
    if stopped:
        words.append('stopped: the presets finished before Stop are kept')
    fitted = [r for r in rows if r.fit is not None]
    if reference not in seen or reference not in {r.name for r in fitted}:
        first = fitted[0].name if fitted else (items[0][0] if items else None)
        if reference is not None and reference != first:
            words.append('the reference %r %s: %s taken' % (
                reference, 'gave no fit' if reference in seen else 'is not among the presets', first))
        reference = first
    strip = _strip_of(fitted[0].fit) if fitted else 1.0
    for g in _same_here(items):
        words.append('%s fit the same here: they differ at most in the sum fit\'s width or noise, which only Fit '
                     'lines\' sum fit uses (not run here)' % ', '.join(g))
    return Comparison(rows, points, reference, (total, elements, strip), words, stopped, shape_from)


def json_sum(p):
    """The preset's sum section as text (the key the scatter's shapes are shared by)."""
    return P.to_json({'sum': p['sum']})


def _same_here(items):
    """Groups of presets that differ only in the sum section's width or noise (they fit the same here)."""
    groups = {}
    for name, p, _ in items:
        q = copy.deepcopy(p)
        q['meta'] = {}
        q['sum'] = dict(q['sum'], width='auto', noise_kev=0.0)
        groups.setdefault(P.to_json(q), []).append(name)
    out = []
    for names in groups.values():
        if len(names) > 1:
            out.append(names)
    return out
