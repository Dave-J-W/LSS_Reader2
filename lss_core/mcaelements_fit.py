"""The per-element fits of a multi-element MCA scan (#570): the fit code's method, ``lss_core.fitcore.elements.fit_elements``
(xrf-fitbench#50), beside the window's sum, which is unchanged. GUI-free.

``fit_elements(spectra, total, options, progress)`` does three things:

1. **The sum, as the window always fitted it:** ``fluorescence.fit_line_series`` on the sum's series, with the same
   options. ``ElementsFit.total`` is that result, so ``mcaIntData``, the 'fluorescence' workbook rows and ``_flu.txt``
   are the same numbers as with the per-element fits off.
2. **The fit code's fit** (``elements.fit_elements``, its module docs): the sum fitted free at every point, then each
   element started from it, free too. Its line options are the window's ``FitOptions``; the Xspress3's dead-time
   factors weight the elements (``dt_factors_of``: 1.0 where an element is absent or its factor is not known). Its
   line model is rung 3 + 4 of #632's ladder by default (``line_model``; the owner, 2026-12-13): the tail shape,
   with the scatter peak held under the line where the scan crosses the edge. With the window's preset (#636, the
   MCA fit options as presets) every part of the fit comes from ``fitcore.presets.to_options``, behind the reader's
   gate on the held scatter (``preset_options``).
3. **The conversion** (``from_fitcore``, gidder's rules, xrf-fitbench PR #51): an element's intensity is its line's area
   over *its own* channel width at that point; the combined intensity is the elements' intensities added, the error
   their statistical errors in quadrature plus the held background's correlated part; the fit code's free fit of the sum,
   its area over the sum's channel width, is ``total_I``, the ratio's denominator.

``series_of`` makes the series from an ``ElementSpectra`` the way the window makes one spectrum's
(``fluorescence.normalise_spectrum``).

What one element's numbers are (``each[e]``; NaN where the element is absent at a point or has no fit there):

- ``centre``, ``fwhm``, ``height``, ``height_err``, ``area``, ``area_err``: its line's, as the fit code fitted it (area in
  x units times y units);
- ``I``, ``dI``: the area and its error over the element's own channel width;
- ``chi2_dof``: the fit's; ``dof``: points in the window minus the parameters fitted (5 with the background 'own':
  height, centre, FWHM and two background terms; 4 'scale'; 3 'held');
- ``background``: the fitted background at the line's centre, in the series' y units;
- ``results``: the fit code's ``peaks.FitResult`` per point (None where absent), kept in memory for the views.

``flags[e]``: ``centre_offset`` (keV, the element's centre minus the sum's free centre), ``summing_cost`` (gidder's
reduced chi2 difference: the reduced chi2 excess of the sum minus the elements' excesses summed over the
elements, ``excess_total - excess_elements``, with ``excess_elements`` the sum over the elements of each one's reduced
chi2 minus 1; the same array for every element), ``words`` (the fit code's words per point: 'absent', 'at its
bound: ...', 'pulled: ...', 'not converged') and ``notes`` (the fit code's notes and a count of the words).
"""
from dataclasses import dataclass, replace

import numpy as np

from .fitcore import align, elements, fluorescence, presets
from .fitcore import pinned as pinning
from .fitcore import target as fit_targets
from .progress import Cancelled, ensure

_KEYS = ('centre', 'fwhm', 'height', 'height_err', 'area', 'area_err', 'chi2_dof', 'dof', 'background')
_PARAMETERS = {'own': 5, 'scale': 4, 'held': 3}       # fitted per element and point, by the fit code's background mode
_PER_ELEMENT = ('dt_factors', 'shifts', 'rate', 'method', 'beams', 'preset', 'shape', 'scatter', 'background',
                'prior_kev', 'fwhm_bounds')

# The per-element fits' line model: #632's ladder of line models (xrf-fitbench PRs #54 and #55). The owner, 2026-12-13,
# by menu: the default is "Tail + scatter (3+4)", rung 3 with rung 4:
# - rung 3, the line's tail shape: a Gaussian core, a low-side tail and a step, fitted on the series' sums and held at
#   each point (fitcore.elements' module docs; its stated errors run large, and its centre is the core's);
# - rung 4, the scatter peak held under the line: its shape fitted on the points below the edge, then sized at each
#   point away from the line and held as a fixed term (fitcore.scatter's module docs and caveats; its own error is
#   not in the line's).
# Rung 1, today's Gaussian on a straight background, is shape='gauss' with scatter='none'.
DEFAULT_SHAPE = 'tail'
DEFAULT_SCATTER = 'model'

NO_SCATTER = ('the scatter peak is not held under the line (%s), so the line has its straight background alone, '
              'as rung %s of the ladder')
RUNG = {'gauss': '1', 'gstep': '2', 'gtail': '3', 'tail': '3'}      # 'gtail': rung 3's tail without its step
FAMILY_LINES_MISSING = ("the %s family's own other lines are not in the line table near its edge, so any of them in "
                        "the scatter's sizing window above the line is read as scatter (fitcore.scatter's caveats: up "
                        "to 0.11 %% of the line window's counts at 95 %% on real scans)")
GATE_NOTES = (NO_SCATTER, FAMILY_LINES_MISSING)
"""The gate's own notes on the held scatter (``line_model``), as templates: Fit setup's model line says the words
made from them in the elements' part (``mcapresets.model_line``). A new note of the gate goes here too (a test holds
every note ``line_model`` gives to these)."""


BELOW_MARGIN_KEV = 0.03     # keV: a point is below the edge when its beam is this far below it (fitcore.scatter's
                            # below_edge_sum, whose points make the scatter's shape)


def _families(beams, centre, window, crossed):
    """[(distance of the main line from ``centre``, family, edge keV, main line keV)] of ``exafs.edge_table`` (fitcore's
    line table and the lanthanide L3 edges the EXAFS view knows) whose main line (Ka1 or La1) lies inside ``window``
    (lo, hi keV), or with no window within ``exafs.DEFAULT_BOX_HALF_KEV`` of ``centre``; ``crossed``: whose edge has
    a point of ``beams`` more than ``BELOW_MARGIN_KEV`` below it and a point above it, else whose edge every point is
    above (a fixed beam above the edge)."""
    from . import exafs                                # the EXAFS view's edge table; rung 1 never needs it
    b = np.asarray(beams, float).reshape(-1)
    lo, hi = float(np.min(b)), float(np.max(b))
    if centre is None and window is not None:
        centre = 0.5 * (float(window[0]) + float(window[1]))
    if centre is None:
        return []
    out = []
    for family, (edge, line) in exafs.edge_table().items():
        if line is None:
            continue
        if window is not None:
            if not float(window[0]) <= line <= float(window[1]):
                continue
        elif abs(line - float(centre)) > exafs.DEFAULT_BOX_HALF_KEV:
            continue
        below = lo < edge - BELOW_MARGIN_KEV
        if (below and hi > edge) if crossed else not below:
            out.append((abs(line - float(centre)), family, float(edge), float(line)))
    return sorted(out)


def edge_crossed(beams, centre=None, window=None):
    """(family, edge keV, main line keV) of the edge the scan crosses, or None (``_families``): of several, the one
    whose main line is nearest ``centre`` (None: the window's middle). With neither, None: no line is asked for."""
    found = _families(beams, centre, window, True)
    return found[0][1:] if found else None


def stage_label(scatter):
    """The status bar's words for the fit code's stage of the per-element fit. ``scatter`` is the scatter model the fit was
    given ('none' or 'model', after ``line_model``). With the scatter peak held, the stage took 47 and 56 s on the
    owner's two real seven-element energy scans (#640's timings; under 3 s without it); xrf-fitbench #56, the pull
    request that made the scatter's fits faster with the same numbers, brought it to about half a minute. The bar
    steps through the stage's parts (fitcore's ``fit_elements`` takes the progress since #56), and the words say how
    long to expect."""
    if scatter not in (None, 'none'):        # 'model', or 'model_rate' (rung 5)
        return 'Fitting the elements (about half a minute)'
    return 'Fitting the elements'


def line_model(shape, scatter, beams, centre, window=None, target=None):
    """What the per-element fit is given for its line model (#632): (shape, scatter, beam_kev, edge_kev,
    scatter_lines, notes).

    ``shape``: 'gauss', 'gstep', 'gtail' or 'tail'; ``scatter``: 'none' or 'model'; ``beams``: each point's beam
    energy (keV; None or NaN where it is not known); ``centre``: the line asked for (keV; ``centre_of``); ``window``:
    the fit's window (lo, hi keV). The scatter peak is held only where the fit has what it needs, and otherwise not,
    with a note saying why (a fit never refuses):
    - a beam energy for every point;
    - an edge the scan crosses, with its main line in the window (``edge_crossed``): points below the edge, where the
      scatter's shape is fitted with no line there, and points above it, where the line is. The scan with no point
      below the edge (a fixed beam above it) takes its shape from its own points above the line in the fit code (``fitcore.elements``), a path
      checked on synthetic scans only, so the reader does not hold it there yet (rule 16: no fit ships without real
      data).
    ``scatter_lines`` is the family's own lines under the highest beam (``fluorescence.family_rows``), one group with
    the family's edge, so that its Kbeta or L lines in the scatter's sizing window are fitted beside the scatter, not
    read as scatter. Since #548 every family of ``exafs.edge_table`` has rows from just above its edge (an L family
    also between its L3 and L1 edges, its L3-M1 line among them). Where the line table has no rows for a family
    (none the EXAFS view knows today), none are given and a note says so: in xrf-fitbench's study on real scans the
    held scatter's share of the line's window then moved by up to 0.11 % of its counts (95 %; fitcore.scatter's
    caveats).

    ``target``: a pinned Target's family ('Nd L'; #738 A2, ``fitcore.target``): the gate takes its edge, where the
    scan crosses it, in place of ``edge_crossed``'s guess, and says so where the scan does not cross it (no scatter is
    held then) or its main line lies outside the window (the scatter is held all the same)."""
    notes = []
    if scatter == 'none':
        return shape, 'none', None, None, None, notes
    rung = RUNG.get(shape, shape)
    b = None if beams is None else np.asarray(beams, float).reshape(-1)
    if b is None or not len(b) or not np.all(np.isfinite(b)) or not np.all(b > 0):
        notes.append(NO_SCATTER % ('no beam energy for every point', rung))
        return shape, 'none', None, None, None, notes
    if target:
        hit = fit_targets.crossed(b, target)
        if hit is None:
            notes.append(NO_SCATTER % ('; '.join(fit_targets.checks(target, b, None)) or
                                       'Target %s: the scan does not cross its edge' % target, rung))
            return shape, 'none', None, None, None, notes
        notes += fit_targets.checks(target, None, window)
    else:
        hit = edge_crossed(b, centre, window)
    if hit is None:
        above = _families(b, centre, window, False)
        if centre is None and window is None:
            why = 'no line or window is asked for, so the edge is not known'
        elif above:
            why = ('no point of the scan is below the %s edge: the reader holds the scatter only on scans that cross '
                   'the edge, the case checked on real scans' % above[0][1])
        else:
            why = ("the scan's beam crosses no edge of the line table whose main line is in the fit's window, so no "
                   "points are known to be below the edge, where the scatter's shape is fitted")
        notes.append(NO_SCATTER % (why, rung))
        return shape, 'none', None, None, None, notes
    family, edge, _ = hit
    rows = fluorescence.family_rows(family, float(np.max(b)))
    lines = [(edge, [(float(e), float(i)) for _, e, i in rows])] if rows else None
    if lines is None:
        notes.append(FAMILY_LINES_MISSING % family)
    return shape, scatter, b, edge, lines, notes


def centre_of(fo):
    """The line asked for (keV) of the Fit options ``fo``: its first centre, else the middle of its window, else
    None."""
    if fo is None:
        return None
    if getattr(fo, 'centres', None):
        return float(fo.centres[0])
    xr = getattr(fo, 'x_range', None)
    return 0.5 * (float(xr[0]) + float(xr[1])) if xr else None


@dataclass
class ElementsFit:
    method: str            #: the fit code's ``fc.method``
    total: dict            #: what ``fit_line_series`` returns for the sum's series (the window's sum, unchanged)
    each: dict             #: element number -> {field: (P,) array}, the fields of ``_KEYS``, 'I', 'dI', 'results'
    combined: dict         #: 'I', 'dI' (P,): the elements' intensities added (see ``from_fitcore``); 'method'
    flags: dict            #: element number -> {'centre_offset', 'summing_cost' (P,), 'words' [[str] per point],
    #:                        'notes' [str]}
    total_results: list = None   #: the fit code's free fit of the sum per point (``peaks.FitResult``), in memory only
    total_I: np.ndarray = None   #: (P,) that fit's area over the sum's channel width: the ratio's denominator
    total_dI: np.ndarray = None  #: (P,) its error
    point_words: list = None     #: the fit code's words of the sum's fit, per point (``fc.point_flags``)
    failed: str = None           #: why the fit code's stage failed (``each`` is then empty; ``total`` stands)
    #: what the fit code's series fixes for every point (``elements.held_from`` of its fit), for one point refitted
    #: alone (``elements.fit_point``; the Fit setup tab's previews, #738); None where the fit carries no such record.
    #: In memory only
    held: dict = None
    #: each fit's count scale k (the fit code's ``ElementsFit.scale``: 'total' per point, 'each' [element][point]), which
    #: the Fit setup tab's Background plot (#738 Task 9, ``fitcore.background_pieces``) sizes the held scatter with. In
    #: memory only
    scale: dict = None


def series_of(es, calib=None, elements=None, normalise='Monc', absorber=1.0, gain=1.0, errors=None, first_channel=1,
              shifts_kev=None):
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
    ``first_channel``: the number of the first channel (the window's ``first_channel(par)``).
    ``shifts_kev``: None (the elements as read), or each element's shift at each point, (P, E) keV in ``es``' element
    order (nominal = true + shift): the elements are put on one scale before they are summed (#766, ``fitcore.align``).
    Each element's spectrum then has its energies less its shift and its counts untouched; the total adds the present
    chosen elements' counts moved by the nearest whole number of channels (the first present element's channel
    width), so its counts stay whole, and is calibrated and normalised as without."""
    chosen = [e for e in es.elements if not elements or e in elements]
    idx = [es.elements.index(e) for e in chosen]
    mon = None if normalise is None else {'Monc': es.monc, 'Monp': es.monp}[normalise]
    summed = es.sum(chosen) if shifts_kev is None else _aligned_sum(es, idx, np.asarray(shifts_kev, float), calib)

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
    if shifts_kev is None:
        each = {e: [one(es.counts[p, i], p, i) if es.present[p, i] else None for p in points]
                for e, i in zip(chosen, idx)}
    else:
        sh = np.asarray(shifts_kev, float)
        each = {e: [align.moved_axis(one(es.counts[p, i], p, i), sh[p, i]) if es.present[p, i] else None
                    for p in points] for e, i in zip(chosen, idx)}
    return dict(total=total, each=each, points=np.array(points, int))


def _aligned_sum(es, idx, sh, calib=None):
    """(P, C) the present chosen elements' counts (slots ``idx``) moved onto one scale by their shifts ``sh`` ((P, E)
    keV) by whole channels and added in element order (``fitcore.align.aligned_counts``), each point at its first
    present element's channel width; NaN where none is present, as ``ElementSpectra.sum``."""
    if sh.shape != es.present.shape:
        raise ValueError('shifts_kev of shape %s: give (points, elements) = %s, in the file\'s element order'
                         % (sh.shape, es.present.shape))
    P, _, C = es.counts.shape
    out = np.full((P, C), np.nan)
    for p in range(P):
        use = [i for i in idx if es.present[p, i]]
        if not use:
            continue
        if calib is None:
            cal = tuple(es.calib[p, use[0]])
        elif callable(calib):
            cal = tuple(calib(p, es.elements[use[0]]))
        else:
            cal = tuple(calib)
        lin = float(fluorescence.kev_calibration(cal)[1])
        out[p] = np.sum([align.aligned_counts(np.asarray(es.counts[p, i], float), lin, sh[p, i]) for i in use], axis=0)
    return out


def _split_options(options):
    """(FitOptions, kwargs for fit_line_series, {name: value} of the per-element options) from ``options``: a
    ``peaks.FitOptions``, or a dict with 'options' (the FitOptions) beside ``fit_line_series``' keywords and the
    per-element 'dt_factors', 'shifts', 'rate' and 'method' (a name, accepted and not used), 'beams', and 'preset'
    (#636: the whole preset, ``mcapresets.to_legacy``'s extras, turned into ElementsOptions by ``preset_options``).
    Without a preset, a script's 'shape', 'scatter', 'background', 'prior_kev' and 'fwhm_bounds' are read as before
    (only those present reach ElementsOptions)."""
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
    """The (E, P) dead-time factors the fit code takes, from the window's ``dt`` ({element: (P,)} or (E, P) in
    ``elements``' order; None: none, and None is returned). 1.0 where the element is absent at a point (its weight
    there is 0, and a NaN would poison the fit code's weighted mean of the factors), where the factor is NaN or not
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
    """The kind of one of the fit code's words: 'at its bound: fwhm' stays, 'pulled: ... (...)' is 'pulled'."""
    return word if len(word) <= 30 else word.split(':')[0].strip()


def _word_summary(words, P):
    """'the fit code flagged: absent at 1 of 3 points, at its bound at 2 of 3 points', or None."""
    count = {}
    for w in words:
        for kind in {x.split(':')[0].strip() for x in w}:
            count[kind] = count.get(kind, 0) + 1
    if not count:
        return None
    return 'the fit code flagged: ' + ', '.join('%s at %d of %d points' % (k, n, P) for k, n in sorted(count.items()))


def words_at(flags, result):
    """One element's words at one point, by ``from_fitcore``'s rule: the fit code's flags ``flags`` there (a list or
    None) as a new list, with 'absent' first where the element has no fit (``result`` None) and does not say so.
    Shared with ``fitlines.LiveRows`` (#743), so that the words drawn live are the landed words."""
    w = list(flags) if flags is not None else []
    if result is None and 'absent' not in w:
        w = ['absent'] + w
    return w


def combined_at(I, dI, st, area_err, c):
    """Combined's (I, dI) and the summing cost at one point, by ``from_fitcore``'s rules (its docstring): ``I``,
    ``dI``, ``st`` and ``area_err`` are the elements' intensities, their errors, their channel widths and their lines'
    area errors there ((E,) in element order, NaN where an element has no fit); ``c`` is the fit code's combined row
    there (``ElementsFit.combined[k]``). (nan, nan, nan) where no element has a value. Shared with
    ``fitlines.LiveRows`` (#743), so that a point drawn live is the landed point, to the bit."""
    nan = float('nan')
    ok = np.isfinite(I)
    if not ok.any():
        return nan, nan, nan
    comb_I = float(np.sum(I[ok]))
    var = float(np.sum(dI[ok] ** 2))
    bg = float(c.get('bg_err', 0.0) or 0.0)
    if bg > 0:
        a_err = area_err[ok]
        stat2 = max(float(c.get('area_err', 0.0)) ** 2 - bg ** 2, 0.0)
        tot2 = float(np.sum(a_err ** 2))
        var = var * (min(stat2 / tot2, 1.0) if tot2 > 0 else 1.0) + (bg / float(np.mean(st[ok]))) ** 2
    cost = (float(c['excess_total']) - float(c['excess_elements'])
            if 'excess_total' in c and 'excess_elements' in c else nan)
    return comb_I, float(np.sqrt(var)), cost


def from_fitcore(fc, elements, steps, sum_result):
    """The reader's ``ElementsFit`` from the fit code's (``lss_core.fitcore.elements.ElementsFit`` ``fc``), by gidder's
    rules (xrf-fitbench PR #51). ``elements``: the detector element numbers of ``fc.each``, in its order; ``steps``:
    {element: (P,) its own channel width (keV) per point, NaN where absent}; ``sum_result``: ``fit_line_series``'
    result for the sum, kept as ``total`` (its 'step', the sum's channel width, divides the fit code's free sum).

    - each element: I = ``peaks[0].area / step_e``, dI = ``peaks[0].area_err / step_e`` (its own width at that point);
      NaN where ``fc.each[i][k]`` is None;
    - combined: I = the elements' I added over those present; dI = the statistical part of their errors in quadrature
      plus the fit code's ``bg_err`` (the held background's correlated part, 0 unless the background is 'held') over the
      elements' mean step. In 'held' an element's ``area_err`` already holds its own share of the background's error,
      which ``bg_err`` carries for all of them together, so the statistical part is taken as the fit code's combined has
      it (the combined ``area_err**2 - bg_err**2``, shared out in proportion to the elements' ``area_err**2``): with
      one channel width for all, this is the fit code's own combined error over that width; where the elements' channel
      widths differ it is approximate (the shares are of areas, the errors of intensities over each element's own
      width, and ``bg_err`` is taken over their mean). Not ``combined['area']`` itself: it is in x times y units;
    - centre_offset: the element's centre minus the fit code's free sum's at the point (keV);
    - summing_cost: ``excess_total - excess_elements`` of the fit code's combined (gidder's reduced chi2 difference: the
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
    dI, st, A = I.copy(), I.copy(), I.copy()        # A: each line's area error (combined_at's share of bg_err)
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
            A[i, k] = pk.area_err
        nums['I'], nums['dI'] = I[i].copy(), dI[i].copy()
        nums['results'] = results
        each[e] = nums
        fl = fc.flags[i] if i < len(fc.flags) else []
        words = [words_at(fl[k] if k < len(fl) else None, results[k]) for k in range(P)]
        flags[e] = dict(centre_offset=nums['centre'] - sum_centre, words=words,
                        notes=[n for n in (fc.notes, _word_summary(words, P)) if n])
    comb_I, comb_dI, cost = nan.copy(), nan.copy(), nan.copy()
    for k in range(P):
        c = fc.combined[k] if k < len(fc.combined) else {}
        comb_I[k], comb_dI[k], cost[k] = combined_at(I[:, k], dI[:, k], st[:, k], A[:, k], c)
    for e in elements:
        flags[e]['summing_cost'] = cost.copy()
    step_sum = (sum_result or {}).get('step') or np.nan
    total_I = np.array([t.peaks[0].area / step_sum if t is not None and t.peaks else np.nan for t in fc.total])
    total_dI = np.array([t.peaks[0].area_err / step_sum if t is not None and t.peaks else np.nan for t in fc.total])
    return ElementsFit(fc.method, sum_result, each, dict(I=comb_I, dI=comb_dI, method=fc.method), flags,
                       total_results=list(fc.total), total_I=total_I, total_dI=total_dI,
                       point_words=[list(w) for w in fc.point_flags], held=_held_of(fc),
                       scale=dict(getattr(fc, 'scale', None) or {}))


def _held_of(fc):
    """``elements.held_from(fc)``, or None where the fit code's fit carries no record of its series."""
    try:
        return elements.held_from(fc)
    except (ValueError, AttributeError):
        return None


# to_options' words that the reader's own notes already say, in its own terms (fit_elements): the scatter not held
# where the reader's gate (line_model) held none, the family's lines missing
_SAID_BY_THE_GATE = ("the scatter: the points' beam energies are not known",
                     "the scatter: other lines 'family' asked, but the scan gave none")


def preset_options(preset, fo, beams, mode, dt_factors=None, shifts_kev=None, rates=None, escape_scale=1.0):
    """(the per-element fit's ``ElementsOptions``, notes) for a preset (#636; ``mcapresets.to_legacy``'s extras) on a
    scan, from ``fitcore.presets.to_options``:

    1. the line's shape (``presets.line_shape``: 'gauss', 'gstep', 'gtail' or 'tail', each held or free at each
       point) and the scatter asked ('model' where the preset holds it);
    2. the reader's gate on the held scatter, ``line_model`` (rule 16: it is held only on scans that cross an edge
       whose main line is in the window, the case checked on real scans): where it holds none, ``to_options`` is given
       no beam energies, so fitcore holds none either; where it holds it, the gate's beams, edge and family lines;
    3. ``to_options`` gives the rest: the background's source and terms, the pulls and bounds, the scatter's parts,
       other lines 'none', the rate blur where a law and the rates are there.

    ``fo``: the window's FitOptions, with which the sum was fitted; they stay the line options (the window's are the
    preset's sum section, ``mcapresets.to_legacy``'s fields). ``mode``: the window's escape mode
    (``fluorescence.escape_mode``), which the per-element fit takes too (#739 step 5). The notes: the gate's, and ``to_options``' words
    that the gate has not said already. A pinned Target (#738 A2) is the gate's family (``line_model``'s
    ``target``)."""
    p, _ = presets.validate(preset)
    shape, _free = presets.line_shape(p['line'])
    asked = 'model' if p['background']['scatter']['on'] else 'none'
    stored = p['target']['family']                    # #738 A2: a pinned Target, the gate's family
    tgt = pinning.value_of(stored) if pinning.mode(stored) == 'pinned' else None
    _, held, beam_kev, edge_kev, lines, notes = line_model(shape, asked, beams, centre_of(fo),
                                                            getattr(fo, 'x_range', None), target=tgt)
    # belt and braces: line_model already returns no beams where it holds no scatter; the guard keeps fitcore from
    # holding one there even if that ever changed
    po = presets.to_options(p, fo, beam_kev=beam_kev if held != 'none' else None, edge_kev=edge_kev, rates=rates,
                            scatter_lines=lines, dt_factors=dt_factors, shifts_kev=shifts_kev)
    eo = replace(po.elements, line_options=fo, strip_escapes=presets.ESCAPES[mode],    # #739 step 5: fitted too
                 escape_scale=float(escape_scale) if mode != 'none' else 1.0)
    # #739 step 4: the series' other peaks as the window's options ask them (they are the line options), and the
    # family's lines placed under the window's beams where the gate held no scatter (it passed none to to_options)
    refam = False
    several = (getattr(fo, 'n_peaks', 1) or 0) > 1 or len(getattr(fo, 'centres', ()) or ()) > 1   # 0: one line, as before
    eo = replace(eo, peaks='series' if several else 'line')
    if p['family']['mode'] != 'none' and eo.beam_kev is None and beams is not None:
        b = np.asarray(beams, float).reshape(-1)
        if np.any(np.isfinite(b)) and float(np.nanmax(b)) <= 200.0:
            eo = replace(eo, beam_kev=list(b))
            if eo.family_lines == 'none':                 # to_options had no beam to guess the family from
                eo = replace(eo, family_lines=p['family']['mode'], family=tgt)
                refam = True
    eo = eo.check()
    gate = asked != 'none' and (held == 'none' or lines is None)
    words = [w for w in po.words
             if not ((gate and w.startswith(_SAID_BY_THE_GATE)) or
                     (refam and w.startswith("the family's lines at the window's edge: no family given")))]
    if p['background']['scatter']['other_lines'] == 'none':     # the family's lines are not asked for: no loss
        notes = [n for n in notes if "family's own other lines are not in the line table" not in n]
    if tgt:                                     # Target's window check said once, by the gate where it ran
        words = [w for w in words if not (w.startswith('Target ') and any(w.startswith(n) for n in notes))]
    return eo, list(notes) + words


def _sum_noise(eo, tres):
    """(``eo``, notes) with the detector's noise the sum's fit measured from the run's elastic (``tres['noise']``,
    source 'run'), where the per-element fit holds the detector's width with the noise from the run (#739 step 3):
    one measurement for both fits, so that the sum and the elements hold the same detector width. Elsewhere ``eo``
    as it is: where the sum's fit did not measure it, the per-element fit measures it itself where the beam is
    given (``elements``' module docs, "Where the width comes from")."""
    if eo.width != 'detector' or not eo.noise_from_run:
        return eo, []
    nz = tres.get('noise') if isinstance(tres, dict) else None
    if not nz or nz.get('source') != 'run':
        return eo, []
    eo = replace(eo, noise_kev=float(nz['kev']), noise_from_run=False).check()
    return eo, ["the detector's width at the noise the sum's fit measured from the run's elastic, %.3g keV"
                % float(nz['kev'])]


def _inputs_of(fo, kw, extra, els, lists, P):
    """What ``fit_elements`` reads before the fit code's options are made: the escape's mode and scale (#548: the
    scan's own, as the sum's strip), and the (E, P) dead-time factors, shifts and rates."""
    mode = fluorescence.escape_mode(kw.get('strip_escapes', True))
    esc = float(kw.get('escape_scale', 1.0)) if mode != 'none' else 1.0
    notes = []                  # #739 step 5: the per-element fit takes the escape mode as Fit lines does
    return dict(mode=mode, esc=esc, notes=notes, dt=dt_factors_of(extra.get('dt_factors'), els, dict(zip(els, lists)), P),
                shifts=_per_element_array(extra.get('shifts'), els, P),
                rates=_per_element_array(extra.get('rate'), els, P))


def _options_of(fo, kw, extra, inputs, tres):
    """(the fit code's ``ElementsOptions``, notes) as ``fit_elements`` makes them: from the preset (``preset_options``
    and the sum's noise, ``_sum_noise``), else a script's line model (``line_model``)."""
    mode, esc, dt, shifts, rates = (inputs[k] for k in ('mode', 'esc', 'dt', 'shifts', 'rates'))
    notes = []
    pre = extra.get('preset')
    if pre is not None:
        eo, said = preset_options(pre, fo, extra.get('beams'), mode, dt, shifts, rates, esc)
        notes += said
        eo, said = _sum_noise(eo, tres)
        notes += said
        if not kw.get('poisson', True):               # #739 step 6: the sum's data weights are the elements' too
            eo = replace(eo, weights='data')
    else:
        shape, scatter, beam_kev, edge_kev, lines, why = line_model(
            extra.get('shape', DEFAULT_SHAPE), extra.get('scatter', DEFAULT_SCATTER), extra.get('beams'),
            centre_of(fo), getattr(fo, 'x_range', None), target=kw.get('target'))
        notes += why
        kept = {k: extra[k] for k in ('background', 'prior_kev', 'fwhm_bounds') if k in extra}
        eo = elements.ElementsOptions(line_options=fo, strip_escapes=presets.ESCAPES[mode], escape_scale=esc, **kept,
                                      dt_factors=dt,
                                      shifts_kev=shifts, rates=rates, shape=shape, scatter=scatter,
                                      beam_kev=beam_kev, edge_kev=edge_kev, scatter_lines=lines,
                                      # #739 step 6: the sum's weights (Fit lines' poisson) are the elements' too
                                      weights='poisson' if kw.get('poisson', True) else 'data')
    return eo, notes


def gated_options(options, P):
    """(the fit code's ``ElementsOptions``, notes) for ``options`` (``fitlines.elements_options``) on a series of
    ``P`` points with no elements given and no sum's result yet: made as ``fit_sum`` makes them for the engine's
    models (``_options_of``: the preset behind the reader's gate on the held scatter, ``preset_options``, with the
    options' beams). What ``fitlines.Plan.engine_options`` resolves, so that its words and the elements' part are
    the gate's (after #809), and the options the engine fits the sum alone with under 'per-element'."""
    fo, kw, extra = _split_options(options)
    inputs = _inputs_of(fo, kw, extra, [], [], P)
    eo, said = _options_of(fo, kw, extra, inputs, None)
    return eo, list(inputs['notes']) + list(said)


def elements_options_of(spectra, total, options, sum_result):
    """The fit code's ``ElementsOptions`` that ``fit_elements(spectra, total, options, sum_result=sum_result)`` fits
    with, made the same way, without fitting: what the Fit setup tab's previews (#738) hand ``elements.fit_point``
    after an edit, so that a change of only its point-level options refits the shown points alone (any other change
    makes ``fit_point`` raise ValueError: fit the series again). Raises what making them raises."""
    fo, kw, extra = _split_options(options)
    els = sorted(spectra)
    P = len(total)
    lists = [(list(spectra[e]) + [None] * P)[:P] for e in els]
    return _options_of(fo, kw, extra, _inputs_of(fo, kw, extra, els, lists, P), sum_result)[0]


def fit_elements(spectra, total, options, progress=None, sum_result=None):
    """The sum fitted as the window fits it (``fluorescence.fit_line_series``, unchanged), then the fit code's
    ``elements.fit_elements`` on the elements and the sum, converted by ``from_fitcore`` (module docs).

    ``sum_result``: the sum's fit already made (what ``fit_line_series`` returned for ``total``, or the method chosen
    from the conditions): it is kept as ``total`` and the sum is not fitted again. Fit lines fits and draws the sum
    first, then passes its result here (owner, 2026-12-10: "do the individual fits after the sum and sum fit results
    plotting").

    ``spectra``: {element number: [(N,3) energy/y/sigma per point, or None where the element is absent]}; ``total``:
    [(N,3) per point], the points of the result (P = len(total)); ``options``: see ``_split_options``. The
    per-element options: 'dt_factors' ({element: (P,)} or (E, P) in sorted element order; ``dt_factors_of``),
    'shifts' and 'rate' ({element: (P,)}: the fit code records them; the rate blur, rung 5, uses the rates);
    'beams' (each point's beam energy, keV, which the scatter held needs); 'preset' (#636, the window's: every part
    of the per-element fit from ``fitcore.presets.to_options``, behind the reader's gate on the held scatter,
    ``preset_options``); without one, a script's line model (``line_model``, #632): 'shape' (default
    ``DEFAULT_SHAPE``, 'tail') and 'scatter' (default ``DEFAULT_SCATTER``, 'model').
    ``progress``: two stages (one with ``sum_result``), the sum and the fit code's fit, which steps the bar through its
    parts (the series' sum, the scatter's shapes and sizing, the line's shapes, each point; xrf-fitbench #56) and stops
    between them on Cancel (``Cancelled`` is raised). A failure of the fit code's stage (or of the conversion) does not take the sum with it: the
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
    inputs = _inputs_of(fo, kw, extra, els, lists, P)
    notes = list(inputs['notes'])
    try:
        # inside the try: options fitcore refuses fail this stage alone, the sum stands
        eo, said = _options_of(fo, kw, extra, inputs, tres)
        notes += said
        with prog.stage(1, None, stage_label(eo.scatter)) as st:
            fc = elements.fit_elements(lists, list(total), eo, progress=st)
        steps = {e: np.array([_step(d) for d in lst]) for e, lst in zip(els, lists)}
        out = from_fitcore(fc, els, steps, tres)
    except Cancelled:
        raise
    except Exception as e:      # the fit code's stage alone failed: the sum stands, as with the per-element fits off
        why = '%s: %s' % (type(e).__name__, str(e).split('\n')[0][:120])
        nan = np.full(P, np.nan)
        return ElementsFit('', tres, {}, dict(I=nan, dI=nan.copy(), method=''), {}, failed=why)
    prog.check()
    for e in els:
        out.flags[e]['notes'] = out.flags[e]['notes'] + notes
    return out


# ---- Fit lines through the one entry (#739 step 9: fitcore.model's two halves, fit_sum then fit_rest) ------------

def _lists_of(spectra, P):
    els = sorted(spectra or {})
    return els, [(list(spectra[e]) + [None] * P)[:P] for e in els]


def fit_sum(data, po, spectra=None, options=None, progress=None, on_fit=None, **kw):
    """Fit lines' first half through the one entry, ``fitcore.model.fit_sum`` (#739 step 9a, its module docs): the
    Sum of the series ``data`` under ``po`` (the entry's options, ``fitlines.Plan.engine_options``). ``kw``:
    ``fit_sum``'s keywords (``beam_kev``, ``noise_set``, ``escape_scale``, ``recommend``, ``experiment_type``, and
    ``on_method``: with ``recommend``, called as each fit tried starts, while ``on_fit`` gets each of its points).

    Under 'two-models' (every built-in) this is Fit lines' own fit, as before. Under 'per-element' and 'fit-lines' the
    engine fits the elements in this half too: ``spectra`` ({element: [spectrum per point]}, or None: the sum alone)
    and ``options`` (``fitlines.elements_options``: the window's own) give it the window's ``ElementsOptions``, made
    as ``fit_elements`` makes them (the reader's gate on the held scatter, ``_options_of``; no sum result yet, so no
    noise of its), and their notes are kept in the result's 'elements_notes' for ``fit_rest``. Returns the entry's
    result dict, 'main' not yet named."""
    from .fitcore import model
    elements = eo = None
    notes = []
    if po.fit.get('model', 'two-models') != 'two-models' and options is not None:
        fo, okw, extra = _split_options(options)
        P = len(data)
        els, lists = _lists_of(spectra, P)
        inputs = _inputs_of(fo, okw, extra, els, lists, P)
        eo, said = _options_of(fo, okw, extra, inputs, None)
        notes = list(inputs['notes']) + list(said)
        elements = lists
    both = model.fit_sum(data, po, elements=elements, elements_options=eo, progress=progress, on_fit=on_fit, **kw)
    if notes:
        both['elements_notes'] = notes
    return both


def fit_rest(spectra, total, options, both, po=None, progress=None, on_point=None):
    """Fit lines' second half through the one entry, ``fitcore.model.fit_rest`` (#739 step 9a): the elements of
    ``spectra`` after the sum ``total`` and its result ``both`` (``fit_sum``'s, not fitted again), and the main result
    named. Under 'two-models' the engine runs here with the window's own ``ElementsOptions`` (``_options_of`` with the
    sum's result, as ``fit_elements(..., sum_result=both)`` makes them: the same numbers, bit for bit); under the
    others the engine ran in ``fit_sum`` and only the main result is named. The engine's fit is converted by
    ``from_fitcore`` as before; a failure of the engine's stage (or of the conversion) leaves the sum standing (the
    ``ElementsFit``'s ``failed`` says why) and the main result the sum's. ``options``: as ``fit_elements``'; ``po``:
    the entry's options (``fitlines.Plan.engine_options``; None where ``options`` give the elements' own). ``both`` is
    never written into (the entry completes a copy): one sum result serves several calls, the previews' refits with
    worker processes off among them (the review's B1). ``on_point(k, PointFit)``: the engine's point k as it is made,
    under 'two-models' where the engine runs here (#743's live display; the result does not depend on it).

    Returns {'elements': the reader's ``ElementsFit``, 'main': 'sum' or 'combined', 'main_asked', 'model', 'words':
    the entry's words}."""
    from .fitcore import model
    fo, kw, extra = _split_options(options)
    prog = ensure(progress)
    P = len(total)
    els, lists = _lists_of(spectra, P)
    prog.start(1, 'Fitting the elements')
    tres = {k: v for k, v in both.items() if k not in ('elements', 'elements_notes')}
    inputs = _inputs_of(fo, kw, extra, els, lists, P)
    notes = list(inputs['notes'])
    try:
        if both.get('model', 'two-models') == 'two-models':
            eo, said = _options_of(fo, kw, extra, inputs, tres)
            notes += said
            with prog.stage(1, None, stage_label(eo.scatter)) as st:
                both = model.fit_rest(dict(tres, elements=None), po, lists, list(total), elements_options=eo,
                                      progress=st, on_point=on_point)
        else:
            notes += list(both.get('elements_notes') or [])
            both = model.fit_rest(dict(both), po, lists, list(total))
        steps = {e: np.array([_step(d) for d in lst]) for e, lst in zip(els, lists)}
        out = from_fitcore(both['elements'], els, steps, tres)
    except Cancelled:
        raise
    except Exception as e:      # the engine's stage alone failed: the sum stands, as with the per-element fits off
        why = '%s: %s' % (type(e).__name__, str(e).split('\n')[0][:120])
        nan = np.full(P, np.nan)
        out = ElementsFit('', tres, {}, dict(I=nan, dI=nan.copy(), method=''), {}, failed=why)
        both = model.fit_rest(dict(both, elements=None), po, None, list(total))     # no element: the sum's
    else:
        prog.check()
        for e in els:
            out.flags[e]['notes'] = out.flags[e]['notes'] + notes
    return dict(elements=out, main=both['main'], main_asked=both.get('main_asked', 'sum'),
                model=both.get('model', 'two-models'), words=list(both.get('words') or []))
