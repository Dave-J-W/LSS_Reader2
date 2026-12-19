"""The Fit setup's Checks and output rows "Fit check partner" (``checks.partner_ev``) and "Merge window"
(``checks.merge_fraction``) act (#738, the MCA Fit setup rebuild; its manual's fix round): the first sets the Fit
check's partner box, the second the share of the Qz grid step the Merge window proposes. At their defaults (300 eV,
0.1) nothing changes: the box reads 300 and the window is ``fluorescence.default_merge_window``'s, to the bit.
Synthetic data only (the XFNTR series of test_fitlines_window)."""
import pytest

from lss_core.fitcore import fluorescence


def _partner(w):
    return w.mcaCheckPages[0]['half'].value()


def _merge_text(w, qapp):
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)                       # Qz: the axis with a grid step
    qapp.processEvents()
    w.mcaIntMergeDia()
    text = w.uimcamerge.resLineEdit.text()
    w.mcaMergeDiaClose()
    return text


@pytest.mark.gui
def test_the_defaults_change_nothing(window, qapp, tmp_path, recorder):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    assert w.mcaPreset['checks']['partner_ev'] == 300.0 and w.mcaPreset['checks']['merge_fraction'] == 0.1
    assert _partner(w) == 300.0
    w.ui.mcaSumAllPushButton.click()
    qapp.processEvents()
    want = fluorescence.default_merge_window(w.mcaIntData, 'qz')
    assert want > 0 and _merge_text(w, qapp) == '%.6g' % want
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_rows_set_the_partner_box_and_the_merge_window(window, qapp, tmp_path, recorder):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    tab = w.mcaFitSetup
    tab.control('checks.partner_ev').set_value(500.0)              # an edit in the sub-tab, as the user makes it
    qapp.processEvents()
    assert w.mcaPreset['checks']['partner_ev'] == 500.0
    assert _partner(w) == 500.0
    tab.control('checks.merge_fraction').set_value(0.25)
    qapp.processEvents()
    w.ui.mcaSumAllPushButton.click()
    qapp.processEvents()
    step = fluorescence.grid_step([r[1] for r in w.mcaIntData])
    assert step > 0 and _merge_text(w, qapp) == '%.6g' % (0.25 * step)
    tab.control('checks.partner_ev').set_value(300.0)              # back to the default: the box follows
    qapp.processEvents()
    assert _partner(w) == 300.0
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_partner_typed_in_the_box_stays_through_other_edits(window, qapp, tmp_path, recorder):
    """The review's M1: only a change of the preset's own Fit check partner sets the box. A value the user typed there
    survives an edit of another row and a workbook's preset restored with the same partner."""
    from lss_core import mcapresets
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    tab = w.mcaFitSetup
    w.mcaCheckPages[0]['half'].setValue(450.0)                      # the user types a partner in the Fit check
    tab.control('sum.noise_kev').set_value(0.15)                    # then edits another row in Fit setup
    qapp.processEvents()
    assert _partner(w) == 450.0
    tab.control('line.step.on').set_value(not tab.control('line.step.on').value())
    qapp.processEvents()
    assert _partner(w) == 450.0
    assert w.mcaPresetRestore(mcapresets.to_json(w.mcaPreset))      # the workbook's preset, the same partner
    qapp.processEvents()
    assert _partner(w) == 450.0
    tab.control('checks.partner_ev').set_value(600.0)               # the row itself: the box follows
    qapp.processEvents()
    assert _partner(w) == 600.0
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_merge_tooltip_names_the_step_at_a_share_of_0(window, qapp, tmp_path, recorder):
    """The review's nit 1: at a Merge window share of 0 the window proposes 0, and its tooltip still gives the Qz grid
    step it knows (it said "not known")."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    w.mcaFitSetup.control('checks.merge_fraction').set_value(0.0)
    qapp.processEvents()
    w.ui.mcaSumAllPushButton.click()
    qapp.processEvents()
    step = fluorescence.grid_step([r[1] for r in w.mcaIntData])
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)
    qapp.processEvents()
    w.mcaIntMergeDia()
    edit = w.uimcamerge.resLineEdit
    assert edit.text() == '0'
    assert ('default is 0 x the Qz grid step (%.4g 1/A)' % step) in edit.toolTip()
    w.mcaMergeDiaClose()
    assert recorder.exceptions == []
