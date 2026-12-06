"""GIOXS 1-D: a profile minus a background profile, then neighbouring points averaged, with exact errors (#448).

The window (``MainWindow.pilGioxsRun``) subtracts the background, cubic-interpolated onto the profile's Qz, and
averages ``avepoint`` neighbours. Its errors were √(σ² + σ_bg,interp²), σ_bg itself interpolated, then the
average's in quadrature as if the points were independent. Interpolated background points share the background's
points, so where the background's grid is coarser than the profile's the average's error was 0.85 × the spread,
and I ± σ covered 60 % (aim 68 %). Between the background's points the interpolated σ was 1.06 × too wide (71 %).
Here the interpolation is a linear operator W (cubic interpolation is linear in the values): a point's variance is
σ_i² + Σ_k W_ik² σ_bg,k², and an average's, over the points g of the group,

    Σ_g σ_g² / n² + Σ_k (Σ_g W_gk / n)² σ_bg,k²

so the errors are exact: 68 % in every case (synthetic, 2,000 draws each; COMPARISONS C122). The values are
those of before, computed as before. On equal grids W is the identity on the overlap and nothing changes.

No matrix product (BLAS) is used: only the diagonal is needed, and OpenBLAS under the CI's Haswell pin has crashed
in products on AMD Zen 4 runners (d970209; here once, 2026-12-06, in ``W diag Wᵀ``)."""
import numpy as np
from scipy.interpolate import interp1d


def _interpolation_matrix(x_from, x_to):
    """W with W @ y = interp1d(x_from, y, kind='cubic')(x_to) for every y."""
    eye = np.eye(len(x_from))
    return np.column_stack([interp1d(x_from, eye[j], kind='cubic')(x_to) for j in range(len(x_from))])


def subtract(data1, data2):
    """(x, y, σ, parts): ``data1`` (N, 3: x, y, σ) minus ``data2`` interpolated (cubic) onto data1's x where they
    overlap. y as MainWindow.pilGioxsSub computed it; σ exact; ``parts`` = (W, the profile's σ on the overlap, the
    background's σ), what ``average`` needs."""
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
    so = s1[ov]
    return x, y, np.sqrt(so ** 2 + np.sum(W ** 2 * s2 ** 2, axis=1)), (W, so, s2)


def average(x, y, parts, avepoint):
    """(N, 3): ``avepoint`` neighbours averaged (the last group of fewer, as MainWindow.aveData did), σ exact."""
    W, so, s2 = parts
    n = len(x)
    if avepoint <= 1:
        return np.column_stack([x, y, np.sqrt(so ** 2 + np.sum(W ** 2 * s2 ** 2, axis=1))])
    starts = np.arange(0, n, avepoint)
    sizes = np.minimum(starts + avepoint, n) - starts
    B = np.add.reduceat(W, starts, axis=0) / sizes[:, None]          # each group's mean row of W
    var = np.add.reduceat(so ** 2, starts) / sizes ** 2 + np.sum(B ** 2 * s2 ** 2, axis=1)
    groups = [slice(a, a + m) for a, m in zip(starts, sizes)]
    return np.column_stack([[np.average(x[g]) for g in groups], [np.average(y[g]) for g in groups],
                            np.sqrt(np.maximum(var, 0.0))])


def subtract_and_average(data1, data2, avepoint):
    """The GIOXS 1-D product of one group of frames: subtract, then average (N, 3: Qz, I, σ)."""
    x, y, _s, parts = subtract(data1, data2)
    return average(x, y, parts, int(avepoint))
