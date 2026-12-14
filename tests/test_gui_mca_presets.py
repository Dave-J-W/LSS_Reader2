"""#636 (the spec of the MCA fit options as presets), task 3: the MCA tab's Fit options are a preset panel
(views/mcapresetpanel.py). A drop-down of the six built-ins and the user's own presets, Save / Rename / Delete,
four collapsible groups (Sum fit, Line, Background, This fit), components the reader cannot fit yet greyed with
the reason, and every edit applied at once as before. Since #640 (the reader's per-element default became the tail
shape with the scatter peak held) the default preset 'tail-scatter' can be fitted, and the window starts at it: its
sum fit is the window's old default, and its per-element fit is #640's default.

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


START = mcapresets.DEFAULT          # fittable since #640: untouched preferences start at it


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


def test_the_default_is_shown_and_fits_as_before(loaded, qapp, dataset, recorder):
    from lss_core import mcaelements_fit
    w = loaded
    assert mcapresets.fittable(mcapresets.built_in(mcapresets.DEFAULT))         # since #640
    assert w.mcaPresetBase == ('built-in', 'tail-scatter')
    assert mcapresets.same(w.mcaPreset, mcapresets.built_in('tail-scatter'))
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    extra = w.mcaPresetExtra()
    assert (extra['shape'], extra['scatter']) == (mcaelements_fit.DEFAULT_SHAPE, mcaelements_fit.DEFAULT_SCATTER)
    d = _panel(w)
    c = _combo(d)
    assert c.currentText() == _label('tail-scatter')
    assert not _find(d, 'QLabel', 'mcaPresetFallbackLabel').isVisibleTo(d)
    greyed = sorted(w2.objectName() for _, w2, _ in d._controls if not w2.isEnabled())
    assert greyed == ['mcaPresetDetectorComboBox']          # the rate blur is off: its detector greyed, nothing else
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
    """Task 3b: since #640 only the rate blur of the built-ins waits; tail-scatter-rate fits as tail-scatter."""
    w = window
    d = _panel(w)
    c = _combo(d)
    blur = _find(d, 'QCheckBox', 'mcaPreset_background_scatter_rate_blur')
    assert not blur.isChecked()
    c.setCurrentIndex(_index(c, _label('tail-scatter-rate')))
    assert not any('Discard' in m for m in recorder.messages)          # nothing was changed: nothing to ask
    assert w.mcaPresetBase == ('built-in', 'tail-scatter-rate')
    assert blur.isChecked() and blur.isEnabled() and mcapresets.WAITS in blur.toolTip()
    det = _find(d, 'QComboBox', 'mcaPresetDetectorComboBox')
    assert not det.isEnabled() and 'no rate law' in det.itemText(0)
    tail = _find(d, 'QCheckBox', 'mcaPreset_line_tail_on')
    held = _find(d, 'QComboBox', 'mcaPreset_line_tail_held')
    assert tail.isChecked() and tail.isEnabled() and mcapresets.WAITS not in tail.toolTip()
    assert held.isEnabled() and held.currentData() is True
    for name in ('on', 'elastic', 'compton'):
        box = _find(d, 'QCheckBox', 'mcaPreset_background_scatter_' + name)
        assert box.isChecked() and box.isEnabled() and mcapresets.WAITS not in box.toolTip()
    lab = _find(d, 'QLabel', 'mcaPresetFallbackLabel')
    assert lab.isVisibleTo(d) and 'rate blur' in lab.toolTip() and mcapresets.WAITS in lab.toolTip()
    extra = w.mcaPresetExtra()
    assert (extra['shape'], extra['scatter']) == ('tail', 'model')
    assert w.mcaFitOptions.background == 'quadratic' and w.prefs['mca_fit']['background'] == 'quadratic'
    assert w.prefs['mca_preset']['background']['scatter']['rate_blur'] is True
    blur.setChecked(False)                                  # the rate blur off: tail-scatter, as fitted
    assert mcapresets.same(w.mcaPreset, mcapresets.built_in('tail-scatter')) and not lab.isVisibleTo(d)
    assert not det.isEnabled()
    assert recorder.exceptions == []


def test_choosing_rung_1_reaches_the_per_element_fit(window, qapp, tmp_path, recorder):
    from test_gui_mca_elements import _open, _spec
    w = _open(window, qapp, _spec(tmp_path / 'm7'), tmp_path)
    d = _panel(w)
    c = _combo(d)
    c.setCurrentIndex(_index(c, _label('gauss')))
    extra = w.mcaPresetExtra()
    assert (extra['shape'], extra['scatter']) == ('gauss', 'none')
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (spectra, total, options) = seen[-1]
    assert name == 'fit_elements_job' and (options['shape'], options['scatter']) == ('gauss', 'none')
    assert w.mcaElementsData is not None and '; line:' not in w.mcaElementsData.method
    assert recorder.exceptions == []


def test_ticking_step_on_rung_1_marks_modified_and_fits_rung_2(window, recorder):
    """Fix round 1 had this show the fallback (the step waited); since #640 a held step is rung 2 ('gstep'), and a
    free one waits."""
    w = window
    d = _panel(w)
    c = _combo(d)
    c.setCurrentIndex(_index(c, _label('gauss')))
    step = _find(d, 'QCheckBox', 'mcaPreset_line_step_on')
    held = _find(d, 'QComboBox', 'mcaPreset_line_step_held')
    assert step.isEnabled() and not step.isChecked() and not held.isEnabled()        # off: what is under it greyed
    lab = _find(d, 'QLabel', 'mcaPresetFallbackLabel')
    assert not lab.isVisibleTo(d)
    step.setChecked(True)
    assert w.mcaPreset['line']['step']['on'] and w.prefs['mca_preset']['line']['step']['on']
    assert _combo(d).currentText() == _label('gauss') + ' (modified)'
    assert step.isEnabled() and held.isEnabled() and not lab.isVisibleTo(d)
    assert w.mcaPresetExtra()['shape'] == 'gstep'
    held.setCurrentIndex(held.findData(False))              # a free step waits for fitbench's presets
    assert lab.isVisibleTo(d) and mcapresets.WAITS in lab.toolTip() and mcapresets.WAITS in step.toolTip()
    assert held.isEnabled() and w.mcaPresetExtra()['shape'] == 'gauss'
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    step.setChecked(False)
    held.setCurrentIndex(held.findData(True))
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
    assert any("Discard the changes to '%s'?" % _label(START) in m for m in recorder.messages)
    assert npk.value() == 2 and c.currentText().endswith(' (modified)')
    recorder.question = QMessageBox.Yes
    c.activated.emit(c.currentIndex())
    assert npk.value() == 1 and w.mcaPreset['sum']['n_peaks'] == 1 and w.prefs['mca_fit']['n_peaks'] == 1
    assert c.currentText() == _label(START) and w.mcaPresetBase == ('built-in', START)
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
    assert w.mcaFitOptions.n_peaks == 2 and w.mcaPresetBase == ('built-in', START)
    _find(d, 'QSpinBox', 'cutFitNumberSpinBox').setValue(1)          # back as the preset holds it
    assert _combo(d).currentText() == _label(START)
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
    assert any("Discard the changes to '%s'?" % _label(START) in m for m in recorder.messages)
    assert w.mcaPresetBase == ('built-in', START) and c.currentIndex() == _index(c, _label(START) + ' (modified)')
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
    assert w.prefs['mca_presets'] == {} and w.mcaPresetBase == ('built-in', START)
    assert c.currentText() == _label(START) and npk.value() == 1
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
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope'] and w.mcaPresetBase == ('built-in', START)
    d = _panel(w)
    assert _combo(d).currentText() == _label(START) + ' (modified)'
    assert _find(d, 'QComboBox', 'cutFitBackgroundComboBox').currentText() == 'linear'
    assert recorder.exceptions == []
