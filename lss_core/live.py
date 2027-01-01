"""Remaking saved results when their raw data grow (live updates, L2;
owner, 2026-11-22).

A result saved in the workbook carries its ``recipe``: the lss_core call
that made it, as the Script pane shows it (``ref = exp.reflectivity([6,
7, 8, 9], slit=(21, 11), ...)``). When its series gains scans (or its
scans gain points), ``remake`` runs that call again on the series' scans
now, and ``item_for`` turns the result into a workbook item.

The recipe text comes from a file a user can edit, so it is **not
executed**: it is parsed, and only these forms are accepted, every
argument a Python literal (numbers, strings, tuples, lists, dicts, None,
True, False) or one of the constructors in ``CONSTRUCTORS`` with literal
arguments:

- ``from lss_core... import ...`` (ignored; the names are known here);
- ``<name> = exp.<method>(...)`` with ``method`` in ``METHODS``;
- ``<name>.merge(...)`` on a fluorescence result, and ``<name>.fit_lines(FitOptions(...), ...)`` (the
  window's "Fit lines", #145) before its merges;
- on a cut (#145): ``<name>.summed_label = '...'`` and ``fits = <name>.fit(FitOptions(...))``, so a
  line cut is remade with its peak fits;
- on a GID map (#145): ``cut = <name>.cut('Q H', (lo, hi))``, a GID cut of the map, remade with it, and after
  it ``fits = <name>.fit_cut('Q H', (lo, hi), FitOptions(...))`` (#503; the same cut), so a GID cut is remade
  with its peak fits and their centres' S4–detector distance σ; also the ``fits = cut.fit(FitOptions(...))``
  the window wrote before #503;
- ``<name>.save(...)`` and ``print(...)`` (skipped: remaking writes no files).

A GIOXS reduction (#399 part 4) is ``gioxs = exp.gioxs([...], background=..., band=..., ...)`` (lss_core.gioxs.script),
saved as kind 'gioxs', one item per group of frames (lss_core.gioxs.items). A diffuse track (#399 part 4, the GIXOS
Dynamics) is ``track = exp.diffuse_track([...], (lo, hi), background=..., ...)`` (lss_core.gioxs.track_script), saved
as kind 'other', one item with its trends (lss_core.gioxs.track_items).

A GISAXS map (#399 part 5) is ``gisaxs = exp.gisaxs([...], raw_counts=..., pinhole=..., ...)`` (lss_core.gisaxs.script),
saved as kind 'gisaxs map', one item with the map's summary and no grid (lss_core.gisaxs.items). A cut of it is ``gisaxs_cut =
exp.gisaxs_cut([...], 'H', (lo, hi), ...)`` (lss_core.gisaxs.cut_script), saved as kind 'gisaxs cut', one item
(lss_core.gisaxs.cut_items). A band's intensity and position per frame is ``gisaxs_track = exp.gisaxs_track([...],
'H', (lo, hi), time=..., ...)`` (lss_core.gisaxs.track_script), saved as kind 'other', one item with its trend
(lss_core.gisaxs.track_items).

A run of Dynamics (#399 part 3) is ``run = exp.dynamics([...], fit=FitOptions(...), dose=...)``, saved as kind
'other', one item per peak quantity pair (lss_core.dynamics.workbook_items).

Anything else makes ``remake`` raise ``RecipeError`` with the reason; the
result is then left stale for the user to redo.
"""
import ast
from dataclasses import dataclass

import numpy as np

METHODS = ('reflectivity', 'fluorescence', 'gid', 'burn', 'cut', 'curve', 'exafs', 'burn_fluorescence', 'dynamics',
           'gioxs', 'diffuse_track', 'gisaxs', 'gisaxs_cut', 'gisaxs_track')
KINDS = {'reflectivity': 'reflectivity', 'fluorescence': 'fluorescence', 'gid': 'gid map', 'burn': 'burn test',
         'cut': 'line cut', 'curve': 'scan', 'exafs': 'exafs',
         'burn_fluorescence': 'burn test', 'dynamics': 'other', 'gioxs': 'gioxs', 'diffuse_track': 'other',
         'gisaxs': 'gisaxs map', 'gisaxs_cut': 'gisaxs cut', 'gisaxs_track': 'other'}
# methods that take errors=; since 2026-11-28 a recipe always says which, so one without it is older (legacy)
ERRORS_METHODS = ('reflectivity', 'fluorescence', 'gid', 'burn', 'cut', 'gioxs', 'diffuse_track', 'gisaxs',
                 'gisaxs_cut', 'gisaxs_track')
ONE_SCAN = ('burn', 'curve')     # their first argument is one scan, not a list (a burn test, a SpecPlot curve)
# #579: Experiment.reflectivity's keywords that change R and that the main window's Ref Patch recipe names only away
# from their default (foil_prior only when False, output only when not stitched, saturated never). A recipe without
# one is remade at the value it had when this was written (2026-12-16), so a later change of that default cannot
# change a remade R: foil_prior True (the default since 2026-12-02, #395), output 'stitched' (what None has meant
# since 2026-12-03, #379; named, so that it stays), saturated 'exclude'. A recipe written before those dates was
# already remade at these values.
REFLECTIVITY_FILLS = dict(foil_prior=True, output='stitched', saturated='exclude')


class RecipeError(ValueError):
    pass


def _constructors():
    from .gid import GIDParams
    from .fitcore.peaks import FitOptions
    from .absorbers import Foils, calibrated      # absfac=absorbers.calibrated(10.0), as recipes write it (#145)
    from .prereduce import PreReduction           # #933: pre=PreReduction(...) where the keywords cannot say it all
    return {'GIDParams': GIDParams, 'FitOptions': FitOptions, 'Foils': Foils, 'calibrated': calibrated,
            'PreReduction': PreReduction}


def _value(node):
    """A literal, or an allowed constructor with literal arguments."""
    if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
        name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        cons = _constructors()
        if name not in cons:
            raise RecipeError('call to %s is not allowed in a recipe' % name)
        args = [_value(a) for a in node.args]
        kw = {k.arg: _value(k.value) for k in node.keywords}
        if name == 'GIDParams' and not args:
            from .gid import BEFORE_483, BEFORE_500
            for k, v in BEFORE_483.items():      # written before 2026-12-06, when 'fit' and the header were the
                kw.setdefault(k, v)              # defaults; since #483 the window's recipe names both
            for k, v in BEFORE_500.items():      # before 2026-12-07 each level had its own light (#500); since,
                kw.setdefault(k, v)              # the window's recipe names beam_levels
        return cons[name](*args, **kw)
    try:
        return ast.literal_eval(node)
    except ValueError:
        raise RecipeError('argument %s is not a literal' % ast.dump(node)[:80])


def value(text):
    """A recipe's argument from its text: a literal, or an allowed constructor with literal arguments
    (``_constructors``: ``PreReduction(by='Monp')``, ``absorbers.calibrated(10.0)``), read, never executed (#961: a
    provenance sidecar's settings read back, ``Provenance.from_dict``)."""
    try:
        node = ast.parse(str(text), mode='eval').body
    except SyntaxError as e:
        raise RecipeError('not Python: %s' % e)
    return _value(node)


@dataclass
class Call:
    method: str
    args: list
    kwargs: dict
    merges: list          # keyword dicts of .merge calls (fluorescence)
    fitted: bool = False  # a cut's ``fits = cut.fit(...)`` (#145)
    fit: object = None    # its FitOptions (None: the defaults)
    summed_label: str = None   # a cut's ``cut.summed_label = ...``
    lines: dict = None    # a fluorescence result's ``.fit_lines(...)`` keywords (#145)
    gid_cut: tuple = None  # a GID map's ``cut = gid.cut(direction, range)`` arguments (#145)
    cut_name: str = None   # the name that cut is given (``cut``), whose ``.fit(...)`` the window wrote before #503


def _cut_key(args, kws):
    """(direction, (lo, hi)) of a GID cut's or its fit's arguments, to check that a fit is of the recipe's cut."""
    direction = args[0] if args else kws.get('direction')
    rng = args[1] if len(args) > 1 else kws.get('range')
    try:
        return str(direction), tuple(float(v) for v in rng)
    except (TypeError, ValueError):
        raise RecipeError('a GID cut needs a direction and a (from, to) range, not %r, %r' % (direction, rng))


def parse(recipe):
    """The one exp call of a recipe (and its merges), checked (module docstring)."""
    try:
        tree = ast.parse(recipe or '')
    except SyntaxError as e:
        raise RecipeError('not Python: %s' % e)
    call, var, merges = None, None, []
    for st in tree.body:
        if isinstance(st, (ast.ImportFrom, ast.Import)):
            mod = st.module if isinstance(st, ast.ImportFrom) else st.names[0].name
            if not (mod or '').startswith('lss_core'):
                raise RecipeError('import of %s is not allowed' % mod)
            continue
        if isinstance(st, ast.Assign) and isinstance(st.value, ast.Call):
            f = st.value.func
            if (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == 'exp'
                    and f.attr in METHODS and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)):
                if call is not None:
                    raise RecipeError('more than one reduction in the recipe')
                call = Call(f.attr, [_value(a) for a in st.value.args],
                            {k.arg: _value(k.value) for k in st.value.keywords}, merges)
                var = st.targets[0].id
                continue
        if call is not None and call.method == 'gid' and isinstance(st, ast.Assign) and len(st.targets) == 1:
            v = st.value
            if (isinstance(st.targets[0], ast.Name) and isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute)
                    and isinstance(v.func.value, ast.Name)):
                on, attr = v.func.value.id, v.func.attr
                args, kws = [_value(a) for a in v.args], {k.arg: _value(k.value) for k in v.keywords}
                if on == var and attr == 'cut':
                    call.gid_cut = (args, kws)
                    call.cut_name = st.targets[0].id
                    continue
                if call.gid_cut is not None and on == var and attr == 'fit_cut':       # #503
                    if _cut_key(args, kws) != _cut_key(*call.gid_cut):
                        raise RecipeError("the fit is of another cut than the recipe's: %r, not %r"
                                          % (_cut_key(args, kws), _cut_key(*call.gid_cut)))
                    call.fitted = True
                    call.fit = args[2] if len(args) > 2 else kws.get('options')
                    continue
                if call.gid_cut is not None and on == call.cut_name and attr == 'fit':  # as written before #503
                    call.fitted = True
                    call.fit = args[0] if args else (next(iter(kws.values())) if kws else None)
                    continue
        if call is not None and call.method == 'cut' and isinstance(st, ast.Assign) and len(st.targets) == 1:
            t, v = st.targets[0], st.value
            if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == var
                    and t.attr == 'summed_label'):
                call.summed_label = _value(v)
                continue
            if (isinstance(t, ast.Name) and isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute)
                    and isinstance(v.func.value, ast.Name) and v.func.value.id == var and v.func.attr == 'fit'):
                call.fitted = True
                call.fit = _value(v.args[0]) if v.args else (_value(v.keywords[0].value) if v.keywords else None)
                continue
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            f = st.value.func
            if isinstance(f, ast.Name) and f.id == 'print':
                continue
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == var:
                if f.attr == 'save':
                    continue
                if f.attr == 'fit_lines' and call is not None and call.method == 'fluorescence':
                    args = [_value(a) for a in st.value.args]
                    call.lines = dict(zip(('options', 'poisson', 'detector_width', 'noise_kev', 'strip_escapes'),
                                          args), **{k.arg: _value(k.value) for k in st.value.keywords})
                    continue
                if f.attr == 'merge' and call is not None and call.method == 'fluorescence':
                    merges.append(dict(zip(('window', 'x', 'jitter'), [_value(a) for a in st.value.args]),
                                       **{k.arg: _value(k.value) for k in st.value.keywords}))
                    continue
        raise RecipeError('statement not allowed in a recipe: %s' % ast.dump(st)[:80])
    if call is None:
        raise RecipeError('no exp.<reduction>(...) call in the recipe')
    return call


def carry_points(points, then, now):
    """The point selection for a remake (owner, 2026-11-22: "point selection
    ... should be preserved across updates"): every frame the user left out
    stays out; frames written since (indices from ``then[scan]``, the
    scan's points when the result was saved, up to ``now[scan]``) are
    added; scans without a selection are used whole. ``points``: the
    recipe's {scan: [frames]} or None; returns it updated, or None."""
    if not points:
        return None
    out = {}
    for scan, chosen in points.items():
        scan = int(scan)
        chosen = sorted(int(c) for c in chosen)
        t, n = (then or {}).get(scan), (now or {}).get(scan)
        if t is not None and n is not None and n > t:
            chosen += list(range(t, n))
        out[scan] = chosen
    return out


def recipe_preset(recipe):
    """The MCA fit preset a fluorescence recipe records, validated: its ``flu.fit_lines(..., preset=...)`` keyword
    where its rows go through the one entry (``fitlines.recipe_line``, #809 item 2), else its '# preset: <json>'
    comment line (#636; ``parse`` cannot see it: ast drops comments); None when there is none or it cannot be
    read."""
    from . import mcapresets
    try:
        lines = parse(recipe).lines
    except (RecipeError, SyntaxError, ValueError, TypeError):
        lines = None
    if lines and lines.get('preset') is not None:
        try:
            return mcapresets.validate(lines['preset'])[0]
        except (ValueError, TypeError, AttributeError, KeyError):
            return None
    for line in (recipe or '').splitlines():
        line = line.strip()
        if line.startswith('# preset:'):
            try:
                return mcapresets.from_json(line[len('# preset:'):].strip())
            except (ValueError, TypeError):
                return None
    return None


def keywords_from_recipe(recipe):
    """Every Fit lines keyword (``fitlines.FIT_LINES_KEYS``) a fluorescence recipe's ``flu.fit_lines(...)`` is remade
    with: those it names, the rest at ``FluorescenceResult.fit_lines``' defaults, which a recipe leaves out (#738
    A1b), and ``target`` where the recipe names one (#738 A2: a pinned Target). The remake uses every keyword the recipe
    names, never the preset's name; {} where it fits no lines."""
    import inspect
    from .experiment import FluorescenceResult
    from .fitlines import FIT_LINES_KEYS
    call = parse(recipe)
    if call.lines is None:
        return {}
    sig = inspect.signature(FluorescenceResult.fit_lines).parameters
    out = {k: call.lines[k] if k in call.lines else sig[k].default for k in FIT_LINES_KEYS}
    if 'target' in call.lines:
        out['target'] = call.lines['target']
    return out


def remake(recipe, scans, exp, then=None, now=None):
    """Run the recipe's reduction again on ``scans`` (the series' data scans
    now; a burn test keeps its one scan), with its point selection carried
    over (``carry_points``; ``then``/``now``: {scan: points} when saved and
    now). Returns (Call, result, scans used, points used)."""
    call = parse(recipe)
    kw = dict(call.kwargs)
    if call.method in ERRORS_METHODS and 'errors' not in kw:
        kw['errors'] = 'legacy'      # written before 2026-11-28, when no errors= meant legacy (lss_core.errors.DEFAULT)
    if call.method == 'reflectivity' and 'step_error' not in kw:
        kw['step_error'] = 'sandwich'   # written before 2026-12-08, when the steps had the fit's own error (#374)
    if call.method == 'reflectivity' and 'between_scans' not in kw:
        kw['between_scans'] = False     # written before 2026-12-08, when no between_scans= meant off (#520)
    if call.method == 'reflectivity':   # #579: the window's recipe names these only away from their defaults
        for key, value in REFLECTIVITY_FILLS.items():
            kw.setdefault(key, value)
    if call.method in ('cut', 'fluorescence') and 'absfac' not in kw:
        from .absorbers import ABSFAC_10KEV
        kw['absfac'] = ABSFAC_10KEV  # written before 2026-11-29, when no absfac= meant 50 um Al at 10 keV (absorber_model)
    if call.method in ('cut', 'fluorescence', 'curve') and 'monitor_gain' not in kw and 'per_photon' not in kw:
        kw['monitor_gain'] = False   # written before 2026-12-01, when no monitor_gain= meant off (#333)
    if call.method == 'burn' and 'estimator' not in kw:
        kw['estimator'] = 'stretched'   # written before 2026-11-28, when it was the default (lss_core.burn.DEFAULT_ESTIMATOR)
    if call.method == 'gid' and 'params' not in kw:
        from .gid import BEFORE_483, BEFORE_500
        kw['params'] = dict(BEFORE_483, **BEFORE_500)  # before 2026-12-06 (#483): 'fit', the header distance
    raw = kw.pop('points', None)
    if call.method == 'burn' and isinstance(raw, (list, tuple)):       # a burn's points: one scan's list
        raw = {int(call.args[0]): list(raw)}
    pts = carry_points(raw, then, now)
    if call.method == 'burn':
        used = [int(call.args[0])]
        if pts is not None and used[0] in pts:
            kw['points'] = pts[used[0]]
        res = exp.burn(used[0], **kw)
    elif call.method == 'curve':                          # a SpecPlot curve: its one scan, all its points (#145)
        used = [int(call.args[0])]
        res = exp.curve(used[0], *call.args[1:], **kw)
    else:
        used = sorted(int(s) for s in scans)
        if pts is not None:
            kw['points'] = pts
        res = getattr(exp, call.method)(used, *call.args[1:], **kw)
    if call.method == 'cut':
        if call.summed_label is not None and getattr(res, 'summed_label', None) is not None:
            res.summed_label = call.summed_label
        res.fits = res.fit(call.fit) if call.fitted else None
    if call.lines is not None:
        res.fit_lines(**call.lines)
        pre = recipe_preset(recipe)
        if pre is not None and hasattr(res, 'preset'):
            res.preset = pre                # #636: the remade fit names the preset it was made under, as saved
    if call.gid_cut is not None:
        args, kws = call.gid_cut
        res.cut_data = res.cut(*args, **kws)
        res.cut_direction = str(args[0] if args else kws.get('direction', 'Q H'))
        if call.fitted:                     # #503: as GIDResult.fit_cut, on the cut just made
            from .fitcore import peaks
            c = np.asarray(res.cut_data, float)
            res.cut_fits = peaks.fit_all(c[:, 0], c[:, 1], c[:, 2], call.fit)
            res.cut_fit_distance = res.cut_distance_errors(res.cut_direction, _cut_key(args, kws)[1], res.cut_fits)
    for m in call.merges:
        res.merge(**m)
    return call, res, used, pts


def item_for(call, res, scans, label=''):
    """(kind, [workbook items]) for a remade result, as the window's Save makes them."""
    kind = KINDS[call.method]
    if call.method == 'reflectivity':
        scans = list(scans)
        d = np.asarray(res.ref, float)
        items = [dict(scans=scans, data=d, columns=['Qz', 'R', 'dR', 'dQz'][:d.shape[1]], label='R')]
        if res.rrf is not None and len(res.rrf):
            r = np.asarray(res.rrf, float)
            items.append(dict(scans=scans, data=r, columns=['Qz', 'R/RF', 'd(R/RF)', 'dQz'][:r.shape[1]],
                              label='R/RF'))
        return kind, items
    if call.method == 'fluorescence':
        d = np.asarray(res.rows, float)
        cols = ['frame', 'Qz', 'energy', 'I', 'dI'] + (['I_xeray', 'dI_xeray'] if d.ndim == 2 and d.shape[1] >= 7 else [])
        fits = []
        lines = getattr(res, 'lines', None)
        if lines and lines.get('each'):                   # as the window saves Fit lines' fits
            fits = [('sum of %d spectra' % len(lines['each']), lines['ref'])] + \
                [('frame %d' % int(r[0]), f) for r, f in zip(res.rows, lines['each'])]
        return kind, [dict(scans=list(scans), data=d, columns=cols, label=label or res.command, fits=fits)]
    if call.method == 'exafs':
        from .exafs import COLUMNS
        return kind, [dict(scans=list(scans), data=np.asarray(res.rows, float), columns=list(COLUMNS),
                           label=label or 'EXAFS')]
    if call.method == 'burn_fluorescence':
        cols, arr = res.data(('intensity',))
        return kind, [dict(scans=list(scans), data=arr, columns=cols, label=label or 'fluorescence burn',
                           trends=list(res.trends.items()), time_axis=res.time)]
    if call.method == 'dynamics':                          # a run (F115): the window's items, one per peak pair
        from . import dynamics as dynmod
        fit = call.kwargs.get('fit')
        return kind, dynmod.workbook_items(res, getattr(fit, 'shape', 'gaussian'))
    if call.method == 'gid':
        if getattr(res, 'cut_data', None) is not None:      # a GID cut, saved as 'GID cut, <direction> <range>'
            item = dict(scans=list(scans), data=np.asarray(res.cut_data, float),
                        columns=[res.cut_direction.split()[0] + ' x', 'I', 'dI'], label='GID cut')
            fits = getattr(res, 'cut_fits', None)
            if fits is not None:                           # with its peak fits, as the window saves them (#503)
                item['fits'] = [('GID cut', fits)]
                dist = getattr(res, 'cut_fit_distance', None)
                if dist is not None:
                    item['fit_distance'] = {'GID cut': dist}
            return 'gid cut', [item]
        return kind, [dict(scans=list(scans), map_xyz=(res.x, res.y, res.data, res.err),
                           label=label or '2theta, beta (deg)')]
    if call.method == 'gioxs':                            # one item per group, as lss_core.gioxs.items (no recipe)
        from . import gioxs as gioxsmod
        return kind, [dict({k: v for k, v in it.items() if k != 'recipe'}, scans=list(scans))
                      for it in gioxsmod.items(res, '')]
    if call.method == 'gisaxs':                           # the map's summary, as lss_core.gisaxs.items (no recipe)
        from . import gisaxs as gisaxsmod
        return kind, [dict({k: v for k, v in it.items() if k != 'recipe'}, scans=list(scans))
                      for it in gisaxsmod.items(res, '')]
    if call.method == 'gisaxs_cut':                       # the cut, as lss_core.gisaxs.cut_items (no recipe)
        from . import gisaxs as gisaxsmod
        return kind, [dict({k: v for k, v in it.items() if k != 'recipe'}, scans=list(scans))
                      for it in gisaxsmod.cut_items(res, '')]
    if call.method == 'gisaxs_track':                     # one item with its trend, as lss_core.gisaxs.track_items
        from . import gisaxs as gisaxsmod
        return kind, [dict(it, scans=list(scans)) for _k, it, _r in gisaxsmod.track_items(res, '')]
    if call.method == 'diffuse_track':                   # one item with its trends, as lss_core.gioxs.track_items
        from . import gioxs as gioxsmod
        return kind, [dict(it, scans=list(scans)) for _k, it, _r in gioxsmod.track_items(res, '')]
    if call.method == 'curve':
        return kind, [dict(scans=[res.scan], data=np.column_stack([res.x, res.y, res.err]), columns=list(res.columns),
                           label=label or res.label, fits=[(res.fit_label, res.fit)] if res.fit is not None else [])]
    if call.method == 'cut':
        # one item per cut, labelled as the window labels its curves ('S# 1 F# 0', 'summed cuts'); the window
        # saves them as '<curve>, <direction> <range>' and matches a remade item by that prefix (#145)
        direction = call.args[1] if len(call.args) > 1 else call.kwargs.get('direction', '')
        cols = [str(direction).split()[0] + ' x', 'I', 'dI'] if direction else ['x', 'I', 'dI']
        fits = getattr(res, 'fits', None)
        items = []
        for k, c in enumerate(res.cuts):
            lab = 'summed cuts' if res.summed_label is not None else str(res.labels[k]).replace('_', ' ')
            items.append(dict(scans=list(scans), data=np.asarray(c, float)[:, :3], columns=cols, label=lab,
                              fits=[(lab, fits[k])] if fits else []))
        return kind, items
    cols, arr = res.data()
    return kind, [dict(scans=[res.scan], data=arr, columns=cols, label=label or res.kind,
                       trends=list(res.trends.items()), time_axis=res.time)]


def with_scans(recipe, scans, points=None):
    """The recipe text with its reduction's scans replaced by ``scans`` and
    its point selection by ``points`` (None: none), for the remade
    result's own recipe."""
    tree = ast.parse(recipe)
    for st in tree.body:
        if (isinstance(st, ast.Assign) and isinstance(st.value, ast.Call)
                and isinstance(st.value.func, ast.Attribute) and st.value.func.attr in METHODS
                and isinstance(st.value.func.value, ast.Name) and st.value.func.value.id == 'exp'):
            if st.value.func.attr not in ONE_SCAN and st.value.args:
                st.value.args[0] = ast.parse(repr(sorted(int(s) for s in scans)), mode='eval').body
            st.value.keywords = [k for k in st.value.keywords if k.arg != 'points']
            if points is not None:
                if st.value.func.attr == 'burn':
                    p = points.get(int(ast.literal_eval(st.value.args[0])))
                else:
                    p = points
                if p is not None:
                    st.value.keywords.append(ast.keyword('points', ast.parse(repr(p), mode='eval').body))
    return ast.unparse(tree)
