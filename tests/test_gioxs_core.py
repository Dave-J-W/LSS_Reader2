"""GIOXS in the core (#399 part 4, Task 1): the window's reduction (``MainWindow.pilGioxsRun``) moved into
lss_core.gioxs, ``Experiment.gioxs`` reading the frames from disk, and the window calling the core.

The golden (``tests/reference/gioxs_golden.npz``) holds the window's numbers before the move: its profiles, the
background profile and the names, for Average frames all, 2 and 3 and Average points 1 and 3, on a synthetic
GIXOS-like set (tests/synthetic/gid_pinhole: Det_Th 0.3°, a flat diffuse truth, and a level taken with the sample
1 mm lower at 0.4 of the counts as the background). ``LSS_UPDATE_GIOXS_GOLDEN=1`` rewrote it once, on the code
before the move, and once more for #607 (the owner's b2, 2026-12-20: the errors carry the budget model's monitor
term), from the window, after checking that every Qz and value equalled the old file's to 1e-12 and that only σ grew
(by at most 0.04 % with one point, 0.11 % with three averaged, on this set). It is not rewritten otherwise."""
import os

import numpy as np
import pytest

from synthetic import gid_pinhole as gp
from lss_core.prereduce import PreReduction

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'gioxs_golden.npz')
UPDATE = os.environ.get('LSS_UPDATE_GIOXS_GOLDEN', '') == '1'
POINTS = 4                     # frames per scan
SAMPLE, BACKGROUND = (1, 2), (3,)
AVEFRAMES = ('all', 2, 3)      # 'all': the dialog's default, every selected frame in one group
AVEPOINTS = (1, 3)


def gixos_set(root, bg_qz=1.0):
    """(SPEC path, truth): two sample scans of POINTS frames at Det_Th 0.3° and a Qz just above the specular one, and
    two scans with the sample 1 mm lower at 0.4 of the counts (the background; only the first is used), Poisson
    counts (seed 448). ``bg_qz``: the background's Qz (so its incidence and its profile's Qz grid) as a multiple of
    the sample's (1: the same, as the golden's set)."""
    truth = gp.RodTruth(rods=(), tilt_per_deg=0.0, diffuse=2e-3)
    q = 1.001 * float(gp.level_betas(1)[0][0])
    return gp.make_set(str(root), name='gixos', levels=[q, q * bg_qz], scans_per_level=2, points=POINTS,
                       dth=(0.3, 0.3),
                       seed=448, truth=truth, level_scales=[1.0, 0.4],
                       sample_h=[None, gp._P_VALUES['Sample_H'] - 1.0])


def _rows(w, scans):
    return [w.scanRow(n) for n in scans]


def _window_gioxs(w, qapp, spec, tmp_path):
    """Opens the set in the window, with the background scan's frames in the Background list and the sample frames
    selected (read against that background)."""
    import sweep
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, _rows(w, BACKGROUND))
    w.flushPendingSelection()
    sweep._select_images(w, qapp)
    qapp.processEvents()
    w.addBGImagestoList()
    sweep._select_scans(w, qapp, _rows(w, SAMPLE))
    w.flushPendingSelection()
    sweep._select_images(w, qapp)
    qapp.processEvents()
    lw = w.ui.backgroundListWidget
    lw.selectAll()
    qapp.processEvents()
    assert len(w.selectedBgFrameNums) == POINTS
    assert len(w.selectedPilFramesNums) == POINTS * len(SAMPLE)
    assert set(w.pilGIOXSData) >= set(int(i) for i in w.selectedPilFramesNums)


def _run(w, qapp, aveframe, avepoint):
    w.uipdgioxs.frameLineEdit.setText(str(len(w.selectedPilFramesNums) if aveframe == 'all' else aveframe))
    w.uipdgioxs.pointLineEdit.setText(str(avepoint))
    w.pilGioxsRun()
    qapp.processEvents()
    data = [np.array(w.gioxsdata[k], float) for k in sorted(w.gioxsdata)]
    names = [w.gioxsname[k] for k in sorted(w.gioxsname)]
    return data, np.array(w.gioxsbgdata, float), names


def _key(aveframe, avepoint):
    return '%s_%s' % (aveframe, avepoint)


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def test_window_gioxs_golden(window, qapp, recorder, tmp_path):
    """The window's GIOXS numbers equal the golden written before the reduction moved into lss_core (1e-12
    relative): the profiles of each group, the background profile and the export names."""
    spec, _ = gixos_set(tmp_path / 'data')
    w = window
    _window_gioxs(w, qapp, spec, tmp_path)
    w.gioxsDisplay()
    qapp.processEvents()
    got = {}
    for af in AVEFRAMES:
        for ap in AVEPOINTS:
            data, bg, names = _run(w, qapp, af, ap)
            k = _key(af, ap)
            got[k + '_bg'] = bg
            got[k + '_names'] = np.array(names)
            for i, d in enumerate(data):
                got['%s_data_%d' % (k, i)] = d
    assert recorder.exceptions == []
    if UPDATE:
        os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
        np.savez(GOLDEN, **got)
    with np.load(GOLDEN) as ref:
        assert sorted(ref.files) == sorted(got)
        for k in got:
            if k.endswith('_names'):
                assert list(ref[k]) == list(got[k]), k
            else:
                assert _close(got[k], ref[k]), k
    # the groups as the dialog makes them: all in one, 2 by 2, and 3, 3, 2 (the remainder last)
    assert [len([k for k in got if k.startswith(_key(af, 1) + '_data_')]) for af in AVEFRAMES] == [1, 4, 3]
    assert list(got[_key(3, 1) + '_names']) == ['_frame0-2_gio.txt', '_frame3-5_gio.txt', '_frame6-7_gio.txt']


# ---- the core --------------------------------------------------------------------------------------------------

from lss_core import gioxs                                       # noqa: E402
from lss_core.errors import as_model, MonitorTerms               # noqa: E402
from lss_core import normalise                                   # noqa: E402

WL, DIST = 1.23984, 551.0


def _old_hint_q(det, data, error, hroi, cen, wavelength, s2d_dist, alpha, truealpha, terms=None):
    """TwoDDetector.plotHint's Q profile as it was written before the move (full rows), for the comparison."""
    det.sumFiles(data, error, terms=terms)
    vroi = [0, np.shape(data)[0] - 1]
    hroi = list(map(int, hroi))
    hint = np.sum(det.imageData[vroi[0]:vroi[1] + 1, hroi[0]:hroi[1] + 1], axis=1)
    hinterr = np.sqrt(np.sum(det.errorData[vroi[0]:vroi[1] + 1, hroi[0]:hroi[1] + 1] ** 2, axis=1))
    mon = det._profileMonitor(np.s_[vroi[0]:vroi[1] + 1, hroi[0]:hroi[1] + 1], 1)
    if mon:
        hinterr = np.sqrt(hinterr ** 2 + det._squares(mon))
    y1 = np.arctan((np.arange(vroi[0] - cen[1], vroi[1] - cen[1] + 1) * det.pix_size) / s2d_dist)
    y = (np.sin(y1 + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) * 2 * np.pi / wavelength
    return np.vstack((y, hint, hinterr)).transpose()


def _det(model='legacy'):
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    det.errors = as_model(model)
    return det


def _frame(rng, shape=(60, 40), monitor=2.0e5):
    counts = rng.poisson(40.0, shape).astype(float)
    return counts, np.sqrt(counts), monitor


def _alphas(qz):
    a = np.arcsin(qz * WL / 4.0 / np.pi)
    return a, 0.98 * a


def test_groups_full_then_the_remainder():
    s = lambda gs: [(g.start, g.stop) for g in gs]                       # noqa: E731
    assert s(gioxs.groups(8, 3)) == [(0, 3), (3, 6), (6, 8)]
    assert s(gioxs.groups(8, 2)) == [(0, 2), (2, 4), (4, 6), (6, 8)]
    assert s(gioxs.groups(8, None)) == [(0, 8)]                          # the dialog's default: all
    assert s(gioxs.groups(3, 5)) == [(0, 3)]                             # more than there are: one group of all
    assert s(gioxs.groups(1, 2)) == [(0, 1)]
    assert gioxs.groups(0, 3) == []
    with pytest.raises(ValueError):
        gioxs.groups(4, 0)


@pytest.mark.parametrize('model', ['legacy', 'budget'])
def test_profile_is_plothints_q_profile(model):
    """gioxs.profile equals plotHint's Q profile (the arithmetic before the move, and plotHint now), in both error
    models; in the budget model with the frame's monitor parts given."""
    rng = np.random.default_rng(1)
    counts, err, mon = _frame(rng)
    m = as_model(model)
    data, error = normalise.normalise_frame(counts, err, mon, 1.0, 0, model=m)
    terms = normalise.frame_terms(('', 0), data, mon, m) if m.budget else None
    a, at = _alphas(0.02)
    cen = [21.0, 30]
    det = _det(model)
    old = _old_hint_q(det, data, error, [17.0, 25.0], cen, WL, DIST, a, at, terms)
    new = gioxs.profile(_det(model), data, error, (17.0, 25.0), cen, WL, DIST, a, at, terms=terms)
    assert np.array_equal(new, old)
    det2 = _det(model)
    det2.NROWS, det2.NCOLS = data.shape
    det2.vroi = [0, data.shape[0] - 1]
    det2.plotHint(data, error, hroi=[17.0, 25.0], cen=cen, ax_type='Q', wavelength=WL, s2d_dist=DIST, alpha=a,
                  truealpha=at, terms=terms)
    assert np.array_equal(det2.hintData, old)
    if m.budget:                                    # the monitor part is in σ
        plain = gioxs.profile(_det(model), data, error, (17.0, 25.0), cen, WL, DIST, a, at)
        assert np.all(new[:, 2] > plain[:, 2])


def _old_window_loop(frames, errors, aveframe, avepoint, g, gb, band, nums):
    """MainWindow.pilGioxsRun's loop before the move (its plotHint calls on one detector), for the comparison. Its
    background's profile is taken at ``gb``'s geometry (the window gave it the background's own)."""
    det = _det()
    ini, fin = band
    bgdata = _old_hint_q(det, gb['bg'], gb['bg_error'], [ini, fin], g['cen'], gb['wl'], gb['dist'], gb['alpha'],
                         gb['truealpha'])
    n = len(nums)
    loop = [divmod(n, aveframe)[0], divmod(n, aveframe)[1]]
    if loop[1] != 0:
        loop[0] = loop[0] + 1
    data_out, names = {}, {}
    for i in range(loop[0]):
        data = frames[nums[aveframe * i]]
        errordata = errors[nums[aveframe * i]] ** 2
        last = i == loop[0] - 1 and loop[1] != 0
        stop = aveframe * i + loop[1] if last else aveframe * (i + 1)
        for j in range(aveframe * i + 1, stop):
            data = data + frames[nums[j]]
            errordata = errordata + errors[nums[j]] ** 2
        m = loop[1] if last else aveframe
        data = data / m
        errordata = np.sqrt(errordata) / m
        datasum = _old_hint_q(det, data, errordata, [ini, fin], g['cen'], g['wl'], g['dist'], g['alpha'], g['truealpha'])
        data_out[i] = gioxs.subtract_and_average(datasum, bgdata, avepoint)
        names[i] = '_frame' + str(nums[aveframe * i]) + '-' + str(nums[stop - 1]) + '_gio.txt'
    return data_out, bgdata, names


@pytest.mark.parametrize('aveframe, avepoint', [(3, 1), (3, 2), (2, 3), (7, 1), (10, 2)])
def test_reduce_is_the_window_loops_arithmetic(aveframe, avepoint):
    """gioxs.reduce equals the window's loop, bit for bit: groups, mean frames, profiles at the first frame's
    geometry, the background's profile and the average. The background's profile at the sample frames' geometry
    (since 2026-12-12, the final review of #399 part 4: subtracted on the sample's rows); before, this test gave the
    old loop the background's own incidence (Qz 0.0205 against 0.02, so interpolated), the rule then."""
    rng = np.random.default_rng(7)
    frames, errors = {}, {}
    for k in range(9):
        c, e, mon = _frame(rng)
        frames[k], errors[k] = normalise.normalise_frame(c, e, mon * (1 + 0.01 * k), 2.0, 1)
    c, e, mon = _frame(rng)
    bg, bg_error = normalise.normalise_frame(0.4 * c, 0.4 * e, mon, 2.0, 1)
    nums = [1, 2, 4, 5, 6, 7, 8]                                         # rows of the window's frame list
    a, at = _alphas(0.02)
    g = dict(wl=WL, dist=DIST, alpha=a, truealpha=at, cen=[21.0, 30])
    gb = dict(bg=bg, bg_error=bg_error, wl=WL, dist=DIST, alpha=a, truealpha=at)     # the sample's geometry
    band = [17.0, 25.0]
    old, oldbg, oldnames = _old_window_loop(frames, errors, aveframe, avepoint, g, gb, band, nums)
    res = gioxs.reduce([frames[i] for i in nums], [errors[i] for i in nums],
                       gioxs.Geometry(WL, DIST, a, at, g['cen']), bg, bg_error,
                       band, aveframe=aveframe, avepoint=avepoint, labels=nums)
    assert np.array_equal(res.background, oldbg)
    assert len(res.profiles) == len(old)
    for i, (label, d) in enumerate(res.profiles):
        assert np.array_equal(d, old[i])
        assert res.names[i] == oldnames[i]
        assert label == 'F #' + oldnames[i][len('_frame'):-len('_gio.txt')]
    assert res.band == tuple(band) and res.aveframe == aveframe and res.avepoint == avepoint


def test_save_writes_the_windows_format_and_names(tmp_path):
    rng = np.random.default_rng(3)
    c, e, mon = _frame(rng)
    d, s = normalise.normalise_frame(c, e, mon)
    a, at = _alphas(0.02)
    res = gioxs.reduce([d, d, d], [s, s, s], gioxs.Geometry(WL, DIST, a, at, [21.0, 30]), d * 0.3, s * 0.3,
                       (17.0, 25.0), aveframe=2, labels=[4, 5, 6])
    prefix = str(tmp_path / 'out')
    paths = gioxs.save(prefix, res)
    assert [os.path.basename(p) for p in paths] == ['out_frame4-5_gio.txt', 'out_frame6-6_gio.txt', 'out_bg_gio.txt']
    for p, arr in zip(paths, [res.profiles[0][1], res.profiles[1][1], res.background]):
        line = open(p).readline().rstrip('\n')
        assert line == '%.4f\t%.4e\t%.4e' % tuple(arr[0])
        assert np.allclose(np.loadtxt(p), arr, rtol=1e-4, atol=1e-4)
    assert res.save(str(tmp_path / 'again')) == [p.replace('out', 'again') for p in paths]
    nobg = gioxs.reduce([d], [s], gioxs.Geometry(WL, DIST, a, at, [21.0, 30]), None, None, (17.0, 25.0))
    assert [os.path.basename(p) for p in gioxs.save(str(tmp_path / 'nobg'), nobg)] == ['nobg_frame0-0_gio.txt']


@pytest.fixture(scope='module')
def gixos(tmp_path_factory):
    from lss_core.experiment import Experiment
    spec, truth = gixos_set(tmp_path_factory.mktemp('gixos'))
    return spec, Experiment(spec)


def test_experiment_gioxs_is_the_windows_golden(gixos):
    """Experiment.gioxs on the set, read from disk, equals the window's numbers before the move (the golden) to
    1e-12: the frames normalised as the window's sumFiles does (norm.normalise_frame), the background image as its
    Background list makes it (gid_background), the band the direct beam's column ± 4."""
    _spec, exp = gixos
    with np.load(GOLDEN) as ref:
        for af in AVEFRAMES:
            for ap in AVEPOINTS:
                k = _key(af, ap)
                res = exp.gioxs(list(SAMPLE), background=list(BACKGROUND), aveframe=None if af == 'all' else af,
                                avepoint=ap)
                assert _close(res.background, ref[k + '_bg']), k
                assert res.names == list(ref[k + '_names']), k
                assert len(res.profiles) == len([n for n in ref.files if n.startswith(k + '_data_')])
                for i, (_label, d) in enumerate(res.profiles):
                    assert _close(d, ref['%s_data_%d' % (k, i)]), (k, i)
                assert res.scans == list(SAMPLE)


def test_band_none_is_the_direct_beams_column_plus_minus_4(gixos):
    _spec, exp = gixos
    xc = 194 - gp.DB_COL                                                 # NCOLS − 1 − DBPos[1]
    res = exp.gioxs([1], aveframe=2)
    assert res.band == (xc - 4.0, xc + 4.0)
    typed = exp.gioxs([1], aveframe=2, db_pos=(60, gp.DB_ROW))
    assert typed.band == (56.0, 64.0)
    own = exp.gioxs([1], aveframe=2, band=(56.0, 64.0))
    for (_a, d1), (_b, d2) in zip(typed.profiles, own.profiles):
        assert np.array_equal(d1[:, 1:], d2[:, 1:])                      # the same columns summed


def test_an_empty_background_subtracts_nothing(gixos):
    _spec, exp = gixos
    sub = exp.gioxs(list(SAMPLE), background=list(BACKGROUND), aveframe=4)
    for empty in (None, {}, []):
        res = exp.gioxs(list(SAMPLE), background=empty, aveframe=4)
        assert res.background is None
        for (_a, d), (_b, s) in zip(res.profiles, sub.profiles):
            assert np.array_equal(d[:, 0], s[:, 0])                     # one geometry: one Qz grid
            assert np.allclose(d[:, 1], s[:, 1] + sub.background[:, 1], rtol=1e-12, atol=0)
            assert np.all(d[:, 2] < s[:, 2])                            # no background's error
    # the background given as points is the same as given as scans
    pts = exp.gioxs(list(SAMPLE), background={3: list(range(POINTS))}, aveframe=4)
    assert np.array_equal(pts.background, sub.background)


def test_progress_stops_it_between_frames(gixos):
    from lss_core.progress import Cancelled, Progress
    _spec, exp = gixos
    seen = []

    class StopAfterTwo(Progress):
        def update(self, done=None, total=None, text=None):
            seen.append(done)
            if done is not None and done >= 2:
                self.cancel()
            super().update(done, total, text)

    with pytest.raises(Cancelled):
        exp.gioxs(list(SAMPLE), background=list(BACKGROUND), progress=StopAfterTwo())
    assert seen == [0, 1, 2]                                             # stopped before the third frame was read
    p = Progress()
    exp.gioxs(list(SAMPLE), progress=p)
    assert p.fraction == 1.0


def test_the_recipe_is_remade_to_the_same_arrays(gixos, tmp_path):
    """gioxs.script's recipe, remade by lss_core.live, gives the same arrays; its workbook items (kind 'gioxs', one
    per group) are what live.item_for makes of the remade result, and save into the workbook."""
    from lss_core import live, workbook
    spec, exp = gixos
    res = exp.gioxs([1], background={3: [0, 1, 2, 3]}, aveframe=3, avepoint=3)
    recipe = gioxs.script(spec, [1], {3: [0, 1, 2, 3]}, res.band, 3, 3, None)
    assert recipe.startswith('gioxs = exp.gioxs([1], background={3: [0, 1, 2, 3]}, band=(43.0, 51.0), aveframe=3, '
                             'avepoint=3, errors=')
    assert recipe.endswith("\ngioxs.save('gixos')")
    # every keyword Experiment.gioxs reads is named, today's defaults written out (the final review's I1)
    for kw in ('absfac=None', 'monitor_gain=True', 'per_photon=False', 'db_pos=None'):
        assert kw in recipe, kw
    call, again, used, _pts = live.remake(recipe, [1], exp)
    assert call.method == 'gioxs' and used == [1]
    assert np.array_equal(again.background, res.background)
    assert again.names == res.names
    for (_a, d1), (_b, d2) in zip(again.profiles, res.profiles):
        assert np.array_equal(d1, d2)
    # remade when the series grows: scan 2's frames join, the background stays
    _, grown, used2, _ = live.remake(recipe, [1, 2], exp)
    assert used2 == [1, 2] and grown.names == ['_frame0-2_gio.txt', '_frame3-5_gio.txt', '_frame6-7_gio.txt']
    # no background: recorded as None, remade without one
    none = gioxs.script(spec, [1], None, res.band, None, 1, 'budget')
    assert 'background=None' in none and 'aveframe=None' in none
    assert live.remake(none, [1], exp)[1].background is None
    # the workbook items
    its = gioxs.items(res, recipe)
    assert [it['label'] for it in its] == ['GIOXS F #0-2', 'GIOXS F #3-3']
    assert all(it['recipe'] == recipe and it['columns'] == ['Qz', 'I', 'dI'] and it['scans'] == [1] for it in its)
    assert its[0]['settings'] == dict(band=[43.0, 51.0], aveframe=3, avepoint=3, background=True)
    kind, remade = live.item_for(call, again, used)
    assert kind == 'gioxs' and len(remade) == len(its)
    for a, b in zip(remade, its):
        assert 'recipe' not in a and a['label'] == b['label'] and np.array_equal(a['data'], b['data'])
    wb = workbook.Workbook(str(tmp_path / 'gixos.xlsx'))
    rid = wb.add_result(kind, **its[0])
    assert wb.results(kind='gioxs')[0]['recipe'] == recipe
    assert np.allclose(wb.data(rid), its[0]['data'], rtol=1e-12, atol=0)


def test_a_recipe_with_settings_off_their_defaults_is_remade_to_the_same_arrays(gixos):
    """The recipe names every keyword Experiment.gioxs reads (the final review's I1, as cuts.script and track_script
    do), so a reduction made off today's defaults (a typed absorber factor, the Monc gain off, a typed direct beam)
    is remade by lss_core.live to the same arrays, not with the defaults."""
    from lss_core import live
    spec, exp = gixos
    kw = dict(absfac=1.5, monitor_gain=False, per_photon=False, db_pos=(60.0, float(gp.DB_ROW)))
    res = exp.gioxs([1], background={3: [0, 1, 2, 3]}, aveframe=2, avepoint=2, **kw)
    plain = exp.gioxs([1], background={3: [0, 1, 2, 3]}, aveframe=2, avepoint=2)
    assert res.band == (56.0, 64.0)                                      # the typed beam's column ± 4
    assert not np.array_equal(res.profiles[0][1], plain.profiles[0][1])  # the settings change the numbers
    recipe = gioxs.script(spec, [1], {3: [0, 1, 2, 3]}, res.band, 2, 2, None, **kw)
    assert "absfac=1.5, monitor_gain=False, per_photon=False, db_pos=(60.0, %r)" % float(gp.DB_ROW) in recipe
    call, again, used, _pts = live.remake(recipe, [1], exp)
    assert call.method == 'gioxs' and used == [1]
    assert np.array_equal(again.background, res.background) and again.names == res.names
    for (_a, d1), (_b, d2) in zip(again.profiles, res.profiles):
        assert np.array_equal(d1, d2)


def test_reduce_needs_the_backgrounds_errors():
    """A background without its errors is refused. (Until 2026-12-12 a background's geometry was required too; it
    now takes the sample's, so there is none to give.)"""
    rng = np.random.default_rng(5)
    c, e, mon = _frame(rng)
    d, s = normalise.normalise_frame(c, e, mon)
    a, at = _alphas(0.02)
    g = gioxs.Geometry(WL, DIST, a, at, [21.0, 30])
    with pytest.raises(ValueError, match='bg_error'):
        gioxs.reduce([d], [s], g, d * 0.3, None, (17.0, 25.0))


def test_a_background_recorded_at_alpha_0_is_subtracted_on_the_samples_rows(gixos):
    """A background taken with the sample lowered often records α ≈ 0 (its L 0). Its profile is summed on the
    sample's rows and given the sample's Qz (the final review's M6, a deliberate change on 2026-12-12): a feature of
    the background at a known row comes off the profile at that row and nowhere else, and the result does not depend
    on the incidence the background records. On its own axis (the old rule) the background sat about 10 rows away
    on this set, and the subtracted profile kept 476 of the 487 rows."""
    from lss_core.experiment import Experiment
    spec, exp = gixos
    flat = Experiment(spec)
    for s in (3, 4):
        flat.scans[s].columns['L'][:] = 0.0                              # the background records α = 0
    assert flat.frames([3])[0].qz == 0.0
    want = exp.gioxs(list(SAMPLE), background=list(BACKGROUND))
    got = flat.gioxs(list(SAMPLE), background=list(BACKGROUND))
    assert np.array_equal(got.background, want.background)
    for (_a, d1), (_b, d2) in zip(got.profiles, want.profiles):
        assert np.array_equal(d1, d2)
    assert np.array_equal(got.background[:, 0], got.profiles[0][1][:, 0])     # the sample's Qz, every row
    # a background that is a feature at one row in the band: it comes off at that row only
    nobg = flat.gioxs(list(SAMPLE))
    lo, hi = gioxs.band_columns(nobg.band)
    B = np.zeros(flat.gioxs_frame(list(SAMPLE)).shape)
    eB = np.zeros_like(B)
    row = 200
    B[row, lo:hi + 1] = 0.01
    flat._background_image = lambda *a, **k: (B, eB, None)          # gioxs takes the image with its monitor terms
    feat = flat.gioxs(list(SAMPLE), background=list(BACKGROUND))
    p, q = feat.profiles[0][1], nobg.profiles[0][1]
    assert len(p) == len(q) and np.array_equal(p[:, 0], q[:, 0])
    diff = q[:, 1] - p[:, 1]
    expect = np.zeros(len(q))
    expect[row] = 0.01 * (hi - lo + 1)
    assert np.allclose(diff, expect, rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize('aveframe, avepoint', [('all', 1), (3, 3)])
def test_experiment_gioxs_is_the_windows_with_a_background_at_another_incidence(window, qapp, recorder, tmp_path,
                                                                                aveframe, avepoint):
    """A background taken at another incidence (Qz 1 % higher): Experiment.gioxs equals the window's pilGioxsRun on
    the same frames to 1e-12, end to end, and both take the background's profile on the sample's Qz (its rows, at
    the sample frames' geometry: no interpolation). Changed on purpose on 2026-12-12 (the final review's M6): this
    test asserted before that the background's grid differed from the profile's (its own incidence, interpolated),
    the rule then."""
    from lss_core.experiment import Experiment
    spec, _ = gixos_set(tmp_path / 'data', bg_qz=1.01)
    w = window
    _window_gioxs(w, qapp, spec, tmp_path)
    w.gioxsDisplay()
    qapp.processEvents()
    data, bg, names = _run(w, qapp, aveframe, avepoint)
    assert recorder.exceptions == []
    res = Experiment(spec).gioxs(list(SAMPLE), background=list(BACKGROUND),
                                 aveframe=None if aveframe == 'all' else aveframe, avepoint=avepoint)
    # the background's profile on the sample's grid: W selects rows, nothing interpolated
    rows = np.arange(len(bg)) - w.ycenter[0]
    grid = gioxs.q_axis(rows, _det().pix_size, w.pilSelected_Wavelength[0], w.pilSelected_Dist[0],
                        w.pilSelected_Alpha[0], w.pilSelected_TrueAlpha[0])
    assert np.array_equal(grid, bg[:, 0])
    W = gioxs.subtract(np.column_stack([grid, np.ones_like(grid), np.ones_like(grid)]), bg)[3][0]
    assert np.array_equal(W, np.eye(len(grid)))
    assert _close(res.background, bg)
    assert res.names == names and len(res.profiles) == len(data)
    for (_label, d), ref in zip(res.profiles, data):
        assert _close(d, ref)


def test_the_mean_frame_the_layout_shows_is_the_one_gioxs_sums(gixos):
    """Experiment.gioxs_frame (the experiment layout's GIOXS Raw data, #399 part 4 Task 3): the mean of the frames as
    Experiment.gioxs reads them (gioxs.mean_frame), the direct beam's pixel from DBPos, the dialog's band about it,
    and each frame's scan, point, Qz, Monc and absorber as the SPEC file gives them. Its image summed in the band is
    the profile Experiment.gioxs makes of all the frames in one group, to the last bit."""
    from lss_core.experiment import Experiment
    spec, exp = gixos
    fv = exp.gioxs_frame(list(SAMPLE))
    xc = 194.0 - gp.DB_COL                                               # NCOLS − 1 − DBPos[1]
    assert fv.beam == (xc, float(gp.DB_ROW)) and fv.band == (xc - 4.0, xc + 4.0) == gioxs.default_band(fv.beam)
    frames = exp.frames(list(SAMPLE))
    assert [(f.scan, f.point, f.qz, f.monitor, f.absorber) for f in fv.frames] == [
        (r.scan, r.index, r.qz, r.monitor, r.absorber) for r in frames]
    chosen, data, errs, ncols = Experiment(spec)._gioxs_frames(list(SAMPLE), None, None, PreReduction(), None)
    assert ncols == fv.shape[1] and len(data) == len(frames)
    mean, err = gioxs.mean_frame(data, errs)
    assert np.array_equal(fv.image, mean) and np.array_equal(fv.error, err)
    assert np.allclose(fv.image, np.mean(data, axis=0), rtol=1e-12, atol=0)
    res = exp.gioxs(list(SAMPLE))                                        # all in one group, no background
    rows = np.sum(fv.image[:, int(fv.band[0]):int(fv.band[1]) + 1], axis=1)
    assert np.array_equal(res.profiles[0][1][:, 1], rows)
    some = exp.gioxs_frame(list(SAMPLE), points={1: [0, 2]})
    assert [(f.scan, f.point) for f in some.frames] == [(1, 0), (1, 2)] + [(2, k) for k in range(POINTS)]
    moved = exp.gioxs_frame([1], db_pos=(60, gp.DB_ROW))
    assert moved.beam == (60.0, float(gp.DB_ROW)) and moved.band == (56.0, 64.0)
    with pytest.raises(ValueError, match='no frames'):
        gioxs.mean_frame([], [])


# ---- #607: the profiles' errors carry the budget model's monitor term (the owner's b2, 2026-12-20) ------------------

def _flat_set(counts, n=3, monitor=1.0e5, shape=(40, 30)):
    """``n`` noiseless frames of ``counts`` per pixel and their normalised copies, σ and budget MonitorTerms."""
    m = as_model('budget')
    raw = np.full(shape, float(counts))
    frames, errs, terms = [], [], []
    for k in range(n):
        d, e = normalise.normalise_frame(raw, np.sqrt(raw), monitor, 1.0, 0, model=m)
        frames.append(d)
        errs.append(e)
        terms.append(normalise.frame_terms(('', k), d, monitor, m))
    return frames, errs, terms, m


@pytest.mark.parametrize('avepoint', [1, 3])
def test_the_monitor_term_is_added_to_each_points_error_and_averaged_as_the_values(avepoint):
    """The values are those without the term, bit for bit. Each point's σ² gains the square of its frames' monitor
    amplitude: u_M × the point's value, u_M = 0.04 % (one group of n frames, each frame's at 1/n, all moving the
    point together). Where points are averaged the amplitude is averaged as the values are (a frame's monitor moves
    all its points together), so it does not shrink as √avepoint as the counting part does."""
    frames, errs, terms, m = _flat_set(2000)
    a, at = _alphas(0.02)
    g = gioxs.Geometry(WL, DIST, a, at, [15.0, 10])
    band = (11.0, 19.0)
    plain = gioxs.reduce(frames, errs, g, None, None, band, avepoint=avepoint)
    got = gioxs.reduce(frames, errs, g, None, None, band, avepoint=avepoint, terms=terms)
    (_l0, p0), (_l1, p1) = plain.profiles[0], got.profiles[0]
    assert np.array_equal(p1[:, :2], p0[:, :2])
    u = float(m.monitor.relative(1.0e5))
    assert u == pytest.approx(4e-4)
    assert np.allclose(p1[:, 2] ** 2 - p0[:, 2] ** 2, (u * p0[:, 1]) ** 2, rtol=1e-9)
    assert gioxs.reduce(frames, errs, g, None, None, band, avepoint=avepoint,
                        terms=[None] * len(frames)).profiles[0][1].tolist() == p0.tolist()   # other models: none


def test_the_background_profile_carries_its_own_monitor_term_and_the_profile_takes_it_once():
    """With a background: the background's profile, as shown and saved, carries its own term; the subtracted
    profile's σ² gains the sample's and the background's amplitudes, each once (a different frame each)."""
    frames, errs, terms, m = _flat_set(2000)
    bg_frames, bg_errs, bg_terms, _ = _flat_set(500, n=1)
    bt = MonitorTerms()
    bt.extend(bg_terms[0])
    bt.terms = [(('bg', 0), c, cu) for _k, c, cu in bt.terms]
    a, at = _alphas(0.02)
    g = gioxs.Geometry(WL, DIST, a, at, [15.0, 10])
    band = (11.0, 19.0)
    plain = gioxs.reduce(frames, errs, g, bg_frames[0], bg_errs[0], band)
    got = gioxs.reduce(frames, errs, g, bg_frames[0], bg_errs[0], band, terms=terms, bg_terms=bt)
    u = float(m.monitor.relative(1.0e5))
    assert np.array_equal(got.background[:, :2], plain.background[:, :2])
    assert np.allclose(got.background[:, 2] ** 2 - plain.background[:, 2] ** 2, (u * plain.background[:, 1]) ** 2,
                       rtol=1e-9)
    sample = plain.profiles[0][1][:, 1] + plain.background[:, 1]
    assert np.allclose(got.profiles[0][1][:, 2] ** 2 - plain.profiles[0][1][:, 2] ** 2,
                       (u * sample) ** 2 + (u * plain.background[:, 1]) ** 2, rtol=1e-9)


@pytest.mark.parametrize('counts, growth', [(1e5, 0.008), (6e6, 0.40)])
def test_the_size_of_the_term_against_a_points_counts(counts, growth):
    """The size the owner was shown (mockup m07a): a point of N counts (one frame, its band of 9 columns) gains
    0.04 % of its value in quadrature, √(1 + (4e-4)² N) − 1: +0.8 % at 10⁵ counts, +40 % at 6 × 10⁶."""
    frames, errs, terms, _m = _flat_set(counts / 9.0, n=1)
    a, at = _alphas(0.02)
    g = gioxs.Geometry(WL, DIST, a, at, [15.0, 10])
    band = (11.0, 19.0)
    assert gioxs.band_columns(band) == (11, 19)                   # 9 columns
    plain = gioxs.reduce(frames, errs, g, None, None, band).profiles[0][1]
    got = gioxs.reduce(frames, errs, g, None, None, band, terms=terms).profiles[0][1]
    assert np.allclose(got[:, 2] / plain[:, 2] - 1, growth, atol=0.002)
