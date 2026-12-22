"""#864 (owner, 2026-12-21: "get q offset as best as we can, along with the resolution of q, don't scale by any bogus
factors, and do these things without user input"; "Make fresnel normalization with resolution an option, off by
default"): Qoff fitted with the Qz resolution, ``propose_qoff(method='qres_qoff')``, falling back to the sharp edge fit
where no width can be told from the offset; no error widened by the misfit; R/R_F divided by R_F smeared by the
fitted resolution only when asked (``fresnel.rf_of``, ``finish(rf_smear=...)``), the legacy arithmetic unchanged
otherwise; and the Qoff preference's new key, which keeps a choice made away from the old default."""
import json

import numpy as np
import pytest

from lss_core import export as X
from lss_core import fresnel as F
from lss_core import preferences
from lss_core import reflectivity as R
from lss_core.experiment import Experiment

NX = 'sample_data/NX_school/2026sep/20260923'
BETA = F.subphase_beta(F.subphase('water'), 10.0)
SMEAR = dict(sigma_q=3.8e-4, beta=BETA, energy_kev=10.0)


def _edge(qoff=-1.6e-4, sigma=3.8e-4, rel=0.003, seed=1, wiggle=0.0):
    """An edge smeared by a Gaussian Qz resolution, with water's absorption at 10 keV, sampled as the owner samples
    (steps of 0.001 from 0.013); ``wiggle``: a patterned misfit above the edge, relative."""
    rng = np.random.default_rng(seed)
    q = np.round(np.arange(0.013, 0.0605, 0.001), 6)
    r = F.fresnel_smeared(q + qoff, F.QC_WATER, sigma, BETA, 10.0) * 3e5
    if wiggle:
        r = r * np.where(q > F.QC_WATER, 1 + wiggle * np.sin(2 * np.pi * q / 0.004), 1.0)
    s = rel * r
    return q, r + rng.normal(0, s), s


def test_the_joint_method_reads_the_offset_and_the_width():
    q, r, s = _edge()
    p = F.propose_qoff(q, r, s, method='qres_qoff', bootstrap=40)
    assert p.ok and p.method == 'qres_qoff' and p.edge_fit is not None and not p.edge_fit.flags
    assert p.qoff == pytest.approx(-1.6e-4, abs=3e-5) and p.edge_fit.sigma_q == pytest.approx(3.8e-4, rel=0.1)
    assert p.sigma == p.edge_fit.qoff_err and np.isfinite(p.chi2_dof)
    sharp = F.propose_qoff(q, r, s, method='edge', bootstrap=0)
    assert sharp.qoff < p.qoff - 2e-5            # the sharp fit reads part of the resolution as a more negative offset


def test_the_joint_method_falls_back_where_it_reads_no_width_nx_school():
    """NX school scan 6: four points below the edge, steps of 0.00125; the joint fit puts σ_Q at its bound, as both
    studies found (docs/studies/qoff_resolution, qoff_resolution_real), so the sharp edge fit is used and said."""
    e = Experiment(NX)
    d = np.asarray(e.reflectivity([6], errors='budget').per_scan[6], float)
    energy = F.HC_KEV_ANGSTROM / float(e.scans[6].parameters.get('Wavelength', 1.23984))
    q, r, s = d[:, 0], d[:, 1], d[:, 2]
    p = F.propose_qoff(q, r, s, method='qres_qoff', bootstrap=20, energy_kev=energy)
    assert p.ok and p.method == 'edge' and 'sigma_q at its bound' in p.edge_fit.flags
    assert 'the sharp edge fit is used' in p.note and 'chi2' not in p.note and 'χ²/dof' in p.note
    assert p.qoff == pytest.approx(F.propose_qoff(q, r, s, method='edge', bootstrap=0).qoff, abs=1e-12)


def test_no_error_is_widened_by_the_misfit():
    """Before #864 the joint fit's errors were × √(χ²/dof) above 1 and the sharp fit's redraws × the residuals'
    robust scale; now both are the bootstrap's spread over the counting errors, χ²/dof said beside them."""
    q, r, s = _edge()
    qw, rw, sw = _edge(wiggle=0.03)
    f = F.fit_edge_resolution(qw, rw, sw, bootstrap=40)
    assert f.chi2_dof > 10
    assert f.qoff_err == f.qoff_err_counting and f.sigma_q_err == f.sigma_q_err_counting
    a = F.propose_qoff(q, r, s, method='edge', bootstrap=40)
    b = F.propose_qoff(qw, rw, sw, method='edge', bootstrap=40)
    assert b.chi2_dof > 5 * a.chi2_dof
    assert b.sigma < 2 * a.sigma


def test_the_default_r_over_rf_is_the_legacy_arithmetic_and_the_smeared_one_divides_by_rf_of():
    d = np.array([[0.015, 1.0, 0.01], [0.021, 0.98, 0.01], [0.023, 0.4, 0.01], [0.03, 0.05, 0.001], [0.1, 1e-4, 1e-6]])
    a = R.finish(d.copy(), 0.0217, 1e-4)[1]
    assert np.array_equal(a, R.finish(d.copy(), 0.0217, 1e-4, rf_smear=None)[1])
    c = R.finish(d.copy(), 0.0217, 1e-4, rf_smear=SMEAR)[1]
    assert np.array_equal(c[:, 0], a[:, 0])
    assert c[:, 1] * F.rf_of(c[:, 0], 0.0217, SMEAR) == pytest.approx(a[:, 1] * F.rf_of(a[:, 0], 0.0217), rel=1e-12)
    ratio = F.rf_of(c[:, 0], 0.0217, SMEAR) / F.rf_of(c[:, 0], 0.0217)
    assert abs(ratio[-1] - 1) < 2e-4 and abs(ratio[2] - 1) > 0.01      # far above the edge they agree; at it not
    rec = X.rrf_of(d, 0.0217, 1e-4, SMEAR)
    assert rec[:, 1] == pytest.approx(c[:, 1], rel=1e-12)


def test_the_experiment_api_takes_rf_smear_and_keeps_it_for_the_save(tmp_path):
    e = Experiment(NX)
    plain = e.reflectivity([6, 7, 8, 9])
    res = e.reflectivity([6, 7, 8, 9], rf_smear=SMEAR)
    assert res.settings['rf_smear'] == pytest.approx(SMEAR) and 'rf_smear' not in plain.settings
    q = np.asarray(res.rrf, float)[:, 0]
    ratio = np.asarray(res.rrf, float)[:, 1] / np.asarray(plain.rrf, float)[:, 1]
    want = F.rf_of(q, 0.0217) / F.rf_of(q, 0.0217, SMEAR)
    assert ratio == pytest.approx(want, rel=1e-9)
    res.save(str(tmp_path / 'nx'))
    back = np.loadtxt(str(tmp_path / 'nx_rrf.txt'))
    assert back[:, 1] == pytest.approx(np.asarray(res.rrf, float)[:, 1], rel=1e-4)    # written at %.4e


def test_the_rrf_sidecar_says_its_rf():
    e = Experiment(NX)
    res = e.reflectivity([6, 7, 8, 9], rf_smear=SMEAR)
    ref, rrf = res.covariance()
    assert rrf.provenance['rf_smear'] == pytest.approx(SMEAR) and 'rf_smear' not in ref.provenance
    plain_ref, plain_rrf = e.reflectivity([6, 7, 8, 9]).covariance()
    assert 'rf_smear' not in plain_rrf.provenance


@pytest.mark.parametrize('stored, want', [({'ref_qoff_mode': 'edge'}, 'qres_qoff'),        # the old default: the new one
                                          ({'ref_qoff_mode': 'manual'}, 'manual'),     # a choice: kept
                                          ({'ref_qoff_mode': 'smooth'}, 'smooth'),
                                          ({'ref_qoff_mode': 'smooth', 'ref_qoff_method': 'edge'}, 'edge'),
                                          ({}, 'qres_qoff')])
def test_the_old_qoff_mode_carries_over_only_when_chosen(tmp_path, monkeypatch, stored, want):
    p = tmp_path / 'prefs.json'
    p.write_text(json.dumps(stored))
    monkeypatch.setenv(preferences.ENV, str(p))
    got = preferences.load()
    assert got['ref_qoff_method'] == want and got['rrf_resolution'] is False and 'ref_qoff_mode' not in got
