"""#421: the pile-up correction's rows and what they do to Fit lines in the main window. Until #738 Task 5b they were a
row of the Fit options panel (views/mcapresetpanel.py: a box ticked as the next Fit lines corrects, tau, its error and
"Automatic"); since then they are the Fit setup sub-tab's Corrections part: Pile-up auto / on / off, tau and its
error, and a line saying whether the next Fit lines corrects the files in hand. On by default ('auto') for the
seven-element Xspress3X: such a file is corrected, a user's "off" is kept as False, "auto" goes back to the default
(the panel's Automatic button), and a typed tau is the one used. The
corrected rows are the core's (lss_core.fitlines.pileup_for, FluorescenceResult.apply_pileup's factors); the export
writes the factors apart in _flu_pileup.txt. No statistic is computed in the GUI: the tests compare with the core.

Synthetic data only: the seven-element file of tests/test_fitlines_window.py, and the one-detector file of the
``loaded`` fixture."""
import numpy as np
import pytest

import sweep
from lss_core import fitlines

pytestmark = pytest.mark.gui


def _panel(w):
    """The Fit setup sub-tab, brought forward by "Fit options..." (the panel's place until #738 Task 5b)."""
    w.showMcaFitOptions()
    return w.mcaFitSetup


def _corrected(t):
    """What the Corrections part says of the files in hand: True where the next Fit lines corrects them."""
    return t.pileupWantedLabel.property('wanted')


def _seven(window, qapp, tmp_path, elements=False):
    """The seven-element file open, every scan and frame selected, the line's range typed; the per-element preference
    ``elements`` (the correction's rates are read whatever it is)."""
    from test_fitlines_window import EL_RANGE, _elements_spec
    spec = _elements_spec(tmp_path)
    w = window
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', elements)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    qapp.processEvents()
    return w


def _fit(w, qapp):
    w.mcaFitLines()
    qapp.processEvents()
    return np.array([list(r)[:7] for r in w.mcaIntData], float)


def test_the_box_is_ticked_for_the_seven_element_file(window, qapp, tmp_path, recorder):
    w = _seven(window, qapp, tmp_path)
    d = _panel(w)
    st = w.mcaPileupState()
    assert st['mode'] == 'auto' and st['wanted'] and st['tau'] is None
    assert _corrected(d) is True and d.control('corrections.pileup').value() == 'auto'
    assert d.control('corrections.tau_us').value() == 0.0 and d.control('corrections.pileup').toolTip()
    assert 'corrects these files' in d.pileupWantedLabel.text() and d.pileupWantedLabel.toolTip()
    assert 'pileup' not in (w.prefs.get('mca_line_options') or {})          # the default writes nothing
    assert recorder.exceptions == []


def test_the_box_is_unticked_for_another_detector(loaded, qapp, recorder):
    """The ``loaded`` file's MCA is one detector, not the Xspress3X: 'auto' leaves it as it is."""
    w = loaded
    sweep._select_scans(w, qapp, None)
    qapp.processEvents()
    d = _panel(w)
    assert w.mcaPileupState()['mode'] == 'auto' and not w.mcaPileupState()['wanted']
    assert _corrected(d) is False and 'not corrected' in d.pileupWantedLabel.text()
    assert recorder.exceptions == []


def test_fit_lines_rows_are_the_core_s_corrected_rows(window, qapp, tmp_path, recorder):
    """Ticked (the default) against unticked on the same spectra: I and dI times the core's factor per spectrum,
    the factors of fitlines.pileup_for on the window's per-element rates; the command says so."""
    w = _seven(window, qapp, tmp_path)
    on = _fit(w, qapp)
    cmd_on = str(w.command)
    pu, _words = fitlines.pileup_for(w.mcaPileupEnts(sorted(w.mcaRateSpectra)), w.mcaLineOptions(),
                                     list(w.mcaChannels()) or None)
    assert pu is not None and w.mcaLinePileup is not None
    np.testing.assert_allclose(w.mcaLinePileup.sum_factor, pu.sum_factor, rtol=1e-12)
    d = _panel(w)
    d.control('corrections.pileup').set_value('off')                       # the user's untick
    assert w.prefs['mca_line_options']['pileup'] is False and _corrected(d) is False
    off = _fit(w, qapp)
    assert 'pile-up corrected' in cmd_on and 'pile-up corrected' not in str(w.command)
    assert w.mcaLinePileup is None
    f = np.asarray(pu.sum_factor, float)
    assert np.all(f > 1.0)
    np.testing.assert_allclose(on[:, 3], off[:, 3] * f, rtol=1e-9)
    np.testing.assert_allclose(on[:, :3], off[:, :3])
    assert recorder.exceptions == []


def test_an_untick_is_kept_and_automatic_resets_it(window, qapp, tmp_path, recorder):
    w = _seven(window, qapp, tmp_path)
    d = _panel(w)
    d.control('corrections.pileup').set_value('off')
    assert w.prefs['mca_line_options']['pileup'] is False and d.control('corrections.pileup').value() == 'off'
    w.mcaRebuildSpectra()                                                   # the same file again: still off
    qapp.processEvents()
    assert _corrected(d) is False and w.mcaPileupState()['mode'] is False
    assert d.control('corrections.pileup').value() == 'off'
    d.control('corrections.pileup').set_value('auto')                      # the panel's "Automatic"
    assert 'pileup' not in w.prefs['mca_line_options'] and _corrected(d) is True
    assert d.control('corrections.pileup').value() == 'auto'
    assert recorder.exceptions == []


def test_a_typed_tau_is_the_one_used(window, qapp, tmp_path, recorder):
    w = _seven(window, qapp, tmp_path)
    d = _panel(w)
    sigma = d.control('corrections.sigma_tau_us')
    assert not sigma.isEnabled()                                            # with the detector's tau: greyed
    d.control('corrections.tau_us').set_value(1.2)
    assert w.prefs['mca_line_options']['pileup_tau_us'] == pytest.approx(1.2) and sigma.isEnabled()
    sigma.set_value(0.05)
    assert w.prefs['mca_line_options']['pileup_sigma_tau_us'] == pytest.approx(0.05)
    _fit(w, qapp)
    pu = w.mcaLinePileup
    assert pu is not None and pu.tau_s == pytest.approx(1.2e-6) and pu.sigma_tau_s == pytest.approx(0.05e-6)
    d.control('corrections.tau_us').set_value(0.0)                          # 0 is the detector's: the key goes
    assert 'pileup_tau_us' not in w.prefs['mca_line_options'] and not sigma.isEnabled()
    assert recorder.exceptions == []


def test_the_export_writes_the_factors_apart(window, qapp, tmp_path, recorder):
    w = _seven(window, qapp, tmp_path)
    rows = _fit(w, qapp)
    pu = w.mcaLinePileup
    w.ui.mcaXAxisComboBox.setCurrentIndex(0)
    recorder.save_name = str(tmp_path / 'pu')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    path = tmp_path / 'pu_flu_pileup.txt'
    assert path.exists()
    lines = path.read_text(encoding='utf-8').splitlines()
    assert lines[0].startswith('#') and 'tau 0.85' in lines[1] and lines[2] == '#frame\tF\tsigma_F\tI_err_from_tau'
    got = np.array([[float(v) for v in ln.split('\t')] for ln in lines[3:]])
    assert len(got) == len(rows)
    np.testing.assert_allclose(got[:, 0], rows[:, 0])
    np.testing.assert_allclose(got[:, 1], pu.sum_factor, rtol=1e-7)
    np.testing.assert_allclose(got[:, 3], rows[:, 3] * got[:, 2] / got[:, 1], rtol=1e-5)
    assert recorder.exceptions == []


def test_the_rates_do_not_need_the_per_element_preference(window, qapp, tmp_path, recorder):
    """The preference off (per-element views and fits off): the sum is still corrected, from the same rates."""
    w = _seven(window, qapp, tmp_path, elements=False)
    assert w.mcaRateSpectra and w.mcaElementSpectra == {}
    off_pref = _fit(w, qapp)
    assert w.mcaLinePileup is not None
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    on_pref = _fit(w, qapp)
    np.testing.assert_allclose(on_pref[:, 3], off_pref[:, 3], rtol=1e-9)
    assert recorder.exceptions == []
