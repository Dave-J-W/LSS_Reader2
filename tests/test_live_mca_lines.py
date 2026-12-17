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


def test_fit_lines_passes_the_beam_and_the_recipe_keeps_it(loaded, qapp, dataset, recorder, monkeypatch):
    """#459: the window's Fit lines passes the beam energy (mcaBeamEnergy: #Energy, else the scan's wavelength), so
    that with the detector noise not set the noise is measured from the run's elastic peak; the command and the
    Messages pane say which noise was used, the recipe records the beam, and the remake gives the window's rows."""
    from lss_core.fitcore import fluorescence as fluo
    seen = {}
    real = fluo.fit_line_series

    def spy(*a, **k):
        seen.update(k)
        return real(*a, **k)

    monkeypatch.setattr(fluo, 'fit_line_series', spy)
    w = loaded
    w.prefs['auto_save'] = False
    sweep.state_mca_frames(w, qapp, dataset)
    beam, _ = w.mcaBeamEnergy()
    assert beam is not None
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert seen['beam_kev'] == beam and w.mcaLinesFit['beam_kev'] == beam
    assert 'detector noise' in w.command
    said = ' '.join(str(m) for m in recorder.messages)
    assert "noise measured from the elastic peak" in said or "width was not measured from the run" in said
    recipe = w.recipe(w.fluorescenceScript)
    assert 'beam_kev=%r' % beam in recipe
    call, res, used, pts = live.remake(recipe, w.mcaSumScript[0], Experiment(dataset))
    assert np.allclose(np.asarray(res.rows, float), np.asarray(w.mcaIntData, float), equal_nan=True, rtol=1e-9)
    assert res.lines['noise']['source'] in ('run', 'default') and \
        res.lines['noise']['kev'] == pytest.approx(w.mcaLinesFit['noise_used'], rel=1e-12)
    assert recorder.exceptions == []


def test_without_a_beam_fit_lines_is_as_before(loaded, qapp, dataset, recorder, monkeypatch):
    """#459: where neither #Energy nor a wavelength gives the beam, nothing is measured: no beam in the call or the
    recipe, and no words about the noise."""
    w = loaded
    w.prefs['auto_save'] = False
    sweep.state_mca_frames(w, qapp, dataset)
    monkeypatch.setattr(type(w), 'mcaBeamEnergy', lambda self, nums=None: (None, ''))
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaLinesFit['beam_kev'] is None and 'detector noise' not in w.command
    assert 'beam_kev' not in w.recipe(w.fluorescenceScript)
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


def test_a_recipe_with_its_preset_comment_parses_and_remakes(loaded, qapp, dataset, recorder):
    """#636: the recipe carries '# preset: <json>' before flu.fit_lines; ast drops the comment, so live.parse accepts
    it and the remake gives the window's rows."""
    from lss_core import mcapresets
    w = loaded
    w.prefs['auto_save'] = False
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    recipe = w.recipe(w.fluorescenceScript)
    comment = [t for t in recipe.splitlines() if t.startswith('# preset: {')]
    assert len(comment) == 1 and mcapresets.same(mcapresets.from_json(comment[0][len('# preset: '):]), w.mcaPreset)
    assert recipe.index('# preset:') < recipe.index('flu.fit_lines(')
    assert live.parse(recipe).lines is not None
    call, res, used, pts = live.remake(recipe, w.mcaSumScript[0], Experiment(dataset))
    assert np.allclose(np.asarray(res.rows, float), np.asarray(w.mcaIntData, float), equal_nan=True, rtol=1e-9)
    assert mcapresets.same(res.preset, w.mcaPreset)          # the remade fit names its preset, as saved
    assert res.preset_line().startswith('#preset: {')
    assert live.recipe_preset(recipe.replace('# preset: {', '# preset: {not json')) is None
    assert live.recipe_preset('flu = exp.fluorescence([1])') is None
    assert recorder.exceptions == []


def test_a_recipe_saved_with_a_schema_1_preset_remakes_the_same_rows(loaded, qapp, dataset, recorder):
    """#739 step 1: a recipe saved by 2.1.8 carries a preset of schema 1 (no fit section, version 1). It reads as
    'two-models' and 'sum', what the window still does, and remakes to the rows of the same recipe saved now, bit for
    bit."""
    import json
    from lss_core import mcapresets
    w = loaded
    w.prefs['auto_save'] = False
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    recipe = w.recipe(w.fluorescenceScript)
    line = [t for t in recipe.splitlines() if t.startswith('# preset: {')][0]
    p = json.loads(line[len('# preset: '):])
    assert p['meta']['version'] == 2 and p['fit'] == {'model': 'two-models', 'main': 'sum'}
    del p['fit']
    p['meta']['version'] = 1
    old = recipe.replace(line, '# preset: ' + json.dumps(p, sort_keys=True, separators=(',', ':')))
    assert '"fit"' not in old and '"version":1' in old
    assert live.recipe_preset(old) == live.recipe_preset(recipe)            # read as the same preset, schema 2
    _, now_res, _, _ = live.remake(recipe, w.mcaSumScript[0], Experiment(dataset))
    _, old_res, _, _ = live.remake(old, w.mcaSumScript[0], Experiment(dataset))
    assert np.array_equal(np.asarray(old_res.rows, float), np.asarray(now_res.rows, float), equal_nan=True)
    assert mcapresets.same(old_res.preset, w.mcaPreset)
    assert recorder.exceptions == []
