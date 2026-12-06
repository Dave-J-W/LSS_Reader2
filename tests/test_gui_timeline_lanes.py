"""The timeline view at thousands of scans (#477): the thumbnails' mapping, the lanes drawn one at a time, the
items kept between builds, the level of detail. Public or synthetic data only."""
import numpy as np
import pytest

import timelineview

pytestmark = pytest.mark.gui


def _map_before(x, y, model, size):
    """HeightThumb._map as it was before #477 (the range worked out again for every point): the reference."""
    if x is None or y is None or len(x) < 2:
        return [], []
    x, y = np.asarray(x, float), np.asarray(y, float)
    good = np.isfinite(x) & np.isfinite(y)
    x, y = x[good], y[good]
    if len(x) < 2 or np.ptp(x) == 0:
        return [], []
    xf = np.linspace(x.min(), x.max(), 60)
    yf = model(xf) if model is not None else None
    allv = np.r_[y, yf] if yf is not None else y
    lo, hi = float(np.min(allv)), float(np.max(allv))
    span = hi - lo if hi > lo else 1.0
    w, h = size

    def pts(xx, yy):
        return [((xi - x.min()) / np.ptp(x) * (w - 6) + 3, h - 3 - (yi - lo) / span * (h - 6))
                for xi, yi in zip(xx, yy)]
    return pts(x, y), (pts(xf, yf) if yf is not None else [])


def _cases():
    rng = np.random.default_rng(477)
    x = np.linspace(-0.2, 0.3, 41)
    y = 50 + 1000 * np.exp(-(x - 0.05) ** 2 / 0.004) + rng.normal(0, 5, x.size)
    y_nan = y.copy()
    y_nan[[3, 17]] = np.nan

    def model(xf):
        return 50 + 990 * np.exp(-(xf - 0.05) ** 2 / 0.004)
    return [(x, y, model, (64, 34)), (x, y_nan, model, (130, 68)), (x[::-1], y, None, (64, 34)),
            (rng.random(7) * 3, rng.random(7), None, (90, 47)), (np.full(5, 2.0), np.arange(5.0), None, (64, 34)),
            (x[:1], y[:1], None, (64, 34)), (None, None, None, (64, 34)), (np.array([1.0, np.nan]), y[:2], None, (64, 34))]


def test_a_thumbnail_maps_its_points_as_before_with_its_range_worked_out_once(qapp, monkeypatch, recorder):
    """#477: HeightThumb._map worked out np.ptp(x) and x.min() again for every point (52,000 np.ptp calls, 0.5 s of
    the view's 1.2 s at 3,000 scans). Now once, as arrays: the same numbers, bit for bit, and np.ptp called at most
    once per thumbnail."""
    real = np.ptp
    calls = []
    for x, y, model, size in _cases():
        want = _map_before(x, y, model, size)
        monkeypatch.setattr(np, 'ptp', lambda *a, **k: calls.append(1) or real(*a, **k))
        calls.clear()
        got = timelineview.HeightThumb._map(x, y, model, size)
        monkeypatch.setattr(np, 'ptp', real)
        assert len(calls) <= 1
        for g, w in zip(got, want):
            assert len(g) == len(w)
            assert all(float(a) == float(c) and float(b) == float(d) for (a, b), (c, d) in zip(g, w))
    x, y, model, size = _cases()[0]
    thumb = timelineview.HeightThumb(x, y, model, True, size)      # the polylines are made once, from the points
    assert thumb._polys[0].count() == len(thumb.points) == 41 and thumb._polys[1].count() == len(thumb.fit) == 60
    assert [(p.x(), p.y()) for p in thumb._polys[1]] == thumb.fit
    assert recorder.exceptions == []
