"""#636 (the spec of the MCA fit options as presets), task 3: the MCA tab's Fit options are a preset panel
(views/mcapresetpanel.py). A drop-down of the six built-ins and the user's own presets, Save / Rename / Delete,
four collapsible groups (Sum fit, Line, Background, This fit), components the reader cannot fit yet greyed with
the reason, and every edit applied at once as before. Before fitbench's presets are synced the default preset
cannot be fitted, so the window starts at today's fit (built-in 'gauss') and fits exactly as before.

Public or synthetic data only: the synthetic SPEC file of the ``loaded`` fixture, and the synthetic seven-element
file of tests/test_gui_mca_elements.py."""
import copy

import pytest

import sweep
from lss_core import fitlines, mcapresets, preferences

pytestmark = pytest.mark.gui


def _panel(w):
    w.showMcaFitOptions()
    return w.mcaFitDialog


def _find(d, kind, name):
    from PyQt5 import QtWidgets
    got = d.findChild(getattr(QtWidgets, kind), name)
    assert got is not None, name
    return got


def _combo(d):
    return _find(d, 'QComboBox', 'mcaPresetComboBox')


def _index(combo, text):
    i = combo.findText(text)
    assert i >= 0, text
    return i


def _label(pid):
    return mcapresets.label(mcapresets.built_in(pid), False)


def test_the_panel_lists_built_ins_then_user_presets(window, recorder):
    from PyQt5.QtCore import Qt
    w = window
    store = {}
    for name in ('beta', 'Alpha', 'gamma'):
        store, words = mcapresets.save_user(store, name, mcapresets.built_in('gauss'))
        assert words is None
    store['beta']['meta']['note'] = 'my own note'
    w.prefs['mca_presets'] = store
    d = _panel(w)
    c = _combo(d)
    n = len(mcapresets.BUILT_IN)
    assert n == 6
    assert [c.itemText(i) for i in range(n)] == [mcapresets.label(p, False) for p in mcapresets.BUILT_IN]
    assert c.itemData(n, Qt.AccessibleDescriptionRole) == 'separator'
    assert [c.itemText(i) for i in range(n + 1, c.count())] == ['Alpha', 'beta', 'gamma']
    for i, p in enumerate(mcapresets.BUILT_IN):
        assert c.itemData(i, Qt.ToolTipRole) == mcapresets.BUILT_IN_TIPS[p['meta']['id']]
    assert c.itemData(_index(c, 'beta'), Qt.ToolTipRole) == 'my own note'
    assert c.toolTip()
    # one element in the file (none open here): the per-element groups start folded
    assert not _find(d, 'QWidget', 'mcaPresetLineGroup').isExpanded()
    assert not _find(d, 'QWidget', 'mcaPresetBackgroundGroup').isExpanded()
    assert _find(d, 'QWidget', 'mcaPresetSumGroup').isExpanded()
    assert _find(d, 'QWidget', 'mcaPresetThisFitGroup').isExpanded()
    assert recorder.exceptions == []


def test_today_is_shown_and_fits_as_before(loaded, qapp, dataset, recorder):
    w = loaded
    assert not mcapresets.fittable(mcapresets.built_in(mcapresets.DEFAULT))     # before fitbench's sync
    assert w.mcaPresetBase == ('built-in', 'gauss')
    assert mcapresets.same(w.mcaPreset, mcapresets.built_in('gauss'))
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    d = _panel(w)
    c = _combo(d)
    assert c.currentText() == _label('gauss')
    assert not _find(d, 'QLabel', 'mcaPresetFallbackLabel').isVisibleTo(d)
    sweep.state_mca_frames(w, qapp, dataset)
    d.cutFitNowPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert len(w.mcaIntData) == 2
    assert w.command.startswith('Flu Fit lines') and 'gaussian on quadratic background' in w.command
    assert "fitted as today's fit" not in w.command
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    assert w.prefs['mca_fit'] == dict(fitlines.peaks.options_to_dict(fitlines.DEFAULT_OPTIONS), x_units='keV')
    assert w.prefs['mca_line_options'] == dict(preferences.DEFAULTS['mca_line_options'], noise_set=False)
    command, rows = w.command, [list(r) for r in w.mcaIntData]
    # the same fit from the options as they were before presets (the window's defaults), by Fit lines: the same
    # command, word for word (no preset words before task 4), and the same numbers
    w.mcaFitOptions = fitlines.DEFAULT_OPTIONS
    w.prefs['mca_line_options'] = dict(preferences.DEFAULTS['mca_line_options'])
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.command == command
    assert [list(r) for r in w.mcaIntData] == rows
    assert recorder.exceptions == []


def test_choosing_a_built_in_fills_the_controls_and_greys_what_waits(window, recorder):
    w = window
    d = _panel(w)
    c = _combo(d)
    tail = _find(d, 'QCheckBox', 'mcaPreset_line_tail_on')
    assert not tail.isChecked()
    c.setCurrentIndex(_index(c, _label('tail')))
    assert not any('Discard' in m for m in recorder.messages)          # nothing was changed: nothing to ask
    assert w.mcaPresetBase == ('built-in', 'tail')
    # the plan's test 3 said "checked and disabled"; the controller's ruling (fix round 1): the on ticks stay
    # enabled with the reason in the tooltip, and what sits under them is greyed
    assert tail.isChecked() and tail.isEnabled() and mcapresets.WAITS in tail.toolTip()
    step = _find(d, 'QCheckBox', 'mcaPreset_line_step_on')
    assert step.isChecked() and step.isEnabled()
    held = _find(d, 'QComboBox', 'mcaPreset_line_tail_held')
    assert not held.isEnabled() and held.currentData() is True and mcapresets.WAITS in held.toolTip()
    lab = _find(d, 'QLabel', 'mcaPresetFallbackLabel')
    assert lab.isVisibleTo(d) and mcapresets.WAITS in lab.toolTip()
    assert w.mcaFitOptions.background == 'quadratic'
    assert w.prefs['mca_preset']['line']['tail']['on'] is True
    assert w.prefs['mca_fit']['background'] == 'quadratic'
    c.setCurrentIndex(_index(c, _label('gauss-scatter')))
    on = _find(d, 'QCheckBox', 'mcaPreset_background_scatter_on')
    assert on.isChecked() and on.isEnabled() and mcapresets.WAITS in on.toolTip()
    for name in ('elastic', 'compton'):
        box = _find(d, 'QCheckBox', 'mcaPreset_background_scatter_' + name)
        assert box.isChecked() and not box.isEnabled() and mcapresets.WAITS in box.toolTip()
    det = _find(d, 'QComboBox', 'mcaPresetDetectorComboBox')
    assert not det.isEnabled() and 'no rate law' in det.itemText(0)
    assert recorder.exceptions == []


def test_ticking_step_on_today_marks_modified_and_shows_the_fallback(window, recorder):
    w = window
    d = _panel(w)
    step = _find(d, 'QCheckBox', 'mcaPreset_line_step_on')
    held = _find(d, 'QComboBox', 'mcaPreset_line_step_held')
    assert step.isEnabled() and not step.isChecked() and not held.isEnabled()        # off: what is under it greyed
    lab = _find(d, 'QLabel', 'mcaPresetFallbackLabel')
    assert not lab.isVisibleTo(d)
    step.setChecked(True)
    assert w.mcaPreset['line']['step']['on'] and w.prefs['mca_preset']['line']['step']['on']
    assert _combo(d).currentText() == _label('gauss') + ' (modified)'
    assert lab.isVisibleTo(d) and mcapresets.WAITS in lab.toolTip() and mcapresets.WAITS in step.toolTip()
    assert step.isEnabled() and not held.isEnabled()
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS                       # fitted as today's
    step.setChecked(False)
    assert _combo(d).currentText() == _label('gauss') and not lab.isVisibleTo(d)
    assert recorder.exceptions == []


def test_typing_a_decimal_keeps_what_is_typed(window, qapp, recorder):
    """Review round 1: each keystroke applied the options and the refresh set every field again, so "1.5" became 1
    and "0.105" became 0.000 keV, and was saved. After the panel's own edit no field is set."""
    from PyQt5.QtTest import QTest
    w = window
    d = _panel(w)
    qapp.processEvents()

    def type_in(name, text):
        box = _find(d, 'QDoubleSpinBox', name)
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, text)
        qapp.processEvents()
        return box
    assert type_in('mcaFitNoiseSpinBox', '0.105').value() == pytest.approx(0.105)
    assert w.prefs['mca_line_options']['noise_kev'] == pytest.approx(0.105)
    assert w.prefs['mca_line_options']['noise_set'] is True
    assert type_in('cutFitWindowSpinBox', '1.5').value() == pytest.approx(1.5)                   # eV on show
    assert w.prefs['mca_fit']['window'] == pytest.approx(0.0015) and w.mcaFitOptions.window == pytest.approx(0.0015)
    assert w.prefs['mca_preset']['sum']['half_width_kev'] == pytest.approx(0.0015)
    assert type_in('mcaPreset_line_pull_centre_ev', '7.5').value() == pytest.approx(7.5)
    assert w.prefs['mca_preset']['line']['pull_centre_ev'] == pytest.approx(7.5)
    assert w.mcaPresetExtra()['prior_kev'][0] == pytest.approx(0.0075)
    assert _combo(d).currentText().endswith(' (modified)')
    w.showMcaFitOptions()                                       # shown again: the full refresh shows the same
    assert _find(d, 'QDoubleSpinBox', 'mcaFitNoiseSpinBox').value() == pytest.approx(0.105)
    assert _find(d, 'QDoubleSpinBox', 'cutFitWindowSpinBox').value() == pytest.approx(1.5)
    assert recorder.exceptions == []


def test_choosing_the_modified_preset_again_reverts_it(window, recorder):
    from PyQt5.QtWidgets import QMessageBox
    w = window
    d = _panel(w)
    c = _combo(d)
    npk = _find(d, 'QSpinBox', 'cutFitNumberSpinBox')
    npk.setValue(2)
    recorder.question = None                                # No: the changes stay
    c.activated.emit(c.currentIndex())
    assert any("Discard the changes to '%s'?" % _label('gauss') in m for m in recorder.messages)
    assert npk.value() == 2 and c.currentText().endswith(' (modified)')
    recorder.question = QMessageBox.Yes
    c.activated.emit(c.currentIndex())
    assert npk.value() == 1 and w.mcaPreset['sum']['n_peaks'] == 1 and w.prefs['mca_fit']['n_peaks'] == 1
    assert c.currentText() == _label('gauss') and w.mcaPresetBase == ('built-in', 'gauss')
    recorder.messages.clear()
    c.activated.emit(c.currentIndex())                      # unchanged: nothing to ask
    assert not any('Discard' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_a_set_of_terms_no_name_holds_survives_a_sync(window, recorder):
    import dataclasses
    w = window
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['terms'] = ['slope']
    w.mcaPresetApply(p)
    assert w.mcaFitOptions.background == 'quadratic'
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, n_peaks=2)      # set elsewhere (a script, a restore)
    d = _panel(w)
    assert w.mcaPreset['sum']['terms'] == ['slope'] and w.mcaPreset['sum']['n_peaks'] == 2
    assert _find(d, 'QComboBox', 'cutFitBackgroundComboBox').currentText() == 'custom terms'
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, background='linear')
    w.showMcaFitOptions()
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope']
    assert recorder.exceptions == []


def test_an_edit_marks_modified_and_writes_the_preferences(window, recorder):
    w = window
    d = _panel(w)
    _find(d, 'QSpinBox', 'cutFitNumberSpinBox').setValue(2)
    assert _combo(d).currentText().endswith(' (modified)')
    assert w.prefs['mca_fit']['n_peaks'] == 2
    assert w.prefs['mca_preset']['sum']['n_peaks'] == 2
    assert w.mcaFitOptions.n_peaks == 2 and w.mcaPresetBase == ('built-in', 'gauss')
    _find(d, 'QSpinBox', 'cutFitNumberSpinBox').setValue(1)          # back as the preset holds it
    assert _combo(d).currentText() == _label('gauss')
    assert recorder.exceptions == []


def test_choosing_another_preset_with_changes_asks_first(window, recorder):
    from PyQt5.QtWidgets import QMessageBox
    w = window
    d = _panel(w)
    c = _combo(d)
    npk = _find(d, 'QSpinBox', 'cutFitNumberSpinBox')
    npk.setValue(2)
    recorder.question = None                               # No
    c.setCurrentIndex(_index(c, _label('tail')))
    assert any("Discard the changes to '%s'?" % _label('gauss') in m for m in recorder.messages)
    assert w.mcaPresetBase == ('built-in', 'gauss') and c.currentIndex() == 0
    assert c.currentText().endswith(' (modified)')
    assert npk.value() == 2 and w.mcaPreset['sum']['n_peaks'] == 2
    recorder.question = QMessageBox.Yes
    c.setCurrentIndex(_index(c, _label('tail')))
    assert w.mcaPresetBase == ('built-in', 'tail') and w.mcaPreset['line']['tail']['on']
    assert w.mcaPreset['sum']['n_peaks'] == 1 and npk.value() == 1
    assert c.currentText() == _label('tail')
    assert recorder.exceptions == []


def test_save_rename_delete(window, recorder, monkeypatch):
    from PyQt5.QtWidgets import QInputDialog, QMessageBox

    def name(text):
        monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: (text, True)))
    w = window
    d = _panel(w)
    c = _combo(d)
    save = _find(d, 'QPushButton', 'mcaPresetSavePushButton')
    rename = _find(d, 'QPushButton', 'mcaPresetRenamePushButton')
    delete = _find(d, 'QPushButton', 'mcaPresetDeletePushButton')
    assert not rename.isEnabled() and not delete.isEnabled()          # a built-in is the base
    npk = _find(d, 'QSpinBox', 'cutFitNumberSpinBox')
    npk.setValue(2)
    name('Mine')
    save.click()
    store = w.prefs['mca_presets']
    assert list(store) == ['Mine'] and store['Mine']['meta']['kind'] == 'user'
    assert store['Mine']['meta']['name'] == 'Mine' and store['Mine']['sum']['n_peaks'] == 2
    n = len(mcapresets.BUILT_IN)
    assert [c.itemText(i) for i in range(n + 1, c.count())] == ['Mine']
    assert c.currentText() == 'Mine' and w.mcaPresetBase == ('user', 'Mine')
    assert rename.isEnabled() and delete.isEnabled()
    recorder.messages.clear()
    name('gauss')                                           # a built-in's name: refused, nothing saved
    save.click()
    assert any("built-in preset's name" in m for m in recorder.messages)
    assert list(w.prefs['mca_presets']) == ['Mine'] and w.mcaPresetBase == ('user', 'Mine')
    npk.setValue(3)
    assert c.currentText() == 'Mine (modified)'
    recorder.question = None
    name('mine')                                            # the same name in another case: asked, No
    save.click()
    assert any("Replace the preset 'Mine'?" in m for m in recorder.messages)
    assert w.prefs['mca_presets']['Mine']['sum']['n_peaks'] == 2
    name('Yours')
    rename.click()
    assert list(w.prefs['mca_presets']) == ['Yours'] and w.mcaPresetBase == ('user', 'Yours')
    assert w.prefs['mca_presets']['Yours']['meta']['name'] == 'Yours'
    assert c.currentText() == 'Yours (modified)' and c.findText('Mine') < 0
    recorder.question = QMessageBox.Yes
    delete.click()
    assert any("Delete the preset 'Yours'?" in m for m in recorder.messages)
    assert w.prefs['mca_presets'] == {} and w.mcaPresetBase == ('built-in', 'gauss')
    assert c.currentText() == _label('gauss') and npk.value() == 1
    assert not rename.isEnabled() and not delete.isEnabled()
    assert recorder.exceptions == []


def test_term_ticks_and_the_legacy_combo_agree(window, recorder):
    w = window
    d = _panel(w)
    bg = _find(d, 'QComboBox', 'cutFitBackgroundComboBox')
    ticks = {t: _find(d, 'QCheckBox', 'mcaPreset_sum_terms_' + t) for t in mcapresets.TERMS}
    assert [t for t in mcapresets.TERMS if ticks[t].isChecked()] == ['constant', 'slope', 'curvature']
    ticks['curvature'].setChecked(False)
    assert bg.currentText() == 'linear' and w.mcaFitOptions.background == 'linear'
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope']
    ticks['constant'].setChecked(False)
    assert bg.currentText() == 'custom terms' and not bg.isEnabled()
    assert mcapresets.WAITS in ticks['constant'].toolTip() and ticks['constant'].isEnabled()
    assert w.mcaFitOptions.background == 'quadratic'          # fitted as today's until the sync
    assert w.mcaPreset['sum']['terms'] == ['slope']
    assert _find(d, 'QLabel', 'mcaPresetFallbackLabel').isVisibleTo(d)
    ticks['constant'].setChecked(True)
    assert bg.currentText() == 'linear' and bg.isEnabled()
    assert mcapresets.WAITS not in ticks['constant'].toolTip()
    bg.setCurrentText('cubic')                              # the legacy name sets the ticks
    assert all(ticks[t].isChecked() for t in mcapresets.TERMS)
    assert w.mcaPreset['sum']['terms'] == list(mcapresets.TERMS) and w.mcaFitOptions.background == 'cubic'
    assert recorder.exceptions == []


def test_the_per_element_extras_reach_the_fit(window, qapp, tmp_path, recorder):
    from test_gui_mca_elements import _open, _spec
    w = _open(window, qapp, _spec(tmp_path / 'm7'), tmp_path)
    assert w.mcaElementsViewOn()
    d = _panel(w)
    assert _find(d, 'QWidget', 'mcaPresetLineGroup').isExpanded()     # several elements: unfolded
    assert _find(d, 'QWidget', 'mcaPresetBackgroundGroup').isExpanded()
    assert w.mcaPresetExtra()['background'] == 'own'
    src = _find(d, 'QComboBox', 'mcaPreset_background_source')
    src.setCurrentIndex(src.findData('scale'))
    assert w.mcaPreset['background']['source'] == 'scale' and w.mcaPresetExtra()['background'] == 'scale'
    assert w.prefs['mca_preset']['background']['source'] == 'scale'
    assert 'Unused' in _find(d, 'QCheckBox', 'mcaPreset_background_terms_constant').toolTip()
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (spectra, total, options) = seen[-1]
    assert name == 'fit_elements_job' and options['background'] == 'scale'
    assert w.mcaElementsData is not None and 'scale' in w.mcaElementsCommand()
    assert recorder.exceptions == []


def test_the_panel_is_docked_and_shows_eV(window, qapp, recorder):
    w = window
    d = _panel(w)
    qapp.processEvents()
    assert w.docks['mcafit'].isVisible() and d.isVisible() and d.objectName() == 'mcaFitDialog'
    assert w.docks['mcafit'].windowTitle() == 'Fluorescence line fit options'
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['half_width_kev'] = 0.4
    p['sum']['fixed_fwhm_kev'] = 0.15
    p['line']['fwhm_bounds_kev'] = [0.04, 0.3]
    w.mcaPresetApply(p)
    win = _find(d, 'QDoubleSpinBox', 'cutFitWindowSpinBox')
    assert win.value() == pytest.approx(400.0)
    assert _find(d, 'QDoubleSpinBox', 'cutFitFwhmSpinBox').value() == pytest.approx(150.0)
    assert _find(d, 'QDoubleSpinBox', 'mcaPreset_line_fwhm_bounds_kev_lo').value() == pytest.approx(40.0)
    assert _find(d, 'QDoubleSpinBox', 'mcaPreset_line_fwhm_bounds_kev_hi').value() == pytest.approx(300.0)
    form = win.parentWidget().layout()
    assert 'eV' in form.labelForField(win).text()
    assert w.mcaFitOptions.window == pytest.approx(0.4) and w.prefs['mca_fit']['window'] == pytest.approx(0.4)
    win.setValue(500.0)
    assert w.mcaPreset['sum']['half_width_kev'] == pytest.approx(0.5) and w.mcaFitOptions.window == pytest.approx(0.5)
    assert w.mcaPreset['line']['fwhm_bounds_kev'] == [0.04, 0.3]               # untouched fields keep their keV
    d.cutFitCentresLineEdit.setText('6400')
    d.cutFitCentresLineEdit.editingFinished.emit()
    assert w.mcaFitOptions.centres == pytest.approx((6.4,)) and 'centres' not in w.prefs['mca_preset']['sum']
    for name in ('mcaPreset_line_pull_centre_ev', 'mcaPreset_background_source', 'mcaPresetSavePushButton',
                 'cutFitWindowSpinBox', 'mcaFitNoiseSpinBox'):
        assert d.findChild(object, name).toolTip(), name
    assert recorder.exceptions == []


def test_a_restored_workbook_option_shows_as_modified(window, recorder):
    w = window
    section = dict(fitlines.peaks.options_to_dict(fitlines.peaks.FitOptions(background='linear', n_peaks=1)),
                   x_units='keV')
    assert w.applySetting('mca_fit', 'background', 'linear', section)
    assert w.mcaFitOptions.background == 'linear'
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope'] and w.mcaPresetBase == ('built-in', 'gauss')
    d = _panel(w)
    assert _combo(d).currentText() == _label('gauss') + ' (modified)'
    assert _find(d, 'QComboBox', 'cutFitBackgroundComboBox').currentText() == 'linear'
    assert recorder.exceptions == []
