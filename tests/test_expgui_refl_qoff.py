"""#864 carried over into the Experiment layout (the owner, 2026-12-25: "And do the 864 carryover too"). Reflectivity ›
Reduce & fit now sets Qoff by itself after each reduction, with the Qz resolution sigma_Q fitted with it at the edge,
as the old GUI's Reflectivity tab has done since #866. The owner, 2026-12-21: "get q offset as best as we can, along
with the resolution of q, don't scale by any bogus factors, and do these things without user input"; and "Make fresnel
normalization with resolution an option, off by default". The way and 'R_F with resolution' are the old GUI's
preferences, so the two windows agree.

The reduction here is a stand-in for ``lss_core.Experiment``: it returns a known edge, smeared by a Gaussian Qz
resolution and seen with a Qz offset, shifted by whatever Qoff it is asked for. So the Qoff the model sets, the second
reduction it makes with it, and the settings its result names can be checked against the truth. The joint fit's own
accuracy is tests/test_qoff_joint.py's; the old GUI's same steps are tests/test_gui_ref_qoff_auto.py's."""
import numpy as np
import pytest

from expgui import refl as R
from lss_core import fresnel, orso, preferences, qoff_auto as QA, qres_run

QOFF_TRUE, SIGMA_TRUE = -1.6e-4, 3.8e-4
SCANS = [1, 2]


def _edge():
    """The known edge on raw Qz (before any Qoff): water at 10 keV, smeared by SIGMA_TRUE and seen QOFF_TRUE off,
    sampled as the owner samples (steps of 0.001 from 0.013), 0.3 % errors (as tests/test_gui_ref_qoff_auto.py's)."""
    rng = np.random.default_rng(4)
    q = np.round(np.arange(0.013, 0.0605, 0.001), 6)
    beta = fresnel.subphase_beta(fresnel.subphase('water'), 10.0)
    r = fresnel.fresnel_smeared(q + QOFF_TRUE, fresnel.QC_WATER, SIGMA_TRUE, beta, 10.0) * 3.0e5
    e = 0.003 * r
    return q, r + rng.normal(0, e), e


class _Result:
    """As ``Experiment.reflectivity`` makes it: ``ref`` on the raw Qz whatever the Qoff, which enters R/R_F only (its
    Qz is the raw one plus Qoff: ``reflectivity.finish``)."""

    def __init__(self, qoff, rf_smear):
        q, r, e = _edge()
        self.ref = np.column_stack([q, r, e])
        rf = fresnel.fresnel(q + qoff, fresnel.QC_WATER)
        self.rrf = np.column_stack([q + qoff, r / rf, e / rf])
        self.energy_kev = 10.0
        self.settings = dict(qoff=qoff, rf_smear=rf_smear)
        self.method = 'joint'


class _Exp:
    """A stand-in for ``lss_core.Experiment``: each reduction's keywords recorded, its result the known edge; the
    run's median a few made-up edges (``qres_run.RunResolution``)."""

    def __init__(self):
        self.calls = []
        self.run_calls = []

    def reflectivity(self, scans, **kw):
        self.calls.append(dict(kw))
        return _Result(float(kw.get('qoff', 0.0)), kw.get('rf_smear'))

    def join_checks(self, scans, result=None):
        return []

    def qres_run(self, qc=None, **kw):
        self.run_calls.append(dict(kw, qc=qc))
        edges = [qres_run.EdgeWidth(n, 10.0, s, s / (4 * np.pi / 1.2398) * 1e6, -1e-4, 1.0, [], True)
                 for n, s in ((3, 3.6e-4), (9, 4.0e-4), (15, 4.4e-4))]
        return qres_run.RunResolution(qc, edges, qres_run.medians(edges))


def _model():
    m = R.ReflModel()
    m.exp, m.spec, m.scans = _Exp(), 'stand-in.spec', list(SCANS)
    m.auto_save = False                                   # nothing written: the stand-in has no output folder
    m.noted_lines = []
    m.noted.connect(m.noted_lines.append)
    return m


def _reduce(m, qapp=None):
    """One reduction, as ``reduce`` makes it, run here instead of on the Worker thread."""
    m.follow_preferences()
    st = dict(m.settings)
    out = m.job(m.exp, list(m.scans), st, **m.job_kwargs())
    m._reduced(out, m.exp, m.spec, list(m.scans), m.settings_key(st), st)
    if qapp is not None:                                   # the run's median, on its own Worker
        R.wait_workers()
        qapp.processEvents()
    return out


def _joint(mode='qres_qoff'):
    """What the old GUI's way gives on the known edge (no SPEC file: 10 keV, water's absorption)."""
    q, r, e = _edge()
    beta = QA.beta_of(fresnel.QC_WATER, 10.0)
    if mode == 'qres_qoff':
        return fresnel.propose_qoff(q, r, e, qc=fresnel.QC_WATER, method='qres_qoff', bootstrap=orso.SQZ_BOOTSTRAP,
                                    beta=beta, energy_kev=10.0)
    return fresnel.propose_qoff(q, r, e, qc=fresnel.QC_WATER, method=mode, bootstrap=50 if mode == 'edge' else 0)


def test_qoff_and_sigma_q_are_set_by_themselves_and_the_result_is_remade_with_them(qapp):
    m = _model()
    _reduce(m, qapp)
    want = _joint()
    # first reduced with the Qoff in the box (0), then again with the joint fit's, which the result is made with
    assert [c['qoff'] for c in m.exp.calls] == [0.0, round(want.qoff, 5)]
    assert m.settings['qoff'] == m.made_settings['qoff'] == m.qoff_auto == round(want.qoff, 5)
    assert abs(m.settings['qoff'] - QOFF_TRUE) < 2e-5                          # the truth, within 0.2 of a step
    assert m.result.settings['qoff'] == m.settings['qoff']                      # the result on show made with it
    assert m.current() and 'qoff=%r' % m.settings['qoff'] in m.script_text()   # its recipe remakes it
    fit = m.auto.fit
    assert QA.usable(fit) and abs(fit.sigma_q - SIGMA_TRUE) < 0.1 * SIGMA_TRUE
    said = [t for t in m.noted_lines if 'Qoff' in t]
    assert said and 'set by itself' in said[0] and 'sigma_Q' in said[0] and 'sqrt' not in said[0]
    # nothing moves: reduced again with the same settings, once, and the same Qoff
    m.exp.calls.clear()
    _reduce(m)
    assert [c['qoff'] for c in m.exp.calls] == [round(want.qoff, 5)]


def test_a_typed_qoff_is_kept_and_manual_sets_nothing_but_shows_the_resolution(qapp):
    m = _model()
    m.settings['qoff'] = 0.00123                                              # typed
    _reduce(m)
    assert [c['qoff'] for c in m.exp.calls] == [0.00123] and m.settings['qoff'] == 0.00123
    assert m.auto.kept == 'typed' and QA.usable(m.auto.fit)
    assert any('Qoff kept (it was typed)' in t for t in m.noted_lines)
    preferences.save(dict(preferences.load(), ref_qoff_method='manual'))
    m2 = _model()
    _reduce(m2)
    assert [c['qoff'] for c in m2.exp.calls] == [0.0] and m2.settings['qoff'] == 0.0
    assert m2.settings['qoff_mode'] == 'manual' and m2.auto.kept == 'manual' and QA.usable(m2.auto.fit)


def test_picking_a_way_sets_qoff_at_once_over_a_typed_value(qapp):
    preferences.save(dict(preferences.load(), ref_qoff_method='edge'))
    m = _model()
    m.settings['qoff'] = 0.00123
    m.qoff_force = True                                       # the way just picked (ReducePage.qoff_mode_chosen)
    _reduce(m)
    assert m.settings['qoff'] == round(_joint('edge').qoff, 5) and not m.qoff_force
    assert any('from the sharp edge fit' in t for t in m.noted_lines)


def test_r_f_with_resolution_is_off_by_default_and_names_the_fitted_resolution(qapp):
    m = _model()
    _reduce(m)
    assert not any(c.get('rf_smear') for c in m.exp.calls) and 'rf_smear' not in m.settings
    preferences.save(dict(preferences.load(), rrf_resolution=True))
    m.exp.calls.clear()
    _reduce(m)
    fit = m.auto.fit
    smear = dict(sigma_q=float(fit.sigma_q), beta=float(fit.beta), energy_kev=float(fit.energy_kev))
    assert [c.get('rf_smear') for c in m.exp.calls] == [None, smear]          # remade with the smeared R_F
    assert m.settings['rf_smear'] == m.made_settings['rf_smear'] == smear and m.current()
    assert 'rf_smear=' in m.script_text()
    preferences.save(dict(preferences.load(), rrf_resolution=False))         # unticked: the sharp R_F again
    m.exp.calls.clear()
    _reduce(m)
    assert 'rf_smear' not in m.settings and 'rf_smear' not in (m.made_settings or {})
    assert m.exp.calls[-1].get('rf_smear') is None


def test_the_strip_has_the_way_sigma_q_and_the_tick_beside_qoff_and_follows_them(qapp, recorder):
    from PyQt5.QtWidgets import QCheckBox, QComboBox, QLabel
    m = _model()
    page = R.ReducePage(m)
    combo = page.findChild(QComboBox, 'reflQoffModeComboBox')
    label = page.findChild(QLabel, 'reflSigmaQLabel')
    tick = page.findChild(QCheckBox, 'reflRrfResolutionCheckBox')
    assert combo is not None and label is not None and tick is not None
    assert [combo.itemData(i) for i in range(combo.count())] == [k for k, _ in QA.MODES]
    assert combo.currentData() == QA.DEFAULT_MODE and not tick.isChecked() and label.text() == 'σQ –'
    _reduce(m, qapp)
    assert page.qoffSpin.value() == pytest.approx(m.settings['qoff'], abs=1e-9)   # the box shows the Qoff set
    med = m.run_res_now().at(10.0)
    assert label.text() == 'σQ %.2e · run %.2e 1/Å' % (m.auto.fit.sigma_q, med.sigma_q)
    assert m.exp.run_calls and m.exp.run_calls[0]['qc'] == pytest.approx(R.DEFAULTS['qc'])
    assert any('Qz resolution of the run' in t for t in m.noted_lines)
    # the way picked: the old GUI's preference, and a reduction at once that sets Qoff by it over the box's
    m.exp.calls.clear()
    combo.setCurrentIndex(combo.findData('smooth'))
    assert preferences.load()['ref_qoff_method'] == 'smooth' and m.running
    tick.setChecked(True)                                     # queued behind it
    assert preferences.load()['rrf_resolution'] is True
    for _ in range(3):
        R.wait_workers()
        qapp.processEvents()
    assert not m.running and m.settings['qoff_mode'] == 'smooth' and m.settings['rrf_resolution'] is True
    assert m.settings['qoff'] == round(_joint('smooth').qoff, 5) == page.qoffSpin.value()
    assert m.settings['rf_smear']['sigma_q'] == m.auto.fit.sigma_q
    page.deleteLater()
