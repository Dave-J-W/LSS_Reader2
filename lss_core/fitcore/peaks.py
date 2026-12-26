"""Finding and fitting peaks in one-dimensional data: line cuts, GID profiles,
fluorescence spectra (owner, 2026-11-21: "build that into a module that can
be reused, perhaps also with MCA data").

    from fitcore import peaks
    res = peaks.fit(x, y, sigma)                         # automatic: find, then fit
    res = peaks.fit(x, y, sigma, peaks.FitOptions(shape='pseudo-voigt', background='quadratic', n_peaks=2))
    res.peaks[0].centre, res.peaks[0].fwhm, res.peaks[0].area, res.chi2_dof, res.model(x)
    series = peaks.fit_series(energy, spectra, sigmas, peaks.FitOptions(centres=(6.40,)))   # EXAFS / XFNTR

Finding: the data minus a running median (a background that follows slow
changes but not peaks), divided by the noise σ (given, or estimated from
the scatter of neighbouring points); peaks are local maxima whose three
central points together stand ``min_prominence`` σ above the background
(√3 × their mean excess in σ; pure noise of 200 points rarely reaches 5),
strongest first, with a first
estimate of their width at half height (``scipy.signal``).

Fitting: all peaks of a group together (peaks closer than about three
widths share one window) with a polynomial background (none, constant,
linear, quadratic, cubic; or any set of its terms, ``FitOptions.terms``:
a curvature without the slope, say) on the window, least squares weighted by σ when
given (``absolute_sigma``; the χ²/dof then says whether σ describes the
scatter), unweighted otherwise (errors scaled by the residual). Starting
values come from the data; the centre is bounded to the window, the width
to [the point spacing, the window], the height to ≥ 0. A fit that fails or
whose result is implausible (centre at the window's edge, width at a
bound) is reported with ``ok`` False and a ``message`` instead of numbers
that look fine.

Areas: Gaussian h·FWHM·√(π / 4 ln 2) (= h σ √(2π)), Lorentzian h·π·FWHM/2,
pseudo-Voigt the η-weighted sum; errors from the fit's covariance.

Series (``fit_series``): the owner's rule for MCA spectra (2026-11-19):
"when it comes to fitting a series of MCA spectra it can mostly assume the
width and location of the peak is constant (just sum all the spectra, fit
that, then fit all the individuals)". The sum fixes the centres, widths
and shape; each spectrum is then a linear least-squares problem for the
heights and the background, which cannot fail to converge.
"""
import math
import warnings
from dataclasses import InitVar, dataclass, field, fields, replace

import numpy as np

SHAPES = ('gaussian', 'lorentzian', 'pseudo-voigt')
BACKGROUNDS = {'none': -1, 'constant': 0, 'linear': 1, 'quadratic': 2, 'cubic': 3}
# the background's terms by name and their powers of u = (x - x0) / xs: ``FitOptions.terms`` takes any set of them
# (LSS_Reader2 #636: every component of the model able to be left out, in any combination)
TERMS = {'constant': 0, 'slope': 1, 'curvature': 2, 'cubic': 3}
_G = 2 * math.sqrt(2 * math.log(2))           # FWHM / σ of a Gaussian
_GAREA = math.sqrt(math.pi / (4 * math.log(2)))   # Gaussian area / (height · FWHM)
MISFIT_CHI2 = 10.0       # a weighted fit above this χ²/dof is reported as not describing the data


@dataclass
class FitOptions:
    """How to find and fit. ``n_peaks`` 0: as many as are found (up to
    ``max_peaks``); ``centres``: start (or, with ``fix_centres``, fix) the
    peaks there instead of finding them; ``min_prominence``: how far above
    the background, in noise σ, a peak must stand to be found; ``window``:
    half width of a peak's fit window in x units (0: 3 × its estimated
    FWHM, at least 6 points); ``x_range``: (low, high) of x to use (None:
    all); ``fwhm``: a fixed FWHM for every peak (0: fitted);
    ``scale_errors``: removed (LSS_Reader2 #739 step 6; the owner, 2026-12-18, "I don't believe the sqrt(chi-squared/dof) is legit statistics. It was a legacy effect but not worth preserving"): no error
    is scaled by the fit's χ²/dof any more. An old recipe or script that
    passes it still runs, the value ignored (a true one with a warning), and
    the options' text no longer holds it;
    ``terms``: the background's terms, a list or tuple of names from
    ``TERMS`` (``()``: none), fitted instead of ``background``'s whole order
    (None, the default: every power up to ``background``'s order, as
    before). Where ``terms`` is set, ``background`` is not read: describe
    the fit with ``background_name``, not ``background``. Caveat: the sum
    fit, each spectrum's fit, Fit lines' χ² test and its fallback take the
    terms; the limits of a refused or fallen-back line (a quadratic), the
    escape's own fit (a cubic) and XeRay keep their own backgrounds, as
    they kept them whatever ``background`` said."""
    shape: str = 'gaussian'
    background: str = 'linear'
    n_peaks: int = 0
    max_peaks: int = 3
    min_prominence: float = 5.0
    window: float = 0.0
    x_range: tuple = None
    centres: tuple = ()
    fix_centres: bool = False
    fwhm: float = 0.0
    scale_errors: InitVar[object] = None          # removed (#739 step 6): accepted from old recipes, ignored
    terms: tuple = None

    def __post_init__(self, scale_errors):
        if scale_errors:
            warnings.warn('FitOptions(scale_errors=True): scaling the errors by sqrt(chi2/dof) was removed on '
                          '2026-12-18 (LSS_Reader2 #739); the errors are the fit\'s own', stacklevel=3)

    def __repr__(self):
        """The dataclass's text, with ``terms`` left out while it is None (the default). The reader writes this text
        into its command text and saved recipes: so they read as they did before the field came (#59), a recipe
        saved now runs on a reader that predates it, and set terms are still written, so the text remakes them."""
        return 'FitOptions(%s)' % ', '.join('%s=%r' % (f.name, getattr(self, f.name)) for f in fields(self)
                                            if not (f.name == 'terms' and self.terms is None))

    def check(self):
        if self.shape not in SHAPES:
            raise ValueError('shape %r: use one of %s' % (self.shape, ', '.join(SHAPES)))
        if self.background not in BACKGROUNDS:
            raise ValueError('background %r: use one of %s' % (self.background, ', '.join(BACKGROUNDS)))
        if self.terms is not None and not _good_terms(self.terms):
            raise ValueError('terms %r: distinct names among %s (none: no background; None: every power up to the '
                             "background's order)" % (self.terms, ', '.join(TERMS)))
        return self


def _good_terms(terms):
    """Whether ``terms`` is a list or tuple of distinct names from ``TERMS`` (not a string, a dict or an iterator,
    which reading would use up: the fit would then have no background, silently)."""
    if not isinstance(terms, (list, tuple)):
        return False
    return all(isinstance(t, str) and t in TERMS for t in terms) and len(set(terms)) == len(terms)


def background_powers(o):
    """The powers of u in the background of ``o`` (a ``FitOptions``), increasing: those its ``terms`` name, else
    every power up to its ``background``'s order (none for 'none')."""
    if o.terms is None:
        return tuple(range(BACKGROUNDS[o.background] + 1))
    return tuple(sorted(TERMS[t] for t in o.terms))


def background_name(o):
    """The background ``o`` (a ``FitOptions``) fits, in words: its ``background`` where ``terms`` is None, else its
    terms in increasing power joined by ' + ' ('none' for no term). ``background`` alone misdescribes a fit with
    ``terms``: presets set it to the lowest order that holds them (slope + cubic: 'cubic')."""
    if o.terms is None:
        return o.background
    names = sorted(o.terms, key=TERMS.get)
    return ' + '.join(names) if names else 'none'


def _dense(coef, powers):
    """The background's coefficients ``coef`` (of ``powers``) as ``FitResult.background`` holds them: dense, in
    increasing powers, zero where a power is not fitted. Where the powers are 0, 1, ... already, ``coef`` itself."""
    coef = np.asarray(coef, float)
    if tuple(powers) == tuple(range(len(powers))):
        return coef
    out = np.zeros(max(powers) + 1)
    out[list(powers)] = coef
    return out


@dataclass
class Peak:
    """One fitted peak: centre, FWHM, height above the background, area (in
    x units × y units), each with its error; ``eta`` the Lorentzian fraction
    of a pseudo-Voigt (0 Gaussian, 1 Lorentzian)."""
    centre: float
    centre_err: float
    fwhm: float
    fwhm_err: float
    height: float
    height_err: float
    area: float
    area_err: float
    shape: str = 'gaussian'
    eta: float = 0.0


@dataclass
class FitResult:
    """``peaks`` (strongest first); ``background`` coefficients of the
    polynomial in (x − ``x0``) / ``xs``; ``chi2_dof`` (weighted fits:
    against the given σ); ``window`` the x range fitted; ``points`` used;
    ``ok`` and ``message``; ``found``: what the search found (centre,
    height, fwhm, prominence in σ); ``chi2_live``: the per-element engine's
    Pearson chi2/dof over the channels where its model is above its floor, on
    the same dof (LSS_Reader2 #810, the live-channel guard; ``fitcore.elements``
    module docs, 7),
    or None where the guard judges the reported chi2/dof (every other fit)."""
    peaks: list
    background: np.ndarray
    x0: float
    xs: float
    chi2_dof: float
    window: tuple
    points: int
    ok: bool
    message: str = ''
    options: FitOptions = None
    found: list = field(default_factory=list)
    chi2_live: float = None

    def background_at(self, x):
        x = np.asarray(x, float)
        if not len(self.background):
            return np.zeros_like(x)
        return np.polyval(self.background[::-1], (x - self.x0) / self.xs)

    def model(self, x):
        """The fitted curve (all peaks plus background) at ``x``."""
        x = np.asarray(x, float)
        y = self.background_at(x)
        for p in self.peaks:
            y = y + _profile(x, p.centre, p.fwhm, p.eta, p.shape) * p.height
        return y

    def table(self):
        """Rows (index, centre, ±, FWHM, ±, height, ±, area, ±) for display
        and export."""
        return [(k + 1, p.centre, p.centre_err, p.fwhm, p.fwhm_err, p.height, p.height_err, p.area, p.area_err)
                for k, p in enumerate(self.peaks)]

    def summary(self, fmt='%.5g'):
        if not self.peaks:
            return self.message
        parts = []
        for k, p in enumerate(self.peaks):
            parts.append(('peak %d: centre ' + fmt + ' ± %.2g, FWHM ' + fmt + ' ± %.2g, area ' + fmt + ' ± %.2g')
                         % (k + 1, p.centre, p.centre_err, p.fwhm, p.fwhm_err, p.area, p.area_err))
        return '; '.join(parts) + '; chi2/dof %.2f' % self.chi2_dof + (' (%s)' % self.message if self.message else '')


def _profile(x, c, fwhm, eta, shape):
    """Unit-height profile."""
    fwhm = max(abs(fwhm), 1e-300)
    g = np.exp(-0.5 * ((x - c) / (fwhm / _G)) ** 2)
    if shape == 'gaussian':
        return g
    lor = 1.0 / (1.0 + ((x - c) / (fwhm / 2)) ** 2)
    if shape == 'lorentzian':
        return lor
    return eta * lor + (1 - eta) * g


def _profile_derivatives(x, c, fwhm, eta, shape):
    """(the unit-height profile, its derivatives by the centre, the FWHM and the Lorentzian fraction η), exact (#762;
    card s87's prototype). ``_profile``'s definitions: σ = FWHM / _G for the Gaussian, half width FWHM / 2 for the
    Lorentzian, η × Lorentzian + (1 − η) × Gaussian for the pseudo-Voigt."""
    fwhm = max(abs(fwhm), 1e-300)
    d = x - c
    sg = fwhm / _G
    g = np.exp(-0.5 * (d / sg) ** 2)
    gc = g * d / sg ** 2                              # ∂g/∂c
    gw = g * d ** 2 / (sg ** 2 * fwhm)                # ∂g/∂FWHM
    if shape == 'gaussian':
        return g, gc, gw, np.zeros_like(x)
    hw = fwhm / 2
    lor = 1.0 / (1.0 + (d / hw) ** 2)
    lc = 2 * d / hw ** 2 * lor ** 2                   # ∂L/∂c
    lw = 2 * d ** 2 / (hw ** 2 * fwhm) * lor ** 2     # ∂L/∂FWHM
    if shape == 'lorentzian':
        return lor, lc, lw, np.zeros_like(x)
    return eta * lor + (1 - eta) * g, eta * lc + (1 - eta) * gc, eta * lw + (1 - eta) * gw, lor - g


def _area(h, fwhm, eta, shape):
    ga, la = h * fwhm * _GAREA, h * math.pi * fwhm / 2
    return {'gaussian': ga, 'lorentzian': la}.get(shape, eta * la + (1 - eta) * ga)


def noise_sigma(y, sigma=None):
    """σ per point: ``sigma`` where given and > 0, otherwise the scatter of
    neighbouring points (median absolute second difference / √6 / 0.6745),
    which a smooth signal does not inflate."""
    y = np.asarray(y, float)
    if sigma is not None:
        s = np.asarray(sigma, float)
        good = np.isfinite(s) & (s > 0)
        if good.any():
            return np.where(good, s, np.median(s[good]))
    d2 = np.diff(y, 2) if len(y) > 2 else np.diff(y)
    est = np.median(np.abs(d2 - np.median(d2))) / 0.6745 / math.sqrt(6) if len(d2) else 0.0
    if not est > 0:
        est = max(np.std(y), 1e-300)
    return np.full(len(y), est)


def baseline(y, width):
    """Running median over ``width`` points (odd): a background that
    follows slow changes but not peaks narrower than about width / 3."""
    y = np.asarray(y, float)
    h = max(int(width) // 2, 1)
    pad = np.concatenate([np.full(h, y[0]), y, np.full(h, y[-1])])
    return np.array([np.median(pad[i:i + 2 * h + 1]) for i in range(len(y))])


def find_peaks(x, y, sigma=None, max_peaks=3, min_prominence=5.0, x_range=None):
    """Peaks standing out of the data, strongest first: dicts with centre,
    height (above the running-median background), fwhm (first estimate, at
    half height) and prominence (in noise σ). ``x`` must be monotonic."""
    from scipy.signal import find_peaks as sp_find
    x, y = np.asarray(x, float), np.asarray(y, float)
    s = noise_sigma(y, sigma)
    sel = np.isfinite(x) & np.isfinite(y)
    if x_range is not None:
        sel &= (x >= min(x_range)) & (x <= max(x_range))
    idx = np.flatnonzero(sel)
    if len(idx) < 5:
        return []
    order = np.argsort(x[idx])
    idx = idx[order]
    xx, yy, ss = x[idx], y[idx], s[idx]
    base = baseline(yy, max(len(yy) // 4, 9) | 1)
    z = (yy - base) / ss
    zs = np.convolve(z, np.ones(3) / 3, 'same')                # a 3-point average: single noisy points do not count
    pk, props = sp_find(zs, height=min_prominence / math.sqrt(3) * 1.0, prominence=min_prominence / 2)
    pk = np.array([k for k in pk if z[max(k - 1, 0):k + 2].mean() * math.sqrt(min(3, len(z[max(k - 1, 0):k + 2])))
                   >= min_prominence], int)
    if not len(pk):
        return []
    ex = np.convolve(yy - base, np.ones(5) / 5, 'same')          # smoothed excess: noise does not cut the width short
    out = []
    for k in pk:
        lo_, hi_ = max(k - 3, 0), min(k + 4, len(ex))
        m = lo_ + int(np.argmax(ex[lo_:hi_]))                    # the smoothed maximum near the found point
        half = ex[m] / 2
        i = m
        while i > 0 and ex[i] > half:
            i -= 1
        j = m
        while j < len(ex) - 1 and ex[j] > half:
            j += 1
        fw = abs(xx[j] - xx[i]) if j > i else abs(xx[min(m + 1, len(xx) - 1)] - xx[max(m - 1, 0)])
        out.append(dict(centre=float(xx[m]), height=float(yy[m] - base[m]), fwhm=float(fw), prominence=float(z[k])))
    out.sort(key=lambda d: -d['prominence'])
    return out[:max_peaks]


def _groups(found, window_of):
    """Peaks whose windows overlap are fitted together."""
    found = sorted(found, key=lambda d: d['centre'])
    groups, cur = [], []
    for d in found:
        if cur and d['centre'] - window_of(d) > max(c['centre'] + window_of(c) for c in cur):
            groups.append(cur)
            cur = []
        cur.append(d)
    if cur:
        groups.append(cur)
    return groups


def fit(x, y, sigma=None, options=None, multistart=False, *, scale_by_misfit=False, ties=None):
    """Find (unless ``options.centres``) and fit peaks; returns a
    ``FitResult`` with every peak found. Peaks are fitted in groups that
    share a window; with several groups each has its own background, and
    the result's background is the strongest group's (``results``: use
    ``fit_all`` for one result per group). ``multistart``: see ``_fit_group``.
    ``scale_by_misfit`` (keyword only; LSS_Reader2 #799, fitcore's default
    error inflations driven by the misfit, kept until an independent
    statistics review decides): with σ given, every error times
    √(χ²/dof), up or down (curve_fit's ``absolute_sigma`` off), and no
    misfit note. Only the pinhole calibration passes it
    (``pinhole.single_frame_peaks``: a frame whose fit is poor weighs less);
    it is not a fit option, and no recipe or control holds it.
    ``ties`` (keyword only; LSS_Reader2 #739 (c): the family's groups in Fit lines' Sum): None, or one entry per
    ``options.centres``, None for a centre of its own or (offset, width ratio or None) for a peak held at the first
    centre's fitted centre plus the offset (keV) and, with the widths free and a ratio given, at its width times the
    ratio (``_fit_group``); the first entry is None. Not a fit option: no recipe or control holds it."""
    res = fit_all(x, y, sigma, options, multistart=multistart, scale_by_misfit=scale_by_misfit, ties=ties)
    if len(res) == 1:
        return res[0]
    good = [r for r in res if r.ok]
    if not good:
        return res[0]
    best = max(good, key=lambda r: max(p.height for p in r.peaks))
    pk = sorted([p for r in good for p in r.peaks], key=lambda p: -p.height)
    bad = [r.message for r in res if not r.ok]
    return replace(best, peaks=pk, message='; '.join(bad), found=res[0].found)


def fit_all(x, y, sigma=None, options=None, multistart=False, *, scale_by_misfit=False, ties=None):
    """Like ``fit``, one ``FitResult`` per group of peaks sharing a window (``scale_by_misfit``, ``ties``: ``fit``'s,
    #799, #739 (c))."""
    o = (options or FitOptions()).check()
    if ties is not None:
        ties = tuple(None if t is None else (float(t[0]), None if t[1] is None else float(t[1])) for t in ties)
        if len(ties) != len(o.centres) or (ties and ties[0] is not None):
            raise ValueError('ties: one entry per centre asked for (%d), the first None; got %r'
                             % (len(o.centres), ties))
    x, y = np.asarray(x, float), np.asarray(y, float)
    given = sigma is not None and np.any(np.asarray(sigma, float) > 0)
    s = noise_sigma(y, sigma)
    sel = np.isfinite(x) & np.isfinite(y) & np.isfinite(s)
    if o.x_range is not None:
        sel &= (x >= min(o.x_range)) & (x <= max(o.x_range))
    xx, yy, ss = x[sel], y[sel], s[sel]
    order = np.argsort(xx)
    xx, yy, ss = xx[order], yy[order], ss[order]
    step = float(np.median(np.diff(xx))) if len(xx) > 1 else 1.0
    empty = lambda msg, found=(): [FitResult([], np.zeros(0), 0.0, 1.0, float('nan'), (float('nan'),) * 2, 0, False,
                                             msg, o, list(found))]
    if len(xx) < 5:
        return empty('too few points to fit (%d)' % len(xx))
    found = find_peaks(xx, yy, ss, max_peaks=max(o.max_peaks, o.n_peaks, len(o.centres), 1),
                       min_prominence=o.min_prominence)
    if o.centres:
        seeds = []
        for c in o.centres:
            near = [d for d in found if abs(d['centre'] - c) < 3 * d['fwhm']]
            fw = o.fwhm or (near[0]['fwhm'] if near else 5 * step)
            k = int(np.argmin(np.abs(xx - c)))
            seeds.append(dict(centre=float(c), height=float(max(yy[k] - np.median(yy), 0.0)), fwhm=fw, prominence=0.0))
            if ties is not None and any(t is not None for t in ties):     # #739 (c): held at the first centre
                seeds[-1].update(anchor=len(seeds) == 1, tie=ties[len(seeds) - 1])
    else:
        n = o.n_peaks if o.n_peaks > 0 else o.max_peaks
        seeds = found[:n]
        if o.n_peaks > len(seeds):                      # asked for more than stand out: take the next maxima
            base = baseline(yy, max(len(yy) // 4, 9) | 1)
            ex = yy - base
            for k in np.argsort(ex)[::-1]:
                if len(seeds) >= o.n_peaks:
                    break
                if all(abs(xx[k] - d['centre']) > 3 * d['fwhm'] for d in seeds):
                    seeds.append(dict(centre=float(xx[k]), height=float(ex[k]), fwhm=o.fwhm or 5 * step,
                                      prominence=float(ex[k] / np.median(ss))))
    if not seeds:
        return empty('no peak stands %.1f sigma above the background (Fit options: lower the threshold, or give '
                     'the number of peaks or their centres)' % o.min_prominence, found)
    if o.fwhm:
        for d in seeds:
            d['fwhm'] = o.fwhm
    half = (lambda d: o.window) if o.window > 0 else (lambda d: max(3 * d['fwhm'], 6 * abs(step)))
    out = []
    for grp in _groups(seeds, half):
        lo = min(d['centre'] - half(d) for d in grp)
        hi = max(d['centre'] + half(d) for d in grp)
        w = (xx >= lo) & (xx <= hi)
        out.append(_fit_group(xx[w], yy[w], ss[w], given, grp, o, abs(step), multistart, scale_by_misfit))
        out[-1].found = found
    return out


HEIGHT_FLOOR = 1e-9         # × the largest |count| in the window: a fitted peak below it has no height (#407)
# The sum's grid of starts (``multistart``; LSS_Reader2 #441 and #446, the owner's rule of 2026-12-04): every free
# centre moved by each of START_CENTRES × the window's span from its seed, every free width set to each of
# START_WIDTHS × the span. On Fit lines' box (±2 detector widths, a span of 4 widths) that is the line asked for and
# half a detector width either side, at 0.25, 0.5, 1 and 2 detector widths. From each start of #446's cases (a line
# 1.4 × the detector's width at 1500 counts per spectrum, whose sum two narrow starts had put on a sub-channel spike)
# the fit reaches the line (docs/studies/sum_fit_choice/).
START_CENTRES = (0.0, -0.125, 0.125)
START_WIDTHS = (0.0625, 0.125, 0.25, 0.5)
# Results whose χ² (the total, not per degree of freedom) lies within this of the lowest are taken as one minimum
# reached from different starts (the optimiser stops within about 1e-6 of it): the first of them in the starts' order
# is kept, so that the last digits of the optimiser's path, which differ between CPUs, do not choose among them.
SAME_MINIMUM_CHI2 = 1e-3
# The sum's fits stop at this tolerance (curve_fit's ftol, xtol and gtol; their default 1e-8 elsewhere). Where the
# sum's χ² is flat in the width (a weak wide line), the default stops up to 7e-4 of the width short of the minimum,
# by an amount that differs between OpenBLAS kernels; at 1e-12 the widths of the study's 1733 series read from the
# sum's line agree within 3e-5 between three builds and kernels (docs/studies/sum_fit_choice/), for about a quarter
# more time.
SUM_FIT_TOL = 1e-12
# In a window of two or more peaks, each grid start of the sum stops at this many function evaluations (curve_fit's
# max_nfev; the seeds' start keeps its caps of 5000 and 20000). A grid start moves every centre by the same amount
# and sets every width alike, which can put two peaks on one line or a peak on a one-channel spike at the window's
# edge; the optimiser then creeps for thousands of evaluations, up to the cap of 20000, mostly to a minimum the other
# starts reached already or to one that is not ok (#650: in 20 draws of the two-line case of tests/test_peaks.py the
# start kept needed at most 50 evaluations, and starts that crept past 500 took 2/3 of the time). A start that reaches the cap
# did not converge and is left out, as any such start always was. In 180 synthetic sums of two and three lines (card
# s87, LSS_Reader2-private's EXAFS fit-lines trail) the start kept needed more than 500 in 4, each with a seeded line
# that had nothing under it: there the sum's minimum is a noise bump, which any change of the optimiser's path moves
# (an exact Jacobian in place of curve_fit's differences moved it in 13 of the 180), and against the known truth the
# readings are no worse (s87). A window of one peak keeps 20000: there the start kept needed up to 1009 of the
# sum-fit study's series, and creeping starts are rare.
GRID_MAX_NFEV_PEAKS = 500


def _fit_group(x, y, s, weighted, seeds, o, step, multistart=False, scale_by_misfit=False):
    """One group of peaks sharing a window. ``multistart`` (the sum of a series, ``fit_series``; the owner's rule of
    2026-12-04, LSS_Reader2 #441 and #446): with the widths free, the fit is started from the seeds as found, then
    from a fixed grid (``START_CENTRES`` × ``START_WIDTHS``, the order fixed), each grid start with the heights and
    background of the weighted linear fit of its shape, and fitted without the unweighted fit first (``solve``'s
    ``prefit``: a grid start is a linear optimum already). Every fit of the sum, the seeds' unweighted first fit
    too, stops at ``SUM_FIT_TOL``; that first fit may then reach its cap of 5000 evaluations (3 of 28 series in a
    probe of the review, 2026-12-05, no decision changed), and the seeds' weighted fit then starts from the seeds.
    Of the results that are ok (every peak with a height, its width inside its limits, its centre off the window's
    edge: the tests of the messages below), the lowest χ² is kept; results within ``SAME_MINIMUM_CHI2`` of it are
    one minimum, and the first in the starts' order is kept. Where no result is ok, the lowest χ² of all is
    reported, not ok.

    Why: a single start keeps whichever local minimum the optimiser's path reaches, and that path depends on the
    BLAS kernels the CPU selects (#407, #441). With no line the sum's χ² surface is a field of noise minima
    (sub-channel spikes, broad bumps); a clear line 1.4 × the detector's width was put on a spike by the two narrow starts of
    #407's rule and fell back, reading 46 % low (#446, 1 % of such series, on one machine and not on another). From
    a fixed grid the lowest ok χ² is the same minimum whichever path each start took. That minimum may be a noise
    bump: whether the sum's own shape is used is decided by Fit lines (``fluorescence.LINE_DELTA_CHI2``: the shape
    must beat the detector's width by a χ² of 25), not here.

    A seed with a ``tie`` (``fit``'s ``ties``: (offset, width ratio or None)) has no centre of its own: it sits at
    the anchor's centre (the seed of the first centre asked for) plus the offset, and, with the widths free and a
    ratio given, at the anchor's width times the ratio; its errors are the anchor's (times the ratio). Its centre and
    width are not tested against the window's edge or the width's limits (they are not fitted; the anchor's are).
    Where the anchor is not in this group, its ties are not applied."""
    from scipy.optimize import curve_fit
    powers = background_powers(o)
    nb = len(powers)
    npk = len(seeds)
    x0 = float(0.5 * (x.min() + x.max())) if len(x) else 0.0
    xs = float(max(0.5 * (x.max() - x.min()), 1e-300)) if len(x) else 1.0
    ia = next((k for k, d in enumerate(seeds) if d.get('anchor')), None)
    tie = [d.get('tie') if ia is not None and k != ia else None for k, d in enumerate(seeds)]
    free_c = [not o.fix_centres and t is None for t in tie]                   # a centre of its own, fitted
    free_w = [not o.fwhm and (t is None or t[1] is None) for t in tie]       # a width of its own, fitted
    nfree = sum(1 + fc + fw + (o.shape == 'pseudo-voigt') for fc, fw in zip(free_c, free_w)) + nb
    tied = any(t is not None for t in tie)
    if len(x) < nfree + 2:
        return FitResult([], np.zeros(0), x0, xs, float('nan'), (float(x.min()) if len(x) else float('nan'),
                         float(x.max()) if len(x) else float('nan')), len(x), False,
                         'too few points in the window (%d) for %d parameters' % (len(x), nfree), o)
    if not x.max() > x.min():                            # no range: polyfit and the fit would divide by 0
        return FitResult([], np.zeros(0), x0, 1.0, float('nan'), (float(x.min()), float(x.max())), len(x), False,
                         'no range: every point is at %g' % float(x.min()), o)
    u = (x - x0) / xs
    edge = np.r_[np.arange(min(3, len(x))), np.arange(max(len(x) - 3, 0), len(x))]
    if nb and powers == tuple(range(nb)):
        b0 = np.polyfit(u[edge], y[edge], min(nb - 1, 1))[::-1].tolist() + [0.0] * max(nb - 2, 0)
        b0 = b0[:nb]
    elif nb:                          # a set of terms: the constant and the slope among them from the window's edges
        low = [p for p in powers if p <= 1]
        lin = (np.linalg.lstsq(np.column_stack([u[edge] ** p for p in low]), y[edge], rcond=None)[0].tolist()
               if low else [])
        b0 = [float(lin[low.index(p)]) if p in low else 0.0 for p in powers]
    else:
        b0 = []
    span = float(x.max() - x.min())

    def unpack(p):
        i, pks = 0, []
        for d, fc, fwf in zip(seeds, free_c, free_w):
            h = p[i]; i += 1
            c = p[i] if fc else d['centre']
            i += 1 if fc else 0
            fw = p[i] if fwf else o.fwhm
            i += 1 if fwf else 0
            eta = p[i] if o.shape == 'pseudo-voigt' else (1.0 if o.shape == 'lorentzian' else 0.0)
            i += 1 if o.shape == 'pseudo-voigt' else 0
            pks.append((h, c, fw, eta))
        if tied:                                         # at the anchor's centre (and width) as tied
            ca, wa = pks[ia][1], pks[ia][2]
            pks = [q if t is None else (q[0], ca + t[0], q[2] if t[1] is None or o.fwhm else wa * t[1], q[3])
                   for q, t in zip(pks, tie)]
        return pks, np.asarray(p[i:])

    def model(xv, *p):
        pks, b = unpack(p)
        yv = np.polyval(_dense(b, powers)[::-1], (xv - x0) / xs) if len(b) else np.zeros_like(xv)
        for h, c, fw, eta in pks:
            yv = yv + h * _profile(xv, c, fw, eta, o.shape)
        return yv

    p0, lo, hi, hidx, widx, cidx = [], [], [], [], [], []
    pcols = []                       # each peak's columns of the parameters: (height, centre, width, η), None if not
    floor = HEIGHT_FLOOR * max(float(np.abs(y).max()), 1e-300)
    for d, fc, fwf in zip(seeds, free_c, free_w):
        cols = [len(p0), None, None, None]
        hidx.append(len(p0))
        p0.append(0.0); lo.append(0.0); hi.append(np.inf)      # the height: the linear fit's, below (#762)
        if fc:
            cidx.append(len(p0)); cols[1] = len(p0)
            p0.append(float(np.clip(d['centre'], x.min(), x.max())))
            lo.append(float(x.min())); hi.append(float(x.max()))
        if fwf:
            widx.append(len(p0)); cols[2] = len(p0)
            p0.append(float(np.clip(d['fwhm'], step, span))); lo.append(float(step) * 0.5); hi.append(span * 2)
        if o.shape == 'pseudo-voigt':
            cols[3] = len(p0)
            p0.append(0.5); lo.append(0.0); hi.append(1.0)
        pcols.append(cols)
    p0 += b0
    lo += [-np.inf] * nb
    hi += [np.inf] * nb

    def jac(xv, *p):
        """The model's exact derivatives by its parameters (#762: curve_fit's 2-point differences cost one more
        evaluation of the model per parameter at every step). A tied peak's centre is the anchor's plus the offset,
        and its width, with a ratio, the anchor's times the ratio, so its derivatives by them add to the anchor's
        columns; a centre or width held has none."""
        pks, _ = unpack(p)
        out = np.zeros((len(xv), len(p)))
        uu = (xv - x0) / xs
        for k, ((h, c, fw, eta), (ih, ic, iw, ie), t) in enumerate(zip(pks, pcols, tie)):
            prof, dc, dw, de = _profile_derivatives(xv, c, fw, eta, o.shape)
            out[:, ih] += prof
            jc = ic if t is None else pcols[ia][1]
            if jc is not None:
                out[:, jc] += h * dc
            if iw is not None:
                out[:, iw] += h * dw
            elif t is not None and t[1] is not None and not o.fwhm and pcols[ia][2] is not None:
                out[:, pcols[ia][2]] += h * dw * t[1]
            if ie is not None:
                out[:, ie] += h * de
        for j, k in enumerate(powers):
            out[:, len(p) - nb + j] = uu ** k
        return out

    def linear_start(q):
        """``q`` (centres and widths set) with the heights and the background the weighted linear least squares of
        its shape, a height below the floor raised to a millionth of the largest count so that the peak can grow.
        Every start has them, the seeds' too (#762): a height read off the counts less a background through the
        window's edges is about 0 for a weak line under a curved background, and the centre's step then follows
        the rounding of the derivatives."""
        pks, _ = unpack(q)
        cols = [_profile(x, c, w, eta, o.shape) for _, c, w, eta in pks] + [u ** k for k in powers]
        coef = np.linalg.lstsq(np.column_stack(cols) / s[:, None], y / s, rcond=None)[0]
        for k, i in enumerate(hidx):
            q[i] = float(max(coef[k], 1e-6 * max(float(np.abs(y).max()), 1e-300)))
        q[len(q) - nb:] = [float(v) for v in coef[npk:]]
        return q

    p0 = linear_start(p0)

    def solve(p0, prefit=True):
        """(popt, pcov, notes) from the start ``p0``, or (None, None, why) where no fit converged. ``prefit``: an
        unweighted fit first where the fit is weighted (the seeds' start; a grid start is a linear optimum already,
        and leaving the unweighted fit out there saves its evaluations, up to its cap of 5000 at ``SUM_FIT_TOL``).
        The tight tolerance applies to both fits of the sum: where the unweighted one reaches its cap, curve_fit
        raises, and the weighted fit starts from ``p0`` itself, as after any failure of that first fit. A grid start
        in a window of two or more peaks stops at ``GRID_MAX_NFEV_PEAKS`` evaluations (#650)."""
        notes, unw = [], None
        tight = dict(ftol=SUM_FIT_TOL, xtol=SUM_FIT_TOL, gtol=SUM_FIT_TOL) if multistart and widx else {}
        cap = GRID_MAX_NFEV_PEAKS if multistart and not prefit and npk > 1 else 20000   # a grid start (#650)
        if weighted and prefit:            # an unweighted fit first: a good start where the error bars span orders
            try:                           # of magnitude, and a fallback if the weighted fit does not converge
                unw = curve_fit(model, x, y, p0=p0, bounds=(lo, hi), x_scale='jac', max_nfev=5000, jac=jac,
                                **tight)
                p0 = unw[0]
            except (RuntimeError, ValueError):
                unw = None
        try:
            popt, pcov = curve_fit(model, x, y, p0=p0, sigma=s,
                                   absolute_sigma=bool(weighted) and not scale_by_misfit,
                                   bounds=(lo, hi), x_scale='jac', max_nfev=cap, jac=jac, **tight)
        except (RuntimeError, ValueError) as e:
            if unw is None:
                return None, None, 'the fit did not converge (%s)' % str(e).split('\n')[0][:80]
            popt, pcov = unw
            notes.append('the weighted fit did not converge: unweighted result, errors from the scatter')
        return popt, pcov, notes

    def chi2_of(popt):
        return float(np.sum(((y - model(x, *popt)) / s) ** 2) / max(len(x) - len(popt), 1))

    tol = 0.02 * span

    def start_at(shift, fw):
        """The grid's start: every free centre moved by ``shift`` (clipped to the window), every free width at
        ``fw``, and the heights and the background of that shape (``linear_start``)."""
        q = list(p0)
        for i in widx:
            q[i] = float(np.clip(fw, step, span))
        for ci in cidx:
            q[ci] = float(np.clip(q[ci] + shift, x.min(), x.max()))
        return linear_start(q)

    def ok_of(popt):
        """The fit below would be ok: every peak with a height, a width inside its limits, a centre off the edge of
        the window (the same tests as its messages)."""
        return not (any(popt[i] <= floor for i in hidx) or
                    any(popt[i] <= 0.51 * step or popt[i] >= 1.99 * span for i in widx) or
                    any(popt[i] - x.min() < tol or x.max() - popt[i] < tol for i in cidx))

    dof = max(len(x) - len(p0), 1)

    def best_of(got):
        """The lowest χ² of ``got``, the first in the starts' order within SAME_MINIMUM_CHI2 (total χ²) of it."""
        low = min(c[0] for c in got)
        return next(c for c in got if (c[0] - low) * dof <= SAME_MINIMUM_CHI2)

    starts = [(list(p0), True)]
    if multistart and widx:
        starts += [(start_at(dc * span, fw * span), False) for dc in (START_CENTRES if cidx else (0.0,))
                   for fw in START_WIDTHS]
    got = []
    for q, prefit in starts:
        popt, pcov, notes = solve(q, prefit)
        if popt is not None:
            got.append((chi2_of(popt), popt, pcov, notes))
    if multistart and widx and got:
        good = [c for c in got if ok_of(c[1])]
        got = good or got                          # the lowest χ² of the ok results; none ok: of all, not ok
    if not got:
        return FitResult([], np.zeros(0), x0, xs, float('nan'), (float(x.min()), float(x.max())), len(x), False,
                         notes, o)
    chi2, popt, pcov, notes = best_of(got)
    perr = np.sqrt(np.clip(np.diag(pcov), 0, None)) if np.all(np.isfinite(pcov)) else np.full(len(popt), np.nan)
    pks, b = unpack(popt)
    _, berr = unpack(perr)
    out, i, msgs, errs = [], 0, [], []
    for fc, fwf in zip(free_c, free_w):
        he = perr[i]; i += 1
        ce = 0.0
        if fc:
            ce = perr[i]; i += 1
        fe = 0.0
        if fwf:
            fe = perr[i]; i += 1
        if o.shape == 'pseudo-voigt':
            i += 1
        errs.append((he, ce, fe))
    for k, ((h, c, fw, eta), (he, ce, fe), t) in enumerate(zip(pks, errs, tie)):
        if t is not None:                  # tied: the anchor's errors (its width's times the ratio)
            ce = errs[ia][1]
            if t[1] is not None and not o.fwhm:
                fe = errs[ia][2] * t[1]
        area = _area(h, fw, eta, o.shape)
        ae = abs(area) * math.sqrt((he / h) ** 2 + (fe / fw) ** 2) if h > floor and fw > 0 else float('nan')
        out.append(Peak(float(c), float(ce), float(abs(fw)), float(fe), float(h), float(he), float(area), float(ae),
                        o.shape, float(eta)))
        tol = 0.02 * span
        if free_c[k] and (c - x.min() < tol or x.max() - c < tol):
            msgs.append('peak at %.5g is at the edge of its window' % c)
        if free_w[k] and (fw <= 0.51 * step or fw >= 1.99 * span):
            msgs.append('peak at %.5g has a width at its limit (%.3g)' % (c, fw))
        if h <= floor:                     # #407: a height of 5e-323 is none either
            msgs.append('peak at %.5g has no height' % c)
    out.sort(key=lambda p: -p.height)
    if weighted and not scale_by_misfit and chi2 > MISFIT_CHI2:
        notes.append('the model does not describe the data (chi2/dof %.3g): try another shape or background' % chi2)
    return FitResult(out, _dense(b, powers), x0, xs, chi2, (float(x.min()), float(x.max())), len(x), not msgs,
                     '; '.join(msgs + notes), o)


def fit_lines(energy, counts, lines, sigma=None, options=None):
    """Fluorescence lines at known energies ``lines`` (centres start there;
    ``options.fix_centres`` to keep them): ``fit`` with those centres."""
    o = replace(options or FitOptions(), centres=tuple(float(v) for v in lines), n_peaks=len(lines))
    return fit(energy, counts, sigma, o)


def line_index(result, centres=()):
    """Index in ``result.peaks`` of the line asked for: the peak nearest the
    first of ``centres`` (the element's line, placed first; F90), or the
    strongest (index 0) when no centre is given. None when nothing was
    fitted. ``fit_series`` keeps its results' peaks in its sum's order, so
    the same index serves every spectrum."""
    if not result.peaks:
        return None
    if not centres:
        return 0
    c = float(centres[0])
    return int(np.argmin([abs(p.centre - c) for p in result.peaks]))


WEIGHTS = ('poisson', 'data')


def _poisson_step(A, y, s, coef, iters=20, k=None, offset=None):
    """The per-spectrum linear fit by Poisson maximum likelihood (F90 P1,
    an option until the owner's study, 2026-11-24): least squares iterated with σ² = k·model, where
    k = σ²/y is the spectrum's own scale (τ/M for a normalised MCA
    spectrum). At convergence Σ (y/μ − 1) ∂μ/∂a = 0, the Poisson condition
    (W. Cash, ApJ 228, 939, 1979). Weights from the data, σ² ∝ y, give
    upward fluctuations less weight and pull low-count areas low (Neyman's
    χ²): −21 % at 90 counts, −5.8 % at 270 (C42). Returns (coef, σ used).

    A spectrum with no count and no σ to give its scale (``noise_sigma``'s placeholder) has no k of its own: it
    takes ``k`` (the caller's, e.g. the series') or 1 (raw counts), and the model is floored at one count per
    channel instead of a tenth, so no weight is infinite (#626: such a spectrum made the whole series' fit raise,
    "SVD did not converge").

    ``offset`` (LSS_Reader2 #739 step 7): counts per channel added to the model and not fitted (the per-element fit's
    held scatter or held background), or None: the model is A coef + offset, the fit A coef on y - offset."""
    pos = y > 0
    own = float(np.median(s[pos] ** 2 / y[pos])) if pos.any() else float(np.median(s) ** 2)
    if pos.any() or own > 1e-200:
        k = own
        floor = 0.1 * k                               # a tenth of a count: the model never weighs a channel infinitely
    else:
        k = float(k) if k is not None and k > 0 else 1.0
        floor = k                                     # no count at all: one count per channel
    r = y if offset is None else y - offset
    for _ in range(iters):
        mu = A @ coef if offset is None else A @ coef + offset
        sm = np.sqrt(k * np.maximum(mu, floor))
        new = np.linalg.lstsq(A / sm[:, None], r / sm, rcond=None)[0]
        done = np.allclose(new, coef, rtol=1e-10, atol=1e-12 * max(np.abs(coef).max(), 1e-300))
        coef = new
        if done:
            break
    mu = A @ coef if offset is None else A @ coef + offset
    return coef, np.sqrt(k * np.maximum(mu, floor))


def series_columns(x, shape_peaks, x0, xs, powers):
    """Fit lines' per-spectrum columns (``fit_series``; LSS_Reader2 #739 step 7, shared with the per-element fit's
    linear points): each peak's profile of unit height (``_profile``) at its centre and FWHM, in the order given
    (``shape_peaks``: anything with ``centre``, ``fwhm``, ``eta`` and ``shape``), then the background's u**j over
    ``powers``, u = (x - x0) / xs."""
    u = (x - x0) / xs
    return [_profile(x, p.centre, p.fwhm, p.eta, p.shape) for p in shape_peaks] + [u ** j for j in powers]


def solve_linear(A, y, sigma=None, weights='poisson', offset=None):
    """Fit lines' per-spectrum linear fit (``fit_series``; LSS_Reader2 #739 step 7: the per-element fit solves its
    linear points with it too, so that rung 0 through it is Fit lines' fit, bit for bit). ``A``: the columns; ``y``:
    the spectrum; ``sigma``: its sigma, or None; ``offset``: counts per channel added to the model and not fitted, or
    None. A start by least squares on ``noise_sigma``'s sigma; then, with sigma given and ``weights`` 'poisson',
    Poisson maximum likelihood (``_poisson_step``); 'data' stays least squares on sigma. Without sigma the fit is
    unweighted and its errors are scaled by the residual (LSS_Reader2 #799 lists it). Returns (coefficients,
    covariance, chi2/dof, errors)."""
    s = noise_sigma(y, sigma)
    r = y if offset is None else y - offset
    Aw = A / s[:, None]
    coef, *_ = np.linalg.lstsq(Aw, r / s, rcond=None)
    if sigma is not None and weights == 'poisson':
        coef, s = _poisson_step(A, y, s, coef, offset=offset)
        Aw = A / s[:, None]
    cov = np.linalg.pinv(Aw.T @ Aw)
    dof = max(len(y) - A.shape[1], 1)
    mu = A @ coef if offset is None else A @ coef + offset
    chi2 = float(np.sum(((y - mu) / s) ** 2) / dof)
    err = np.sqrt(np.clip(np.diag(cov), 0, None))
    if sigma is None:                                     # unweighted: scale errors by the residual
        err = err * math.sqrt(chi2)
    return coef, cov, chi2, err


def fit_series(x, spectra, sigmas=None, options=None, weights='poisson', templates=None, template_scale=0.0,
               progress=None, reference=None, on_fit=None, references=None, ties=None):
    """A series of spectra with the same lines (MCA, EXAFS, XFNTR): the sum
    of all spectra is fitted (``fit``) for the centres, widths and shape;
    each spectrum is then fitted with those fixed, its heights and
    background linear. Each spectrum's peaks carry the sum's centres and
    widths with the sum's errors (#627: they read 0.0 until 2026-12-17, as if
    the held values were exact): each spectrum is fitted with them, and they
    are known that well. A centre held by ``options.fix_centres`` (Fit lines'
    fallback: the asked energy) was never fitted: its error is nan. With σ given, ``weights`` 'poisson' (the default
    since 2026-11-24, rule 12: study B, COMPARISONS C47) fits each spectrum
    by Poisson maximum likelihood (``_poisson_step``; F90 P1); 'data' is
    least squares weighted by the given σ (before; it reads a weak line low
    by about 19 counts, −19/N). Without σ the fit is unweighted, errors scaled
    by the residual, either way. Returns (the sum's FitResult, [FitResult
    per spectrum]).

    ``templates`` (one array on ``x`` per spectrum, or None): a shape of known
    form but unknown size under the lines, such as the Si escape of the
    scatter (``fluorescence.escape_template``, #261). The sum's fit sees the
    sum less ``template_scale`` × the summed templates; each spectrum's fit
    gets its template as one more free linear term beside the background (its
    size is not returned).

    ``reference`` (a ``FitResult``, or None): the shape given instead of fitted on the sum: its peaks' centres,
    widths and shapes, its ``window``, ``x0`` and ``xs`` (the background's scale) are used as they are. The sum
    is then fitted linearly like each spectrum (heights of either sign: nothing bounds them), and that fit is
    returned as the sum's, with ``reference.message`` (#407: Fit lines' fallback at the detector's width).

    ``references`` (one ``FitResult`` per spectrum, or None; LSS_Reader2 #739, width law C): with ``reference``,
    each spectrum is fitted at its own shape given (its peaks' centres, widths and shapes; the window, ``x0`` and
    ``xs`` stay ``reference``'s), the sum at ``reference``'s: Fit lines' fallback with each point's width at its own
    rate. None: every spectrum at the sum's shape, as before.

    ``progress`` (an ``lss_core.progress.Progress``, #398): started with one unit for the sum's fit and one per
    spectrum, stepped as each is done; ``Cancelled`` is raised between spectra once it is cancelled.

    ``on_fit`` (a function, or None): called as ``on_fit(k, fit)`` with spectrum ``k``'s ``FitResult`` as soon as it
    is made, for a window that draws each fit as it comes in (LSS_Reader2's Fit lines, 2026-12-08). The result
    does not depend on it.

    ``ties`` (``fit``'s, for the sum's fit; LSS_Reader2 #739 (c)): peaks held at the first centre's fitted centre plus
    an offset (and its width times a ratio), the family's groups in Fit lines' Sum, so that a weak group cannot
    leave its energy for the line's (card s112); None, the default, leaves every centre its own.

    A spectrum with no count in the window (an aborted point, a dead element) is not fitted (#626: it made the
    whole series' fit raise): its heights and background are 0, and each line's area error is one count: the
    series' count scale k = σ²/y (the median over the spectra with counts; 1 without σ) times the channel width,
    since an area is a height times ``x``. One count is the window sum's rule for an empty box, and near the
    Poisson likelihood's 68 % limit for no counts (1.15). Its message says so; the other spectra's fits do not
    change.

    Each spectrum's columns are ``series_columns`` and its fit ``solve_linear`` (LSS_Reader2 #739 step 7: the
    per-element fit solves its linear points with the same two, so that rung 0 through it is this fit, bit for bit)."""
    from ._deps import ensure
    if weights not in WEIGHTS:
        raise ValueError('weights %r: use one of %s' % (weights, ', '.join(WEIGHTS)))
    if references is not None and (reference is None or len(references) != len(spectra)):
        raise ValueError('references: one shape per spectrum, with reference given')
    o = (options or FitOptions()).check()
    Y = np.asarray(spectra, float)
    S = None if sigmas is None else np.asarray(sigmas, float)
    T = None if templates is None else np.asarray(templates, float)
    tot = Y.sum(axis=0)
    if T is not None and template_scale:
        tot = tot - template_scale * T.sum(axis=0)
    st = None if S is None else np.sqrt(np.sum(S ** 2, axis=0))
    prog = ensure(progress)
    prog.start(len(Y) + 1, 'Line fits')
    if reference is None:
        ref = fit(x, tot, st, o, multistart=True, ties=ties)    # #407: the sum's minimum, not the optimiser's path
        prog.step()
        if not ref.ok or not ref.peaks:
            return ref, []
    else:
        ref = reference
    x = np.asarray(x, float)
    lo, hi = ref.window
    w = (x >= lo) & (x <= hi) & np.isfinite(x)
    xw = x[w]
    powers = background_powers(o)
    nb = len(powers)
    A0 = np.column_stack(series_columns(xw, ref.peaks, ref.x0, ref.xs, powers))
    poisson = S is not None and weights == 'poisson'
    scale = []

    def count_scale():
        """The series' count scale k = σ²/y: the median over the spectra with counts of each one's median over its
        channels with counts; 1 without σ (#626)."""
        if not scale:
            ks = []
            if S is not None:
                for yk, sk in zip(Y, S):
                    pos = (yk[w] > 0) & np.isfinite(sk[w]) & (sk[w] > 0)
                    if pos.any():
                        ks.append(float(np.median(sk[w][pos] ** 2 / yk[w][pos])))
            scale.append(float(np.median(ks)) if ks else 1.0)
        return scale[0]

    def errs(p):
        """A spectrum's centre and width errors: the sum's, whose centre and width it is fitted with (#627); a
        centre the fit holds (``fix_centres``) was never fitted, so nan, never an exact 0.0."""
        return (float('nan') if o.fix_centres else p.centre_err), p.fwhm_err

    def empty(label, pks):
        one = count_scale() * (float(np.median(np.abs(np.diff(xw)))) if len(xw) > 1 else 1.0)  # one count, as area
        pk = []
        for p in pks:
            unit = abs(_area(1.0, p.fwhm, p.eta, p.shape))
            pk.append(Peak(p.centre, errs(p)[0], p.fwhm, errs(p)[1], 0.0, one / unit if unit > 0 else float('nan'),
                           0.0, one, p.shape, p.eta))
        return FitResult(pk, _dense(np.zeros(nb), powers), ref.x0, ref.xs, 0.0, ref.window, int(w.sum()), True,
                         label + "; no count in the window: heights 0, each area's error one count", o)

    def linear(yk, sk, tk, label, pks=None, a0=None):
        pks = ref.peaks if pks is None else pks           # the shape given for this spectrum, else the sum's
        a0 = A0 if a0 is None else a0
        if not np.any(yk):                                # #626: nothing counted, nothing to fit
            return empty(label, pks)
        A = a0
        if tk is not None and np.any(np.abs(tk) > 0):
            A = np.column_stack([a0, tk])
        coef, cov, chi2, err = solve_linear(A, yk, sk, weights)     # #739 step 7: shared with the per-element fit
        pk = []
        for j, p in enumerate(pks):
            h, he = float(coef[j]), float(err[j])
            pk.append(Peak(p.centre, errs(p)[0], p.fwhm, errs(p)[1], h, he, _area(h, p.fwhm, p.eta, p.shape),
                           abs(_area(he, p.fwhm, p.eta, p.shape)), p.shape, p.eta))
        return FitResult(pk, _dense(coef[len(pks):len(pks) + nb], powers), ref.x0, ref.xs, chi2, ref.window,
                         int(w.sum()), True, label + ('; Poisson weights' if poisson else ''), o)

    given = 'given' if reference is not None else 'from the sum of %d spectra' % len(Y)
    if reference is not None:                          # the sum, with the shape given: its heights linear too
        ts = None if T is None else T.sum(axis=0)[w]
        ref = linear(tot[w], None if st is None else st[w], ts, reference.message or 'centres and widths given')
        ref = replace(ref, message=reference.message, found=list(reference.found))
        prog.step()
    out = []
    for k in range(len(Y)):
        prog.step()
        pks = a0 = None
        if references is not None:                     # width law C: this spectrum's own shape
            pks = references[k].peaks
            a0 = np.column_stack(series_columns(xw, pks, ref.x0, ref.xs, powers))
        out.append(linear(Y[k][w], None if S is None else S[k][w], None if T is None else T[k][w],
                          'centres and widths %s' % given, pks, a0))
        if on_fit is not None:
            on_fit(k, out[-1])
    return ref, out


# ---- edges and plateaus: alignment scans, half-cuts (owner, 2026-11-21; F22a, F43) ----

def _step(x, c, fwhm):
    """Rising unit step whose derivative is a Gaussian of this FWHM (an
    error function): a half-cut through a Gaussian beam."""
    from scipy.special import erf
    return 0.5 * (1 + erf((x - c) / (max(abs(fwhm), 1e-300) / _G * math.sqrt(2))))


# Evaluations allowed to the final edge or box fit. Converged fits on the NX
# school scans used at most 166 (2026-11-23); a box fitted to a Gaussian (any
# alignment peak) cannot converge, and the former 20000 took 9.5 s for
# 21 points on every plot of such a scan before failing all the same.
SHAPE_FIT_MAX_NFEV = 2000


def _shape_fit(x, y, s, weighted, model, p0, lo, hi, kind, unpack, background_n):
    """Shared least squares for edges and boxes; ``unpack`` turns the fitted
    parameters (and their errors) into (Peak, background)."""
    from scipy.optimize import curve_fit
    try:
        if weighted:
            try:
                p0 = curve_fit(model, x, y, p0=p0, bounds=(lo, hi), x_scale='jac', max_nfev=5000)[0]
            except (RuntimeError, ValueError):
                pass
        popt, pcov = curve_fit(model, x, y, p0=p0, sigma=s, absolute_sigma=bool(weighted), bounds=(lo, hi),
                               x_scale='jac', max_nfev=SHAPE_FIT_MAX_NFEV)
    except (RuntimeError, ValueError) as e:
        return None, 'the %s fit did not converge (%s)' % (kind, str(e).split('\n')[0][:60])
    perr = np.sqrt(np.clip(np.diag(pcov), 0, None)) if np.all(np.isfinite(pcov)) else np.full(len(popt), np.nan)
    dof = max(len(x) - len(popt), 1)
    rss = float(np.sum(((y - model(x, *popt)) / s) ** 2))
    pk, b = unpack(popt, perr)
    return (pk, b, rss / dof, rss, len(popt)), ''


def fit_edge(x, y, sigma=None, background='linear'):
    """One step, rising or falling (a half-cut, a knife edge, a slit
    blade): returns a FitResult whose one Peak has ``centre`` (the edge),
    ``fwhm`` (the width of the edge: for a half-cut through a Gaussian beam,
    the beam's FWHM in x units) and ``height`` (the step, signed); shape
    'edge'."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    weighted = sigma is not None and np.any(np.asarray(sigma, float) > 0)
    s = noise_sigma(y, sigma)
    o = np.argsort(x)
    x, y, s = x[o], y[o], s[o]
    nb = BACKGROUNDS[background] + 1
    x0, xs = float(0.5 * (x.min() + x.max())), float(max(0.5 * (x.max() - x.min()), 1e-300))
    if len(x) < nb + 5:
        return FitResult([], np.zeros(0), x0, xs, float('nan'), (float(x.min()), float(x.max())), len(x), False,
                         'too few points for an edge', FitOptions(background=background))
    ys = np.convolve(y, np.ones(3) / 3, 'same')
    g = np.gradient(ys[1:-1], x[1:-1])
    k = int(np.argmax(np.abs(g))) + 1
    step = float(np.median(np.diff(x)))
    n4 = max(len(y) // 4, 2)
    h0 = float(np.mean(y[-n4:]) - np.mean(y[:n4]))
    w0 = max(abs(h0 / g[k - 1]) * 0.94 if g[k - 1] else 3 * step, 2 * step)
    b0 = [float(np.mean(y[:n4]))] + [0.0] * (nb - 1) if nb else []

    def model(xv, c, w, h, *b):
        bg = np.polyval(np.asarray(b)[::-1], (xv - x0) / xs) if b else 0.0
        return bg + h * _step(xv, c, w)

    span = float(x.max() - x.min())

    def unpack(p, e):
        return (Peak(float(p[0]), float(e[0]), float(abs(p[1])), float(e[1]), float(p[2]), float(e[2]), float('nan'),
                     float('nan'), 'edge'), np.asarray(p[3:], float))
    r, msg = _shape_fit(x, y, s, weighted, model, [float(x[k]), w0, h0] + b0,
                        [float(x.min()), 0.3 * step, -np.inf] + [-np.inf] * nb,
                        [float(x.max()), 2 * span, np.inf] + [np.inf] * nb, 'edge', unpack, nb)
    if r is None:
        return FitResult([], np.zeros(0), x0, xs, float('nan'), (float(x.min()), float(x.max())), len(x), False, msg,
                         FitOptions(background=background))
    pk, b, chi2, rss, npar = r
    res = FitResult([pk], b, x0, xs, chi2, (float(x.min()), float(x.max())), len(x), True, '',
                    FitOptions(background=background))
    res.model = lambda xv, _p=pk, _r=res: _r.background_at(xv) + _p.height * _step(np.asarray(xv, float), _p.centre, _p.fwhm)
    res.kind, res.rss, res.npar = 'edge', rss, npar
    return res


def fit_box(x, y, sigma=None, background='linear'):
    """A plateau between two edges (a slit scan, a box-shaped beam):
    ``centre`` the midpoint, ``fwhm`` the distance between the edges,
    ``height`` the plateau; ``edges`` on the result: ((centre, width) of
    the rising edge, (centre, width) of the falling one)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    weighted = sigma is not None and np.any(np.asarray(sigma, float) > 0)
    s = noise_sigma(y, sigma)
    o = np.argsort(x)
    x, y, s = x[o], y[o], s[o]
    nb = BACKGROUNDS[background] + 1
    x0, xs = float(0.5 * (x.min() + x.max())), float(max(0.5 * (x.max() - x.min()), 1e-300))
    fail = lambda msg: FitResult([], np.zeros(0), x0, xs, float('nan'), (float(x.min()), float(x.max())), len(x),
                                 False, msg, FitOptions(background=background))
    if len(x) < nb + 7:
        return fail('too few points for a box')
    step = float(np.median(np.diff(x)))
    span = float(x.max() - x.min())
    base = float(np.median(np.r_[y[:2], y[-2:]]))
    top = float(np.max(y))
    above = np.flatnonzero(y > base + 0.5 * (top - base))
    c1, c2 = (float(x[above[0]]), float(x[above[-1]])) if len(above) >= 2 else (x0 - xs / 2, x0 + xs / 2)
    b0 = [base] + [0.0] * (nb - 1) if nb else []
    edges = []

    def model(xv, a, b_, w1, w2, h, *bb):
        bg = np.polyval(np.asarray(bb)[::-1], (xv - x0) / xs) if bb else 0.0
        return bg + h * (_step(xv, a, w1) - _step(xv, b_, w2))

    def unpack(p, e):
        (a, wa), (b_, wb) = sorted(((p[0], abs(p[2])), (p[1], abs(p[3]))))
        edges[:] = [(float(a), float(wa)), (float(b_), float(wb))]
        # xrf-fitbench #33: a fit that ends with its rising edge above its falling one (p[0] > p[1]) draws a
        # plateau of -h between the sorted edges, so the box's height is -h there: the reported height, its area
        # and the model below then follow the fitted curve
        h = float(p[4]) if p[0] <= p[1] else -float(p[4])
        return (Peak(float(0.5 * (a + b_)), float(0.5 * math.hypot(e[0], e[1])), float(b_ - a),
                     float(math.hypot(e[0], e[1])), h, float(e[4]), float(h * (b_ - a)), float('nan'),
                     'box'), np.asarray(p[5:], float))
    r, msg = _shape_fit(x, y, s, weighted, model, [c1, c2, 2 * step, 2 * step, top - base] + b0,
                        [float(x.min()), float(x.min()), 0.3 * step, 0.3 * step, -np.inf] + [-np.inf] * nb,
                        [float(x.max()), float(x.max()), span, span, np.inf] + [np.inf] * nb, 'box', unpack, nb)
    if r is None:
        return fail(msg)
    pk, b, chi2, rss, npar = r
    res = FitResult([pk], b, x0, xs, chi2, (float(x.min()), float(x.max())), len(x), True, '',
                    FitOptions(background=background))
    (a, wa), (b_, wb) = edges
    res.model = lambda xv: res.background_at(xv) + pk.height * (_step(np.asarray(xv, float), a, wa) -
                                                                 _step(np.asarray(xv, float), b_, wb))
    res.kind, res.rss, res.npar, res.edges = 'box', rss, npar, tuple(edges)
    return res


# A scan whose background alone fits it this well (χ² p-value above FLAT_P)
# shows no peak, edge or plateau, and fit_scan does not look for one. 0.05:
# a feature needs only weak evidence (5 %) to be fitted; 95 % of truly flat
# scans skip the fits (owner, 2026-11-23; OUTPUT_DECISIONS).
FLAT_P = 0.05


def is_flat(x, y, s, background='linear'):
    """(flat, χ², dof) of the background polynomial alone, fitted by
    weighted linear least squares to (x, y) with errors ``s``; ``flat``
    when its χ² p-value exceeds FLAT_P. Too few points: never flat."""
    from scipy.stats import chi2 as chi2_dist
    x, y, s = np.asarray(x, float), np.asarray(y, float), np.asarray(s, float)
    order = BACKGROUNDS[background]
    dof = len(x) - (order + 1)
    good = np.isfinite(x) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    if dof < 3 or not good.all():
        return False, float('nan'), max(dof, 1)
    if order < 0:
        r = y / s
    else:
        x0, xs = 0.5 * (x.min() + x.max()), max(0.5 * (x.max() - x.min()), 1e-300)
        u = (x - x0) / xs
        A = np.vander(u, order + 1, increasing=True) / s[:, None]
        coef = np.linalg.lstsq(A, y / s, rcond=None)[0]
        r = y / s - A @ coef
    chi2 = float(np.sum(r ** 2))
    return bool(chi2_dist.sf(chi2, dof) > FLAT_P), chi2, dof


# Sample-height scans (owner, 2026-11-23): "not a tough scan to do, we always
# get good signal, and the FWHM is always greater than 20 microns". sh is in
# mm (NX school: 8 µm steps, fitted widths 47-82 µm).
HEIGHT_SCAN_MIN_FWHM = 0.020
# (highest - lowest) / lowest of the 3-point smoothed curve: the NX school
# height scans give 7-10, the stopped scan 4 (noise) 0.6.
HEIGHT_SCAN_MIN_SIGNAL_TO_BACKGROUND = 2.0


def is_height_scan(command):
    """True for a sample-height scan: ascan, a2scan, dscan or d2scan whose
    first motor is sh, over a range (start != end). ``command`` with or
    without its leading '#S n'."""
    w = str(command).split()
    if w and w[0] == '#S':
        w = w[2:]
    return len(w) > 3 and w[0] in ('ascan', 'a2scan', 'dscan', 'd2scan') and w[1] == 'sh' and w[2] != w[3]


def height_scan_options():
    """The keyword arguments of fit_scan for a sample-height scan."""
    return dict(min_fwhm=HEIGHT_SCAN_MIN_FWHM, min_signal_to_background=HEIGHT_SCAN_MIN_SIGNAL_TO_BACKGROUND)


def signal_to_background(y):
    """(highest - lowest) / lowest of y smoothed over 3 points: a peak, a
    plateau and an edge alike, and one spike does not count. Infinite when
    the lowest level is not positive (background-subtracted data)."""
    y = np.asarray(y, float)
    ys = np.convolve(y, np.ones(3) / 3, 'valid') if len(y) >= 3 else y
    lo, hi = float(np.min(ys)), float(np.max(ys))
    return (hi - lo) / lo if lo > 0 else float('inf')


def fit_scan(x, y, sigma=None, background='linear', min_fwhm=None, min_signal_to_background=None):
    """The shape of an alignment or half-cut scan: a peak (Gaussian), an
    edge (``fit_edge``) or a box (``fit_box``), whichever the data support
    best by the Akaike criterion (χ² + 2 × parameters); returns the
    FitResult with ``kind`` 'peak', 'edge' or 'box' and ``candidates``
    (kind → FitResult) for the others. Replaces the window's tanh box model
    (P9), which reported 0.406 for a Gaussian of FWHM 0.471.

    A scan whose points all sit at one position (a burn recorded as a
    zero-range ascan) is not fitted: ``kind`` 'no range'.

    A scan with no structure above its noise (``is_flat``: the background
    alone fits it, χ² p-value above FLAT_P) is not fitted: ``kind`` 'flat',
    ``ok`` False (owner, 2026-11-23: no point hammering a flat noisy line
    with fits).

    ``min_signal_to_background``: below it (``signal_to_background``) the
    scan is not fitted either, ``kind`` 'weak'. ``min_fwhm``: shapes
    narrower than this (in x units) are dropped as implausible. The window
    passes both for sample-height scans (``height_scan_options``)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) and not np.nanmax(x) > np.nanmin(x):       # every point at one position (e.g. a burn as a 0-range ascan)
        res = FitResult([], np.zeros(0), float(np.nanmin(x)), 1.0, float('nan'),
                        (float(np.nanmin(x)), float(np.nanmax(x))), len(x), False,
                        'no range: every point is at %g, so there is no shape to fit' % float(np.nanmin(x)),
                        FitOptions(background=background))
        res.kind, res.rss, res.npar, res.candidates = 'no range', float('nan'), 0, {}
        return res
    weighted = sigma is not None and np.any(np.asarray(sigma, float) > 0)
    s = noise_sigma(y, sigma)
    flat, chi2, dof = is_flat(x, y, s, background)
    if flat:
        res = FitResult([], np.zeros(0), 0.0, 1.0, chi2 / dof, (float(np.nanmin(x)), float(np.nanmax(x))), len(x),
                        False, 'flat: the %s background alone fits it (χ²/dof %.2f)' % (background, chi2 / dof),
                        FitOptions(background=background))
        res.kind, res.rss, res.npar, res.candidates = 'flat', chi2, BACKGROUNDS[background] + 1, {}
        return res
    if min_signal_to_background is not None:
        sb = signal_to_background(y)
        if not sb >= min_signal_to_background:
            res = FitResult([], np.zeros(0), 0.0, 1.0, float('nan'), (float(np.nanmin(x)), float(np.nanmax(x))),
                            len(x), False, 'weak: signal/background %.2g, below %g' % (sb, min_signal_to_background),
                            FitOptions(background=background))
            res.kind, res.rss, res.npar, res.candidates = 'weak', float('nan'), 0, {}
            return res
    out = {}
    span = float(np.nanmax(x) - np.nanmin(x)) if len(x) else 1.0
    pk = fit(x, y, sigma, FitOptions(n_peaks=1, background=background, window=span, min_prominence=3.0))
    if pk.peaks:
        r = (y - pk.model(x)) / s
        pk.kind, pk.rss, pk.npar = 'peak', float(np.sum(r ** 2)), 3 + BACKGROUNDS[background] + 1
        out['peak'] = pk
    for kind, f in (('edge', fit_edge), ('box', fit_box)):
        r = f(x, y, sigma, background)
        if r.ok:
            out[kind] = r
    if min_fwhm is not None:
        out = {k: r for k, r in out.items() if r.peaks and r.peaks[0].fwhm >= min_fwhm}
    if not out:
        return FitResult([], np.zeros(0), 0.0, 1.0, float('nan'), (float('nan'),) * 2, len(x), False,
                         'no peak, edge or plateau could be fitted' +
                         ('' if min_fwhm is None else ' wider than %g' % min_fwhm), FitOptions(background=background))
    n = len(x)

    def aic(r):
        if weighted:
            return r.rss + 2 * r.npar
        return n * math.log(max(r.rss, 1e-300) / n) + 2 * r.npar
    best = min(out.values(), key=aic)
    best.candidates = out
    return best


def options_to_dict(o):
    """FitOptions as a plain dict (for preferences and the workbook)."""
    from dataclasses import asdict
    d = asdict(o)
    d['x_range'] = None if o.x_range is None else list(o.x_range)
    d['centres'] = list(o.centres)
    d['terms'] = None if o.terms is None else list(o.terms)
    return d


def options_from_dict(d, default=None):
    """FitOptions from a stored dict; unknown keys and bad values fall back
    to ``default`` (or the module's defaults)."""
    from dataclasses import fields
    base = default or FitOptions()
    kw = {}
    names = {f.name for f in fields(FitOptions)}
    for k, v in (d or {}).items():
        if k not in names:
            continue
        if k == 'x_range':
            v = None if v in (None, [], ()) else tuple(float(t) for t in v)[:2]
        elif k == 'centres':
            v = tuple(float(t) for t in (v or ()))
        elif k == 'terms':                    # None: the background's whole order; a bad set: the default's
            if v is not None:
                if not _good_terms(v):
                    continue
                v = tuple(v)
        else:
            ref = getattr(base, k)
            try:
                v = type(ref)(v) if not isinstance(ref, bool) else bool(v)
            except (TypeError, ValueError):
                continue
        kw[k] = v
    try:
        return replace(base, **kw).check()
    except ValueError:
        return base


# ---------------------------------------------------------------- sample-height scans: the super-Gaussian (F78)
#
# Owner, 2026-11-23 (F78): a usable sample-height scan is wide (FWHM of about
# 65 µm and more; up to about 110 µm in the 89 mm trough) and "more squashed
# than a gaussian", flat-topped; one well described by a Gaussian may be
# unusable. The scan is the surface curvature convolved with the beam profile
# in the reflected-beam ROI. The shape used to say so is the super-Gaussian
# (higher-order Gaussian, the generalised normal distribution's shape):
#
#     I(h) = A exp(−|(h − h0)/w|^p) + b,  FWHM = 2 w (ln 2)^(1/p)
#
# p = 2 is a Gaussian, larger p flatter (p → ∞ a box). References (from
# memory, not rechecked): Nadarajah, "A generalized normal distribution",
# J. Appl. Stat. 32, 685 (2005), doi:10.1080/02664760500079464; the
# "super-Gaussian" form of flat-top laser beams, e.g. Shealy and Hoffnagle,
# Appl. Opt. 45, 5118 (2006). The research behind this (NX school sh scans 5,
# 10, 13: FWHM 81-82 µm, p 3.4-3.5, a Gaussian's χ² ten times worse) is in
# docs/gui/timeline/research.md section 2. The verdict thresholds are the
# owner's to give: this reports numbers, not a verdict.

SUPER_P_START = (2.0, 4.0)       # starting exponents; the better fit is kept
SUPER_P_BOUNDS = (0.8, 20.0)
NO_BEAM_SIGMA = 10.0             # the peak must stand this many σ above the edges


def super_gaussian(x, height, centre, w, p, background):
    """height · exp(−|(x − centre)/w|^p) + background."""
    x = np.asarray(x, float)
    return height * np.exp(-np.abs((x - centre) / w) ** p) + background


def super_gaussian_fwhm(w, p):
    return 2.0 * w * math.log(2.0) ** (1.0 / p)


@dataclass
class SuperGaussianFit:
    """A super-Gaussian fitted to a sample-height scan. ``ok`` False with a
    ``message`` when the scan holds no reflected beam or the fit failed.
    ``gaussian_chi2_dof``: the same data fitted with p fixed at 2, for
    comparison (much larger than ``chi2_dof``: the scan is flatter than a
    Gaussian)."""
    ok: bool
    message: str = ''
    centre: float = math.nan
    centre_err: float = math.nan
    fwhm: float = math.nan
    fwhm_err: float = math.nan
    p: float = math.nan
    p_err: float = math.nan
    height: float = math.nan
    background: float = math.nan
    chi2_dof: float = math.nan
    gaussian_chi2_dof: float = math.nan
    points: int = 0
    params: np.ndarray = None       # height, centre, w, p, background
    cov: np.ndarray = None

    def model(self, x):
        if self.params is None:
            return np.full(np.shape(x), np.nan)
        return super_gaussian(x, *self.params)

    def summary(self, unit='', scale=1.0):
        """'FWHM 81.1 ± 0.6 µm, p 3.38 ± 0.08 (Gaussian χ²/dof 28.0 against 3.1)'."""
        if not self.ok:
            return self.message
        return ('FWHM %.4g ± %.2g%s, p %.3g ± %.2g (χ²/dof %.3g; Gaussian %.3g)'
                % (self.fwhm * scale, self.fwhm_err * scale, (' ' + unit) if unit else '', self.p, self.p_err,
                   self.chi2_dof, self.gaussian_chi2_dof))


def fit_super_gaussian(x, counts, monitor=None, sigma=None):
    """Fit I = A exp(−|(h − h0)/w|^p) + b to a sample-height scan.

    ``counts``: the detector's ROI counts per point; ``monitor``: the
    monitor per point (the values are counts/monitor scaled by the mean
    monitor, with Poisson errors √max(counts, 1) on the same scale), or
    None to fit ``counts`` as they are with ``sigma`` (default √max(y, 1)).
    The fit starts at p = 2 and p = 4 and keeps the better χ². Refused
    (ok False) with fewer than 7 points, or when no reflected beam is there:
    the peak less than NO_BEAM_SIGMA σ above the median of the two first and
    two last points, or fewer than 3 points above half the peak (an aborted
    scan without beam "fitted" p = 20 ± 760 without this guard, research §2).
    """
    from scipy.optimize import curve_fit
    x = np.asarray(x, float)
    c = np.asarray(counts, float)
    if monitor is not None:
        m = np.asarray(monitor, float)
        scale = float(np.mean(m))
        y = c / m * scale
        s = np.sqrt(np.maximum(c, 1.0)) / m * scale
    else:
        y = c
        s = np.sqrt(np.maximum(np.abs(c), 1.0)) if sigma is None else np.asarray(sigma, float) * np.ones_like(c)
    good = np.isfinite(x) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    x, y, s = x[good], y[good], s[good]
    n = len(x)
    if n < 7:
        return SuperGaussianFit(False, 'too few points (%d)' % n, points=n)
    order = np.argsort(x)
    x, y, s = x[order], y[order], s[order]
    b0 = float(np.median(np.r_[y[:2], y[-2:]]))
    a0 = float(y.max() - b0)
    edge_sigma = float(np.median(np.r_[s[:2], s[-2:]]))
    if a0 < NO_BEAM_SIGMA * max(edge_sigma, 1e-300) or np.sum(y > b0 + a0 / 2) < 3:
        return SuperGaussianFit(False, 'no reflected beam (the peak is not %g σ above the edges)' % NO_BEAM_SIGMA,
                                points=n)
    wts = np.clip(y - b0, 0, None)
    h0 = float(np.sum(x * wts) / np.sum(wts))
    half = x[y > b0 + a0 / 2]
    w0 = max((half.max() - half.min()) / 2, float(np.min(np.diff(x))) if n > 1 else 1.0)
    span = float(np.ptp(x))
    lo = [0.0, float(x.min()), span * 1e-6, SUPER_P_BOUNDS[0], -np.inf]
    hi = [np.inf, float(x.max()), span, SUPER_P_BOUNDS[1], np.inf]
    best = None
    for p0 in SUPER_P_START:
        try:
            popt, pcov = curve_fit(super_gaussian, x, y, p0=[a0, h0, min(w0, span * 0.99), p0, b0], sigma=s,
                                   absolute_sigma=True, bounds=(lo, hi), maxfev=4000)
        except (RuntimeError, ValueError):
            continue
        chi = float(np.sum(((y - super_gaussian(x, *popt)) / s) ** 2))
        if best is None or chi < best[2]:
            best = (popt, pcov, chi)
    if best is None:
        return SuperGaussianFit(False, 'the super-Gaussian fit did not converge', points=n)
    popt, pcov, chi = best
    height, centre, w, p, background = (float(v) for v in popt)
    dof = max(n - 5, 1)
    fwhm = super_gaussian_fwhm(w, p)
    # FWHM error from the covariance of (w, p): dF/dw = F/w, dF/dp = −F ln(ln 2)/p²
    jw, jp = fwhm / w, -fwhm * math.log(math.log(2.0)) / p ** 2
    cwp = pcov[2:4, 2:4]
    fwhm_var = jw * jw * cwp[0, 0] + 2 * jw * jp * cwp[0, 1] + jp * jp * cwp[1, 1]
    try:
        pg, _ = curve_fit(lambda h, a, h0_, w_, b: super_gaussian(h, a, h0_, w_, 2.0, b), x, y,
                          p0=[height, centre, w, background], sigma=s, absolute_sigma=True, maxfev=4000)
        gchi = float(np.sum(((y - super_gaussian(x, pg[0], pg[1], pg[2], 2.0, pg[3])) / s) ** 2) / max(n - 4, 1))
    except (RuntimeError, ValueError):
        gchi = math.nan
    err = np.sqrt(np.abs(np.diag(pcov)))
    return SuperGaussianFit(True, '', centre=centre, centre_err=float(err[1]), fwhm=fwhm,
                            fwhm_err=float(math.sqrt(abs(fwhm_var))), p=p, p_err=float(err[3]), height=height,
                            background=background, chi2_dof=chi / dof, gaussian_chi2_dof=gchi, points=n,
                            params=np.asarray(popt, float), cov=np.asarray(pcov, float))
