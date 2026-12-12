"""The core pieces of the experiment layout's GID pages (#399 part 3): the GID recipe written once
(lss_core.gid.script, cut_script, cut_item), GIDResult's products kept and its cut said outside the map, a Stop for
Experiment.gid, and (Tasks 3 and 4) the burn routing and recipe, Experiment.dynamics with its recipe, the frames as
Raw data draws them and the peak positions of saved cuts. Synthetic data and NX school (public)."""
import os
import shutil

import numpy as np
import pytest

import synth
from lss_core import gid as gidmod
from lss_core import live, progress
from lss_core.experiment import Experiment
from lss_core.fitcore import peaks
from synthetic import gid_pinhole as gp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
SHAPE = (487, 195)                 # the synthetic set's frames, the Pilatus 100K's


@pytest.fixture(scope='module')
def gidmap(tmp_path_factory):
    root = str(tmp_path_factory.mktemp('gid3'))
    spec, truth = gp.make_set(root, levels=2, points=11)
    scans = truth.scan_numbers()
    return spec, scans, Experiment(spec).gid(scans)


def test_the_recipe_names_what_the_window_names():
    g = gidmod.GIDParams.for_detector(SHAPE)
    assert gidmod.script_settings(g, SHAPE) == ['response', 'distance', 'beam_levels']
    assert gidmod.script([1, 2], 'Q', g, SHAPE) == (
        "from lss_core.gid import GIDParams\n"
        "gid = exp.gid([1, 2], axes='Q', params=GIDParams(response='beam', distance='calibrate', "
        "beam_levels='shared'))\ngid.save('result')")
    legacy = gidmod.GIDParams.for_detector(SHAPE, pinhole=False)
    assert gidmod.script_settings(legacy, SHAPE) == ['pinhole']
    small = gidmod.GIDParams.for_detector((619, 487), pinhole=False)
    assert gidmod.script_settings(small, (619, 487)) == ['row_max', 'pinhole']      # GIDParams' field order
    assert gidmod.script([3], 'Angles', g, SHAPE, relax=True, points={3: [0, 2]}, more=['db_pos=(1.0, 2.0)'],
                         more_head='from lss_core import absorbers\n', name='x') == (
        "from lss_core import absorbers\nfrom lss_core.gid import GIDParams\n"
        "gid = exp.gid([3], axes='Angles', params=GIDParams(response='beam', distance='calibrate', "
        "beam_levels='shared'), relax=True, points={3: [0, 2]}, db_pos=(1.0, 2.0))\ngid.save('x')")


def test_the_cut_recipe_and_item(gidmap):
    spec, scans, res = gidmap
    base = gidmod.script(scans, 'Q', res.params, res.frame_shape)
    rec = gidmod.cut_script(base, 'Q H', 0.0, 0.5)
    assert rec == base + "\ncut = gid.cut('Q H', (0.0, 0.5))"
    opts = peaks.FitOptions()
    fitted = gidmod.cut_script(base, 'Q H', 0.0, 0.5, opts)
    assert fitted == ('from lss_core.fitcore import peaks\n' + base + "\ncut = gid.cut('Q H', (0.0, 0.5))"
                      "\nfits = gid.fit_cut('Q H', (0.0, 0.5), peaks.%r)" % (opts,))
    call, again, used, _pts = live.remake(fitted, scans, Experiment(spec))
    assert np.allclose(again.cut_data, res.cut('Q H', (0.0, 0.5)), rtol=1e-10, equal_nan=True)
    fits = res.fit_cut('Q H', (0.0, 0.5), opts)
    dist = [[1e-4 for _p in g.peaks] for g in fits]
    it = gidmod.cut_item(scans, 'Q H', '0.0000:0.5000', res.cut('Q H', (0.0, 0.5)), fits=fits, distance=dist)
    assert it['label'] == 'GID cut, Q H 0.0000:0.5000' and it['columns'] == ['Q x', 'I', 'dI']
    assert it['settings'] == dict(direction='Q H', range='0.0000:0.5000', axes='Q')
    assert it['fits'] == [('GID cut', fits)] and it['fit_distance'] == {'GID cut': dist}
    plain = gidmod.cut_item(scans, 'Q V', '1.3:1.4', res.cut('Q V', (1.3, 1.4)))
    assert plain['fits'] == [] and 'fit_distance' not in plain and plain['columns'] == ['Q x', 'I', 'dI']


def test_products_are_kept_once_per_axes_and_read_only(gidmap, monkeypatch):
    spec, scans, res = gidmap
    calls = []
    real = gidmod.products
    monkeypatch.setattr(gidmod, 'products', lambda *a, **k: calls.append(a[4]) or real(*a, **k))
    res.__dict__.pop('_products', None)
    p = res.products('Q')
    res.cut('Q H', (0.0, 0.5))
    res.fit_cut('Q H', (0.0, 0.5))
    res.cut('Q V', (1.3, 1.4))
    assert calls == ['Q']
    res.products('Angles')
    assert calls == ['Q', 'Angles']
    with pytest.raises(ValueError):
        p['data'][0, 0] = 1.0                                    # read-only: copy first
    assert res.data.flags.writeable                              # the map's own arrays are not made read-only
    res.err = res.err.copy()                                     # another array: made again
    res.products('Q')
    assert calls == ['Q', 'Angles', 'Q']


def test_a_cut_outside_the_map_says_so(gidmap):
    _spec, _scans, res = gidmap
    with pytest.raises(ValueError, match='outside the map'):
        res.cut('Q H', (5.0, 6.0))
    with pytest.raises(ValueError, match='outside the map'):
        res.cut('Q V', (-3.0, -2.0))


def test_the_map_knows_its_frames_shape(gidmap):
    assert gidmap[2].frame_shape == SHAPE


def test_a_stop_ends_the_map(gidmap, monkeypatch):
    spec, scans, res = gidmap
    exp = Experiment(spec)
    p = progress.Progress('test', track=False)
    p.cancel()
    with pytest.raises(progress.Cancelled):
        exp.gid(scans, progress=p)                               # before the patch
    p2 = progress.Progress('test', track=False)
    real = gidmod.pinhole_patch
    inside = []

    def cancelled_meanwhile(frames, params, log=None, progress=None, workers=None):
        p2.cancel()
        try:
            return real(frames, params, log=log, progress=progress, workers=workers)
        except Exception as e:
            inside.append(type(e).__name__)
            raise
    monkeypatch.setattr(gidmod, 'pinhole_patch', cancelled_meanwhile)
    with pytest.raises(progress.Cancelled):
        exp.gid(scans, progress=p2)                              # as the first level is mapped
    assert inside == ['Cancelled']                               # raised inside the patch, not by the check after it


def test_a_progress_changes_no_number(gidmap):
    spec, scans, res = gidmap
    p = progress.Progress('test', track=False)
    again = Experiment(spec).gid(scans, progress=p)
    for k in ('x', 'y', 'data', 'err'):
        assert np.array_equal(getattr(again, k), getattr(res, k), equal_nan=True)


def test_det_th_is_read_as_the_burn_test_reads_it(tmp_path):
    from lss_core import burn
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    exp = Experiment(spec)
    dth = burn.scan_dth_deg(exp.scans[1], 0)
    assert burn.is_gid(dth) and exp.burn(1).kind == 'gid'
    ref = Experiment(synth.make_burn_dataset(tmp_path / 'rb'))
    assert not burn.is_gid(burn.scan_dth_deg(ref.scans[1], 0))


def test_the_synthetic_gid_burn_routes_to_gid_dynamics(tmp_path):
    from expgui.window import session_from_spec
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    assert [k for _l, _s, k in session_from_spec(spec)] == ['burn-gid']        # it routed 'burn-ref' before


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_nx_routes_as_before(tmp_path):
    from expgui.window import session_from_spec
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)
    kinds = {tuple(s): k for _l, s, k in session_from_spec(spec)}
    assert kinds[(11, 12)] == 'gid' and kinds[(14,)] == 'burn-gid' and kinds[(15,)] == 'burn-gid'
    assert kinds[(6, 7, 8, 9)] == 'reflectivity'


def test_the_burn_recipe_leaves_out_the_defaults():
    from lss_core import burn, trends
    kw = dict(estimator='separated', time='clock', threshold=0.05, models=list(trends.MODELS), points=[0, 1, 2],
              slit=(21, 11), bg_offset=0.5, direction='H')
    assert burn.script(1, kw, every_point=[0, 1, 2]) == (
        "burn = exp.burn(1, estimator='separated')\nprint(burn.summary())")
    assert burn.script(2, dict(kw, points=[0, 2], threshold=0.1), every_point=[0, 1, 2], extra="errors='poisson'",
                       choices={'intensity': 'linear'}) == (
        "burn = exp.burn(2, estimator='separated', threshold=0.1, points=[0, 2], choose={'intensity': 'linear'}, "
        "errors='poisson')\nprint(burn.summary())")
    assert burn.script(3, dict(fit=peaks.FitOptions())).startswith('from lss_core.fitcore.peaks import FitOptions\n')


def test_a_run_is_saved_with_a_recipe_live_remakes(tmp_path):
    from lss_core import dynamics
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    exp = Experiment(spec)
    fit = peaks.FitOptions(shape='gaussian')
    run = exp.dynamics([1], fit=fit, dose='photons')
    want = dynamics.run(exp, [1], fit=fit, dose='photons')
    assert len(run.tracks) == len(want.tracks) >= 1
    rec = dynamics.recipe([1], fit=fit, dose='photons')
    assert rec == 'from lss_core.fitcore.peaks import FitOptions\nrun = exp.dynamics([1], fit=%r, dose=%r)' % (
        fit, 'photons')
    call, res, used, _pts = live.remake(rec, [1], Experiment(spec))
    kind, items = live.item_for(call, res, used)
    assert kind == 'other' and call.method == 'dynamics'
    mine = dynamics.workbook_items(want, 'gaussian')
    assert [it['label'] for it in items] == [it['label'] for it in mine]
    for a, b in zip(items, mine):
        assert a['columns'] == b['columns'] and a['settings'] == b['settings']
        assert np.allclose(a['data'], b['data'], rtol=1e-10, equal_nan=True)
    assert dynamics.recipe([1]) == 'run = exp.dynamics([1])'
