"""GIOXS 1-D: a profile minus a background profile, then neighbouring points averaged, with exact errors (#448).

The window (``MainWindow.pilGioxsRun``) subtracts the background, cubic-interpolated onto the profile's Qz, and
averages ``avepoint`` neighbours. Its errors were √(σ² + σ_bg,interp²), σ_bg itself interpolated, then the
average's in quadrature as if the points were independent. Interpolated background points share the background's
points, so where the background's grid is coarser than the profile's the average's error was 0.85 × the spread,
and I ± σ covered 60 % (aim 68 %). Between the background's points the interpolated σ was 1.06 × too wide (71 %).
Here the interpolation is a linear operator W (cubic interpolation is linear in the values), so

    cov = diag(σ²) + W diag(σ_bg²) Wᵀ,    then the average's  A cov Aᵀ

and the errors are exact: 68 % in every case (synthetic, 2,000 draws each; COMPARISONS C122). The values are
those of before, computed as before. On equal grids W is the identity on the overlap and nothing changes."""
import numpy as np
from scipy.interpolate import interp1d


def _interpolation_matrix(x_from, x_to):
    """W with W @ y = interp1d(x_from, y, kind='cubic')(x_to) for every y."""
    eye = np.eye(len(x_from))
    return np.column_stack([interp1d(x_from, eye[j], kind='cubic')(x_to) for j in range(len(x_from))])


def subtract(data1, data2):
    """(x, y, σ, covariance): ``data1`` (N, 3: x, y, σ) minus ``data2`` interpolated (cubic) onto data1's x where
    they overlap. y as MainWindow.pilGioxsSub computed it; σ from the full covariance."""
    data1, data2 = np.asarray(data1, float), np.asarray(data2, float)
    x1, y1, s1 = data1[:, 0], data1[:, 1], data1[:, 2]
    x2, y2, s2 = data2[:, 0], data2[:, 1], data2[:, 2]
    ov = np.where(np.logical_and(x1 <= x2[-1], x1 >= x2[0]))
    x = x1[ov]
    y = y1[ov] - interp1d(x2, y2, kind='cubic')(x)
    if len(x1) == len(x2) and np.array_equal(x1, x2):
        W = np.eye(len(x2))[ov]
    else:
        W = _interpolation_matrix(x2, x)
    cov = np.diag(s1[ov] ** 2) + (W * s2 ** 2) @ W.T
    return x, y, np.sqrt(np.diag(cov)), cov


def average(x, y, cov, avepoint):
    """(N, 3): ``avepoint`` neighbours averaged (the last group of fewer, as MainWindow.aveData did), σ from
    A cov Aᵀ."""
    n = len(x)
    if avepoint <= 1:
        return np.column_stack([x, y, np.sqrt(np.diag(cov))])
    groups = [np.arange(i, min(i + avepoint, n)) for i in range(0, n, avepoint)]
    A = np.zeros((len(groups), n))
    for k, g in enumerate(groups):
        A[k, g] = 1.0 / len(g)
    out = np.column_stack([[np.average(x[g]) for g in groups], [np.average(y[g]) for g in groups],
                           np.sqrt(np.maximum(np.diag(A @ cov @ A.T), 0.0))])
    return out


def subtract_and_average(data1, data2, avepoint):
    """The GIOXS 1-D product of one group of frames: subtract, then average (N, 3: Qz, I, σ)."""
    x, y, _s, cov = subtract(data1, data2)
    return average(x, y, cov, int(avepoint))
