"""File > Preferences (owner, 2026-11-18): the calibrated foils on show and
their switch, and the Ref Patch known-ratio settings, kept between
sessions (lss_core.preferences; the tests use a temporary file)."""
import json
import os

import pytest

import sweep
from lss_core import absorbers, preferences


def _prefs_dialog(w, qapp):
    w.ui.actionPreferences.trigger()
    qapp.processEvents()
    d = w.preferencesDialog
    assert d.isVisible()
    return d


def test_dialog_shows_the_foils_with_tooltips(window, qapp, recorder):
    d = _prefs_dialog(window, qapp)
    t = d.prefFoilTable
    assert t.rowCount() == 6
    assert [t.item(k, 2).text() for k in range(6)] == ['%.1f' % v for v in absorbers.CAL_FOILS_UM]
    assert [t.item(k, 1).text() for k in range(6)] == ['50', '100', '200', '400', '800', '1600']
    assert [t.item(k, 3).text() for k in range(6)] == ['0.6', '0.5', '0.8', '0.6', '1.3', '1.3']
    assert '+/- 0.6 um run to run' in t.item(0, 2).toolTip()
    for widget in (d.prefCalibratedCheckBox, t, d.prefPatchAutoCheckBox, d.prefPatchThresholdSpinBox):
        assert widget.toolTip()
    from lss_core import addendum
    from views import addendumtip
    head = t.horizontalHeaderItem(3).toolTip()             # #719: the heading's short text points to the entry,
    assert head.startswith('Run-to-run spread' ) and head.endswith(       # which holds how the spread combines
        addendum.pointer(addendum.cached().entries['prefs.foil-table'], addendum.cached()))
    assert addendumtip.SEP in head and 'Qz >= 0.25' in addendum.cached().entries['prefs.foil-table'].text
    assert 'physics_notes' in addendum.cached().entries['prefs.foil-table'].text     # where the numbers come from
    assert d.prefCalibratedCheckBox.isChecked() and d.prefPatchAutoCheckBox.isChecked()
    assert d.prefPatchThresholdSpinBox.value() == 3.0
    assert recorder.exceptions == []


def test_the_dark_background_threshold_is_a_preference_of_the_error_model(window, qapp, recorder):
    # #448 (owner, 2026-12-04): 3 counts inclusive, so 3.5 by default; changing it remakes the error model
    w = window
    d = _prefs_dialog(w, qapp)
    assert d.prefLowBackgroundSpinBox.value() == 3.5 and d.prefLowBackgroundSpinBox.toolTip()
    assert w.errorModel.low_background == 3.5 and w.pilatus.errors is w.errorModel
    d.prefLowBackgroundSpinBox.setValue(1.0)
    assert w.errorModel.low_background == 1.0 and w.pilatus.errors is w.errorModel
    assert 'one count per box below 1 background counts' in w.errorModel.describe()
    with open(os.environ[preferences.ENV]) as f:
        assert json.load(f)['ref_low_background'] == 1.0
    assert preferences.load()['ref_low_background'] == 1.0
    assert recorder.exceptions == []


def test_settings_are_saved_and_read_back(window, qapp, recorder):
    d = _prefs_dialog(window, qapp)
    d.prefPatchThresholdSpinBox.setValue(5.5)
    d.prefPatchAutoCheckBox.setChecked(False)
    assert not d.prefPatchThresholdSpinBox.isEnabled()
    d.prefCalibratedCheckBox.setChecked(False)
    d.prefPatchMethodComboBox.setCurrentIndex(d.prefPatchMethodComboBox.findData('legacy'))
    with open(os.environ[preferences.ENV]) as f:
        stored = json.load(f)
    assert stored == {'calibrated_foils': False, 'patch_auto_known_ratio': False,
                      'patch_threshold_percent': 5.5, 'mca_channels': [],   # mca_channels: 2026-11-19
                      'mca_elements': True,                                 # per-element MCA fits on (#570, 2026-12-10)
                      'ref_patch_method': 'legacy',                         # 2026-11-22 (default 'joint')
                      'ref_patch_output': 'stitched',                       # the stitched output (owner, 2026-12-02, #379)
                      'ref_qoff_method': 'qres_qoff',                           # Qoff fitted with the resolution (#864)
                      'rrf_resolution': False,                              # R_F with resolution off (#864)
                      'ref_low_background': 3.5,                            # +1 count per box below 3.5 (#448)
                      'live_on_open': True,                                 # Live on when a file opens (#434)
                      'map_display': 'fast',                                # maps drawn fast on screen (#415)
                      'map_export': 'smooth',                               # ...and smooth in saved figures
                      'plot_line_weight': '2.0',                            # the 1D plots' line weight (2026-12-09)
                      'patch_foil_prior': True,                             # the foil prior on (owner, 2026-12-02, #395)
                      'patch_between_scans': True,                          # the between-scan step error on (#520, 2026-12-08)
                      'pilatus_ff_legacy': False,                           # PILATUS3 flat field exact (#390)
                      'ref_keep_saturated': False,                          # saturated points out of Ref Patch (#388)
                      # fitting options and saving (owner, 2026-11-21)
                      'peak_fit': {}, 'mca_fit': {'background': 'quadratic', 'n_peaks': 1}, 'save_asks_note': True, 'auto_save': True, 'live_interval_s': 5.0, 'burn': {},
                      'monitor_doubt': {},                                  # the monitor rule's settings, the defaults (#601)
                      'restore_workbook_settings': True,                   # #145: reopening restores a file's settings (2026-11-27)
                      'export_orso': True, 'orso_owner_name': '', 'orso_owner_affiliation': '',   # F25, #148 (2026-11-27)
                      'select_whole_series': True,
                      'sum_all_legacy_average': False, 'gisaxs_raw_counts': False,   # per Monc, ΣN/ΣM (F91, 2026-11-23)
                      'repeats_legacy_average': False,                                # repeats as ΣN/ΣM (F81, 2026-11-23)
                      'ngui': False,                                        # the ngui prototype, off (F82, 2026-11-23)
                      'panes_shown': [],                                    # D59: no pane shown by default (2026-11-23)
                      'state_badges': 'on',                                 # F85 badges shown (2026-11-23)
                      'mca_fit_legacy': False, 'burn_legacy_tab': False,    # F86 Reduction options (2026-11-23)
                      'mca_pymca_beside': False,                            # PyMca beside Fit lines, off (owner, 2026-11-29)
                      'mca_pymca_each': False,                              # its fit: the series step by default (owner, 2026-11-29)
                      'mca_fit_recommended': False,                         # the method from the conditions, off (#485, #488)
                      'pil_display': {},                                    # F88 sticky frames display (2026-11-24)
                      'mca_fit_data_weights': False,                        # F90 P1 the default; data weights legacy (2026-11-24)
                      'mca_line_options': {'width': 'auto', 'noise_kev': 0.12, 'strip_escape': True},   # F90 P2, P3; F110; #344
                      'fit_residuals': False,                               # F74 residual panels hidden (2026-11-24)
                      'plot_options': {},                                   # F112 no tab's plot options set (2026-11-26)
                      'export_folder': '',                                  # F105: no export folder yet (2026-11-25)
                      'export_all_formats': ['ref', 'rrf', 'txt'],          # #287: File > Export all's ticks (2026-12-01)
                      'mca_range': '0:100000', 'mca_split': [],               # the MCA Range and split, kept (2026-12-01)
                      'splitter_sizes': {},                                 # the tabs' splitters, none dragged (#585)
                      'worker_processes': True,                             # the burn's frames on worker processes (#424, 2026-12-03)
                      'timeline_dose': False,                               # kept at a restart since #465 plan 3
                      'burn_estimator_2026_11_28': False,                   # the burn options' mark (#143), kept
                      'gid_background_patch': True,                         # GID patches in the background (06_gid.md)
                      'export_legacy': False,                               # Export's "+ legacy" (#372), kept
                      'expgui_scan_selector': False,                        # the layout's every-scan list hidden (#595)
                      'expgui_series_selector': False}                      # the Data dock shows the old scan list
    assert preferences.load() == stored
    assert recorder.exceptions == []


def test_calibrated_foils_at_10_kev_and_the_switch(loaded, qapp, recorder):
    """Synthetic data are at 1.24 A (10.00 keV): "from E" now gives the
    calibrated foils ("cal"); with the preference off, 1.4247 as before."""
    w = loaded
    sweep._select_scans(w, qapp, [0])
    assert w.ui.AbsFacLineEdit.text() == 'cal'
    assert w.absorberModel() == absorbers.calibrated(10.0)
    assert 'calibrated foils at 10.00 keV' in w.ui.AbsFacLineEdit.toolTip()   # said in the tooltip, not a message
    d = _prefs_dialog(w, qapp)
    d.prefCalibratedCheckBox.setChecked(False)
    qapp.processEvents()
    assert w.ui.AbsFacLineEdit.text() == '1.4247' and w.absorberModel() == 1.4247
    d.prefCalibratedCheckBox.setChecked(True)
    qapp.processEvents()
    assert w.ui.AbsFacLineEdit.text() == 'cal'
    w.absFacEnergyCheckBox.setChecked(False)              # typed value replaces the foils
    assert w.ui.AbsFacLineEdit.text() == '1.4247' and w.absorberModel() == 1.4247
    assert recorder.exceptions == []


PREF_CONTROLS = (
    'prefCalibratedCheckBox', 'prefFoilTable', 'prefFoilRangeLabel', 'prefPatchAutoCheckBox',
    'prefPatchThresholdSpinBox', 'prefPatchFoilPriorCheckBox', 'prefPatchBetweenScansCheckBox',
    'prefPatchMethodComboBox', 'prefPatchOutputComboBox', 'prefLowBackgroundSpinBox',
    'prefOrsoNameLineEdit', 'prefOrsoAffiliationLineEdit', 'prefMapDisplayComboBox',
    'prefMapExportComboBox', 'prefClosePushButton',
)   # the element ticks, All and Centre went to the MCA tab's Data strip (#738 Task 5b; the owner's spec)


def test_the_dialog_is_three_columns_wide_rather_than_tall(window, qapp, recorder):
    # #479 (owner, 2026-12-06: "too tall, make 3 column layout to widen it"): fits a 1080 px screen
    from PyQt5.QtWidgets import QGroupBox, QWidget
    d = _prefs_dialog(window, qapp)
    hint = d.prefContent.sizeHint()                             # what the three columns ask for
    assert hint.width() < 1900 and hint.height() < 1000 and hint.width() > hint.height()
    assert d.sizeHint().height() < 1000 and d.sizeHint().width() > d.sizeHint().height()
    screen = qapp.primaryScreen().availableGeometry()           # never larger than the screen: it scrolls instead
    assert d.width() <= screen.width() and d.height() <= screen.height()
    for name in PREF_CONTROLS:                                  # none renamed or lost
        assert d.findChild(QWidget, name) is not None, name
    groups = {g.title(): g for g in d.findChildren(QGroupBox)}
    assert len(groups) == 9     # Monitor doubt (#601) added one; the Fluorescence detector group went in #738 Task 5b
    xs = sorted({g.mapTo(d.prefContent, g.rect().topLeft()).x() for g in groups.values()})
    assert len(xs) == 3                                         # three columns
    close = d.findChild(QWidget, 'prefClosePushButton')
    scroll = d.findChild(QWidget, 'prefScrollArea')
    assert close.mapTo(d, close.rect().topLeft()).y() >= scroll.geometry().bottom()      # Close below them
    widest = max(g.sizeHint().width() for g in groups.values())
    assert widest < 650                                         # a long sentence wraps, it does not widen a column
    assert recorder.exceptions == []


def _focus_differs(box, qapp):
    """Whether ``box`` (shown alone) looks different with the keyboard focus than without. The styles draw the focus
    frame only after a keyboard focus change, which offscreen windows never record by themselves, so it is set here;
    a lone box takes the focus when shown, so "without" is after clearFocus()."""
    from PyQt5.QtCore import Qt
    box.resize(box.sizeHint())
    box.show()
    qapp.processEvents()
    box.setAttribute(Qt.WA_KeyboardFocusChange, True)       # after show(), which clears it
    box.setFocus(Qt.TabFocusReason)
    qapp.processEvents()
    had = box.hasFocus()
    focused = box.grab().toImage()
    box.clearFocus()
    qapp.processEvents()
    got = had, box.grab().toImage() != focused
    box.close()
    box.deleteLater()
    return got


def test_a_wrapped_check_box_shows_its_keyboard_focus(window, qapp, recorder):
    """#479's WrappingCheckBox draws its own text, so it must also draw the focus frame QCheckBox draws round it."""
    from PyQt5.QtWidgets import QCheckBox
    from mainwindow import WrappingCheckBox
    text = 'A long sentence that wraps over two or three lines in a narrow preferences column'
    assert _focus_differs(QCheckBox(text), qapp) == (True, True)         # the control: Qt's own box shows it here
    assert _focus_differs(WrappingCheckBox(text), qapp) == (True, True)
    assert recorder.exceptions == []


def test_the_pilatus3_reading_redraws_the_experiment_windows_raw_frame(window, recorder, monkeypatch):
    """#465 plan 2 (Task 8's review, M7): a change of the PILATUS3 reading preference sets images.FLAT_FIELD_EXACT
    and has the Experiment layouts window's raw page read its frame again at once (RawPage.reading_changed)."""
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', images.FLAT_FIELD_EXACT)
    calls = []

    class Raw:
        def reading_changed(self):
            calls.append(images.FLAT_FIELD_EXACT)

    class Experiment:
        pages = {('reflectivity', 'raw'): Raw()}
    window.experimentLayoutsWindow = Experiment()
    legacy = bool(window.prefs.get('pilatus_ff_legacy', False))
    window.setPreference('pilatus_ff_legacy', not legacy)
    assert calls == [legacy] and images.FLAT_FIELD_EXACT == legacy
    window.setPreference('pilatus_ff_legacy', not legacy)      # the same value: nothing again
    assert calls == [legacy]
    window.experimentLayoutsWindow = None
    window.setPreference('pilatus_ff_legacy', legacy)          # no Experiment window: no error
    assert images.FLAT_FIELD_EXACT == (not legacy) and calls == [legacy]
    assert recorder.exceptions == []


def test_a_preference_acts_before_or_after_it_is_saved_as_before(window, recorder, monkeypatch):
    """#465 plan 3: setPreference's effects moved into prefsdialog run where they ran: the badges before the
    preferences file is written, the absorbers after it; an unchanged value does nothing."""
    order = []
    real = preferences.save
    monkeypatch.setattr(preferences, 'save', lambda p: order.append('save') or real(p))
    monkeypatch.setattr(window, 'updateBadges', lambda: order.append('badges'))
    monkeypatch.setattr(window, 'absFacFromEnergy', lambda: order.append('absorbers'))
    window.setPreference('state_badges', 'off')
    window.setPreference('calibrated_foils', not window.prefs['calibrated_foils'])
    assert order == ['badges', 'save', 'save', 'absorbers']
    window.setPreference('state_badges', 'off')                 # the same value: nothing again
    assert order == ['badges', 'save', 'save', 'absorbers']
    assert any(m.startswith('Absorbers: ') for m in recorder.messages)
    assert recorder.exceptions == []


ACTS = {    # key -> (a value unlike the default, 'before' or 'after' the preferences file is written)
    'ref_patch_method': ('legacy', 'before'), 'state_badges': ('off', 'before'),
    'ref_low_background': (1.5, 'before'), 'mca_fit_legacy': (True, 'before'),
    'pilatus_ff_legacy': (True, 'before'), 'worker_processes': (False, 'before'),
    'burn_legacy_tab': (True, 'before'), 'calibrated_foils': (False, 'after'), 'mca_channels': ([1], 'after'),
    'plot_line_weight': ('1.6', 'after'), 'mca_elements': (False, 'after')}


@pytest.mark.parametrize('key', sorted(ACTS))
def test_each_effect_runs_on_its_side_of_the_save(key, window, recorder, monkeypatch):
    """#465 plan 3: every key of prefsdialog's BEFORE_SAVE and AFTER_SAVE acts where setPreference acted, seen
    through the window method (or module) its effect calls."""
    from types import SimpleNamespace

    import prefsdialog
    from lss_core import images, procpool
    assert set(ACTS) == set(prefsdialog.BEFORE_SAVE) | set(prefsdialog.AFTER_SAVE)
    order = []
    effect = lambda *a, **k: order.append('effect')                  # noqa: E731
    real_save, real_notify = preferences.save, window.notify
    monkeypatch.setattr(preferences, 'save', lambda p: order.append('save') or real_save(p))
    for name in ('updateBadges', 'setErrorModel', 'applyMcaFitMode', 'absFacFromEnergy', 'redrawDataPlots'):
        monkeypatch.setattr(window, name, effect)
    monkeypatch.setattr(window, 'applyPlotWeight', lambda: None)       # the global weight is not changed by this test
    monkeypatch.setattr(window, 'errorFields', getattr(window, 'errorFields', None), raising=False)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', images.FLAT_FIELD_EXACT)
    monkeypatch.setattr(window, 'experimentLayoutsWindow',
                        SimpleNamespace(pages={('reflectivity', 'raw'): SimpleNamespace(reading_changed=effect)}),
                        raising=False)
    monkeypatch.setattr(procpool, 'start', effect)
    monkeypatch.setattr(procpool, 'stop', effect)
    monkeypatch.setattr(window, 'uipdburn', SimpleNamespace(burnTabWidget=SimpleNamespace(setTabVisible=effect)),
                        raising=False)
    monkeypatch.setattr(window, 'notify', lambda text, *a, **k: (
        effect() if text.startswith('Fluorescence detector: ') else None) or real_notify(text, *a, **k))
    value, side = ACTS[key]
    assert window.prefs[key] != value
    window.setPreference(key, value)
    assert order == (['effect', 'save'] if side == 'before' else ['save', 'effect'])
    assert (key in prefsdialog.BEFORE_SAVE) == (side == 'before')
    window.setPreference(key, value)                                  # the same value: nothing again
    assert len(order) == 2
    assert recorder.exceptions == []


def test_what_acts_at_once_is_in_two_tables():
    import prefsdialog
    assert set(prefsdialog.BEFORE_SAVE) == {'ref_patch_method', 'state_badges', 'ref_low_background',
                                            'mca_fit_legacy', 'pilatus_ff_legacy', 'worker_processes',
                                            'burn_legacy_tab'}
    assert set(prefsdialog.AFTER_SAVE) == {'calibrated_foils', 'mca_channels', 'mca_elements', 'plot_line_weight'}
    assert set(prefsdialog.BEFORE_SAVE) | set(prefsdialog.AFTER_SAVE) <= set(preferences.DEFAULTS)


def test_the_monitor_doubt_preference(window, qapp, recorder):
    """#601 (owner, 2026-12-12: "level 2 as default, with global preference settable (thresholds, thresholds used)";
    level 1 the default since 2026-12-15, the owner's menu): the Level combo shows level 1 and writes the preference
    monitor_doubt; the small dialog's tests and thresholds
    (per cent) are written on OK; lss_core.monitordoubt.Settings reads what is stored."""
    from lss_core import monitordoubt as md
    d = _prefs_dialog(window, qapp)
    combo = d.prefMonitorDoubtLevelComboBox
    assert combo.currentData() == 1 and combo.toolTip() and d.prefMonitorDoubtTestsPushButton.toolTip()
    combo.setCurrentIndex(combo.findData(3))
    with open(os.environ[preferences.ENV]) as f:
        stored = json.load(f)['monitor_doubt']
    assert md.Settings.from_prefs(stored).level == 3 and md.as_settings(window.prefs['monitor_doubt']).level == 3
    import prefsdialog
    written = {}
    dlg = prefsdialog._monitor_doubt_dialog(window, d, lambda **kw: written.update(kw))   # returns at once in tests
    dlg.boxes['spike'].setChecked(False)
    dlg.spins['ratio_step'].setValue(5.0)
    dlg.accept()
    assert 'spike' not in written['tests'] and written['ratio_step'] == pytest.approx(0.05)
    assert all(b.toolTip() for b in dlg.boxes.values()) and all(s.toolTip() for s in dlg.spins.values())
    assert recorder.exceptions == []
