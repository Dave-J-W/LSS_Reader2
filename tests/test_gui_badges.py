"""State badges in the status bar (F85; owner, 2026-11-23, Q12): error model,
monitor normalisation and patch method, short labels with tooltips; a
three-mode preference (on, on when not default, off)."""
import pytest

pytestmark = pytest.mark.gui


def _shown(w):
    return {k: lab.text() for k, lab in w.badges.items() if lab.isVisibleTo(w)}


def test_badges_show_the_defaults(window, recorder):
    # budget x 1.12 since 2026-11-28; Monc with its gain correction since 2026-11-30 (the owner, #292)
    assert _shown(window) == {'errors': 'budget errors', 'norm': '/ Monc / gain', 'patch': 'joint patch'}
    assert 'fff1e0' not in window.badges['norm'].styleSheet()
    for lab in window.badges.values():
        assert lab.toolTip() and lab.parentWidget() is window.ui.statusBar
    assert recorder.exceptions == []


def test_badges_follow_the_settings(window, qapp, recorder):
    window.errorModeComboBox.setCurrentIndex(0)            # legacy (budget is the default since 2026-11-28)
    window.setErrorModel()
    window.syncNormMenu()
    window.normGainAction.trigger()                        # the gain correction off, in the badge's menu
    window.setPreference('ref_patch_method', 'legacy')
    qapp.processEvents()
    assert _shown(window) == {'errors': 'legacy errors', 'norm': '/ Monc', 'patch': 'legacy patch'}
    assert 'fff1e0' in window.badges['errors'].styleSheet()   # away from the default: amber
    assert 'fff1e0' in window.badges['norm'].styleSheet()
    window.normPhotonsAction.trigger()
    assert window.badges['norm'].text() == '/ Monc Photons' and window.monitorPhotons and window.monitorGain
    assert 'fff1e0' in window.badges['patch'].styleSheet()    # changed from the default: amber
    assert recorder.exceptions == []


def test_the_three_modes(window, qapp, recorder):
    window.setPreference('state_badges', 'when_not_default')
    assert _shown(window) == {}
    window.setPreference('ref_patch_method', 'legacy')
    assert _shown(window) == {'patch': 'legacy patch'}
    window.setPreference('state_badges', 'off')
    assert _shown(window) == {}
    d = window.buildPreferences()
    combo = d.prefBadgesComboBox
    combo.setCurrentIndex(combo.findData('on'))
    assert window.prefs['state_badges'] == 'on' and len(_shown(window)) == 3
    assert recorder.exceptions == []


def test_clicking_the_error_badge_opens_the_errors_pane(window, qapp, recorder):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    assert not window.errorDock.isVisible()
    QTest.mouseClick(window.badges['errors'], Qt.LeftButton)
    qapp.processEvents()
    assert window.errorDock.isVisible()
    assert recorder.exceptions == []


def test_the_norm_badge_opens_its_menu_on_any_tab(window, qapp, recorder):
    """#292 (the owner, 2026-11-30): the badge is the way to the normalisation options from anywhere: a menu
    where it sits (the tab stays), with the window-wide monitor and the SpecPlot's Normalize and per s."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    w = window
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    tab = w.ui.PlotWidget.currentWidget()
    QTest.mouseClick(w.badges['norm'], Qt.LeftButton)
    qapp.processEvents()
    assert w.normMenu in recorder.menus and w.ui.PlotWidget.currentWidget() is tab   # shown (the fixture closes it)
    acts = {a.objectName(): a for a in w.normMenu.actions() if a.objectName()}
    assert set(acts) == {'normMoncAction', 'normPhotonsAction', 'normGainAction', 'normSpecAction',
                         'normPerSecondAction'}
    assert all(a.toolTip() for a in acts.values()) and w.normMenu.toolTipsVisible()
    assert acts['normMoncAction'].isChecked() and acts['normGainAction'].isChecked()       # the defaults
    assert acts['normSpecAction'].isChecked() == w.ui.spNCheckBox.isChecked()
    acts['normSpecAction'].trigger()                                                        # SpecPlot from here
    assert w.ui.spNCheckBox.isChecked() == acts['normSpecAction'].isChecked()
    assert recorder.exceptions == []


def test_a_file_without_a_monc_gain_says_so_in_the_badge_only(window, qapp, recorder, tmp_path):
    """#292: the gain correction is on by default; a file that records no gain (older files, the synthetic ones)
    has nothing to correct: no message on screen, the monitor badge's tooltip says it (rule 9)."""
    import sweep
    import synth
    spec = synth.make_dataset(tmp_path / 'data')
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [0])
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.monitorGain and not w.fileRecordsGain()
    assert w.monitorGainFactor(1, 'Monc') == 1.0
    assert not any('Monc gain' in m for m in recorder.messages)
    assert 'records no Monc gain' in w.badges['norm'].toolTip()
    assert recorder.exceptions == []


def test_the_error_badge_tooltip_carries_the_models_current_numbers(window, qapp, recorder):
    """The hover shows the live model (sigma, counting scale, excess), not only its name; the pointer stays."""
    tip = window.badges['errors'].toolTip()
    short = tip.split('\n\n')[0]
    assert 'budget' in short and 'sigma 0.04 %' in short and 'x 1.08' in short and '0.135 %' in short
    assert len(short) < 150 and 'More in the Addendum' in tip
    window.countingScaleLineEdit.setText('1.2')
    window.excessFractionLineEdit.setText('0.5')
    window.setErrorModel()
    qapp.processEvents()
    short = window.badges['errors'].toolTip().split('\n\n')[0]
    assert 'x 1.2' in short and '+ 0.5 %' in short
    window.errorModeComboBox.setCurrentIndex(0)
    window.setErrorModel()
    assert 'legacy' in window.badges['errors'].toolTip().split('\n\n')[0]
    assert 'click for the monitor menu' in window.badges['norm'].toolTip()
    assert recorder.exceptions == []
