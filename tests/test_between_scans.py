"""The between-scan step error (DATA_NEEDS 17c; lss_core.patching.between_scan_term and
``Experiment.reflectivity(between_scans=)``): what changes on the sample or the beam between two joined scans,
which a join's own fit cannot see. Measured on 825 steady real joins (docs/studies/excess_remedy_real/joins/).
An option, off by default.

Invariants: off (None, False, {}) changes nothing, bit for bit; each join's step variance grows by exactly X²; the
legacy patch refuses it (rule 3: its files stay as they are). As coded, not invariant (2026-12-03, #422): with a step
at one join only, the values stay exactly as they were and only the errors grow; with steps at two or more joins,
the later scans move by about 1e-4 of R, because the wider errors weight the next overlap fit. How the errors are
propagated is still improving, so these are characterisations, changed deliberately when the propagation is."""
import math

import numpy as np
import pytest

import synth  # noqa: F401  (puts the synthetic package on the path, as the other tests)
from lss_core import patching, reflectivity as refl
from lss_core.experiment import Experiment
from synthetic import xrr, xrr_images as xi, xrr_scans as xs


def test_the_table():
    t = patching.between_scan_term
    old = patching.BETWEEN_SCANS_17C                              # every join alike (before 2026-12-03)
    assert t(0.03, table=old) == 0.0 and t(0.03, 30.0, old) == 0.0   # below Qz 0.05: none
    assert t(0.10, 0.5, old) == 0.0                               # 0.05-0.25 under a minute apart: none
    assert t(0.10, 2.0, old) == 0.008 and t(0.10, None, old) == 0.008   # a minute or more, or not known: 0.8 %
    assert t(0.30, 0.1, old) == 0.056                             # above 0.25: always 5.6 %
    assert t(0.30, table=((0.0, math.inf, 0.01, None),)) == 0.01
    assert t(0.30, table=((0.0, math.inf, 0.01, None),), moved=False) == 0.01   # one set of rows: moved or not


def test_the_split_by_whether_the_sample_moved():
    """#375 (owner, 2026-12-03): the default applies the step where the sample moved; not known counts as moved."""
    t = patching.between_scan_term
    assert t(0.03, 30.0, moved=True) == 0.0 and t(0.03, 30.0, moved=False) == 0.0
    assert t(0.10, 2.0, moved=True) == 0.008 and t(0.10, 2.0) == 0.008 and t(0.10, 2.0, moved=False) == 0.0
    assert t(0.10, 0.5, moved=True) == 0.0
    assert t(0.30, 3.0, moved=True) == 0.056 and t(0.30, 3.0, moved=None) == 0.056    # slope unchanged: 5.6 %
    assert t(0.30, 3.0, moved=False) == 0.056                     # 8 unmoved joins only: the all-joins value
    assert patching.between_scan_table(True) is patching.BETWEEN_SCANS_SPLIT
    as_json = {'moved': [list(r) for r in patching.BETWEEN_SCANS_MOVED],
               'still': [list(r) for r in patching.BETWEEN_SCANS_STILL],
               'moved_slope': [list(r) for r in patching.BETWEEN_SCANS_MOVED_SLOPE]}
    assert patching.between_scan_table(as_json) == patching.BETWEEN_SCANS_SPLIT
    two = patching.between_scan_table({k: as_json[k] for k in ('moved', 'still')})
    assert set(two) == {'moved', 'still'}                         # an older table: no third class
    assert t(0.10, 2.0, two, moved=True, slope=True) == 0.008     # ... so a changed slope takes the moved rows


def test_a_moved_join_whose_slope_changed_gets_more():
    """#375 (owner, 2026-12-03, "Yes, build it"): moved and the slope changed across the join: 3.3 % at 0.05-0.25
    (a minute apart) and 12 % above; a still join with a changed slope keeps the still rows (0 of 7 missed); a
    moved join whose slope cannot be judged (None) keeps the moved rows; not known whether it moved counts as moved."""
    t = patching.between_scan_term
    assert t(0.10, 2.0, moved=True, slope=True) == 0.033 and t(0.30, 3.0, moved=True, slope=True) == 0.12
    assert t(0.10, 2.0, moved=True, slope=False) == 0.008 and t(0.10, 2.0, moved=True, slope=None) == 0.008
    assert t(0.10, 2.0, moved=False, slope=True) == 0.0 and t(0.30, 3.0, moved=False, slope=True) == 0.056
    assert t(0.10, 2.0, moved=None, slope=True) == 0.033
    assert t(0.10, 0.5, moved=True, slope=True) == 0.0 and t(0.03, 30.0, moved=True, slope=True) == 0.0
    assert t(0.10, 2.0, patching.BETWEEN_SCANS_17C, moved=True, slope=True) == 0.008   # one table: no split


def test_slope_flagged_from_the_unscaled_rows():
    """joinchecks.slope_flagged: a changed slope across the overlap is flagged whatever the scans' levels; the
    same slope is not; fewer than 3 overlap points a side cannot be judged (None)."""
    from lss_core import joinchecks as jc
    q_a, q_b = np.linspace(0.05, 0.10, 11), np.linspace(0.08, 0.13, 11)

    def rows(q, level, slope, q0=0.09):
        y = level * np.exp(-30 * (q - q0) + slope * (q - q0))
        return np.column_stack([q, y, 0.002 * y])
    a = rows(q_a, 1.0, 0.0)
    assert jc.slope_flagged(a, rows(q_b, 37.0, 0.0)) is False       # a level change only
    assert jc.slope_flagged(a, rows(q_b, 37.0, 25.0)) is True       # the slope changed
    assert jc.slope_flagged(a, rows(np.linspace(0.095, 0.13, 11), 1.0, 0.0)) is None   # 2 overlap points of a
    per = {1: a, 2: rows(q_b, 3.0, 25.0)}
    assert jc.join_slopes(per, [1, 2]) == {0: True}


def test_a_moved_sample_gets_the_moved_step(tmp_path):
    """The same scans with Sample_X moved before the second scan, or not: only the term of that join changes
    (0.05–0.25: 0.80 % moved, none stayed; above 0.25 moved and stayed both get 5.6 % since the slope class)."""
    d = xs.measure(xrr.bare_water(), xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)],
                                                   overlap=3), seed=5)
    spec = xi.render(d, tmp_path, 'xrr')
    terms = {}
    for dx in (0.0, 2.0):
        exp = Experiment(spec)
        ks = sorted(exp.scans)
        for i, k in enumerate(ks):
            exp.scans[k].parameters.update(Sample_X=0.0 if i < 1 else dx, Tilt=0.0)
        r = exp.reflectivity(ks, errors='budget', between_scans=True)
        assert r.settings['join_moved'] == {0: dx != 0, 1: False}
        assert r.settings['join_slope'][0] is None     # 3 overlap points: not judged, so the moved rows apply
        terms[dx] = r.settings['step_terms']
    assert terms[0.0].get(0) is None and terms[2.0].get(0) == 0.008
    assert terms[0.0].get(1) == terms[2.0].get(1) == 0.056         # the second join: not moved either way


def test_with_step_term_adds_in_quadrature():
    f, e = refl.with_step_term((2.0, 0.02), 0.05)
    assert f == 2.0 and math.isclose(e / f, math.hypot(0.01, 0.05))
    assert refl.with_step_term((2.0, 0.02), 0.0) == (2.0, 0.02)


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('between')
    d = xs.measure(xrr.bare_water(), xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)],
                                                   overlap=3), seed=5)
    spec = xi.render(d, tmp, 'xrr')
    return Experiment(spec), sorted(d.scans)


def test_off_changes_nothing(run):
    exp, scans = run
    base = exp.reflectivity(scans, errors='budget', between_scans=False)
    for off in (False, 0):
        r = exp.reflectivity(scans, errors='budget', between_scans=off)
        assert np.array_equal(r.ref, base.ref) and np.array_equal(r.patched, base.patched)
        assert r.settings == base.settings and 'step_terms' not in r.settings
    # the default since 2026-12-08 (owner, #520): on for the joint patch, off for the legacy one
    assert patching.DEFAULT_BETWEEN_SCANS is True
    default, on = exp.reflectivity(scans, errors='budget'), exp.reflectivity(scans, errors='budget', between_scans=True)
    assert np.array_equal(default.ref, on.ref) and default.settings == on.settings and default.settings['step_terms']
    leg = exp.reflectivity(scans, errors='budget', method='legacy')
    assert 'step_terms' not in leg.settings


LAST_ONLY = ((0.0, 0.25, 0.0, None), (0.25, math.inf, 0.056, None))   # a step at the last join only


def test_on_values_unchanged_errors_grow(run):
    """A step at the last join only: today the values stay exactly as they were, and only the errors grow."""
    exp, scans = run
    base = exp.reflectivity(scans, errors='budget', between_scans=False)
    on = exp.reflectivity(scans, errors='budget', between_scans=LAST_ONLY)
    terms = on.settings['step_terms']
    assert terms and set(terms) == {len(on.order) - 2}
    assert np.array_equal(on.ref[:, :2], base.ref[:, :2])                  # Qz and R
    assert np.all(on.ref[:, 2] >= base.ref[:, 2] * (1 - 1e-12)) and np.any(on.ref[:, 2] > base.ref[:, 2] * 1.01)
    # the replay with W and Σ beside it gives the curve's own numbers, its error column included
    ref_cd, _ = on.covariance()
    assert np.allclose(ref_cd.y, on.ref[:, 1], rtol=0, atol=0) and \
        np.allclose(ref_cd.error_column(), on.ref[:, 2], rtol=1e-12)
    # the stitched covariance carries it too
    b_st, _ = base.covariance('stitched')
    o_st, _ = on.covariance('stitched')
    assert np.array_equal(b_st.y, o_st.y) and np.all(o_st.sigma_total() >= b_st.sigma_total() * (1 - 1e-12))
    assert np.any(o_st.sigma_total() > b_st.sigma_total() * 1.02)


def test_an_earlier_step_moves_the_later_factors_slightly(run):
    """As coded (found 2026-12-03, #375): a step at an earlier join widens the merged curve's error column, and
    the next join's overlap fit weights the curve by it, so the later scans' factors move a little. On this
    synthetic run (steps at both joins: 0.80 % and 5.6 %) R moves by at most 1e-4 relative, against error bars
    of several %; the scans before the second join do not move at all. That is the averaged chain's; the stitched
    output (the default since #379) fits each join on the scans' own points, so its values do not move at all."""
    exp, scans = run
    base = exp.reflectivity(scans, errors='budget', output='averaged', between_scans=False)
    on = exp.reflectivity(scans, errors='budget', between_scans=True, output='averaged')
    assert set(on.settings['step_terms']) == {0, 1}
    assert np.array_equal(on.ref[:, 0], base.ref[:, 0])
    rel = np.abs(on.ref[:, 1] / base.ref[:, 1] - 1)
    assert 0 < rel.max() < 1e-4
    q_second = float(on.per_scan[on.order[2]][:, 0].min())
    assert np.all(rel[on.ref[:, 0] < q_second - 1e-9] == 0)
    st_base = exp.reflectivity(scans, errors='budget', between_scans=False)
    st_on = exp.reflectivity(scans, errors='budget', between_scans=True)
    assert np.array_equal(st_on.ref[:, :2], st_base.ref[:, :2])
    assert np.all(st_on.ref[:, 2] >= st_base.ref[:, 2] * (1 - 1e-12))


def test_chain_adds_exactly_x_squared(run):
    exp, scans = run
    r = exp.reflectivity(scans, errors='budget')
    sc = patching.scans_from_reflectivity(r, r.order)
    a = patching.chain(sc)
    b = patching.chain(sc, step_terms={0: 0.05})
    assert np.array_equal(a.phi, b.phi)
    assert math.isclose(b.C_steps[0, 0] - a.C_steps[0, 0], 0.05 ** 2, rel_tol=1e-12)
    assert np.array_equal(a.C_steps[1:, 1:], b.C_steps[1:, 1:])


def test_legacy_refuses(run):
    exp, scans = run
    with pytest.raises(ValueError, match='joint patch'):
        exp.reflectivity(scans, errors='budget', method='legacy', between_scans=True)


def test_an_old_recipe_without_between_scans_remakes_with_it_off(run):
    """Before 2026-12-08 no between_scans= meant off; the window's recipe now always says it (#520)."""
    from lss_core import live
    exp, scans = run
    old = "ref = exp.reflectivity(%r, errors='budget')\nref.save('x')" % scans
    call, res, used, pts = live.remake(old, scans, exp)
    assert np.array_equal(res.ref, exp.reflectivity(scans, errors='budget', between_scans=False).ref)
    assert 'step_terms' not in res.settings
    new = "ref = exp.reflectivity(%r, errors='budget', between_scans=True)\nref.save('x')" % scans
    call, res2, used, pts = live.remake(new, scans, exp)
    assert np.array_equal(res2.ref, exp.reflectivity(scans, errors='budget').ref) and res2.settings['step_terms']


def test_a_recipe_at_the_defaults_remakes_the_same_after_a_default_changes(run, monkeypatch):
    """#579: the main window's Ref Patch recipe names foil_prior only when False, output only when not stitched,
    and saturated never; live fills each (REFLECTIVITY_FILLS) so that a saved recipe remakes the R it saved even if
    one of those defaults changes later. Here every one of the three defaults is changed under the remake."""
    from lss_core import live
    exp, scans = run
    recipe = "ref = exp.reflectivity(%r, errors='budget', between_scans=True)\nref.save('x')" % scans
    saved = exp.reflectivity(scans, errors='budget', between_scans=True)
    _call, today, _used, _pts = live.remake(recipe, scans, exp)
    assert np.allclose(today.ref, saved.ref, rtol=1e-12, atol=0) and today.settings == saved.settings
    real = Experiment.reflectivity
    other = dict(foil_prior=False, output='averaged', saturated='keep')     # a later change of every default
    seen = []

    def moved(self, *a, **kw):
        seen.append({k: kw.get(k) for k in other})
        for k, v in other.items():
            kw.setdefault(k, v)
        return real(self, *a, **kw)
    monkeypatch.setattr(Experiment, 'reflectivity', moved)
    assert not np.allclose(exp.reflectivity(scans, errors='budget', between_scans=True).ref, saved.ref,
                           rtol=1e-12, atol=0)                                # the changed defaults change R
    _call, later, _used, _pts = live.remake(recipe, scans, exp)
    assert seen[-1] == live.REFLECTIVITY_FILLS                                 # the remake names all three
    assert np.allclose(later.ref, saved.ref, rtol=1e-12, atol=0) and later.settings == saved.settings
    named = recipe.replace("between_scans=True", "between_scans=True, output='points', foil_prior=False")
    live.remake(named, scans, exp)
    assert seen[-1] == dict(live.REFLECTIVITY_FILLS, output='points', foil_prior=False)   # a named one is kept


def test_a_drop_and_the_same_point_masked_give_the_same_step(dataset):
    """The term reads the rows the drops keep (#520): a dropped first point of the later scan must not set the
    join's first Qz, so the drop and the mask (F92: the same curve) give the same step and the same curve."""
    exp = Experiment(dataset)
    scans = sorted(exp.scans)[:2]
    d = exp.reflectivity(scans, drops={0: [0]})
    m = exp.reflectivity(scans, mask=[(scans[1], 0)])
    assert d.settings['step_terms'] == m.settings['step_terms'] and d.settings['step_terms']   # 0.008 here
    assert np.allclose(d.ref, m.ref, rtol=1e-12, atol=0)
