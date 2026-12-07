"""#500: one light R(x) for every Qz level of a set (the response 'beam', ``GIDParams.beam_levels`` 'shared').

NX's public scan 12 stopped after 4 of its 41 frames (Det_Th 14.0-14.3°). Fitted on its own, such a level's R(x)
takes up the scattering it sees, since 4 frames barely move the columns along the beam axis: on synthetic sets of
NX's layout (`gp.NX_STOPPED`) the join read +8 to +32 % high on average. All levels see the same beam on the same
footprint, so the patch now fits one light on all of them at once (`pinhole.shared_beam`). The accepted stretch of
the beam axis a column sees through S4 (0.4-0.6 mm rms) blurs a 33-36 mm beam by 0.05 % at most, so it is not what
made NX's two lights differ (docs/studies/gid_defaults_483/summary.md, #500).
"""
import dataclasses

import numpy as np
import pytest

from lss_core import gid as gm, live, pinhole as ph
from lss_core.experiment import Experiment
from lss_core.gid import GIDParams
from synthetic import gid_pinhole as gp


@pytest.fixture(scope='module')
def nx_layout(tmp_path_factory):
    """Expected counts (no noise), NX's layout: level 2 stopped after 4 frames, NX's beam, the true distance."""
    root = tmp_path_factory.mktemp('gid500')
    spec, truth = gp.make_set(str(root), levels=2, points=41, seed=None, level_scales=[1.0, 0.8], beam=gp.NX_BEAM,
                              stopped=gp.NX_STOPPED)
    return Experiment(spec), truth


def _patch(e, truth, **kw):
    return e.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), pinhole_distance_mm=gp.DP, **kw))


def test_a_short_level_joins_right_with_one_light_for_the_set(nx_layout):
    """Measured 2026-12-07: the join −0.82 % with one light, +33.9 % with each level's own (its stated error
    1.2-1.3 %)."""
    e, truth = nx_layout
    shared, each = _patch(e, truth), _patch(e, truth, beam_levels='each')
    fs, es = shared.info['join']['factors']['middle Qz']
    fe, _ = each.info['join']['factors']['middle Qz']
    assert abs(fs / 1.25 - 1) < 0.015 and abs(fs - 1.25) < 1.5 * es
    assert fe / 1.25 - 1 > 0.2                                   # what a level of 4 frames does to its own light
    assert shared.info['join']['beam_levels'] == 'shared' and each.info['join']['beam_levels'] == 'each'
    beams = [lv['beam'] for lv in shared.info['levels']]
    assert all(b['shared'] for b in beams) and not any(lv['beam']['shared'] for lv in each.info['levels'])
    np.testing.assert_array_equal(beams[0]['response'], beams[1]['response'])      # one light


def test_the_light_given_is_the_light_used():
    """A level given the light its own fit finds makes the same map as the fit (``beam_light``, ``light_at``)."""
    import tempfile
    import shutil
    root = tempfile.mkdtemp(prefix='gid500b_')
    try:
        spec, truth = gp.make_set(root, levels=1, points=21, seed=3, beam=gp.NX_BEAM)
        frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
        level = gm.pinhole_frames(frames, GIDParams.for_detector((487, 195)))[0]
        own = ph.level_map(level, 15, 486, response='beam')
        b = own[4]['beam']
        given = ph.level_map(level, 15, 486, response='beam', beam_light=(b['x_mm'], b['response']))
        np.testing.assert_allclose(given[2], own[2], rtol=1e-12, equal_nan=True)
        np.testing.assert_allclose(given[3], own[3], rtol=1e-12, equal_nan=True)
        assert given[4]['beam']['shared'] and not own[4]['beam']['shared']
        assert ph.shared_beam([level], 15, 486, None) is None                      # one level: its own light
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_one_light_fitted_on_all_levels_is_their_common_light(nx_layout):
    """The joint fit's R(x) follows the generator's beam (each level its own S(2θ)): within a few per cent where
    both levels light the beam axis, and it is one profile for both."""
    e, truth = nx_layout
    frames, _ = e.gid_frames(truth.scan_numbers())
    gpar = GIDParams.for_detector((487, 195), pinhole_distance_mm=gp.DP)
    byqz = gm.pinhole_frames(frames, gpar)
    x, r = ph.shared_beam(byqz, gpar.row_min, gpar.row_max, ph.shared_edges([f for lv in byqz for f in lv]))
    c, fw = gp.NX_BEAM
    want = np.exp(-4 * np.log(2) * ((x - c) / fw) ** 2)
    lo, hi = ph.common_beam_stretch(byqz)
    sel = (r > 0) & (x >= lo) & (x <= hi)
    rel = r[sel] / want[sel]
    rel = rel / np.median(rel)
    assert np.percentile(np.abs(rel - 1), 95) < 0.05


def test_recipes_and_workbooks_from_before_keep_each_levels_light():
    """A recipe or a saved setting that does not name beam_levels was made with each level's own light."""
    assert gm.BEFORE_500 == {'beam_levels': 'each'} and GIDParams().beam_levels == 'shared'
    got = live._value(__import__('ast').parse("GIDParams(response='beam', distance='calibrate')").body[0].value)
    assert got.beam_levels == 'each'
    got = live._value(__import__('ast').parse("GIDParams(beam_levels='shared')").body[0].value)
    assert got.beam_levels == 'shared'
    assert dataclasses.replace(GIDParams(), **gm.BEFORE_500).changed() == ['beam_levels']
    with pytest.raises(gm.GIDError):
        gm.pinhole_patch([], dataclasses.replace(GIDParams(), beam_levels='both'))


def test_a_light_that_cannot_be_fitted_says_so_as_a_gid_error(nx_layout, monkeypatch):
    """A failure of the one light reads as the patch's own error, as a level's does, not as a bare ValueError."""
    e, truth = nx_layout

    def fails(*a, **k):
        raise ValueError('no column sees x = 1 mm')
    monkeypatch.setattr(ph, 'shared_beam', fails)
    with pytest.raises(gm.GIDError, match='One light for the set'):
        _patch(e, truth)
    assert _patch(e, truth, beam_levels='each').info['join']['beam_levels'] == 'each'
