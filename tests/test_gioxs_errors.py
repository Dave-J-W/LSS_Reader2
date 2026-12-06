"""#448: GIOXS 1-D, a profile minus an interpolated background, then neighbours averaged: exact errors.

The window's old pilGioxsSub and aveData added the interpolated background's error in quadrature, point by point,
and averaged neighbours as if independent. Where the background's Qz grid is coarser than the profile's, the
averaged error was 0.85 × the spread and covered 60 % (aim 68.3 %). lss_core.gioxs propagates the interpolation's
covariance. The values are those of before, to the bit."""
import numpy as np
import pytest

from lss_core import gioxs
from mainwindow import MainWindow

X1 = np.linspace(0.0, 1.0, 120)


def profiles(rng, x2, bkg=100.0, sig=20.0):
    lam1 = bkg + sig * np.exp(-0.5 * ((X1 - 0.5) / 0.1) ** 2)
    c1, c2 = rng.poisson(lam1).astype(float), rng.poisson(np.full(len(x2), bkg)).astype(float)
    d1 = np.column_stack([X1, c1, np.sqrt(np.maximum(c1, 1))])
    d2 = np.column_stack([x2, c2, np.sqrt(np.maximum(c2, 1))])
    return d1, d2, lam1 - bkg


def old(d1, d2, ave):
    return MainWindow.aveData(None, MainWindow.pilGioxsSub(None, d1, d2), ave)


COARSE = np.linspace(-0.02, 1.02, 64)


@pytest.mark.parametrize('x2', [X1, COARSE], ids=['same grid', 'coarser grid'])
@pytest.mark.parametrize('ave', [1, 3, 7])
def test_the_values_are_those_of_before(x2, ave):
    d1, d2, _ = profiles(np.random.default_rng(1), x2)
    a, b = old(d1, d2, ave), gioxs.subtract_and_average(d1, d2, ave)
    assert a.shape == b.shape
    assert np.array_equal(a[:, :2], b[:, :2])


@pytest.mark.parametrize('ave', [1, 3, 7])
def test_on_one_grid_the_errors_are_those_of_before(ave):
    d1, d2, _ = profiles(np.random.default_rng(2), X1)
    np.testing.assert_allclose(gioxs.subtract_and_average(d1, d2, ave)[:, 2], old(d1, d2, ave)[:, 2], rtol=1e-12)


def test_on_a_coarser_background_grid_the_averaged_errors_cover():
    rng = np.random.default_rng(448)
    hits_new, hits_old, ratio = [], [], []
    for _ in range(400):
        d1, d2, truth = profiles(rng, COARSE)
        a, b = old(d1, d2, 3), gioxs.subtract_and_average(d1, d2, 3)
        x, *_ = gioxs.subtract(d1, d2)
        t = np.array([truth[(X1 >= x[0]) & (X1 <= x[-1])][i:i + 3].mean() for i in range(0, len(x), 3)])
        hits_new.append(np.abs(b[:, 1] - t) <= b[:, 2])
        hits_old.append(np.abs(a[:, 1] - t) <= a[:, 2])
        ratio.append(b[:, 2] / a[:, 2])
    new, was = 100 * np.mean(hits_new), 100 * np.mean(hits_old)
    assert 66.5 < new < 70.0, new                     # aim 68.3 %
    assert was < 63.0, was                            # the old error: about 60 %
    assert 1.1 < np.median(ratio) < 1.3
