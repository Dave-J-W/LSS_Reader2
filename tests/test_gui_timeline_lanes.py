"""The timeline view at thousands of scans (#477): the thumbnails' mapping, the lanes drawn one at a time, the
items kept between builds, the level of detail. Public or synthetic data only."""
import os

import numpy as np
import pytest
from PyQt5.QtCore import QPoint
from PyQt5.QtWidgets import (QGraphicsLineItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsSimpleTextItem,
                             QVBoxLayout, QWidget)

import timelineview
from lss_core import timeline as timelinemod
from lss_core.experiment import Experiment
from test_point_times_once import long_nx

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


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


# ---- #477: each lane a group of items kept by key (Task 3)


def _host(qapp, size=(1500, 700)):
    """A TimelineView in a shown window of ``size``, laid out."""
    w = QWidget()
    lay = QVBoxLayout(w)
    v = timelineview.TimelineView(w)
    lay.addWidget(v)
    w.resize(*size)
    w.show()
    for _ in range(5):
        qapp.processEvents()
    return w, v


def _drawing(v):
    """What the view draws, item by item, whatever made it: kind, box in the scene, stacking, colours, tooltip,
    visibility, and a label's text, a path's points, a thumbnail's points, a row of dots' times and tooltips."""
    out = []
    for it in v.scene().items():
        if isinstance(it, timelineview._Lane):
            continue
        r = it.sceneBoundingRect()
        z = it.zValue() + (it.parentItem().zValue() if it.parentItem() is not None else 0.0)
        extra = ()
        if isinstance(it, QGraphicsSimpleTextItem):
            extra = (it.text(), it.brush().color().name(), it.font().pointSize(), it.font().bold())
        elif isinstance(it, timelineview.HeightThumb):
            extra = (it.size, tuple(it.points), tuple(it.fit), it.ok)
        elif isinstance(it, QGraphicsPathItem):
            p = it.path()
            extra = (tuple((p.elementAt(k).x, p.elementAt(k).y) for k in range(p.elementCount())),
                     it.pen().color().name(), it.pen().widthF())
        elif isinstance(it, (QGraphicsRectItem, QGraphicsLineItem)):
            extra = (it.pen().color().name(), it.pen().widthF(), int(it.pen().style()))
            if isinstance(it, QGraphicsRectItem):
                extra += (it.brush().color().name(), it.brush().color().alpha(), int(it.brush().style()))
        elif hasattr(it, 'xs'):                                          # a row of event dots (Task 4)
            extra = (tuple(it.xs), tuple(it.tip_of(e) for e in it.events), it.y, it.r)
        out.append((type(it).__name__, round(r.x(), 6), round(r.y(), 6), round(r.width(), 6), round(r.height(), 6),
                    z, it.toolTip(), it.isVisible(), it.data(0), extra))
    return sorted(out, key=repr)


def _timelines(tmp_path, copies=(2, 3)):
    """Timelines of NX school repeated, the file growing as in a live run (one fit cache, as the window keeps)."""
    path, cache, out, exp = str(tmp_path / 'live'), {}, [], None
    for c in copies:
        long_nx(tmp_path / 'live', c)
        exp = exp.refreshed() if exp is not None else Experiment(path)
        out.append((exp, timelinemod.build(exp, fit_cache=cache)))
    return out


@needs_nx
def test_a_grown_file_is_drawn_as_a_fresh_build_and_only_its_new_items_are_made(qapp, recorder, tmp_path):
    """#477: a live tick drew the whole scene again (sc.clear(), then every item: 1.6 s at 3,000 scans). Now each
    lane keeps its items by key: the scans already drawn keep their items (the same objects), only the new scans'
    are made, and what is drawn is what a fresh build draws."""
    (_e2, tl2), (_e3, tl3) = _timelines(tmp_path)
    host, v = _host(qapp)
    v.set_timeline(tl2)
    bars = dict(v.items['scans'])
    thumbs = dict(v.items['heights'])
    made = v.made
    v.set_timeline(tl3)
    assert all(v.items['scans'][n] is bars[n] for n in bars)               # kept, not made again
    assert all(v.items['heights'][n] is thumbs[n] for n in thumbs)
    assert sorted(v.items['scans']) == list(range(1, 46))
    assert 0 < v.made - made < 200                                           # about 14 items a copy's scan
    other, fresh = _host(qapp)
    fresh.set_timeline(tl3)
    assert _drawing(v) == _drawing(fresh)
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_an_overlay_redraws_its_own_lane_only(qapp, recorder, tmp_path):
    """#477: turning the Environment lane, the dose or the reduced lane on or off drew the whole scene again; now
    only that lane, and the drawing is a fresh build's."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    bars = dict(v.items['scans'])
    made = v.made
    v.set_env(timelinemod.column_track(exp, 'Monc'))
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    assert len(v.items['env']) == 30 and v.made - made == 30 + 1                 # a path per scan, and its label

    def scale(n):
        return timelinemod.DoseScale(n, 1.0e13, 'intensity'), 'photons/mm2'
    track = timelinemod.dose_track(exp, tl, (1.0, 0.02), scale_of=scale)
    made = v.made
    v.set_dose(track)
    assert v.made - made == len(track.rows) == len(v.items['dose']) > 0
    v.set_reduced(timelinemod.reduced_items(tl, []))                         # the series not reduced yet
    made = v.made
    v.set_reduced(v.reduced)                                                 # the same items: nothing made
    assert v.made == made
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    other, fresh = _host(qapp)
    fresh.env, fresh.dose, fresh.reduced = v.env, v.dose, v.reduced
    fresh.set_timeline(tl)
    assert _drawing(v) == _drawing(fresh)
    v.set_env(None)
    v.set_dose(None)
    assert v.items['env'] == [] and v.items['dose'] == []
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_lane_resize_moves_the_lanes_and_draws_as_a_fresh_build(qapp, recorder, tmp_path):
    """#477: a taller tab gives taller lanes (#322); the lanes now move as groups and what depends on a lane's
    height is placed again where it is (the thumbnails resized), as a fresh build at that size draws it."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    host, v = _host(qapp, (1500, 520))
    v.env = timelinemod.column_track(exp, 'Monc')
    v.set_timeline(tl)
    bars, thumbs, lanes = dict(v.items['scans']), dict(v.items['heights']), v.lanes
    host.resize(1500, 700)
    for _ in range(5):
        qapp.processEvents()
    assert v.lanes != lanes and v.is_fitted()
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    assert all(v.items['heights'][n] is thumbs[n] and thumbs[n].size == v.thumb for n in thumbs)
    other, fresh = _host(qapp, (1500, 700))
    fresh.env = v.env
    fresh.set_timeline(tl)
    assert fresh.lanes == v.lanes and _drawing(v) == _drawing(fresh)
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_an_update_keeps_the_zoom_unless_the_whole_file_was_shown(qapp, recorder, tmp_path):
    """#477: every live tick showed the whole file again (Fit all), so a zoom to look closer was lost at the next
    tick. Now the zoom and the scroll are kept; at Fit all, the whole file is shown again, its new scans too."""
    (_e2, tl2), (_e3, tl3), (_e4, tl4) = _timelines(tmp_path, (2, 3, 4))
    host, v = _host(qapp)
    v.set_timeline(tl2)
    assert v.is_fitted()
    v.zoom(8.0)
    keep = v.transform().m11(), v.horizontalScrollBar().value()
    v.set_timeline(tl3)
    assert (v.transform().m11(), v.horizontalScrollBar().value()) == keep and not v.is_fitted()
    v.fit_all()
    v.set_timeline(tl4)
    assert v.is_fitted() and v.visible_span() == pytest.approx(1.04 * v.span, rel=1e-6)
    host.close()
    assert recorder.exceptions == []


class _Ev:
    """A stand-in for a QContextMenuEvent: the position and the global position."""

    def pos(self):
        return QPoint(5, 5)

    def globalPos(self):
        return QPoint(5, 5)


def test_a_right_click_on_a_set_zero_that_is_not_listed_offers_only_the_note(qapp, recorder, monkeypatch):
    """#477 fix: a "set sh 0" line whose time is NaN equals nothing, so the menu's lookup found none and raised
    StopIteration in the event handler; now the menu offers the note alone."""
    host, v = _host(qapp, (800, 400))
    shown = []
    monkeypatch.setattr(timelineview.QMenu, 'exec_', lambda self, pos=None: shown.append(
        [a.text() for a in self.actions() if a.text()]))

    class _Item:
        def __init__(self, data):
            self._d = data

        def data(self, _k):
            return self._d
    monkeypatch.setattr(v, 'itemAt', lambda _pos: _Item(('set-zero', float('nan'), 3)))
    v.contextMenuEvent(_Ev())
    assert shown == [['Add a note here…']]
    host.close()
    assert recorder.exceptions == []
