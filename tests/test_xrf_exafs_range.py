"""The EXAFS-range design study (tests/tools/xrf_exafs_range.py, #276 task 2): its longer scan, its conditions,
the Compton crossing, the per-bin score and usable-range rule, and the page it renders. No scan's scatter is built
here (about 50 s a target): the score is checked on noisy copies of the truth's own photons."""
import csv
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import xrf_exafs as xe          # noqa: E402
import xrf_exafs_range as xr    # noqa: E402
from synthetic import mca      # noqa: E402

CONDS, IDX = xr.conditions()


def test_the_short_scan_is_xrf_exafs_and_the_long_one_continues_it_at_the_same_k_step():
    assert np.array_equal(xr.scan_offsets(600), xe.scan_offsets())
    d = xr.scan_offsets(1000)
    assert len(d) == 102 and np.array_equal(d[:80], xe.scan_offsets())
    assert 990 < d[-1] <= 1000
    k = xe.k_of(d[d >= xe.CHI_FROM])
    assert np.allclose(np.diff(k), xr.K_STEP)


def test_the_design_and_its_seed_indices_do_not_depend_on_the_slice():
    assert len(CONDS) == 6 * 2 * 3
    assert sorted(set(IDX.values())) == list(range(18))     # one seed index per target x N0
    assert IDX['cu_e600_n1000'] == IDX['cu_e1000_n1000'] != IDX['cu_e1000_n10000']
    part, idx = xr.conditions(['br'], (1000.0,), (1000.0,))
    assert list(part) == ['br_e1000_n1000'] and idx == IDX
    # the two ranges of a target have different beams, so xrf_exafs's caches (keyed by the beam) keep them apart
    a, b = CONDS['cu_e600_n1000'], CONDS['cu_e1000_n1000']
    assert a.beam != b.beam and len(a.offsets) == 80 and len(b.offsets) == 102
    assert b.beam.energy == pytest.approx(b.energies[-1]) and b.beam.angle == pytest.approx(91.2)


def test_fe_takes_its_line_ratios_at_the_tables_first_beam_and_the_others_at_the_scan_top():
    fe = CONDS['fe_e600_n1000']
    assert fe.energies[-1] < 8.5 and fe.line_beam == pytest.approx(8.5)
    for name in ('ni_e600_n1000', 'cu_e1000_n1000', 'br_e600_n1000'):
        c = CONDS[name]
        assert c.line_beam == pytest.approx(c.energies[-1])
    # Fe's line is there: one photon of the family in its unit line, and its conditions name it
    u = xe._unit_line(fe)
    assert sum(v for s, v in u.photons.items() if s.startswith('Fe K ')) == pytest.approx(1.0)
    assert fe.xcond().elements == ['Fe K'] and fe.xcond(0).elements == ['Fe K']
    assert fe.xcond(0).beam.energy == pytest.approx(fe.energies[0])
    assert fe.xcond_at(7.5).beam.energy == pytest.approx(7.5) and fe.xcond_at(7.5).line_beam == pytest.approx(8.5)


def test_the_compton_peak_crosses_kbeta_just_above_every_edge_and_kalpha_below_every_scan():
    for name, c in CONDS.items():
        if not name.endswith('_n1000'):
            continue
        x = xr.crossing(c)
        assert mca.compton_energy(x['kb_cross_kev'], c.beam.angle) == pytest.approx(x['kb_kev'], abs=1e-9)
        assert mca.compton_energy(x['ka_cross_kev'], c.beam.angle) == pytest.approx(x['ka_kev'], abs=1e-9)
        assert 0 < x['kb_cross_d_ev'] < 300, name
        assert x['ka_cross_where'] == 'below the scan', name
        assert x['kb_band_d_lo_ev'] < x['kb_cross_d_ev'] < x['kb_band_d_hi_ev']
        assert x['ka_kev'] < x['kb_kev'] < c.edge_kev


def test_the_benchs_own_floor_is_far_below_the_truth_in_every_bin():
    for name, c in CONDS.items():
        k = xe.k_of(c.offsets)
        t = xe.chi_true(k) * k ** 2
        z = xe.normalise(c.offsets, c.photons())
        rows = xr.bin_scores(k, np.array([z['chi'] * k ** 2] * 4), None, z['chi'] * k ** 2, t)
        assert rows and all(r['usable'] != 'refused' for r in rows), name
        assert max(r['bin_hi'] for r in rows) == (13 if c.top_ev == 600 else 16)


def _noisy(c, sd_rel, n, seed=1):
    """n scans of the truth's photons with Gaussian noise of sd_rel x N0 per point, as k²χ arrays."""
    rng = np.random.default_rng(seed)
    d = c.offsets
    k = xe.k_of(d)
    C = []
    for _ in range(n):
        y = c.photons() + rng.normal(0, sd_rel * c.n0, len(d))
        C.append(xe.normalise(d, y)['chi'] * k ** 2)
    return k, np.array(C)


def test_the_noise_and_the_rule_follow_the_noise_that_was_put_in():
    c = CONDS['cu_e1000_n1000']
    t = xe.chi_true(xe.k_of(c.offsets)) * xe.k_of(c.offsets) ** 2
    bench = xe.normalise(c.offsets, c.photons())['chi'] * xe.k_of(c.offsets) ** 2
    k, C = _noisy(c, 0.003, 60)
    rows = xr.bin_scores(k, C, bench, bench, t)
    for r in rows:
        kb = k[(k >= r['bin_lo']) & (k < r['bin_hi'])]
        put = xr._rms(0.003 * kb ** 2)            # one point's k²χ noise is sd_rel k² (the step is N0)
        if r['bin_lo'] >= 4:
            assert r['noise'] == pytest.approx(put, rel=0.2)
        else:                                     # k 3-4: the background's end adds to it (measured: x 1.45)
            assert put < r['noise'] < 1.7 * put
        assert r['bias'] < 0.5 * r['noise'] + 0.02          # no bias was put in: what is left is the mean's noise
        assert r['usable'] == ('yes' if r['noise'] < r['truth_rms'] else 'no')
        assert r['floor_nf'] == pytest.approx(r['floor_bench'])
    lo, hi, stops = xr.usable_range(rows)
    assert lo == 3.0 and 8 < hi < 16 and stops.endswith('noise')
    # a bias of a third of the truth's RMS fails nothing; a bias of the truth's RMS fails every bin
    for share, want in ((0.0, True), (1.2, False)):
        rows = xr.bin_scores(k, C + share * t, None, bench, t)
        assert any(r['usable'] == 'yes' for r in rows) is want


def test_bins_without_values_are_refused_and_the_range_is_the_longest_run():
    c = CONDS['zn_e600_n1000']
    t = xe.chi_true(xe.k_of(c.offsets)) * xe.k_of(c.offsets) ** 2
    bench = xe.normalise(c.offsets, c.photons())['chi'] * xe.k_of(c.offsets) ** 2
    k, C = _noisy(c, 0.0005, 10)
    C[:, (k >= 5) & (k < 6)] = np.nan                       # no χ in k 5-6
    rows = xr.bin_scores(k, C, None, bench, t)
    by = {r['bin_lo']: r for r in rows}
    assert by[5.0]['usable'] == 'refused' and by[5.0]['why'].startswith('no χ')
    lo, hi, stops = xr.usable_range(rows)
    assert lo == 6.0 and hi == pytest.approx(k[-1])          # 6-12.55 is longer than 3-5
    assert stops.startswith('the end of the scan')
    assert xr.usable_range([dict(bin_lo=3.0, bin_hi=4.0, k_last=3.9, usable='no', why='noise')])[0] is None


def _read(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def test_render_writes_the_page_the_table_and_the_figures_without_a_path(tmp_path):
    """score() on noisy copies of the truth (as if a method had returned them), then the page."""
    conds = {n: CONDS[n] for n in ('fe_e600_n10000', 'fe_e1000_n10000', 'br_e1000_n10000')}
    rows, rng = [], np.random.default_rng(3)
    for name, c in conds.items():
        y = c.photons()
        for rep in (-1, 0, 1, 2, 3):
            v = y if rep < 0 else y + rng.normal(0, np.sqrt(y + 50))
            for p, e in enumerate(v):
                rows.append((name, rep, p, 'p1p3', float(e), 1.0, 0.001))
    ks = {n: {'p1p3': (1.0, 0.0)} for n in conds}
    brows, rrows = xr.score(rows, ks, conds, ['p1p3'], ['template:win=2/series=1'])
    run = tmp_path / 'run'
    run.mkdir()
    xr.write(str(run / 'range_bins.csv'), brows, xr.BIN_COLUMNS)
    xr.write(str(run / 'ranges.csv'), rrows, xr.RANGE_COLUMNS)
    cross = []
    for c in conds.values():
        x = xr.crossing(c)
        x.update(box_scatter_start=700.0, box_scatter_edge=500.0, box_scatter_top=100.0)
        cross.append(x)
    xr.xs.write_csv(str(run / 'crossings.csv'), cross)
    xr.xs.write_csv(str(run / 'conditions.csv'), [dict(condition=n, replicates=4) for n in conds])
    to = tmp_path / 'page'
    xr.main(['--render', str(run), '--to', str(to)])
    md = (to / 'exafs_range.md').read_text(encoding='utf-8')
    for f in ('exafs_range.csv', 'exafs_range_crossing.png', 'exafs_range_noise_n10000.png'):
        assert (to / f).is_file(), f
    assert str(tmp_path) not in md and ':\\' not in md and 'Users' not in md
    assert '| Fe K | +600 |' in md and 'not run' in md
    # the Compton shift on the page: the beam less its Compton peak (mca.compton_energy, computed here on its own),
    # Kbeta over the crossings inside the scans, Kalpha apart
    shift = xr.compton_shift_range(_read(run / 'crossings.csv'))
    by = {c.target: c for c in conds.values()}
    want = {'kb': [], 'ka': []}
    for x in cross:
        c = by[x['target']]
        for t in ('kb', 'ka'):
            e = x['%s_cross_kev' % t]
            d = (e - c.edge_kev) * 1000.0
            if t == 'ka' or c.offsets[0] <= d <= c.offsets[-1]:
                want[t].append(e - mca.compton_energy(e, c.beam.angle))
    assert want['kb'] and want['ka']
    for t in ('kb', 'ka'):
        lo, hi = shift[t]
        assert (lo, hi) == (pytest.approx(min(want[t]), abs=1e-4), pytest.approx(max(want[t]), abs=1e-4))
    for x in cross:                                       # per target, Kalpha is crossed at a lower beam: less shift
        assert x['ka_cross_kev'] - x['ka_kev'] < x['kb_cross_kev'] - x['kb_kev']
    assert 0.05 < shift['kb'][0] <= shift['kb'][1] < 0.5
    assert ('%.2f-%.2f keV at the Kβ crossings inside the scans' % shift['kb']) in md
    assert ('%.2f-%.2f keV at the Kα crossings' % shift['ka']) in md
    assert all(math.isnan(v) for t in ('kb', 'ka') for v in xr.compton_shift_range([])[t])
    summ = _read(to / 'exafs_range.csv')
    assert {r['method'] for r in summ} == {'p1p3', 'template:win=2/series=1'}
    ok = [r for r in summ if r['method'] == 'p1p3']
    assert len(ok) == 3 and all(r['k_lo'] == '3' for r in ok)
    assert all(float(r['kb_cross_d_ev']) > 0 for r in ok)
