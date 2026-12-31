"""#466: a background frame subtracted in the window, and the GID patch.

The window subtracts fac × B (its background frame, normalised) from each normalised frame. Until #466 the GID
patch took that difference as the frame's counts: on NX 11 + 12 a background at factor 0 changed the pinhole map by
×4.5e-5 and its error by ×0.0067 (main man's measurement). Now the patch gets the raw counts N and the background
in them, kB (k: the frame's raw counts per unit of B, the factor included), and bins N − kB with the variance
N + k²σ_B² (``pinhole.frame_counts``; the slit patch ``gid.net_frame``).

Synthetic frames are tests/synthetic/gid_pinhole's (expected counts, a flat truth: the reader's forward model to
1e-6) and tests/synthetic/gid_levels' (the legacy patch); NX school scans 11 + 12 are public."""
import dataclasses
import math
import os

import numpy as np
import pytest

from lss_core import gid as gidmod
from lss_core import normalise, pinhole
from lss_core.absorbers import Foils
from lss_core.experiment import Experiment
from lss_core.gid import GIDParams
from synthetic import gid_levels
from synthetic import gid_pinhole as gp
from lss_core.prereduce import PreReduction

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school',
                  '2026sep', '20260923')
NOFIT = dict(response='none')


@pytest.fixture(scope='module')
def flat(tmp_path_factory):
    """One level, one scan, a flat truth: expected counts per pixel (float), 0.3 in the band (median)."""
    root = str(tmp_path_factory.mktemp('gid466'))
    truth = gp.RodTruth(rods=(), diffuse=1e-5, tilt_per_deg=0.0, beta_decay_deg=1e9)
    spec, t = gp.make_set(root, levels=1, points=11, dth=(15.0, 17.0), seed=None, truth=truth)
    frames, _ = Experiment(spec).gid_frames(t.scan_numbers())
    return frames


def _map(frames, **kw):
    patch = gidmod.pinhole_patch(frames, GIDParams.for_detector((487, 195), **dict(NOFIT, **kw)))[0]
    return gidmod.map_arrays(patch)[2:]


def _with(f, data, B=None, VB=None, k=0.0):
    return dataclasses.replace(f, data=data, error=np.sqrt(np.clip(data, 0, None)), background=B,
                               background_var=VB, background_scale=k)


# --- the inverse of the window's normalisation ---

@pytest.mark.parametrize('model', ['budget', 'legacy'])
@pytest.mark.parametrize('absfac, absnum, gain', [(1.0, 0, 1.0), (2.7, 2, 0.93), (Foils(), 3, 1.1)])
def test_unnormalise_frame_gives_back_the_frame_read(model, absfac, absnum, gain):
    rng = np.random.default_rng(466)
    counts = rng.poisson(30.0, (40, 30)).astype(float)
    counts[3, 4] = -1.0                                            # a masked pixel stays negative
    errors = 1.12 * np.sqrt(np.clip(counts, 0, None))
    value, error = normalise.normalise_frame(counts, errors, 2.3e5, absfac, absnum, model, gain)
    c, e = normalise.unnormalise_frame(value, error, 2.3e5, absfac, absnum, model, gain)
    assert np.allclose(c, counts, rtol=1e-13, atol=0) and c[3, 4] < 0
    assert np.allclose(e, errors, rtol=1e-9, atol=1e-9)
    assert normalise.counts_per_unit(2.3e5, absfac, absnum, gain) * value[0, 0] == pytest.approx(counts[0, 0])


# --- the pinhole map ---

def test_a_zero_background_changes_nothing(flat):
    """B = 0 with any factor: the map and its errors bit for bit as without a background."""
    rng = np.random.default_rng(1)
    noisy = [_with(f, rng.poisson(np.asarray(f.data, float)).astype(float)) for f in flat]
    zero = np.zeros_like(np.asarray(flat[0].data, float))
    D0, E0 = _map(noisy)
    D1, E1 = _map([_with(f, f.data, zero, zero, 3.0e6) for f in noisy])
    assert np.array_equal(D0, D1, equal_nan=True) and np.array_equal(E0, E1, equal_nan=True)


def test_an_exact_background_is_taken_out_exactly(flat):
    """Expected counts S + kB with B given: the map of S, to rounding."""
    B = np.full(np.shape(flat[0].data), 2e-5)                # per monitor count: 20 counts a pixel, 70 × the signal
    D0, E0 = _map(flat)
    D1, E1 = _map([_with(f, np.asarray(f.data, float) + f.monitor * B, B, np.zeros_like(B), f.monitor) for f in flat])
    ok = np.isfinite(D0)
    assert ok.sum() > 5000 and np.array_equal(ok, np.isfinite(D1))
    assert np.max(np.abs(D1[ok] / D0[ok] - 1)) < 1e-9
    assert np.all(E1[ok] > E0[ok])                                 # N = S + kB counts more: more noise


@pytest.mark.parametrize('draws', [2, pytest.param(20, marks=pytest.mark.slow)])     # 20: 63 s on CI (#439)
def test_the_maps_errors_cover_its_scatter_with_a_measured_background(flat, draws):
    """Poisson frames on a background of 20 counts a pixel (70 × the signal), the background frame measured once
    at the same monitor (its own Poisson noise): (map − truth) / σ has spread 1.0007 and mean 0.003 (measured
    2026-12-05, 54054 cells × 20 draws; 1.012 and 0.003 over the first 2). With σ_B left out the spread is 1.42:
    the background frame's noise is half of the variance. As before #466 (the normalised difference binned as
    counts) the map was ×8.4e-6 of the truth and its error ×2.5e-4 of this one's. Quick (#439): 2 draws."""
    rng = np.random.default_rng(466)
    D0, _ = _map(flat)
    ok = np.isfinite(D0)
    pulls, short = [], []
    for _ in range(draws):
        MB = 1.0e6
        NB = rng.poisson(2e-5 * MB, np.shape(flat[0].data)).astype(float)
        B, VB = NB / MB, NB / MB ** 2
        frames = [_with(f, rng.poisson(np.asarray(f.data, float) + 2e-5 * f.monitor).astype(float), B, VB, f.monitor)
                  for f in flat]
        D, E = _map(frames)
        pulls.append(((D - D0) / E)[ok])
        _, En = _map([dataclasses.replace(f, background_var=np.zeros_like(B)) for f in frames])
        short.append(((D - D0) / En)[ok])
    pulls, short = np.concatenate(pulls), np.concatenate(short)
    assert np.std(pulls) == pytest.approx(1.0, abs=0.03)
    assert abs(np.mean(pulls)) < 0.03                              # no bias: n is not clipped at 0
    assert np.std(short) > 1.15


@pytest.mark.slow       # 74 s on CI (#439): four patches of NX 11 + 12; a background is an option, not a default
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_which_bins_a_level_keeps_does_not_depend_on_the_last_bits_of_the_background():
    """#467: NX 11 + 12 with frame 0 of scan 11 as the background at factor 1 (a frame with its own peaks, so much
    of N - kB is below zero). The response was fitted to N - kB: a column's came out at -16, another's 1e9 times
    the rest, and a change of the background's scale by 1e-12 changed the 2theta bins level 0 kept from 140 to 115
    or 100 (the map 65, 62 or 56 beta bins wide); Linux refused the same inputs. Fitted to the counts as measured,
    the response is the one without a background, and so are the bins kept."""
    from lss_core import absorbers
    exp = Experiment(NX)
    af = absorbers.calibrated(10.0)
    errors = {'mode': 'budget', 'kind': 'gaussian', 'sigma': 0.0004, 'counting_scale': 1.12}
    frames, _ = exp.gid_frames([11, 12], None, None, 0, 1, errors)
    B, eB = exp.gid_background({11: [0]}, errors, af, True, False)
    gpar = GIDParams.for_detector(np.shape(frames[0].data))
    k = [normalise.counts_per_unit(f.monitor, af, f.absorber, exp._scan_gain(f.scan, PreReduction())) for f in frames]

    def levels(eps):
        fr = [dataclasses.replace(f, background=B, background_var=eB ** 2, background_scale=kf * (1 + eps))
              for f, kf in zip(frames, k)] if eps is not None else frames
        patch, _, info, _ = gidmod.pinhole_patch(fr, gpar)
        return [(np.asarray(i['keep']), np.asarray(i['response'])) for i in info], np.shape(gidmod.map_arrays(patch)[2])

    none, shape0 = levels(None)
    for eps in (0.0, 1e-12, -1e-12):
        got, shape = levels(eps)
        assert shape == shape0
        for (keep, r), (keep0, r0) in zip(got, none):
            assert np.array_equal(keep, keep0) and np.array_equal(r, r0)


# --- the slit (legacy) patch ---

def test_the_slit_patch_takes_the_background_out_of_the_counts():
    frames, det, _ = gid_levels.make_frames(levels=((0.0, 1.0, 1), (6.0, 1.0, 1)), dth=(14.0, 16.0, 0.2))
    gpar = GIDParams(pinhole=False)
    p0, _ = gidmod.legacy_patch(frames, gpar, det)
    B = np.full(np.shape(frames[0].data), 3e-4)
    zero = np.zeros_like(B)
    pz, _ = gidmod.legacy_patch([_with(f, f.data, zero, zero, 2.0 * f.monitor) for f in frames], gpar, det)
    assert all(np.allclose(a, b, rtol=1e-15, atol=0, equal_nan=True) for a, b in zip(p0, pz))
    pb, _ = gidmod.legacy_patch([_with(f, f.data + 2.0 * f.monitor * B, B, zero, 2.0 * f.monitor) for f in frames],
                                gpar, det)
    for a, b in zip(p0, pb):
        assert np.allclose(b[:, 2], a[:, 2], rtol=1e-9, atol=0)
        assert np.all(b[:, 3] >= a[:, 3])


# --- the window, NX 11 + 12 ---

@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_a_background_at_factor_0_leaves_the_frames_counts_as_they_were(window, qapp, recorder, tmp_path):
    """Quick (#439): at factor 0 the counts and variances the patch receives are those read without a
    background, frame by frame (the maps themselves are the slow test below); at factor 1 the background
    frame's own counts net to 0."""
    w = window
    _, _, bg_frame, before = _nx_with_background(w, qapp, tmp_path, '0', patch=False)
    gpar = w.gidEffectiveParams()
    after = w.gidFrames()
    assert len(after) == len(before) and all(f.background is not None for f in after)
    for a, b in zip(gidmod.pinhole_frames(before, gpar)[0], gidmod.pinhole_frames(after, gpar)[0]):
        n0, v0 = pinhole.frame_counts(a)
        n1, v1 = pinhole.frame_counts(b)
        assert np.allclose(n1, n0, rtol=1e-9, atol=0) and np.allclose(v1, v0, rtol=1e-9, atol=0)
    _factor_1_nets_the_background_frame(w, qapp, gpar, bg_frame)
    assert recorder.exceptions == []


@pytest.mark.slow       # 110 s on CI (#439); the frames' counts are the quick test above
@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_a_background_at_factor_0_leaves_the_windows_map_as_it_was(window, qapp, recorder, tmp_path):
    """Before #466: ×4.5e-5 in the map, ×0.0067 in its error. Now equal to rounding. At factor 1 the
    background frame's own counts net to 0 (the scale k is the frame's). No map is patched at factor 1: this
    background (frame 0, a real frame at Det_Th 14°) taken from every frame leaves net counts the fitted beam
    response cannot use, and on CI's Linux runner the patch then refused ("middle Qz has no 2theta bins in
    common", run 47558847104, 2026-12-05) where it ran here."""
    w = window
    D0, E0, bg_frame, _ = _nx_with_background(w, qapp, tmp_path, '0')
    gpar = w.gidEffectiveParams()
    D1, E1 = _patch(w, gpar)
    ok = np.isfinite(D0)
    assert ok.sum() > 1000 and np.array_equal(ok, np.isfinite(D1))
    assert np.allclose(D1[ok], D0[ok], rtol=1e-9, atol=0) and np.allclose(E1[ok], E0[ok], rtol=1e-9, atol=0)
    _factor_1_nets_the_background_frame(w, qapp, gpar, bg_frame)
    assert recorder.exceptions == []


def _factor_1_nets_the_background_frame(w, qapp, gpar, bg_frame):
    w.ui.bgFacLineEdit.setText('1')
    w.ui.bgFacLineEdit.returnPressed.emit()
    qapp.processEvents()
    # the background is frame 0 itself: at factor 1 its own counts net to 0, their variance N + σ_N²
    frames = w.gidFrames()
    f0 = [f for f, i in zip(frames, w.selectedPilFramesNums) if i == bg_frame][0]
    n, v = pinhole.frame_counts(gidmod.pinhole_frames([f0], gpar)[0][0])
    raw = np.asarray(f0.data, float)
    use = raw >= 0
    assert f0.background_scale > 0 and np.max(np.abs(n[use])) < 1e-9 * raw.max()
    assert np.allclose(v[use], raw[use] + np.asarray(f0.error, float)[use] ** 2, rtol=1e-9)


def _patch(w, gpar):
    patch = gidmod.pinhole_patch(w.gidFrames(), gpar)[0]
    return gidmod.map_arrays(patch)[2:]


def _select(w, qapp, scans):
    import sweep
    sweep._select_scans(w, qapp, [w.scanRow(n) for n in scans])
    w.flushPendingSelection()
    qapp.processEvents()


def _nx_with_background(w, qapp, tmp_path, factor, patch=True):
    """NX 11 + 12 open, their map without a background (D0, E0; None without ``patch``), then the frames read
    again with frame 0 of scan 11 as the window's background at ``factor``. Returns (D0, E0, the background
    frame's index, the frames read without a background)."""
    import sweep
    w.prefs['auto_save'] = False
    w.prefs['gid_background_patch'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    _select(w, qapp, (11, 12))
    gpar = w.gidEffectiveParams()
    assert gpar.pinhole
    before = w.gidFrames()
    D0, E0 = _patch(w, gpar) if patch else (None, None)
    sweep._select_images(w, qapp, [0])
    qapp.processEvents()
    (bg_frame,) = w.selectedPilFramesNums
    w.addBGImagestoList()
    _select(w, qapp, (11, 12))
    w.ui.bgFacLineEdit.setText(factor)
    w.ui.backgroundListWidget.item(0).setSelected(True)
    qapp.processEvents()
    assert set(w.pilBgScale) == set(w.selectedPilFramesNums)
    return D0, E0, bg_frame, before


@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_a_background_maps_recipe_names_its_background(window, qapp, recorder, tmp_path):
    """Quick (#439): with a background on, the map's recipe names the background frames and their factor, and a
    frame added to the Background list is read again as counts first; that the recipe remakes the map is the
    slow test below."""
    w = window
    _, _, bg_frame, _ = _nx_with_background(w, qapp, tmp_path, '0.02', patch=False)
    point = int(w.pilFrameNum[bg_frame])
    recipe = w.recipe(lambda name: w.gidScript(name, 'Q'))
    assert 'background={11: [%d]}' % point in recipe and 'background_factor=0.02' in recipe
    _a_frame_added_while_a_background_is_on(w, qapp)
    assert recorder.exceptions == []


@pytest.mark.slow       # 46 s on CI (#439): three patches; the recipe's text is the quick test above
@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_a_background_map_has_a_recipe_that_remakes_it(window, qapp, recorder, tmp_path):
    """#469: a GID map of background-subtracted frames writes its exp.gid call (the background frames and
    their factor), saves it as its recipe, and the recipe remade (as a live update remakes it,
    lss_core.live.remake) is the window's map to rounding: the window rebuilds the frames' counts from their
    normalised copy (#466), the script reads them. Factor 0.02: a background this small leaves the counts
    positive where the fitted response needs them (#467)."""
    from lss_core import live, workbook
    w = window
    D0, _, bg_frame, _ = _nx_with_background(w, qapp, tmp_path, '0.02')
    gpar = w.gidEffectiveParams()
    D, E = _patch(w, gpar)
    assert not np.allclose(D, D0, equal_nan=True)                    # the background is taken out
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert np.allclose(w.pilGIDData, D, rtol=1e-12, atol=0, equal_nan=True)
    # the Script pane shows the call
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Q'))
    qapp.processEvents()
    recorder.save_name = str(tmp_path / 'gui')
    w.saveGIDData()
    point = int(w.pilFrameNum[bg_frame])
    text = w.scriptView.toPlainText()
    assert 'background={11: [%d]}, background_factor=0.02' % point in text
    assert 'monitor_gain=' in text or 'per_photon=True' in text
    assert 'errors=' in text and 'scripts cannot' not in text
    # the saved version carries it as its recipe, and says how the background was taken out
    w.saveGIDToWorkbook()
    wb = workbook.Workbook(w.workbookPath())
    row = wb.results(kind='gid map')[-1]
    assert 'background={11: [%d]}' % point in row['recipe']
    # remade from its recipe: the window's map
    exp = Experiment(NX)
    _, res, used, _ = live.remake(row['recipe'], [11, 12], exp)
    assert used == [11, 12]
    assert np.allclose(res.data, D, rtol=1e-9, atol=0, equal_nan=True)
    assert np.allclose(res.err, E, rtol=1e-9, atol=0, equal_nan=True)
    # a map of scan 11 alone, remade when scan 12 joins its series: the window's map of 11 + 12
    _select(w, qapp, (11,))
    one = w.recipe(lambda name: w.gidScript(name, 'Q'))
    assert 'background={11: [%d]}' % point in one
    _, res2, _, _ = live.remake(one, [11, 12], exp)
    assert np.allclose(res2.data, D, rtol=1e-9, atol=0, equal_nan=True)
    _a_frame_added_while_a_background_is_on(w, qapp)
    assert recorder.exceptions == []


def _a_frame_added_while_a_background_is_on(w, qapp):
    """A frame added to the Background list while a background is on: clearing the list drops its selection, so
    the window reads the frame again as counts before it keeps it; the recipe names it, and its background
    (Experiment.gid_background) is the window's to rounding. Frames from another SPEC file cannot be named."""
    from lss_core import live
    import sweep
    exp = Experiment(NX)
    sweep._select_images(w, qapp, [1])
    qapp.processEvents()
    assert w.pilBgScale                                               # read with the background on
    p1 = int(w.pilFrameNum[w.selectedPilFramesNums[0]])
    w.addBGImagestoList()
    assert w.pilBgScale == {} and w.bgPoints == {0: (11, p1)}         # read again as counts, then kept
    _select(w, qapp, (11, 12))
    w.ui.backgroundListWidget.item(0).setSelected(True)
    qapp.processEvents()
    call = live.parse(w.recipe(lambda name: w.gidScript(name, 'Q')))
    assert call.kwargs['background'] == {11: [p1]}
    kw = {k: call.kwargs[k] for k in ('errors', 'absfac', 'monitor_gain', 'per_photon') if k in call.kwargs}
    B, eB = exp.gid_background(call.kwargs['background'], **kw)
    assert np.allclose(B, w.bgData, rtol=1e-12, atol=0, equal_nan=True)
    assert np.allclose(eB, w.bgError, rtol=1e-12, atol=0, equal_nan=True)
    # background frames added from another SPEC file cannot be named: no script line, no recipe
    w.bgSpec = 'another SPEC file'
    assert w.gidScript('x', 'Q').startswith('#') and w.recipe(lambda name: w.gidScript(name, 'Q')) == ''


def test_frame_counts_masks_and_does_not_clip():
    f = pinhole.PinholeFrame(np.array([[5.0, -1.0], [0.0, 2.0]]), 1e5, None, (), (0, 0), 0.0, 1,
                             background=np.full((2, 2), 1e-5), background_var=np.full((2, 2), 1e-10),
                             background_scale=1e5)
    n, v = pinhole.frame_counts(f)
    assert np.allclose(n, [[4.0, 0.0], [-1.0, 1.0]]) and np.allclose(v, [[6.0, 0.0], [1.0, 3.0]])
    g = dataclasses.replace(f, background=None)
    n, v = pinhole.frame_counts(g)
    assert np.array_equal(n, [[5.0, 0.0], [0.0, 2.0]]) and v is n
    assert math.isclose(pinhole.frame_counts(f, 1, 1, [1])[0][0, 0], 1.0)
