"""``Experiment.cut(background=...)`` (#399 part 4, Task 2): the window's Line/Area Cuts with a background selected,
as a core call. The window subtracts ``fac`` x its background image from each normalised frame (its variance added
at fac^2, in the budget model the background's monitor part at -fac), clips the negatives when "ignore negative"
is ticked, and only then sums or cuts; ``cut`` does the same and must equal it to 1e-12 relative.

The data are the small GIXOS-like synthetic set of tests/test_gioxs_core.py (Det_Th 0.3 deg, a flat diffuse truth,
a level taken with the sample 1 mm lower at 0.4 of the counts as the background)."""
import numpy as np
import pytest

import sweep
from lss_core import live
from lss_core.experiment import Experiment
from test_gioxs_core import BACKGROUND, POINTS, SAMPLE, _window_gioxs, gixos_set

DIRECTIONS = ('Q H', 'Q V', 'Pix H', 'Pix V')
RANGES = {0: '0.005:0.02', 1: '-0.01:0.01', 2: '90:110', 3: '40:50'}
BG = {BACKGROUND[0]: list(range(POINTS))}


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def _window_cuts(w, qapp, direction, summed, fac, ignore, model):
    """The window's cuts of the selected frames, in frame order, with the whole selected Background list on."""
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
                        res = exp.cut(list(SAMPLE), DIRECTIONS[direction], RANGES_RANGE(direction), axes=axes,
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


def RANGES_RANGE(direction):
    lo, hi = RANGES[direction].split(':')
    return float(lo), float(hi)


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
