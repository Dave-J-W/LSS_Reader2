"""The sum fit's choice of minimum (the owner's rule of 2026-12-04; #441 and #446): the series' sum is
fitted from a fixed grid of starts and the lowest χ² of the ok results is kept (``peaks._fit_group``'s
``multistart``), and Fit lines uses the sum's line, its width fitted, only where its χ² is lower than the
detector-width fit's by more than ``fluorescence.LINE_DELTA_CHI2`` (else the fallback at the detector's width). The
data are synthetic, with a known truth: #446's (C102's) set, Cu Kα on #407's curved background
(``fitstudies.sum_fit_choice.curved``). The study: ``docs/studies/sum_fit_choice/``."""
import dataclasses
import threading

import numpy as np
import pytest
import scipy.optimize

from fitstudies import sum_fit_choice as sfc
from lss_core.fitcore import fluorescence as fluo, peaks
from lss_core.fitcore.elements import UNCHECKED

FW = fluo.detector_fwhm(sfc.LINE)


def _fit(data, **kw):
    return fluo.fit_line_series(data, sfc.box_options(), strip_escapes=False, limits_when_refused=False, **kw)


def _areas(b):
    return [r.peaks[b['j']].area for r in b['each']]


def _sum_fit(data):
    """The sum's free-width fit as Fit lines makes it (its box as the window)."""
    o = sfc.box_options()
    lo, hi = o.x_range
    o = dataclasses.replace(o, window=max(abs(sfc.LINE - lo), abs(hi - sfc.LINE)))
    x = data[0][:, 0]
    ref, _ = peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], o, weights='poisson')
    return ref


def _this_thread(real, stand_in):
    """curve_fit's stand-in for the calls made on this thread, the real curve_fit for any other: an earlier test's
    worker thread still fitting is neither counted nor changed (#851's flake, quick 3/4: 5 calls counted for 3)."""
    owner = threading.get_ident()
    return lambda *a, **k: (stand_in if threading.get_ident() == owner else real)(*a, **k)


def _first_start_to_a_spike(monkeypatch):
    """The first curve_fit call of each sum fit (the seeds' start's unweighted fit) ends on a sub-channel spike at
    7.918 keV, as two narrow starts did on one machine in #446: the stand-in makes the path's choice on any CPU."""
    real, calls = scipy.optimize.curve_fit, []

    def fake(f, x, y, p0=None, **k):
        calls.append(len(x))
        if len(calls) == 1:
            q = np.array(p0, float)
            q[1], q[2] = 7.918, 0.005
            try:
                return real(f, x, y, p0=q, **dict(k, max_nfev=1))
            except RuntimeError:
                return q, np.eye(len(q))
        return real(f, x, y, p0=p0, **k)
    monkeypatch.setattr(scipy.optimize, 'curve_fit', _this_thread(real, fake))
    return calls


def test_the_grid_finds_the_line_where_the_first_start_found_a_spike(monkeypatch):
    """#446: a line 1.4 × the detector's width (1500 counts per spectrum) whose first start ends on a spike: the
    grid's starts reach the line and its χ² is the lowest of the ok results, so the sum's fit is the same as without
    the spike. Before, the spike (or, on another computer, a peak at the box's edge) was kept, not ok, and the
    series fell back on that machine only."""
    data = sfc.curved(np.random.default_rng([420, 4, 0]), 1500, wide=1.4)
    plain = _sum_fit(data)
    calls = _first_start_to_a_spike(monkeypatch)
    spiked = _sum_fit(data)
    assert len(calls) > 1 and plain.ok and spiked.ok
    for p in (plain.peaks[0], spiked.peaks[0]):
        assert 1.0 < p.fwhm / FW < 1.5 and abs(p.centre - sfc.LINE) < 0.25 * FW
    assert spiked.peaks[0].fwhm == pytest.approx(plain.peaks[0].fwhm, rel=1e-6)


@pytest.mark.parametrize('line_test', [False, True])
def test_the_decision_does_not_follow_the_optimisers_path(monkeypatch, line_test):
    """#441: the same series reads the same whichever path the optimiser took, with the grid alone (``line_test``
    False: ``LINE_DELTA_CHI2`` off) and with the line test. (1) A clear line 1.4 × the detector's width, 6000
    counts per spectrum, its first start sent onto a spike: from the seeds' start alone (``START_WIDTHS = ()``) it
    then falls back, its mean area 58.8 → 32.9; with the grid it keeps its line and its areas. (2) Every start's
    last digits perturbed (relative 1e-9, then 1e-6, as another CPU's BLAS kernels perturb the path) on three
    series whose decision differed between builds before the rule (1.4 × at 600 counts rep 128 and at 1500 rep 0,
    1.0 × at 1500 rep 189): from the seeds' start alone, with the line test off, their decision followed the
    perturbation in 6, 5 and 4 of 6 such draws (2026-12-05); with the grid, in none, the areas within 1e-4."""
    if not line_test:
        monkeypatch.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
    data = sfc.curved(np.random.default_rng([420, 4, 0]), 6000, wide=1.4)
    a = _fit(data)
    with monkeypatch.context() as m:
        _first_start_to_a_spike(m)
        b = _fit(data)
    assert not a['fallback'] and not b['fallback']
    assert _areas(b) == pytest.approx(_areas(a), rel=1e-6)
    cases = [sfc.curved(np.random.default_rng([420, 4, 128]), 600, wide=1.4),
             sfc.curved(np.random.default_rng([420, 4, 0]), 1500, wide=1.4),
             sfc.curved(np.random.default_rng([420, 4, 189]), 1500, wide=1.0)]
    plain = [_fit(d) for d in cases]
    real = scipy.optimize.curve_fit
    for scale, seed in ((1e-9, 0), (1e-6, 1)):
        rng = np.random.default_rng(seed)

        def jitter(f, x, y, p0=None, **k):
            q = np.array(p0, float) * (1 + scale * rng.standard_normal(len(p0)))
            return real(f, x, y, p0=q, **k)
        with monkeypatch.context() as m:
            m.setattr(scipy.optimize, 'curve_fit', _this_thread(real, jitter))
            for i, (d, a) in enumerate(zip(cases, plain)):
                b = _fit(d)
                assert bool(b['fallback']) == bool(a['fallback']), (scale, i)
                assert _areas(b) == pytest.approx(_areas(a), rel=1e-4, abs=1e-9), (scale, i)


@pytest.mark.parametrize('curve, reps, tested', [(1.0, range(8), False), (0.0, range(8), False),
                                                 (1.0, (9, 27), True), (0.0, (14, 15), True)])
def test_a_series_with_no_line_falls_back(curve, reps, tested):
    """#441: no line, series of 10 on the curved and on the flat background (the seeds of the study's no-line
    set). The grid's lowest ok minimum is either one that ``credible_line`` refuses before the line test
    (``delta_chi2`` None; on the PC this was written on, reps 0 to 7 of each: 14 peaks 0.03 to 0.30 × the
    detector's width, 5 of them sub-channel, one centre off the line, one bump 3.3 × as wide), or a noise bump
    that passes that check (curved 9 and 27, flat 14 and 15, the study's: 0.6 to 0.9 × the detector's width, its χ²
    only 1.3 to 9.5 below the detector-width fit's, not 25). Either way the series falls back, so no machine reads
    a noise bump as a line. Which way can differ between machines: on GitHub's runner the lowest minimum of curved
    rep 3 is a bump that passes the check (Δχ² 2.7), and the line test refuses it. So every seed must fall back,
    by either way, and each set must show its own way (``tested``: the line test) at least once. The fallback
    reads the noise with its sign: the mean of the 10 readings over its own error (each spectrum's in quadrature,
    over 10) within ±3 (−2.4 to +2.1 here)."""
    gated = []
    for rep in reps:
        b = _fit(sfc.curved(np.random.default_rng([4072, int(curve == 0.0), rep]), 0, curve=curve))
        assert b['fallback'] and b['refused'] == '' and len(b['each']) == 10, rep
        tried = b['delta_chi2'] is not None
        assert not tried or b['delta_chi2'] <= fluo.LINE_DELTA_CHI2, rep
        assert ('lowers its chi2' in b['fallback']) == tried, rep
        gated.append(tried)
        err = np.array([r.peaks[b['j']].area_err for r in b['each']])
        z = np.mean(_areas(b)) / (np.sqrt(np.sum(err ** 2)) / len(err))
        assert abs(z) < 3, rep
    assert tested in gated, gated


def test_a_line_at_the_detectors_width_is_read_there_and_a_clearly_wider_one_from_the_sum():
    """A line at the detector's width is read at it, weak (100 counts per spectrum) or strong (6000), and reads
    right (within 3 errors of the truth, the mean of 10); a line 1.4 × as wide at 6000 counts lowers the χ² by
    153 against the detector-width fit (here; the study's median 175), keeps the sum's line, its width fitted, with
    the width's error beside
    (#420)."""
    for seed, area in (([4461, 1], 100), ([4461, 4], 6000)):
        b = _fit(sfc.curved(np.random.default_rng(seed), area))
        assert b['fallback'] and b['width_err'] is None and b['fallback_kind'] == 'asked', area
        if b['delta_chi2'] is not None:                  # credible_line may have refused it first
            assert b['delta_chi2'] <= fluo.LINE_DELTA_CHI2 and 'lowers its chi2' in b['fallback']
        m = np.mean(_areas(b)) / sfc.STEP
        e = np.mean([r.peaks[b['j']].area_err for r in b['each']]) / sfc.STEP / np.sqrt(10)
        assert abs(m - area) < 3 * e, area
    wide = _fit(sfc.curved(np.random.default_rng([4461, 2]), 6000, wide=1.4))
    assert not wide['fallback'] and wide['delta_chi2'] > 4 * fluo.LINE_DELTA_CHI2 and wide['width_err'] is not None
    assert 1.2 < wide['ref'].peaks[wide['j']].fwhm / FW < 1.6


def test_line_delta_chi2_by_hand():
    """By hand: the weighted linear fit of the sum over the sum fit's window, with a Gaussian at the detector's
    width at the energy asked (the gate) or with the quadratic background alone, less the sum fit's own χ², all
    with the sum's σ."""
    data = sfc.curved(np.random.default_rng([4461, 3]), 6000, wide=1.4)
    b = _fit(data)
    ref, j = b['ref'], b['j']
    x = data[0][:, 0]
    y = np.sum([d[:, 1] for d in data], axis=0)
    s = np.sqrt(np.sum([d[:, 2] ** 2 for d in data], axis=0))
    w = (x >= ref.window[0]) & (x <= ref.window[1])
    u = (x[w] - ref.x0) / ref.xs
    free = np.sum(((y[w] - ref.model(x[w])) / s[w]) ** 2)
    sd = FW / (2 * np.sqrt(2 * np.log(2)))
    for cols, got in (([np.exp(-0.5 * ((x[w] - sfc.LINE) / sd) ** 2)], b['delta_chi2']),
                      ([], fluo.line_delta_chi2(x, data, None, 0.0, ref, j))):
        A = np.column_stack(cols + [np.ones_like(u), u, u ** 2])
        c = np.linalg.lstsq(A / s[w, None], y[w] / s[w], rcond=None)[0]
        assert got == pytest.approx(np.sum(((y[w] - A @ c) / s[w]) ** 2) - free, rel=1e-9)
    assert free / (w.sum() - 6) == pytest.approx(ref.chi2_dof, rel=1e-9)
    assert fluo.line_delta_chi2(x, data, None, 0.0, ref, j) > b['delta_chi2'] > 0


def test_the_gate_needs_the_check_a_free_width_and_a_line_energy():
    """No gate (``delta_chi2`` None, the sum's line used as before) without the check, with the width fixed, with no
    line energy (no centre asked) or with no box; with ``fallback=False`` a gated series gets the unchecked fit's
    number, said so, as a line ``credible_line`` refuses (#739 step 9b, a deliberate change: before, no number)."""
    data = sfc.curved(np.random.default_rng([4461, 2]), 600)
    o = sfc.box_options()
    off = fluo.fit_line_series(data, o, strip_escapes=False, credible=False, limits_when_refused=False)
    assert off['delta_chi2'] is None and not off['fallback'] and off['each']
    fixed = fluo.fit_line_series(data, dataclasses.replace(o, fwhm=FW), strip_escapes=False,
                                 limits_when_refused=False)
    assert fixed['delta_chi2'] is None and not fixed['fallback']
    for name, opts in (('no centre', dataclasses.replace(o, centres=())),
                       ('no box', dataclasses.replace(o, x_range=None))):
        ungated = fluo.fit_line_series(data, opts, strip_escapes=False, limits_when_refused=False)
        assert ungated['delta_chi2'] is None and not ungated['fallback'] and len(ungated['each']) == 10, name
    gated = _fit(data)
    assert gated['delta_chi2'] is not None and gated['delta_chi2'] <= fluo.LINE_DELTA_CHI2 and gated['fallback']
    bare = _fit(data, fallback=False)
    assert bare['each'] and bare['refused'] == '' and 'lowers its chi2' in bare['fit_lines_refused']
    assert bare['fallback'].startswith(UNCHECKED)


def test_the_grid_is_fixed():
    """The grid is the owner's rule's: the line asked for and half a detector width either side, at 0.25, 0.5, 1 and
    2 detector widths on Fit lines' box (a span of 4 widths)."""
    assert peaks.START_CENTRES == (0.0, -0.125, 0.125) and peaks.START_WIDTHS == (0.0625, 0.125, 0.25, 0.5)
    assert fluo.LINE_DELTA_CHI2 == 25.0
