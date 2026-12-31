"""``Experiment.cut(background=...)`` (#399 part 4, Task 2): the window's Line/Area Cuts with a background selected,
as a core call. The window subtracts ``fac`` x its background image from each normalised frame (its variance added
at fac^2, in the budget model the background's monitor part at -fac), clips the negatives when "ignore negative"
is ticked, and only then sums or cuts; ``cut`` does the same and must equal it to 1e-12 relative.

The data are the small GIXOS-like synthetic set of tests/test_gioxs_core.py (Det_Th 0.3 deg, a flat diffuse truth,
a level taken with the sample 1 mm lower at 0.4 of the counts as the background)."""
import os

import numpy as np
import pytest

import sweep
from lss_core import live
from lss_core.experiment import Experiment
from test_gioxs_core import BACKGROUND, POINTS, SAMPLE, _window_gioxs, gixos_set
from lss_core.prereduce import PreReduction

DIRECTIONS = ('Q H', 'Q V', 'Pix H', 'Pix V')
RANGES = {0: '0.005:0.02', 1: '-0.01:0.01', 2: '90:110', 3: '40:50'}
BG = {BACKGROUND[0]: list(range(POINTS))}


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def range_of(direction):
    """The (low, high) tuple of RANGES[direction], as ``Experiment.cut`` takes its range."""
    lo, hi = RANGES[direction].split(':')
    return float(lo), float(hi)


def _window_cuts(w, qapp, direction, summed, fac, ignore, model, legacy=False):
    """The window's cuts of the selected frames, in frame order, with the whole selected Background list on."""
    w.prefs['sum_all_legacy_average'] = legacy      # the Reduction options' legacy mean (sum_mode='mean')
    w.errorModeComboBox.setCurrentIndex(model)
    w.setErrorModel()
    w.ui.bgFacLineEdit.setText(repr(fac))
    w.ui.bgIgnoreNegCheckBox.setChecked(ignore)
    w.ui.gixSumCheckBox.setChecked(summed)
    w.ui.pilCutDirComboBox.setCurrentIndex(direction)
    w.ui.pilIntRangeLineEdit.setText(RANGES[direction])
    w.bgSelectionChanged()                       # the frames are read again with this factor
    qapp.processEvents()
    w.updatePilCutData()
    if summed:
        return [np.array(w.cutData[-1])]
    return [np.array(w.cutData[i]) for i in w.selectedPilFramesNums]


@pytest.fixture(scope='module')
def spec(tmp_path_factory):
    return gixos_set(tmp_path_factory.mktemp('cutbg'))[0]


def test_cut_with_a_background_is_the_windows(window, qapp, recorder, tmp_path):
    """Both error models, Line and Area directions of the cut dialog, summed and per frame, factors 1, 0.7 and 3
    (3 leaves negative pixels, so that "ignore negative" matters), ignore negative on and off."""
    spec, _ = gixos_set(tmp_path / 'data')
    w = window
    _window_gioxs(w, qapp, spec, tmp_path)
    exp = Experiment(spec)
    absfac = w.absorberModel()
    clipped = []
    for model in (0, 1):
        for direction in range(4):
            for summed in (False, True):
                for fac in (1.0, 0.7, 3.0):
                    for ignore in (False, True):
                        got = _window_cuts(w, qapp, direction, summed, fac, ignore, model)
                        errors = w.errorModel
                        axes = w.cutAxes()
                        res = exp.cut(list(SAMPLE), DIRECTIONS[direction], range_of(direction), axes=axes,
                                      summed=summed, absfac=absfac, errors=errors, monitor_gain=bool(w.monitorGain),
                                      background=BG, background_factor=fac, ignore_negative=ignore)
                        assert all(np.abs(c[:, 1]).sum() > 0 for c in res.cuts)          # not an empty cut
                        tag = (model, DIRECTIONS[direction], summed, fac, ignore)
                        assert len(res.cuts) == len(got), tag
                        for a, b in zip(res.cuts, got):
                            assert _close(a, b), tag
                        clipped.append((tag, [np.asarray(c, float)[:, 1].sum() for c in res.cuts]))
    assert recorder.exceptions == []
    # the clip is not a no-op here: at factor 3 the clipped cuts differ from the unclipped
    by = dict(clipped)
    assert any(not np.allclose(by[(m, d, s, 3.0, True)], by[(m, d, s, 3.0, False)], rtol=1e-9)
               for m in (0, 1) for d in DIRECTIONS for s in (False, True))


def range_of(direction):
    lo, hi = RANGES[direction].split(':')
    return float(lo), float(hi)


def test_the_legacy_mean_with_a_background_is_the_windows(window, qapp, recorder, tmp_path):
    """sum_mode='mean' (the window's legacy "Sum All" mean, a preference): the mean of the background-subtracted
    frames, equal to the window to 1e-12 in both error models."""
    spec, _ = gixos_set(tmp_path / 'data')
    w = window
    _window_gioxs(w, qapp, spec, tmp_path)
    exp = Experiment(spec)
    for model in (0, 1):
        for direction in range(4):
            for fac in (0.7, 3.0):
                got = _window_cuts(w, qapp, direction, True, fac, True, model, legacy=True)
                res = exp.cut(list(SAMPLE), DIRECTIONS[direction], range_of(direction), axes=w.cutAxes(), summed=True,
                              sum_mode='mean', absfac=w.absorberModel(), errors=w.errorModel,
                              monitor_gain=bool(w.monitorGain), background=BG, background_factor=fac,
                              ignore_negative=True)
                assert np.abs(got[0][:, 1]).sum() > 0 and _close(res.cuts[0], got[0]), (model, direction, fac)
    assert recorder.exceptions == []


def test_reject_with_a_background_is_the_subtracted_frames_masked_sum(spec, monkeypatch):
    """reject= with a background (the window has no such mode: it says background-subtracted frames are no longer
    counts): the rejection is found in the raw counts, as without a background, and the cut is the masked sum of
    the subtracted frames, built by hand here (legacy errors: the budget's monitor terms are the window tests'). The synthetic frames
    hold no outlier, so the rejection found is given a mask of a few pixels in the cut's rows."""
    import dataclasses
    from TwoDDetector import TwoDDetector
    from lss_core import cuts, stack
    from lss_core.errors import as_model
    exp = Experiment(spec)
    fac = 0.7
    real_find = stack.find

    def find(counts, weights, **kw):
        rej = real_find(counts, weights, **kw)
        mask = np.zeros_like(rej.mask)
        mask[2, 95:100, 40:60] = True
        mask[5, 100:105, 45:55] = True
        return dataclasses.replace(rej, mask=mask)

    monkeypatch.setattr(stack, 'find', find)
    res = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True, reject=True, errors='legacy',
                  absfac=exp.absorber_model(SAMPLE[0]), background=BG, background_factor=fac)
    plain = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True, reject=True, errors='legacy')
    assert np.array_equal(res.rejection.mask, plain.rejection.mask) and np.any(plain.rejection.mask)
    assert not np.allclose(res.cuts[0], exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True, errors='legacy',
                                                background=BG, background_factor=fac).cuts[0])        # the mask matters
    det, model = TwoDDetector('Pilatus'), as_model('legacy')
    det.errors = model
    af = exp.absorber_model(SAMPLE[0])
    B, eB = exp.gid_background(BG, 'legacy', af, True, False)
    data, errs, norms = [], [], []
    for f in exp.frames(list(SAMPLE)):
        det.openFile(f.path)
        d, e, a, g = exp._frame_normalised(det, f, PreReduction.from_keywords(absfac=af), model)
        data.append(d - fac * B)
        errs.append(np.sqrt(e ** 2 + fac ** 2 * eB ** 2))
        norms.append(cuts.frame_normaliser(f.monitor, a, f.absorber, g))
    d, e = stack.masked_sum(data, errs, norms, res.rejection.mask)
    geom = cuts.Geometry(1.24, 0.001, 0.001, 0.005, 0.0, 551.0, 551.0, 47.0, 53.0)
    hand = cuts.frame_cut(det, d, e, 'Pix H', 90, 110, geom, 'Pixels', absfac=af,
                          absnum=next(iter(exp.frames(list(SAMPLE)))).absorber)
    assert _close(res.cuts[0], hand) and np.abs(hand[:, 1]).sum() > 0


def test_no_background_changes_nothing(spec):
    exp = Experiment(spec)
    for summed in (False, True):
        for errors in (None, 'budget'):
            plain = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=summed, errors=errors)
            for kw in (dict(background=None), dict(background={}), dict(background=None, ignore_negative=True),
                       dict(background=None, background_factor=0.3)):
                again = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=summed, errors=errors, **kw)
                assert all(np.array_equal(a, b) for a, b in zip(plain.cuts, again.cuts))


def test_a_background_is_taken_out(spec):
    """At factor 0 nothing changes in the values (the variance only grows by 0); at factor 1 the cut is smaller by
    the background's cut, and its errors grow."""
    exp = Experiment(spec)
    plain = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True)
    zero = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True, background=BG, background_factor=0.0)
    one = exp.cut(list(SAMPLE), 'Pix H', (90, 110), summed=True, background=BG)
    assert np.array_equal(plain.cuts[0][:, :3], zero.cuts[0][:, :3])
    assert np.all(one.cuts[0][:, 1] <= plain.cuts[0][:, 1]) and np.all(one.cuts[0][:, 2] >= plain.cuts[0][:, 2])
    assert one.cuts[0][:, 1].sum() < 0.8 * plain.cuts[0][:, 1].sum() and one.cuts[0][:, 2].sum() > plain.cuts[0][:, 2].sum()


def test_the_recipe_carries_the_background_and_remakes_the_cut(spec):
    """The recipe's text (background, factor, ignore_negative as kwargs) remade by live gives the same arrays."""
    exp = Experiment(spec)
    recipe = ("cut = exp.cut([1, 2], 'Pix H', (90.0, 110.0), summed=True, absfac=1.0, errors='budget', "
              "monitor_gain=True, background=%r, background_factor=0.7, ignore_negative=True)" % (BG,))
    call, res, used, _ = live.remake(recipe, [1, 2], exp)
    assert call.method == 'cut' and used == [1, 2]
    assert call.kwargs['background'] == BG and call.kwargs['background_factor'] == 0.7
    direct = exp.cut([1, 2], 'Pix H', (90.0, 110.0), summed=True, absfac=1.0, errors='budget', monitor_gain=True,
                     background=BG, background_factor=0.7, ignore_negative=True)
    assert all(np.array_equal(a, b) for a, b in zip(res.cuts, direct.cuts))
    kind, items = live.item_for(call, res, used)
    assert kind and np.array_equal(items[0]['data'], np.asarray(direct.cuts[0])[:, :3])
    # the series grows: scan 2's frames join (the call's own scans are replaced), the background stays
    _, again, used2, _ = live.remake(recipe, [1], exp)
    assert used2 == [1] and again.cuts[0].shape == res.cuts[0].shape


def test_the_cut_script_names_its_settings_and_live_remakes_it(spec):
    """lss_core.cuts.script (the GIXOS page's diffuse cut recipe, #399 part 4): every setting named with today's
    default (absfac=None, monitor_gain=True, the error model), background=None for none, and live's remake equals
    Experiment.cut called directly, with and without a background."""
    from lss_core import cuts
    exp = Experiment(spec)
    for bg in (BG, None):
        recipe = cuts.script(spec, [2, 1], 'Pix V', (43, 51), axes='beta-alpha', summed=True, background=bg)
        assert recipe.startswith("cut = exp.cut([1, 2], 'Pix V', (43.0, 51.0), axes='beta-alpha', summed=True, ")
        assert ('background=%r' % (bg,)) in recipe and 'absfac=None' in recipe and 'monitor_gain=True' in recipe
        assert 'errors=' in recipe and recipe.endswith("cut.save(%r)" % os.path.basename(spec))
        call, res, used, _ = live.remake(recipe, [1, 2], exp)
        assert call.method == 'cut' and used == [1, 2] and call.kwargs['background'] == bg
        direct = exp.cut([1, 2], 'Pix V', (43, 51), axes='beta-alpha', summed=True, background=bg)
        assert len(res.cuts) == 1 and np.array_equal(res.cuts[0], direct.cuts[0], equal_nan=True)
        kind, items = live.item_for(call, res, used)
        assert kind == 'line cut' and items[0]['label'] == 'summed cuts'
        assert np.array_equal(items[0]['data'], np.asarray(direct.cuts[0])[:, :3], equal_nan=True)


def test_the_cut_script_writes_the_background_factor_and_ignore_negative(spec):
    """lss_core.cuts.script always writes background_factor, ignore_negative and sum_mode (fix round 1 of Task 4):
    a cut at factor 0.7 with the negatives clipped is remade by live to the same arrays."""
    from lss_core import cuts
    exp = Experiment(spec)
    recipe = cuts.script(spec, [1, 2], 'Pix V', (43, 51), axes='Qz', summed=True, background=BG,
                         background_factor=0.7, ignore_negative=True)
    for kw in ('background_factor=0.7', 'ignore_negative=True', "sum_mode='monitors'", 'reject=False'):
        assert kw in recipe, kw
    assert 'background_factor=1.0, ignore_negative=False' in cuts.script(spec, [1], 'Pix V', (43, 51), axes='Qz')
    call, res, used, _ = live.remake(recipe, [1, 2], exp)
    assert call.kwargs['background_factor'] == 0.7 and call.kwargs['ignore_negative'] is True
    direct = exp.cut([1, 2], 'Pix V', (43, 51), axes='Qz', summed=True, background=BG, background_factor=0.7,
                     ignore_negative=True)
    plain = exp.cut([1, 2], 'Pix V', (43, 51), axes='Qz', summed=True, background=BG)
    assert np.array_equal(res.cuts[0], direct.cuts[0], equal_nan=True)
    assert not np.array_equal(direct.cuts[0], plain.cuts[0], equal_nan=True)     # the factor did change the cut
