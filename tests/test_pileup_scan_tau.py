"""Each busy scan's own tau (#421's per-scan check, the owner's answer of 2026-12-16; the estimator of #631's private
card s68): synthetic scans with a known loss. Seven elements whose rates differ by a fixed geometric share, a beam
energy sweep that raises every rate along the scan, each element's share drifting slowly (as s68 found on real scans),
and each line's area drawn with its counting error."""
import math

import numpy as np
import pytest

from lss_core import pileup


def _scan(tau_s, n=60, elements=7, top_cps=6e5, drift=0.006, area=2e5, seed=0, quiet=False):
    """(areas, errors, rates) of one synthetic busy scan: rates rising from 0.1 (0.02 quiet) to ``top_cps`` per
    element on average, the elements' shares 0.7 to 1.3 of the mean, each share drifting by ``drift`` (relative,
    a slow random walk), the area of each line its share times e^(-tau r) times ``area``, with Poisson noise."""
    rng = np.random.default_rng(seed)
    share = np.linspace(0.7, 1.3, elements)
    rise = np.linspace(0.02e6 if quiet else 0.1e6, top_cps, n)
    rates = rise[:, None] * share[None, :]
    walk = np.cumsum(rng.normal(0, drift / math.sqrt(n), (n, elements)), axis=0)
    expect = area * share[None, :] * np.exp(walk) * np.exp(-tau_s * rates)
    areas = rng.poisson(expect).astype(float)
    return areas, np.sqrt(areas), rates


@pytest.mark.parametrize('seed', range(4))
def test_a_known_loss_comes_back_within_its_error(seed):
    res = pileup.scan_tau(*_scan(0.85e-6, seed=seed))
    assert res.tau_s is not None and res.sigma_tau_s > 0
    assert abs(res.tau_s - 0.85e-6) < 3 * res.sigma_tau_s, (res.tau_s, res.sigma_tau_s)
    assert res.sigma_tau_s < pileup.SIGMA_TAU_XSPRESS3X_S   # 60 busy points read it better than the correction's error
    assert res.n_elements == 7 and res.n_blocks == 20 and res.n_points == 60
    assert not res.flagged and 'consistent with' in res.text
    assert math.isclose(res.rate_cps, 6e5)


@pytest.mark.parametrize('drift', (0.006, 0.06))
def test_its_error_is_about_honest(drift):
    """On 60 synthetic scans at a realistic drift and at ten times it: the pulls (tau - truth) / error spread about 1.
    With the slope's error alone they spread 1.10 and 1.22 (300 seeds, when written); the error is the larger of the
    slope's and the blocks' jackknife, which brought them to 1.00 and 0.97."""
    pulls, sources = [], set()
    for seed in range(60):
        res = pileup.scan_tau(*_scan(0.85e-6, seed=300 + seed, drift=drift))
        pulls.append((res.tau_s - 0.85e-6) / res.sigma_tau_s)
        sources.add(res.sigma_from)
    assert 0.8 < np.std(pulls) < 1.2 and abs(np.mean(pulls)) < 0.4
    assert sources == {'slope', 'jackknife'}               # each wins on some scans


def test_a_scan_whose_loss_differs_is_flagged():
    res = pileup.scan_tau(*_scan(1.6e-6, seed=1))
    assert abs(res.tau_s - 1.6e-6) < 3 * res.sigma_tau_s
    assert res.flagged and res.z > pileup.SCAN_TAU_FLAG_Z
    assert 'differs from' in res.text and '0.85 +- 0.12' in res.text


def test_the_comparison_takes_the_correction_s_tau_or_a_typed_one():
    a, s, r = _scan(1.2e-6, seed=2)
    shipped = pileup.scan_tau(a, s, r)
    assert shipped.ref_tau_s == pileup.TAU_XSPRESS3X_S and shipped.ref_sigma_s == pileup.SIGMA_TAU_XSPRESS3X_S
    typed = pileup.scan_tau(a, s, r, tau_s=1.2e-6, sigma_tau_s=0.05e-6)
    assert typed.tau_s == shipped.tau_s and not typed.flagged
    assert math.isclose(typed.z, (typed.tau_s - 1.2e-6) / math.hypot(typed.sigma_tau_s, 0.05e-6))


def test_the_drift_is_why_blocks_are_local():
    """s68: with each element's share taken constant over the whole scan, the drift biases tau and inflates chi2;
    blocks of 3 hold it. A drift ten times the default, one block the whole scan against blocks of 3."""
    a, s, r = _scan(0.85e-6, drift=0.06, seed=3)
    local = pileup.scan_tau(a, s, r)
    whole = pileup.scan_tau(a, s, r, block=len(a))
    assert abs(local.tau_s - 0.85e-6) < 3 * local.sigma_tau_s
    assert whole.chi2_dof > 3 * local.chi2_dof


def test_quiet_points_are_left_out_and_a_quiet_scan_reads_nothing():
    a, s, r = _scan(0.85e-6, quiet=True, seed=4)
    busy = np.flatnonzero(np.nanmean(r, axis=1) >= pileup.NOTE_RATE_CPS)
    res = pileup.scan_tau(a, s, r)
    assert res.n_points == len(busy) < len(a)
    quiet = pileup.scan_tau(a[:3], s[:3], r[:3])           # 0.02 to ~0.03 Mcps: nothing busy
    assert quiet.tau_s is None and quiet.sigma_tau_s is None and not quiet.flagged
    assert 'not read' in quiet.text and '0.10 Mcps' in quiet.text


def test_missing_elements_and_failed_fits_leave_their_points_out():
    a, s, r = _scan(0.85e-6, seed=5)
    a[10, 2] = np.nan                                       # a failed fit
    s[20, 4] = 0.0                                          # no error
    r[30, 6] = np.nan                                       # an element absent
    a[40, 1] = 0.0                                          # no line
    res = pileup.scan_tau(a, s, r)
    assert res.n_points == len(a) - 4
    assert abs(res.tau_s - 0.85e-6) < 3 * res.sigma_tau_s


def test_a_lone_last_point_is_no_block_and_two_elements_suffice():
    a, s, r = _scan(0.85e-6, n=7, seed=6)                   # blocks of 3, 3, then 1: the lone one is left out
    res = pileup.scan_tau(a, s, r)
    assert res.n_points == 6 and res.n_blocks == 2
    assert res.sigma_from == 'slope'                        # two blocks: no jackknife
    two = pileup.scan_tau(*_scan(0.85e-6, elements=2, seed=7))
    assert two.tau_s is not None and two.n_elements == 2
    one = pileup.scan_tau(*_scan(0.85e-6, elements=1, seed=7))
    assert one.tau_s is None and 'fewer than two elements' in one.text


def test_shapes_must_agree():
    a, s, r = _scan(0.85e-6)
    with pytest.raises(ValueError):
        pileup.scan_tau(a, s[:, :3], r)


def test_the_tooltip_names_its_source_and_what_it_is_not():
    res = pileup.scan_tau(*_scan(0.85e-6, seed=8))
    for word in ('#421', '#631', 's68', 'blocks of 3', 'not the correction', '0.85 +- 0.12'):
        assert word in res.tooltip, word


def test_from_the_per_element_fits():
    """``scan_tau_for_fit`` takes the areas from ``ElementsFit.each`` in the columns ``elements`` name."""
    import types
    a, s, r = _scan(0.85e-6, seed=9)
    names = [1, 2, 3, 4, 5, 6, 7]
    each = {e: {'area': a[:, j], 'area_err': s[:, j]} for j, e in enumerate(names)}
    fit = types.SimpleNamespace(each=each, combined={'I': np.zeros(len(a))})
    res = pileup.scan_tau_for_fit(fit, r, names)
    direct = pileup.scan_tau(a, s, r)
    assert res.tau_s == direct.tau_s and res.sigma_tau_s == direct.sigma_tau_s
    del each[4]                                             # an element without a fit: its column is left out
    fewer = pileup.scan_tau_for_fit(fit, r, names)
    assert fewer.n_elements == 6
    empty = pileup.scan_tau_for_fit(types.SimpleNamespace(each={}, combined={'I': []}), r, names)
    assert empty.tau_s is None and 'no per-element fits' in empty.text


def test_from_the_fit_code_s_per_element_fits():
    """The scripting API's fits (``fitcore.elements.ElementsFit``: ``each`` [element][point] results or None): a
    result's first peak gives the area; a missing or failed result leaves its point out."""
    import types
    a, s, r = _scan(0.85e-6, seed=10)
    each = [[types.SimpleNamespace(peaks=[types.SimpleNamespace(area=a[p, j], area_err=s[p, j])])
             for p in range(len(a))] for j in range(7)]
    each[3][5] = None
    each[2][8] = types.SimpleNamespace(peaks=[])
    fit = types.SimpleNamespace(each=each, combined=[{}] * len(a))
    res = pileup.scan_tau_for_fit(fit, r)
    assert res.n_points == 57 and res.n_elements == 7     # 58 points left, in blocks of 3: the lone last one out
    a[5, 3] = a[8, 2] = np.nan
    direct = pileup.scan_tau(a, s, r)
    assert res.tau_s == direct.tau_s and res.n_points == direct.n_points


# ---- #727: rates counted from the lines' photons ---------------------------------------------------------------

def _counted(tau_s, n=60, elements=7, top_cps=6e5, line_share=1.0, count_s=1.0, f=1.02, seed=0):
    """(areas, errors, rates, their noise) of a synthetic busy scan whose rates are counted from the same photons as
    its lines, as ``element_rates`` reads a file's (#727: gui man's busy synthetic scan read about 0.5 us whatever its
    tau). Each element's recorded rate r = R e^(-tau r), R rising from 0.1 Mcps to ``top_cps`` with fixed shares 0.7
    to 1.3; its counts Poisson events at r t / f times f (the files' dead-time factor), ``line_share`` of them the
    line's (its area, a linear estimate, error sqrt(f N)), the rest the scatter peak's; the rate all of them over t,
    its noise f / t (``element_rate_noise``)."""
    rng = np.random.default_rng(seed)
    R = np.linspace(0.1e6, top_cps, n)[:, None] * np.linspace(0.7, 1.3, elements)[None, :]
    r = R.copy()
    for _ in range(60):
        r = R * np.exp(-tau_s * r)
    line = rng.poisson(line_share * r * count_s / f) * f
    rest = rng.poisson((1 - line_share) * r * count_s / f) * f
    return line.astype(float), np.sqrt(f * line), (line + rest) / count_s, np.full(r.shape, f / count_s)


@pytest.mark.parametrize('tau_us', (0.4, 0.85, 1.3))
def test_rates_counted_from_the_lines_read_tau_low_unless_their_noise_is_given(tau_us):
    """The rate and the line share their counting noise (covariance f / t in ln(area)) and the rate's own noise
    dilutes the slope: given as exact, the counted rates read tau far low; with their noise given, it comes back."""
    tau = tau_us * 1e-6
    a, s, r, k = _counted(tau, seed=11)
    old = pileup.scan_tau(a, s, r)
    new = pileup.scan_tau(a, s, r, rate_noise=k)
    assert old.tau_s < tau - 3 * old.sigma_tau_s, (old.tau_s, old.sigma_tau_s)
    assert abs(new.tau_s - tau) < 3 * new.sigma_tau_s, (new.tau_s, new.sigma_tau_s)
    assert 0 < new.rate_noise_share < 1 and old.rate_noise_share is None
    assert '#727' in new.tooltip and "%.0f %% of the rates' spread" % (100 * new.rate_noise_share) in new.tooltip
    assert 'taken as exact' in old.tooltip and "of the rates' spread" not in old.tooltip
    assert 'taken as exact' not in new.tooltip


@pytest.mark.parametrize('line_share', (0.3, 1.0))
def test_its_error_is_about_honest_with_counted_rates(line_share):
    """60 scans with counted rates and their noise given: the pulls spread about 1 and centre near 0 (200 seeds when
    written: SD 0.96 to 1.05 at tau 0.4 to 1.3 us, line shares 0.3 and 1; without the noise their mean was -4.1 to
    -11.4)."""
    pulls = []
    for seed in range(60):
        a, s, r, k = _counted(0.85e-6, seed=700 + seed, line_share=line_share)
        res = pileup.scan_tau(a, s, r, rate_noise=k)
        pulls.append((res.tau_s - 0.85e-6) / res.sigma_tau_s)
    assert 0.8 < np.std(pulls) < 1.2 and abs(np.mean(pulls)) < 0.4, (np.std(pulls), np.mean(pulls))


def test_a_zero_noise_is_the_old_reading_bit_for_bit():
    a, s, r = _scan(0.85e-6, seed=5)
    old = pileup.scan_tau(a, s, r)
    zero = pileup.scan_tau(a, s, r, rate_noise=np.zeros_like(r))
    assert (zero.tau_s, zero.sigma_tau_s, zero.chi2_dof, zero.text) == (old.tau_s, old.sigma_tau_s, old.chi2_dof,
                                                                        old.text)
    assert zero.rate_noise_share == 0.0 and old.rate_noise_share is None


def test_a_point_without_its_noise_is_left_out_and_shapes_must_agree():
    a, s, r, k = _counted(0.85e-6, seed=12)
    k[7, 2] = np.nan
    res = pileup.scan_tau(a, s, r, rate_noise=k)
    busy = int(np.sum((np.nanmean(r, axis=1) >= pileup.NOTE_RATE_CPS) & np.isfinite(k).all(axis=1)))
    assert res.n_points == busy - (busy % 3 == 1)          # the point without its noise out; a lone last one too
    a2 = a.copy()
    a2[7, 2] = np.nan                                      # as a point whose fit failed
    same = pileup.scan_tau(a2, s, r, rate_noise=np.nan_to_num(k, nan=1.02))
    assert (same.tau_s, same.sigma_tau_s, same.n_points) == (res.tau_s, res.sigma_tau_s, res.n_points)
    with pytest.raises(ValueError):
        pileup.scan_tau(a, s, r, rate_noise=k[:, :6])


def test_rates_that_part_by_no_more_than_their_noise_read_nothing_and_say_why():
    a, s, r, k = _counted(0.85e-6, seed=13)
    res = pileup.scan_tau(a, s, r, rate_noise=k * 1e4)
    assert res.tau_s is None and res.sigma_tau_s is None and not res.flagged
    assert 'no more than their counting noise' in res.text


def test_the_per_element_fits_pass_the_noise_with_their_columns():
    """``scan_tau_for_fit`` slices ``rate_noise`` as it slices the rates: an element without a fit drops both."""
    import types
    a, s, r, k = _counted(0.85e-6, seed=14)
    names = [1, 2, 3, 4, 5, 6, 7]
    each = {e: {'area': a[:, j], 'area_err': s[:, j]} for j, e in enumerate(names)}
    fit = types.SimpleNamespace(each=each, combined={'I': np.zeros(len(a))})
    res = pileup.scan_tau_for_fit(fit, r, names, rate_noise=k)
    direct = pileup.scan_tau(a, s, r, rate_noise=k)
    assert res.tau_s == direct.tau_s and res.rate_noise_share == direct.rate_noise_share
    del each[4]
    fewer = pileup.scan_tau_for_fit(fit, r, names, rate_noise=k)
    keep = [0, 1, 2, 4, 5, 6]
    assert fewer.tau_s == pileup.scan_tau(a[:, keep], s[:, keep], r[:, keep], rate_noise=k[:, keep]).tau_s
    listed = [[types.SimpleNamespace(peaks=[types.SimpleNamespace(area=a[p, j], area_err=s[p, j])])
               for p in range(len(a))] for j in range(7)]
    res2 = pileup.scan_tau_for_fit(types.SimpleNamespace(each=listed, combined=[{}] * len(a)), r, rate_noise=k)
    assert res2.tau_s == direct.tau_s


def test_element_rate_noise_is_the_dead_time_factor_over_the_count_time(tmp_path):
    from synthetic import elements_scan as me
    from lss_core import mcaelements
    import os
    path, _truth = me.write(str(tmp_path / 'dt'), n=3, seed=1, dt=[1.02, 1.0, 1.05, 1.0, 1.0, 1.0, 1.0])
    es = mcaelements.read(os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % me.NAME))
    k = pileup.element_rate_noise(es)
    assert k.shape == (3, 7) and np.allclose(k[:, 0], 1.02) and np.allclose(k[:, 2], 1.05)
    assert np.allclose(k[:, 1], 1.0)                       # count time 1 s
    assert pileup.element_rate_noise(es, [1, 3]).shape == (3, 2)
    plain, _t = me.write(str(tmp_path / 'plain'), n=2, seed=1)
    es0 = mcaelements.read(os.path.join(os.path.dirname(plain), 'vortex', '%s_1_mca' % me.NAME))
    assert np.allclose(pileup.element_rate_noise(es0), 1.0)    # no #@DCT: f = 1


@pytest.mark.parametrize('tau_us', (0.4, 0.85, 1.3))
def test_a_busy_scan_through_the_per_element_fits_reads_its_own_tau(tmp_path, tau_us):
    """#727's known truth: gui man's busy synthetic scan (24 points of 1 s, 0.1 to 0.7 Mcps per element, the loss
    drawn at each element's own rate) through the scripting API's fits, ``FluorescenceResult.scan_tau``, reads back
    the tau it was made with within its error; the same fits with the rates taken as exact read it far low (about
    0.5 us whatever the tau, as gui man found). 40 seeds when written: median 0.40, 0.85 and 1.30 us, pulls' SD 1.11,
    0.98 and 0.92 (before: 0.18, 0.40 and 0.50 us)."""
    from synthetic import elements_scan as me
    from lss_core.experiment import Experiment
    tau = tau_us * 1e-6
    path, _truth = me.write(str(tmp_path), n=24, seed=3, area=3e6, dt=[1.02] * 7, tau_s=tau)
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    flu.fit_elements()
    res = flu.scan_tau()
    assert abs(res.tau_s - tau) < 3 * res.sigma_tau_s, (res.tau_s, res.sigma_tau_s)
    assert 0 < res.rate_noise_share < 0.5
    rates, numbers, _measured = flu.rate_source()
    exact = pileup.scan_tau_for_fit(flu.elements_fit, rates, numbers)
    assert exact.tau_s < tau - 2 * exact.sigma_tau_s, (exact.tau_s, exact.sigma_tau_s)
