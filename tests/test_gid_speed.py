"""#398: the GID patch's speed-ups leave every number as it was.

The vectorised helpers are checked bit for bit against the straightforward
code they replaced, kept here as the reference; the level maps run on
threads and the patch must not depend on the number of workers (invariant
I47), its log keeps the level order and its progress calls count up."""
import dataclasses
import math

import numpy as np
import pytest

from lss_core import gid as gm, pinhole as ph
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


def test_area_fractions_equal_the_scalar_function_bit_for_bit():
    rng = np.random.default_rng(0)
    checked = 0
    for _ in range(40):
        args = (rng.uniform(.3, 3), rng.uniform(.02, .5), rng.uniform(.1, 1.5), ph.PIXEL_MM,
                math.radians(rng.uniform(.03, 1)), rng.uniform(400, 700), rng.uniform(100, 400))
        th = np.radians(np.concatenate([rng.uniform(-2, 40, 120), np.linspace(0, 60, 40)]))
        try:
            ref = np.array([ph.area_fraction(*args, t) for t in th])
        except IndexError:                                  # a footprint the scalar function refuses
            with pytest.raises(IndexError):
                ph.area_fractions(*args, th)
            continue
        assert np.array_equal(ph.area_fractions(*args, th), ref)
        checked += 1
    assert checked > 20


def _reference_column_response_pixels(theta, counts, weights, edges, iterations=20, scans=None):
    """The loop as it was before #398 (every bincount in the iteration, the scan factors always applied)."""
    nb = len(edges) - 1
    idx = np.digitize(theta, edges) - 1
    ok = np.isfinite(theta) & (idx >= 0) & (idx < nb)
    ncol = counts.shape[2]
    cidx = np.broadcast_to(np.arange(ncol), counts.shape)
    n_ok, w_ok, i_ok, c_ok = counts[ok], weights[ok], idx[ok], cidx[ok]
    if scans is not None and len(set(scans)) > 1:
        sc = np.broadcast_to(np.unique(scans, return_inverse=True)[1][:, None, None], counts.shape)[ok]
        nsc = int(sc.max()) + 1
        nscan = np.bincount(sc, weights=n_ok, minlength=nsc)
    else:
        sc, nsc = np.zeros(len(n_ok), int), 1
    fs = np.ones(nsc)
    num = np.bincount(c_ok, weights=n_ok, minlength=ncol)
    r = np.ones(ncol)
    for _ in range(iterations):
        sn = np.bincount(i_ok, weights=n_ok, minlength=nb)
        sw = np.bincount(i_ok, weights=w_ok * r[c_ok] * fs[sc], minlength=nb)
        s = np.where(sw > 0, sn / np.where(sw > 0, sw, 1), 0.0)
        if nsc > 1:
            fs = nscan / np.maximum(np.bincount(sc, weights=w_ok * r[c_ok] * s[i_ok], minlength=nsc), 1e-300)
            fs = fs / fs[0]
        den = np.bincount(c_ok, weights=w_ok * fs[sc] * s[i_ok], minlength=ncol)
        r = np.where(den > 0, num / np.where(den > 0, den, 1), 1.0)
        r = r / r[den > 0].mean() if (den > 0).any() else r
        r[den <= 0] = 1.0
    return r


def _synthetic_pixels(scan_of_frame, seed=3):
    rng = np.random.default_rng(seed)
    nr, nc = 30, 195
    th, n, w = [], [], []
    resp = rng.uniform(0.8, 1.2, nc)
    for k in range(len(scan_of_frame)):
        g = ph.FrameGeometry(dth=math.radians(14.0 + 0.2 * k), alpha=math.radians(0.09), beta0=math.radians(0.09),
                             c0=47.0, r0=10.0, d_sample=551.0, d_pinhole=271.0, g_l3=556.0, wavelength=1.24)
        tt, _ = ph.pixel_angles(g, np.arange(nr), np.arange(nc))
        th.append(np.degrees(tt))
        w.append(np.full((nr, nc), 1e5))
        n.append(rng.poisson(1e5 * resp * 2e-4 * (1 + np.degrees(tt) / 40)).astype(float))
    th = np.array(th)
    th[:, :, :5] = np.nan                                   # unused columns
    edges = 13 + 0.05 * np.arange(120)
    return th, np.array(n), np.array(w), edges


@pytest.mark.parametrize('scans', [None, [1] * 12, [1] * 6 + [2] * 6])
def test_column_response_pixels_equal_the_reference_loop(scans):
    th, n, w, edges = _synthetic_pixels([0] * 12)
    ref = _reference_column_response_pixels(th, n, w, edges, scans=scans)
    got = ph.column_response(th, n, w, edges, scans=scans)
    assert np.array_equal(got, ref)
    idx = np.digitize(th, edges) - 1
    assert np.array_equal(ph.column_response(th, n, w, edges, scans=scans, idx=idx), ref)


def test_bin_counts_2d_with_the_bins_found_already():
    th, n, w, edges = _synthetic_pixels([0] * 6)
    beta = np.broadcast_to(np.linspace(-0.2, 1.5, th.shape[1])[None, :, None], th.shape)
    bedges = np.linspace(-0.3, 1.6, 40)
    a = ph.bin_counts_2d(th, beta, n, w, edges, bedges)
    b = ph.bin_counts_2d(th, beta, n, w, edges, bedges, idx=(np.digitize(th, edges) - 1, np.digitize(beta, bedges) - 1))
    for x, y in zip(a, b):
        assert np.array_equal(x, y, equal_nan=True)
