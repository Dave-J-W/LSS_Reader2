"""MCA "Fit lines" keeps a recipe: scriptable and remade live (issue #145).

Before #145 a Fit lines result was saved without a recipe ("these
intensities came from peak fits"), so live updates could only mark it out
of date. Its recipe is now exp.fluorescence(...) followed by
flu.fit_lines(...) with the fit the window made."""
import os

import numpy as np
import pytest

import sweep
from lss_core import live, workbook
from lss_core.experiment import Experiment

pytestmark = pytest.mark.gui


def test_the_recipe_remakes_the_windows_rows(loaded, qapp, dataset, recorder, tmp_path):
    w = loaded
    w.prefs['auto_save'] = False
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    rows = np.asarray(w.mcaIntData, float)
    assert rows.shape[1] == 7
    recipe = w.recipe(w.fluorescenceScript)
    assert 'flu.fit_lines(peaks.FitOptions(' in recipe and 'exp.fluorescence(' in recipe
    call, res, used, pts = live.remake(recipe, w.mcaSumScript[0], Experiment(dataset))
    assert np.allclose(np.asarray(res.rows, float), rows, equal_nan=True, rtol=1e-9)   # the window's numbers
    kind, items = live.item_for(call, res, used)
    assert kind == 'fluorescence' and items[0]['columns'][-2:] == ['I_xeray', 'dI_xeray']
    assert items[0]['fits'] and items[0]['fits'][0][0].startswith('sum of')
    res.save(str(tmp_path / 'scripted'), x='qz')                                     # the files the window writes
    assert os.path.exists(str(tmp_path / 'scripted_flu.txt'))
    assert os.path.exists(str(tmp_path / 'scripted_flu_xeray.txt'))
    w.saveButtons['mca'].click()
    qapp.processEvents()
    row = workbook.Workbook(w.workbookPath()).results(kind='fluorescence')[-1]
    assert row['recipe'] and live.parse(row['recipe']).lines is not None             # saved with its recipe
    assert recorder.exceptions == []


def test_sum_all_keeps_its_plain_recipe(loaded, qapp, dataset, recorder):
    w = loaded
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    w.ui.mcaSumAllPushButton.click()                         # back to window sums: no fit in the recipe
    qapp.processEvents()
    assert 'fit_lines' not in w.recipe(w.fluorescenceScript)
    assert recorder.exceptions == []


def test_a_fit_chosen_from_the_conditions_remakes_the_same_rows(loaded, qapp, dataset, recorder, monkeypatch):
    """With the preference 'mca_fit_recommended' on, the recipe records what ran: the check of the sum's line and
    the table's error scale (fit_lines' credible and error_scale), so the remake gives the window's rows."""
    from lss_core.fitcore import fluorescence as fluo, xrf_conditions as xc
    cell = dict(cell='overall', levels={}, n_conditions=10, own=True, area_method='p1p3', error_method='p1p3',
                fallback=[], error_scale=1.5, reason='any conditions: a test table', error_reason='')
    table = dict(min_conditions=3, unknown=xc.UNKNOWN, axes=list(xc.AXES),
                 types={t: dict(cells=[cell]) for t in fluo.RECOMMEND_TYPES})
    real = fluo.fit_line_series_recommended
    monkeypatch.setattr(fluo, 'fit_line_series_recommended', lambda *a, **k: real(*a, rules=table, **k))
    w = loaded
    w.prefs['auto_save'] = False
    w.prefs['mca_fit_recommended'] = True
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert 'p1p3' in w.command and 'errors times 1.5' in w.command and "no check of the sum's line" in w.command
    assert w.mcaLinesFit['error_scale'] == 1.5 and w.mcaLinesFit['credible'] is False
    recipe = w.recipe(w.fluorescenceScript)
    assert 'credible=False' in recipe and 'error_scale=1.5' in recipe
    call, res, used, pts = live.remake(recipe, w.mcaSumScript[0], Experiment(dataset))
    assert np.allclose(np.asarray(res.rows, float), np.asarray(w.mcaIntData, float), equal_nan=True, rtol=1e-9)
    assert recorder.exceptions == []
