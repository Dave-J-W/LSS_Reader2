"""The Fit setup tab's previews (#738, piece B of #736; the owner's spec of 2026-12-17, "Previews"): which points
they show by default, the refit of one point, the generations that keep only the latest settings' refits, and the
key of the settings the series' sum depends on. No Qt here: ``refit_point`` runs in the worker processes
(``lss_core.procpool``), so it and its items pickle.

- ``default_points(kind, levels, edge_index=None, panels=4)``: the points the 1, 2 or 4 panels show for a type of
  experiment, from each point's intensity ``levels`` (a window sum, say).
- ``held_from(result, poisson)``: what a point's refit takes from Fit lines' fit of the series
  (``fluorescence.fit_line_series``' result): the sum's line shapes and window, the options as used, the escape and
  the fallback. Picklable.
- ``result_of(fit, x, j)``: what a panel draws of one fit (``refit_point``'s dict); ``check_points``: the default points
  of the Fit check's extra panels (#738 Task 7b), which draw Fit lines' stored fits through ``result_of``.
- ``refit_point((generation, point, spectrum, held))``: point ``point``'s spectrum fitted with the series' held
  shapes. It equals Fit lines' fit at that point under the same settings, to the bit (the spec's invariant): the
  same function, ``peaks.fit_series``' linear step, on the same escape-processed spectrum, with the same shapes.
  Its dict also carries the fit itself ('fit'), for the Background plot.
- ``Generations``: each settings change raises the generation; a refit of an older one is not drawn.
- ``sum_key(preset, data_id)``: a hash of the preset rows the series' sum fit depends on (``SUM_ROWS``) and the
  data. The sum is fitted again only when it moves.
- ``element_key(preset, data_id)``: the same for the per-element fit, every row it reads but its point-level ones
  (``ELEMENT_POINT_ROWS``), and the sum's.
- ``plan_key(plan, data_id)`` and ``elements_key(eopts, sum_key)``: the keys the previews file the series' fits
  under, made from what the fit actually receives (the plan; the per-element options), so that settings made outside
  the preset's rows (a typed Range, the file's values, a script) move them too.
- ``refit_element((generation, point, total, spectra, held, element, options))``: one point of the per-element fit
  alone (``fitcore.elements.fit_point``, #776: equal to the series' fit there to the bit), drawn as ``refit_point``'s.
- The Background plot (#738 Task 9): ``hottest_of`` (its point), ``background_of`` (the pieces of the hottest point's
  fit over a wide range, ``fitcore.background_pieces``, from the series' fit or a panel's refit: never a fit of its
  own) and ``unmodelled_lines`` (the lines the model does not cover, where they show; ``unmodelled_of`` relabels
  pieces already made at another "Auto-detected peak labeling" threshold, or labels none where it is off).
- ``Series``: what the previews show, handed them by the window (#738 Task 7a): the sum's spectra per point, the type
  of experiment and each point's intensity, and callables that make Fit lines' plan and the per-element inputs.
  ``kind_of``, ``levels_of`` and ``data_id_of`` help make one; ``plan_from_preset`` is the plan without a window.

What it previews is Fit lines' result, the "Sum", and the per-element fit of one element, under the model in force
(the preset's ``fit.model``; #809 item 3): under 'two-models' Fit lines' own fit (``refit_point`` on ``held_from``),
under 'per-element' and 'fit-lines' the one engine's sum (``sum_job`` fits the series as the window does, through
``fitcore.model.fit_sum``; ``sum_held`` and ``refit_sum`` refit a point as the engine fits it there,
``refit_element`` with no element: equal to the result's Sum at that point to the bit), its elements made in the same
run (``elements_sum`` hands them on, not fitted again), and its Background from the engine's record
(``background_of``).
"""
import dataclasses
import hashlib
import json

import numpy as np

KINDS = ('energy-edge', 'energy', 'xfntr', 'time', 'limit', 'single')

# the roles each type of experiment shows, in the order the spec lists them; an anchor keeps its point, a spread
# role ('a third', 'two thirds', 'middle') gives way to an anchor and moves to a free point nearby, or goes
ROLES = {'energy-edge': ('weakest', 'above edge', 'hottest', 'last'),
         'energy': ('first', 'a third', 'two thirds', 'last'),
         'xfntr': ('low Qz', 'near Qc', 'peak', 'high Qz'),
         'time': ('first', 'hottest', 'middle', 'last'),
         'limit': ('weakest', 'strongest'),
         'single': ('the spectrum',)}
SPREAD = ('a third', 'two thirds', 'middle')
FILLER = 'another point'           # a panel left over where two roles fell on one point


def default_points(kind, levels, edge_index=None, panels=4):
    """The points the previews show by default, [(role, index)] in index order, for a type of experiment ``kind``
    (``KINDS``) whose points have the intensities ``levels`` (any measure of the line's strength; one per point).

    - energy scan crossing an edge ('energy-edge', ``edge_index`` the last point below the edge): the weakest below
      the edge, the first above it, the hottest, the last;
    - energy scan with no edge crossed: the first, a third, two thirds, the last;
    - XFNTR curve ('xfntr', ``edge_index`` the point nearest Qc; None: a third of the way): low Qz, near Qc, the
      peak, high Qz;
    - time series or burn ('time'): the first, the hottest, the middle, the last;
    - detection-limit set ('limit'): the weakest and the strongest;
    - single spectrum: the one.

    With 2 panels: the weakest and the hottest; with 1: the hottest. With fewer points than panels, as many panels as
    points. A point is never shown twice: where two roles fall on one point, a spread role moves to the nearest free
    point, and a panel still left over shows another point, spread over the free ones."""
    if kind not in ROLES:
        raise ValueError('kind %r: use one of %s' % (kind, ', '.join(KINDS)))
    lv = np.asarray(levels, float)
    n = len(lv)
    if not n:
        return []
    hot = int(np.nanargmax(lv)) if np.isfinite(lv).any() else n - 1
    if kind == 'single':
        return [('the spectrum', 0)]
    if panels <= 1:
        return [('hottest', hot)]
    weak = int(np.nanargmin(lv)) if np.isfinite(lv).any() else 0
    if panels == 2 or kind == 'limit':
        top = ('strongest' if kind == 'limit' else 'hottest', hot)
        return [top] if weak == hot else sorted([('weakest', weak), top], key=lambda t: t[1])
    last = n - 1
    edge = None if edge_index is None else min(max(int(edge_index), 0), last)
    if kind == 'energy-edge' and edge is not None:
        below = lv[:edge + 1]
        weak_below = int(np.nanargmin(below)) if np.isfinite(below).any() else 0
        at = {'weakest': weak_below, 'above edge': min(edge + 1, last), 'hottest': hot, 'last': last}
        roles = ROLES['energy-edge']
    else:
        roles = ROLES['energy'] if kind == 'energy-edge' else ROLES[kind]
        at = {'first': 0, 'a third': int(round(n / 3.0)), 'two thirds': int(round(2 * n / 3.0)), 'last': last,
              'low Qz': 0, 'near Qc': edge if edge is not None else int(round(n / 3.0)), 'peak': hot,
              'high Qz': last, 'hottest': hot, 'middle': n // 2}
    want = min(panels, len(roles), n)
    taken = {}
    for r in roles:                                   # anchors first, in the spec's order
        if r not in SPREAD:
            k = min(max(at[r], 0), last)
            if k not in taken:
                taken[k] = r
    for r in roles:                                   # then the spread roles, each to the nearest free point
        if r in SPREAD:
            k = _nearest_free(min(max(at[r], 0), last), taken, n)
            if k is not None:
                taken[k] = r
    if len(taken) > want:                             # fewer panels than roles: the spec's first roles
        keep = [k for r in roles for k, r2 in taken.items() if r2 == r][:want]
        taken = {k: taken[k] for k in keep}
    while len(taken) < want:                          # a panel left over: another point, spread over the free ones
        free = [k for k in range(n) if k not in taken]
        taken[free[len(free) // 2]] = FILLER
    return sorted(((r, k) for k, r in taken.items()), key=lambda t: t[1])


def _nearest_free(k, taken, n):
    """The free point nearest ``k`` (``k`` itself where free; the lower first on a tie), or None."""
    for d in range(n):
        for c in (k - d, k + d):
            if 0 <= c < n and c not in taken:
                return c
    return None


class Generations:
    """A counter of settings changes, in the window's thread: ``next()`` gives a new generation; a refit carries
    the generation it was asked for, and only the current one's is drawn (``is_current``)."""

    def __init__(self):
        self.current = 0

    def next(self):
        self.current += 1
        return self.current

    def is_current(self, generation):
        return generation == self.current


# ---- the settings the series' sum depends on

def _sum_rows():
    """The preset rows Fit lines' fit of the series' sum depends on: every row acting on the sum fit or on both fits
    (``Option.acts_on``), the Data strip's included, less those applied after the fit or beside it (the pile-up
    correction, which result is the main one, the codes fitted beside, the legacy dialog)."""
    from .fitcore import presets
    after = ('corrections.', 'beside.', 'fit.main', 'code.legacy_dialog', 'checks.')
    return tuple(o.path for o in presets.OPTIONS
                 if o.acts_on in ('sum', 'both') and not any(o.path.startswith(a) for a in after))


SUM_ROWS = _sum_rows()


def sum_key(preset, data_id):
    """A hash of the preset's ``SUM_ROWS`` and ``data_id`` (whatever names the series' spectra as summed: its file,
    scans and elements): equal exactly when a sum fitted before can be used again."""
    values = [(p, _get(preset, p)) for p in SUM_ROWS]
    text = json.dumps([str(data_id), values], sort_keys=True, default=repr)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def _get(d, path):
    for part in path.split('.'):
        if not isinstance(d, dict) or part not in d:
            return None
        d = d[part]
    return d


# ---- one point's refit

def held_from(result, poisson=True):
    """What a point's refit takes from Fit lines' fit of the series, ``result`` (``fluorescence.fit_line_series``):
    a dict of the sum's fit (``ref``: its line shapes, window and background scale), the options as used, the line's
    index ``j``, the escape (mode, Reed's-fraction scale, and the fitted escape's shift where it was fitted), the
    fallback's words and kind, the recommender's error scale, and ``poisson`` (Fit lines' weights, which the result
    does not record: the caller's plan has them). Picklable. With no fit of the series (``result['each']`` empty),
    ``ref`` is None and ``refused`` says why."""
    each = result.get('each') or []
    esc = result.get('escape')
    used = bool(esc is not None and esc.get('used'))
    return dict(ref=result.get('ref') if each else None, options=result.get('options'), j=result.get('j'),
                escape_mode=result.get('escape_mode', 'strip'), escape_scale=float(result.get('escape_scale', 1.0)),
                escape_shift=float(esc['shift']) if used else None, fallback=result.get('fallback') or '',
                fallback_kind=result.get('fallback_kind') or '', error_scale=float(result.get('error_scale', 1.0)),
                poisson=bool(poisson), refused=result.get('refused') or '')


def _prepared(spectrum, held):
    """(the spectrum as Fit lines fitted it, its escape template or None): the Si escape stripped at the series'
    scale, left, or (fitted on the sum) given as a free term, as ``fit_line_series`` does."""
    from .fitcore import fluorescence as fluo
    d = np.asarray(spectrum, float)
    if held['escape_shift'] is not None:
        return d, fluo.escape_template(d, held['escape_shift'])
    if held['escape_mode'] == 'none':
        return d, None
    return fluo.strip_escape(d, held['escape_scale']), None


def components(fit, x):
    """Each part of ``fit`` (a ``peaks.FitResult``) at ``x``: 'background' and 'line 1', 'line 2', … in its peaks'
    order. They add up to ``fit.model(x)``; a fitted escape's term is not in either (its size is not returned)."""
    from .fitcore import peaks
    x = np.asarray(x, float)
    out = {'background': fit.background_at(x)}
    for k, p in enumerate(fit.peaks, 1):
        out['line %d' % k] = peaks._profile(x, p.centre, p.fwhm, p.eta, p.shape) * p.height
    return out


def refit_point(task):
    """Point ``point``'s spectrum refitted with the series' held shapes: ``task`` is (generation, point, spectrum
    (N, 3: energy keV, value, σ), held (``held_from``)). Returns dict(generation, point, model ((x, y) over the
    fitted window, or None), components ({name: y} on that x), chi2_dof, area and d_area (the line's, or None),
    words (what was fitted, or why nothing was)), and, where it fitted, 'fit' (the ``peaks.FitResult``: what the
    Background plot draws, #738 Task 9). Module level and picklable, for ``procpool.ordered_map``."""
    from .fitcore import fluorescence as fluo
    from .fitcore import peaks
    generation, point, spectrum, held = task
    out = dict(generation=generation, point=point, model=None, components={}, chi2_dof=None, area=None, d_area=None,
               words='')
    ref, j = held.get('ref'), held.get('j')
    if ref is None or j is None:
        out['words'] = "no fit of the series' sum" + (': %s' % held['refused'] if held.get('refused') else '')
        return out
    d, tmpl = _prepared(spectrum, held)
    x = d[:, 0]
    _ref, fits = peaks.fit_series(x, [d[:, 1]], [d[:, 2]], held['options'],
                                  weights='poisson' if held['poisson'] else 'data',
                                  templates=None if tmpl is None else [tmpl], reference=ref)
    fit = fits[0]
    if held['fallback_kind'] == 'scaled':             # the fallback's errors, times sqrt(chi2/dof) where above 1
        fit = fluo._times_sqrt_chi2(fit)
    if held['error_scale'] != 1.0:                    # the recommender's cell
        fit = fluo._scale_errors([fit], j, held['error_scale'])[0]
    out.update(result_of(fit, x, j, generation, point),
               words=('fallback: %s' % held['fallback']) if held['fallback'] else
               "the line's centre and width held from the series' sum", fit=fit)
    return out


NO_FIT_YET = 'no fit yet'          # a point with no fit of the series to draw (the Fit check's panels, #738 Task 7b)
NO_FIT_HERE = 'no fit at this point'                  # Fit lines' result holds no fit for this point
FIT_STALE = 'the fit is of other spectra: fit lines again'      # Fit lines' result is not of the spectra on show


def result_of(fit, x, j, generation=None, point=None, words='', missing=NO_FIT_YET):
    """What a panel draws of ``fit`` (a ``peaks.FitResult``) on a spectrum whose energies are ``x``: ``refit_point``'s
    dict, the model and its components over the fit's window, chi2/dof, and line ``j``'s area and error. For the Fit
    check's panels (#738 Task 7b) ``fit`` is Fit lines' stored fit of the series at that point, never a refit; None, a
    fit with no ``background_at`` (XeRay's while Fit lines runs) or ``j`` None gives no model and the words
    ``missing`` (``NO_FIT_YET``; ``NO_FIT_HERE`` or ``FIT_STALE`` where the caller knows why)."""
    out = dict(generation=generation, point=point, model=None, components={}, chi2_dof=None, area=None, d_area=None,
               words=words)
    if fit is None or j is None or not hasattr(fit, 'background_at'):
        out['words'] = missing
        return out
    x = np.asarray(x, float)
    lo, hi = fit.window
    xw = x[(x >= lo) & (x <= hi)]
    p = fit.peaks[j]
    out.update(model=(xw, fit.model(xw)), components=components(fit, xw), chi2_dof=fit.chi2_dof, area=p.area,
               d_area=p.area_err)
    return out


def check_points(kind, levels, edge_index=None, panels=1):
    """The points of the Fit check's extra panels (#738 Task 7b), [(role, index)]. The Fit check itself is the first of
    ``panels``; the others are fixed points, never the Fit check's own, so nothing jumps while Play steps it (the
    ruling on 7b's review):

    - 2 panels: the hottest (the spec's rule for one preview);
    - 4 panels: ``default_points`` for 4 less its last point in scan order, where Play ends in the Fit check (an energy
      scan crossing an edge keeps its weakest point below the edge);
    - fewer spectra than panels: the count drops as ``default_points``' does; one spectrum has none ([]).

    [] for 1 panel."""
    if panels <= 1 or len(levels) < 2 or kind == 'single':
        return []
    if panels == 2:
        return default_points(kind, levels, edge_index, panels=1)
    return default_points(kind, levels, edge_index, panels=panels)[:-1]


# ---- the per-element fit: what moves its series, and one point of it alone

#: the preset rows that set only the per-element fit's point-level options (``fitcore.elements.point_options``: the
#: pulls' prior and share, and the FWHM's bounds with a Gaussian line): a change of only these refits the shown
#: points alone. Where one of them is not point-level for the options in force (the law target; a line with a shape),
#: ``fit_point`` raises ValueError and the series is fitted again
ELEMENT_POINT_ROWS = ('line.pull_centre_ev', 'line.pull_fwhm_ev', 'line.pull_share', 'line.fwhm_bounds_kev')
_AFTER = ('corrections.', 'beside.', 'fit.main', 'code.legacy_dialog', 'checks.partner_ev', 'checks.merge_fraction')


def _element_rows():
    """Every preset row the per-element fit may read (``Option.acts_on`` 'elements', 'sum' or 'both': it starts from
    the sum's fit), less those applied after the fit or beside it and the point-level ones (``ELEMENT_POINT_ROWS``)."""
    from .fitcore import presets
    return tuple(o.path for o in presets.OPTIONS
                 if o.acts_on in ('elements', 'sum', 'both') and o.path not in ELEMENT_POINT_ROWS
                 and not any(o.path.startswith(a) for a in _AFTER))


ELEMENT_ROWS = _element_rows()


def element_key(preset, data_id):
    """A hash of the preset's ``ELEMENT_ROWS`` and ``data_id``: equal where a per-element fit of the series made
    before can be used again, its point-level rows aside."""
    values = [(p, _get(preset, p)) for p in ELEMENT_ROWS]
    text = json.dumps(['elements', str(data_id), values], sort_keys=True, default=repr)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def _plain(v):
    """``v`` for a hash: arrays as full lists, dataclasses and other objects by their repr."""
    if hasattr(v, 'tolist'):
        return v.tolist()
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return repr(v)


def plan_key(plan, data_id):
    """A hash of what Fit lines' job receives from ``plan`` (a ``fitlines.Plan``): its function, its FitOptions (the
    range and centres as resolved: a typed Range, a pinned row or the file's) and its keywords (the noise, the beam,
    the weights, the escape and its scan's own scale, the preset's fit keywords), with ``data_id``. Made from the plan
    itself, not from the preset's rows, so that a setting made outside the tab moves it too (#738 Task 7a's review).
    With the preset's fit section (``fit.model``, ``fit.main``; the review's S6 of #739 step 9): Fit lines under
    another model hands over the engine's sum, not Fit lines', and it is filed under a key of its own. Under
    'per-element' and 'fit-lines' the preset's ``ELEMENT_ROWS`` go in too (#809 item 3): the engine's sum, and the
    elements made in the same run, depend on them; the point-level rows (``ELEMENT_POINT_ROWS``) stay out, as in
    ``elements_key``, and ``refit_sum`` applies them at each point."""
    kw = {k: v for k, v in plan.kwargs().items() if k != 'live'}
    fit = _get(plan.preset, 'fit') if plan.preset else None
    if engine_model(plan):
        fit = dict(fit or {}, rows=[(p, _get(plan.preset, p)) for p in ELEMENT_ROWS])
    text = json.dumps(['sum', str(data_id), plan.job().__name__, repr(plan.options), _plain(kw), _plain(fit)],
                      sort_keys=True)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def elements_sum(sum_result):
    """The sum's result the previews' elements job starts from (``procjob.fit_elements_job``'s ``sum_result``). A sum
    of the one engine (Model 'per-element' or 'fit-lines', its elements made in the same run) is handed on as it is,
    so that the job takes those elements, not fitted again, as the window's second half does: they are the settings
    now, since its key (``plan_key``) holds every row they read but the point-level ones, which the points' refits
    apply (#809 item 3). Any other: a copy with no elements, as
    'two-models', so that the job fits the elements for the settings now (the review's S6 of #739 step 9)."""
    if _engine_result(sum_result):
        return sum_result
    return dict(sum_result, elements=None, model='two-models')


def elements_key(eopts, sum_key_):
    """A hash of the per-element fit's inputs: ``eopts`` (``fitlines.elements_options``' dict: the sum's options and
    keywords, the dead-time factors, the beams, the preset) with the preset reduced to its ``ELEMENT_ROWS`` (its
    point-level rows left out), and the key of the sum's fit it starts from (``plan_key``)."""
    d = dict(eopts)
    pre = d.pop('preset', None)
    rows = [(p, _get(pre, p)) for p in ELEMENT_ROWS] if pre is not None else None
    text = json.dumps(['elements', str(sum_key_), _plain(d), _plain(rows)], sort_keys=True)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def element_components(fit, x):
    """Each part of a per-element fit's result ``fit`` at ``x``, as the spec's Previews list them: 'background',
    'held scatter' (where the scatter is held), the line's 'core', 'tail' and 'step' (each where its shape has it),
    and 'family or other line 2', 3, … (the family's line groups and the series' other peaks, #739 step 4, each
    whole). They add up to ``fit.model(x)``."""
    from .fitcore import elements as fel
    from .fitcore import peaks
    x = np.asarray(x, float)
    out = {'background': fit.background_at(x)}
    shape = getattr(fit, 'line_shape', None)
    if getattr(fit, 'held', ()):
        out['held scatter'] = fit.held_at(x)
    for k, p in enumerate(fit.peaks, 1):
        if not shape:
            whole = peaks._profile(x, p.centre, p.fwhm, p.eta, p.shape) * p.height
        else:
            whole = fel._line(x, p.height, p.centre, p.fwhm, shape['kind'], shape)
        if k > 1:
            out['family or other line %d' % k] = whole
            continue
        if not shape or shape['kind'] == 'gauss':
            out['core'] = whole
            continue
        core = fel._line(x, p.height, p.centre, p.fwhm, 'gauss', shape)
        no_step = fel._line(x, p.height, p.centre, p.fwhm, shape['kind'], dict(shape, step=0.0))
        out['core'] = core
        if shape['kind'] in fel._TAILED:
            out['tail'] = no_step - core
        if shape['kind'] in fel._STEPPED:
            out['step'] = whole - no_step
    return out


def refit_element(task):
    """One point of the per-element fit alone: ``task`` is (generation, point, the sum's spectrum there (N, 3), each
    element's there (None where absent; the elements in the series' order), held (``ElementsFit.held``), element (the
    index of the element drawn; None: the fit code's fit of the sum), options (``ElementsOptions`` after an edit, or
    None: the series' own)). Returns ``refit_point``'s dict for that element (model, components, chi2_dof, area and
    d_area of its line, words; where it fitted, 'fit' and 'scale', the fit and its count scale, for the Background
    plot). Raises ValueError where ``options`` differ from the series' in more than their
    point-level fields (``fitcore.elements.fit_point``: fit the series again)."""
    from .fitcore import elements as fel
    generation, point, total, spectra, held, element, options = task
    out = dict(generation=generation, point=point, model=None, components={}, chi2_dof=None, area=None, d_area=None,
               words='')
    if not held:
        out['words'] = 'no per-element fit of the series'
        return out
    base = held['options']
    if options is not None and all(fel._same(getattr(options, f.name), getattr(base, f.name))
                                   for f in dataclasses.fields(base)):
        options = None                                   # the series' own: its fit at this point, to the bit
    pf = fel.fit_point(total, spectra, held, point, options=options)
    fit = pf.total if element is None else pf.each[element]
    words = pf.point_flags if element is None else pf.flags[element]
    if fit is None:
        out['words'] = 'absent at this point' if element is not None else 'no fit at this point'
        return out
    lo, hi = fit.window
    x = np.asarray((total if element is None else spectra[element])[:, 0], float)
    xw = x[(x >= lo) & (x <= hi)]
    p = fit.peaks[0]
    out.update(model=(xw, fit.model(xw)), components=element_components(fit, xw), chi2_dof=fit.chi2_dof,
               area=p.area, d_area=p.area_err,
               words='; '.join(str(w) for w in (words or ())) or "the line's shape held from the series' sums",
               fit=fit, scale=pf.scale['total'] if element is None else pf.scale['each'][element])
    return out


def refit_elements_job(progress, tasks):
    """``refit_element`` of each task, in order, on the worker processes where they are up
    (``procpool.ordered_map``; the calling thread else): the previews' per-element points, off the window's thread.
    Stops between points once ``progress`` is cancelled."""
    from . import procpool
    out = []
    for r in procpool.ordered_map(refit_element, tasks):
        if progress is not None:
            progress.check()
        out.append(r)
    return out


# ---- the Background plot (#738 Task 9): the hottest point's fit over a wide range

BG_BELOW_WINDOW = BG_ABOVE_WINDOW = 1.0     # keV: without a beam energy, the fit window widened by this each side
NO_BEAM = 'no beam energy: the fit window widened by 1 keV each side'
ABSENT = 'this element is absent at the hottest point'      # the Background plot's point is the hottest
LINE_FWHM_KEV = 0.15        # a line's width for ``unmodelled_lines``' peak search (about the detector's at 6 keV)
# sigma: a peak "shows" where its channels stand this far above their side bands; the default of the Background plot's
# "Auto-detected peak labeling" (off, 3, 4 or 5), 4 since the owner's m03b answer (through main man, 2026-12-20, #738;
# it was 5). On the mockup's made-up spectra 4 finds a weak isolated peak 6.3 % of the time and labels noise on about
# 1 spectrum in 150 where there is no peak (the Addendum gives each choice's rates)
LINE_Z = 4.0
LINE_TOL_KEV = 0.03         # a peak is an escape, or near a table line, within this of its energy
COMPTON_TOL_KEV = 0.1       # the Compton peak's width either side, for its escape
COMPTON_ANGLES = (60.0, 120.0)      # degrees: the band of scattering angles where the scan's own is not known
SCATTER_BELOW_KEV = 0.3     # no peak is labelled from this far below the Compton band to SCATTER_ABOVE_KEV above E0
SCATTER_ABOVE_KEV = 0.45
LINE_GROUPS = 2             # the first groups of each family looked for: Kα and Kβ, Lα and Lβ1
LINE_GUESSES = 3            # at most this many table lines named (with a question mark) for one peak
LINE_LABELS = 8             # at most this many labels


# ---- the Sum under the one engine's models (#809 item 3: the previews take the model in force) -------------------

def engine_model(plan):
    """True where ``plan``'s preset fits the Sum through the one engine (``fit.model`` 'per-element' or
    'fit-lines'); False under 'two-models' or with no preset."""
    return plan.engine_options().fit.get('model', 'two-models') != 'two-models'


def element_point_options(plan, spectra, data, eopts, sum_result):
    """The options the per-element point refits are handed (``refit_element``'s, ``refit_sum``'s): under 'fit-lines'
    (rung 0) None, the series' own as the engine fitted it. Rung 0 takes its options from the sum section
    (``fitcore.model.rung0_options``), reads none of the preset's per-element rows, and its run resolves the noise
    itself, so each element's panel is the engine's fit there to the bit. Before, they were handed the preset's
    per-element options, which differ from rung 0's in their line model, so ``fit_point`` refused them and the element
    panels did not show the engine's fit (gui man's finding after #809 item 3). Elsewhere: the window's per-element
    options, made as the fit makes them (``mcaelements_fit.elements_options_of``), whose point-level rows the refits
    apply."""
    if plan.engine_options().fit.get('model', 'two-models') == 'fit-lines':
        return None
    from . import mcaelements_fit
    return mcaelements_fit.elements_options_of(spectra, data, eopts, sum_result)


def _engine_result(result):
    return (isinstance(result, dict) and result.get('model', 'two-models') != 'two-models'
            and result.get('elements') is not None)


def sum_job(plan, spectra=None, element_options=None):
    """The series' Sum fit the previews start for ``plan`` (a ``fitlines.Plan``): (procjob function, args,
    keywords), as the window's Fit lines runs it. Under 'two-models' Fit lines' own (``plan.kwargs()``, as before);
    under 'per-element' and 'fit-lines' the one entry's first half (``plan.engine_kwargs``) with the elements
    ``spectra`` ({element: [spectrum per point]}) and ``element_options`` (``fitlines.elements_options``), so that the
    previews' Sum is the result's."""
    if not engine_model(plan):
        return plan.job(), (plan.data, plan.options), plan.kwargs()
    return plan.job(), (plan.data, plan.options), plan.engine_kwargs(spectra=spectra, element_options=element_options)


def sum_held(result, poisson=True):
    """What the previews refit the Sum's points with, from the series' fit ``result``: Fit lines' held shapes
    (``held_from``) under 'two-models'; under the engine's models (the result's 'elements' an engine run) the engine's
    record of what its series fixes (``fitcore.elements.held_from``), as dict(engine=..., j=..., error_scale=...), so
    that ``refit_sum`` fits the point as the engine fits it there. Picklable."""
    if _engine_result(result):
        from .fitcore import elements as fel
        try:
            held = fel.held_from(result['elements'])
        except ValueError as e:
            held = None
            why = str(e)
        else:
            why = ''
        return dict(engine=held, model=result.get('model'), j=result.get('j'),
                    error_scale=float(result.get('error_scale', 1.0)), refused=why)
    return held_from(result, poisson)


def refit_sum(task):
    """One point of the Sum alone: ``task`` is (generation, point, the sum's spectrum there (N, 3), held
    (``sum_held``)) and, optionally, the settings now (``ElementsOptions``, the elements' refits' own, or None): under
    'per-element' only their point-level fields are taken (``fitcore.elements.point_options``), the rest is the
    series'; 'fit-lines' (rung 0) reads no point-level row of the preset. With Fit lines' held, ``refit_point``. With
    the engine's, its fit of the sum at that point (``refit_element`` with no element, ``fitcore.elements.fit_point``:
    the result's Sum there to the bit; with point-level edits, what the engine fits there with them), its errors times
    the recommender's scale where the result's were (#799 item 6, as ``refit_point``). The elements go in as absent:
    the sum's point fit does not read them, so it comes out the same to the bit (measured on the synthetic edge scan
    under 'gauss', 'tail' and 'tail-scatter') in 3.5 to 10 ms a point on three elements (12 to 34 ms with them), within
    the 20 ms a refit may take in the window's thread. Module level and picklable."""
    generation, point, total, held = task[:4]
    now = task[4] if len(task) > 4 else None
    if 'engine' not in held:
        return refit_point((generation, point, total, held))
    if held['engine'] is None:
        return dict(generation=generation, point=point, model=None, components={}, chi2_dof=None, area=None,
                    d_area=None, words="no fit of the series' sum" + (': %s' % held['refused']
                                                                     if held.get('refused') else ''))
    opts = None
    if now is not None and held.get('model') == 'per-element':
        from .fitcore import elements as fel
        base = held['engine']['options']
        opts = dataclasses.replace(base, **{n: getattr(now, n) for n in fel.point_options(base)})
    absent = [None] * len(held['engine'].get('info_elements') or ())
    out = refit_element((generation, point, total, absent, held['engine'], None, opts))
    if out.get('fit') is not None and held.get('error_scale', 1.0) != 1.0:
        from .fitcore import fluorescence as fluo
        fit = fluo._scale_errors([out['fit']], 0, held['error_scale'])[0]
        x = np.asarray(total, float)[:, 0]
        lo, hi = fit.window
        xw = x[(x >= lo) & (x <= hi)]
        p = fit.peaks[0]
        out.update(model=(xw, fit.model(xw)), area=p.area, d_area=p.area_err, fit=fit)
    return out


def hottest_of(kind, levels, edge_index=None):
    """The hottest point: the one panel's point (``default_points`` with 1 panel), for every type of experiment; None
    with no points."""
    pts = default_points(kind, levels, edge_index, panels=1)
    return pts[0][1] if pts else None


class _ElementsAtPoint:
    """The fit code's ``ElementsFit`` as ``background_pieces.pieces`` reads it, at one point, rebuilt from the
    window's per-element fit (``mcaelements_fit.ElementsFit``: its ``held``, the fit code's series record, and its
    count scales): the point's fit of the sum (``element`` None) or of element index ``element``, and its scale ``k``."""

    def __init__(self, held, point, element, fit, k):
        n = int(held['n_points'])
        n_el = len(held.get('info_elements') or ()) or (element + 1 if element is not None else 0)
        self.options = held['options']
        self.window = tuple(held['window'])
        self.scatter = held.get('scatter_record') or {}
        self.total = [None] * n
        self.each = [[None] * n for _ in range(n_el)]
        self.scale = {'total': [1.0] * n, 'each': [[1.0] * n for _ in range(n_el)]}
        if element is None:
            self.total[point] = fit
            self.scale['total'][point] = k
        else:
            self.each[element][point] = fit
            self.scale['each'][element][point] = k


class _EngineSum:
    """The one engine's run (``fitcore.elements.ElementsFit``, a Sum's 'elements' under 'per-element' or
    'fit-lines') as ``background_of`` reads the window's per-element fit, for its sum (#809 item 3): what its series
    fixes (``held``), the sum's fit at each point and their count scales."""

    def __init__(self, fe):
        from .fitcore import elements as fel
        try:
            self.held = fel.held_from(fe)
        except ValueError:
            self.held = None
        self.total_results = list(fe.total)
        self.scale = {'total': list((fe.scale or {}).get('total') or []) or None}
        self.each = {}


def _series_point(efit, point, element):
    """(the fit, its count scale) of the window's per-element fit ``efit`` at ``point``: the sum's (``element``
    None) or element index ``element``'s (sorted element order); (None, None) where it has none."""
    if element is None:
        fits = efit.total_results or []
        key = 'total'
    else:
        els = sorted(efit.each)
        if element >= len(els):
            return None, None
        fits = efit.each[els[element]].get('results') or []
        key = 'each'
    fit = fits[point] if point < len(fits) else None
    sc = (getattr(efit, 'scale', None) or {}).get(key)
    if sc is None:
        return fit, None
    k = sc[point] if element is None else sc[element][point]
    return fit, (None if k is None else float(k))


def same_options(options, base):
    """True where the per-element ``options`` (``ElementsOptions``, or None: the series' own) are ``base`` in every
    field (``fitcore.elements._same``), as ``refit_element`` tells the series' own options from an edit."""
    from .fitcore import elements as fel
    if options is None:
        return True
    return all(fel._same(getattr(options, f.name), getattr(base, f.name)) for f in dataclasses.fields(base))


def _peak_centres(fit):
    return [float(p.centre) for p in getattr(fit, 'peaks', None) or ()]


def background_of(series_fit, point, spectrum, refit=None, element=None, beam_kev=None, line_z=LINE_Z):
    """What the Background plot draws at ``point`` (the hottest): ``fitcore.background_pieces.pieces`` of the fit there,
    over min(line - 1, E0 - 2.4) to E0 + 0.8 keV, or, without a beam energy, the fit window widened by 1 keV each side
    (said in the words). No fit is made here.

    - ``series_fit``: the series' fit the previews hold: Fit lines' result (``fit_line_series``' dict, the Sum; pass
      the point's ``beam_kev``), or the window's per-element fit (``mcaelements_fit.ElementsFit`` with its ``held`` and
      ``scale``; ``element`` the index of the element drawn in sorted order, None its sum). None: "no fit yet".
    - ``refit``: a panel's refit of this point (``refit_point``'s or ``refit_element``'s dict, carrying 'fit' and, for
      an element, 'scale'), drawn in place of the series' fit there; None: the series' own.
    - ``spectrum``: the point's spectrum as given to the fit, before any escape strip.
    - ``line_z``: "Auto-detected peak labeling", the threshold (sigma) of ``unmodelled_lines``; None (off): no peak
      search, no labels.

    Returns ``pieces``' dict (x_kev, window, scatter_windows, items, total, words) and: 'source' ('refit' or
    'series'), 'held' (a piece of the held scatter is drawn), 'beam_kev', 'unmodelled' (``unmodelled_lines`` at
    ``line_z``) and 'labels_from' (what ``unmodelled_of`` labels again at another threshold; None where nothing is
    drawn)."""
    from .fitcore import background_pieces as B
    empty = dict(x_kev=np.zeros(0), window=None, scatter_windows=None, items=[], total=np.zeros(0), words=[NO_FIT_YET],
                 source=None, held=False, beam_kev=None, unmodelled=[], labels_from=None)
    if series_fit is None:
        return empty
    if element is None and _engine_result(series_fit):
        series_fit = _EngineSum(series_fit['elements'])  # #809 item 3: the engine's sum, with its held scatter
    if spectrum is None or (element is not None and not isinstance(series_fit, dict)
                            and _series_point(series_fit, point, element)[0] is None and refit is None):
        return dict(empty, words=[ABSENT if element is not None else 'no fit at this point'])
    d = np.asarray(spectrum, float)
    use = refit if refit is not None and refit.get('fit') is not None else None
    words = []
    if isinstance(series_fit, dict):
        fit = series_fit
        if use is not None:
            each = list(series_fit.get('each') or [])
            each += [None] * (point + 1 - len(each))
            each[point] = use['fit']
            fit = dict(series_fit, each=each)
        each = fit.get('each') or []
        r = each[point] if point < len(each) else None
        o = fit.get('options')
        window = tuple(o.x_range) if o is not None and o.x_range else (float(d[0, 0]), float(d[-1, 0]))
        e0 = None if beam_kev is None or not np.isfinite(beam_kev) else float(beam_kev)
        lo = hi = None
        if e0 is None:
            lo, hi = window[0] - BG_BELOW_WINDOW, window[1] + BG_ABOVE_WINDOW
            words.append(NO_BEAM)
        out = B.pieces(fit, d, point, lo_kev=lo, hi_kev=hi, beam_kev=e0)
        covered = _peak_centres(r)
        angle = None                                     # the sum fit holds no scatter: its angle is not known
    else:
        held = getattr(series_fit, 'held', None)
        if not held:
            return dict(empty, words=['no per-element fit of the series'])
        if use is not None:
            fit_k, k = use['fit'], float(use.get('scale') or 1.0)
        else:
            fit_k, k = _series_point(series_fit, point, element)
            if fit_k is not None and k is None:
                k = 1.0
                words.append('the scatter sized without its count scale (not kept with this fit)')
        if fit_k is None:
            return dict(empty, words=[ABSENT if element is not None else 'no fit at this point'])
        view = _ElementsAtPoint(held, point, element, fit_k, k)
        beams = view.options.beam_kev
        e0 = None
        if beams is not None:
            b = np.broadcast_to(np.asarray(beams, float), (int(held['n_points']),))
            e0 = float(b[point]) if np.isfinite(b[point]) else None
        lo = hi = None
        if e0 is None:
            lo, hi = view.window[0] - BG_BELOW_WINDOW, view.window[1] + BG_ABOVE_WINDOW
            words.append(NO_BEAM)
        out = B.pieces(view, d, point, element=element, lo_kev=lo, hi_kev=hi)
        covered = _peak_centres(fit_k)
        angle = _held_angle(held, element) if out_held(out) else None
    out['words'] = list(out['words']) + words
    names = [it['name'] for it in out['items']]
    covered += [float(n.split(':', 1)[1]) for n in names if n.startswith('family:')]
    out.update(source='series' if use is None else 'refit', beam_kev=e0, held=out_held(out))
    x = out['x_kev']
    esc = [it for it in out['items'] if it['name'] == 'escape']
    escape = 'fitted' if any(it['in_fit'] for it in esc) else 'stripped' if esc else 'none'
    out['labels_from'] = dict(spectrum=d, lo=float(x[0]), hi=float(x[-1]), beam_kev=e0, covered=tuple(covered),
                              escape=escape, angle_deg=angle) if len(x) else None
    out['unmodelled'] = unmodelled_of(out, line_z)
    return out


def unmodelled_of(bg, line_z=LINE_Z):
    """The labels of ``background_of``'s dict ``bg`` at the threshold ``line_z`` (sigma; None, "off": [] with no peak
    search): ``unmodelled_lines`` on the spectrum, range, covered lines, escape and angle it was made with, so that
    "Auto-detected peak labeling" relabels the plot on show without a fit or its pieces made again."""
    src = bg.get('labels_from')
    if line_z is None or src is None:
        return []
    return unmodelled_lines(src['spectrum'], src['lo'], src['hi'], src['beam_kev'], src['covered'],
                            escape=src['escape'], angle_deg=src['angle_deg'], z=float(line_z))


def out_held(out):
    """True where ``pieces``' dict ``out`` draws a piece of the held scatter."""
    return any(it['name'] in ('elastic', 'compton', 'scatter (held)') for it in out['items'])


def _held_angle(held, element):
    """The scattering angle (degrees) of the held scatter's shape for the sum (``element`` None) or that element,
    from the per-element fit's record; None where it does not keep one."""
    shapes = (held.get('scatter_record') or {}).get('shapes') or []
    src = 0 if element is None else element + 1
    try:
        a = float(shapes[src].params['angle'])
    except (IndexError, KeyError, AttributeError, TypeError, ValueError):
        return None
    return a if np.isfinite(a) else None


def _table_lines(lo, hi, beam_kev):
    """(energy, label) of the line table's lines in [lo, hi] keV that the beam excites (all where it is unknown):
    each element's first ``LINE_GROUPS`` groups (Kα, Kβ; Lα, Lβ1)."""
    from .fitcore import xrf_lines as XL
    out = []
    for key, (_z, edge, energies) in XL.TABLE.items():
        if beam_kev is not None and beam_kev <= edge:
            continue
        symbol, family = key.split()
        for label, names in XL.GROUPS[family][:LINE_GROUPS]:
            present = [n for n in names if n in energies]
            if present and lo <= energies[present[0]] <= hi:
                out.append((float(energies[present[0]]), '%s %s' % (symbol, label)))
    return sorted(out)


class _Profile:
    """Each channel's excess over its side bands: the counts within ``fwhm`` / 2 against the mean of side bands
    ``fwhm`` to 2 ``fwhm`` away on each side, and that excess in sigma (``z``; -inf where a band is short)."""

    def __init__(self, spectrum, fwhm):
        d = np.asarray(spectrum, float)
        self.x, self.y = d[:, 0], d[:, 1]
        s2 = d[:, 2] ** 2 if d.shape[1] > 2 else np.maximum(self.y, 1.0)
        cy = np.concatenate([[0.0], np.cumsum(self.y)])
        cv = np.concatenate([[0.0], np.cumsum(s2)])
        x = self.x
        self.pa, self.pb = self.band(x - fwhm / 2, x + fwhm / 2)
        la, lb = self.band(x - 2 * fwhm, x - fwhm)
        ra, rb = self.band(x + fwhm, x + 2 * fwhm)
        n_p, n_l, n_r = self.pb - self.pa, lb - la, rb - ra
        n_s = np.maximum(n_l + n_r, 1)
        self.base = ((cy[lb] - cy[la]) + (cy[rb] - cy[ra])) / n_s
        self.excess = (cy[self.pb] - cy[self.pa]) - n_p * self.base
        var = (cv[self.pb] - cv[self.pa]) + n_p ** 2 * ((cv[lb] - cv[la]) + (cv[rb] - cv[ra])) / n_s ** 2
        ok = (n_p >= 2) & (n_l >= 2) & (n_r >= 2) & (var > 0)
        self.z = np.full(len(x), -np.inf)
        self.z[ok] = self.excess[ok] / np.sqrt(var[ok])

    def band(self, a, b):
        return np.searchsorted(self.x, a, 'left'), np.searchsorted(self.x, b, 'right')

    def centroid(self, i):
        """The excess-weighted mean energy within ``fwhm`` / 2 of channel ``i``."""
        a, b = self.pa[i], self.pb[i]
        w = np.clip(self.y[a:b] - self.base[i], 0.0, None)
        return float(np.sum(w * self.x[a:b]) / np.sum(w)) if np.sum(w) > 0 else float(self.x[i])

    def best(self, a, b, z):
        """(centroid, excess) of the channel of greatest ``z`` with energy in [a, b], where it reaches ``z``; else
        None."""
        ia, ib = self.band(a, b)
        if ib <= ia:
            return None
        i = ia + int(np.argmax(self.z[ia:ib]))
        return (self.centroid(i), float(self.excess[i])) if self.z[i] >= z else None


def find_peaks(spectrum, fwhm=LINE_FWHM_KEV, z=LINE_Z):
    """The peaks of ``spectrum`` (N, 3), strongest first: [(centroid keV, excess, z)]. A peak is a channel whose
    excess over its side bands (``_Profile``) stands ``z`` sigma or more and is the greatest within ``fwhm``; its
    centroid is the excess-weighted mean energy within ``fwhm`` / 2."""
    d = np.asarray(spectrum, float)
    if d.ndim != 2 or len(d) < 5:
        return []
    pr = _Profile(d, fwhm)
    out = []
    free = np.ones(len(pr.x), bool)
    for i in np.argsort(-pr.z):
        if pr.z[i] < z or len(out) >= 4 * LINE_LABELS:
            break
        if not free[i]:
            continue
        a, b = pr.band(pr.x[i] - fwhm, pr.x[i] + fwhm)
        free[a:b] = False
        out.append((pr.centroid(i), float(pr.excess[i]), float(pr.z[i])))
    return out


def _compton_band(beam_kev, angle_deg):
    """(low, high) keV of the Compton peak: at the scan's angle where known, +- ``COMPTON_TOL_KEV``; else over
    ``COMPTON_ANGLES``, widened as much."""
    from .fitcore import xrf_lines as XL
    if angle_deg is not None:
        c = XL.compton_kev(beam_kev, angle_deg)
        return c - COMPTON_TOL_KEV, c + COMPTON_TOL_KEV
    return (XL.compton_kev(beam_kev, max(COMPTON_ANGLES)) - COMPTON_TOL_KEV,
            XL.compton_kev(beam_kev, min(COMPTON_ANGLES)) + COMPTON_TOL_KEV)


def unmodelled_lines(spectrum, lo, hi, beam_kev=None, covered=(), escape='none', angle_deg=None, fwhm=LINE_FWHM_KEV,
                     z=LINE_Z):
    """The peaks of ``spectrum`` between ``lo`` and ``hi`` keV that the model does not cover, each explained where it
    can be: [{'energy' (where the peak is, not a table's energy), 'label', 'kind'}] in energy order, at most
    ``LINE_LABELS``. A peak "shows" where its channels within ``fwhm`` / 2 stand ``z`` sigma above the mean of side
    bands ``fwhm`` to 2 ``fwhm`` away (``_Profile``). Nothing is labelled within ``fwhm`` / 2 of an energy in
    ``covered`` (the model's line centres and family lines), nor from ``SCATTER_BELOW_KEV`` below the Compton band to
    ``SCATTER_ABOVE_KEV`` above the beam (the scatter, which is not a line). The known peaks first:

    1. 'escape': the elastic's Si escape (E0 - 1.740 keV), looked for within ``LINE_TOL_KEV`` of it;
    2. 'escape': a peak found (``find_peaks``) within ``LINE_TOL_KEV`` of the Si escape of a line the model covers or
       of a stronger peak found: "Si escape of the fitted line at 8.048 keV", "... of the peak at 8.905 keV";
    3. 'compton escape': the Compton peak's escape, looked for over the Compton band less 1.740 keV (``_compton_band``:
       at the scan's scattering angle ``angle_deg``, from the held scatter's record, +- ``COMPTON_TOL_KEV``; unknown,
       over ``COMPTON_ANGLES``), away from the escapes already found;
    4. 'element': another peak found, near the line table's lines (other elements' Kα, Kβ, Lα, Lβ1; #635, the known
       neighbours' lines) within ``LINE_TOL_KEV``: each named with a question mark, nearest first, at most
       ``LINE_GUESSES``: "not modelled: Fe Kβ? Dy Lβ1?";
    5. 'unknown': else "not modelled: a peak at 7.165 keV".

    An escape's label ends "(stripped before the fit)" where ``escape`` is 'stripped' and "(not modelled)" where it is
    'none'; where it is 'fitted' the escapes are the model's and are not labelled."""
    from .fitcore import xrf_lines as XL
    d = np.asarray(spectrum, float)
    if d.ndim != 2 or len(d) < 5:
        return []
    pr = _Profile(d, fwhm)
    peaks = find_peaks(d, fwhm, z)
    band = None if beam_kev is None else _compton_band(beam_kev, angle_deg)
    scatter = None if band is None else (band[0] - SCATTER_BELOW_KEV, beam_kev + SCATTER_ABOVE_KEV)
    tail = {'stripped': ' (stripped before the fit)', 'none': ' (not modelled)'}.get(escape, '')
    esc = XL.SI_KA_KEV

    def free(c):
        return (lo <= c <= hi and not any(abs(c - v) < fwhm / 2 for v in covered)
                and not (scatter is not None and scatter[0] <= c <= scatter[1]))

    found = []                                            # (energy, label, kind)
    if beam_kev is not None and beam_kev > XL.SI_K_EDGE_KEV:
        e = beam_kev - esc
        got = pr.best(e - LINE_TOL_KEV, e + LINE_TOL_KEV, z)
        if got is not None and free(got[0]):
            found.append((got[0], 'Si escape of the elastic' + tail, 'escape'))
    parents = [(float(c), 'the fitted line at %.4g keV' % c, np.inf) for c in covered]
    rest = []
    for c, ex, _z in peaks:
        if not free(c) or any(abs(c - f[0]) < fwhm / 2 for f in found):
            continue
        for e, name, strength in parents + [(q, 'the peak at %.4g keV' % q, x) for q, x, _ in peaks if q != c]:
            if strength > ex and e > XL.SI_K_EDGE_KEV and abs(c - (e - esc)) <= LINE_TOL_KEV:
                found.append((c, 'Si escape of %s' % name + tail, 'escape'))
                break
        else:
            rest.append(c)
    if band is not None:
        a, b = band[0] - esc, band[1] - esc
        ia, ib = pr.band(a, b)
        best = None
        for i in range(ia, ib):                           # away from the escapes already found
            if pr.z[i] >= z and not any(abs(pr.x[i] - f[0]) < fwhm / 2 for f in found) and                     (best is None or pr.z[i] > pr.z[best]):
                best = i
        if best is not None and free(pr.centroid(best)):
            found.append((pr.centroid(best), 'Si escape of the Compton peak' + tail, 'compton escape'))
    if escape == 'fitted':
        known = list(found)
        found = []
    else:
        known = found
    table = _table_lines(lo - LINE_TOL_KEV, hi + LINE_TOL_KEV, beam_kev)
    for c in rest:
        if any(abs(c - f[0]) < fwhm / 2 for f in known):
            continue
        near = sorted((abs(e - c), name) for e, name in table if abs(e - c) <= LINE_TOL_KEV)[:LINE_GUESSES]
        if near:
            found.append((c, 'not modelled: ' + ' '.join('%s?' % name for _d, name in near), 'element'))
        else:
            found.append((c, 'not modelled: a peak at %.4g keV' % c, 'unknown'))
    out = [dict(energy=c, label=label, kind=kind) for c, label, kind in found]
    return sorted(out, key=lambda g: g['energy'])[:LINE_LABELS]


# ---- what the previews show: a series, as the window hands it

@dataclasses.dataclass
class Series:
    """The selected spectra as the previews show them (#738 Task 7a). ``data``: the sum's spectrum per point, (N, 3)
    energy keV / value / σ, as Fit lines fits them. ``kind`` (``KINDS``), ``levels`` (each point's intensity) and
    ``edge_index`` choose the default points; ``xs`` and ``x_name`` (each point's beam energy in keV, or Qz) and
    ``names`` (each point's scan, where several are selected) go in the titles. ``data_id``: what names the data
    (``data_id_of``). ``plan_for(preset)``: Fit lines' plan (``fitlines.Plan``) under the settings now; it may
    raise ``fitlines.Refused``. The per-element fit: ``elements`` ({element: [spectrum or None per point]}) and
    ``elements_options_for(plan)`` (``fitlines.elements_options``' dict), or ``load_elements()`` giving both (or
    None), called once when first needed; ``elements_off``: why there is none to show ('' where there is), or a
    callable saying it now (``off``). ``ids``:
    each point's spectrum's name (the file and its number), which the ghosts follow (``id_of``)."""
    data: list
    kind: str = 'time'
    levels: list = None
    edge_index: int = None
    xs: list = None
    x_name: str = ''
    names: list = None
    data_id: str = ''
    plan_for: object = None
    elements: dict = None
    elements_options_for: object = None
    load_elements: object = None
    elements_off: str = ''
    ids: list = None

    def __post_init__(self):
        self.data = [np.asarray(d, float) for d in self.data]
        if self.levels is None:
            self.levels = levels_of(self.data)
        if not self.data_id:
            self.data_id = data_id_of(self.data)

    def id_of(self, k):
        """Point ``k``'s spectrum's name (``ids``: the file and its number in the list), so that a ghost follows its
        spectrum when the series loses or gains points; its index where ``ids`` is not given."""
        return self.ids[k] if self.ids is not None and k < len(self.ids) else k

    def off(self):
        """Why there is no per-element fit to show now ('' where there may be): ``elements_off``, called where it is a
        callable (the window's: the preference as it is now)."""
        v = self.elements_off
        return (v() if callable(v) else v) or ''

    def element_inputs(self):
        """({element: [spectrum per point]}, elements_options_for) or None, loading them once (``load_elements``)."""
        if self.off():
            return None
        if self.elements is None and self.load_elements is not None:
            got, self.load_elements = self.load_elements(), None
            if got:
                self.elements, self.elements_options_for = got
        if not self.elements or self.elements_options_for is None:
            return None
        return self.elements, self.elements_options_for


def levels_of(data, window=None):
    """Each spectrum's intensity for the default points: its values summed over ``window`` (lo, hi keV; None: all)."""
    out = []
    for d in data:
        d = np.asarray(d, float)
        m = np.ones(len(d), bool) if window is None else (d[:, 0] >= min(window)) & (d[:, 0] <= max(window))
        out.append(float(np.nansum(d[m, 1])) if m.any() else float('nan'))
    return out


def data_id_of(data, extra=''):
    """A hash of the spectra ``data`` (every value) and ``extra`` (the file, scans, elements): the data's name in
    ``sum_key``, so that another normalisation or calibration moves it."""
    h = hashlib.sha1(str(extra).encode('utf-8'))
    for d in data:
        h.update(np.ascontiguousarray(np.asarray(d, float)).tobytes())
    return h.hexdigest()


def kind_of(pars, beams=None, centre=None, window=None, qc=None):
    """(kind, edge_index, xs, x_name) of the selected spectra for the default points, from their header parameters
    ``pars`` and beam energies ``beams`` (keV, NaN where not known): one spectrum 'single'; a beam that moves, an
    energy scan, 'energy-edge' where it crosses the edge of a line in ``window`` near ``centre``
    (``mcaelements_fit.edge_crossed``; ``edge_index`` its last point below), else 'energy'; an XFNTR curve 'xfntr'
    (``fitlines.experiment_type``; ``edge_index`` the point whose Qz is nearest ``qc``, the critical Qz in 1/A, as the
    Fit check marks it; None without one: a third of the way); else a series in time 'time'. ``xs``:
    the beam energies of an energy scan ('E, keV'), the Qz of an XFNTR curve ('Qz'), else None."""
    from . import fitlines
    n = len(pars)
    if n <= 1:
        return 'single', None, None, ''
    b = np.asarray(beams if beams is not None else [np.nan] * n, float)
    if np.isfinite(b).all() and float(np.ptp(b)) > fitlines.BEAM_MOVES_KEV:
        from . import mcaelements_fit
        hit = mcaelements_fit.edge_crossed(b, centre, window)
        if hit is not None:
            below = np.nonzero(b < hit[1])[0]
            if len(below):
                return 'energy-edge', int(below.max()), list(b), 'E, keV'
        return 'energy', None, list(b), 'E, keV'
    kind, _why = fitlines.experiment_type(pars)
    if kind == 'xfntr':
        try:
            qz = [float(p['Q'][2]) for p in pars]
        except (KeyError, IndexError, TypeError, ValueError):
            return 'xfntr', None, None, ''
        near = None
        if qc is not None and np.isfinite(qc) and qc > 0:
            near = int(np.argmin(np.abs(np.asarray(qz) - float(qc))))
        return 'xfntr', near, qz, 'Qz'
    return 'time', None, None, ''


def plan_from_preset(data, preset, pars=None, options=None, poisson=None):
    """Fit lines' plan (``fitlines.plan``) of ``data`` under ``preset`` alone, as the window would make it with that
    preset in force: the sum's options and line options from ``mcapresets.to_legacy``, the range and centres from
    ``options`` (``peaks.FitOptions``) where the preset takes them from the file. For the previews without a window
    (tests, scripts)."""
    from . import fitlines, mcapresets
    from .fitcore import peaks
    fields, lo, extra, _ = mcapresets.to_legacy(preset)
    o = dataclasses.replace(options or peaks.FitOptions(), **fields)
    lopt = fitlines.line_options({'mca_line_options': dict(lo, noise_set=True)})
    weights = _get(mcapresets.validate(preset)[0], 'statistics.weights')
    return fitlines.plan(data, list(pars) if pars is not None else [{} for _ in data], o, line_opts=lopt,
                         poisson=(weights != 'data') if poisson is None else bool(poisson), elements_extra=extra,
                         preset=preset)
