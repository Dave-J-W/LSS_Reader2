"""The per-element fits of a multi-element MCA scan (#570): fitbench's method, ``lss_core.fitcore.elements.fit_elements``
(xrf-fitbench#50), beside the window's sum, which is unchanged. GUI-free.

``fit_elements(spectra, total, options, progress)`` does three things:

1. **The sum, as the window always fitted it:** ``fluorescence.fit_line_series`` on the sum's series, with the same
   options. ``ElementsFit.total`` is that result, so ``mcaIntData``, the 'fluorescence' workbook rows and ``_flu.txt``
   are the same numbers as with the per-element fits off.
2. **Fitbench's fit** (``elements.fit_elements``, its module docs): the sum fitted free at every point, then each
   element started from it, free too. Its line options are the window's ``FitOptions``; the Xspress3's dead-time
   factors weight the elements (``dt_factors_of``: 1.0 where an element is absent or its factor is not known).
3. **The conversion** (``from_fitcore``, gidder's rules, fitbench PR #51): an element's intensity is its line's area
   over *its own* channel width at that point; the combined intensity is the elements' intensities added, the error
   their statistical errors in quadrature plus the held background's correlated part; fitbench's free fit of the sum,
   its area over the sum's channel width, is ``total_I``, the ratio's denominator.

``series_of`` makes the series from an ``ElementSpectra`` the way the window makes one spectrum's
(``fluorescence.normalise_spectrum``).

What one element's numbers are (``each[e]``; NaN where the element is absent at a point or has no fit there):

- ``centre``, ``fwhm``, ``height``, ``height_err``, ``area``, ``area_err``: its line's, as fitbench fitted it (area in
  x units times y units);
- ``I``, ``dI``: the area and its error over the element's own channel width;
- ``chi2_dof``: the fit's; ``dof``: points in the window minus the parameters fitted (5 with the background 'own':
  height, centre, FWHM and two background terms; 4 'scale'; 3 'held');
- ``background``: the fitted background at the line's centre, in the series' y units;
- ``results``: fitbench's ``peaks.FitResult`` per point (None where absent), kept in memory for the views.

``flags[e]``: ``centre_offset`` (keV, the element's centre minus the sum's free centre), ``summing_cost`` (gidder's
reduced chi2 difference: the reduced chi2 excess of the sum minus the elements' excesses summed over the
elements, ``excess_total - excess_elements``, with ``excess_elements`` the sum over the elements of each one's reduced
chi2 minus 1; the same array for every element), ``words`` (fitbench's words per point: 'absent', 'at its
bound: ...', 'pulled: ...', 'not converged') and ``notes`` (fitbench's notes and a count of the words).
"""
from dataclasses import dataclass

import numpy as np

from .fitcore import elements, fluorescence
from .progress import Cancelled, ensure

_KEYS = ('centre', 'fwhm', 'height', 'height_err', 'area', 'area_err', 'chi2_dof', 'dof', 'background')
_PARAMETERS = {'own': 5, 'scale': 4, 'held': 3}       # fitted per element and point, by fitbench's background mode
_PER_ELEMENT = ('dt_factors', 'shifts', 'rate', 'method', 'background', 'prior_kev', 'fwhm_bounds')


@dataclass
class ElementsFit:
    method: str            #: fitbench's ``fc.method``
    total: dict            #: what ``fit_line_series`` returns for the sum's series (the window's sum, unchanged)
    each: dict             #: element number -> {field: (P,) array}, the fields of ``_KEYS``, 'I', 'dI', 'results'
    combined: dict         #: 'I', 'dI' (P,): the elements' intensities added (see ``from_fitcore``); 'method'
    flags: dict            #: element number -> {'centre_offset', 'summing_cost' (P,), 'words' [[str] per point],
    #:                        'notes' [str]}
    total_results: list = None   #: fitbench's free fit of the sum per point (``peaks.FitResult``), in memory only
    total_I: np.ndarray = None   #: (P,) that fit's area over the sum's channel width: the ratio's denominator
    total_dI: np.ndarray = None  #: (P,) its error
    point_words: list = None     #: fitbench's words of the sum's fit, per point (``fc.point_flags``)
    failed: str = None           #: why fitbench's stage failed (``each`` is then empty; ``total`` stands)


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
    """(FitOptions, kwargs for fit_line_series, {name: value} of the per-element options) from ``options``: a
    ``peaks.FitOptions``, or a dict with 'options' (the FitOptions) beside ``fit_line_series``' keywords and the
    per-element 'dt_factors', 'shifts', 'rate' and 'method' (a name, accepted and not used), and the preset's
    'background', 'prior_kev' and 'fwhm_bounds' (#636; only those present reach ElementsOptions)."""
    if not isinstance(options, dict):
        return options, {}, {}
    kw = dict(options)
    fo = kw.pop('options')
    extra = {k: kw.pop(k) for k in _PER_ELEMENT if k in kw}
    return fo, kw, extra


def _per_element_array(values, elements, P):
    """{element: (P,)} or an (E, P) array in ``elements``' order, as an (E, P) float array (NaN where not given), or
    None."""
    if values is None:
        return None
    out = np.full((len(elements), P), np.nan)
    for i, e in enumerate(elements):
        row = values.get(e) if isinstance(values, dict) else (values[i] if i < len(values) else None)
        if row is None:
            continue
        row = np.asarray(row, float).reshape(-1)[:P]
        out[i, :len(row)] = row
    return out


def dt_factors_of(dt, elements, spectra, P):
    """The (E, P) dead-time factors fitbench takes, from the window's ``dt`` ({element: (P,)} or (E, P) in
    ``elements``' order; None: none, and None is returned). 1.0 where the element is absent at a point (its weight
    there is 0, and a NaN would poison fitbench's weighted mean of the factors), where the factor is NaN or not
    positive, and for an element not given."""
    arr = _per_element_array(dt, elements, P)
    if arr is None:
        return None
    for i, e in enumerate(elements):
        sp = list(spectra[e])
        for k in range(P):
            if k >= len(sp) or sp[k] is None or not np.isfinite(arr[i, k]) or arr[i, k] <= 0:
                arr[i, k] = 1.0
    return arr


def _step(d):
    """A spectrum's channel width (keV), as ``fit_line_series`` takes it: the median spacing of its energies."""
    if d is None:
        return np.nan
    x = np.asarray(d, float)[:, 0]
    return float(np.median(np.abs(np.diff(x)))) if len(x) > 1 else np.nan


def short_word(word):
    """The kind of one of fitbench's words: 'at its bound: fwhm' stays, 'pulled: ... (...)' is 'pulled'."""
    return word if len(word) <= 30 else word.split(':')[0].strip()


def _word_summary(words, P):
    """'fitbench flagged: absent at 1 of 3 points, at its bound at 2 of 3 points', or None."""
    count = {}
    for w in words:
        for kind in {x.split(':')[0].strip() for x in w}:
            count[kind] = count.get(kind, 0) + 1
    if not count:
        return None
    return 'fitbench flagged: ' + ', '.join('%s at %d of %d points' % (k, n, P) for k, n in sorted(count.items()))


def from_fitcore(fc, elements, steps, sum_result):
    """The reader's ``ElementsFit`` from fitbench's (``lss_core.fitcore.elements.ElementsFit`` ``fc``), by gidder's
    rules (fitbench PR #51). ``elements``: the detector element numbers of ``fc.each``, in its order; ``steps``:
    {element: (P,) its own channel width (keV) per point, NaN where absent}; ``sum_result``: ``fit_line_series``'
    result for the sum, kept as ``total`` (its 'step', the sum's channel width, divides fitbench's free sum).

    - each element: I = ``peaks[0].area / step_e``, dI = ``peaks[0].area_err / step_e`` (its own width at that point);
      NaN where ``fc.each[i][k]`` is None;
    - combined: I = the elements' I added over those present; dI = the statistical part of their errors in quadrature
      plus fitbench's ``bg_err`` (the held background's correlated part, 0 unless the background is 'held') over the
      elements' mean step. In 'held' an element's ``area_err`` already holds its own share of the background's error,
      which ``bg_err`` carries for all of them together, so the statistical part is taken as fitbench's combined has
      it (the combined ``area_err**2 - bg_err**2``, shared out in proportion to the elements' ``area_err**2``): with
      one channel width for all, this is fitbench's own combined error over that width; where the elements' channel
      widths differ it is approximate (the shares are of areas, the errors of intensities over each element's own
      width, and ``bg_err`` is taken over their mean). Not ``combined['area']`` itself: it is in x times y units;
    - centre_offset: the element's centre minus fitbench's free sum's at the point (keV);
    - summing_cost: ``excess_total - excess_elements`` of fitbench's combined (gidder's reduced chi2 difference: the
      sum's reduced chi2 minus 1, less the elements' reduced chi2 minus 1 summed over the elements);
    - words: ``fc.flags`` ('absent' where there is no fit); notes: ``fc.notes`` and a count of the words;
      point_words: ``fc.point_flags``; method: ``fc.method``."""
    elements = list(elements)
    P = len(fc.total)
    mode = getattr(fc.options, 'background', 'own') if fc.options is not None else 'own'
    n_par = _PARAMETERS.get(mode, 5)
    nan = np.full(P, np.nan)
    sum_centre = np.array([t.peaks[0].centre if t is not None and t.peaks else np.nan for t in fc.total])
    each, flags = {}, {}
    I = np.full((len(elements), P), np.nan)
    dI, st = I.copy(), I.copy()
    for i, e in enumerate(elements):
        step_e = np.broadcast_to(np.asarray(steps[e], float), (P,))
        nums = {k: nan.copy() for k in _KEYS}
        results = list(fc.each[i])[:P]
        results += [None] * (P - len(results))
        for k, r in enumerate(results):
            if r is None or not r.peaks:
                continue
            pk = r.peaks[0]
            nums['centre'][k], nums['fwhm'][k] = pk.centre, pk.fwhm
            nums['height'][k], nums['height_err'][k] = pk.height, pk.height_err
            nums['area'][k], nums['area_err'][k] = pk.area, pk.area_err
            nums['chi2_dof'][k] = r.chi2_dof
            nums['dof'][k] = max(int(r.points) - n_par, 1)
            nums['background'][k] = float(r.background_at(pk.centre))
            I[i, k], dI[i, k], st[i, k] = pk.area / step_e[k], pk.area_err / step_e[k], step_e[k]
        nums['I'], nums['dI'] = I[i].copy(), dI[i].copy()
        nums['results'] = results
        each[e] = nums
        fl = fc.flags[i] if i < len(fc.flags) else []
        words = []
        for k in range(P):
            w = list(fl[k]) if k < len(fl) and fl[k] is not None else []
            if results[k] is None and 'absent' not in w:
                w = ['absent'] + w
            words.append(w)
        flags[e] = dict(centre_offset=nums['centre'] - sum_centre, words=words,
                        notes=[n for n in (fc.notes, _word_summary(words, P)) if n])
    comb_I, comb_dI, cost = nan.copy(), nan.copy(), nan.copy()
    for k in range(P):
        ok = np.isfinite(I[:, k])
        if not ok.any():
            continue
        c = fc.combined[k] if k < len(fc.combined) else {}
        comb_I[k] = float(np.sum(I[ok, k]))
        var = float(np.sum(dI[ok, k] ** 2))
        bg = float(c.get('bg_err', 0.0) or 0.0)
        if bg > 0:
            a_err = np.array([each[elements[i]]['area_err'][k] for i in np.nonzero(ok)[0]])
            stat2 = max(float(c.get('area_err', 0.0)) ** 2 - bg ** 2, 0.0)
            tot2 = float(np.sum(a_err ** 2))
            var = var * (min(stat2 / tot2, 1.0) if tot2 > 0 else 1.0) + (bg / float(np.mean(st[ok, k]))) ** 2
        comb_dI[k] = float(np.sqrt(var))
        if 'excess_total' in c and 'excess_elements' in c:
            cost[k] = float(c['excess_total']) - float(c['excess_elements'])
    for e in elements:
        flags[e]['summing_cost'] = cost.copy()
    step_sum = (sum_result or {}).get('step') or np.nan
    total_I = np.array([t.peaks[0].area / step_sum if t is not None and t.peaks else np.nan for t in fc.total])
    total_dI = np.array([t.peaks[0].area_err / step_sum if t is not None and t.peaks else np.nan for t in fc.total])
    return ElementsFit(fc.method, sum_result, each, dict(I=comb_I, dI=comb_dI, method=fc.method), flags,
                       total_results=list(fc.total), total_I=total_I, total_dI=total_dI,
                       point_words=[list(w) for w in fc.point_flags])


def fit_elements(spectra, total, options, progress=None, sum_result=None):
    """The sum fitted as the window fits it (``fluorescence.fit_line_series``, unchanged), then fitbench's
    ``elements.fit_elements`` on the elements and the sum, converted by ``from_fitcore`` (module docs).

    ``sum_result``: the sum's fit already made (what ``fit_line_series`` returned for ``total``, or the method chosen
    from the conditions): it is kept as ``total`` and the sum is not fitted again. Fit lines fits and draws the sum
    first, then passes its result here (owner, 2026-12-10: "do the individual fits after the sum and sum fit results
    plotting").

    ``spectra``: {element number: [(N,3) energy/y/sigma per point, or None where the element is absent]}; ``total``:
    [(N,3) per point], the points of the result (P = len(total)); ``options``: see ``_split_options``. The
    per-element options: 'dt_factors' ({element: (P,)} or (E, P) in sorted element order; ``dt_factors_of``),
    'shifts' and 'rate' ({element: (P,)}: fitbench records them, this method does not use them, and a note says so).
    ``progress``: two stages (one with ``sum_result``), the sum and fitbench's fit, which takes no progress: Cancel stops the work before it
    or after it, not inside. A failure of fitbench's stage (or of the conversion) does not take the sum with it: the
    result is the sum's ``total`` with no elements (``each`` and ``flags`` empty) and ``failed`` saying why."""
    fo, kw, extra = _split_options(options)
    prog = ensure(progress)
    els = sorted(spectra)
    P = len(total)
    if sum_result is None:
        prog.start(2, 'Fitting the sum and the elements')
        with prog.stage(1, None, 'Fitting the sum') as st:
            tres = fluorescence.fit_line_series(total, fo, progress=st, **kw)
    else:
        prog.start(1, 'Fitting the elements')
        tres = sum_result
    lists = [(list(spectra[e]) + [None] * P)[:P] for e in els]
    mode = fluorescence.escape_mode(kw.get('strip_escapes', True))
    notes = []
    if mode in ('auto', 'fit'):
        notes.append("the Si escape is stripped (Reed's fraction) for fitbench's fits of the elements and the sum: "
                     "the method does not fit it (Fit lines' escape setting: %s)" % mode)
    preset = {k: extra[k] for k in ('background', 'prior_kev', 'fwhm_bounds') if k in extra}
    eo = elements.ElementsOptions(line_options=fo, strip_escapes=mode != 'none', **preset,
                                  dt_factors=dt_factors_of(extra.get('dt_factors'), els, dict(zip(els, lists)), P),
                                  shifts_kev=_per_element_array(extra.get('shifts'), els, P),
                                  rates=_per_element_array(extra.get('rate'), els, P))
    try:
        with prog.stage(1, None, 'Fitting the elements (fitbench)'):
            fc = elements.fit_elements(lists, list(total), eo)
        steps = {e: np.array([_step(d) for d in lst]) for e, lst in zip(els, lists)}
        out = from_fitcore(fc, els, steps, tres)
    except Cancelled:
        raise
    except Exception as e:      # fitbench's stage alone failed: the sum stands, as with the per-element fits off
        why = '%s: %s' % (type(e).__name__, str(e).split('\n')[0][:120])
        nan = np.full(P, np.nan)
        return ElementsFit('', tres, {}, dict(I=nan, dI=nan.copy(), method=''), {}, failed=why)
    prog.check()
    for e in els:
        out.flags[e]['notes'] = out.flags[e]['notes'] + notes
    return out
