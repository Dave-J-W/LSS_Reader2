"""ORSO export (F25, issue #148; the owner, 2026-11-27): Reflectivity Export
writes <name>.ort when "+ ORSO" is ticked, ticked by default; columns Qz, R,
sR and sQz (sQz only when the reduction records a resolution); the owner's
name and affiliation from Preferences, the sample's from the series macro.
The file is read back with orsopy, the format's reference implementation."""
import datetime
import os
import sys

import numpy as np
import pytest

from lss_core import fresnel, orso

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))

orsopy = pytest.importorskip('orsopy')
from orsopy import fileio as fo  # noqa: E402


def _curve(n=20, dq=False):
    q = np.linspace(0.01, 0.5, n)
    cols = [q, np.logspace(0, -8, n), np.logspace(-2, -9, n)]
    if dq:
        cols.append(np.full(n, 4e-4))
    return np.column_stack(cols)


def test_written_and_read_back(tmp_path):
    p = orso.write_ort(str(tmp_path / 'x.ort'), _curve(), '/data/20260923', [6, 7], 1.23984,
                       start_date=datetime.datetime(2026, 9, 23, 10, 40, 31), owner_name='A B',
                       owner_affiliation='Uni', sample_name='dppc', corrections=['frames normalised by the monitor'],
                       call='ref = exp.reflectivity([6, 7])', version='2.0')
    ds = fo.load_orso(p)
    assert len(ds) == 1 and ds[0].data.shape == (20, 3)
    info = ds[0].info
    assert [c.name for c in info.columns[:2]] == ['Qz', 'R'] and info.columns[2].error_of == 'R'
    assert info.data_source.sample.name == 'dppc' and info.data_source.owner.name == 'A B'
    assert info.data_source.experiment.probe == 'x-ray'
    assert info.data_source.measurement.data_files[0].file == '20260923'
    a = info.data_source.measurement.instrument_settings.incident_angle
    assert a.min == pytest.approx(np.degrees(np.arcsin(0.01 * 1.23984 / (4 * np.pi))), rel=1e-5)
    assert info.reduction.call == 'ref = exp.reflectivity([6, 7])' and info.reduction.software.version == '2.0'
    assert 'No Qz resolution' in (info.comment or '')
    assert np.allclose(ds[0].data, _curve())


def test_the_wavelength_carries_its_spread_as_an_estimate(tmp_path):
    """#290 (the owner, 2026-12-01): dλ/λ = 1.4e-4 FWHM, marked as an estimate, as the wavelength's error. Refl1D
    1.0.1 read wavelength.error.error_value and crashed on files without it (#280). The columns do not change."""
    p = orso.write_ort(str(tmp_path / 'x.ort'), _curve(dq=True), 'spec', [6], 1.23984)
    ds = fo.load_orso(p)[0]
    w = ds.info.data_source.measurement.instrument_settings.wavelength
    assert w.magnitude == pytest.approx(1.23984) and w.unit == 'angstrom'
    assert w.error.error_value == pytest.approx(1.23984 * 1.4e-4, rel=1e-3)
    assert (w.error.value_is, w.error.error_type) == ('FWHM', 'resolution') and 'estimate' in w.error.comment
    assert np.allclose(ds.data, _curve(dq=True))                        # sQz takes no wavelength term (#290)


def test_refnx_reads_the_file(tmp_path):
    """A real downstream reader (refnx, #280/#281) loads a reader file: the points and the resolution column."""
    refnx_dataset = pytest.importorskip('refnx.dataset')
    p = orso.write_ort(str(tmp_path / 'x.ort'), _curve(dq=True), 'spec', [6], 1.23984)
    ds = refnx_dataset.ReflectDataset(p)
    assert len(ds) == 20 and np.allclose(ds.x, _curve()[:, 0]) and np.allclose(ds.x_err, 4e-4)


def test_sqz_when_the_reduction_has_it(tmp_path):
    ds = fo.load_orso(orso.write_ort(str(tmp_path / 'y.ort'), _curve(dq=True), 'f', [1], 1.24))
    c = ds[0].info.columns[3]
    assert ds[0].data.shape == (20, 4) and c.error_of == 'Qz' and c.error_type == 'resolution'
    with pytest.raises(ValueError):
        orso.write_ort(str(tmp_path / 'z.ort'), np.ones((3, 2)), 'f', [1], 1.24)


def _edge(**kw):
    import qoff_resolution_study as S
    q, r, s = S.edge_scan(**kw)
    return np.column_stack([q, r, s]), S


def test_sqz_from_the_edge_recovers_a_known_resolution(tmp_path):
    """#168 (the owner, 2026-11-28: "From each curve's edge fit"): a synthetic
    edge of water smeared by σ_Q 3.8e-4 (the beamline's median, DATA_NEEDS
    row 13). Noiseless: sQz within 1 % (the fit's model has no roughness,
    test_qoff_resolution); noisy: within 3 of its errors, on every row."""
    d, S = _edge(qoff=-2e-4, sigma_q=3.8e-4, expected=True)
    wl = fresnel.wavelength(10.0)
    ds = fo.load_orso(orso.write_ort(str(tmp_path / 'e.ort'), d, 'f', [1], wl, sqz='edge', qc=S.QC, beta=S.BETA))
    col = ds[0].data[:, 3]
    assert ds[0].data.shape == (len(d), 4) and np.all(col == col[0])
    assert col[0] == pytest.approx(3.8e-4, rel=0.01)
    assert ds[0].info.columns[3].error_of == 'Qz' and ds[0].info.columns[3].error_type == 'resolution'
    text = ds[0].info.comment
    assert 'critical edge' in text and 'chi2/dof' in text and 'not included' in text
    for seed in range(3):
        d, S = _edge(seed=[5, seed])
        sig, text = orso.edge_sqz(d, qc=S.QC, beta=S.BETA, energy_kev=10.0, seed=seed)
        f = fresnel.fit_edge_resolution(d[:, 0], d[:, 1], d[:, 2], qc=S.QC, beta=S.BETA, bootstrap=orso.SQZ_BOOTSTRAP,
                                        seed=seed)
        assert sig == f.sigma_q and abs(sig - 3.8e-4) < 3 * f.sigma_q_err and '± ' in text


def test_no_sqz_where_the_edge_fit_is_flagged_or_not_made(tmp_path):
    """NX school scans 6-9: σ_Q runs to its bound (as measured 2026-11-28:
    5e-8, χ²/dof 82), so no sQz column, and the header says why. An edge
    with no point below it is not fitted at all."""
    from lss_core.experiment import Experiment
    exp = Experiment('sample_data/NX_school/2026sep/20260923')
    ref = exp.reflectivity([6, 7, 8, 9]).ref
    ds = fo.load_orso(orso.write_ort(str(tmp_path / 'nx.ort'), ref, 'f', [6, 7, 8, 9], 1.23984, sqz='edge'))
    assert ds[0].data.shape == (len(ref), 3) and 'sigma_q at its bound' in ds[0].info.comment
    assert ds[0].info.comment.startswith('No sQz column')
    d, S = _edge(expected=True, start=0.023)
    sig, text = orso.edge_sqz(d, qc=S.QC, beta=S.BETA)
    assert sig is None and 'not fitted' in text
    ds = fo.load_orso(orso.write_ort(str(tmp_path / 'n.ort'), _curve(), 'f', [1], 1.24, sqz=3e-4))
    assert np.all(ds[0].data[:, 3] == 3e-4)
    for bad in ('slits', -1.0, float('nan')):
        with pytest.raises(ValueError):
            orso.write_ort(str(tmp_path / 'b.ort'), _curve(), 'f', [1], 1.24, sqz=bad)


@pytest.mark.gui
def test_the_window_writes_it_by_default(loaded, qapp, recorder, tmp_path):
    import sweep
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.setPreference('orso_owner_name', 'A B')
    w.setPreference('orso_owner_affiliation', 'Uni')
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    assert w.refOrsoCheckBox.isChecked()                                # on by default (owner)
    recorder.save_name = str(tmp_path / 'run')
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    ds = fo.load_orso(str(tmp_path / 'run.ort'))
    ref = np.loadtxt(str(tmp_path / 'run_ref.txt'))
    assert np.allclose(ds[0].data[:, :3], ref, rtol=1e-3)               # the same curve as _ref.txt
    info = ds[0].info
    assert info.data_source.owner.name == 'A B' and info.data_source.owner.affiliation == 'Uni'
    assert info.reduction.call.startswith('ref = exp.reflectivity(') and info.reduction.corrections
    # sQz from the curve's edge (#168): a fourth column, or none and the header says why
    assert ('critical edge' in info.comment) == (ds[0].data.shape[1] == 4) and 'sQz' in info.comment
    assert any('run.ort' in m for m in recorder.messages if m.startswith('Exported'))
    w.refOrsoCheckBox.setChecked(False)                                 # off: no .ort
    recorder.save_name = str(tmp_path / 'plain')
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    assert not os.path.exists(str(tmp_path / 'plain.ort')) and w.prefs['export_orso'] is False
    assert recorder.exceptions == []
