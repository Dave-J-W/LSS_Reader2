"""The 7 MCA elements and their sum, fitted point by point (xrf-fitbench#50, LSS_Reader2#570).

The owner, 2026-12-10: "Let's fit the sum as best as we can (don't hold parameters fixed, such as location), then use
that as a seed to fit the elements, but also don't hold the elements fixed. Perhaps share the sum's background fit
with the per element and consider holding that."

``fit_elements`` does that, at every point of a series:

1. **The sum, nothing held.** One Gaussian on a straight background: its height, centre, FWHM and the background's
   two terms are all fitted, by Poisson maximum likelihood (the Cash statistic, in the spectrum's own count units
   k = sigma^2 / y, as ``peaks._poisson_step``). It starts from the series fit (``peaks.fit_series``: the shape from
   the series' sum, each spectrum's height and background), the reader's fit today.
2. **Each element, started from the sum's fit, nothing held.** The same model on the element's own energies and
   counts, started at the sum's centre and FWHM with the sum's height and background times the element's share.
3. **The background**, ``ElementsOptions.background``:
   - ``'own'`` (the default): each element its own straight background, both terms free;
   - ``'scale'``: the sum's fitted background times one free scale;
   - ``'held'``: the sum's fitted background times a held scale, the element's share of the sum's counts in the
     side bands (further than 1.5 FWHM from the sum's line). The sum's background has an error; it is carried into
     each element's area error and, correlated, into the combined error (``bg_err``).
   On the owner's real scans (gidder's s41, private) the three gave the same areas within 0.1 % where the line
   stands; the shared shape raised one element's chi2, and holding it without its error read the combined error 2
   to 6 % small.
4. **Never a refusal: a soft pull** (``prior_kev``, default 15 eV on the centre and 15 eV on the FWHM). Where the
   line is weak or absent (below an absorption edge) a free centre and width run to the window's ends (s41: 400 eV
   off, the FWHM at its 0.5 keV bound, areas swinging by several % of the edge step from one point to the next). A
   Gaussian prior on the centre and FWHM, centred on the series' shape for the sum and on the sum's fit for each
   element, keeps them near; where the line is strong its effect is far below the errors (a centre known to 0.1 eV
   moves by about (0.1/15)^2 of its distance). On two real energy scans (s41): above the edge no area moved by more
   than 0.01 of its error between no pull and 30 eV; just below the edge (an area known to 3 %) 15 eV moved it by
   0.07 of its error; below the edge 30 eV still let the FWHM run to 2.4 x the series', 15 eV kept it within 1.1
   to 1.6 x and the areas within -1.9 to -0.9 % of the edge step (the reader's held fit: -1.2 to -0.3 %). A point
   where the pull carries more than ``pull_share`` of the centre's or the width's information is flagged. ``None``:
   no pull, nothing held at all.
5. **Bounds:** the centre within the window, the FWHM within ``fwhm_bounds``; a parameter that ends at its bound is
   flagged.
6. **Dead time:** ``dt_factors`` (elements x points), the Xspress3's factor f already multiplied into the counts:
   the counted events are counts / f, with variance f^2 times them, so each element's scale k is multiplied by f
   (the sum's by the elements' count-weighted mean f).

The result (``ElementsFit``): ``total`` (the sum's fit per point, a ``peaks.FitResult``), ``each``
([element][point] ``FitResult``), ``combined`` (per point: the elements' areas added, the error in quadrature plus
the held background's correlated part, the method in words, and readings for checks), ``flags`` ([element][point]
words) and ``point_flags`` (per point, the sum's words). ``shifts_kev`` and ``rates`` are accepted and recorded for
the methods that will use them (aligning by a rate curve or by measured centres); this method does not.

Not here yet: other peaks of the series' sum (only the element's line is fitted; a note says so), the escape fitted
rather than stripped, a line shape other than a Gaussian.
"""
import math
from dataclasses import dataclass, replace

import numpy as np

from . import peaks
from .fluorescence import detector_fwhm, strip_escape

METHOD = 'the sum free, then each element from it, free (the owner, 2026-12-10)'
BACKGROUNDS = {'own': "own (each element its own straight background)",
               'scale': "scale (the sum's background x a free scale)",
               'held': "held (the sum's background x the element's share of the side bands; its error carried)"}
_G = 4 * math.log(2)
_FLOOR = 1e-9


@dataclass
class ElementsOptions:
    """How ``fit_elements`` fits (module docs). ``line_options``: the Fit lines options (window ``x_range``, the
    line ``centres[0]``); ``pull_share``: flag where the pull carries more than this share of the centre's or the
    FWHM's information."""
    line_options: peaks.FitOptions = None
    background: str = 'own'
    prior_kev: tuple = (0.015, 0.015)
    fwhm_bounds: tuple = (0.03, 0.5)
    strip_escapes: bool = True
    dt_factors: object = None
    shifts_kev: object = None
    rates: object = None
    pull_share: float = 0.5

    def check(self):
        if self.background not in BACKGROUNDS:
            raise ValueError('background %r: use one of %s' % (self.background, ', '.join(BACKGROUNDS)))
        if self.prior_kev is not None and (len(self.prior_kev) != 2 or min(self.prior_kev) <= 0):
            raise ValueError('prior_kev %r: two positive widths (keV), or None' % (self.prior_kev,))
        lo, hi = self.fwhm_bounds
        if not 0 < lo < hi:
            raise ValueError('fwhm_bounds %r: 0 < low < high' % (self.fwhm_bounds,))
        return self


@dataclass
class ElementsFit:
    method: str
    total: list
    each: list
    combined: list
    flags: list
    point_flags: list
    shape: tuple
    window: tuple
    options: ElementsOptions
    notes: str = ''


class _Model:
    """mu = h g(x; c, w) + background (counts), u = (x - x0) / xs. ``kind`` 'own': b0 + b1 u; 'scale':
    beta (B0 + B1 u); 'held': s (B0 + B1 u) with s held."""

    def __init__(self, x, u, kind, B=None, held=None):
        self.x, self.u, self.kind = x, u, kind
        self.B = None if B is None else B[0] + B[1] * u
        self.Bc, self.held = B, held

    def parts(self, th):
        h, c, w = th[0], th[1], th[2]
        g = np.exp(-_G * (self.x - c) ** 2 / w ** 2)
        if self.kind == 'own':
            bg = th[3] + th[4] * self.u
        elif self.kind == 'scale':
            bg = th[3] * self.B
        else:
            bg = self.held * self.B
        return h, c, w, g, bg

    def mu(self, th):
        h, c, w, g, bg = self.parts(th)
        return h * g + bg

    def jac(self, th):
        h, c, w, g, bg = self.parts(th)
        d = self.x - c
        cols = [g, h * g * 2 * _G * d / w ** 2, h * g * 2 * _G * d ** 2 / w ** 3]
        if self.kind == 'own':
            cols += [np.ones_like(self.x), self.u]
        elif self.kind == 'scale':
            cols += [self.B]
        return np.column_stack(cols)

    def background_coef(self, th):
        """The background as (b0, b1) in u, counts."""
        if self.kind == 'own':
            return np.array([th[3], th[4]])
        s = th[3] if self.kind == 'scale' else self.held
        return s * np.asarray(self.Bc, float)


def _bounds(kind, window, fwhm_bounds):
    lo = [-np.inf, window[0], fwhm_bounds[0]] + {'own': [-np.inf, -np.inf], 'scale': [-np.inf], 'held': []}[kind]
    hi = [np.inf, window[1], fwhm_bounds[1]] + {'own': [np.inf, np.inf], 'scale': [np.inf], 'held': []}[kind]
    return np.array(lo, float), np.array(hi, float)


def _poisson_map(m, n, th0, lo, hi, prior):
    """Poisson maximum likelihood of ``m`` on counts ``n`` from ``th0``, with ``prior`` (c0, w0, sc, sw) or None: least
    squares on the deviance residuals (their sum of squares is the Cash statistic less a constant) plus the prior's.
    Returns (theta, covariance, chi2/dof (Pearson), dof, [indices at a bound], converged, the prior's share of the
    centre's and of the FWHM's information)."""
    from scipy.optimize import least_squares

    def res(th):
        mu = np.maximum(m.mu(th), _FLOOR)
        t = np.where(n > 0, n * np.log(np.maximum(n, _FLOOR) / mu), 0.0)
        r = np.sign(n - mu) * np.sqrt(np.maximum(2 * (mu - n + t), 0.0))
        if prior is not None:
            r = np.concatenate([r, [(th[1] - prior[0]) / prior[2], (th[2] - prior[1]) / prior[3]]])
        return r

    span = np.where(np.isfinite(hi - lo), hi - lo, 0.0)
    th0 = np.clip(np.asarray(th0, float), lo + 1e-6 * span, hi - 1e-6 * span)
    try:
        r = least_squares(res, th0, bounds=(lo, hi), method='trf', x_scale='jac', max_nfev=4000)
        th, ok = r.x, bool(r.success)
    except (ValueError, np.linalg.LinAlgError):
        th, ok = th0, False
    mu = np.maximum(m.mu(th), _FLOOR)
    J = m.jac(th)
    info = J.T @ (J / mu[:, None])
    pinfo = np.zeros_like(info)
    if prior is not None:
        pinfo[1, 1], pinfo[2, 2] = 1 / prior[2] ** 2, 1 / prior[3] ** 2
    cov = np.linalg.pinv(info + pinfo)
    share = (0.0, 0.0)
    if prior is not None:
        share = (float(pinfo[1, 1] / max(info[1, 1] + pinfo[1, 1], 1e-300)),
                 float(pinfo[2, 2] / max(info[2, 2] + pinfo[2, 2], 1e-300)))
    dof = max(len(n) - len(th), 1)
    chi2 = float(np.sum((n - mu) ** 2 / mu) / dof)
    at = [i for i in range(len(th)) if span[i] > 0 and (th[i] - lo[i] < 1e-5 * span[i] or hi[i] - th[i] < 1e-5 * span[i])]
    return th, cov, chi2, dof, at, ok, share


def _area_and_error(th, cov, k):
    h, w = th[0], th[2]
    a = peaks._area(1.0, 1.0, 0.0, 'gaussian')            # area of a unit Gaussian of unit FWHM
    g = np.zeros(len(th))
    g[0], g[2] = a * w, a * h
    return a * h * w * k, math.sqrt(max(float(g @ cov @ g), 0.0)) * k


def _result(m, th, cov, chi2, dof, k, x0, xs, window, words, options, extra_err=0.0):
    area, area_err = _area_and_error(th, cov, k)
    area_err = math.sqrt(area_err ** 2 + extra_err ** 2)
    p = peaks.Peak(float(th[1]), math.sqrt(max(cov[1, 1], 0.0)), float(th[2]), math.sqrt(max(cov[2, 2], 0.0)),
                   float(th[0] * k), math.sqrt(max(cov[0, 0], 0.0)) * k, float(area), float(area_err), 'gaussian', 0.0)
    return peaks.FitResult([p], m.background_coef(th) * k, x0, xs, chi2, tuple(window), int(len(m.x)), True,
                           '; '.join(words), options)


def _words(at, names, ok, share, pull_share):
    w = []
    if at:
        w.append('at its bound: ' + ', '.join(names[i] for i in at))
    if not ok:
        w.append('not converged')
    if max(share) > pull_share:
        w.append('pulled: the centre and width are mostly the pull\'s (a weak line; %.0f %% and %.0f %% of their '
                 'information)' % (100 * share[0], 100 * share[1]))
    return w


def _window(x, o):
    """The series' window: the box, from the line asked for to both edges (as ``fit_line_series``, #407)."""
    if o.x_range:
        lo, hi = min(o.x_range), max(o.x_range)
        if not o.window and (o.centres or o.n_peaks == 1):
            # from the line asked for to both edges; with none asked, from any point of the box (fit_line_series)
            o = replace(o, window=max(abs(float(o.centres[0]) - lo), abs(hi - float(o.centres[0])))
                        if o.centres else hi - lo)
        return o, (lo, hi)
    return o, (float(np.min(x)), float(np.max(x)))


def _series(total, o):
    """The series fit on the sum's spectra (the reader's fit today): the shape (centre, FWHM), the window and the
    start per point (height, background at x), or None where there is no line in the series' sum."""
    x = total[0][:, 0]
    o, box = _window(x, o)
    try:
        ref, each = peaks.fit_series(x, [d[:, 1] for d in total], [d[:, 2] for d in total], o, weights='poisson')
    except Exception:                                   # the start only: never let it stop the fit
        ref, each = None, []
    if ref is not None and ref.ok and ref.peaks and each:
        j = peaks.line_index(ref, o.centres)
        lo, hi = ref.window
        window = (max(lo, box[0]), min(hi, box[1]))
        return (ref.peaks[j].centre, ref.peaks[j].fwhm), window, each, j, len(ref.peaks) - 1
    c = float(o.centres[0]) if o.centres else 0.5 * (box[0] + box[1])
    return (c, detector_fwhm(c)), box, None, None, 0


def _scale_k(y, s):
    pos = (y > 0) & (s > 0)
    return float(np.median(s[pos] ** 2 / y[pos])) if pos.any() else float(np.median(s) ** 2 or 1.0)


def fit_elements(spectra, total, options=None, series=None):
    """The sum fitted with nothing held, then each element started from it, nothing held (module docs).
    ``spectra``: per element, the series of normalised spectra (each an (N, 3) array energy keV / value / sigma,
    the element's own energies; None where the element is absent at that point: its fit is then None, its flags
    ['absent'], and the combined adds the elements present); ``total``: the sum's series, the same points.
    ``series``: optional, a ``(shape, window, each, j, n_other)`` from an earlier series fit (``_series``), else made
    here. Returns an ``ElementsFit``."""
    opt = (options or ElementsOptions()).check()
    o = opt.line_options or peaks.FitOptions(n_peaks=1)
    prep = (lambda d: strip_escape(d)) if opt.strip_escapes else (lambda d: np.asarray(d, float))
    tot = [prep(np.asarray(d, float)) for d in total]
    els = [[None if d is None else prep(np.asarray(d, float)) for d in sp] for sp in spectra]
    shape, window, starts, j, n_other = series if series is not None else _series(tot, o)
    lo_w, hi_w = window
    x0, xs = 0.5 * (lo_w + hi_w), 0.5 * (hi_w - lo_w)
    pr = opt.prior_kev
    f = None if opt.dt_factors is None else np.asarray(opt.dt_factors, float)
    names = {'own': ['height', 'centre', 'fwhm', 'b0', 'b1'], 'scale': ['height', 'centre', 'fwhm', 'scale'],
             'held': ['height', 'centre', 'fwhm']}
    method = '%s; background: %s; %s' % (METHOD, BACKGROUNDS[opt.background],
                                         'pull: %.0f eV on the centre, %.0f eV on the FWHM' % (1e3 * pr[0], 1e3 * pr[1])
                                         if pr is not None else 'no pull')
    notes = []
    if opt.shifts_kev is not None or opt.rates is not None:
        notes.append('shifts_kev and rates are recorded, not used by this method')
    if n_other:
        notes.append('%d other peak(s) of the series\' sum are not fitted here' % n_other)
    n_el = len(els)
    total_fits, point_flags, combined = [], [], []
    each = [[] for _ in range(n_el)]
    flags = [[] for _ in range(n_el)]
    for k, d in enumerate(tot):
        x, y, s = d[:, 0], d[:, 1], d[:, 2]
        wm = (x >= lo_w) & (x <= hi_w)
        xw, yw, sw = x[wm], y[wm], s[wm]
        kt = _scale_k(yw, sw)
        side = None
        if f is not None:
            wts = np.array([0.0 if els[e][k] is None else
                            max(float(els[e][k][(els[e][k][:, 0] >= lo_w) & (els[e][k][:, 0] <= hi_w), 1].sum()), 0.0)
                            for e in range(n_el)])
            kt *= float(np.sum(f[:, k] * wts) / wts.sum()) if wts.sum() > 0 else float(np.mean(f[:, k]))
        n = yw / kt
        u = (xw - x0) / xs
        ms = _Model(xw, u, 'own')
        if starts is not None:
            r0 = starts[k]
            h0 = r0.peaks[j].height / kt
            b0, b1 = np.linalg.lstsq(np.column_stack([np.ones_like(u), u]), r0.background_at(xw) / kt, rcond=None)[0]
        else:
            b0, b1 = float(np.median(n)), 0.0
            h0 = max(float(n.max() - b0), 1.0)
        lo, hi = _bounds('own', window, opt.fwhm_bounds)
        prior = None if pr is None else (shape[0], shape[1], pr[0], pr[1])
        th0 = [h0, shape[0], min(max(shape[1], opt.fwhm_bounds[0]), opt.fwhm_bounds[1]), b0, b1]
        ths, cov, chi2, dof, at, ok, share = _poisson_map(ms, n, th0, lo, hi, prior)
        words = _words(at, names['own'], ok, share, opt.pull_share)
        rt = _result(ms, ths, cov, chi2, dof, kt, x0, xs, window, words, o)
        total_fits.append(rt)
        point_flags.append(words)
        ct, wt = ths[1], ths[2]
        sidemask = np.abs(xw - ct) > 1.5 * wt
        prior_e = None if pr is None else (ct, wt, pr[0], pr[1])
        Cb = cov[3:5, 3:5]
        lam, vec = np.linalg.eigh(Cb)
        perts = [np.sqrt(max(l, 0.0)) * vec[:, i] for i, l in enumerate(lam)]
        areas, errs, offsets, excess, d_bg = [], [], [], [], np.zeros(len(perts))
        for e in range(n_el):
            de = els[e][k]
            if de is None:                                   # the element is absent at this point
                each[e].append(None)
                flags[e].append(['absent'])
                continue
            xe_all = de[:, 0]
            we = (xe_all >= lo_w) & (xe_all <= hi_w)
            xe, ye, se = xe_all[we], de[we, 1], de[we, 2]
            ke = _scale_k(ye, se) * (f[e, k] if f is not None else 1.0)
            ne = ye / ke
            ue = (xe - x0) / xs
            tsum = float(yw.sum())
            share_e = float(ye.sum() / tsum) if tsum > 0 else 1.0 / n_el
            if sidemask.any() and float(yw[sidemask].sum()) > 0 and len(ye) == len(yw):
                side_e = float(ye[sidemask].sum() / yw[sidemask].sum())
            else:
                side_e = share_e
            r_kt = kt / ke
            B = np.array([ths[3], ths[4]]) * r_kt                # the sum's background in this element's counts
            kind = opt.background
            me = _Model(xe, ue, kind, B=B, held=side_e)
            seed = [ths[0] * r_kt * share_e, ct, wt]
            t0 = seed + {'own': [ths[3] * r_kt * side_e, ths[4] * r_kt * side_e], 'scale': [side_e], 'held': []}[kind]
            lo_e, hi_e = _bounds(kind, window, opt.fwhm_bounds)
            the, cove, chi2e, dofe, ate, oke, sharee = _poisson_map(me, ne, t0, lo_e, hi_e, prior_e)
            extra = 0.0
            if kind == 'held':
                a_e = _area_and_error(the, cove, ke)[0]
                dd = []
                for i, dp in enumerate(perts):
                    mp = _Model(xe, ue, 'held', B=B + dp * r_kt, held=side_e)
                    thp = _poisson_map(mp, ne, the, lo_e, hi_e, prior_e)[0]
                    dd.append(_area_and_error(thp, cove, ke)[0] - a_e)
                d_bg += np.array(dd)
                extra = math.sqrt(float(np.sum(np.square(dd))))
            we_words = _words(ate, names[kind], oke, sharee, opt.pull_share)
            re_ = _result(me, the, cove, chi2e, dofe, ke, x0, xs, window, we_words, o, extra_err=extra)
            each[e].append(re_)
            flags[e].append(we_words)
            stat = _area_and_error(the, cove, ke)[1]
            areas.append(re_.peaks[0].area)
            errs.append(stat)
            offsets.append(1e3 * (the[1] - ct))
            excess.append(chi2e - 1)
        bg_err = float(np.sqrt(np.sum(d_bg ** 2)))
        combined.append(dict(area=float(np.sum(areas)), area_err=float(math.sqrt(np.sum(np.square(errs)) + bg_err ** 2)),
                             bg_err=bg_err, method=method, n_elements=len(areas), centre_offsets_ev=offsets,
                             excess_elements=float(np.sum(excess)), excess_total=float(chi2 - 1)))
    return ElementsFit(method, total_fits, each, combined, flags, point_flags, (float(shape[0]), float(shape[1])),
                       (float(lo_w), float(hi_w)), opt, '; '.join(notes))
