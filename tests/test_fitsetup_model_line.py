"""The Fit setup sub-tab's model line after Fit lines (#738, the MCA Fit setup rebuild; its manual's fix round): it
names the model as the run resolved it (``mcapresets.model_line`` of the run's ``presets.PresetOptions``), after the
sum and again after the per-element fit, with the elements' part as their fit used it; a file opened afresh says "no
fit yet". Synthetic data only (the XFNTR series and the seven-element file of test_fitlines_window)."""
import copy

import pytest

from lss_core import mcapresets

NO_FIT = mcapresets.model_line(None)


@pytest.mark.gui
def test_the_model_line_names_the_sum_fit_after_fit_lines(window, qapp, tmp_path, recorder):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    tab = w.mcaFitSetup
    assert tab.modelLabel.text() == NO_FIT
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    text = tab.modelLabel.text()
    assert text != NO_FIT
    assert text.startswith('Model: two-models; main result: sum.') and 'Sum: gaussian peaks on' in text
    assert 'Each element' not in text                            # one element: no per-element fit ran
    assert 'beam energies are not known' not in text             # the beam is known (10 keV): not the plan's word
    assert 'scatter' not in text.split('Sum: ')[1]                # no elements' part: their scatter words unsaid (#824)
    w.openSpecFile(fname=w.specFileName)                         # a file opened afresh: no fit with it yet
    qapp.processEvents()
    assert tab.modelLabel.text() == NO_FIT


@pytest.mark.gui
def test_the_model_line_after_the_elements_says_why_combined_was_not_the_main(window, qapp, tmp_path, recorder):
    """Combined asked on a one-element file: the run's words (the main result is the sum's, and why) are on the line,
    as the run resolved them, not as the controls ask."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': 'two-models', 'main': 'combined'}
    w.mcaPresetApply(p)
    w.mcaFitLines()
    qapp.processEvents()
    text = w.mcaFitSetup.modelLabel.text()
    assert text.startswith('Model: two-models; main result: combined.')
    assert "Combined asked, but no element was fitted, so the sum's fit is the scan's" in text
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_model_line_names_each_elements_model_after_the_per_element_fit(window, qapp, tmp_path, recorder):
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert w.mcaElementsData is not None
    text = w.mcaFitSetup.modelLabel.text()
    assert text.startswith('Model: two-models;') and 'Each element: ' in text
    assert 'beam energies are not known' not in text             # the elements' gate decides the scatter, not the plan
    each = next(p for p in text.split('. ') if p.startswith('Each element: '))
    assert 'no scatter held: the scatter peak is not held under the line (no point of the scan is below' in each
    assert 'Not as asked' not in text                            # the gate's note in the elements' part only (#824)
