"""The real-tail conditions (2026-12-05): synthetic lines with the tails real readouts have, kept apart from the
committed design (fitstudies/xrf_shootout.tail_conditions). The bench's run of them (xrf-fitbench's
``fitbench.grid.TAILS_*`` and ``fitbench.runs.TAILS_RUNS``) and the template fit's blank for them are checked in
xrf-fitbench, which imports these conditions from the reader (#648)."""
import numpy as np
import pytest
from dataclasses import replace

from fitstudies import xrf_shootout as xs
from synthetic import mca, mca_more as mm


def _parts(s):
    return {k: np.asarray(v) for k, v in s.parts.items()}


def test_no_line_detector_is_the_same_spectrum_bit_for_bit():
    """line_detector=None, or the same detector, changes nothing: every committed draw stays."""
    for name in ('hard', 'measured', 'zn_cu_1', 'co_by_fe'):
        c = xs.conditions()[name]
        a, b = c.spectrum(), replace(c, line_detector=c.detector).spectrum()
        assert np.array_equal(a.expected, b.expected), name
        assert c.line_detector is None


def test_the_line_detector_shapes_the_lines_only():
    """The scatter's parts are the scatter detector's; the lines' parts are the line detector's."""
    c = xs.tail_conditions()['realtail_B_zn_cu_3']
    s = c.spectrum()
    scatter = mm.spectrum({}, c.elastic, c.beam, c.detector, c.background, c.slope, compton=c.compton)
    lines = mm.spectrum(c.lines, 0.0, c.beam, c.line_detector, 0.0, 0.0, compton=c.compton)
    ps, pl = _parts(scatter), _parts(lines)
    for k, v in _parts(s).items():
        want = ps.get(k, 0.0) + pl.get(k, 0.0)
        assert np.allclose(v, want, rtol=1e-12, atol=1e-12), k
    # the lines carry the line shape's tail: readout B's real lines put 45.8 % of their photons in the tail
    tail = sum(v.sum() for (src, kind), v in s.parts.items() if src.startswith('Zn K') and kind == 'tail')
    assert tail / xs.mm.family_photons(s, 'Zn K') == pytest.approx(0.458, abs=0.01)


def test_the_tails_are_the_measured_ones_with_the_same_width():
    for ro, (beam, det, line_det) in xs.REAL_TAILS.items():
        assert (line_det.noise, line_det.fano, line_det.escape) == (det.noise, det.fano, det.escape), ro
    beam, det, line_det = xs.REAL_TAILS['A']
    assert det == xs.MEASURED_DET and beam == xs.MEASURED_BEAM
    assert (line_det.tail, line_det.tail_slope, line_det.shelf) == (0.034, 0.056, 0.126)
    _, det, line_det = xs.REAL_TAILS['B']
    assert (det.tail, det.tail_slope, det.shelf) == (0.052, 0.338, 0.008)
    assert (line_det.tail, line_det.tail_slope, line_det.shelf) == (0.458, 0.058, 0.0)
    from fitstudies import xrf_blanks as xb
    for ro in 'AB':
        want = xb.LINE_SHAPES['line'][ro]
        got = xs.REAL_TAILS[ro][2]
        assert all(getattr(got, k) == v for k, v in want.items()), ro


def test_the_real_tail_conditions_stay_out_of_the_committed_design():
    t, full = xs.tail_conditions(), xs.conditions()
    assert len(t) == 10                                 # the bench's grid runs these by name (TAILS_CONDITIONS)
    assert not set(t) & set(full) and not set(t) & set(xs.series_conditions())
    assert all(c.line_detector is None for c in full.values())
    # their seeds never meet a committed condition's
    seeds = [xs.condition_index(n) for n in t]
    assert seeds == list(range(xs.TAILS_SEED_OFFSET, xs.TAILS_SEED_OFFSET + len(t)))
    assert len(full) < xs.TAILS_SEED_OFFSET and xs.condition_index('hard') == list(full).index('hard')
    # the twin the bench calibrates on draws its line with the line shape too
    c = t['realtail_A']
    assert c.twin().line_detector == c.line_detector


def test_a_real_tail_condition_runs_end_to_end(tmp_path):
    """The shootout takes a real-tail condition by name and scores it (two series of the window method)."""
    out = tmp_path / 'run'
    xs.main(['--out', str(out), '--design', 'conditions', '--conditions', 'realtail_A_strong',
             '--replicates', '2', '--chunk', '2', '--jobs', '1', '--methods', 'window'])
    import csv
    with open(out / 'scores.csv', encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    assert [(r['condition'], r['method']) for r in rows] == [('realtail_A_strong', 'window')]
    assert int(rows[0]['n']) == 20 and int(rows[0]['failed']) == 0
