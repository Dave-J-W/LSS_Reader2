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
