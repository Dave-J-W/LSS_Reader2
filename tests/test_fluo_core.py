"""The core pieces of the experiment layout's Fluorescence (#399 part 2): Experiment.exafs and its default box, saved
and remade as the workbook kind 'exafs'; the fluorescence burn (burn.from_line, Experiment.burn_fluorescence) and its
routing ('burn-fluo'), and its refusal without MCA files; compare.normalise_at. Synthetic data only: NX school
has no MCA."""
import numpy as np
import pytest

import synth
from lss_core import exafs as ex
from lss_core import live, workbook
from lss_core.experiment import Experiment


def _escan_run(tmp_path):
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['escan'])
    d = m.get('escan')                         # the DataSet (Manifest.run would evaluate its call)
    return Experiment(m.spec_path(d)), list(d.scans)


def _one_scan(tmp_path, command, name='e'):
    rows = np.column_stack([np.linspace(8.9, 9.1, 5), np.zeros(5), np.ones(5), np.full(5, 1e5)])
    return Experiment(synth.write_spec(str(tmp_path / name), [synth.spec_scan(1, name, ['en', 'L', 'Seconds', 'Monc'],
                                                                               rows, command=command, image=False)]))


def test_default_box_is_the_edge_line_plus_minus_0275(tmp_path):
    exp = _one_scan(tmp_path, 'escan 8.979 8.9 9.1 4 1')
    found = ex.edge_line(8.979)
    assert found is not None
    assert ex.scan_start_kev(exp, 1) == 8.979 and ex._scan_edge(exp, 1) == found[1]
    assert ex.default_box(exp, [1]) == pytest.approx((found[2] - 0.275, found[2] + 0.275))
    assert ex.DEFAULT_BOX_HALF_KEV == 0.275


def test_default_box_refuses_without_an_edge(tmp_path):
    assert ex.edge_line(4.5) is None                  # no K or L3 edge of the table within 0.06 keV of 4.5 keV
    exp = _one_scan(tmp_path, 'escan 4.5 4.4 4.6 4 1', 'a')
    with pytest.raises(ValueError, match='no edge of the table within .* of 4.5 keV: give window='):
        ex.default_box(exp, [1])
    exp = _one_scan(tmp_path, 'ascan ih 0 0 4 1', 'b')   # no start energy to read
    assert ex.scan_start_kev(exp, 1) is None and ex._scan_edge(exp, 1) is None
    with pytest.raises(ValueError, match='no start energy.*give window='):
        ex.default_box(exp, [1])
    with pytest.raises(ValueError, match='no scans given'):          # M8 of part 2's final review: not an IndexError
        ex.default_box(exp, [])


def test_experiment_exafs_equals_the_module_call(tmp_path):
    exp, scans = _escan_run(tmp_path)
    a = exp.exafs(scans, window=(4.8, 5.2), absorbers='point', errors='legacy')
    b = ex.exafs(exp, scans, (4.8, 5.2), absorbers='point', errors='legacy')
    np.testing.assert_array_equal(a.rows, b.rows)


def test_exafs_saved_and_remade(tmp_path):
    exp, scans = _escan_run(tmp_path)
    recipe = ex.script_line(scans, (4.8, 5.2), absorbers='point', errors='legacy')
    assert recipe.startswith('res = exp.exafs([')
    call, res, used, _pts = live.remake(recipe, scans, exp)
    np.testing.assert_array_equal(res.rows, exp.exafs(scans, window=(4.8, 5.2), absorbers='point',
                                                      errors='legacy').rows)
    kind, items = live.item_for(call, res, used)
    assert kind == 'exafs' and 'exafs' in workbook.KINDS
    assert items[0]['columns'] == list(ex.COLUMNS)
    wb = workbook.Workbook(str(tmp_path / 'wb.xlsx'))
    rid = wb.add_result(kind, recipe=recipe, origin='auto', **items[0])
    wb.save()
    assert rid


def test_exafs_fitted_saved_and_remade(tmp_path, monkeypatch):
    """M8 of part 2's final review: the recipe of an EXAFS curve fitted at each point (fitted=True) remakes it: the
    remake makes the very call that made it (spied: one such fit of the synthetic run takes minutes, and the
    experiment layout's test runs one through the page), and its result is what that call returns."""
    exp, scans = _escan_run(tmp_path)
    recipe = ex.script_line(scans, (4.8, 5.2), fitted=True, absorbers='point', errors='legacy')
    assert 'fitted=True' in recipe
    calls = []
    real = Experiment.exafs

    def spy(self, *a, **k):
        calls.append((a, k))
        return real(self, *a, **dict(k, fitted=False))           # the result's shape, without the minutes
    monkeypatch.setattr(Experiment, 'exafs', spy)
    call, res, used, _pts = live.remake(recipe, scans, exp)
    assert len(calls) == 1 and calls[0][1]['fitted'] is True
    (args, kw), = calls
    assert list(args[0]) == scans and tuple(kw['window']) == (4.8, 5.2)
    assert kw['absorbers'] == 'point' and kw['errors'] == 'legacy'
    kind, items = live.item_for(call, res, used)
    assert kind == 'exafs' and items[0]['columns'] == list(ex.COLUMNS)


def test_mca_burn_routed_to_fluorescence(tmp_path):
    from synthetic import mca_burn
    from expgui.window import session_from_spec
    from lss_core import series
    spec, _truth = mca_burn.write(tmp_path / 'b')
    kinds = [k for _l, _s, k in session_from_spec(spec)]
    assert kinds == ['burn-fluo']
    assert series.burn_kind(('Vortex',), 0.0) == 'burn-fluo'
    assert series.burn_kind(('Pilatus', 'Vortex'), 5.0) == 'burn-gid'
    assert series.burn_kind(('Pilatus',), 0.0) == 'burn-ref'


def test_a_burn_without_its_mca_file_is_refused_with_a_sentence(tmp_path):
    """M9 of part 2's final review: a Vortex-only burn is routed 'burn-fluo' by its header; where its MCA file is not
    beside the SPEC file, Experiment.burn_fluorescence says so before any fit (it failed inside dynamics.run)."""
    import os
    from synthetic import mca_burn
    from expgui.window import session_from_spec
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=4)
    os.remove(os.path.join(os.path.dirname(spec), 'vortex', '%s_1_mca' % os.path.basename(spec)))
    assert [k for _l, _s, k in session_from_spec(spec)] == ['burn-fluo']
    with pytest.raises(ValueError, match=r"no MCA file of scan 1 in the folder 'vortex' beside the SPEC file"):
        Experiment(spec).burn_fluorescence([1], window=(6.0, 6.8))


def test_from_line_finds_a_falling_line(tmp_path):
    from synthetic import mca_burn
    from lss_core import burn, dynamics
    from lss_core.fitcore import peaks
    spec, truth = mca_burn.write(tmp_path / 'b', npts=10, decay=0.01)
    exp = Experiment(spec)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(6.0, 6.8))
    dyn = dynamics.run(exp, [1], mca_options=o)
    res = burn.from_line(dyn)
    assert res.kind == 'fluorescence' and list(res.values) == ['intensity']
    np.testing.assert_allclose(res.t, np.asarray(dyn.t_mca, float) * 60.0)
    np.testing.assert_allclose(res.t, truth['t_mid'], atol=1e-9)              # each spectrum's middle, as made
    # the known truth (M9 of part 2's final review): the fitted line follows the area made, one scale for every
    # spectrum (per monitor count, with the monitor's factor), within 4 of its own errors
    y, s = (np.asarray(v, float) for v in res.values['intensity'])
    ratio = y / truth['area']
    assert np.all(np.abs(ratio / ratio.mean() - 1.0) < 4.0 * s / y)
    assert res.trends['intensity'].best != 'constant'          # a 10 %/10 s fall is seen
    from matplotlib.figure import Figure
    burn.plot(res, Figure())                                     # its axis label: burn.UNITS['fluorescence']
    b = exp.burn_fluorescence([1], window=(6.0, 6.8))
    np.testing.assert_allclose(b.values['intensity'][0], res.values['intensity'][0], rtol=1e-12)
    assert b.dynamics is not None
    np.testing.assert_allclose(b.seconds, np.full(len(b.t), 2.0))   # each spectrum's own count time (#@CTIME)


def test_mca_burn_line_is_inside_its_spectra(tmp_path):
    from synthetic import mca_burn
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=3)
    exp = Experiment(spec)
    d = next(iter(exp.spectra([1])))[2]
    e = np.asarray(exp.fluorescence([1]).spectra[0], float)[:, 0]
    assert e.min() < 6.0 and e.max() > 6.8 and len(d['Vortex']) == mca_burn.CHANNELS


def test_from_line_needs_three_spectra(tmp_path):
    from synthetic import mca_burn
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=3)
    exp = Experiment(spec)
    from lss_core import burn, dynamics
    dyn = dynamics.run(exp, [1], mca_options=None)
    dyn.line = (np.array([1.0, np.nan, 2.0]), np.array([0.1, 0.1, 0.1]))
    with pytest.raises(ValueError, match='3 spectra'):
        burn.from_line(dyn)


def test_fluorescence_burn_saved_and_remade(tmp_path):
    from synthetic import mca_burn
    from lss_core import burn
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=8)
    exp = Experiment(spec)
    recipe = burn.fluorescence_script([1], window=(6.0, 6.8), errors=None)
    assert recipe.startswith('res = exp.burn_fluorescence([1], window=(6.0, 6.8)')
    call, res, used, _pts = live.remake(recipe, [1], exp)
    kind, items = live.item_for(call, res, used)
    assert kind == 'burn test' and items[0]['scans'] == [1] and items[0]['columns'][0] == 'time_s'
    np.testing.assert_allclose(res.values['intensity'][0],
                               exp.burn_fluorescence([1], window=(6.0, 6.8)).values['intensity'][0], rtol=1e-12)


def test_normalise_at():
    from lss_core import compare
    c = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4], [2.0, 6.0, 0.6]], 0.5)
    y0, s0 = 3.0, 0.3                       # y and dy interpolated at 0.5
    y = np.array([2.0, 4.0, 6.0])
    s = np.array([0.2, 0.4, 0.6])
    np.testing.assert_allclose(c[:, 0], [0.0, 1.0, 2.0])
    np.testing.assert_allclose(c[:, 1], y / y0)
    np.testing.assert_allclose(c[:, 2], np.abs(y / y0) * np.sqrt((s / y) ** 2 + (s0 / y0) ** 2))
    assert np.all(np.isnan(compare.normalise_at([[0.0, 1.0, 0.1], [1.0, 1.0, 0.1]], 3.0)[:, 1:]))
    assert np.all(np.isnan(compare.normalise_at([[0.0, 0.0, 0.1], [1.0, 0.0, 0.1]], 0.5)[:, 1:]))
    assert np.all(np.isnan(compare.normalise_at([[0.0, 1.0, 0.1], [1.0, 1.0, 0.1]], float('nan'))[:, 1:]))


def test_normalise_at_value_at_qc_is_one_with_the_errors_counted_twice():
    from lss_core import compare
    c = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4], [2.0, 8.0, 0.8]], 1.0)    # Qc at a point
    assert c[1, 1] == 1.0
    np.testing.assert_allclose(c[1, 2], np.sqrt(2) * 0.4 / 4.0)       # overstated by sqrt(2), on purpose
    e = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4]], 0.0)                       # Qc at the end
    assert e[0, 1] == 1.0 and np.isfinite(e[1, 1])
    e = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4]], 1.0)
    assert e[1, 1] == 1.0


def test_normalise_at_unsorted_and_nan_points():
    from lss_core import compare
    srt = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4], [2.0, 6.0, 0.6]], 0.5)
    uns = compare.normalise_at([[2.0, 6.0, 0.6], [0.0, 2.0, 0.2], [1.0, 4.0, 0.4]], 0.5)
    np.testing.assert_allclose(uns[[1, 2, 0]], srt)                     # each point keeps its own row
    n = compare.normalise_at([[0.0, 2.0, 0.2], [np.nan, 5.0, 0.5], [1.0, 4.0, 0.4], [2.0, 6.0, 0.6]], 0.5)
    assert np.all(np.isnan(n[1, 1:]))                                    # only that point is dropped
    np.testing.assert_allclose(n[[0, 2, 3], 1], srt[:, 1])
    m = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, np.nan, 0.4], [2.0, 6.0, 0.6], [3.0, 8.0, 0.8]], 1.0)
    assert np.isfinite(m[0, 1]) and np.isnan(m[1, 1])                    # a NaN y beside Qc: y0 from the others
    np.testing.assert_allclose(m[0, 1], 2.0 / 4.0)
