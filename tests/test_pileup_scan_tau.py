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
