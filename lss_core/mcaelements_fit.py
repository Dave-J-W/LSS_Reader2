"""The reader-side stand-in for fitbench's ``fit_elements`` (xrf-fitbench#50; LSS_Reader2 #570, task 2). GUI-free.

The interface is fitbench's, so that its method can drop in; the method here is the plain one: the sum's series and each
present element's series are each fitted by ``fluorescence.fit_line_series`` (unchanged), and the combined intensity
is the elements' per-point intensities added, errors in quadrature. ``series_of`` makes the series from an
``ElementSpectra`` the way the window makes one spectrum's (``fluorescence.normalise_spectrum``).

What one element's numbers are, and where a field does not exist (all from ``fit_line_series``' result, its ``each``
of ``peaks.FitResult`` and its ``j``, the line the reader reports: ``mcaFitLines`` puts ``peaks[j].area / step`` and
its error into ``mcaIntData``'s I and dI, so that is the intensity here):

- ``centre``, ``fwhm``, ``height``, ``height_err``, ``area``, ``area_err``: that line's, as fitted (area in x units
  times y units, not divided by ``step``);
- ``I``, ``dI``: the line's area and its error over this element's own channel width (``step`` of its own series), as
  ``combined`` adds them;
- ``chi2_dof``: the fit's;
- ``dof``: ``FitResult`` has no such field, so it is derived: points used minus the background's coefficients minus
  one per peak (each spectrum of a series fits a height per peak and the background; the shape is held from the sum);
- ``background``: the fitted background's value at the line's centre, in the series' y units;
- NaN everywhere for a point the element is absent from, or where the fit gave no line (``j`` None, refused).
"""
from dataclasses import dataclass, field

import numpy as np

from .fitcore import fluorescence
from .progress import ensure

METHOD = 'stand-in: line areas summed'
_KEYS = ('centre', 'fwhm', 'height', 'height_err', 'area', 'area_err', 'chi2_dof', 'dof', 'background')
_IGNORED = ('method', 'shifts', 'rate')


@dataclass
class ElementsFit:
    method: str            #: 'stand-in: line areas summed'
    total: dict            #: what ``fit_line_series`` returns for the sum's series
    each: dict             #: element number -> {field: (P,) array}, the fields of ``_KEYS``
    combined: dict         #: 'I', 'dI' (P,): the elements' intensities added, in quadrature; 'method'
    flags: dict            #: element number -> {'centre_offset' (P,) keV, 'summing_cost' (P,), 'notes' [str]}
    #:   'summing_cost' is the total's chi2 excess (chi2 - dof) minus the elements' summed excess, per point; the same
    #:   array is in every element's flags (not in ``total``)
    total_results: list = None   #: the sum's ``peaks.FitResult`` per point (None where there is none), in memory only


def series_of(es, calib=None, elements=None, normalise='Monc', absorber=1.0, gain=1.0, errors=None, first_channel=1):
    """The (N, 3) energy (keV), y, sigma series of an ``ElementSpectra``, as the window makes each spectrum's
    (``fluorescence.normalise_spectrum``, the arithmetic of ``mainwindow.updateMcaPlotData``).

    Returns dict(total=[(N,3)] per kept point, each={element: [(N,3) or None per kept point]}, points=array of the
    kept points' indices in ``es``). A point is kept where any chosen element is present; an absent element's entry is
    None. ``elements``: the element numbers to use (None: all); the total is their sum (``es.sum``, which is
    ``combine_channels``' to the bit), calibrated and monitored as the first present chosen element, as
    ``combine_channels`` takes the first block's.
    ``calib``: None (each element's own ``#@CALIB``), one (con, lin, qua) for all, or a function (point, element
    number) -> (con, lin, qua). ``normalise``: None (raw counts, sigma sqrt(y)), 'Monc' or 'Monp' (counts / monitor
    times real/live time, the window's). The real/live ratio is taken as 1: ``ElementSpectra`` keeps the preset count
    time only, and ``#@CTIME`` gives equal numbers. ``absorber``, ``gain``, ``errors``: as ``normalise_spectrum``;
    ``first_channel``: the number of the first channel (the window's ``first_channel(par)``)."""
    chosen = [e for e in es.elements if not elements or e in elements]
    idx = [es.elements.index(e) for e in chosen]
    mon = None if normalise is None else {'Monc': es.monc, 'Monp': es.monp}[normalise]
    summed = es.sum(chosen)

    def cal(p, i):
        if calib is None:
            return tuple(es.calib[p, i])
        if callable(calib):
            return tuple(calib(p, es.elements[i]))
        return tuple(calib)

    def one(counts, p, i):
        par = {'Time': [1.0, 1.0, 1.0], 'FirstChannel': first_channel}
        return fluorescence.normalise_spectrum(counts, par, None if mon is None else float(mon[p]), cal(p, i), errors,
                                               absorber, gain)

    points = [p for p in range(es.counts.shape[0]) if es.present[p, idx].any()]
    total = []
    for p in points:
        first = next(i for i in idx if es.present[p, i])
        total.append(one(summed[p], p, first))
    each = {e: [one(es.counts[p, i], p, i) if es.present[p, i] else None for p in points]
            for e, i in zip(chosen, idx)}
    return dict(total=total, each=each, points=np.array(points, int))


def _split_options(options):
    """(FitOptions, kwargs for fit_line_series, {ignored name: value}) from ``options``: a ``peaks.FitOptions``, or a
    dict with 'options' (the FitOptions) beside ``fit_line_series``' keywords and the stand-in's ignored 'method',
    'shifts' and 'rate'."""
    if not isinstance(options, dict):
        return options, {}, {}
    kw = dict(options)
    fo = kw.pop('options')
    ignored = {k: kw.pop(k) for k in _IGNORED if k in kw}
    return fo, kw, ignored


def _numbers(res, n):
    """The ``_KEYS`` arrays (n,) of one ``fit_line_series`` result's reader fits, and the intensity (area / step)
    with its error, NaN where there is no line."""
    out = {k: np.full(n, np.nan) for k in _KEYS}
    inten, ierr = np.full(n, np.nan), np.full(n, np.nan)
    each, j, step = res.get('each') or [], res.get('j'), res.get('step') or 1.0
    if j is None:
        return out, inten, ierr
    for k, r in enumerate(each[:n]):
        if r is None or j >= len(r.peaks):
            continue
        pk = r.peaks[j]
        out['centre'][k], out['fwhm'][k] = pk.centre, pk.fwhm
        out['height'][k], out['height_err'][k] = pk.height, pk.height_err
        out['area'][k], out['area_err'][k] = pk.area, pk.area_err
        out['chi2_dof'][k] = r.chi2_dof
        out['dof'][k] = max(r.points - len(r.background) - len(r.peaks), 1)
        out['background'][k] = float(r.background_at(pk.centre))
        inten[k], ierr[k] = pk.area / step, pk.area_err / step
    return out, inten, ierr


def fit_elements(spectra, total, options, progress=None):
    """Fit the sum's series and each element's, with ``fluorescence.fit_line_series`` (stand-in for fitbench's method).

    ``spectra``: {element number: [(N,3) energy/y/sigma per point, or None where the element is absent]}; ``total``:
    [(N,3) per point], the points of the result (P = len(total)); ``options``: see ``_split_options``. 'method',
    'shifts' ({element: (P,) keV}) and 'rate' ({element: (P,)}) are accepted and ignored, and each element's
    ``flags[e]['notes']`` says so. ``progress``: stepped once per series; Cancel stops it."""
    fo, kw, ignored = _split_options(options)
    prog = ensure(progress)
    elements = sorted(spectra)
    P = len(total)
    prog.start(1 + len(elements), 'Fitting the sum and the elements')
    with prog.stage(1, None, 'Fitting the sum') as st:
        tres = fluorescence.fit_line_series(total, fo, progress=st, **kw)
    each, inten, ierr = {}, {}, {}
    for e in elements:
        lst = list(spectra[e])
        use = [p for p in range(P) if p < len(lst) and lst[p] is not None]
        nums = {k: np.full(P, np.nan) for k in _KEYS}
        ii, ee = np.full(P, np.nan), np.full(P, np.nan)
        results = [None] * P          # each point's FitResult (what fitbench's fit_elements also returns), for the views
        with prog.stage(1, None, 'Fitting element %s' % e) as st:
            if use:
                res = fluorescence.fit_line_series([lst[p] for p in use], fo, progress=st, **kw)
                n, a, b = _numbers(res, len(use))
                for k in _KEYS:
                    nums[k][use] = n[k]
                ii[use], ee[use] = a, b
                for p, r in zip(use, res.get('each') or []):
                    results[p] = r
        nums['I'], nums['dI'] = ii, ee         # the element's own area / step (its own channel width)
        nums['results'] = results
        each[e], inten[e], ierr[e] = nums, ii, ee
    tn, _, _ = _numbers(tres, P)
    area = np.array([each[e]['area'] for e in elements]).reshape(len(elements), P)
    cen = np.array([each[e]['centre'] for e in elements]).reshape(len(elements), P)
    I = np.array([inten[e] for e in elements]).reshape(len(elements), P)
    dI = np.array([ierr[e] for e in elements]).reshape(len(elements), P)
    anyp = np.isfinite(I).any(axis=0)
    comb = dict(I=np.where(anyp, np.nansum(I, axis=0), np.nan),
                dI=np.where(anyp, np.sqrt(np.nansum(dI ** 2, axis=0)), np.nan), method=METHOD)
    w = np.where(np.isfinite(area) & np.isfinite(cen), np.clip(area, 0, None), 0.0)
    ok = np.isfinite(cen)
    wsum = w.sum(axis=0)
    with np.errstate(invalid='ignore', divide='ignore'):
        mean = np.where(wsum > 0, (w * np.where(ok, cen, 0.0)).sum(axis=0) / wsum,
                        np.where(ok.any(axis=0), np.where(ok, cen, 0.0).sum(axis=0) / ok.sum(axis=0), np.nan))
    excess = np.array([each[e]['dof'] * (each[e]['chi2_dof'] - 1.0) for e in elements]).reshape(len(elements), P)
    present = np.isfinite(excess).any(axis=0)
    cost = tn['dof'] * (tn['chi2_dof'] - 1.0) - np.where(present, np.nansum(excess, axis=0), np.nan)
    flags = {}
    for k, e in enumerate(elements):
        notes = ['%s given, ignored by the stand-in (%s)' % (name, METHOD) for name in _IGNORED if name in ignored]
        flags[e] = dict(centre_offset=cen[k] - mean, summing_cost=cost.copy(), notes=notes)
    total_results = list(tres.get('each') or [])[:P]
    total_results += [None] * (P - len(total_results))
    return ElementsFit(METHOD, tres, each, comb, flags, total_results)
