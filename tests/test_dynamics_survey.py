"""Hand-off 11 (F115): the private tool the data sessions may use on an
interleaved GID/MCA run (the owner, 2026-11-28: nothing about the example
run is published, in any form). Checked here on public data: the synthetic
run, whose truth is known, and the NX school file, which holds no such run.
Its tables carry labels only, the key maps them, and --out is guarded."""
import csv
import os
import sys

import numpy as np
import pytest

from synthetic import dynamics as sd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))
import dynamics_survey as S          # noqa: E402
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _rows(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope='module')
def surveyed(tmp_path_factory):
    out = tmp_path_factory.mktemp('survey')
    assert S.main(['--synthetic', '--line', 'auto', '--out', str(out)]) == 0
    return out


def test_shape_of_the_synthetic_run(surveyed):
    runs = _rows(surveyed / 'runs.csv')
    assert len(runs) == 1
    r = runs[0]
    assert (r['run'], r['gid_scans'], r['mca_scans'], r['other_scans'], r['pairs']) == ('D01', '6', '6', '0', '6')
    assert (r['frames_per_gid_median'], r['spectra_per_mca_median'], r['gid_count_s_median'],
            r['mca_real_s_median']) == ('3', '2', '10', '20')
    assert float(r['gap_gid_to_mca_s_median']) == 10.0                   # the MCA scan starts 10 s after the frames
    assert r['dth_spread_deg'] == '0' and r['time_format'] == 'old' and r['frames_missing'] == '0'
    assert (r['elements'], r['channels'], r['block_dates'], r['block_energy']) == ('1', '512', '1', '1')
    assert (r['gid_commands'], r['mca_commands']) == ('ascan', 'getandsave_mca')


def test_timing_says_end_when_d_marks_the_save(surveyed, tmp_path):
    t = _rows(surveyed / 'timing.csv')[0]
    assert t['verdict'] == 'end' and float(t['first_block_after_scan_in_real']) == 1.0
    spec, _ = sd.make_run(tmp_path / 's', steps=3, date_at='start')
    t = S.block_timing(S.Experiment(spec), list(range(1, 7)))
    assert t['verdict'] == 'start' and float(t['first_block_after_scan_in_real']) == 0.0
    spec, _ = sd.make_run(tmp_path / 'n', steps=3, mca_dates=False)
    assert S.block_timing(S.Experiment(spec), list(range(1, 7)))['verdict'] == 'no #D in the blocks'


def test_dynamics_summary_follows_the_truth(surveyed):
    """The changes from the first three exposures to the last three, against the synthetic truth."""
    d = {(r['quantity'], r['peak']): r for r in _rows(surveyed / 'dynamics.csv')}
    tg = np.array([sd.FIRST + k * sd.PERIOD + j * (sd.COUNT + sd.OVERHEAD) + sd.COUNT / 2 - sd.FIRST
                   for k in range(6) for j in range(3)])
    amp, col, sig = sd.gid_truth(tg)
    want_h = amp[-3:].mean() / amp[:3].mean() - 1
    want_w = sig[-3:].mean() / sig[:3].mean() - 1
    assert float(d['height', '1']['change']) == pytest.approx(want_h, abs=0.02)
    assert float(d['fwhm', '1']['change']) == pytest.approx(want_w, abs=0.02)
    assert float(d['centre', '1']['change']) > 0 and float(d['d', '1']['change']) < 0
    assert float(d['coherence', '1']['change']) > 0 and float(d['area', '1']['frames_fitted']) == 1
    assert float(d['line', '']['change']) < -0.5 and float(d['line', '']['rank_r_time']) == -1
    assert float(d['area_vs_line_r', '1']['change']) < -0.9          # the rod grows as the line fades
    key = _rows(surveyed / 'runs_key.csv')[0]
    assert float(key['line_kev']) == pytest.approx(6.4, abs=0.05) and key['error'] == ''


def test_tables_carry_labels_only(surveyed):
    for name in ('runs.csv', 'timing.csv', 'dynamics.csv'):
        text = (surveyed / name).read_text()
        assert 'synthetic_run' not in text and 'dyn,' not in text and str(surveyed) not in text
        head = text.split('\n')[0].split(',')
        assert 'scan' not in head and 'file' not in head and 'line_kev' not in head
        assert not any(h.startswith('t_') or h in ('centre_value', 'energy') for h in head)
    key = (surveyed / 'runs_key.csv').read_text()
    assert 'synthetic_run' in key and 'line_kev' in key


def test_out_is_guarded_for_private_files(tmp_path):
    private = [str(tmp_path / 'somewhere' / 'file')]
    with pytest.raises(SystemExit):
        S.guard(os.path.join(ROOT, 'docs', 'studies', 'x'), private)
    S.guard(os.path.join(ROOT, 'sample_data', 'private', 'dynamics_run'), private)     # allowed
    S.guard(str(tmp_path / 'out'), private)                                            # outside the repository
    S.guard(os.path.join(ROOT, 'docs', 'studies', 'x'), [NX])                          # public
    S.guard(os.path.join(ROOT, 'docs', 'studies', 'x'), private, synthetic=True)


def test_nx_has_no_interleaved_run(tmp_path):
    if not os.path.exists(NX):
        pytest.skip('NX_school data not present')
    runs, timing_rows, dyn, key = S.survey(str(tmp_path), [NX], line='auto')
    assert runs == [] and key == []
    assert _rows(tmp_path / 'runs.csv') == []
