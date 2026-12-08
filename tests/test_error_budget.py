"""The budget error model (lss_core.errors; owner, 2026-11-17).

The monitor's uncertainty is applied to each whole sum of a frame (box,
line, energy window, background-subtracted net signal), not pixel by
pixel; frames' monitor errors are independent. Formulas:
docs/reports/error_propagation.md. The legacy model must give the old
numbers exactly (test_api, test_ref_export_golden and the tests below).
"""
import os

import numpy as np
import pytest

from lss_core import normalise

from lss_core.fitcore import fluorescence
from lss_core.errors import ErrorModel, MonitorModel, MonitorTerms, as_model, script_kw
from TwoDDetector import TwoDDetector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

BUDGET = ErrorModel('budget')                 # default monitor model: Gaussian, 0.04 %
POISSON = ErrorModel('budget', MonitorModel('counting'))
U0 = 4e-4


def _frame(seed=1, peak=5e4, bg=20.0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:195, 0:487]
    lam = bg + peak * np.exp(-((xx - 240) ** 2 + (yy - 100) ** 2) / 2 / 3.0 ** 2)
    img = rng.poisson(lam).astype(float)
    return img, np.sqrt(img)


def _det(model):
    d = TwoDDetector('Pilatus')
    d.NROWS, d.NCOLS = 195, 487
    d.errors = as_model(model)
    return d


def _box(cx, cy, slit):
    sx, sy = slit[0] - 2, slit[1] - 2
    return np.s_[cy - (sy + 1) // 2:cy + (sy + 1) // 2 + 1, cx - (sx + 1) // 2:cx + (sx + 1) // 2 + 1]


# --- the monitor model -------------------------------------------------------

def test_default_monitor_model_is_gaussian_0p04_percent_at_every_count():
    # owner, 2026-11-17: sigma 0.04 %, constant across counting level
    m = MonitorModel()
    assert m.kind == 'gaussian'
    assert m.relative([1e2, 1e4, 1e7]) == pytest.approx([U0] * 3)
    assert 'SR570' in m.describe()


def test_student_t_is_width_times_scan_scatter_and_propagates_its_sd():
    # owner, 2026-11-17: sigma_scan * t_4, width ~0.94 (0.86-1.01), sigma_scan 0.039 % if unknown
    t = MonitorModel('student_t')
    assert (t.nu, t.width, t.sigma_scan) == (4.0, 0.94, 3.9e-4)
    assert t.scale == pytest.approx(3.666e-4)
    assert t.relative(1e5) == pytest.approx(t.scale * np.sqrt(2.0))      # SD of t_4 = sqrt(2) scale
    t2 = MonitorModel('student_t', sigma_scan=1e-3, width=0.86, nu=3.6)
    assert t2.relative(1.0) == pytest.approx(0.86e-3 * np.sqrt(3.6 / 1.6))
    with pytest.raises(ValueError):
        MonitorModel('student_t', nu=2.0)       # infinite variance


def test_counting_monitor_model():
    m = MonitorModel('counting')
    assert m.relative(1e4) == pytest.approx(1e-2)          # Poisson on the counts
    assert MonitorModel('counting', g=100).relative(1e4) == pytest.approx(1e-3)
    assert MonitorModel('counting', f=0.003, g=1e30).relative(1e6) == pytest.approx(0.003)
    assert MonitorModel('counting', sigma_dark=50, g=1e30).relative(1e4) == pytest.approx(5e-3)


@pytest.mark.parametrize('monitor', [MonitorModel(), MonitorModel('student_t', sigma_scan=3e-4, width=0.9, nu=4.0),
                                     MonitorModel('counting', f=0.001, sigma_dark=2.0, g=10.0)])
def test_model_from_script_keyword_round_trips(monitor):
    m = ErrorModel('budget', monitor)
    kw = script_kw(m)
    assert as_model(eval(kw.split('=', 1)[1])) == m
    assert script_kw(ErrorModel('legacy')) == "errors='legacy'"      # since 2026-11-28 a script always says which
    assert as_model(eval(script_kw(ErrorModel('legacy')).split('=', 1)[1])) == ErrorModel('legacy')
    with pytest.raises(ValueError):
        ErrorModel('poisson')


# --- one frame: a box, and background subtraction ----------------------------

def test_box_sum_carries_monitor_term_on_the_whole_sum():
    img, err = _frame()
    M = 2e5
    d = _det(BUDGET)
    cx, cy = d.peakLocate(img, err, cen=[240, 100], mon=M)
    sig, sigerr = d.sumROI(slit=[11, 11], cen=[cx, cy])
    b = _box(cx, cy, [11, 11])
    S = img[b].sum()
    u = U0
    assert sig == pytest.approx(S / M)
    # invariant: var(S/M) = sum(sigma_i^2)/M^2 + (S/M)^2 u_M^2
    assert sigerr ** 2 == pytest.approx(S / M ** 2 + (S / M) ** 2 * u ** 2, rel=1e-12)


def test_net_signal_monitor_term_is_on_the_net_not_the_boxes():
    img, err = _frame()
    M = 2e5
    model = ErrorModel('budget', MonitorModel(sigma=0.004))
    d = _det(model)
    cx, cy = d.peakLocate(img, err, cen=[240, 100], mon=M)
    d.sumROI(slit=[11, 11], cen=[cx, cy], dir='H', bg=2.0)
    net, neterr = d.netROI()
    S, L, R = (v * M for v in d.roiParts['values'][0::2])
    cnt = (S + (L + R) / 4) / M ** 2
    assert net == pytest.approx((S - (L + R) / 2) / M)
    assert neterr ** 2 == pytest.approx(cnt + net ** 2 * 0.004 ** 2, rel=1e-10)


def _dark_point(model, peak=0.0, bg=0.0, seed=5, M=2e5):
    """A frame with a weak (or no) spot on a dark background, a few counts far from the boxes, its boxes summed
    at the spot (slit 11, background boxes 2 slits away)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:195, 0:487]
    img = rng.poisson(bg + peak * np.exp(-((xx - 240) ** 2 + (yy - 100) ** 2) / 2 / 3.0 ** 2)).astype(float)
    img[10, 400] += 3.0                         # counts elsewhere in the frame: one count's size is known
    d = _det(model)
    d.peakLocate(img, np.sqrt(img), cen=[240, 100], mon=M)
    d.sumROI(slit=[11, 11], cen=[240, 100], dir='H', bg=2.0)
    return d


def test_a_dark_point_gets_one_count_per_box_never_sigma_zero():
    # #448: every box empty used to give sigma 0 (a perfect measurement); now one count's variance per box
    M = 2e5
    d = _dark_point(BUDGET, M=M)
    assert d.roiParts['values'][0::2] == [0.0, 0.0, 0.0]
    assert d.countScale() == pytest.approx(1 / M)
    net, neterr = d.netROI()
    assert net == 0.0
    assert neterr == pytest.approx(np.sqrt(1.0 + 2.0 / 4.0) / M, rel=1e-12)   # sqrt(S+1 + (L+1 + R+1)/4) counts
    assert _dark_point(ErrorModel('legacy'), M=M).netROI() == (0.0, 0.0)        # legacy unchanged, byte for byte


def test_a_faint_spot_on_a_dark_background_adds_one_count_to_each_box():
    M = 2e5
    model = ErrorModel('budget', MonitorModel(sigma=0.004))
    d = _dark_point(model, peak=0.4, M=M)
    S, L, R = (v * M for v in d.roiParts['values'][0::2])
    assert S > 0 and (L + R) / 2 < 3
    net, neterr = d.netROI()
    cnt = (S + 1 + (L + 1 + R + 1) / 4) / M ** 2
    assert neterr ** 2 == pytest.approx(cnt + net ** 2 * 0.004 ** 2, rel=1e-10)


def test_from_three_and_a_half_background_counts_per_box_the_error_is_unchanged():
    M = 2e5
    d = _dark_point(BUDGET, peak=2.0, bg=0.06, M=M)          # about 5 counts per box (81 pixels)
    S, L, R = (v * M for v in d.roiParts['values'][0::2])
    assert (L + R) / 2 >= 3.5
    assert d.countingParts() == tuple(d.roiParts['counting'])
    net, neterr = d.netROI()
    assert neterr ** 2 == pytest.approx((S + (L + R) / 4) / M ** 2 + net ** 2 * U0 ** 2, rel=1e-10)


def test_the_threshold_takes_three_counts_and_is_a_setting():
    # owner, 2026-12-04: "3 counts inclusive (actually something like 3.5?)". Two boxes of whole counts have a
    # mean in half counts, so '< 3.5' takes a mean of 3 and leaves 3.5; a mean equal to the threshold is out.
    from lss_core.errors import LOW_BACKGROUND, as_model, script_kw
    assert LOW_BACKGROUND == 3.5 and BUDGET.low_background == 3.5
    M = 2e5
    d = _dark_point(BUDGET, peak=2.0, bg=0.06, M=M)
    S, L, R = (v * M for v in d.roiParts['values'][0::2])
    mean = round((L + R) / 2 * 2) / 2                          # whole counts: a multiple of 0.5
    raw = tuple(d.roiParts['counting'])
    for low, added in ((mean, False), (mean + 0.5, True), (0.0, False)):
        d.errors = ErrorModel('budget', MonitorModel(), 1.0, low)
        assert (d.countingParts() != raw) == added, low
    m = as_model({'mode': 'budget', 'low_background': 0.0})
    assert m.low_background == 0.0 and "'low_background': 0.0" in script_kw(m)
    assert as_model(eval(script_kw(m)[len('errors='):])) == m
    assert 'low_background' not in script_kw(BUDGET)
    with pytest.raises(ValueError):
        ErrorModel('budget', low_background=-1)


def test_a_dark_points_error_parts_still_add_up():
    from lss_core.errors import DEFAULT
    from lss_core.reflectivity import error_parts
    d = _dark_point(DEFAULT, peak=0.4)
    net, neterr = d.netROI()
    assert sum(p ** 2 for p in error_parts(d, 2e5)) == pytest.approx(neterr ** 2, rel=1e-12)


def test_legacy_net_is_the_old_expression():
    img, err = _frame()
    d = _det('legacy')
    cx, cy = d.peakLocate(img, err, cen=[240, 100], mon=2e5)
    sig, sigerr, lbg, lbgerr, rbg, rbgerr = d.sumROI(slit=[11, 11], cen=[cx, cy], dir='H', bg=2.0)
    net, neterr = d.netROI()
    assert net == sig - (lbg + rbg) / 2.0
    assert neterr == np.sqrt(sigerr ** 2 + (lbgerr ** 2 + rbgerr ** 2) / 4)


def test_budget_error_matches_monte_carlo_scatter_legacy_does_not():
    """Bright flat box, monitor 1 % noisy: the scatter of S/M over repeated
    frames is what the budget model predicts; the legacy model (per-pixel
    monitor term) is far too small."""
    rng = np.random.default_rng(7)
    M0, u = 1e4, 0.01
    lam = np.full((195, 487), 1e4)
    model = ErrorModel('budget', MonitorModel(sigma=u))
    values, budget_err, legacy_err = [], [], []
    for _ in range(400):
        img = rng.poisson(lam).astype(float)
        M = M0 * (1 + u * rng.standard_normal())
        for mode, out in ((model, budget_err), ('legacy', legacy_err)):
            d = _det(mode)
            d.imageData = img / M
            d.errorData = np.sqrt(img) / M if mode is model else np.sqrt(img / M ** 2 + img ** 2 / M ** 3)
            d.monitorTerms = MonitorTerms()
            if mode is model:
                d.monitorTerms.add('f', d.imageData, 1.0, u)
            v, e = d.sumROI(slit=[12, 12], cen=[240, 100])
            out.append(e)
        values.append(v)
    scatter = np.std(values, ddof=1) / np.mean(values)
    assert np.mean(budget_err) / np.mean(values) == pytest.approx(scatter, rel=0.1)
    assert np.mean(legacy_err) / np.mean(values) < scatter / 3


# --- profiles and several frames ---------------------------------------------

def test_line_profile_points_each_carry_their_monitor_term():
    img, err = _frame()
    M = 1e5
    d = _det(BUDGET)
    d.plotVint({0: img}, {0: err}, absfac=1, absnum=[0], hroi=[200, 280], vroi=[90, 110], mon=[M])
    prof = d.vintData
    u = U0
    counts = img[90:111, 200:281].sum(axis=0)
    assert prof[:, 1] == pytest.approx(counts / M)
    assert prof[:, 2] ** 2 == pytest.approx(counts / M ** 2 + (counts / M) ** 2 * u ** 2, rel=1e-10)


def test_mean_of_frames_adds_monitor_terms_in_quadrature_across_frames():
    a, ea = _frame(seed=1)
    b, eb = _frame(seed=2, peak=2e4)
    Ma, Mb = 1e5, 4e5
    absfac = 2.5
    d = _det(POISSON)
    d.sumFiles({0: a, 1: b}, {0: ea, 1: eb}, absfac=absfac, absnum=[0, 1], mon=[Ma, Mb])
    box = np.s_[95:106, 235:246]
    v = d.imageData[box].sum()
    cnt = np.sum(d.errorData[box] ** 2)
    Sa, Sb = a[box].sum(), b[box].sum()
    assert v == pytest.approx((Sa / Ma + absfac * Sb / Mb) / 2)
    assert cnt == pytest.approx((Sa / Ma ** 2 + absfac ** 2 * Sb / Mb ** 2) / 4)
    expect = (Sa / Ma / 2) ** 2 / Ma + (absfac * Sb / Mb / 2) ** 2 / Mb
    assert d.monitorTerms.variance(box) == pytest.approx(expect, rel=1e-12)


def test_background_subtraction_terms_keep_their_signs():
    """Frame minus a background from another frame: amplitudes of different
    frames add in quadrature; a frame subtracted from itself cancels."""
    x = np.ones((4, 4))
    t = MonitorTerms()
    t.add('s', x, 1.0, 0.01)
    bg = MonitorTerms()
    bg.add('b', x * 0.5, 1.0, 0.02)
    t.extend(bg, -1.0)
    assert t.variance() == pytest.approx((16 * 0.01) ** 2 + (8 * 0.02) ** 2)
    self_sub = MonitorTerms()
    self_sub.add('s', x, 1.0, 0.01)
    self_sub.add('s', x, -1.0, 0.01)
    assert self_sub.variance() == pytest.approx(0.0)


def test_normalise_frame_budget_is_counting_only():
    img, err = _frame()
    v, e = normalise.normalise_frame(img, err, 1e5, 2.0, 1, model=BUDGET)
    lv, le = normalise.normalise_frame(img, err, 1e5, 2.0, 1)
    assert np.array_equal(v, lv)
    assert e ** 2 == pytest.approx(img * 4 / 1e10)
    assert np.all(e <= le)
    t = normalise.frame_terms('k', v, 1e5, BUDGET)
    assert t.variance(np.s_[0:5, 0:5]) == pytest.approx((v[0:5, 0:5].sum()) ** 2 * U0 ** 2)


# --- fluorescence -------------------------------------------------------------

def test_window_sum_monitor_term_on_the_sum():
    rng = np.random.default_rng(3)
    counts = rng.poisson(200, 1000).astype(float)
    par = {'Time': [0, 10.0, 8.0]}
    M = 5e4
    tc = 10.0 / 8.0
    spec = fluorescence.normalise_spectrum(counts, par, M, (0.0, 0.01, 0.0), BUDGET)
    u = float(BUDGET.monitor.relative(M))
    Y, err, lo, hi = fluorescence.window_sum(spec, 2.0, 5.0, u)
    part = (spec[:, 0] >= 2.0) & (spec[:, 0] <= 5.0)
    assert Y == pytest.approx(np.sum(counts[part]) / M * tc)
    assert err ** 2 == pytest.approx(np.sum(counts[part]) * tc ** 2 / M ** 2 + Y ** 2 * u ** 2, rel=1e-9)
    legacy = fluorescence.normalise_spectrum(counts, par, M, (0.0, 0.01, 0.0))
    assert np.array_equal(legacy[:, 1], spec[:, 1])
    assert fluorescence.window_sum(legacy, 2.0, 5.0)[0] == Y


# --- real data ------------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX school data not present')
@pytest.mark.parametrize('exact', [False, True], ids=['as_stored', 'camserver_errors'])
def test_nx_reflectivity_budget_changes_only_errors(exact, monkeypatch):
    """Budget errors change only the error column. Frames as stored (sqrt errors, the #390 switch): the
    counting part is exactly (S + (L+R)/4)/M^2 in counts. The default since 2026-12-03 (#388: camserver's pixel
    errors, FF g sqrt(n)) moves it by -0.3 % to +3.8 % on NX scans 6-9, the most at the brightest low-Qz points
    (the rate correction's slope g > 1); OUTPUT_DECISIONS row of 2026-12-03, sigma -0.13 % to +1.7 %."""
    from lss_core import images
    from lss_core.experiment import Experiment
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', exact)
    exp = Experiment(NX)
    leg = exp.reflectivity([6, 7, 8, 9])
    bud = exp.reflectivity([6, 7, 8, 9], errors='budget')
    for k in leg.per_scan:
        a, b = leg.per_scan[k], bud.per_scan[k]
        assert np.array_equal(a[:, [0, 1, 3, 5, 6]], b[:, [0, 1, 3, 5, 6]])
        monc = np.array([f.monitor for f in exp.frames([k])])
        # budget: error^2 = counting + (net u)^2 with u = 0.04 %
        cnt = b[:, 2] ** 2 - (b[:, 1] * U0) ** 2
        assert np.all(cnt > 0)
        # Poisson on the stored values: (S + (L+R)/4)/M^2 in counts
        S, L, R = b[:, 3] * monc, b[:, 5] * monc, b[:, 6] * monc
        poisson = (S + (L + R) / 4) / monc ** 2
        if not exact:
            assert cnt == pytest.approx(poisson, rel=1e-6)
        else:
            ratio = cnt / poisson
            assert np.all((ratio > 0.995) & (ratio < 1.05)), (k, ratio)
            assert ratio[np.argmax(S)] > 1                  # the brightest point: rate correction's slope > 1


def test_the_default_is_budget_with_the_counting_part_scaled():
    """The owner, 2026-11-28 (after DATA_NEEDS 17a, #204): with no errors= a
    reduction uses budget errors with the counting part scaled, x 1.08 plus
    X = 0.135 % since 2026-12-08 (#457; x 1.12 alone before); 'budget' and a
    dict without 'counting_scale' or 'excess_fraction' keep scale 1 and X 0,
    and 'legacy' stays legacy."""
    from lss_core import errors as errmod
    d = as_model(None)
    assert d is errmod.DEFAULT and d.budget and d.counting_scale == 1.08 == errmod.DEFAULT_COUNTING_SCALE
    assert d.excess_fraction == 0.00135 == errmod.DEFAULT_EXCESS_FRACTION
    assert d.monitor == MonitorModel()
    assert as_model('budget').counting_scale == 1.0 and as_model({'mode': 'budget'}).counting_scale == 1.0
    assert as_model('budget').excess_fraction == 0.0 == as_model({'mode': 'budget'}).excess_fraction
    assert not as_model('legacy').budget
    assert as_model(eval(script_kw(d).split('=', 1)[1])) == d               # the default round-trips too

