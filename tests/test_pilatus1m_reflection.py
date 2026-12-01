"""The 1M runner of hand-off 12 (tests/tools/pilatus1m_reflection.py, #238) on synthetic 1M frames with a known
answer: four frames, the spot D tan 2α / p from the beam and, on the third, 5 px nearer the beam than predicted
(as #236 measured far out). The runner reduces each frame as Experiment.reflectivity does, reports every offset
(the reduction keeps only those over 2 px), labels the scans anonymously and keeps names in a private key."""
import csv
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tools'))
import pilatus1m_reflection as runner      # noqa: E402
from test_pilatus_1m import _write_1m_reflectivity     # noqa: E402


def _read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def test_the_offsets_are_measured_frame_by_frame(tmp_path):
    spec, qz, _ = _write_1m_reflectivity(str(tmp_path / 'data'))
    out = tmp_path / 'out'
    runner.main(['--spec', spec, '--out', str(out)])
    frames = _read(out / 'public_frames.csv')
    assert [f['label'] for f in frames] == ['R1M-01'] * 4
    assert np.allclose([float(f['qz']) for f in frames], qz)
    dx = np.array([float(f['dx_px']) for f in frames])
    assert np.all(np.abs(dx[[0, 1, 3]]) <= 1.0) and dx[2] == pytest.approx(5.0, abs=1.0)
    assert all(abs(float(f['dy_px'])) <= 1.0 and f['at_edge'] == '0' and float(f['snr']) > 5 for f in frames)
    s = _read(out / 'public_scans.csv')[0]
    assert s['frames'] == '4' and s['clear'] == '4' and s['at_edge'] == '0'
    pred = np.array([float(f['predicted_px']) for f in frames])
    assert np.all(pred < 0) and pred[0] == pytest.approx(-27.5, abs=0.1)   # smaller column index, as on real frames
    meas = pred + dx
    assert float(s['measured_over_predicted']) == pytest.approx(np.sum(meas * pred) / np.sum(pred * pred), abs=1e-3)
    assert float(s['measured_over_predicted']) < 1.0                        # the short frame pulls it below 1
    assert float(s['energy_kev']) == pytest.approx(10.0, abs=0.1)


def test_names_stay_in_the_private_key(tmp_path):
    spec, _, _ = _write_1m_reflectivity(str(tmp_path / 'data'), name='privaterun')
    out = tmp_path / 'out'
    runner.main(['--spec', spec, '--out', str(out)])
    for name in ('public_frames.csv', 'public_scans.csv'):
        text = (out / name).read_text()
        assert 'privaterun' not in text and 'scan' not in text.lower().replace('public_scans', '')
    key = _read(out / 'key_private.csv')
    assert key == [{'label': 'R1M-01', 'spec_file': 'privaterun', 'scan': '1'}]


def test_it_writes_nowhere_in_the_repository_but_private():
    with pytest.raises(SystemExit, match='inside the repository'):
        runner.guard_out(os.path.join(runner.ROOT, 'docs', 'studies', 'pilatus1m'))
    with pytest.raises(SystemExit):
        runner.guard_out(runner.ROOT)


def test_a_100k_or_qz_flat_scan_is_not_taken(tmp_path):
    from test_pilatus_1m import _write_1m
    from lss_core.experiment import Experiment
    exp = Experiment(_write_1m(str(tmp_path), points=4))
    assert not runner.is_1m_reflectivity(exp, 1)          # the 100K scan in the same file
    assert runner.is_1m_reflectivity(exp, 2)              # Qz 0.02 to 0.05
