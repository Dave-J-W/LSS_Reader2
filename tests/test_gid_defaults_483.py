"""#483: the GID defaults response 'beam' and the set's calibrated S4-detector distance (the owner, 2026-12-06).

Against a known truth (tests/synthetic/gid_pinhole.py: frames drawn at the true 271 mm, Poisson counts): a header
5 mm off is calibrated away; with a narrow beam's light on the footprint (`gp.NX_BEAM`, NX 11's beam as response
'physical' fits it) the single frames as they are calibrate about 3 mm short, and with the light divided out
(`gid.calibrate_level`, what the reader does) they find 271. The numbers each tolerance rests on are in
docs/studies/gid_defaults_483 (C125); the tolerances here are about 3 σ of the calibration's own error, measured
on these sets (2026-12-06).
"""
import dataclasses

import numpy as np
import pytest

from lss_core import gid as gm, pinhole as ph
from lss_core.experiment import Experiment
from lss_core.gid import GIDParams
from synthetic import gid_pinhole as gp

TRUE_DP = 271.0


def _level(tmp_path, header, beam, seed=1):
    spec, truth = gp.make_set(str(tmp_path), levels=1, points=41, seed=seed, header_dp=header, beam=beam)
    e = Experiment(spec)
    frames, _ = e.gid_frames(truth.scan_numbers())
    return e, truth, frames, gm.pinhole_frames(frames, GIDParams.for_detector((487, 195)))[0]


def test_the_defaults_are_the_beam_and_the_calibrated_distance():
    p = GIDParams()
    assert (p.response, p.distance) == ('beam', 'calibrate')
    assert gm.BEFORE_483 == {'response': 'fit', 'distance': 'header'}
    assert gm.DISTANCES == ('calibrate', 'header')
    assert dataclasses.replace(p, **gm.BEFORE_483).changed() == ['response', 'distance']


@pytest.fixture(scope='module')
def short_header(tmp_path_factory):
    """Uniform light, the header 5 mm short (266 mm for the true 271)."""
    return _level(tmp_path_factory.mktemp('short'), 266.0, None)


def test_a_wrong_header_is_calibrated_away(short_header):
    e, truth, frames, level = short_header
    d, info = gm.patch_distance(frames, GIDParams.for_detector((487, 195)))
    assert info['source'] == 'calibrated' and info['level'] == 'low Qz' and info['light'] is True
    assert info['header_mm'] == 266.0 and d == info['distance_mm']
    assert abs(d - TRUE_DP) < max(3 * info['error_mm'], 0.5) and info['error_mm'] < 1.0      # measured 270.9 ± 0.3
    # the header value when asked, and a distance typed wins over both
    d0, i0 = gm.patch_distance(frames, GIDParams.for_detector((487, 195), distance='header'))
    assert d0 == 0.0 and i0['source'] == 'header' and i0['header_mm'] == 266.0
    d1, i1 = gm.patch_distance(frames, GIDParams.for_detector((487, 195), pinhole_distance_mm=268.5))
    assert d1 == 268.5 and i1['source'] == 'set'


def test_the_calibration_is_kept_for_the_next_patch(short_header):
    e, truth, frames, level = short_header
    gpar = GIDParams.for_detector((487, 195))
    a = gm.patch_distance(frames, gpar)[1]
    key = gm._distance_key(frames, gpar)
    assert key in gm._DISTANCE_CACHE
    b = gm.patch_distance(frames, dataclasses.replace(gpar, response='fit'))[1]   # the response is not in the key
    assert a == b and a is not b
    assert gm._distance_key(frames, dataclasses.replace(gpar, row_min=20)) != key   # the light's rows are
    # #439: the same numbers as NumPy scalars (as the window's frames carry them) are the same set
    np_frames = [dataclasses.replace(f, monitor=np.float64(f.monitor), qz=np.float64(f.qz),
                                     centre=tuple(np.array(c)[()] for c in f.centre)) for f in frames]
    assert gm._distance_key(np_frames, gpar) == key


@pytest.mark.slow       # 43 s on CI (#439); the default's quick guard is test_a_wrong_header_is_calibrated_away
def test_the_patch_says_which_distance_it_used(short_header):
    e, truth, frames, level = short_header
    res = e.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195)))
    d = res.info['join']['distance']
    assert d['source'] == 'calibrated' and abs(d['distance_mm'] - TRUE_DP) < 1.0
    old = e.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), **gm.BEFORE_483))
    assert old.info['join']['distance']['source'] == 'header'


@pytest.fixture(scope='module')
def nx_beam(tmp_path_factory):
    """NX 11's beam profile on the footprint, the header right (271 mm)."""
    return _level(tmp_path_factory.mktemp('beam'), 271.0, gp.NX_BEAM)


@pytest.mark.slow       # 58 s on CI (#439); the default's quick guard is test_a_wrong_header_is_calibrated_away
def test_the_beams_light_is_divided_out_of_the_calibration(nx_beam):
    """The light differs across the few columns a single frame's peak spans, and Det_Th moves those columns along
    the beam axis: the frames as they are calibrate about 3 mm short (measured 267.9 ± 0.2 mm), confidently; with
    the light the level's response 'beam' finds divided out, 271 (measured 271.0 ± 0.3 mm)."""
    e, truth, frames, level = nx_beam
    raw = ph.calibrate_distance(level)
    assert raw.reliable and not raw.light
    assert TRUE_DP - raw.distance_mm > 2.0 and raw.error_mm < 0.5                 # the bias the light makes
    c = gm.calibrate_level(level, GIDParams.for_detector((487, 195)))
    assert c.reliable and c.light
    assert abs(c.distance_mm - TRUE_DP) < max(3 * c.error_mm, 0.5) and c.error_mm < 1.0
    light = ph.level_light(level, 15, 486)
    assert light.shape == (len(level), 195) and np.nanmean(light) == pytest.approx(1.0, abs=0.3)
    # the light found is the light drawn (the generator's own mapping, gp.beam_axis_points), up to its scale:
    # where the beam gives at least a third of its peak, light / drawn varies by 10 % at most from its median
    drawn = np.array([gp.beam_light(f, gp.NX_BEAM) for f in level])
    ok = np.isfinite(light) & (drawn > drawn.max() / 3)
    ratio = light[ok] / drawn[ok]
    assert ok.sum() > 500 and np.max(np.abs(ratio / np.median(ratio) - 1)) < 0.10
    # a scale the same on every frame (an absorber, per photon) moves nothing
    scaled = [dataclasses.replace(f, scale=2.5) for f in level]
    assert gm.calibrate_level(scaled, GIDParams.for_detector((487, 195))).distance_mm == pytest.approx(
        c.distance_mm, abs=1e-6)


@pytest.mark.slow       # 28 s on CI (#439); the default's quick guard is test_a_wrong_header_is_calibrated_away
def test_without_a_beam_profile_the_frames_are_calibrated_as_they_are(nx_beam, monkeypatch):
    e, truth, frames, level = nx_beam

    def no_profile(*a, **k):
        raise ValueError('no beam profile on the level')
    monkeypatch.setattr(ph, 'level_light', no_profile)
    c = gm.calibrate_level(level)
    assert not c.light and c.distance_mm == pytest.approx(ph.calibrate_distance(level).distance_mm, abs=1e-9)


@pytest.mark.slow       # 35 s on CI (#439); the default's quick guard is test_a_wrong_header_is_calibrated_away
def test_a_beam_profile_is_what_the_response_beam_follows(tmp_path):
    """The generator's beam (`gp.beam_light`): expected counts, two levels, the header right. The response 'beam'
    gives the truth binned as the reader bins it, up to one scale, within a few per cent; one factor per column
    ('fit') cannot follow light that moves across the columns with Det_Th (measured on 41 frames: 5-95 % of
    map / truth 0.972-1.025 with 'beam', 0.904-1.326 with 'fit').

    #489: the join between the levels is the true 1.25 with 'beam', since the second level's R(x) is matched to
    the first level's over the stretch of the beam axis both levels light (`pinhole.common_beam_stretch`). With
    each normalised over its own stretch, the join was 2.42 % low: over level 2's stretch the beam's mean light
    is higher. 'fit' still reads 3.99 % low; it is not the default. #500: one light for the set (the default since
    2026-12-07, ``beam_levels`` 'shared') reads the same join here (measured +0.01 % 'each', +0.04 % 'shared'); #489's
    matching is what 'each' does."""
    spec, truth = gp.make_set(str(tmp_path), levels=2, points=41, seed=None, level_scales=[1, 0.8], beam=gp.NX_BEAM)
    assert truth.beam == gp.NX_BEAM and truth.constants['beam_norm'] > 0
    e = Experiment(spec)
    spread, join = {}, {}
    for resp, levels in (('beam', 'each'), ('beam', 'shared'), ('fit', 'each')):
        r = e.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), response=resp, distance='header',
                                                                      beam_levels=levels))
        resp = resp if levels == 'each' else 'shared'
        ref = truth.binned_map(r.x, r.y)
        ok = np.isfinite(r.data) & np.isfinite(ref) & (ref > 0)
        rel = r.data[ok] / ref[ok]
        rel = rel / np.median(rel)
        spread[resp] = np.percentile(rel, [5, 95])
        join[resp] = r.info['join']['factors']['middle Qz'][0] / 1.25 - 1
        stretch = r.info['join']['beam_norm']
        assert (stretch is not None) == (resp == 'beam')
        assert r.info['join']['beam_levels'] == {'beam': 'each', 'shared': 'shared', 'fit': None}[resp]
    assert spread['beam'][0] > 0.95 and spread['beam'][1] < 1.05
    assert spread['shared'][0] > 0.95 and spread['shared'][1] < 1.05 and abs(join['shared']) < 0.003
    assert spread['fit'][1] - spread['fit'][0] > 3 * (spread['beam'][1] - spread['beam'][0])
    assert abs(join['beam']) < 0.003 and join['fit'] < -0.02                   # measured +0.01 % and −3.99 %


def test_the_levels_share_one_scale_of_the_light(tmp_path):
    """#489: the stretch of the beam axis every level lights; over it each later level's R(x) is matched to the
    first level's, whose map stays as it is on its own; only the later levels' scale moves. Since #500 this is
    ``beam_levels`` 'each'; the default fits one light on all levels (tests/test_gid_shared_light_500.py)."""
    spec, truth = gp.make_set(str(tmp_path), levels=2, points=41, seed=None, beam=gp.NX_BEAM)
    e = Experiment(spec)
    frames, _ = e.gid_frames(truth.scan_numbers())
    gpar = GIDParams.for_detector((487, 195), distance='header', beam_levels='each')
    byqz = gm.pinhole_frames(frames, gpar)
    stretches = [ph.lit_stretch(lv) for lv in byqz]
    lo, hi = ph.common_beam_stretch(byqz)
    m = ph.BEAM_NORM_MARGIN_MM                                          # the ends, lit by few columns, left out
    assert lo == max(s[0] for s in stretches) + m and hi == min(s[1] for s in stretches) - m
    assert hi - lo > ph.BEAM_NORM_MIN_MM
    assert ph.common_beam_stretch(byqz[:1]) is None                     # one level keeps its own scale
    edges = ph.shared_edges([f for lv in byqz for f in lv])
    first = ph.level_map(byqz[0], 15, 486, response='beam', edges=edges)
    mean0 = ph.shared_light(first[4]['beam'], (lo, hi))
    later = ph.level_map(byqz[1], 15, 486, response='beam', edges=edges, beam_norm=(lo, hi, mean0))
    own = ph.level_map(byqz[1], 15, 486, response='beam', edges=edges)    # its own stretch, as before #489
    r, r_own = (np.asarray(m[4]['beam']['response']) for m in (later, own))
    assert ph.shared_light(later[4]['beam'], (lo, hi)) == pytest.approx(mean0, rel=1e-12)
    assert np.mean(r_own[r_own > 0]) == pytest.approx(1.0, abs=1e-9) and own[4]['beam']['norm'] is None
    k = mean0 / ph.shared_light(own[4]['beam'], (lo, hi))               # R(x) times k, the map divided by k
    assert np.allclose(r, r_own * k) and abs(k - 1) > 0.01             # the narrow beam: a few per cent
    ok = np.isfinite(later[2]) & np.isfinite(own[2]) & (own[2] > 0)
    assert np.median(later[2][ok] / own[2][ok]) == pytest.approx(1 / k, rel=1e-6)
    # the patch: the first level's map as on its own, the second matched to it
    p = gm.pinhole_patch(frames, gpar)
    info = p[3]['beam_norm']
    assert info['stretch_mm'] == (lo, hi) and info['first_level_mean'] == pytest.approx(mean0, rel=1e-12)
    assert p[2][0]['beam']['norm'] is None and p[2][1]['beam']['norm'] == pytest.approx((lo, hi, mean0))


def test_a_recipe_written_before_483_remakes_with_the_old_defaults(short_header):
    """A recipe saved before 2026-12-06 named neither setting: it remakes with 'fit' and the header distance
    (gid.BEFORE_483), with no params as with GIDParams(...) naming other settings only; one that names them
    keeps them."""
    from lss_core import live
    e, truth, frames, level = short_header
    scans = truth.scan_numbers()
    call, res, _, _ = live.remake('gid = exp.gid(%r)' % (scans,), scans, e)
    assert (res.params.response, res.params.distance) == ('fit', 'header')
    assert res.info['join']['distance']['source'] == 'header'
    old = live.parse('gid = exp.gid(%r, params=GIDParams(row_min=20))' % (scans,))
    assert (old.kwargs['params'].response, old.kwargs['params'].distance, old.kwargs['params'].row_min) == (
        'fit', 'header', 20)
    new = live.parse("gid = exp.gid(%r, params=GIDParams(response='beam', distance='calibrate'))" % (scans,))
    assert (new.kwargs['params'].response, new.kwargs['params'].distance) == ('beam', 'calibrate')


@pytest.mark.slow       # 39 s on CI (#439); the default's quick guard is test_a_wrong_header_is_calibrated_away
def test_fit_calibrates_as_the_patch_does(short_header):
    """The worksheet's Fit (gid.calibrate_frames) gives the distance the default patch calibrates, with a
    background frame selected too: both leave it out (#467)."""
    e, truth, frames, level = short_header
    gpar = GIDParams.for_detector((487, 195))
    fit = gm.calibrate_frames(frames, dataclasses.replace(gpar, distance='header', pinhole_distance_mm=280.0))
    patch = gm.patch_distance(frames, gpar)[1]
    assert fit['source'] == 'calibrated' and fit['distance_mm'] == patch['distance_mm']
    assert fit['calibration'].distance_mm == fit['distance_mm'] and fit['calibration'].reliable
    bg = np.full(frames[0].data.shape, 0.5)
    with_bg = [dataclasses.replace(f, background=bg, background_var=bg * 0.01, background_scale=1.0) for f in frames]
    assert gm.calibrate_frames(with_bg, gpar)['distance_mm'] == fit['distance_mm']
    res = e.gid(truth.scan_numbers(), params=gpar)
    assert 'calibration' not in res.info['join']['distance']          # the map's info holds plain values only


@pytest.mark.slow
def test_the_calibrations_error_covers_its_scatter_with_a_wrong_header_and_a_narrow_beam(tmp_path):
    """#490: the stated error of the calibrated distance against its scatter over 12 synthetic sets, the header
    5 mm short under the NX beam (the study's seeds and sets, docs/studies/gid_defaults_483). This is a guard
    against gross errors, such as a stated error 2× too small or a bias. The measurement is the study's 30 sets
    per condition (`conditions.csv`, `distance_pull_sd`): 1.01 here, where its first 10 sets read 1.49 and opened
    #490. Over these 12 sets (measured 2026-12-07): pull SD 1.37, mean error +0.06 mm, stated errors 0.23 to
    0.44 mm. An SD from 12 sets has a standard error of about 0.2, so the bounds are wide."""
    gpar = GIDParams.for_detector((487, 195))
    d, s = [], []
    for seed in range(101, 113):
        spec, truth = gp.make_set(str(tmp_path / str(seed)), levels=2, points=41, seed=seed, level_scales=[1.0, 0.8],
                                  header_dp=266.0, beam=gp.NX_BEAM)
        frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
        c = gm.calibrate_level(gm.pinhole_frames(frames, gpar)[0], gpar)
        assert c.reliable and c.light
        d.append(c.distance_mm - TRUE_DP)
        s.append(c.error_mm)
    d, s = np.array(d), np.array(s)
    pulls = d / s
    assert 0.5 < np.std(pulls, ddof=1) < 1.8
    assert abs(d.mean()) < 3 * np.std(d, ddof=1) / np.sqrt(len(d))           # no bias beyond its scatter
    assert 0.15 < np.median(s) < 0.6


@pytest.mark.gui
def test_a_workbook_saved_before_483_restores_the_old_gid_settings(window, recorder):
    assert window.applySetting('gid', 'gid.columns', 21, {'gid': {'columns': 21}})
    assert (window.gidParams.response, window.gidParams.distance, window.gidParams.columns) == ('fit', 'header', 21)
    saved = {'gid': {'columns': 21, 'response': 'beam', 'distance': 'calibrate'}}
    assert window.applySetting('gid', 'gid.columns', 21, saved)
    assert (window.gidParams.response, window.gidParams.distance) == ('beam', 'calibrate')
    assert recorder.exceptions == []
