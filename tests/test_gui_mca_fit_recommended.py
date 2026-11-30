"""The preference "Choose the fit method from the conditions (experimental)" (fitbench phase 6, task 4): with it
on, Fit lines calls lss_core.fluorescence.fit_line_series_recommended and the fit list's tooltip says the method,
the conditions and why; with it off (the default), the rows are those of fit_line_series as before."""
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    return window


def _fit(w, qapp):
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    return [list(r) for r in w.mcaIntData], w.ui.mcaDataListWidget.toolTip(), w.command


def test_the_tooltip_shows_the_method(xf, qapp, recorder):
    w = xf
    assert w.prefs.get('mca_fit_recommended') is False
    off_rows, off_tip, off_cmd = _fit(w, qapp)
    assert 'chosen from the conditions' not in off_tip and 'chosen from the conditions' not in off_cmd
    w.prefs['mca_fit_recommended'] = True
    on_rows, on_tip, on_cmd = _fit(w, qapp)
    assert on_tip.startswith('Fit method chosen from the conditions (experimental):')
    assert 'Recognised:' in on_tip or "reader's fit as set ran" in on_tip
    assert 'the method chosen from the conditions (experimental)' in on_cmd
    assert len(on_rows) == len(off_rows)
    w.prefs['mca_fit_recommended'] = False             # off again: the tooltip and the rows as before
    again_rows, again_tip, _ = _fit(w, qapp)
    assert again_tip == off_tip
    assert repr(again_rows) == repr(off_rows)
    assert recorder.exceptions == []
