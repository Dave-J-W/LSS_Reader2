"""F115 (#206): an interleaved GID/MCA run on one time axis (lss_core.dynamics),
against the known truth of tests/synthetic/dynamics.py."""
import numpy as np
import pytest

import synth
from synthetic import dynamics as sd
from lss_core import dynamics
from lss_core.fitcore import peaks
from lss_core.experiment import Experiment

LINE = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(5.6, 7.2), centres=(6.4,))
LIVE = 0.9          # the synthetic spectra's live / real time: the reader corrects counts by real / live


@pytest.fixture(scope='module')
def clean(tmp_path_factory):
    spec, truth = sd.make_run(tmp_path_factory.mktemp('dyn'))
    exp = Experiment(spec)
    return exp, truth, dynamics.run(exp, list(exp.scans), mca_options=LINE, dose='monitor')


def _minutes(truth, kind):
    return np.array([(e['t_mid'] - truth['t_first']) / 60.0 for e in truth[kind]])


def test_scans_sorted_by_kind_and_times_exact(clean):
    exp, truth, res = clean
    assert res.gid_scans == [1, 3, 5, 7, 9, 11] and res.mca_scans == [2, 4, 6, 8, 10, 12] and res.skipped == []
    assert res.frames == [(e['scan'], e['point']) for e in truth['gid']]
    assert res.spectra == [(e['scan'], e['point'] + 1) for e in truth['mca']]
    assert np.allclose(res.t_gid, _minutes(truth, 'gid'), atol=1e-9)        # point times + half the count
    assert np.allclose(res.t_mca, _minutes(truth, 'mca'), atol=1e-9)        # each block's #D − real time/2
    assert res.t0 == truth['t_first']
    assert res.t_gid[0] == pytest.approx(sd.COUNT / 2 / 60)


def test_gid_peak_followed_with_its_kinetics(clean):
    """The rod's column and σ through the reader's own Qxy axis: the centre and FWHM follow them; the height
    follows the amplitude and the area amplitude × σ, each at a constant scale."""
    exp, truth, res = clean
    assert len(res.tracks) == 1
    tr = res.tracks[0]
    x = res.profiles[0][:, 0]
    assert len(x) == synth.PIL_H                                            # one point per column
    col = np.array([e['column'] for e in truth['gid']])
    sig = np.array([e['sigma'] for e in truth['gid']])
    amp = np.array([e['amplitude'] for e in truth['gid']])
    cols = np.arange(len(x), dtype=float)
    centre_true = np.interp(col, cols, x)
    dq = np.abs(np.gradient(x))[np.round(col).astype(int)]
    fwhm_true = 2 * np.sqrt(2 * np.log(2)) * sig * dq
    assert np.allclose(tr.centre, centre_true, atol=0.02 * np.median(dq))
    assert np.allclose(tr.fwhm, fwhm_true, rtol=0.02)
    h = tr.height / amp
    a = tr.area / (amp * sig * dq)
    assert np.ptp(h) / np.mean(h) < 0.02 and np.ptp(a) / np.mean(a) < 0.03
    d, de = tr.value('d')
    assert np.allclose(d, 2 * np.pi / tr.centre) and np.allclose(de, 2 * np.pi * tr.centre_err / tr.centre ** 2)
    L, _ = tr.value('coherence')
    assert np.allclose(L, dynamics.SCHERRER_K * 2 * np.pi / tr.fwhm)
    assert L[-1] > L[0] and d[-1] < d[0]                  # the peak narrows (longer coherence) and moves out


def test_fluorescence_line_areas(clean):
    exp, truth, res = clean
    want = np.array([e['line'] for e in truth['mca']]) / LIVE / sd.MCA_MONITOR     # per Monc, live-time corrected
    assert np.allclose(res.line[0], want, rtol=0.02)
    assert np.allclose(res.line_xeray[0], want, rtol=0.03)
    assert np.all(res.line[1] > 0)


def test_dose_counts_every_exposure_in_time_order(clean):
    """Monc counts at the middle of each exposure, GID frames (1e5 each) and MCA spectra (2e5 each) in turn."""
    exp, truth, res = clean
    assert res.dose_unit == 'Monc counts'
    per_step = 3 * synth.MONITOR + 2 * sd.MCA_MONITOR
    assert res.dose_gid[:4].tolist() == [0.5e5, 1.5e5, 2.5e5, per_step + 0.5e5]
    assert res.dose_mca[:3].tolist() == [4e5, 6e5, per_step + 4e5]
    assert any('dose with the wavelength, gain and motors of GID scan 1' in n for n in res.notes)


def test_spread_table_and_save(clean, tmp_path):
    exp, truth, res = clean
    k = res.spread(5)
    assert len(k) == 5 and k[0] == 0 and k[-1] == len(res.frames) - 1 and k == sorted(set(k))
    assert res.spread(100) == list(range(len(res.frames)))
    head, rows = res.table()
    assert head[:5] == ['t_min', 'dose', 'kind', 'scan', 'point'] and 'p1_coherence_err' in head
    assert len(rows) == len(res.frames) + len(res.spectra)
    assert [r[0] for r in rows] == sorted(r[0] for r in rows)
    path = res.save(str(tmp_path / 'run'))
    assert path.endswith('_dynamics.txt')
    with open(path) as f:
        lines = [l.rstrip('\n').split('\t') for l in f if not l.startswith('#')]
    assert lines[0] == head and len(lines) == len(rows) + 1
    assert {l[2] for l in lines[1:]} == {'gid', 'mca'} and all(len(l) == len(head) for l in lines)


def test_poisson_run_still_tracks(tmp_path):
    spec, truth = sd.make_run(tmp_path / 'p', seed=7, steps=4)
    exp = Experiment(spec)
    res = dynamics.run(exp, list(exp.scans), mca_options=LINE)
    tr = res.tracks[0]
    assert np.all(np.isfinite(tr.centre)) and np.all(np.diff(tr.centre[::3]) > 0)       # it moves out, step by step
    pull = (tr.fwhm[-1] - tr.fwhm[0]) / np.hypot(tr.fwhm_err[-1], tr.fwhm_err[0])
    assert pull < -3                                                                      # it narrows, clearly
    want = np.array([e['line'] for e in truth['mca']]) / LIVE / sd.MCA_MONITOR
    assert np.all(np.abs(res.line[0] - want) < 4 * res.line[1])


def test_mca_without_dates_and_scans_left_out(tmp_path):
    """Spectra without #D: the scan's #D plus the real times accumulated (the dead time between them is not
    known, so later spectra come early). A reflectivity Pilatus scan is left out, with the reason."""
    spec, truth = sd.make_run(tmp_path / 'n', steps=2, mca_dates=False)
    exp = Experiment(spec)
    res = dynamics.run(exp, list(exp.scans), mca_options=LINE)
    true = _minutes(truth, 'mca')
    lag = np.array([e['point'] for e in truth['mca']]) * sd.MCA_GAP / 60.0
    assert np.allclose(res.t_mca, true - lag, atol=1e-9)
    assert any('real times accumulated' in n for n in res.notes)
    ref = Experiment(synth.make_burn_dataset(tmp_path / 'r'))
    gid, mca, skipped = dynamics.classify(ref, list(ref.scans))
    assert gid == [] and mca == [] and 'Det_Th' in skipped[0][1]
    with pytest.raises(ValueError):
        dynamics.run(ref, list(ref.scans))
