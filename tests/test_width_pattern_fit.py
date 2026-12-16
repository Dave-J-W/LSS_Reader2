"""fitstudies.width_pattern_fit (#458): the codes' transforms, the truths and the tables, and the study's committed
tables and figure numbers (docs/studies/width_pattern/, from xrf-fitbench with the study, #648). Synthetic only."""
import csv
import math
import os
import shutil

import numpy as np
import pytest

from fitstudies import width_pattern_fit as wp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDY = os.path.join(ROOT, wp.STUDY)

PATTERN = np.array([0.02, -0.01, -0.02, 0.01])


def test_rebin_sums_whole_blocks():
    e = np.arange(10, dtype=float)
    ys = [np.arange(10, dtype=float), np.ones(10)]
    er, yr = wp.rebin(e, ys, 4)
    assert np.allclose(er, [1.5, 5.5])                     # a partial block at the end is dropped
    assert np.allclose(yr[0], [6, 22]) and np.allclose(yr[1], [4, 4])


@pytest.fixture(scope='module')
def spectrum():
    return wp.spectrum(0, 20, 1.0)                          # 614 channels, the module's pattern


def test_codes_transform_as_described(spectrum):
    w = spectrum
    n = len(w.energy)
    y = np.full(n, 100.0)
    none = dict(found=False, period=None, amplitude=None)
    found = dict(found=True, period=4, amplitude=PATTERN)
    for code in ('as_is', 'divided', 'rebinned'):                # nothing found: as is
        d = wp.apply_code(code, w, [y], none)[0]
        assert np.allclose(d[:, 0], w.energy) and np.allclose(d[:, 1], y) and np.allclose(d[:, 2], 10.0)
    d = wp.apply_code('as_is', w, [y], found)[0]                 # as is, whatever the test found
    assert np.allclose(d[:, 1], y) and np.allclose(d[:, 2], 10.0)
    d = wp.apply_code('divided', w, [y], found)[0]
    f = 1 + PATTERN[np.arange(n) % 4]
    assert np.allclose(d[:, 1], y / f) and np.allclose(d[:, 2], 10.0 / f)
    two = dict(found=True, period=2, amplitude=np.array([0.01, -0.01]))
    d = wp.apply_code('divided', w, [y], two)[0]                 # the found period, not 4
    assert np.allclose(d[:, 1], y / (1 + two['amplitude'][np.arange(n) % 2]))
    d = wp.apply_code('rebinned', w, [y], found)[0]
    m = (n // 4) * 4
    assert len(d) == n // 4 and np.allclose(d[:, 1], 400.0) and np.allclose(d[:, 2], 20.0)
    assert np.allclose(d[:, 0], w.energy[:m].reshape(-1, 4).mean(axis=1))
    for test in (none, found):                                  # the true widths, found or not
        d = wp.apply_code('oracle', w, [y], test)[0]
        assert np.allclose(d[:, 1], y / w.truth.periodic) and np.allclose(d[:, 2], 10.0 / w.truth.periodic)
    assert not np.allclose(w.truth.periodic, 1.0)


def test_the_channel_widths_give_the_channels():
    """The study's three channel widths over its range (the committed table's levels are checked with the study's
    outputs, which come to the reader with the studies, #648)."""
    assert [wp.channels_of(ev) for ev in wp.CHANNEL_EV] == [4096, 1229, 614]


def _fake_fit(data):
    """A perfect counter: every spectrum's area is its counts times the mean channel width (keV)."""
    areas, errs = [], []
    for d in data:
        kev = float(np.mean(np.diff(d[:, 0])))
        areas.append(float(np.sum(d[:, 1])) * kev)
        errs.append(math.sqrt(float(np.sum(d[:, 1]))) * kev)
    return np.array(areas), np.array(errs), np.zeros(len(areas)), 1.0, False


def test_run_rep_truths(monkeypatch):
    """Each code is read against its own truth: with no pattern, as is and rebinned read 0 noise-free and agree with
    0 within their errors (the rebinned truth holds p times the area; a truth fitted at the series' own total or a
    level in area units fails here)."""
    from lss_core.fitcore import mca_checks
    monkeypatch.setattr(wp, 'fit', _fake_fit)
    monkeypatch.setattr(mca_checks, 'channel_width_pattern', lambda c, **k: dict(
        found=True, period=4, amplitude=PATTERN, refused=False, weights=np.ones(len(c))))
    series, clean = wp.run_rep((0, 20))
    assert len(clean) == len(wp.SCALES) * len(wp.CODES)
    assert len(series) == len(wp.SCALES) * len(wp.COUNTS) * len(wp.CODES)
    for r in clean:
        if r['scale'] == 0.0 and r['code'] in ('as_is', 'rebinned'):
            assert abs(float(r['clean_rel'])) < 1e-9, r
    for r in series:
        if r['scale'] == 0.0 and r['code'] in ('as_is', 'rebinned'):
            assert abs(float(r['mean_rel'])) < 5 * float(r['mean_err_rel']), r
            assert abs(float(r['mean_err_rel']) * math.sqrt(wp.SERIES * r['counts']) - 1) < 0.1, r


def test_run_rep_leaves_the_fit_code_as_it_was(monkeypatch):
    """#694: run_rep in a process that goes on (this one) leaves fitcore's xeray_fit as it found it. It once put in
    the stub meant for the study's pool workers, which runs no fit, and the GUI tests that pytest-xdist later gave the
    same worker saw every XeRay fit 'not run (width_pattern_fit)'."""
    from lss_core.fitcore import fluorescence as fluo
    from lss_core.fitcore import mca_checks
    was = fluo.xeray_fit
    monkeypatch.setattr(wp, 'fit', _fake_fit)
    monkeypatch.setattr(mca_checks, 'channel_width_pattern', lambda c, **k: dict(
        found=True, period=4, amplitude=PATTERN, refused=False, weights=np.ones(len(c))))
    wp.run_rep((0, 20))
    assert fluo.xeray_fit is was


def _series_row(code, mean_rel, pull_mean, pull_sd, cov68, n=2, ev=3, scale=1.0, counts=1e3):
    return dict(ev=ev, scale=scale, counts=counts, code=code, n=n, mean_rel=repr(mean_rel), mean_err_rel='0.01',
                width_err_rel='0.002', pull_mean=repr(pull_mean), pull_sd=repr(pull_sd), cov68=cov68, chi2_dof='1.5',
                fallback=0, found=1, refused=0)


def test_table_pools_the_series():
    rows = [_series_row('oracle', 0.0, 0.0, 1.0, 1), _series_row('oracle', 0.04, 3.0, 0.0, 0),
            _series_row('rebinned', 0.01, 0.0, 1.0, 2), _series_row('rebinned', 0.03, 0.0, 1.0, 1)]
    t = wp.table(rows)
    assert [r['code'] for r in t] == ['rebinned', 'oracle']            # CODES' order, not the alphabet's
    o = t[1]
    assert float(o['pull_sd']) == pytest.approx(math.sqrt(2.75))      # the pooled SD about the overall mean
    assert float(o['bias']) == pytest.approx(0.02)
    assert float(o['bias_se']) == pytest.approx(np.std([0.0, 0.04], ddof=1) / math.sqrt(2))
    assert float(o['coverage_68']) == pytest.approx(1 / 4) and float(t[0]['coverage_68']) == pytest.approx(3 / 4)
    assert float(o['width_err']) == pytest.approx(0.002) and o['series'] == 2


def test_spectra_counts_one_spectrum_against_a_series():
    rows = [dict(ev=3, scale=1.0, counts=1000, code='as_is', series_err='0.01')]
    clean = [dict(ev='3', scale='1.0', rep=str(k), code='as_is', clean_rel=repr(v)) for k, v in
             enumerate((0.005, -0.02, 0.03))]
    s = wp.spectra(rows, clean)[0]
    assert s['seeds'] == 3 and s['over_1'] == 2 and float(s['largest']) == pytest.approx(3.0)


def _rows(name):
    with open(os.path.join(STUDY, name), newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def test_levels_are_counts_of_the_line():
    """The levels are counts of the line per spectrum, Fit lines' area (counts x keV) over the channel's keV: a
    series mean's error then is about 1.4 / sqrt(10 N) of the line, where N counts (a box sum with its background).
    In area units the product would be 0.08 to 0.2."""
    assert [wp.channels_of(ev) for ev in wp.CHANNEL_EV] == [4096, 1229, 614]
    for r in _rows('table.csv'):
        if r['code'] == 'as_is' and float(r['scale']) == 0.0:
            assert 1.0 < float(r['series_err']) * math.sqrt(wp.SERIES * float(r['counts'])) < 2.0, r


def test_committed_tables_are_complete():
    rows = _rows('table.csv')
    keys = {(int(r['ev']), float(r['scale']), int(r['counts']), r['code']) for r in rows}
    assert len(rows) == len(keys) == len(wp.CHANNEL_EV) * len(wp.SCALES) * len(wp.COUNTS) * len(wp.CODES)
    assert all(r['series'] == '30' for r in rows)
    for r in rows:
        if float(r['scale']) == 0.0:                       # no pattern: every code reads the same (the true widths
            same = [x for x in rows if x['ev'] == r['ev'] and x['scale'] == r['scale'] and x['counts'] == r['counts']]
            b = [float(x['bias']) for x in same]          # are (1 + e) - e there, 1 to rounding)
            assert max(b) - min(b) < 1e-8 and all(x['found'] == '0' for x in same)
    clean = _rows('clean.csv')
    assert len(clean) == len(wp.CHANNEL_EV) * len(wp.SCALES) * 30 * len(wp.CODES)
    by = {}
    for r in clean:
        by.setdefault((r['ev'], r['rep'], r['code']), set()).add(float(r['scale']))
        if float(r['scale']) == 0.0:
            assert abs(float(r['clean_rel'])) < 1e-6, r
    assert all(v == set(wp.SCALES) for v in by.values())
    test = {}
    for r in clean:                                         # one width test per case, whatever the code
        test.setdefault((r['ev'], r['scale'], r['rep']), set()).add((r['found'], r['period']))
    assert all(len(v) == 1 for v in test.values())
    assert len(_rows('spectra.csv')) == len(rows)


def test_figure_numbers_remake(tmp_path, monkeypatch):
    """The figure's numbers.csv is remade from the committed tables alone (into tmp_path, never over the study)."""
    from fitstudies import width_pattern_fit_figures as figs
    for name in ('table.csv', 'clean.csv'):
        shutil.copy(os.path.join(STUDY, name), tmp_path / name)
    monkeypatch.setattr(wp, 'STUDY', str(tmp_path))
    figs.main()
    with open(tmp_path / 'numbers.csv', 'rb') as a, open(os.path.join(STUDY, 'numbers.csv'), 'rb') as b:
        # the remade file must be LF bytes exactly; only a Windows checkout's CRLF conversion is undone on the
        # committed side (git stores it with LF: CI on Linux failed when the writer used CRLF)
        assert a.read() == b.read().replace(b'\r\n', b'\n')
