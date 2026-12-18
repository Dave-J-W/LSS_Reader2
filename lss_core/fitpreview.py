"""The Fit setup tab's previews (#738, piece B of #736; the owner's spec of 2026-12-17, "Previews"): which points
they show by default, the refit of one point, the generations that keep only the latest settings' refits, and the
key of the settings the series' sum depends on. No Qt here: ``refit_point`` runs in the worker processes
(``lss_core.procpool``), so it and its items pickle.

- ``default_points(kind, levels, edge_index=None, panels=4)``: the points the 1, 2 or 4 panels show for a type of
  experiment, from each point's intensity ``levels`` (a window sum, say).
- ``held_from(result, poisson)``: what a point's refit takes from Fit lines' fit of the series
  (``fluorescence.fit_line_series``' result): the sum's line shapes and window, the options as used, the escape and
  the fallback. Picklable.
- ``refit_point((generation, point, spectrum, held))``: point ``point``'s spectrum fitted with the series' held
  shapes. It equals Fit lines' fit at that point under the same settings, to the bit (the spec's invariant): the
  same function, ``peaks.fit_series``' linear step, on the same escape-processed spectrum, with the same shapes.
- ``Generations``: each settings change raises the generation; a refit of an older one is not drawn.
- ``sum_key(preset, data_id)``: a hash of the preset rows the series' sum fit depends on (``SUM_ROWS``) and the
  data. The sum is fitted again only when it moves.

What it previews is Fit lines' reader fit, the "Sum" result. The per-element fit holds a scatter built across the
whole series and has no fit of one point alone yet, so its preview waits for one from the fit code (#738).
"""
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
    words (what was fitted, or why nothing was)). Module level and picklable, for ``procpool.ordered_map``."""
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
    lo, hi = fit.window
    xw = x[(x >= lo) & (x <= hi)]
    p = fit.peaks[j]
    out.update(model=(xw, fit.model(xw)), components=components(fit, xw), chi2_dof=fit.chi2_dof, area=p.area,
               d_area=p.area_err,
               words=('fallback: %s' % held['fallback']) if held['fallback'] else
               "the line's centre and width held from the series' sum")
    return out
