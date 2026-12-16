"""#429 (owner, 2026-12-03): the Reflectivity tab shows R/R_F by default, and each new Ref Patch result gets its
Qoff proposed by itself, by the mode of the menu beside Propose (edge fit by default; roughness; an edge fit helped
by the SPEC file, a stub that falls back to the edge fit; manual). A Qoff the user typed is kept."""
import numpy as np
import pytest

from lss_core import addendum, fresnel, qoff_informed

pytestmark = pytest.mark.gui

QOFF_TRUE = 0.0006


def _curve(qc=fresnel.QC_WATER, qoff=QOFF_TRUE, n=60, seed=3):
    """A Fresnel reflectivity seen with a Qz offset: R(q) = R_F(q + Qoff), 2 % errors, scaled."""
    rng = np.random.default_rng(seed)
    q = np.linspace(0.012, 0.06, n)
    r = fresnel.fresnel(q + qoff, qc) * 3.0e5
    e = 0.02 * r
    return [[a, b + rng.normal(0, c), c] for a, b, c in zip(q, r, e)]


def _new_result(w, rows):
    """What updateRefDataList does for a new Ref Patch result, without the patch dialog."""
    w.refData = rows
    w.refpatchindex = 1
    w.ui.refQcLineEdit.setText('%.5f' % fresnel.QC_WATER)
    w.refAutoProposeQoff()
    w.updateRefPlotData()


def test_rrf_is_on_and_the_menu_sits_beside_propose(window, recorder):
    w = window
    assert w.ui.refRRFCheckBox.isChecked()
    entries = addendum.cached().entries                  # the words moved to the Addendum entries (#647)
    assert w.ui.refRRFCheckBox.property('addendum') == 'ref.rrf' and 'on by default' in entries['ref.rrf'].text
    lay = w._layoutHolding(w.ui.refQoffLineEdit)
    assert lay.indexOf(w.refQoffModeComboBox) == lay.indexOf(w.refQoffProposePushButton) + 1
    modes = [w.refQoffModeComboBox.itemData(i) for i in range(w.refQoffModeComboBox.count())]
    assert modes == ['edge', 'smooth', 'informed', 'manual']
    assert w.refQoffModeComboBox.currentData() == 'edge'
    assert w.refQoffModeComboBox.property('addendum') == 'ref.qoff-mode' and 'Manual' in entries['ref.qoff-mode'].text
    assert recorder.exceptions == []


def test_the_edge_fit_sets_qoff_by_itself(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    _new_result(w, _curve())
    edge = fresnel.propose_qoff(*np.asarray(_curve()).T, qc=fresnel.QC_WATER, method='edge', bootstrap=50)
    assert float(w.ui.refQoffLineEdit.text()) == round(edge.qoff, 5)
    assert abs(float(w.ui.refQoffLineEdit.text()) - QOFF_TRUE) < 2e-4
    assert w.refQoffProposal[0] is not None and w.refQoffProposal[1] is None
    assert any('from the edge fit, set by itself' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_a_typed_qoff_is_kept_and_manual_proposes_nothing(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0.00123')                     # typed by the user
    _new_result(w, _curve())
    assert w.ui.refQoffLineEdit.text() == '0.00123'
    w.refQoffModeComboBox.setCurrentIndex(w.refQoffModeComboBox.findData('manual'))
    assert w.prefs['ref_qoff_mode'] == 'manual'
    w.ui.refQoffLineEdit.setText('0')
    _new_result(w, _curve())
    assert w.ui.refQoffLineEdit.text() == '0'
    assert recorder.exceptions == []


def test_an_automatic_qoff_follows_the_next_result_and_the_mode(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    _new_result(w, _curve())
    first = w.ui.refQoffLineEdit.text()
    _new_result(w, _curve(qoff=0.0002, seed=5))                 # the last value was automatic: replaced
    assert w.ui.refQoffLineEdit.text() != first
    w.refQoffModeComboBox.setCurrentIndex(w.refQoffModeComboBox.findData('smooth'))
    smooth = fresnel.propose_qoff(*np.asarray(_curve(qoff=0.0002, seed=5)).T, qc=fresnel.QC_WATER,
                                  method='smooth', bootstrap=0)
    assert float(w.ui.refQoffLineEdit.text()) == round(smooth.qoff, 5)
    assert w.refQoffProposal[1] is not None
    recorder.messages.clear()
    w.refQoffModeComboBox.setCurrentIndex(w.refQoffModeComboBox.findData('informed'))
    assert any(qoff_informed.NOT_YET in m for m in recorder.messages)    # the stub falls back, and says so
    assert w.refQoffProposal[0] is not None
    with pytest.raises(NotImplementedError):
        qoff_informed.propose(*np.asarray(_curve()).T, qc=fresnel.QC_WATER)
    assert recorder.exceptions == []
