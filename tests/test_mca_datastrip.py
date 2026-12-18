"""#738 Task 3 (B1a; the owner's spec of 2026-12-17): the MCA tab's Data strip, views.mcadatastrip.McaDataStrip, above
every MCA sub-tab: the element ticks, the normalisation, the calibration, the MCA's own monitor rule and the absorber
model. Its values are the presets' strip.* rows in their stored form (lss_core.fitcore.pinned: from file or pinned).
Seven-element data is synthetic (tests/synthetic/mca_elements.py, through test_gui_mca_elements' helpers), written
under tmp_path."""
import pytest

import sweep
from lss_core import preferences as prefs_store
from lss_core.fitcore import pinned, presets
from test_gui_mca_elements import _boxes, _open, _spec


@pytest.fixture
def strip(qapp, recorder):
    from views.mcadatastrip import McaDataStrip
    s = McaDataStrip()
    yield s
    s.deleteLater()


def _spy(signal):
    got = []
    signal.connect(lambda *a: got.append(a))
    return got


# ---- the strip alone -----------------------------------------------------------------------------------------------

def _built():
    """The strip's rows the strip shows: those with no ``status`` (the plan's rule for a rows test). A row with a
    status waits for something before it has a control: ``strip.align`` (#766, aligning the elements before the sum)
    waits for the owner's choice of where the shifts come from and for the window's wiring, and then joins the strip
    as a greyed control first."""
    return tuple(o for o in presets.rows(tab='strip') if o.status is None)


@pytest.mark.gui
def test_the_strip_alone_starts_at_the_built_in_presets_values(strip):
    today = {o.path.split('.', 1)[1]: o.default for o in _built()}
    assert strip.values() == today == dict(elements=pinned.FILE, normalise='Monc', calibration=pinned.FILE,
                                           monitor_rule=1)
    assert [b.objectName() for b in strip.elementBoxes] == ['mcaElement%dCheckBox' % k for k in range(1, 8)]
    for name in ('mcaNormComboBox', 'mcaCalibCheckBox', 'mcaCalibConLineEdit', 'mcaCalibLinLineEdit',
                 'mcaCalibQuaLineEdit', 'mcaMonitorRuleComboBox', 'mcaAbsorbersLabel'):
        assert strip.findChild(object, name) is not None, name
    allowed = next(o.allowed for o in presets.OPTIONS if o.path == 'strip.normalise')
    assert [strip.norm.itemText(k) for k in range(strip.norm.count())] == list(allowed)


@pytest.mark.gui
def test_set_values_round_trips_every_row_and_emits_once(strip):
    changed, chosen = _spy(strip.changed), _spy(strip.elementsChosen)
    d = dict(elements=pinned.pinned('1,3'), normalise='Mond',
             calibration=pinned.pinned('-12.5, 10.01, 0.0001', detector_id='7-element Vortex'), monitor_rule=3)
    strip.set_values(d)
    assert strip.values() == d
    assert len(changed) == 1 and chosen == [([1, 3],)]
    assert [b.isChecked() for b in strip.elementBoxes] == [k in (1, 3) for k in range(1, 8)]
    assert not strip.calibCheck.isChecked() and all(f.isEnabled() for f in strip.calibFields)
    strip.set_values(d)                       # the same values again: nothing changed, nothing said
    assert len(changed) == 1
    strip.set_values(dict(elements=pinned.FILE, calibration=pinned.FILE))
    v = strip.values()
    assert v['elements'] == pinned.FILE and v['calibration'] == pinned.FILE and v['normalise'] == 'Mond'
    assert not any(f.isEnabled() for f in strip.calibFields)


@pytest.mark.gui
def test_every_row_a_preset_may_hold_is_a_key_of_the_strip(strip):
    rows = _built()
    assert sorted(o.path.split('.', 1)[1] for o in rows) == sorted(strip.values())
    for o in rows:
        other = presets.example_other_value(o)
        if o.path == 'strip.calibration':     # the example is a bare '1'; a calibration is three numbers
            other = pinned.pinned('0, 10, 0')
        key = o.path.split('.', 1)[1]
        strip.set_values({key: other})
        assert strip.values()[key] == other, o.path


@pytest.mark.gui
def test_a_bad_value_is_refused_with_a_reason(strip):
    with pytest.raises(ValueError, match='normalise'):
        strip.set_values(dict(normalise='Mone'))
    with pytest.raises(ValueError, match='monitor rule'):
        strip.set_values(dict(monitor_rule=7))
    with pytest.raises(ValueError, match='three numbers'):
        strip.set_values(dict(calibration=pinned.pinned('1, 2')))


@pytest.mark.gui
def test_a_tick_pins_the_elements_and_all_puts_them_back_on_the_file(strip):
    chosen = _spy(strip.elementsChosen)
    strip.elementBoxes[2].setChecked(False)
    assert strip.values()['elements'] == pinned.pinned('1,2,4,5,6,7')
    assert chosen[-1] == ([1, 2, 4, 5, 6, 7],)
    strip.centreButton.click()
    assert strip.values()['elements'] == pinned.pinned('1') and chosen[-1] == ([1],)
    strip.allButton.click()
    assert strip.values()['elements'] == pinned.FILE and chosen[-1] == ([],)
    assert all(b.isChecked() for b in strip.elementBoxes)


@pytest.mark.gui
def test_a_pinned_value_that_does_not_fit_the_file_is_said_and_kept(strip):
    strip.set_file_facts(pinned.FileFacts(elements_present=(1, 2, 3), detector_id='3-element'))
    assert strip.misfit.isHidden()
    assert not strip.elementBoxes[4].isEnabled()
    strip.set_values(dict(calibration=pinned.pinned('0, 10, 0', detector_id='7-element Vortex')))
    assert 'another detector' in strip.misfit.text() and not strip.misfit.isHidden()
    assert strip.values()['calibration']['detector_id'] == '7-element Vortex'   # kept as pinned, not re-stamped
    strip.calibFields[1].setText('10.5')
    strip.calibFields[1].editingFinished.emit()     # typed here: pinned on this detector
    assert strip.values()['calibration'] == pinned.pinned('0, 10.5, 0', detector_id='3-element')
    assert strip.misfit.isHidden()


@pytest.mark.gui
def test_the_absorbers_are_shown_with_a_link_to_preferences(strip):
    clicked = _spy(strip.absorbersClicked)
    strip.absorbers_text('the calibrated foils (File > Preferences)')
    assert 'calibrated foils' in strip.absorbers.text() and 'href' in strip.absorbers.text()
    strip.absorbers.linkActivated.emit('prefs')
    assert len(clicked) == 1


@pytest.mark.gui
def test_a_further_control_goes_before_the_rows_stretch(strip):
    from PyQt5.QtWidgets import QCheckBox
    b = QCheckBox('align', strip)
    strip.add_control(b)
    lay = strip._top
    assert lay.indexOf(b) == lay.count() - 2 and lay.itemAt(lay.count() - 1).spacerItem() is not None


# ---- the preference --------------------------------------------------------------------------------------------------

def test_the_mca_level_follows_the_windows_until_set():
    assert prefs_store.monitor_doubt_mca({'monitor_doubt': {}})['level'] == 1
    assert prefs_store.monitor_doubt_mca({'monitor_doubt': {'level': 2}})['level'] == 2
    p = {'monitor_doubt': {'level': 2, 'drift': 0.2}, 'monitor_doubt_mca': 0}
    s = prefs_store.monitor_doubt_mca(p)
    assert s['level'] == 0 and s['drift'] == 0.2           # the level its own, the thresholds the window's
    assert prefs_store.monitor_doubt(p)['level'] == 2      # every other technique: the window's
    for bad in (5, -1, True, '2'):
        assert prefs_store.monitor_doubt_mca({'monitor_doubt_mca': bad})['level'] == 1, bad


# ---- in the window ---------------------------------------------------------------------------------------------------

@pytest.mark.gui
def test_the_strip_sits_above_every_sub_tab_with_the_windows_own_widgets(window, qapp, tmp_path):
    w = _open(window, qapp, _spec(tmp_path), tmp_path)
    s = w.mcaDataStrip
    assert s.norm is w.ui.mcaNormComboBox and s.calibCheck is w.ui.mcaCalibCheckBox
    assert s.calibFields == [w.ui.mcaCalibConLineEdit, w.ui.mcaCalibLinLineEdit, w.ui.mcaCalibQuaLineEdit]
    box = w.findChild(object, 'mcaDataStripBox')
    lay = box.layout()
    assert lay.itemAt(0).widget() is s and lay.itemAt(1).widget() is w.mcaSubTabs
    assert w.mcaDataValues() == dict(elements=pinned.FILE, normalise='Monc', calibration=pinned.FILE,
                                     monitor_rule=prefs_store.monitor_doubt_mca(w.prefs)['level'])
    assert s.facts.elements_present == tuple(range(1, 8))
    assert 'absorbers' in s.absorbers.text()


@pytest.mark.gui
def test_the_ticks_show_with_the_per_element_fits_off_and_set_the_preferences_elements(window, qapp, tmp_path,
                                                                                      recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _open(window, qapp, _spec(tmp_path), tmp_path, on=False)
    assert all(b.isVisible() for b in _boxes(w))
    assert not w.mcaElementsRowWidget.isVisible()          # the view switches stay with the per-element fits
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [1] and w.mcaChannels() == [1]
    sweep._select_images(w, qapp, None)
    texts = [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    assert texts and all(t.endswith('ch 1') for t in texts)
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [] and w.mcaChannels() == []
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_mca_monitor_rule_is_kept_and_used_by_sum_all(window, qapp, tmp_path, recorder):
    w = _open(window, qapp, _spec(tmp_path), tmp_path)
    s = w.mcaDataStrip
    s.monitorRule.setCurrentIndex(s.monitorRule.findData(3))
    assert w.prefs['monitor_doubt_mca'] == 3
    assert prefs_store.monitor_doubt(w.prefs)['level'] == 1        # the window's rule unchanged
    w.mcaDoubtApply('Sum All')
    assert w.mcaDoubtJudged is not None and w.mcaDoubtJudged['level'] == 3
    assert recorder.exceptions == []
