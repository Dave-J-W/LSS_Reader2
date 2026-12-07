"""The 1M runner of hand-off 12 (tests/tools/pilatus1m_reflection.py, #238) on synthetic 1M frames with a known
answer. The runner reduces each frame as Experiment.reflectivity does (SpotTrack), and reports where each spot sat
from the beam and how far it was from where the track expected it. It tells the three real kinds apart (moving
with a still detector, followed, moving the other way), labels the scans anonymously and keeps names in a private
key."""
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
    """Four frames, the spot D tan 2α / p from the beam and, on the third, 5 px nearer the beam (as #236 measured far
    out): the offsets from the beam are the truth, and the track's misses are the short frame and the step back."""
    spec, qz, _ = _write_1m_reflectivity(str(tmp_path / 'data'))
    out = tmp_path / 'out'
    runner.main(['--spec', spec, '--out', str(out)])
    frames = _read(out / 'public_frames.csv')
    assert [f['label'] for f in frames] == ['R1M-01'] * 4
    assert np.allclose([float(f['qz']) for f in frames], qz)
    still = np.array([float(f['still_px']) for f in frames])
    along = np.array([float(f['along_px']) for f in frames])
    assert np.all(still < 0) and still[0] == pytest.approx(-27.5, abs=0.1)   # smaller column index, as in 2026
    assert np.all(np.abs((along - still)[[0, 1, 3]]) <= 1.0) and (along - still)[2] == pytest.approx(5.0, abs=1.0)
    assert [float(f['dx_px']) for f in frames] == [-28, 1, 4, -7]           # from the beam, then from the track
    assert all(f['found'] == '1' and abs(float(f['across_px'])) <= 1 and float(f['snr']) > 5 for f in frames)
    # the step back out is 7 px from the geometry fitted to three spots, one of them 5 px short: inside the search
    # about the prediction (its spread on three spots), near its edge (#464)
    assert [f['at_edge'] for f in frames] == ['0', '0', '0', '1']
    s = _read(out / 'public_scans.csv')[0]
    assert (s['frames'], s['found'], s['clear'], s['at_edge'], s['kind']) == ('4', '4', '3', '1', 'moving')
    assert 0.9 < float(s['over_still']) < 1.0                               # the short frame pulls it below 1
    assert float(s['max_miss_px']) == pytest.approx(4.0, abs=1.0)        # the short spot; the step back is at the edge
    assert s['first_lag_px'] == 'nan' and float(s['energy_kev']) == pytest.approx(10.0, abs=0.1)


def test_the_three_real_kinds_are_told_apart(tmp_path):
    """The synthetic frames of #338: a still detector's spot (over_still 1, about -740 px per Å⁻¹), a followed one
    (its first frame 148 px out), and the pre-2019 one moving the other way (+450 along, +47 across per Å⁻¹, in
    the reader's frame)."""
    from synthetic import pilatus1m as p1m
    spec, truth = p1m.make_run(str(tmp_path / 'data'))
    out = tmp_path / 'out'
    runner.main(['--spec', spec, '--out', str(out)])
    s = {r['label']: r for r in _read(out / 'public_scans.csv')}
    frames = _read(out / 'public_frames.csv')
    assert len(frames) == len(truth) and all(f['found'] == '1' and f['at_edge'] == '0' for f in frames)
    for f, t in zip(frames, truth):
        assert abs(float(f['along_px']) - (t.reader_col - (p1m.H - 1 - p1m.PRESETS[t.kind].beam[1]))) <= 1
    moving, followed, reverse = s['R1M-01'], s['R1M-02'], s['R1M-03']
    assert moving['kind'] == 'moving' and float(moving['over_still']) == pytest.approx(1.0, abs=0.02)
    assert -760 < float(moving['along_px_per_inv_a']) < -720
    assert followed['kind'] == 'followed' and abs(float(followed['over_still'])) < 0.05
    assert float(followed['first_lag_px']) == pytest.approx(-p1m.still_shift(0.2, 0.4, 2000.0) + 3.5, abs=1.5)
    assert reverse['kind'] == 'moving' and float(reverse['over_still']) < 0
    assert float(reverse['along_px_per_inv_a']) == pytest.approx(450, abs=10)
    assert float(reverse['across_px_per_inv_a']) == pytest.approx(47, abs=5)
    assert all(float(r['max_miss_px']) < 3 for r in (moving, reverse))       # the track's prediction holds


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
