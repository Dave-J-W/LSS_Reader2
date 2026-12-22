"""#429 (owner, 2026-12-03) and #864 (owner, 2026-12-21: "get q offset as best as we can, along with the resolution of
q, don't scale by any bogus factors, and do these things without user input. The button for propose offset should
only be needed if there are other options for that proposition algorithms"; "Make fresnel normalization with
resolution an option, off by default"): each new Ref Patch result gets Qoff and the Qz resolution σ_Q fitted together
at the edge, by itself, and σ_Q is shown beside the box that chooses the way (the joint fit by default, falling back
to the sharp edge fit where it reads no width; the sharp edge fit; the roughness; a stub; manual). Picking a way sets
Qoff at once; a new Qc sets it again; a typed Qoff is kept; 'R_F with resolution', off by default, divides R/R_F by
R_F smeared by σ_Q."""
import numpy as np
import pytest

from lss_core import addendum, fresnel, orso, qoff_informed

pytestmark = pytest.mark.gui

QOFF_TRUE = 0.0006
SMEAR_QOFF, SMEAR_SIGMA = -1.6e-4, 3.8e-4


def _curve(qc=fresnel.QC_WATER, qoff=QOFF_TRUE, n=60, seed=3):
    """A sharp Fresnel reflectivity seen with a Qz offset: R(q) = R_F(q + Qoff), 2 % errors, scaled."""
    rng = np.random.default_rng(seed)
    q = np.linspace(0.012, 0.06, n)
    r = fresnel.fresnel(q + qoff, qc) * 3.0e5
    e = 0.02 * r
    return [[a, b + rng.normal(0, c), c] for a, b, c in zip(q, r, e)]


def _smeared(qoff=SMEAR_QOFF, sigma=SMEAR_SIGMA, seed=4):
    """An edge smeared by a Gaussian Qz resolution, with water's absorption at 10 keV, sampled as the owner samples
    (steps of 0.001 from 0.013), with 0.3 % errors."""
    rng = np.random.default_rng(seed)
    q = np.round(np.arange(0.013, 0.0605, 0.001), 6)
    beta = fresnel.subphase_beta(fresnel.subphase('water'), 10.0)
    r = fresnel.fresnel_smeared(q + qoff, fresnel.QC_WATER, sigma, beta, 10.0) * 3.0e5
    e = 0.003 * r
    return [[a, b + rng.normal(0, c), c] for a, b, c in zip(q, r, e)]


def _expected(rows, method='qres_qoff', qc=fresnel.QC_WATER):
    """What the window's way ``method`` gives on ``rows`` (no SPEC file: 10 keV, water's absorption)."""
    q, r, e = np.asarray(rows, float).T
    boot = {'qres_qoff': orso.SQZ_BOOTSTRAP, 'edge': 50}.get(method, 0)
    return fresnel.propose_qoff(q, r, e, qc=qc, method=method, bootstrap=boot, energy_kev=10.0)


def _new_result(w, rows):
    """What updateRefDataList does for a new Ref Patch result, without the patch dialog."""
    w.refData = rows
    w.refpatchindex = 1
    w.ui.refQcLineEdit.setText('%.5f' % fresnel.QC_WATER)
    w.refAutoProposeQoff()
    w.updateRefPlotData()


def _pick(w, mode):
    """A user's pick of ``mode`` in the box beside Qoff (activated: also when it is already the one on show)."""
    box = w.refQoffModeComboBox
    i = box.findData(mode)
    box.setCurrentIndex(i)
    box.activated.emit(i)


def test_the_box_and_the_resolution_sit_beside_qoff(window, recorder):
    w = window
    assert w.ui.refRRFCheckBox.isChecked()
    entries = addendum.cached().entries                  # the words are in the Addendum entries (#647)
    assert w.ui.refRRFCheckBox.property('addendum') == 'ref.rrf' and 'on by default' in entries['ref.rrf'].text
    lay = w._layoutHolding(w.ui.refQoffLineEdit)
    assert lay.indexOf(w.refQoffModeComboBox) == lay.indexOf(w.ui.refQoffLineEdit) + 1
    assert lay.indexOf(w.refSigmaQLabel) == lay.indexOf(w.refQoffModeComboBox) + 1
    assert not hasattr(w, 'refQoffProposePushButton')    # #864: the box holds the other ways, so Propose went
    modes = [w.refQoffModeComboBox.itemData(i) for i in range(w.refQoffModeComboBox.count())]
    assert modes == ['qres_qoff', 'edge', 'smooth', 'informed', 'manual']
    assert w.refQoffModeComboBox.currentData() == 'qres_qoff'
    assert w.refQoffModeComboBox.property('addendum') == 'ref.qoff-mode' and 'Manual' in entries['ref.qoff-mode'].text
    assert w.refSigmaQLabel.property('addendum') == 'ref.sigma-q' and w.refSigmaQLabel.text() == '\u03c3Q \u2013'
    rr = w.refRrfResolutionCheckBox
    rlay = w._layoutHolding(w.ui.refRRFCheckBox)
    assert rlay.indexOf(rr) == rlay.indexOf(w.ui.refRRFCheckBox) + 1
    assert not rr.isChecked() and rr.property('addendum') == 'ref.rrf-resolution'
    assert 'off by default' in entries['ref.rrf-resolution'].text
    assert recorder.exceptions == []


def test_qoff_and_the_resolution_are_fitted_together_by_themselves(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    rows = _smeared()
    _new_result(w, rows)
    want = _expected(rows)
    assert want.method == 'qres_qoff' and want.edge_fit.sigma_q == pytest.approx(SMEAR_SIGMA, rel=0.1)
    assert abs(want.qoff - SMEAR_QOFF) < 3e-5
    assert float(w.ui.refQoffLineEdit.text()) == round(want.qoff, 5)
    assert w.refQoffProposal.method == 'qres_qoff'
    assert w.refSigmaQLabel.text() == '\u03c3Q %.2e 1/\u00c5' % want.edge_fit.sigma_q   # with its unit
    saved = w.refExportSettings()['qres']                         # saved with the result (#864)
    assert saved['sigma_q'] == want.edge_fit.sigma_q and saved['method'] == 'Qres and Qoff joint fit'
    said = [m for m in recorder.messages if 'set by itself' in m]
    assert said and 'Qres and Qoff joint fit' in said[-1] and 'sigma_Q' in said[-1] and 'chi2/dof' in said[-1]
    # no error widened by the misfit (#864): the bootstrap's spread over the counting errors, as fitted
    assert w.refQoffProposal.sigma == want.edge_fit.qoff_err == want.edge_fit.qoff_err_counting
    assert recorder.exceptions == []


def test_a_sharp_edge_falls_back_to_the_sharp_edge_fit_and_says_why(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    rows = _curve()
    _new_result(w, rows)
    want = _expected(rows)
    assert want.method == 'edge' and 'sigma_q at its bound' in want.edge_fit.flags
    assert float(w.ui.refQoffLineEdit.text()) == round(want.qoff, 5)
    assert abs(float(w.ui.refQoffLineEdit.text()) - QOFF_TRUE) < 2e-4
    assert w.refSigmaQLabel.text() == '\u03c3Q \u2013'
    said = [m for m in recorder.messages if 'set by itself' in m][-1]
    assert 'sharp edge fit' in said and 'no width' in said and 'sigma_q at its bound' in said
    assert recorder.exceptions == []


def test_a_typed_qoff_is_kept_and_manual_sets_nothing_but_shows_the_resolution(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0.00123')                     # typed by the user
    _new_result(w, _smeared())
    assert w.ui.refQoffLineEdit.text() == '0.00123'
    assert w.refSigmaQLabel.text() != '\u03c3Q \u2013'         # σ_Q is fitted all the same
    _pick(w, 'manual')
    assert w.prefs['ref_qoff_method'] == 'manual'
    w.ui.refQoffLineEdit.setText('0')
    _new_result(w, _smeared(seed=9))
    assert w.ui.refQoffLineEdit.text() == '0' and w.refSigmaQLabel.text() != '\u03c3Q \u2013'
    assert recorder.exceptions == []


def test_picking_a_way_sets_qoff_at_once_over_a_typed_value(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    rows = _curve(qoff=0.0002, seed=5)
    _new_result(w, rows)
    w.ui.refQoffLineEdit.setText('0.00123')                     # typed: a pick sets Qoff again all the same
    _pick(w, 'smooth')
    assert float(w.ui.refQoffLineEdit.text()) == round(_expected(rows, 'smooth').qoff, 5)
    assert w.refQoffProposal.method == 'smooth' and w.prefs['ref_qoff_method'] == 'smooth'
    _pick(w, 'edge')
    assert float(w.ui.refQoffLineEdit.text()) == round(_expected(rows, 'edge').qoff, 5)
    recorder.messages.clear()
    _pick(w, 'informed')
    assert any(qoff_informed.NOT_YET in m for m in recorder.messages)    # the stub falls back, and says so
    assert w.refQoffProposal.method == 'edge'
    with pytest.raises(NotImplementedError):
        qoff_informed.propose(*np.asarray(rows).T, qc=fresnel.QC_WATER)
    w.ui.refQoffLineEdit.setText('0.00123')
    _pick(w, 'edge')                                            # the same way picked again: set again
    assert float(w.ui.refQoffLineEdit.text()) == round(_expected(rows, 'edge').qoff, 5)
    w.refData = []
    recorder.messages.clear()
    _pick(w, 'qres_qoff')
    assert any('make a reflectivity first' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_a_new_qc_sets_an_automatic_qoff_again_and_keeps_a_typed_one(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    rows = _smeared()
    _new_result(w, rows)
    first = w.ui.refQoffLineEdit.text()
    nacl = next(sp for sp in fresnel.SUBPHASES if sp.name.startswith('NaCl'))
    w.setRefQc(nacl.qc, nacl.name)
    assert w.ui.refQoffLineEdit.text() != first
    assert float(w.ui.refQoffLineEdit.text()) == round(_expected(rows, qc=float('%.5f' % nacl.qc)).qoff, 5)
    w.ui.refQoffLineEdit.setText('0.00123')                     # typed: a new Qc keeps it
    w.setRefQc(fresnel.QC_WATER, 'water')
    assert w.ui.refQoffLineEdit.text() == '0.00123'
    assert recorder.exceptions == []


def test_rf_with_resolution_is_off_by_default_and_divides_by_the_smeared_rf(window, recorder):
    w = window
    w.ui.refQoffLineEdit.setText('0')
    _new_result(w, _smeared())
    sharp = np.asarray(w.RrfData, float).copy()
    assert w.refRfSmear() is None and 'rf_smear' not in w.refExportSettings()
    w.refRrfResolutionCheckBox.setChecked(True)
    assert w.prefs['rrf_resolution'] is True
    fit = w.refEdgeFit
    smear = w.refRfSmear()
    assert smear == dict(sigma_q=fit.sigma_q, beta=fit.beta, energy_kev=fit.energy_kev)
    assert w.refExportSettings()['rf_smear'] == smear
    smeared = np.asarray(w.RrfData, float)
    q = sharp[:, 0]
    want = fresnel.rf_of(q, fresnel.QC_WATER) / fresnel.rf_of(q, fresnel.QC_WATER, smear)
    assert smeared[:, 1] / sharp[:, 1] == pytest.approx(want, rel=1e-12)
    w.refRrfResolutionCheckBox.setChecked(False)
    assert np.array_equal(np.asarray(w.RrfData, float), sharp)      # the sharp R_F again
    _new_result(w, _curve())                                         # no width fitted: the sharp R_F, said
    recorder.messages.clear()
    w.refRrfResolutionCheckBox.setChecked(True)
    assert w.refRfSmear() is None and any('keeps the sharp R_F' in m for m in recorder.messages)
    assert recorder.exceptions == []
