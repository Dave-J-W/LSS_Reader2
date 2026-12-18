"""The MCA tab's "Compare presets" (#636 §4, the spec of the MCA fit options as presets): the presets the user picks,
fitted on the spectra Fit lines fitted by the fit code's ``fitcore.presets.compare`` (gidder's), for the pages D1 to D9
(views/mcacompare.py). GUI-free. No fit and no statistic of a fit is made here: every number is compare's, and the
pages' series are read from its Comparison (the one quantile here is D4's line, compare's own F test's 95 % point
put as a drop in deviance; D4's trace adds compare's per-element deviances).

- ``available()``: whether ``lss_core.fitcore.presets`` has ``compare`` yet; it comes with gidder's sync, and until
  then the view says ``WAITS``.
- ``choices(in_use, store)``: the presets offered, ``default_picks`` (the one in use plus built-ins 1, 3 and 5,
  ``DEFAULT_IDS``) and the name of the one in use.
- ``inputs(...)``: what compare is given, from Fit lines' plan and the per-element series exactly as Fit lines' own
  per-element fits are given them (``fitlines.elements_options``; the reader's gate on the held scatter,
  ``mcaelements_fit.line_model``), so that a preset compared gives the numbers Fit lines would give with it, before
  the pile-up correction.
- ``compare_job(progress, inp)``: the module-level job for ``procjob`` (a process of its own; Stop keeps the presets
  finished: the Comparison comes back with ``stopped`` True).
- ``build(...)``: the kept record, ``CompareData`` (in memory only), keyed by the window to the spectra on show.
- The pages' series (``stat``, ``along``, ``tops``, ``delta``, ``lr_line``, ``source``), the D8 and D9 rows
  (``health_rows``, ``summary_rows``), D9's workbook item (``workbook_item``: a saved result of kind 'preset compare',
  since the workbook keeps seven sheets), one preset's ElementsData for Element checks (``elements_data_of``, with
  Fit lines' pile-up correction), D6's summed rates (``summed_rates``, one implementation for both views) and the
  message after a comparison (``done_text``).
"""
import copy
import dataclasses
import importlib
import math

import numpy as np

from . import mcaelements_fit, mcaelements_store, mcapresets, plotstyle
from .mcaelements_store import _arr

PRESETS_MODULE = 'lss_core.fitcore.presets'
WAITS = "waits for the fit code's presets.compare (lss_core.fitcore.presets)"
DEFAULT_IDS = ('gauss', 'tail', 'tail-scatter')     # built-ins 1, 3 and 5 of fitcore.presets.BUILT_IN (spec §4)
MAX_PRESETS = len(plotstyle.PRESET_COLOURS)         # one colour each
LINE_P = 0.05                                       # D4's line where compare gives no LINE_P
KIND = 'preset compare'                             # D9's workbook result
LABEL = 'Compare'

import_error = None   #: why the last import of the presets module failed otherwise than ImportError, else None


def compare_function():
    """the fit code's ``compare`` (``lss_core.fitcore.presets.compare``), or None while it is not there. A module that
    raises anything but ImportError is taken as not there, so the window stays up and says ``WAITS``; the error is
    kept in ``import_error``, which says what the last attempt gave (None after a success or a plain ImportError)."""
    global import_error
    try:
        m = importlib.import_module(PRESETS_MODULE)
    except ImportError:
        import_error = None
        return None
    except Exception as e:                       # a broken sync: off, and say why
        import_error = '%s: %s' % (type(e).__name__, e)
        return None
    import_error = None
    fn = getattr(m, 'compare', None)
    return fn if callable(fn) else None


def available():
    return compare_function() is not None


COMPARE_MODULE = 'lss_core.fitcore.compare'


def compare_line_p():
    """D4's line's p: the ``LINE_P`` of compare (an attribute of the function, as the test double has it, else of
    its module ``lss_core.fitcore.compare``, where the real one keeps it: ``presets.compare`` is a plain wrapper),
    else this module's ``LINE_P``."""
    fn = compare_function()
    v = getattr(fn, 'LINE_P', None)
    if v is None and fn is not None:
        try:
            v = getattr(importlib.import_module(COMPARE_MODULE), 'LINE_P', None)
        except Exception:                        # a broken sync: the default, as compare_function stays up
            v = None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return LINE_P
    return v if 0.0 < v < 1.0 else LINE_P


# ---- the presets offered --------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Choice:
    name: str        #: unique: the list's text, the legends' and compare's preset name
    preset: dict     #: validated, ``meta['name']`` set to ``name``
    tip: str         #: the list item's tooltip: fitcore's tip of a built-in, the edits of the others


def named(preset, name):
    """A validated deep copy of ``preset`` whose ``meta['name']`` is ``name`` (the name compare reports it by)."""
    q = copy.deepcopy(mcapresets.validate(preset)[0])
    q['meta']['name'] = name
    return q


def _unique(name, taken):
    out, k = name, 2
    while out in taken:
        out, k = '%s (%d)' % (name, k), k + 1
    return out


def choices(in_use, store=None):
    """(the presets offered, the in-use one's name): the built-ins by their labels in BUILT_IN's order, then the user's
    presets in ``store`` by name (``mcapresets.user_names``). The preset in use (``in_use``) is the item it equals
    (``mcapresets.same``: meta and the detector noise aside); where it equals none (edited, not saved) it is an item of
    its own, first, 'In use: <label> (modified)'."""
    store = {k: v for k, v in (store or {}).items() if isinstance(v, dict)}
    out = []
    for b in mcapresets.BUILT_IN:
        label = mcapresets.label(b, False)
        out.append(Choice(label, named(b, label), mcapresets.BUILT_IN_TIPS.get(b['meta']['id'], '')))
    for n in mcapresets.user_names(store):
        if n in {c.name for c in out}:
            continue
        ed = mcapresets.edits(store[n])
        out.append(Choice(n, named(store[n], n), 'Your preset' + (': ' + '; '.join(ed) if ed else
                                                                  ', with its built-in\'s per-element fit')))
    used = next((c.name for c in out if mcapresets.same(c.preset, in_use)), None)
    if used is None:
        name = _unique('In use: ' + mcapresets.label(in_use, True), {c.name for c in out})
        ed = mcapresets.edits(in_use)
        out.insert(0, Choice(name, named(in_use, name), 'The preset in use now, edited in the Fit options and not '
                             'saved' + (': ' + '; '.join(ed) if ed else '')))
        used = name
    return out, used


def default_picks(choices_, in_use_name):
    """The presets ticked at first (spec §4): the one in use and built-ins 1, 3 and 5 (``DEFAULT_IDS``), once each, in
    the list's order."""
    want = {in_use_name} | {mcapresets.label(mcapresets.built_in(i), False) for i in DEFAULT_IDS}
    return [c.name for c in choices_ if c.name in want]


# ---- what compare is given ------------------------------------------------------------------------------------------

@dataclasses.dataclass
class CompareInputs:
    presets: list            #: validated dicts, ``meta['name']`` the display name, in the order picked
    spectra: list            #: the sum's series, (N, 3) keV/y/sigma per point (Fit lines' ``plan.data``)
    elements: object         #: per element (``numbers``' order) its series per point (None where absent), or None
    numbers: tuple           #: the detector element numbers of ``elements``
    line_options: object     #: Fit lines' FitOptions (``plan.options``: the window, the centres)
    beam_kev: object         #: (P,) keV where the gate holds the scatter, else None
    edge_kev: object
    scatter_lines: object
    dt_factors: object       #: (E, P) (``mcaelements_fit.dt_factors_of``), or None
    reference: str
    notes: list              #: the gate's notes (why the scatter is not held), said with the result
    escape_scale: float = 1.0  #: Fit lines' scan's own Si escape scale (``plan.fit``, #548), its strip's (#753)


def inputs(presets, plan, spectra, dt=None, beams=None, reference=None):
    """What ``compare`` is given for ``presets`` (``Choice.preset`` dicts, in the order picked) on Fit lines' ``plan``
    (``fitlines.Plan`` of the spectra on show) and the per-element ``spectra`` ({element: [series per point, None where
    absent]}: the window's ``mcaElementsSeries`` or the layout's ``fitlines.elements_inputs``), with ``dt``
    (``fitlines.elements_dt_factors``) and ``beams`` (``fitlines.elements_beams`` or ``pars_beams``), as Fit lines'
    per-element fits get them (``fitlines.elements_options``). The held scatter passes the reader's gate
    (``mcaelements_fit.line_model``, rule 16: held only where the scan crosses an edge whose main line is in the
    window); where the gate holds none, compare is given no beam energies, so no preset holds it, as in Fit lines
    (``mcaelements_fit.preset_options``). No rates are given: Fit lines gives none yet (``mcapresets.WAITS``). The
    escape is stripped at the scan's own scale where Fit lines measured one (``plan.fit['escape_scale']``, #548), as
    its per-element fits strip it (#753: at Reed's fraction, the preset in use read areas up to 0.2 % off Fit lines').
    ``spectra`` empty or None: the sum alone, compared as one element. ``reference``: a preset's name, else the
    first."""
    fo = plan.options
    P = len(plan.data)
    els = sorted(spectra or {})
    lists = [(list(spectra[e]) + [None] * P)[:P] for e in els] if els else None
    _shape, held, beam_kev, edge_kev, lines, notes = mcaelements_fit.line_model(
        'tail', 'model', beams, mcaelements_fit.centre_of(fo), getattr(fo, 'x_range', None),
        target=(plan.fit or {}).get('target'))           # #738 A2: Fit lines' Target, the gate's family
    if held == 'none':
        beam_kev = edge_kev = lines = None
    dtf = mcaelements_fit.dt_factors_of(dt, els, dict(zip(els, lists)), P) if (els and dt is not None) else None
    names = [p['meta']['name'] for p in presets]
    return CompareInputs(presets=[copy.deepcopy(p) for p in presets],
                         spectra=[np.asarray(d, float).copy() for d in plan.data], elements=lists, numbers=tuple(els),
                         line_options=fo, beam_kev=None if beam_kev is None else np.asarray(beam_kev, float),
                         edge_kev=edge_kev, scatter_lines=lines, dt_factors=dtf,
                         reference=reference if reference in names else (names[0] if names else None),
                         notes=list(notes), escape_scale=float((plan.fit or {}).get('escape_scale', 1.0)))


def compare_job(progress, inp):
    """the fit code's ``fitcore.presets.compare`` on ``inp`` (CompareInputs): the job of "Compare" (procjob). Its
    ``progress`` has one stage per preset; a cancel is compare's to catch (it keeps the presets finished, the rest
    failed 'stopped', ``stopped`` True), so a soft stop (procjob's ``soft_stop_s``) brings back what was done. Raises
    ImportError before gidder's sync (the window does not offer it then: ``available``)."""
    fn = compare_function()
    if fn is None:
        raise ImportError(WAITS)
    return fn(inp.presets, inp.spectra, None, elements=inp.elements, line_options=inp.line_options,
              beam_kev=inp.beam_kev, edge_kev=inp.edge_kev, rates=None, dt_factors=inp.dt_factors,
              scatter_lines=inp.scatter_lines, reference=inp.reference, progress=progress,
              escape_scale=float(getattr(inp, 'escape_scale', 1.0)))


# ---- the kept record ------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class CompareData:
    """What the Compare presets pages draw: compare's Comparison of the points Fit lines fitted, with the names it was
    given (compare's rows are in that order) and what the pages and Element checks need beside it. Nothing in it is a
    fit made here."""
    comparison: object
    presets: list               #: the presets compared, in order (validated, named)
    names: tuple                #: their display names
    row_names: tuple            #: compare's Row.name of each (the names its methods take)
    reference: str              #: the display name of the reference compare used
    frame: np.ndarray
    x: dict                     #: frame, q, energy (P,) each
    numbers: tuple              #: the detector elements compared ( (): the sum alone)
    steps: dict                 #: element -> (P,) its channel width (keV), for elements_data_of
    sum_step: float
    rates: object               #: (P,) the summed rate (Mcps) or None: D6's x
    line_p: float = LINE_P
    notes: list = dataclasses.field(default_factory=list)
    seconds: float = float('nan')
    key: object = None          #: set by the window (mcaElementsKeyOf)
    stopped: bool = False

    @property
    def P(self):
        return len(self.frame)

    def colour(self, name):
        return plotstyle.PRESET_COLOURS[self.names.index(name) % len(plotstyle.PRESET_COLOURS)]

    def row(self, name):
        return self.comparison.rows[self.names.index(name)]

    def rname(self, name):
        return self.row_names[self.names.index(name)]

    def ok(self, name):
        return not str(getattr(self.row(name), 'failed', '') or '')

    def drawn(self):
        """The presets with a fit, in order."""
        return [n for n in self.names if self.ok(n)]

    def failed_names(self):
        return [n for n in self.names if not self.ok(n)]

    def scatter_names(self):
        """The presets drawn that hold the scatter (their ``background.scatter.on``)."""
        return [n for n, p in zip(self.names, self.presets) if self.ok(n) and p['background']['scatter']['on']]


def build(cmp, inp, frame, x, rates=None, seconds=float('nan'), stopped=False, line_p=None):
    """A CompareData of compare's result ``cmp`` for ``inp`` (CompareInputs) on the points ``frame`` with their x axes
    ``x``. ``rates``: the summed rate per point (Mcps) or None; ``stopped``: Stop was pressed (or compare says so);
    ``line_p``: D4's line's p (None: compare's, ``compare_line_p``).
    Rows not one per preset, or spectra not one per frame, raise ValueError (the window passed other spectra)."""
    rows = list(getattr(cmp, 'rows', None) or [])
    names = tuple(p['meta']['name'] for p in inp.presets)
    if len(rows) != len(names):
        raise ValueError('%d rows for %d presets' % (len(rows), len(names)))
    frame = np.asarray(frame, float).reshape(-1)
    P = len(frame)
    if len(inp.spectra) != P:
        raise ValueError('%d spectra for %d frames' % (len(inp.spectra), P))
    row_names = tuple(str(r.name) for r in rows)
    ref = getattr(cmp, 'reference', None)
    reference = names[row_names.index(ref)] if ref in row_names else (inp.reference or names[0])
    steps = {e: np.array([mcaelements_fit._step(d) for d in lst]) for e, lst in zip(inp.numbers, inp.elements or [])}
    return CompareData(comparison=cmp, presets=[copy.deepcopy(p) for p in inp.presets], names=names,
                       row_names=row_names, reference=reference, frame=frame, x=dict(x or {}),
                       numbers=tuple(inp.numbers), steps=steps,
                       sum_step=mcaelements_fit._step(inp.spectra[0]) if inp.spectra else float('nan'),
                       rates=None if rates is None else _arr(rates, P), line_p=float(line_p or compare_line_p()),
                       notes=list(inp.notes), seconds=float(seconds),
                       stopped=bool(stopped or getattr(cmp, 'stopped', False)))


# ---- D6's x: the summed rate ----------------------------------------------------------------------------------------
# One convention in both views: each element's counts per second of preset time with the dead-time factor f taken out
# (ElementSpectra.rate's), summed over the elements in use. lss_core.pileup.element_rates, which the pile-up correction
# (#421) reads, keeps f in (about 1 % higher at these rates); the layout's rates come that way and f is divided out.

def summed_rates(rates, dt_factors=None):
    """D6's x: the summed rate per point, (P,) Mcps, NaN where no element has a rate; None where no point has one.
    ``rates``: (P, E) each element's rate in counts per second, NaN where absent or unknown. ``dt_factors``: None
    where the rates have the dead-time factor taken out already (ElementSpectra.rate: the window's
    ``point_rates``), else (P, E) the factors f to divide out (the layout's ``result_rates``, from
    ``pileup.element_rates``, which keeps f in); a factor not finite or not above 0 is taken as 1."""
    r = np.asarray(rates, float)
    if r.ndim != 2 or not r.size:
        return None
    if dt_factors is not None:
        f = np.asarray(dt_factors, float)
        f = np.where(np.isfinite(f) & (f > 0), f, 1.0)
        r = r / f
    ok = np.isfinite(r)
    out = np.where(ok.any(axis=1), np.where(ok, r, 0.0).sum(axis=1) / 1e6, np.nan)
    return out if np.isfinite(out).any() else None


def point_rates(ents, elements):
    """(P, E) the window's rates: per spectrum its (ElementSpectra, point) in ``ents``, each of ``elements``' counts
    per second with the dead-time factor taken out (``ElementSpectra.rate``), NaN where the file lacks the element or
    it is absent at that point. For ``summed_rates`` (no ``dt_factors``)."""
    elements = list(elements)
    out = np.full((len(ents), len(elements)), np.nan)
    for k, (es, p) in enumerate(ents):
        row = np.asarray(es.rate()[p], float)
        for j, e in enumerate(elements):
            if e in es.elements:
                out[k, j] = row[es.elements.index(e)]
    return out


def result_rates(flu, dt=None):
    """(rates, factors) for ``summed_rates`` from the experiment layout's result: ``flu.rate_source()`` (the
    FluorescenceResult's per-element rates, #421: ``pileup.element_rates``, counts times f over the preset count
    time), and the dead-time factors ``dt`` ({element: [f per point]}, the FluoResult's ``element_dt``, 1 where the
    files give none) lined up with its elements (1 for one ``dt`` lacks), so that ``summed_rates`` takes f out as the
    window's rates have it. (None, None) where the result has no rates or they cannot be read (the MCA files gone or
    changed). Reads the MCA files: call it off the window's thread."""
    src = getattr(flu, 'rate_source', None)
    if src is None:
        return None, None
    try:
        rates, numbers, _measured = src()
    except (OSError, ValueError, IndexError, KeyError):
        return None, None
    rates = np.asarray(rates, float)
    if rates.ndim != 2:
        return None, None
    P = rates.shape[0]
    f = np.ones_like(rates)
    for j, e in enumerate(list(numbers)[:rates.shape[1]]):
        col = (dt or {}).get(e)
        if col is not None and len(col) == P:
            f[:, j] = np.asarray(col, float)
    return rates, f


# ---- the pages' series ----------------------------------------------------------------------------------------------

def _points(cd, name):
    return (getattr(cd.comparison, 'points', None) or {}).get(cd.rname(name)) or {}


def stat(cd, name, key, element=None):
    """compare's per-point statistic ``key`` of preset ``name``, of the sum (``element`` None) or of element index
    ``element``: (P,) float, NaN where there is none."""
    return _arr(_group(cd, name, element).get(key), cd.P)


def row_series(cd, name, field):
    """compare's Row array ``field`` ('areas', 'errors', 'chi2_dof', ...) of ``name``, (P,) NaN where none."""
    return _arr(getattr(cd.row(name), field, None), cd.P)


def along(cd, name):
    """D2's series of ``name`` (P,): ``area`` and ``err`` (compare's combined); ``vs_ref_pct`` = 100 (a / a_ref − 1);
    ``vs_ref_sigma`` = (a − a_ref) / err_ref, in the reference's errors; ``median_pct`` = 100 (a / median(a) − 1), its
    area over its own median along the scan; ``chi2_dof``. NaN where a number is missing or a division fails."""
    with np.errstate(all='ignore'):
        a, e = row_series(cd, name, 'areas'), row_series(cd, name, 'errors')
        ra, re = row_series(cd, cd.reference, 'areas'), row_series(cd, cd.reference, 'errors')
        ok = np.isfinite(a)
        med = float(np.median(a[ok])) if ok.any() else np.nan
        out = dict(area=a, err=e, vs_ref_pct=100.0 * (a / ra - 1.0), vs_ref_sigma=(a - ra) / re,
                   median_pct=100.0 * (a / med - 1.0), chi2_dof=row_series(cd, name, 'chi2_dof'))
    for v in out.values():
        v[~np.isfinite(v)] = np.nan
    return out


def _group(cd, name, element=None):
    """compare's per-point statistics of ``name``: the sum's fit's (``points[name]['total']``, ``element`` None) or
    element index ``element``'s; {} where there are none."""
    pts = _points(cd, name)
    if element is None:
        return pts.get('total') or {}
    el = list(pts.get('elements') or [])
    return (el[element] if 0 <= element < len(el) else None) or {}


def point_lists(cd, name, key, element=None):
    """compare's per-point lists ``key`` ('words' or 'at_bound') of ``name``, of the sum's fit (``element`` None) or of
    element index ``element``, as ``stat`` reads its numbers (compare keeps them with each fit's statistics,
    ``points[name]['total']``): P lists of str."""
    v = list(_group(cd, name, element).get(key) or [])[:cd.P]
    out = [[str(w) for w in (x or [])] for x in v]
    return out + [[] for _ in range(cd.P - len(out))]


def bound_mask(cd, name):
    """True per point where a parameter of ``name``'s fit sits at a bound (a non-empty ``at_bound``)."""
    return np.array([bool(b) for b in point_lists(cd, name, 'at_bound')], bool)


def curves(cd, name, i, element=None):
    """compare's curves of ``name`` at point ``i`` (x, data, sigma, model, background, held, core, tail, step,
    pearson), or None where there is no fit."""
    if not cd.ok(name):
        return None
    try:
        return cd.comparison.curves(cd.rname(name), int(i), element)
    except (IndexError, KeyError, ValueError):
        return None


def tops(cd, name):
    """The top of ``name``'s model at each point (counts): D5's x. NaN where there is no fit."""
    out = np.full(cd.P, np.nan)
    for i in range(cd.P):
        c = curves(cd, name, i)
        m = None if c is None else c.get('model')
        if m is not None and np.isfinite(np.asarray(m, float)).any():
            out[i] = float(np.nanmax(np.asarray(m, float)))
    return out


def delta(cd, name):
    """(ΔD, Δ fitted parameters) of ``name`` against the reference per point, D4's trace: ΔD = D_name − D_reference,
    the deviance of each added over the elements (``_added`` of compare's per-element 'deviance', NaN where no element
    was fitted), which is what compare's F test of a nested pair uses, so the trace and the line (``lr_line``) cannot
    disagree; Δ fitted parameters is compare's ``delta``'s. NaN where either has no fit, and everywhere compare's
    ``delta`` is NaN (the two fitted to other channels: another window or escape strip)."""
    nan = np.full(cd.P, np.nan)
    try:
        d, k = cd.comparison.delta(cd.rname(name))
    except (KeyError, ValueError, TypeError, AttributeError):
        return nan, nan.copy()
    d, k = _arr(d, cd.P), _arr(k, cd.P)
    with np.errstate(all='ignore'):
        dd = _added(cd, name, 'deviance') - _added(cd, cd.reference, 'deviance')
    return np.where(np.isfinite(d), dd, np.nan), k


def nested_pairs(cd):
    """[(a, b, Pair)] of compare's nested pairs (``a``'s model is ``b``'s with parameters fixed), display names."""
    by = dict(zip(cd.row_names, cd.names))
    return [(by[p.a], by[p.b], p) for p in getattr(cd.comparison, 'pairs', None) or [] if p.a in by and p.b in by]


def _added(cd, name, key):
    """compare's per-point statistic ``key`` of ``name`` added over the elements, as compare adds them for its tests
    (``fitcore.compare.Comparison``: NaN where no element was fitted at a point); the sum's fit's where compare fitted
    the sum as one element."""
    els = list(_points(cd, name).get('elements') or [])
    if not els:
        return np.full(cd.P, np.nan)
    v = np.array([_arr(g.get(key), cd.P) for g in els], float)
    ok = np.isfinite(np.array([_arr(g.get('chi2'), cd.P) for g in els], float)).any(axis=0)
    return np.where(ok, np.nansum(np.where(np.isfinite(v), v, 0.0), axis=0), np.nan)


def lr_line(cd, name):
    """(y, Pair) of D4's line for ``name`` against the reference, or None where the two are not a nested pair: per
    point (P,), the drop in deviance at which compare's own test of the pair (``fitcore.compare``'s quasi-likelihood F
    test, whose median p the Pair carries) crosses its 1 − ``line_p`` point:

        ΔD_crit = F_crit · k · X2_b / dof_b,    F_crit = F.isf(line_p; k, dof_b)

    with k the pair's extra fitted parameters at that point (``Pair.extra``, the elements added) and X2_b, dof_b the
    larger model's Pearson χ² and dof, the elements added (``_added``). Dividing by X2_b / dof_b allows for the scatter
    beyond Poisson that both models share, as compare's test does; a plain χ² reference would call nearly every term
    warranted on real scans (χ²/dof 1.2 to 4). D4's trace is the deviance's ΔD (``delta``), so a point lies beyond the
    line exactly where compare's p is below ``line_p``. y is on the side the ΔD of ``name`` − reference falls when the
    extra is warranted: below 0 where the reference is nested in ``name``, above where ``name`` is nested in the
    reference. NaN at a point where k is not above 0 or a number is missing."""
    from scipy import stats
    for a, b, p in nested_pairs(cd):
        if (a, b) == (cd.reference, name):
            sign = -1.0
        elif (a, b) == (name, cd.reference):
            sign = 1.0
        else:
            continue
        k = np.abs(_arr(getattr(p, 'extra', None), cd.P))
        x2, dof = _added(cd, b, 'chi2'), _added(cd, b, 'dof')
        with np.errstate(all='ignore'):
            ok = np.isfinite(k) & (k > 0) & np.isfinite(x2) & np.isfinite(dof) & (dof > 0)
            f = stats.f.isf(cd.line_p, np.where(ok, k, 1.0), np.where(ok, dof, 1.0))
            y = np.where(ok, sign * f * k * x2 / np.where(ok, dof, 1.0), np.nan)
        return y, p
    return None


def source(cd, name):
    """D7's below-edge source of ``name`` (compare's ``scatter_source``, the sum's): dict(x, data, model, resid,
    words, fitted_by, dev_dof, shape_words); ``resid`` = (data − model)/√model. The arrays are None where the shape does
    not carry them, as fitcore's ``scatter.ScatterShape`` does not (since the sync: its fields are e0, params, errors,
    dev, dof, lines, ok and words; the source sum it was fitted on is not kept), so D7 says ``NO_SOURCE`` and gives the
    words. ``dev_dof``: the shape fit's deviance per dof (NaN where not given); ``shape_words``: the shape's own words,
    with 'not a usable source fit' where its ``ok`` is False. None for a preset without the scatter."""
    try:
        s = cd.comparison.scatter_source(cd.rname(name))
    except (KeyError, ValueError, AttributeError):
        s = None
    if not s:
        return None
    sh = s.get('shape')
    x, d, m = (getattr(sh, k, None) for k in ('x', 'data', 'model'))
    resid = None
    if x is not None and d is not None and m is not None:
        d, m = np.asarray(d, float), np.asarray(m, float)
        with np.errstate(all='ignore'):
            resid = (d - m) / np.sqrt(np.maximum(m, 1e-12))
    try:
        dev_dof = float(sh.dev) / float(sh.dof) if float(getattr(sh, 'dof', 0) or 0) > 0 else float('nan')
    except (AttributeError, TypeError, ValueError):
        dev_dof = float('nan')
    said = [str(w) for w in (getattr(sh, 'words', None) or [])]
    if getattr(sh, 'ok', True) is False:
        said.insert(0, 'not a usable source fit')
    return dict(x=None if x is None else np.asarray(x, float), data=d, model=m, resid=resid,
                words=str(s.get('source') or ''), fitted_by=dict(zip(cd.row_names, cd.names)).get(s.get('fitted_by'),
                                                                                                  s.get('fitted_by')),
                dev_dof=dev_dof, shape_words=said)


# ---- D8 and D9 ------------------------------------------------------------------------------------------------------

HEALTH_KEYS = ('at_bound', 'not_converged', 'no_error', 'pulled', 'seconds')
HEALTH_HEADS = ('points at a bound', 'not converged', 'no area error', 'pulled', 'time (s)')


def _median(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return float(np.median(v)) if v.size else float('nan')


def _seconds(r):
    s = getattr(r, 'seconds', None)
    try:
        return float(s)
    except (TypeError, ValueError):
        return float('nan')


def health_rows(cd):
    """D8, one dict per preset in order: ``preset``; the points with a parameter at a bound, not converged (the fit code's
    words say 'not converged'), with an area but no area error, pulled (words beginning 'pulled'); ``seconds``;
    ``failed`` (compare's, '' when ok)."""
    out = []
    for n in cd.names:
        r = cd.row(n)
        words = point_lists(cd, n, 'words')
        a, e = stat(cd, n, 'area'), stat(cd, n, 'area_err')
        out.append(dict(preset=n, at_bound=int(bound_mask(cd, n).sum()),
                        not_converged=sum(any('not converged' in w for w in ws) for ws in words),
                        no_error=int(np.sum(np.isfinite(a) & ~np.isfinite(e))),
                        pulled=sum(any(w.startswith('pulled') for w in ws) for ws in words),
                        seconds=_seconds(r), failed=str(getattr(r, 'failed', '') or '')))
    return out


SUMMARY_KEYS = ('area_vs_ref_pct', 'chi2_dof', 'abs_r1', 'runs_z', 'at_bound', 'seconds')   # the workbook's columns
SUMMARY_HEADS = ('median area − reference (%)', 'median χ²/dof', 'median |lag-1|', 'median runs z',
                 'points at a bound', 'time (s)')


def summary_rows(cd):
    """D9, one dict per preset in order: the six ``SUMMARY_KEYS`` (medians over the points: the area against the
    reference's in %, χ²/dof, |lag-1| and the runs z of the sum's fit; the points at a bound; the seconds), and
    ``qaic`` (compare's, NaN where not ranked), ``recommended``, ``reference``, ``failed``, ``unranked`` (why not
    ranked, '' when ranked)."""
    cmp = cd.comparison
    qaic = getattr(cmp, 'qaic', None) or {}
    unranked = getattr(cmp, 'unranked', None) or {}
    rec = getattr(cmp, 'recommended', None)
    out = []
    for n in cd.names:
        rn = cd.rname(n)
        al = along(cd, n)
        out.append(dict(preset=n, area_vs_ref_pct=_median(al['vs_ref_pct']), chi2_dof=_median(al['chi2_dof']),
                        abs_r1=_median(np.abs(stat(cd, n, 'r1'))), runs_z=_median(stat(cd, n, 'runs_z')),
                        at_bound=int(bound_mask(cd, n).sum()), seconds=_seconds(cd.row(n)),
                        qaic=float(qaic.get(rn, float('nan'))), recommended=rn == rec, reference=n == cd.reference,
                        failed=str(getattr(cd.row(n), 'failed', '') or ''), unranked=str(unranked.get(rn, '') or '')))
    return out


def workbook_item(cd, scans):
    """D9's table as one workbook result (kind ``KIND``, label ``LABEL``), for ``Workbook.add_result(KIND, **item)``:
    a Data row per preset in ``names``' order holding the six ``SUMMARY_KEYS``; the Saved row's settings name the
    presets in that order (the Data rows' 'point' is the index), give each in full (``preset_json``), the reference,
    compare's advice (``recommended``, ``reason``), its words, the failed presets and whether it was stopped. The
    workbook keeps seven sheets (the owner's rule, fewer than eight; tests/test_workbook.py), so the table is a saved
    result, not a sheet of its own."""
    rows = summary_rows(cd)
    cmp = cd.comparison
    by = dict(zip(cd.row_names, cd.names))
    data = np.array([[r[k] for k in SUMMARY_KEYS] for r in rows], float)
    settings = dict(presets=list(cd.names), preset_json=[mcapresets.to_json(p) for p in cd.presets],
                    reference=cd.reference, recommended=by.get(getattr(cmp, 'recommended', None), ''),
                    reason=str(getattr(cmp, 'reason', '') or ''),
                    words=[str(w) for w in (getattr(cmp, 'words', None) or [])],
                    failed={r['preset']: r['failed'] for r in rows if r['failed']}, stopped=bool(cd.stopped),
                    method='lss_core.fitcore.presets.compare')
    return dict(scans=sorted(int(s) for s in scans), data=data, columns=list(SUMMARY_KEYS), label=LABEL,
                settings=settings)


# ---- Element checks of one preset -----------------------------------------------------------------------------------

def elements_data_of(cd, name, q, energy, pileup=None):
    """The ElementsData (mcaelements_store) of preset ``name``'s per-element fit (compare's Row.fit, fitcore's
    ElementsFit), converted by the reader's rules as Fit lines converts its own (``mcaelements_fit.from_fitcore``,
    ``mcaelements_store.build``, and as ``fitlines.elements_rows`` the pile-up correction ``pileup``: Fit lines' plan's
    ``lss_core.pileup.Correction`` (#421, the high-rate correction of the Xspress3X) or None, applied by
    ``pileup.correct_elements_fit``): for Element checks' preset selector, whose pages set it against Fit lines' rows,
    which carry that correction. Compare's own numbers (the pages D1 to D9) stay uncorrected. None where the preset
    has no fit (failed or stopped) or the sum alone was compared."""
    fc = getattr(cd.row(name), 'fit', None)
    if fc is None or not cd.numbers:
        return None
    fit = mcaelements_fit.from_fitcore(fc, cd.numbers, cd.steps, {'step': cd.sum_step})
    if pileup is not None:
        from . import pileup as pileup_mod
        fit = pileup_mod.correct_elements_fit(fit, pileup)
    return mcaelements_store.build(fit, list(cd.frame), q, energy)


def done_text(cd, workbook=True):
    """What the window says when a comparison lands. ``workbook`` False: the experiment layout's words, which has no
    "To workbook" (nothing of the comparison is saved there)."""
    ok = len(cd.drawn())
    secs = '' if not math.isfinite(cd.seconds) else ' in %.1f s' % cd.seconds
    words = [str(w) for w in (getattr(cd.comparison, 'words', None) or [])] + list(cd.notes)
    saved = ('only "To workbook" saves the summary table' if workbook else
             'nothing of the comparison is saved')
    return ('Compare: %d of %d presets fitted%s, reference %s%s (lss_core.fitcore.presets.compare%s). Diagnostics only: '
            "Fit lines' results are unchanged, and %s."
            % (ok, len(cd.names), ' (stopped)' if cd.stopped else '', cd.reference, secs,
               ': ' + '; '.join(words) if words else '', saved))
