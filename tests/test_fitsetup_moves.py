"""The Fit setup sub-tab in the main window (#738 Task 5a): its place after Spectra, the Fit check still finding its
pages, every edit written through to the window's settings and shown back from them, the Experiment layout getting
the same values, and the lock while Fit lines runs (the owner's answer on #743, 2026-12-17: "Locked until it ends").

Synthetic data only (the XFNTR scan of tests/synth.py)."""
import copy

import numpy as np
import pytest

import sweep
import synth
from lss_core import mcapresets
from lss_core.fitcore import presets as P

pytestmark = pytest.mark.gui


def _open(window, qapp, tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText('5600:7200')
    return window


def test_fit_setup_is_the_second_sub_tab_and_the_fit_check_finds_its_pages(window, recorder):
    w = window
    assert w.mcaSubTabs.indexOf(w.mcaFitSetup) == 1 and w.mcaSubTabs.tabText(1) == 'Fit setup'
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    assert w.mcaCheckShown() is w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    assert w.mcaCheckShown() is None
    assert recorder.exceptions == []


def test_the_tab_shows_the_windows_preset_and_its_own_preferences(window, recorder):
    w = window
    t = w.mcaFitSetup
    assert mcapresets.changed_rows(w.mcaFitSetupPreset(), t.preset()) == []
    w.setPreference('mca_fit_data_weights', True)            # set elsewhere (the Preferences dialog's row)
    assert t.control('statistics.weights').value() == 'data' and t.presetName() == 'Custom'
    assert recorder.exceptions == []


@pytest.mark.parametrize('path, value, key, want', [
    ('statistics.weights', 'data', 'mca_fit_data_weights', True),
    ('statistics.recommend', True, 'mca_fit_recommended', True),
    ('beside.pymca', 'each', 'mca_pymca_each', True),
    ('code.legacy_dialog', True, 'mca_fit_legacy', True),
    ('checks.elements', False, 'mca_elements', False),
])
def test_tab_writes_through_to_the_shared_keys(window, recorder, path, value, key, want):
    w = window
    w.mcaFitSetup.control(path).set_value(value)
    assert w.prefs.get(key) is want
    assert P._leaf(w.prefs['mca_preset'], path) == value          # the preset kept holds it too
    assert recorder.exceptions == []


def test_a_preset_row_goes_through_the_windows_preset_and_the_pile_up_to_its_keys(window, recorder):
    w = window
    t = w.mcaFitSetup
    t.control('line.step.on').set_value(not t.control('line.step.on').value())
    assert w.mcaPreset['line']['step']['on'] is t.control('line.step.on').value()
    assert w.prefs['mca_preset']['line']['step']['on'] is t.control('line.step.on').value()
    t.control('corrections.pileup').set_value('off')
    t.control('corrections.tau_us').set_value(1.5)
    lo = w.prefs['mca_line_options']
    assert lo.get('pileup') is False and lo.get('pileup_tau_us') == 1.5
    assert recorder.exceptions == []


def test_choosing_a_preset_in_the_tab_is_the_windows_preset_and_sets_the_data_strip(window, recorder):
    w = window
    t = w.mcaFitSetup
    w.mcaDataStrip.norm.setCurrentIndex(w.mcaDataStrip.norm.findText('Monb'))
    i = t.presetCombo.findText(P.LABELS['gauss'])
    t.presetCombo.setCurrentIndex(i)
    t.presetCombo.activated.emit(i)
    assert w.mcaPresetBase == ('built-in', 'gauss') and t.presetName() == P.LABELS['gauss']
    assert w.mcaDataStrip.norm.currentText() == 'Monc'           # the preset sets the strip (the spec)
    assert recorder.exceptions == []


def test_experiment_layout_gets_the_tabs_values(window, recorder):
    from expgui import fluo
    w = window
    w.mcaFitSetup.control('statistics.weights').set_value('data')
    assert fluo.current_fit_settings(w.prefs)['poisson'] is False
    w.mcaFitSetup.control('statistics.weights').set_value('poisson')
    assert fluo.current_fit_settings(w.prefs)['poisson'] is True
    assert recorder.exceptions == []


def test_preferences_dialog_no_longer_shows_moved_settings(window, recorder):
    """#738 Task 5b (the plan's test): the settings the Fit setup sub-tab and the Data strip hold are not rows of the
    Preferences dialog any more; they stay preferences (NOT_IN_DIALOG says where each is set), and the dialog keeps
    its own."""
    import prefsdialog
    names = prefsdialog.setting_names()
    for k in ('mca_fit_data_weights', 'mca_fit_recommended', 'mca_elements', 'mca_channels',
              'mca_pymca_beside', 'mca_pymca_each', 'mca_fit_legacy'):
        where = prefsdialog.NOT_IN_DIALOG[k]
        assert k not in names and ('Fit setup' in where or 'Data strip' in where), k
    assert 'monitor_doubt' in names
    d = window.buildPreferences()
    for name in ('prefMcaElementsCheckBox', 'prefMcaFitLegacyCheckBox', 'prefMcaFitDataWeightsCheckBox',
                 'prefMcaPymcaCheckBox', 'prefMcaPymcaEachCheckBox', 'prefMcaFitRecommendedCheckBox',
                 'prefMcaChannel1CheckBox', 'prefMcaAllPushButton'):
        assert not hasattr(d, name) and d.findChild(object, name) is None, name
    window.setPreference('mca_fit_legacy', True)              # their effects stay (BEFORE_SAVE: the legacy buttons)
    assert window.mcaFitLinesPushButton.text() == 'Fit (legacy)'
    assert window.mcaFitSetup.control('code.legacy_dialog').value() is True
    window.setPreference('mca_fit_legacy', False)
    assert recorder.exceptions == []


def test_fit_options_shows_the_sub_tab_and_a_preset_saved_is_the_windows_base(window, recorder, monkeypatch):
    """#738 Task 5b: "Fit options..." brings the MCA tab and its Fit setup sub-tab forward (the panel went); a preset
    saved in the sub-tab is the window's base at once, its words go to the Messages pane, and the noise is set only by
    its own row (a preset chosen keeps the detector's, as the panel's rule was)."""
    from PyQt5.QtWidgets import QInputDialog
    w = window
    w.mcaFitOptionsPushButton.click()
    t = w.mcaFitSetup
    assert w.ui.PlotWidget.currentWidget() is w.ui.mcaTab and w.mcaSubTabs.currentWidget() is t
    t.control('line.step.on').set_value(False)
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('mine', True)))
    t._save()
    assert w.mcaPresetBase == ('user', 'mine') and t.presetName() == 'mine'
    assert w.prefs['mca_preset']['meta']['name'] == 'mine' and list(w.prefs['mca_presets']) == ['mine']
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('gauss', True)))
    t._save()                                                   # refused: said in the Messages pane
    assert any("built-in preset's name" in m for m in recorder.messages)
    t.control('sum.noise_kev').set_value(0.2)
    assert w.prefs['mca_line_options']['noise_set'] is True and t.presetName() == 'mine'
    assert recorder.exceptions == []


def test_the_lock_does_not_move_the_plots(window, qapp, tmp_path, recorder):
    """The Data strip sits above every sub-tab: its lock message must not change its height, or each Fit lines start
    and end would resize the Fit check's canvas and queue a full redraw (one landed between two Play steps, main's
    run after #784)."""
    w = _open(window, qapp, tmp_path)
    w.resize(1200, 900)
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    qapp.processEvents()
    cv = w.mcaCheckPages[0]['canvas']
    before = (w.mcaDataStrip.height(), cv.size())
    w.mcaFitLock(True)
    qapp.processEvents()
    assert (w.mcaDataStrip.height(), cv.size()) == before
    w.mcaFitLock(False)
    qapp.processEvents()
    assert (w.mcaDataStrip.height(), cv.size()) == before
    assert recorder.exceptions == []


def test_the_tab_and_the_strip_are_locked_while_fit_lines_runs(window, qapp, tmp_path, recorder, monkeypatch):
    """The owner's answer on #743: start a fit, the panel is greyed; stop it (or let it end), it is usable again."""
    import threading
    from PyQt5.QtCore import QTimer
    from lss_core.fitcore import fluorescence
    w = _open(window, qapp, tmp_path)
    t, s = w.mcaFitSetup, w.mcaDataStrip

    def slow(data, options, progress=None, **k):                # 60 s of steps unless stopped
        pause = threading.Event()
        progress.start(total=600)
        for _ in range(600):
            pause.wait(0.1)
            progress.step()
    monkeypatch.setattr(fluorescence, 'fit_line_series', slow)
    seen = []

    def press():
        seen.append((t.locked(), s.locked(), t.controlsBox.isEnabled(), s.norm.isEnabled(),
                     t.fitLinesButton.isEnabled(), t.fitLinesButton.text()))
        t.fitLinesButton.click()                                # Stop, from the sub-tab
    QTimer.singleShot(400, press)
    w.mcaFitLinesPushButton.click()
    assert seen == [(w.MCA_FIT_LOCKED, w.MCA_FIT_LOCKED, False, False, True, 'Stop fitting')]
    assert t.locked() is None and s.locked() is None and t.controlsBox.isEnabled() and s.norm.isEnabled()
    assert t.fitLinesButton.text() == 'Fit lines' == w.mcaFitLinesPushButton.text()
    monkeypatch.undo()
    w.mcaFitLinesPushButton.click()                             # a fit that ends by itself leaves them usable too
    assert t.locked() is None and s.locked() is None
    assert recorder.exceptions == []


# ---- the review of #738 Task 5b (one fix round): the sub-tab must never fit other than it says


def test_a_pinned_range_validate_refuses_never_reaches_the_fit(loaded, qapp, recorder, dataset):
    """A range of 0 to 9 keV is refused by the preset's rule (0 < low < high) and read as the file's; the fit took
    (0, 9) all the same, the Messages pane said "the file's", and the stale range came back as the file's
    suggestion. Now the fit and the preset agree: the window's own range, and the row shows from file."""
    from lss_core.fitcore import pinned
    w = loaded
    sweep.state_mca_frames(w, qapp, dataset)
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    c = t.control('window.range_kev')
    before = w.mcaFitOptions.x_range
    shown = [e.value() for e in c.editors]
    c.set_value(pinned.pinned([0.0, 9.0]))                      # pinned, and only the high end changed
    qapp.processEvents()
    assert pinned.mode(w.mcaPreset['window']['range_kev']) == 'file'
    assert w.mcaFitOptions.x_range == before                    # not (0, 9)
    assert (w.prefs.get('mca_fit') or {}).get('x_range') == (None if before is None else list(before))
    assert c.mode.currentIndex() == 0 and [e.value() for e in c.editors] == shown
    assert recorder.exceptions == []


def test_a_range_the_tab_pinned_goes_once_the_preset_says_from_file(window, recorder):
    """What is in force decides "was pinned": a range the sub-tab put on the window goes back to the window's own once
    the row reads from file, even where the preset in force was turned to from file elsewhere meanwhile."""
    from lss_core.fitcore import pinned
    w = window
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    t.control('window.range_kev').set_value(pinned.pinned([5.0, 8.0]))
    assert w.mcaFitOptions.x_range == pytest.approx((5.0, 8.0))
    p = copy.deepcopy(w.mcaPreset)                              # elsewhere: the preset turned to from file
    p['window']['range_kev'] = dict(pinned.FILE)
    w.mcaPresetApply(p)
    assert w.mcaFitOptions.x_range == pytest.approx((5.0, 8.0))  # the window kept it (a script's range stays)
    t.control('sum.n_peaks').set_value(t.control('sum.n_peaks').value() + 1)   # any edit in the sub-tab
    assert w.mcaFitOptions.x_range is None
    assert recorder.exceptions == []


def test_centres_that_are_not_numbers_are_the_files_in_both_fits(window, recorder):
    """Pinned centres that do not read as numbers: the per-element fit took the file's while the sum fit kept the
    centres before. Now both take the file's (the window's own: found by the fit), said once in the Messages pane."""
    from lss_core.fitcore import pinned
    w = window
    w.showMcaFitOptions()
    cen = w.mcaFitSetup.control('peaks.centres_kev')
    cen.set_value(pinned.pinned('6.4'))
    assert tuple(w.mcaFitOptions.centres) == pytest.approx((6.4,))
    recorder.messages.clear()
    cen.set_value(pinned.pinned('6.4 7.1'))
    assert tuple(w.mcaFitOptions.centres) == ()
    said = [m for m in recorder.messages if "'6.4 7.1' is not numbers; taken from the file" in m]
    assert len(said) == 1, recorder.messages
    assert recorder.exceptions == []


def test_rename_keeps_the_windows_settings_under_the_new_name(window, recorder, monkeypatch):
    """Rename put the stored copy back on the window, reverting a pinned range edited since Save (rows compared by
    mode, so not Custom). Now, as the panel did, the window's settings stay, under the new name."""
    from PyQt5.QtWidgets import QInputDialog
    from lss_core.fitcore import pinned
    w = window
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    t.control('window.range_kev').set_value(pinned.pinned([5.0, 8.0]))
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('Mine', True)))
    t.saveButton.click()
    t.control('window.range_kev').set_value(pinned.pinned([6.0, 9.0]))
    assert t.renameButton.isEnabled()
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('Yours', True)))
    t.renameButton.click()
    assert w.mcaPresetBase == ('user', 'Yours') and 'Mine' not in w.prefs['mca_presets']
    assert w.mcaFitOptions.x_range == pytest.approx((6.0, 9.0))
    assert pinned.value_of(w.mcaPreset['window']['range_kev']) == pytest.approx([6.0, 9.0])
    assert w.mcaPreset['meta']['name'] == 'Yours'
    assert pinned.value_of(w.prefs['mca_presets']['Yours']['window']['range_kev']) == pytest.approx([5.0, 8.0])
    assert recorder.exceptions == []


def test_save_offers_the_chosen_presets_name_and_delete_applies_once(window, recorder, monkeypatch):
    from PyQt5.QtWidgets import QInputDialog, QMessageBox
    w = window
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    asked = []
    def get_text(parent, title, label, mode=None, text='', *a, **k):
        asked.append(text)
        return 'Mine', True
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(get_text))
    t.saveButton.click()
    t.saveButton.click()                                        # Mine chosen: its name offered, as the panel did
    assert asked == ['', 'Mine']
    calls = []
    real = w.mcaPresetApply
    monkeypatch.setattr(w, 'mcaPresetApply', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    recorder.question = QMessageBox.Yes
    t.deleteButton.click()
    assert len(calls) == 1 and w.mcaPresetBase == ('built-in', mcapresets.start_id())
    assert recorder.exceptions == []


def test_an_unrelated_edit_keeps_values_finer_than_the_boxes_show(window, recorder):
    """The boxes show 4 decimals; an edit of another row wrote every number rounded (a half-width of 0.123456 keV,
    a script's 0.00015, tau 0.851234 us). As the panel did (fitfields.read), a value is kept exactly while its box
    still shows it."""
    import dataclasses
    w = window
    w.setPreference('mca_line_options', dict(w.mcaLineOptions(), pileup_tau_us=0.851234))
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['half_width_kev'] = 0.123456
    p['sum']['min_prominence'] = 3.123456
    p['line']['fwhm_bounds_kev'] = [0.031234, 0.5]
    w.mcaPresetApply(p)
    t.control('sum.n_peaks').set_value(t.control('sum.n_peaks').value() + 1)
    assert w.mcaFitOptions.window == 0.123456 and w.mcaFitOptions.min_prominence == 3.123456
    assert w.mcaPreset['line']['fwhm_bounds_kev'] == [0.031234, 0.5]
    assert w.prefs['mca_line_options']['pileup_tau_us'] == 0.851234
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, window=0.00015)     # a script's
    w.showMcaFitOptions()
    t.control('sum.n_peaks').set_value(t.control('sum.n_peaks').value() + 1)
    assert w.mcaFitOptions.window == 0.00015
    box = t.control('sum.half_width_kev').editors[0]            # a value typed is the box's
    box.setValue(0.25)
    assert w.mcaFitOptions.window == 0.25
    assert recorder.exceptions == []
