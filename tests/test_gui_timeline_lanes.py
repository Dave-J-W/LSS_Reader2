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


# ---- #477: the level of detail (Task 4)


def _tip_at(v, qapp, pos):
    """The tooltip a real help event at viewport point ``pos`` shows ('' for none)."""
    from PyQt5.QtCore import QEvent
    from PyQt5.QtGui import QHelpEvent
    from PyQt5.QtWidgets import QToolTip
    QToolTip.hideText()
    qapp.sendEvent(v.viewport(), QHelpEvent(QEvent.ToolTip, pos, v.viewport().mapToGlobal(pos)))
    return QToolTip.text() if QToolTip.isVisible() else ''


@needs_nx
def test_the_event_markers_are_rows_of_dots_with_their_tooltips(qapp, recorder):
    """#477: 5,800 markers (the macro files loaded, the re-references) were an item each, piled on a few hundred
    pixel columns at Fit all (15 ms of a paint, 3,000 scans). Now a row of dots each, one dot per pixel column,
    and the tooltip of the nearest dot under the cursor."""
    from PyQt5.QtCore import QPoint
    from PyQt5.QtWidgets import QGraphicsEllipseItem
    host, v = _host(qapp)
    v.set_timeline(timelinemod.build(Experiment(NX)))
    rows = v._marks()
    assert [(row.y, row.r) for row in rows] == [(26.0, 3.5), (40.0, 2.0)]
    tips = v.mark_tips()
    resets = [e for e in v.timeline.events if e.kind == 'reset']
    assert sum('re-referenced by' in t for t in tips) == len(resets) == 3
    assert len(tips) == len(resets) + len([e for e in v.timeline.events if e.kind == 'macro'])
    assert not any(isinstance(it, QGraphicsEllipseItem) for it in v.scene().items())
    e = resets[0]
    at = v.mapFromScene(e.t - v.t0, rows[0].scenePos().y() + rows[0].y)
    assert 're-referenced by' in _tip_at(v, qapp, at)
    assert v.mark_at(at)[1] is e and v.mark_at(at + QPoint(0, 8)) is None
    v.zoom(50.0)
    v.centerOn(e.t - v.t0, 50)
    at = v.mapFromScene(e.t - v.t0, rows[0].scenePos().y() + rows[0].y)
    assert v.mark_at(at + QPoint(5, 0))[1] is e and v.mark_at(at + QPoint(9, 0)) is None   # radius 3.5 + 2 px
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_sx_line_is_drawn_in_pieces_that_join_up(qapp, recorder, tmp_path):
    """#477: one sx path of 4,200 points took 70 ms to paint at Fit all (3,000 scans), the same in pieces of 50
    points 8 ms. The pieces join end to start and together are the step line."""
    ((exp, tl),) = _timelines(tmp_path, (3,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    pieces = [[(p.elementAt(k).x, p.elementAt(k).y) for k in range(p.elementCount())]
              for p in (it.path() for it in v.items['sx_path'])]
    assert len(pieces) > 1 and all(len(p) <= timelineview.SX_PIECE + 1 for p in pieces)
    assert all(a[-1] == b[0] for a, b in zip(pieces, pieces[1:]))
    track, y = tl.positions['Sample_X'], v._sx_y                            # the steps, as one path drew them
    want = [(track[0][1] - v.t0, y(track[0][2]))]
    for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
        want += [(tb - v.t0, y(va)), (tb - v.t0, y(vb))]
    want.append((max(s.t1 for s in tl.spans) - v.t0, y(track[-1][2])))

    def once(points):                                                        # a path keeps no point twice running
        return [xy for k, xy in enumerate(points) if k == 0 or xy != points[k - 1]]
    assert once([pieces[0][0]] + [xy for p in pieces for xy in p[1:]]) == once(want)
    assert all(it.toolTip().startswith('sx (Sample_X)') for it in v.items['sx_path'])
    host.close()
    assert recorder.exceptions == []


def _overlaps(v, items):
    """Pairs of the shown ``items`` whose boxes (px) come closer than CROWD_GAP."""
    m = v.transform().m11()
    shown = [(it.scenePos().x() * m, it.scenePos().y(), it.boundingRect().width(), it.boundingRect().height())
             for it in items if it.isVisible()]
    g = timelineview.CROWD_GAP
    return [(a, b) for i, a in enumerate(shown) for b in shown[i + 1:]
            if not (a[0] + a[2] + g <= b[0] + 1e-6 or b[0] + b[2] + g <= a[0] + 1e-6 or a[1] + a[3] <= b[1]
                    or b[1] + b[3] <= a[1])]


@needs_nx
def test_declutter_looks_at_the_view_and_a_scroll_at_what_comes_into_it(qapp, recorder, tmp_path):
    """#477: the declutter looked at every label and thumbnail at every zoom; now at those in view (and those just
    left of it that could reach into it): the others are not drawn, and a scroll by the user declutters what comes
    into view."""
    ((exp, tl),) = _timelines(tmp_path, (4,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    v.zoom(20.0)
    v.horizontalScrollBar().setValue(v.horizontalScrollBar().minimum())     # a scroll: the left end in view
    vw = v.viewport().width()

    def in_view():
        left, right = v.mapToScene(0, 0).x(), v.mapToScene(vw, 0).x()
        return [it for it in v.crowd if left <= it.scenePos().x() <= right]
    looked = []
    for it in v.crowd:                                                        # which items the declutter looks at
        it.setVisible = (lambda real, item: lambda on: (looked.append(item), real(on)))(it.setVisible, it)
    v.declutter()
    assert in_view() and set(in_view()) <= set(looked) and len(set(looked)) < len(v.crowd) / 2
    assert _overlaps(v, in_view()) == []
    looked.clear()
    v.horizontalScrollBar().setValue(v.horizontalScrollBar().maximum())     # the right end, by a scroll
    assert in_view() and set(in_view()) <= set(looked)
    assert _overlaps(v, in_view()) == []
    host.close()
    assert recorder.exceptions == []


def test_the_view_draws_without_antialiasing_and_its_curves_with_it(qapp, recorder):
    """#477: antialiasing off for the bars, lines and fills (a paint at Fit all: 41 ms without, 66 ms with it, at
    3,000 scans; on whole pixels they are crisper); the thumbnails, the dots and the sx and environment lines (1.4
    or 1.5 px wide: 1 px here and 2 px there without it) turn it on for themselves."""
    from PyQt5.QtGui import QImage, QPainter, QPainterPath
    from PyQt5.QtWidgets import QStyleOptionGraphicsItem
    host, v = _host(qapp)
    assert not v.renderHints() & QPainter.Antialiasing

    class Painter(QPainter):
        def __init__(self, device):
            super().__init__(device)
            self.hints = []

        def setRenderHint(self, hint, on=True):
            self.hints.append((hint, on))
            super().setRenderHint(hint, on)
    image = QImage(200, 100, QImage.Format_RGB32)
    path = QPainterPath()
    path.lineTo(10, 10)
    rows = timelineview._Marks(5, 2, '#9a9a9a')
    rows.set_marks([1.0, 2.0], ['a', 'b'], str)
    x, y, model, size = _cases()[0]
    for item in (timelineview.HeightThumb(x, y, model, True, size), timelineview._SmoothPath(path), rows):
        p = Painter(image)
        item.paint(p, QStyleOptionGraphicsItem())
        p.end()
        assert (QPainter.Antialiasing, True) in p.hints
    host.close()
    assert recorder.exceptions == []


# ---- #477: the level of detail, fix round 1 (Task 4's review)


def _crowd_walk(v):
    """The labels and thumbnails shown by a walk over the whole crowd from its first item, as BASE declutters it:
    {item: shown?}, worked out on the items themselves (independent of the view's own cache)."""
    m, g = v.transform().m11(), timelineview.CROWD_GAP
    boxes = sorted(((it.scenePos().x() * m, it.scenePos().y(), it.boundingRect().width(),
                     it.boundingRect().height(), it) for it in v.crowd), key=lambda b: b[0])
    shown, out = [], {}
    for x, y, w, h, it in boxes:
        shown = [b for b in shown if b[2] + g > x]
        free = all(not (y < b[3] and b[1] < y + h) for b in shown)
        out[it] = free
        if free:
            shown.append((x, y, x + w, y + h))
    return out


def _in_view(v):
    vw = v.viewport().width()
    left, right = v.mapToScene(0, 0).x(), v.mapToScene(vw, 0).x()
    return [it for it in v.crowd if left <= it.scenePos().x() <= right]


@needs_nx
def test_the_labels_shown_are_the_same_at_every_scroll(qapp, recorder, tmp_path):
    """#477 (Task 4's review): the declutter of what is in view started its walk at the view's left edge, so the
    labels shown depended on the scroll and changed during a drag (NX repeated 12 times: 12 of 150 labels differ
    from a walk over the whole crowd at the worst scroll). Now the answer is the whole crowd's, and a scroll only
    shows it."""
    ((exp, tl),) = _timelines(tmp_path, (12,))
    host, v = _host(qapp, (800, 700))
    v.set_timeline(tl)
    v.zoom(2.0)
    bar = v.horizontalScrollBar()
    positions = list(range(bar.minimum(), bar.maximum(), max((bar.maximum() - bar.minimum()) // 40, 1)))
    wrong = 0
    for value in positions + positions[::-1][::3]:                    # a drag: the bar moved, step by step
        bar.setValue(value)
        want = _crowd_walk(v)
        wrong += sum(it.isVisible() != want[it] for it in _in_view(v))
    assert len(positions) > 10 and wrong == 0
    for factor in (2.0, 0.5):                                         # and after a zoom, then a scroll
        v.zoom(factor)
        bar.setValue(bar.minimum() + (bar.maximum() - bar.minimum()) // 3)
        want = _crowd_walk(v)
        assert _in_view(v) and all(it.isVisible() == want[it] for it in _in_view(v))
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_wider_view_declutters_what_comes_into_it(qapp, recorder, tmp_path):
    """#477 (Task 4's review): a width-only resize while zoomed in left the strip that came into view undecluttered
    (600 to 1700 px at x4: 34 of 199 items in view wrong)."""
    ((exp, tl),) = _timelines(tmp_path, (12,))
    host, v = _host(qapp, (600, 700))
    v.set_timeline(tl)
    v.zoom(4.0)
    assert not v.is_fitted()
    host.resize(1700, 700)
    for _ in range(5):
        qapp.processEvents()
    assert v.viewport().width() > 1500
    want = _crowd_walk(v)
    assert len(_in_view(v)) > 50 and all(it.isVisible() == want[it] for it in _in_view(v))
    assert _overlaps(v, _in_view(v)) == []
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_session_lines_are_under_the_dose_and_the_notes(qapp, recorder, tmp_path):
    """#477 (Task 3's review): a session line is a child of a group that paints above the dose lines and the notes;
    at BASE it was under both. Its own group at z 0, made before the notes lane."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    t0, t1 = tl.range()
    mid = (t0 + t1) / 2.0
    tl.events.append(timelinemod.Event(mid, 'session', 3, 'SPEC session restarted (#E)'))
    note = timelinemod.Note(mid - 50.0, 'a note', 'text', t1=mid + 50.0, rid='n1', version=1)
    host, v = _host(qapp)
    v.set_timeline(tl, [note])
    (line,) = [it for it in v.scene().items() if isinstance(it, QGraphicsLineItem) and it.toolTip().startswith(
        'SPEC session')]
    (range_box,) = [it for it in v.scene().items() if isinstance(it, QGraphicsRectItem) and it.toolTip().startswith(
        'a note')]
    order = v.scene().items()                                       # topmost first
    assert order.index(line) > order.index(range_box)
    assert v.groups['sessions'].zValue() <= v.groups['notes'].zValue() < v.groups['lines'].zValue()
    assert v.groups['sessions'].scenePos().y() == timelineview.AXIS_H           # from the axis down, across the lanes
    assert line.line().y2() == v.total_height() - timelineview.AXIS_H
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_env_range_label_is_over_the_env_paths(qapp, recorder, tmp_path):
    """#477 (Task 3's review): the range label was made first, so the paths painted over it. It is drawn last."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    spans = tl.spans[:2]
    t = np.linspace(spans[0].t0, spans[-1].t1, 40)
    track = timelinemod.ColumnTrack('Monc', '', t, np.linspace(0.0, 1.0, 40),
                                    np.array([spans[0].scan] * 20 + [spans[1].scan] * 20))
    host, v = _host(qapp)
    v.set_timeline(tl)
    v.set_env(track)
    paths = v.items['env']
    (label,) = [it for it in v.groups['env'].childItems() if isinstance(it, QGraphicsSimpleTextItem)]
    order = v.scene().items()                                       # topmost first
    assert len(paths) == 2 and all(order.index(label) < order.index(p) for p in paths)
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_small_fills_and_lines_keep_a_whole_pixel_width(qapp, recorder, tmp_path):
    """#477 (Task 4's review): with antialiasing off a fill under a pixel wide with no outline (the result bar, a
    short note's range) vanished at some x, and a 1.6 px line was 1 or 2 px by x. Each stays visible at every
    sub-pixel offset; the set-zero line has a whole-pixel width; the sx pieces end flat."""
    from PyQt5.QtCore import Qt
    ((exp, tl),) = _timelines(tmp_path, (2,))
    t0, t1 = tl.range()
    host, v = _host(qapp)
    v.set_timeline(tl)
    m = v.transform().m11()
    bad = []
    for k in range(5):
        x = t0 + (t1 - t0) * 0.37 + k * 0.2 / m                       # fifths of a pixel apart
        red = timelinemod.Reduced('', 'reflectivity', 'R', 1, [tl.spans[0].scan], x, x, placeholder='not reduced')
        note = timelinemod.Note(x, 'n', 'text', t1=x + 0.3 / m, rid='n1', version=1)
        v.set_reduced([red])
        v.set_timeline(tl, [note])
        qapp.processEvents()
        img = v.viewport().grab().toImage()
        (bar,) = [it for it in v.scene().items() if isinstance(it, QGraphicsRectItem) and it.rect().height() == 3
                  and it.toolTip().startswith('reflectivity series')]
        (box,) = [it for it in v.scene().items() if isinstance(it, QGraphicsRectItem) and it.toolTip().startswith('n\n')]
        for what, item, row in (('bar', bar, bar.sceneBoundingRect().center().y()),
                                ('note', box, box.sceneBoundingRect().bottom() - 4)):
            px, py = v.mapFromScene(item.sceneBoundingRect().left(), row).x(), v.mapFromScene(0, row).y()
            ref = img.pixel(px - 12, py)
            if all(img.pixel(px + d, py) == ref for d in (-1, 0, 1)):
                bad.append((k, what))
    assert bad == []
    lines = [line for _e, line, _lab in v.items['set_zero']]
    assert lines and all(it.pen().widthF() == 2.0 and it.pen().isCosmetic() for it in lines)
    assert all(it.pen().capStyle() == Qt.FlatCap for it in v.items['sx_path'])
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_an_event_with_no_time_has_no_dot(qapp, recorder, tmp_path):
    """#477 (Task 4's review): an event with a NaN time is left out of the rows of dots."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    t0, _t1 = tl.range()
    tl.events.append(timelinemod.Event(float('nan'), 'macro', 1, 'a macro with no time'))
    host, v = _host(qapp)
    v.set_timeline(tl)
    assert len(v.mark_tips()) == len([e for e in tl.events if e.kind in ('reset', 'macro') and e.t == e.t])
    assert all(np.isfinite(row.xs).all() for row in v._marks())
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_session_line_made_on_a_live_tick_is_still_under_the_notes(qapp, recorder, tmp_path):
    """#477 (Task 4's re-review): the sessions group, first made after the notes lane exists (a live tick brings
    the first session event), painted over the notes: both were at z 0 and the later one is on top. The notes
    lane is at z 1 (under the dose, at 2)."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    t0, t1 = tl.range()
    mid = (t0 + t1) / 2.0
    note = timelinemod.Note(mid - 50.0, 'a note', 'text', t1=mid + 50.0, rid='n1', version=1)
    host, v = _host(qapp)
    v.set_timeline(tl, [note])
    assert 'sessions' not in v.groups
    tl.events.append(timelinemod.Event(mid, 'session', 3, 'SPEC session restarted (#E)'))
    v.set_timeline(tl, [note])                                       # the live tick: the first session event
    (line,) = [it for it in v.scene().items() if isinstance(it, QGraphicsLineItem) and it.toolTip().startswith(
        'SPEC session')]
    (range_box,) = [it for it in v.scene().items() if isinstance(it, QGraphicsRectItem) and it.toolTip().startswith(
        'a note')]
    order = v.scene().items()                                        # topmost first
    assert order.index(line) > order.index(range_box)
    assert v.groups['sessions'].zValue() < v.groups['notes'].zValue() < v.groups['dose'].zValue() if 'dose' in v.groups         else v.groups['sessions'].zValue() < v.groups['notes'].zValue()
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_lane_labels_do_not_hold_the_window_at_its_height(window, qapp, recorder, tmp_path):
    """#477 (found by its dry run): the lanes' labels had fixed heights in a layout, so once the lanes had grown with
    a tall window (#322), the window's next layout made their sum its least height, and it could not be made shorter
    again (offscreen, before: 923 px when 700 were asked). The labels are now placed by hand beside their lanes. The
    reading on a worker (#477) lets the window lay itself out during it, which made test_gui_timeline's
    test_a_taller_tab_gives_taller_lanes_and_bigger_thumbnails fail now and then."""
    from PyQt5.QtCore import QEvent
    from PyQt5.QtWidgets import QApplication
    window.resize(1600, 1000)
    window.show()
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    window.resize(1600, 1)                               # the window's least height before the lanes grow, as the
    qapp.processEvents()                                 # window takes it (the MCA tab's portrait layout,
    low = max(700, window.height())                      # LSS_TEST_SCREEN=portrait, holds it above 700 px); the
    window.resize(1600, 1000)                            # labels must add nothing to it
    qapp.processEvents()
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    tab = window.timelineTab
    QApplication.sendPostedEvents(None, QEvent.LayoutRequest)            # what any later layout of the window does
    window.layout().activate()
    window.resize(1600, 700)
    qapp.processEvents()
    assert window.height() == low
    for key, _text, h in tab.view.lanes:                                 # each label beside its lane, as high
        assert tab.laneLabels[key].height() == h and tab.laneLabels[key].y() == tab.view.lane_top(key)[0]
    assert recorder.exceptions == []


def test_a_lane_takes_its_pairs_one_at_a_time_and_keeps_an_entrys_first_key(qapp, recorder):
    """#492: _sync takes (key, make) pairs from a generator one at a time, so that a live tick holds no list of
    them; a kept entry stays under the key object it was made under (the equal key of a later drawing is let go),
    the same key twice is two entries, and an entry no longer wanted leaves the scene."""
    host, v = _host(qapp)
    pulled, made_at = [0], []

    def pairs(keys):
        for k in keys:
            pulled[0] += 1

            def make(lane, k=k):
                made_at.append((k, pulled[0]))
                return [QGraphicsLineItem(0, 0, 1, 1, lane)]
            yield ('test', k), make
    first = v._sync('notes', pairs(['a', 'b', 'b', 'c']))
    assert made_at == [('a', 1), ('b', 2), ('b', 3), ('c', 4)]              # each made as soon as it was taken
    assert first[1] is not first[2]                                         # the same key twice: two entries
    lane = v.groups['notes']
    key_a = next(k for k in lane.entries if k == ('test', 'a'))
    made_at.clear()
    again = v._sync('notes', pairs(['a', 'b', 'b']))                        # 'c' no longer wanted
    assert made_at == []
    assert [g[0] for g in again] == [g[0] for g in first[:3]]               # the same items
    assert next(k for k in lane.entries if k == ('test', 'a')) is key_a      # under the key it was made under
    assert set(lane.entries) == set(lane.seen)
    gone = first[3][0]
    assert gone.scene() is None and len(lane.entries) == 3
    host.close()
    assert recorder.exceptions == []


def _long_timeline(n):
    """A timeline of ``n`` scans, as a fresh build of a long live run gives it: a step in sx every 4th scan, an
    abort every 10th, a re-reference every 25th."""
    tl = timelinemod.Timeline()
    t, sx = 1.7e9, 10.0
    for k in range(1, n + 1):
        tl.spans.append(timelinemod.ScanSpan(k, 'ascan th 0 1 20 1', t, t + 50.0, 21, k % 10 == 0, 'other'))
        if k % 4 == 0:
            tl.steps.append(timelinemod.Step('Sample_X', k, t - 10.0, t, sx, sx + 0.5))
            sx += 0.5
        tl.positions.setdefault('Sample_X', []).append((k, t, sx))
        if k % 10 == 0:
            tl.events.append(timelinemod.Event(t + 50.0, 'abort', k, 'scan aborted'))
        if k % 25 == 0:
            tl.events.append(timelinemod.Event(t + 55.0, 'reset', k, 'set th 1.2', 'th', 1.0, 1.2))
        t += 60.0
    return tl


def test_an_unchanged_long_run_drawn_again_sets_off_no_garbage_collection(qapp, recorder):
    """#492: at 3,000 scans a live tick's drawing set off a young garbage collection about 57 times (the keys,
    makers and pairs of every scan alive at once, then the sx line's 6,000 corners), which pushed the tick's
    short-lived objects into the old generation and set off a full collection (0.035 s) nearly every tick. Drawn
    again from a fresh build with nothing changed, the drawing now leaves nothing behind and holds no list of
    pairs, so it sets off none (one at most: the young count is wherever it was when the drawing began)."""
    import copy
    import gc
    host, v = _host(qapp)
    tl = _long_timeline(3000)
    v.set_timeline(tl)
    fresh = copy.deepcopy(tl)                                               # equal, but new objects
    made = v.made
    runs = []

    def cb(phase, info):
        if phase == 'start':
            runs.append(info['generation'])
    gc.collect()
    gc.callbacks.append(cb)
    try:
        v.set_timeline(fresh)
    finally:
        gc.callbacks.remove(cb)
    assert v.made == made                                                   # nothing made again
    assert len(runs) <= 1, runs
    host.close()
    assert recorder.exceptions == []
