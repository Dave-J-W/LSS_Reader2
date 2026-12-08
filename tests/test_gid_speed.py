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


# ---- levels on threads -------------------------------------------------------------------------------------------

NR, NC = 487, 195


def make_gid_frames(nlevels=3, dths=None, seed=1, nscans=1, rows=NR):
    """gid.GIDFrame objects of ``nlevels`` pinhole Qz levels (β0 0.09° upwards in steps of 2°), one detector-angle
    scan (or ``nscans`` overlapping ones) each, Poisson counts of a smooth truth (a few columns of weak peak)."""
    rng = np.random.default_rng(seed)
    dths = np.arange(14.0, 18.01, 0.2) if dths is None else np.asarray(dths, float)
    truth = lambda t, b: 2e-4 * (1 + 2 * np.exp(-((t - 16.5) / 0.3) ** 2)) * (1 + 0.1 * b)
    wl, ta = 1.24, math.radians(0.09)
    params = dict(S1L=1.0, S1R=1.0, S1T=0.05, S1B=0.05, S4L=0.1, S4R=0.1, S5L=3.0, S5R=14.0, g_l1=0.0, g_l2=678.0,
                  g_l3=556.0)
    out = []
    for k in range(nlevels):
        beta0 = math.radians(0.09 + 2.0 * k)
        alpha = math.asin((math.sin(beta0) + math.sin(ta)) / 2)
        qz = 4 * math.pi * math.sin(alpha) / wl
        for si in range(nscans):
            part = dths[si * len(dths) // nscans: (si + 1) * len(dths) // nscans + (1 if si + 1 < nscans else 0)]
            for d in part:
                g = ph.FrameGeometry(dth=math.radians(d), alpha=ta, beta0=beta0, c0=47.0, r0=53.0, d_sample=551.0,
                                     d_pinhole=271.0, g_l3=556.0, wavelength=wl)
                tt, bb = (np.degrees(a) for a in ph.pixel_angles(g, np.arange(rows), np.arange(NC)))
                data = rng.poisson(1e5 * (1.0 - 0.08 * k) * truth(tt, bb)).astype(float)
                out.append(gm.GIDFrame(data, np.sqrt(data), 1e5, 0, 10 * (k + 1) + si, qz, alpha, ta, math.radians(d),
                                       wl, (47.0, 53.0), 551.0, 271.0, 0.0, (2.0, 0.1, 0.2, 17.0), dict(params)))
    return out


def _compare(a, b):
    """Deep equality of what pinhole_patch returns: arrays bit for bit (NaN equal), everything else by =="""
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        assert np.array_equal(np.asarray(a), np.asarray(b), equal_nan=True)
    elif isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            _compare(a[k], b[k])
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            _compare(x, y)
    elif isinstance(a, float) and a != a:
        assert b != b
    else:
        assert a == b


# quick (#439): 11 frames a level on a detector of 200 rows; the full size (21 frames, 487 rows) nightly
SIZES = [dict(dths=np.arange(14.0, 16.01, 0.2), rows=200), pytest.param(dict(rows=NR), marks=pytest.mark.slow)]


@pytest.mark.parametrize('size', SIZES)
def test_the_patch_does_not_depend_on_the_number_of_workers(monkeypatch, size):
    frames = make_gid_frames(3, nscans=2, **size)     # two scans a level: each level logs its scan join
    gp = gm.GIDParams.for_detector((size['rows'], NC))
    res = []
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        log = []
        res.append((gm.pinhole_patch(frames, gp, log=log), log))
    _compare(res[0], res[1])
    ranks = [gm.LEVEL_NAMES.index(e['label']) for e in res[0][1] if e.get('label') in gm.LEVEL_NAMES]
    assert ranks and ranks == sorted(ranks)                              # the log lists the levels in order


@pytest.mark.slow       # 59 s on CI (#439); I47's quick check is the synthetic test above
def test_nx_patch_does_not_depend_on_the_number_of_workers(monkeypatch):
    frames, _ = Experiment(SPEC).gid_frames([11, 12])
    gp = gm.GIDParams.for_detector(np.shape(frames[0].data))
    res = []
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        log = []
        res.append((gm.pinhole_patch(frames, gp, log=log), log))
    _compare(res[0], res[1])


@pytest.mark.parametrize('size', SIZES)
def test_progress_counts_levels_up_and_ends_joined(monkeypatch, size):
    frames = make_gid_frames(3, **size)
    gp = gm.GIDParams.for_detector((size['rows'], NC))
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        calls = []
        gm.pinhole_patch(frames, gp, progress=lambda *a: calls.append(a))
        assert calls == [('level', 0, 3), ('level', 1, 3), ('level', 2, 3), ('joined', 3, 3)]


def test_the_first_failing_level_in_level_order_is_the_error(monkeypatch):
    """Levels 2 and 3 cannot be mapped (one frame each); the error names the middle one, as the serial loop did."""
    f1 = make_gid_frames(1)
    rest = make_gid_frames(3)
    one = [f for f in rest if f.qz != f1[0].qz]
    seen = set()
    sparse = [f for f in one if not (f.qz in seen or seen.add(f.qz))]       # one frame at each upper level
    gp = gm.GIDParams.for_detector((NR, NC))
    msgs = []
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        with pytest.raises(gm.GIDError) as e:
            gm.pinhole_patch(f1 + sparse, gp)
        msgs.append(str(e.value))
    assert msgs[0] == msgs[1] and 'middle Qz' in msgs[0]


def test_products_equal_the_plain_griddata_ones(monkeypatch):
    """The Q regridding shares one triangulation among the map, its errors and their parts; scipy's own
    griddata, called once per array, gives the same numbers bit for bit (also relaxed, with the error parts)."""
    rows = 160                                         # a smaller map (253 × 136): scipy's own path is slow
    frames = make_gid_frames(2, dths=np.arange(14.0, 17.01, 0.25), rows=rows)
    gp = gm.GIDParams.for_detector((rows, NC))
    patch, _, _, jinfo = gm.pinhole_patch(frames, gp)
    X, Y, D, E = gm.map_arrays(patch)
    parts = gm.error_parts(jinfo, D.shape)
    assert parts is not None
    args = (X, Y, D, E, 'Q', frames[0].true_alpha, frames[0].wavelength)
    shared = [gm.products(*args, relax=r, parts=parts) for r in (False, True)]
    plain = gm._scipy_griddata
    monkeypatch.setattr(gm, 'griddata', lambda p, v, xi, method='linear', fill_value=np.nan, triangulation=None:
                        plain(p, v, xi, method=method, fill_value=fill_value))
    alone = [gm.products(*args, relax=r, parts=parts) for r in (False, True)]
    for a, b in zip(shared, alone):
        _compare(a, b)
