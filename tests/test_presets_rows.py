"""The presets' rows for the MCA tab's Fit setup sub-tab (LSS_Reader2 #738, piece B of #736; task A1b of its plan,
docs/superpowers/plans/2026-12-17-mca-fit-setup.md): every row has a part, a tier and a fit it acts on; every row
that can take another value reaches what ``to_options`` gives; the window's Fit lines applies the fit keywords, and a
recipe remakes them."""
import numpy as np
import pytest

from lss_core import fitlines, live, mcapresets
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P

# a scan's inputs, so that the rows behind the scatter and the rate blur act: three points at 10 keV, seven
# elements' rates
SCAN = dict(beam_kev=np.full(3, 10.0), rates=np.full((7, 3), 1e4), escape_scale=0.9)


def test_every_row_has_a_known_tab_tier_and_fit():
    for o in P.OPTIONS:
        assert o.tab in P.TABS, o.path
        assert o.tier in P.TIERS, o.path
        assert o.acts_on in P.ACTS_ON, o.path
        assert o.filed in (True, False), o.path
        assert o.status is None or o.status.startswith(('engine:', '#')), o.path
        assert o.part in P.PARTS, o.path


def test_rows_cover_the_spec_parts_that_have_row_cost_controls():
    have = {o.tab for o in P.OPTIONS}
    for tab in ('preset', 'family', 'window', 'peaks', 'line', 'width', 'escape', 'scatter', 'background',
                'corrections', 'statistics', 'checks', 'strip'):
        assert tab in have, tab


def test_a_row_with_a_status_says_why_and_one_without_can_change():
    for o in P.OPTIONS:
        other = P.example_other_value(o)
        if o.status is None:
            assert other is not None and other != o.default, o.path
        elif o.kind == 'choice' and len(o.allowed) == 1:
            assert other is None, o.path


def _variants(row):
    """(preset, preset with the row changed) for every built-in, the row's parent switched on where it has one: the
    row set to its example other value, or back to its default where the built-in holds that value already."""
    other = P.example_other_value(row)
    for b in P.BUILT_IN:
        p = P.built_in(b['meta']['id'])
        if row.path in ('line.free_share', 'line.free_length'):
            P.set_path(p, 'line.tail', {'on': True, 'held': True})
        if row.path == 'line.free_step':
            P.set_path(p, 'line.step', {'on': True, 'held': True})
        p = P.validate(p)[0]
        value = row.default if P._leaf(p, row.path) == other else other
        yield p, P.set_path(P.validate(p)[0], row.path, value)


def _same(a, b):
    """Equality through dataclasses, tuples, lists and dicts, numpy arrays compared by value (``==`` on two
    ``ElementsOptions`` holding arrays raises where the arrays are not one object)."""
    import dataclasses
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return isinstance(a, np.ndarray) and isinstance(b, np.ndarray) and a.shape == b.shape and \
            bool(np.array_equal(a, b, equal_nan=True))
    if dataclasses.is_dataclass(a) and not isinstance(a, type):
        return type(a) is type(b) and all(_same(getattr(a, f.name), getattr(b, f.name))
                                          for f in dataclasses.fields(a))
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


@pytest.mark.parametrize('row', [o for o in P.OPTIONS if o.status is None], ids=lambda o: o.path)
def test_a_non_default_value_reaches_what_to_options_gives(row):
    """No control is decorative: in some built-in, the row's other value changes the fits' options, their words, or
    the settings the window applies (PresetOptions.window)."""
    assert any(not _same(P.to_options(a, **SCAN), P.to_options(b, **SCAN)) for a, b in _variants(row)), row.path


def test_same_compares_arrays_by_value():
    a, b = P.to_options(P.built_in('tail-scatter'), **SCAN), P.to_options(P.built_in('tail-scatter'),
                                                                       **dict(SCAN, beam_kev=np.full(3, 10.0)))
    assert _same(a, b) and not _same(a, P.to_options(P.built_in('tail-scatter'),
                                                     **dict(SCAN, beam_kev=np.full(3, 9.0))))


def test_rows_filter():
    assert P.rows(tab='line') and all(o.tab == 'line' for o in P.rows(tab='line'))
    assert all(o.tier == 'advanced' for o in P.rows(tier='advanced'))
    assert {o.path for o in P.rows(acts_on='check')} == {'checks.partner_ev', 'checks.merge_fraction'}


def test_set_path_makes_sections():
    p = P.set_path({}, 'a.b.c', [1])
    assert p == {'a': {'b': {'c': [1]}}}


def test_today_built_ins_give_today_fit_keywords():
    """At their defaults the new rows change nothing: extra is fit_line_series' own defaults (with no line or beam to
    guess a family from, the family's lines 'none' in the Sum too, #739 (c)), and the window's rows hold the
    preferences' defaults."""
    import inspect
    from lss_core import preferences
    from lss_core.fitcore import fluorescence
    sig = inspect.signature(fluorescence.fit_line_series).parameters
    for b in P.BUILT_IN:
        po = P.to_options(b)
        assert po.extra == {k: sig[k].default for k in ('poisson', 'width_from_run', 'fallback', 'limits_when_refused',
                                                         'family', 'target', 'family_lines', 'family_ratios',
                                                         'width_law')}, b['meta']['id']
        assert po.window['checks.elements'] == preferences.DEFAULTS['mca_elements']
        assert po.window['strip.elements'] is None and preferences.DEFAULTS['mca_channels'] == []
        assert po.window['statistics.recommend'] == preferences.DEFAULTS['mca_fit_recommended']
        assert po.window['code.legacy_dialog'] == preferences.DEFAULTS['mca_fit_legacy']
        assert po.window['beside.pymca'] == 'off' and not preferences.DEFAULTS['mca_pymca_beside']
        assert mcapresets.support(b)['checks.partner_ev'] is None


def test_pinned_range_and_centres_replace_the_scan_own():
    p = P.built_in('gauss')
    P.set_path(p, 'window.range_kev', [7.6, 8.4])
    P.set_path(p, 'peaks.centres_kev', '8.047, 8.905')
    fo = P.to_options(p, line_options=peaks.FitOptions(x_range=(1.0, 2.0), centres=(1.5,))).sum['options']
    assert fo.x_range == (7.6, 8.4) and fo.centres == (8.047, 8.905)
    P.set_path(p, 'peaks.centres_kev', 'eight')
    po = P.to_options(p, line_options=peaks.FitOptions(centres=(1.5,)))
    assert po.sum['options'].centres == (1.5,) and any('peaks.centres_kev' in w for w in po.words)


def test_free_one_at_a_time_frees_only_that_parameter():
    p = P.built_in('tail')
    assert P.to_options(p).elements.shape_free == ('tail_kev',)       # #773: the built-in frees its tail's length
    P.set_path(p, 'line.free_length', False)
    assert P.to_options(p).elements.shape_free is False
    P.set_path(p, 'line.free_length', True)
    assert P.to_options(p).elements.shape_free == ('tail_kev',)
    P.set_path(p, 'line.free_step', True)
    assert P.to_options(p).elements.shape_free == ('tail_kev', 'step')
    q = P.built_in('gauss')
    P.set_path(q, 'line.free_share', True)
    po = P.to_options(q)
    assert po.elements.shape_free is False and any('the tail is off' in w for w in po.words)


def test_family_at_the_edge_given_or_guessed():
    p = P.built_in('gauss')
    P.set_path(p, 'family.mode', 'edge')
    assert P.to_options(p, family='Cu K').extra['family'] == 'Cu K'
    po = P.to_options(p, line_options=peaks.FitOptions(centres=(8.047,)), beam_kev=[10.0])
    assert po.extra['family'] == 'Cu K' and any('guessed' in w for w in po.words)
    po = P.to_options(p)
    assert po.extra['family'] is None and any('none is fitted' in w for w in po.words)


def test_reed_ware_scale_holds_reed_fraction():
    p = P.built_in('gauss')
    assert P.to_options(p, escape_scale=0.9).elements.escape_scale == 0.9
    P.set_path(p, 'escape.scale', 'reed-ware')
    po = P.to_options(p, escape_scale=0.9)
    assert po.elements.escape_scale == 1.0 and any('Reed and Ware' in w for w in po.words)


def test_a_window_row_away_from_its_default_is_said_until_the_tab_wires_it():
    p = P.built_in('gauss')
    P.set_path(p, 'beside.pymca_snip_kev', 0.3)
    assert mcapresets.support(p)['beside.pymca_snip_kev'] == mcapresets.WAITS_WINDOW
    assert any("PyMca's SNIP width" in w for w in mcapresets.to_legacy(p)[3])
    # #738 Task 5a: the Fit setup sub-tab writes PyMca beside through to the window's preferences, so it is no
    # longer said to wait; edits() still names it
    P.set_path(p, 'beside.pymca', 'series')
    assert 'beside.pymca' not in mcapresets.support(p)
    assert not any('PyMca beside' in w for w in mcapresets.to_legacy(p)[3])
    assert 'pymca beside: series' in mcapresets.edits(p)


def _series(n=4, seed=3):
    """A small synthetic Cu K series on a 10 eV axis (counts, sigma = sqrt)."""
    rng = np.random.default_rng(seed)
    x = np.arange(6.0, 10.0, 0.01)
    out = []
    for _ in range(n):
        lam = 20 + 400 * np.exp(-0.5 * ((x - 8.047) / 0.07) ** 2)
        y = rng.poisson(lam).astype(float)
        out.append(np.column_stack([x, y, np.sqrt(np.maximum(y, 1.0))]))
    return out


def test_the_plan_passes_the_preset_fit_keywords_and_the_recipe_remakes_them():
    data = _series()
    pars = [{'Q': (0.0, 0.0, 0.01 * i), 'Energy': 10.0} for i in range(len(data))]
    p = P.built_in('gauss')
    for path, value in (('statistics.fallback', False), ('statistics.limits', False), ('width.from_run', False),
                        ('family.mode', 'edge')):
        P.set_path(p, path, value)
    plan = fitlines.plan(data, pars, peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(7.6, 8.4),
                                                      centres=(8.047,)),
                         beam=(10.0, 'test'), preset=p)
    assert plan.fit['fallback'] is False and plan.fit['limits_when_refused'] is False
    assert plan.fit['width_from_run'] is False and plan.fit['family'] == 'Cu K'
    assert any('guessed' in t for t, _ in plan.notices)
    rec = fitlines.plan(data, pars, peaks.FitOptions(x_range=(7.6, 8.4), centres=(8.047,)), beam=(10.0, 'test'),
                        preset=p, recommended=True)
    assert not set(fitlines.NOT_RECOMMENDED) & set(rec.kwargs())
    assert any('chooses its own' in t for t, _ in rec.notices)


def test_a_remake_reproduces_every_non_default_fit_keyword():
    preset = P.built_in('gauss')
    for o in P.OPTIONS:
        if o.acts_on in ('sum', 'both') and o.status is None and o.path not in P.WINDOW_PATHS:
            P.set_path(preset, o.path, P.example_other_value(o))
    # the family's lines are on in the built-ins since #739 (c) ('window'), so the first other value is 'none', which
    # passes no family: 'edge', also not the default, passes one
    P.set_path(preset, 'family.mode', 'edge')
    kw = fitlines.preset_keywords(preset, family='Cu K')
    assert kw['fallback'] is False and kw['family'] == 'Cu K' and kw['poisson'] is False
    again = live.keywords_from_recipe(fitlines.fluorescence_recipe([1], {}, dict(kw, credible=True)))
    assert {k: again[k] for k in kw} == kw


def test_a_recipe_at_the_defaults_names_none_of_the_new_keywords():
    kw = fitlines.preset_keywords(P.built_in('gauss'))
    line = fitlines.recipe_line(dict(kw, credible=True))
    assert not any(k in line for k in fitlines.PRESET_FIT_DEFAULTS)
