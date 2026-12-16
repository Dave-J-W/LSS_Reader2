"""#716: the residuals of 6-point straight lines through a burn's frames, with their counting errors, and the pooled
χ²/dof against counting (the owner, 2026-12-16). Sliding windows by default (the owner's choice), back-to-back
blocks with step=n. Known truth on synthetic Poisson burns; the public NX school burn (scan 14) as the real case."""
import os

import numpy as np
import pytest

from lss_core import trends

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _burn(rng, frames=60, level=2.0e4, tau=400.0, extra=0.0):
    """Poisson counts on a slow decay; ``extra``: a further Gaussian scatter, in units of the counting error."""
    t = 10.0 * np.arange(frames) + 5.0
    mu = level * np.exp(-t / tau)
    y = rng.poisson(mu).astype(float)
    s = np.sqrt(np.maximum(y, 1.0))
    if extra:
        y = y + rng.normal(0.0, extra * s)
    return t, y, s


def test_sliding_windows_put_each_point_in_up_to_six_lines():
    t = np.arange(15.0)
    r = trends.block_residuals(t, 3.0 + 0.5 * t, np.ones_like(t))
    assert len(r.window_dof) == 10 and set(r.window_dof) == {4}         # windows 0-5, 1-6, ..., 9-14
    counts = np.bincount(r.index)
    assert list(counts) == [1, 2, 3, 4, 5, 6, 6, 6, 6, 6, 5, 4, 3, 2, 1]
    assert r.points == 15 and r.left_out == 0 and r.step == 1
    assert np.allclose(r.residual, 0.0, atol=1e-12)


def test_blocks_with_step_n_and_a_short_last_block():
    t = np.arange(15.0)
    r = trends.block_residuals(t, 3.0 + 0.5 * t, np.ones_like(t), step=6)
    assert list(r.window_dof) == [4, 4, 1] and list(np.bincount(r.index)) == [1] * 15
    r2 = trends.block_residuals(np.arange(14.0), np.ones(14), np.ones(14), step=6)
    assert list(r2.window_dof) == [4, 4] and r2.left_out == 2 and any('last 2' in n for n in r2.notes)
    assert 'blocks' in r2.summary() and 'sliding' in trends.block_residuals(t, t, np.ones(15)).summary()


def test_bad_points_are_left_out_and_said():
    t = np.arange(12.0)
    y = np.ones(12)
    s = np.ones(12)
    y[3] = np.nan
    s[7] = 0.0
    r = trends.block_residuals(t, y, s)
    assert r.points == 10 and r.left_out == 2 and '2 of 12 points' in r.notes[0]


def test_one_window_matches_a_weighted_line_and_its_leverage():
    rng = np.random.default_rng(5)
    t = np.array([0.0, 1.0, 2.5, 3.0, 4.0, 6.0])
    s = np.array([1.0, 2.0, 1.0, 0.5, 1.0, 1.5])
    y = 2.0 + 0.3 * t + rng.normal(0, s)
    r = trends.block_residuals(t, y, s)
    A = np.column_stack([np.ones_like(t), t])
    W = np.diag(1 / s ** 2)
    cov = np.linalg.inv(A.T @ W @ A)
    res = y - A @ (cov @ A.T @ W @ y)
    h = np.diag(A @ cov @ A.T @ W)
    assert np.allclose(r.residual, res) and np.allclose(r.sigma_residual, s * np.sqrt(1 - h))
    assert r.chi2 == pytest.approx(float(np.sum((res / s) ** 2)))


@pytest.mark.parametrize('step', [1, 6])
def test_pure_counting_gives_a_ratio_near_one_within_its_range(step):
    """The range is right for both: the plain χ² law for blocks, the overlap-aware one for sliding windows."""
    rng = np.random.default_rng(20261216 + step)
    ratios, inside = [], 0
    for _ in range(300):
        r = trends.block_residuals(*_burn(rng), step=step)
        ratios.append(r.ratio)
        inside += r.range[0] <= r.ratio <= r.range[1]
    assert np.mean(ratios) == pytest.approx(1.0, abs=0.04)
    assert 0.91 <= inside / 300 <= 0.99


def test_residual_over_its_own_sigma_has_unit_spread():
    rng = np.random.default_rng(11)
    pulls = [r.residual / r.sigma_residual for r in (trends.block_residuals(*_burn(rng)) for _ in range(200))]
    assert np.std(np.concatenate(pulls)) == pytest.approx(1.0, abs=0.03)


def test_the_sliding_range_is_wider_than_the_plain_law_would_say():
    t, y, s = _burn(np.random.default_rng(3))
    r = trends.block_residuals(t, y, s)
    from scipy.stats import chi2
    plain = chi2.ppf([0.025, 0.975], r.dof) / r.dof
    assert r.range[0] < plain[0] and r.range[1] > plain[1]


def test_a_known_extra_scatter_comes_back_as_the_factor():
    rng = np.random.default_rng(716)
    factors = [trends.block_residuals(*_burn(rng, extra=1.0)).factor for _ in range(200)]
    assert np.median(factors) == pytest.approx(np.sqrt(2.0), rel=0.04)    # σ_total = √(1 + 1²) σ


def test_too_few_points_and_bad_arguments():
    r = trends.block_residuals([0.0, 1.0], [1.0, 2.0], [1.0, 1.0])
    assert r.dof == 0 and np.isnan(r.ratio) and r.summary().startswith('no line')
    with pytest.raises(ValueError):
        trends.block_residuals(np.arange(10.0), np.ones(10), np.ones(10), step=7)


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_real_burn_nx_school_scan_14():
    """The public GID burn (21 frames, 10 s each): every quantity gives residuals with finite errors, and the
    intensity's pooled ratio is a finite number with its counting range (the value is a reading, not a pass mark)."""
    from lss_core.experiment import Experiment
    res = Experiment(NX).burn(14)
    for q in res.values:
        r = res.block_residuals(q)
        assert r.points + r.left_out == len(res.t)
        assert np.all(np.isfinite(r.residual)) and np.all(np.isfinite(r.sigma)) and np.all(r.sigma > 0)
    r = res.block_residuals('intensity')
    assert len(r.window_dof) == 16 and np.isfinite(r.ratio) and r.range[0] < 1 < r.range[1]
    assert 'χ²/dof' in r.summary()
