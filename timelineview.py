"""The sample timeline tab (F83, phase 1c): a view of lss_core.timeline.

Owner, 2026-11-24: a tab in the main window (docs/gui/questions.md). The
design is docs/gui/timeline/research.md section 5: lanes on one time axis
(the file's local clock), each with its label at the left:

- Events: "set sh 0: new sample?" as a red line through every lane;
  re-referencing (µm), aborts, macro files loaded, SPEC session restarts;
  gaps without scans shaded across every lane.
- sx: the sample's x position from each scan's #P, as steps.
- Sample height: each sh scan with its FWHM and p (F78), grey when the
  scan holds no reflected beam.
- Scans: bars from start to end, coloured by kind; aborted scans paler.

Labels and thumbnails keep their size at every zoom, so on a long file they
would pile up: in each row only those that clear the one before are shown, and
zooming in brings the others back (#306, the owner, 2026-12-01: "The timeline
looks like garbage"). Their details stay in the tooltips of the lines, ticks
and markers, which are always drawn.

The wheel zooms the time axis only (about the cursor); drag pans;
double-click or "Fit all" shows everything. A click on a scan bar or an sh
scan selects that scan in the scan list. Tooltips everywhere (rule 9).

#322 (the owner, 2026-12-01: "Do everything you suggest"): the axis gives the
date at its left and at every midnight; the lanes share out the tab's height
(the thumbnail lanes most, so the thumbnails grow); a legend says what each
scan colour is; a drag along the time axis selects the scans in that range; the
clock time and the scan under the cursor are read out.

The owner, 2026-12-23 ("Embed the Timeline"): the Experiment layout's Session page shows this timeline too, live. Its
tab follows the main window's (TimelineTab.add_follower): it draws what that one draws, its clicks, notes and choices
are that one's, and only its zoom, scroll and cursor are its own.
Drawn with QGraphicsScene (research §5: no new dependency; 3,000 bars draw
in milliseconds). Time is the scene's x in seconds from the first scan;
items that must not stretch (labels, markers) ignore the view's transform.
"""
import bisect
import contextlib
import itertools
import time

import numpy as np
from PyQt5.QtCore import Qt, QEvent, QPointF, QRectF, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsRectItem,
                             QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QLabel, QMenu,
                             QPushButton, QToolTip, QVBoxLayout, QWidget)

from views import addendumtip

AXIS_H = 22                                   # px at the top for the time axis
LANES = (('events', 'Events', 46), ('sx', 'sx (mm)', 46), ('height', 'Sample height', 64), ('scans', 'Scans', 34),
         ('reduced', 'Reduced', 48), ('env', 'Environment', 56), ('notes', 'Notes', 34))
THUMB_W, THUMB_H = 64, 34                     # px: a thumbnail at the lanes' least height
THUMB_ASPECT = THUMB_W / THUMB_H
HEIGHT_PAD, REDUCED_PAD = 30, 14              # px of the sample-height and reduced lanes that are not thumbnail
# #322: the tab's spare height, shared out by weight up to a most (px) per lane: the thumbnails grow to about 3x,
# the strip charts (sx, environment) most after them; the scan bars keep their height
LANE_GROWTH = (('height', 3, 66), ('reduced', 3, 66), ('sx', 1, 80), ('env', 2, 120), ('events', 1, 24),
               ('notes', 1, 40))
KIND_COLOURS = {'reflectivity': '#1f77b4', 'gid': '#2ca02c', 'height': '#9467bd', 'burn': '#d62728',
                'xfntr': '#ff7f0e', 'gisaxs': '#17becf', 'energy': '#bcbd22', 'other': '#8c8c8c'}
EVENT_COLOURS = {'set-zero': '#d00000', 'reset': '#e08000', 'abort': '#555555', 'macro': '#9a9a9a',
                 'session': '#000000'}
# #322 (c): the legend's words for each scan colour, and what makes a scan that kind (lss_core.series.infer,
# lss_core.fitcore.peaks.is_height_scan; a '#U Series kind=...' line, when SPEC writes one, says it outright)
KIND_TIPS = {
    'reflectivity': ('reflectivity', 'Specular reflectivity: consecutive L scans (hklscan, more than one point, no '
                     'spectrum per point) whose Qz ranges move up and overlap or touch'),
    'gid': ('GID', 'Grazing-incidence diffraction: consecutive "ascan dth" scans with Pilatus frames, one per Qz '
            'level'),
    'height': ('sample height', 'A sample-height scan: ascan, a2scan, dscan or d2scan of sh over a range'),
    'burn': ('burn test', 'A burn test: an "ascan ih" that does not move (start = end), at least 3 points (the '
             'beamline\'s standard)'),
    'xfntr': ('XFNTR', 'Fluorescence near total reflection: consecutive L scans with a fluorescence spectrum per '
              'point (#V)'),
    'gisaxs': ('GISAXS', 'GISAXS: a "#U Series kind=gisaxs" line'),
    'energy': ('energy', 'Energy scans: consecutive escan scans (EXAFS, edges)'),
    'other': ('other', 'Any other scan: alignment, the direct beam, a scan in no series'),
}
AXIS_TIP = ('The file\'s local clock, with the date at the left and at every midnight. Drag along this axis to '
            'select the scans in that time range in the scan list')
TICK_STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400)
CROWD_GAP = 4                                 # px kept between two labels or thumbnails of one row (#306)
# #477, measured at 3,000 scans (NX school repeated, Fit all): one sx path of 4,200 points took 70 ms to paint, the
# same in pieces of 50 points 8 ms; 5,800 event markers took 15 ms as items, 4 ms as two rows of dots
SX_PIECE = 50                                 # points of the sx line per path
MARK_SLOP = 2                                 # px around an event marker that still show its tooltip


def lane_top(key, lanes=LANES):
    y = AXIS_H
    for k, _label, h in lanes:
        if k == key:
            return y, h
        y += h
    raise KeyError(key)


def total_height(lanes=LANES):
    return AXIS_H + sum(h for _k, _l, h in lanes)


def lane_heights(spare):
    """#322 (b): the lanes with ``spare`` px of the tab shared out among LANE_GROWTH's lanes by weight, none
    beyond its most; what is left over stays below the lanes."""
    grow = {k: 0.0 for k, _w, _c in LANE_GROWTH}
    left = max(float(spare), 0.0)
    todo = list(LANE_GROWTH)
    while left > 0.5 and todo:
        total = float(sum(w for _k, w, _c in todo))
        used, still = 0.0, []
        for k, w, most in todo:
            give, room = left * w / total, most - grow[k]
            if give >= room:
                grow[k], used = most, used + room
            else:
                grow[k], used = grow[k] + give, used + give
                still.append((k, w, most))
        left -= used
        if len(still) == len(todo):
            break
        todo = still
    return tuple((k, label, h + int(grow.get(k, 0.0))) for k, label, h in LANES)


def tick_step(span_s, target=8):
    """A clock-friendly tick spacing (s) giving about ``target`` ticks over ``span_s``."""
    for s in TICK_STEPS:
        if span_s / s <= target:
            return s
    return TICK_STEPS[-1] * max(1, int(span_s / TICK_STEPS[-1] / target))


class _Lane(QGraphicsItem):
    """A lane's items, as its children (#477), at the lane's top: a lane resized moves as one, and an overlay turned
    on or off redraws its own lane. Draws nothing itself. ``entries``: {key: [items]}, each entry made once and kept
    while its key (everything it is drawn from) is wanted (TimelineView._sync). ``seen``: {key: the number of the
    last drawing that wanted it}, the same keys as ``entries``."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.entries = {}
        self.seen = {}
        self.stamp = 0
        self.setFlag(QGraphicsItem.ItemHasNoContents)

    def boundingRect(self):
        return QRectF()

    def paint(self, painter, option, widget=None):
        pass


class _Marks(QGraphicsItem):
    """One row of event markers (#477: the re-references, the macro files loaded), drawn as one item: a dot of
    ``r`` px at each event's time, one per pixel column (thousands of them share a few hundred columns at Fit all),
    only those in view. ``events`` and ``tip_of(event)``: what each one says; the view shows the nearest one's
    tooltip (TimelineView.mark_at). Its box spans the whole row, so any repaint of the row draws it."""

    def __init__(self, y, r, colour, parent=None):
        super().__init__(parent)
        self.y, self.r, self.colour = float(y), float(r), QColor(colour)
        self.xs = np.zeros(0)
        self.events = []
        self.tip_of = lambda e: ''

    def set_marks(self, xs, events, tip_of):
        order = np.argsort(np.asarray(xs, float), kind='stable')
        self.xs = np.asarray(xs, float)[order]
        self.events = [events[k] for k in order]
        self.tip_of = tip_of
        self.update()

    def boundingRect(self):
        return QRectF(-1e9, self.y - self.r - 1, 2e9, 2 * self.r + 2)

    def paint(self, painter, option, widget=None):
        if not len(self.xs):
            return
        t = painter.worldTransform()
        m, dx = t.m11(), t.dx()
        reach = self.r + 1
        a = np.searchsorted(self.xs, (-reach - dx) / m)
        b = np.searchsorted(self.xs, (painter.device().width() + reach - dx) / m, 'right')
        px = np.unique(np.rint(self.xs[a:b] * m + dx))
        y = t.map(QPointF(0.0, self.y)).y()
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(self.colour, 1.0))
        painter.setBrush(QBrush(self.colour))
        for x in px.tolist():
            painter.drawEllipse(QPointF(x, y), self.r, self.r)
        painter.restore()


class _SmoothPath(QGraphicsPathItem):
    """A path drawn with antialiasing (#477: the view draws without it; a line 1.4 or 1.5 px wide drawn without it
    is 1 px here and 2 px there): the sx line and the environment's."""

    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        super().paint(painter, option, widget)
        painter.restore()


class HeightThumb(QGraphicsItem):
    """A sample-height scan drawn small: the data (grey) and its
    super-Gaussian fit (purple), at a fixed size in pixels (it ignores the
    zoom); framed purple when fitted, grey when there was no beam."""

    def __init__(self, x, y, model=None, ok=True, size=(THUMB_W, THUMB_H)):
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self._source = (x, y, model)
        self.size = (int(size[0]), int(size[1]))
        self.points, self.fit = self._map(x, y, model, self.size)
        self._polys = self._polygons()
        self.ok = ok

    def set_size(self, size):
        """Drawn at ``size`` (px) where it is (#477: the lanes' heights changed; the thumbnail is not made again)."""
        size = (int(size[0]), int(size[1]))
        if size == self.size:
            return
        self.prepareGeometryChange()
        self.size = size
        self.points, self.fit = self._map(*self._source, size)
        self._polys = self._polygons()
        self.update()

    @staticmethod
    def _map(x, y, model, size=(THUMB_W, THUMB_H)):
        """The points and the fit in the thumbnail's pixels: (data, fit) as lists of (x, y). #477: the x range is
        worked out once, and the points mapped as arrays (the range was worked out again for every point: 52,000
        np.ptp calls, 0.5 s of the view's 1.2 s at 3,000 scans); the same numbers as before, bit for bit."""
        if x is None or y is None or len(x) < 2:
            return [], []
        x, y = np.asarray(x, float), np.asarray(y, float)
        good = np.isfinite(x) & np.isfinite(y)
        x, y = x[good], y[good]
        if len(x) < 2:
            return [], []
        x0, x1 = x.min(), x.max()
        width = x1 - x0                                       # np.ptp(x)
        if width == 0:
            return [], []
        xf = np.linspace(x0, x1, 60)
        yf = model(xf) if model is not None else None
        allv = np.r_[y, yf] if yf is not None else y
        lo, hi = float(np.min(allv)), float(np.max(allv))
        span = hi - lo if hi > lo else 1.0

        w, h = size

        def pts(xx, yy):
            return list(zip(((xx - x0) / width * (w - 6) + 3).tolist(), (h - 3 - (yy - lo) / span * (h - 6)).tolist()))
        return pts(x, y), (pts(xf, yf) if yf is not None else [])

    def _polygons(self):
        """The data and the fit as QPolygonF, made once (#477: paint made a QPointF per point at every paint)."""
        return tuple(QPolygonF([QPointF(px, py) for px, py in pts]) for pts in (self.points, self.fit))

    def boundingRect(self):
        return QRectF(0, 0, self.size[0], self.size[1])

    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)        # curves (#477: the view draws without it)
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor(KIND_COLOURS['height'] if self.ok else '#bdbdbd'), 1.2))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor('#555555'), 1.0))
            painter.drawPolyline(self._polys[0])
        if self.fit:
            painter.setPen(QPen(QColor(KIND_COLOURS['height']), 1.4))
            painter.drawPolyline(self._polys[1])
        painter.restore()


class ResultThumb(HeightThumb):
    """A saved result's thumbnail on the reduced lane (phase 1d): its first
    two columns (log R against Qz for a reflectivity; I against Qz for
    fluorescence, whose first columns are frame and Qz; none for a GID map,
    a 2D map), framed in its kind's colour; amber and dashed when out of
    date; a dashed grey box saying why for a placeholder."""

    def __init__(self, item, size=(THUMB_W, THUMB_H)):
        d = item.data
        x = y = None
        if item.kind == 'gid map':
            d = None                       # a map, not a curve: the framed box only (2026-11-26)
        if d is not None and getattr(d, 'ndim', 0) == 2 and d.shape[0] > 1 and d.shape[1] > 1:
            x, y = d[:, 0], d[:, 1]
            if item.kind == 'fluorescence' and d.shape[1] >= 4:
                x, y = d[:, 1], d[:, 3]    # Qz and I (columns frame, Qz, E, I, dI[, I_xeray, dI_xeray])
            if item.kind == 'reflectivity':
                with np.errstate(divide='ignore', invalid='ignore'):
                    y = np.where(y > 0, np.log10(np.where(y > 0, y, 1.0)), np.nan)
        super().__init__(x, y, None, True, size)
        self.item = item

    def paint(self, painter, option, widget=None):
        it = self.item
        kind = {'gid map': 'gid', 'gid cut': 'gid', 'burn test': 'burn', 'fluorescence': 'xfntr'}.get(it.kind, it.kind)
        colour = KIND_COLOURS.get(kind, KIND_COLOURS['other'])
        if it.placeholder:
            painter.setBrush(QBrush(QColor('#f4f4f4')))
            painter.setPen(QPen(QColor('#9a9a9a'), 1.0, Qt.DashLine))
            painter.drawRect(self.boundingRect())
            painter.setPen(QPen(QColor('#666666')))
            f = QFont()
            f.setPointSize(7)
            painter.setFont(f)
            painter.drawText(self.boundingRect(), Qt.AlignCenter | Qt.TextWordWrap, it.placeholder)
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)        # curves (#477: the view draws without it)
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor('#e08000' if it.stale else colour), 1.4, Qt.DashLine if it.stale else Qt.SolidLine))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor(colour), 1.0))
            painter.drawPolyline(self._polys[0])
        painter.restore()


class TimelineView(QGraphicsView):
    """The lanes. ``scanClicked(n)`` when a scan bar or an sh scan is clicked; ``rangeSelected(t0, t1)`` when a
    range is dragged along the time axis; ``hovered(text)``: what is under the cursor (#322)."""
    scanClicked = pyqtSignal(int)
    resultClicked = pyqtSignal(str)                 # a saved result's id (the reduced lane)
    answerGiven = pyqtSignal(float, int, str)       # a set-zero's time, the scan before it, the answer
    noteWanted = pyqtSignal(float)                  # the time a note is to be added at
    rangeSelected = pyqtSignal(float, float)        # #322 (d): Unix times dragged along the axis
    hovered = pyqtSignal(str)                       # #322 (e): the time and scan under the cursor, '' when it left
    lanesChanged = pyqtSignal()                     # #322 (b): the lanes' heights changed with the view's

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('timelineView')
        self.setScene(QGraphicsScene(self))
        # #477: no antialiasing for the bars, lines and fills (straight, on whole pixels: crisper, and a paint at Fit
        # all took 41 ms without it against 66 ms with it, 3,000 scans); the thumbnails and the event dots keep it
        self.setRenderHint(QPainter.Antialiasing, False)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.lanes = LANES
        self.thumb = (THUMB_W, THUMB_H)              # px: a sample-height scan's thumbnail, at these lanes
        self.rthumb = (THUMB_W, THUMB_H)             # px: a saved result's
        self.setMinimumHeight(total_height() + 24)
        self.timeline = None
        self.t0 = 0.0
        self.span = 1.0
        self.offset = 0.0
        self.items = self._no_items()
        self.groups = {}                 # #477: name -> _Lane: the lanes, and 'grid', 'gaps', 'lines', 'sessions' across them
        self._frame = None               # #477: (t0, UTC offset) the items were drawn for; another: drawn anew
        self._crowds, self._extra_crowd = {}, []
        self.made = 0                    # #477: items made so far (a live tick makes only the new scans')
        self._quiet = 0                  # #477: inside a zoom or a fit, which declutter once at their end
        self._crowd_x = None             # #477: the crowd sorted by scene x, and its widest item (px); None: to sort
        self._shown = None               # #477: (scale, shown? per item of _crowd_x): the walk from the first label
        self.horizontalScrollBar().valueChanged.connect(self._scrolled)
        self.notes = []
        self.answer_of = lambda event: ''
        self.dose = None                 # F107: a lss_core.timeline.DoseTrack, drawn over the sx line
        self.reduced = []                # phase 1d: lss_core.timeline.Reduced items, the reduced lane
        self.env = None                  # phase 2: a lss_core.timeline.ColumnTrack, the environment lane
        self.mirrors = []                # 2026-12-23: the followers' views, given each overlay this one is given
        self._sx_y = None
        self.crowd = []                  # #306: labels and thumbnails shown only where they do not overlap
        self._starts, self._order = [], []
        self._drag = None                # #322 (d): where a drag along the axis began (scene x), and its band
        self._band = None

    # ---- lanes (#322 b)

    def lane_top(self, key):
        return lane_top(key, self.lanes)

    def total_height(self):
        return total_height(self.lanes)

    def fit_lanes(self, declutter=True):
        """Share the view's height out among the lanes (lane_heights); the thumbnails follow their lanes. True
        when the lanes changed: then each lane's group moves to its new top, and what depends on a lane's height
        is placed again where it is (#477: nothing is made again but the sx line's and the environment's paths,
        whose scale follows the height). ``declutter``: False when a fit follows (resizeEvent)."""
        bar = self.horizontalScrollBar().sizeHint().height()     # kept free whether or not the bar shows
        avail = self.height() - 2 * self.frameWidth() - bar
        lanes = lane_heights(avail - total_height())
        if lanes == self.lanes:
            return False
        self.lanes = lanes
        hh = {k: h for k, _l, h in lanes}
        th, rh = hh['height'] - HEIGHT_PAD, hh['reduced'] - REDUCED_PAD
        self.thumb = (int(round(th * THUMB_ASPECT)), th)
        self.rthumb = (int(round(rh * THUMB_ASPECT)), rh)
        self.lanesChanged.emit()
        if self.timeline is not None and self._frame is not None:
            self._crowd_x = None                                # the declutter's boxes move and grow: made again
            with self._still():
                for name, lane in self.groups.items():
                    lane.setPos(0, self._group_y(name))
                self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
                self._draw(self.timeline)
            if declutter:
                self.declutter()
            self.viewport().update()
        return True

    def is_fitted(self):
        """True while the whole file is shown (Fit all, and not zoomed since)."""
        return abs(self.visible_span() - 1.04 * self.span) < 1e-6 * self.span + 1

    # ---- building (#477: each lane is a group of items kept by key, so that a live tick makes only the new
    # scans' items, an overlay turned on or off redraws its own lane, and a lane resized moves as one)

    def clear(self):
        """Nothing drawn: the scene emptied, the lanes and what they held forgotten."""
        self.scene().clear()
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self._band = self._drag = None
        self.timeline = None
        self._order, self._starts = [], []
        self.crowd, self._crowd_x = [], None
        self.items = self._no_items()

    @staticmethod
    def _no_items():
        return {'scans': {}, 'heights': {}, 'events': [], 'steps': [], 'gaps': [], 'notes': [], 'set_zero': [],
                'dose': [], 'reduced': [], 'env': [], 'sx_path': []}

    def _drop(self):
        """Every lane's items removed (another file, or a file that now starts earlier: every x moves)."""
        sc = self.scene()
        for lane in self.groups.values():
            sc.removeItem(lane)
        for item in self._extra_crowd:
            if item.scene() is sc:
                sc.removeItem(item)
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self.crowd, self._crowd_x = [], None
        self.items = self._no_items()

    def set_timeline(self, tl, notes=()):
        """Draw ``tl``. #477: what is drawn already and is the same is kept, so that a live tick makes only the new
        scans' items (and those of a scan that grew). The zoom and the scroll are kept, unless the whole file was
        shown (then the whole file is shown again, its new scans too) or the file is another one."""
        from lss_core import timeline as timelinemod
        fitted = self.timeline is None or self._frame is None or self.is_fitted()
        keep = self.transform(), self.horizontalScrollBar().value()
        self.timeline = tl
        self.notes = list(notes)
        self.answer_of = timelinemod.answers(self.notes)
        order = sorted(tl.spans, key=lambda s: s.t0)
        self._order, self._starts = order, [s.t0 for s in order]
        t0, t1 = tl.range()
        if t0 is None:
            self._drop()
            self.t0, self.span = 0.0, 1.0
            return
        times = [e.t for e in tl.events if e.t == e.t]           # events after the last scan too (macro loads)
        t0, t1 = min([t0] + times), max([t1] + times)
        self.offset = tl.utc_offset
        frame = (t0, self.offset)                                # every x and every tooltip's clock depend on it
        if frame != self._frame:
            self._drop()
            self._frame, fitted = frame, True
        self.t0, self.span = t0, max(t1 - t0, 1.0)
        with self._still():
            self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
            self._draw(tl)
            if fitted:
                self.fit_all()
            else:
                self.setTransform(keep[0])
                self.horizontalScrollBar().setValue(keep[1])
                self.declutter()
                self.viewport().update()

    def _draw(self, tl):
        """Every lane of ``tl`` drawn by key (_sync); ``items`` and ``crowd`` from what is drawn."""
        self.items = self._no_items()
        self._crowds = {}
        self._grid()
        self._gaps(tl)
        self._scans(tl)
        self._reduced()
        self._env()
        self._heights(tl)
        self._steps(tl)
        self._dose(tl)
        self._events(tl)
        self._notes()
        self._gather()

    def _redraw(self, name):
        """Lane ``name`` alone drawn again (an overlay turned on or off: 'env', 'dose', 'reduced'), the rest kept."""
        {'env': self._env, 'dose': lambda: self._dose(self.timeline), 'reduced': self._reduced}[name]()
        self._gather()
        self.declutter()
        self.viewport().update()

    def _gather(self):
        crowd = [it for name in sorted(self._crowds) for it in self._crowds[name]] + list(self._extra_crowd)
        if crowd != self.crowd:                                 # sorted again only when other items are in it
            self.crowd, self._crowd_x = crowd, None

    # the groups' stacking (the lane separators lowest, the gaps' hatching under the lanes, the dose over the sx line,
    # the "set sh 0" lines over everything; the session lines in a group of their own at 0, under the dose and the
    # notes as they were: a child stacks only among its siblings; the notes at 1 so that a sessions group made
    # later, by a live tick, stays under them), and where each group's origin is
    GROUP_Z = {'grid': -10, 'gaps': -5, 'dose': 2, 'lines': 5, 'sessions': 0, 'notes': 1}

    def _group_y(self, name):
        if name == 'grid':
            return 0.0
        if name in ('gaps', 'lines', 'sessions'):
            return float(AXIS_H)                                # across every lane, from the axis down
        return float(self.lane_top('sx' if name == 'dose' else name)[0])

    def _lane(self, name):
        lane = self.groups.get(name)
        if lane is None:
            lane = self.groups[name] = _Lane(name)
            lane.setZValue(self.GROUP_Z.get(name, 0))
            lane.setPos(0, self._group_y(name))
            self.scene().addItem(lane)
        return lane

    def _sync(self, name, pairs):
        """Lane ``name`` holds the entries of ``pairs`` ((key, make) in drawing order, best a generator): an entry
        already drawn under its key is kept as it is, the others are made (``make(lane)`` returns their items, made
        with the lane's group as parent), and entries no longer wanted are removed. A key holds everything its entry
        is drawn from; the same key again is an entry of its own. Returns the entries' items, in the order of
        ``pairs``.

        #492: the pairs are taken one at a time and a kept entry is only stamped (its key object stays the one it
        was made under), so a live tick leaves nothing behind per unchanged scan and holds no list of them while it
        runs: at 3,000 scans the drawing's objects had pushed the young ones into the old generation and set off a
        full garbage collection (0.035 s) nearly every tick."""
        lane = self._lane(name)
        entries, seen = lane.entries, lane.seen
        stamp = lane.stamp = lane.stamp + 1
        out = []
        for key, make in pairs:
            if seen.get(key) == stamp:                           # the same key twice: two entries
                n = 1
                while seen.get((key, n)) == stamp:
                    n += 1
                key = (key, n)
            seen[key] = stamp
            got = entries.get(key)
            if got is None:
                got = entries[key] = list(make(lane))
                self.made += len(got)
            out.append(got)
        if len(entries) > len(out):                              # entries no longer wanted
            sc = self.scene()
            for key in [k for k, s in seen.items() if s != stamp]:
                del seen[key]
                for item in entries.pop(key):
                    sc.removeItem(item)
        return out

    @staticmethod
    def _v(x):
        """A number in a key: NaN as None (NaN equals nothing, so its entry would be made again every time)."""
        return None if isinstance(x, float) and x != x else x

    @staticmethod
    def _pen(colour, width=1.0, style=Qt.SolidLine):
        p = QPen(QColor(colour), width, style)
        p.setCosmetic(True)                                     # the same width at every zoom
        return p

    def _x(self, t):
        return t - self.t0

    _fonts = {}

    def _label(self, text, x, y, colour='#333333', tip='', size=8, bold=False, crowd=False, parent=None):
        """A label of fixed size at (x, y) of ``parent`` (a lane's group; None: the scene); ``crowd``: one of many
        along a row, shown only where it clears the one before it at the current zoom (#306)."""
        item = QGraphicsSimpleTextItem(text, parent)
        f = self._fonts.get((size, bold))
        if f is None:
            f = self._fonts[(size, bold)] = QFont()
            f.setPointSize(size)
            f.setBold(bold)
        item.setFont(f)
        item.setBrush(QBrush(QColor(colour)))
        item.setPos(x, y)
        item.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        if tip:
            item.setToolTip(tip)
        if parent is None:
            self.scene().addItem(item)
        if crowd:
            item._crowd = True
            if parent is None:
                self._extra_crowd.append(item)
                self.crowd.append(item)
                self._crowd_x = None
        return item

    def _crowd_of(self, name, entries):
        self._crowds[name] = [it for items in entries for it in items if getattr(it, '_crowd', False)]

    def declutter(self):
        """#306: from left to right, an item is shown only if its box (in pixels) clears, by CROWD_GAP, every item
        already shown that it could reach: labels at different heights (the sx values sit at their own height)
        are compared too. The items keep their pixel size, so only the zoom changes their spacing: called after
        every zoom and resize, and after a scroll. #477: only the items in view (and those just left of it that
        could reach into it) are looked at; the others are not drawn, and are looked at when they come into view."""
        m = self.transform().m11()
        if self._crowd_x is None:                      # their boxes (scene x, y, px wide, high), by x
            placed = []
            for item in self.crowd:
                try:
                    p, r = item.scenePos(), item.boundingRect()
                except RuntimeError:                   # the scene was cleared
                    continue
                placed.append((p.x(), p.y(), r.width(), r.height(), item))
            placed.sort(key=lambda b: b[0])
            self._crowd_x = ([b[0] for b in placed], placed, max([b[2] for b in placed] or [0.0]))
            self._shown = None
        xs, placed, widest = self._crowd_x
        if self._shown is None or self._shown[0] != m:    # the answer of a walk from the first label, at this scale
            self._shown = (m, self._walk(placed, m))
        answer = self._shown[1]
        vw = self.viewport().width()
        left, right = self.mapToScene(0, 0).x(), self.mapToScene(vw, 0).x()
        a = bisect.bisect_left(xs, left - (widest + CROWD_GAP) / m)
        b = bisect.bisect_right(xs, right)
        for k in range(a, b):                          # only these are set: a scroll never changes the answer
            placed[k][4].setVisible(answer[k])

    @staticmethod
    def _walk(placed, m):
        """Which of the crowd (``placed``, by x) are shown at scale ``m``, walking from the first: plain numbers, a
        few thousand of them (#477: the answer must not depend on where the view starts, or the labels would
        change as the user scrolls)."""
        out, shown, g = [], [], CROWD_GAP              # shown: (left, top, right, bottom) of those in reach
        for x, y, w, h, _item in placed:
            x *= m
            shown = [b for b in shown if b[2] + g > x]   # the ones ending before x can no longer overlap
            free = all(not (y < b[3] and b[1] < y + h) for b in shown)
            out.append(free)
            if free:
                shown.append((x, y, x + w, y + h))
        return out

    def _scrolled(self, _value):
        """A scroll by the user (a drag, the scroll bar): what came into view is decluttered (#477)."""
        if not self._quiet and self.timeline is not None:
            self.declutter()

    @contextlib.contextmanager
    def _still(self):
        """No declutter on each scroll inside (a zoom, a fit, a redraw): the caller declutters once at its end."""
        self._quiet += 1
        try:
            yield
        finally:
            self._quiet -= 1

    def mark_at(self, pos):
        """The event marker (_Marks) nearest the viewport point ``pos`` within its radius and MARK_SLOP px: (its row,
        its event), or None."""
        sc = self.mapToScene(pos)
        m = self.transform().m11()
        best = None
        for row in self._marks():
            if abs(sc.y() - row.scenePos().y() - row.y) > row.r + MARK_SLOP or not len(row.xs):
                continue
            k = int(np.searchsorted(row.xs, sc.x()))
            for j in (k - 1, k):
                if 0 <= j < len(row.xs):
                    d = abs(row.xs[j] - sc.x()) * m
                    if d <= row.r + MARK_SLOP and (best is None or d < best[0]):
                        best = (d, row, row.events[j])
        return None if best is None else best[1:]

    def _marks(self):
        lane = self.groups.get('events')
        return [] if lane is None else [items[0] for key, items in lane.entries.items() if key[0] == 'marks']

    def mark_tips(self):
        """Every event marker's tooltip, row by row, in time order."""
        return [row.tip_of(e) for row in self._marks() for e in row.events]

    def _grid(self):
        pairs = []
        for key, _label, _lh in self.lanes[1:]:                 # lane separators
            y, _ = self.lane_top(key)
            pairs.append((('separator', y), lambda lane, y=y: [QGraphicsLineItem(-1e9, y, 1e9, y, lane)]))
        for (line,) in self._sync('grid', pairs):
            line.setPen(self._pen('#e0e0e0'))

    def _gaps(self, tl):
        tall = self.total_height() - AXIS_H
        gaps = tl.of_kind('gap')
        pairs = ((('gap', e.t, e.duration, e.text, e.after_scan), lambda lane, e=e: self._make_gap(e, tall, lane))
                 for e in gaps)
        self.items['gaps'] = [items[0] for items in self._sync('gaps', pairs)]
        for e, r in zip(gaps, self.items['gaps']):              # across every lane: as tall as they are now
            if r.rect().height() != tall:
                r.setRect(self._x(e.t), 0, e.duration or 0.0, tall)

    def _make_gap(self, e, tall, lane):
        r = QGraphicsRectItem(self._x(e.t), 0, e.duration or 0.0, tall, lane)
        r.setPen(QPen(Qt.NoPen))
        r.setBrush(QBrush(QColor(0, 0, 0, 18), Qt.BDiagPattern))
        r.setToolTip('%s (after scan %d): the chamber opened, the hutch entered or the session paused; a gap '
                     'alone does not mean a new sample' % (e.text, e.after_scan))
        return [r]

    def _scans(self, tl):
        _y, h = self.lane_top('scans')
        pairs = ((('scan', s.scan, s.command, s.t0, s.t1, s.points, s.aborted, s.kind, h),
                  lambda lane, s=s: self._make_scan(s, h, lane)) for s in tl.spans)
        self.items['scans'] = {s.scan: items[0] for s, items in zip(tl.spans, self._sync('scans', pairs))}

    def _make_scan(self, s, h, lane):
        c = QColor(KIND_COLOURS.get(s.kind, KIND_COLOURS['other']))
        if s.aborted:
            c.setAlpha(90)
        r = QGraphicsRectItem(self._x(s.t0), 6, max(s.t1 - s.t0, 1.0), h - 12, lane)
        r.setBrush(QBrush(c))
        r.setPen(self._pen(c.darker(130).name()))
        r.setToolTip('S# %d  %s\n%d points, %s%s, %s to %s (local clock). Click: select the scan.'
                     % (s.scan, s.command, s.points, s.kind, ', aborted' if s.aborted else '', self.when(s.t0),
                        self.clock(s.t1, True) if self.day(s.t1) == self.day(s.t0) else self.when(s.t1)))
        r.setData(0, ('scan', s.scan))
        r.setCursor(Qt.PointingHandCursor)
        return [r]

    def _heights(self, tl):
        tw, th = self.thumb
        v = self._v

        def pairs():
            for hs in tl.heights:
                f = hs.fit
                params = None if f.params is None else tuple(float(p) for p in f.params)
                # the key stands for hs.x and hs.y by len(hs.x): a reading's arrays never change after they are read
                # (a new reading gives new objects)
                key = ('height', hs.scan, hs.t, f.ok, f.message, v(f.fwhm), v(f.fwhm_err), v(f.p), v(f.p_err),
                       v(f.chi2_dof), v(f.gaussian_chi2_dof), params, v(hs.sx), 0 if hs.x is None else len(hs.x))
                yield key, lambda lane, hs=hs: self._make_height(hs, lane)
        got = self._sync('height', pairs())
        for hs, (tick, item, label) in zip(tl.heights, got):     # at the lane's height: resized where they are
            if item.size != (tw, th):
                x = self._x(hs.t)
                item.set_size((tw, th))
                tick.setLine(x, 4, x, 4 + th)
                label.setPos(x, 4 + th + 2)
            self.items['heights'][hs.scan] = item
        self._crowd_of('height', got)

    def _make_height(self, hs, lane):
        tw, th = self.thumb
        f = hs.fit
        x = self._x(hs.t)
        if f.ok:
            tip = ('S# %d, sample-height scan (sx %s mm): %s. Grey: Pilatus/Monc; purple: the super-Gaussian. '
                   'A usable scan is wide (about 65 µm or more) and flatter than a Gaussian, p > 2 (owner, F78); '
                   'no verdict is drawn: the thresholds are the owner\'s to give. Click: open the scan with its fit.'
                   % (hs.scan, hs.sx, f.summary('µm', 1000.0)))
            text = '%.0f µm · p %.1f' % (f.fwhm * 1000.0, f.p)
        else:
            tip = 'S# %d, sample-height scan: %s. Click: open the scan.' % (hs.scan, f.message)
            text = 'no beam'
        data = ('scan', hs.scan)
        tick = QGraphicsLineItem(x, 4, x, 4 + th, lane)
        tick.setPen(self._pen('#c5b0e0' if f.ok else '#d0d0d0', 1.0))
        tick.setToolTip(tip)                       # #306: every scan marked, whether or not its thumbnail fits
        tick.setData(0, data)
        tick.setZValue(-1)
        item = HeightThumb(hs.x, hs.y, f.model if f.ok else None, f.ok, (tw, th))
        item.setParentItem(lane)
        item.setPos(x, 4)
        item.setToolTip(tip)
        item.setData(0, data)
        item.setCursor(Qt.PointingHandCursor)
        item._crowd = True
        label = self._label(text, x, 4 + th + 2, colour='#333333' if f.ok else '#8c8c8c', tip=tip, size=7,
                            crowd=True, parent=lane)
        return [tick, item, label]

    def _steps(self, tl, motor='Sample_X'):
        _y, h = self.lane_top('sx')
        track = tl.positions.get(motor, [])
        self._sx_y = None
        if not track:
            self._sync('sx', [(('no sx', h), lambda lane: [self._label('no sx in this file', 4, 14, colour='#8c8c8c',
                                                                         parent=lane)])])
            self._crowds['sx'] = []
            return
        lo, hi = min(v for _n, _t, v in track), max(v for _n, _t, v in track)
        scale = (h - 18) / (hi - lo) if hi > lo else 0.0

        def ypos(v):                                            # in the lane (its group's origin is its top)
            return h - 8 - (v - lo) * scale if scale else h / 2.0
        self._sx_y = ypos
        end = max(s.t1 for s in tl.spans)
        tip = ('sx (Sample_X) at the start of each scan, from its #P line, %g to %g mm: a move between '
               'scans is dated only to the interval between them (research §3)' % (lo, hi))
        pairs = itertools.chain(
            ((('piece', piece, tip), lambda lane, piece=piece: [self._make_sx_piece(piece, tip, lane)])
             for piece in self._sx_pieces(track, end, ypos)),           # a live tick remakes the last piece only
            [(('first', track[0]), lambda lane: [self._label(
                self.mm(track[0][2]), self._x(track[0][1]), ypos(track[0][2]) - 14, colour='#666666', crowd=True,
                parent=lane)])],
            ((('step', st.scan, st.old, st.new, st.t_before, st.t_after),
              lambda lane, st=st: [self._make_step(st, ypos, lane)]) for st in tl.steps))
        got = self._sync('sx', pairs)
        n = len(got) - 1 - len(tl.steps)                         # the pieces
        self.items['sx_path'] = [items[0] for items in got[:n]]
        self.items['steps'] = [items[0] for items in got[n + 1:]]
        for value, (label,) in zip([track[0][2]] + [st.new for st in tl.steps], got[n:]):   # at the lane's scale
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
                self._crowd_x = None                             # the declutter's boxes: made again
        self._crowd_of('sx', got[n:])

    def _sx_pieces(self, track, end, ypos):
        """The sx line's corners as steps, in pieces of SX_PIECE + 1 points, each starting where the last ended (#477:
        one path of 4,200 points took 70 ms to paint at Fit all, the same in pieces of 50 took 8 ms). A generator,
        one piece at a time (#492: the whole line's corners at once were 6,000 tuples on every live tick)."""
        x = self._x

        def corners():
            yield x(track[0][1]), ypos(track[0][2])
            for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
                yield x(tb), ypos(va)
                yield x(tb), ypos(vb)
            yield x(end), ypos(track[-1][2])
        piece = []
        for xy in corners():
            piece.append(xy)
            if len(piece) == SX_PIECE + 1:
                yield tuple(piece)
                piece = [xy]                                     # the next piece starts where this one ended
        if len(piece) > 1:
            yield tuple(piece)

    def _make_sx_piece(self, piece, tip, lane):
        path = QPainterPath()
        path.moveTo(*piece[0])
        for xy in piece[1:]:
            path.lineTo(*xy)
        item = _SmoothPath(path, lane)
        pen = self._pen('#444444', 1.5)
        pen.setCapStyle(Qt.FlatCap)                             # the pieces abut without a doubled corner
        item.setPen(pen)
        item.setToolTip(tip)
        return item

    def _make_step(self, st, ypos, lane):
        tip = ('sx %g → %g mm before S# %d, between %s and %s (local clock); a large sx move calls for a new '
               'sample-height scan (owner, F78)' % (st.old, st.new, st.scan, self.clock(st.t_before, True),
                                                   self.clock(st.t_after, True)))
        return self._label(self.mm(st.new), self._x(st.t_after), ypos(st.new) - 14, tip=tip, crowd=True, parent=lane)

    @staticmethod
    def mm(v):
        """An sx label: millimetres to 10 µm (24.0001 → 24.00; the tooltip keeps every digit)."""
        return '%.2f' % float(v)

    def set_reduced(self, items):
        """The reduced lane's items (lss_core.timeline.reduced_items), redrawn (that lane alone, #477)."""
        self.reduced = list(items or [])
        if self.timeline is not None and self._frame is not None:
            self._redraw('reduced')
        for m in self.mirrors:
            m.set_reduced(items)

    def _reduced(self):
        """Each saved result as a thumbnail at its scans' start, a bar under it
        to their end; placeholders for series not reduced (research §4)."""
        _y, h = self.lane_top('reduced')
        self.items['reduced'] = []
        if not self.reduced:
            self._sync('reduced', [(('nothing saved', h), lambda lane: [self._label('nothing saved yet', 4, 14,
                                                                                     colour='#8c8c8c', parent=lane)])])
            self._crowds['reduced'] = []
            return
        # the key stands for it.data by the version: a reading's arrays never change after they are read (a new
        # reading gives new objects)
        pairs = ((('result', it.rid, it.kind, it.label, it.version, tuple(it.scans), it.t0, it.t1, it.stale, it.origin,
                   it.note, it.saved, it.series, it.placeholder),
                  lambda lane, it=it: self._make_result(it, h, lane)) for it in self.reduced)
        got = self._sync('reduced', pairs)
        for bar, thumb in got:                                  # at the lane's height: resized where they are
            thumb.set_size(self.rthumb)
            if bar.rect().y() != h - 6:
                r = bar.rect()
                bar.setRect(r.x(), h - 6, r.width(), 3)
        self.items['reduced'] = [items[1] for items in got]
        self._crowd_of('reduced', got)

    def _make_result(self, it, h, lane):
        scans = ', '.join(str(n) for n in it.scans)
        if it.placeholder:
            tip = ('%s series %s (S# %s): %s. Click: select its first scan.'
                   % (it.kind, it.series, scans, it.placeholder))
            data = ('scan', it.scans[0])
        else:
            tip = ('%s %s v%d (%s), S# %s, saved %s%s%s%s. Click: open it%s.'
                   % (it.rid, it.kind, it.version, it.label or '-', scans, it.saved,
                      ', automatically' if it.origin == 'auto' else '',
                      '; out of date: its scans have grown since' if it.stale else '',
                      '\nNote: ' + it.note if it.note else '',
                      ' on the Compare tab' if it.kind == 'reflectivity' else ' (its scans are selected)'))
            data = ('result', it.rid)
        bar = QGraphicsRectItem(self._x(it.t0), h - 6, max(self._x(it.t1) - self._x(it.t0), 1e-9), 3, lane)
        bar.setBrush(QBrush(QColor('#bdbdbd')))
        bar.setPen(self._pen('#bdbdbd'))                        # a 1 px outline: never narrower than a pixel
        bar.setToolTip(tip)
        thumb = ResultThumb(it, self.rthumb)
        thumb.setParentItem(lane)
        thumb.setPos(self._x(it.t0), 4)
        thumb.setToolTip(tip)
        thumb.setData(0, data)
        thumb.setCursor(Qt.PointingHandCursor)
        thumb._crowd = True
        return [bar, thumb]

    def set_env(self, track):
        """The environment lane's column (lss_core.timeline.column_track), or None: that lane alone redrawn (#477)."""
        self.env = track
        if self.timeline is not None and self._frame is not None:
            self._redraw('env')
        for m in self.mirrors:
            m.set_env(track)

    def _env(self):
        """The chosen column as a strip chart, one line per scan (no line drawn
        across the time between scans), scaled to the lane."""
        _y, h = self.lane_top('env')
        tr = self.env
        self.items['env'] = []
        if tr is None:
            self._sync('env', [(('none', h), lambda lane: [self._label(
                'choose a column above (F75: tensiometer, barrier, O₂ when the macros write them)', 4, 18,
                colour='#8c8c8c', parent=lane)])])
            return
        good = np.isfinite(tr.y) & np.isfinite(tr.t)
        if not good.any():
            self._sync('env', [(('empty', tr.name, h), lambda lane: [self._label(
                '%s: no values with a time' % tr.name, 4, 18, colour='#8c8c8c', parent=lane)])])
            return
        lo, hi = float(np.min(tr.y[good])), float(np.max(tr.y[good]))
        scale = (h - 14) / (hi - lo) if hi > lo else 0.0
        unit = ' %s' % tr.unit if tr.unit else ''
        tip = ('%s%s, %.4g to %.4g, at the middle of each point\'s count, from the SPEC columns (%d points); '
               'one line per scan' % (tr.name, unit, lo, hi, int(good.sum()))) + (
               '\n' + '; '.join(tr.notes) if tr.notes else '')
        ts, vs, ns = tr.t[good], tr.y[good], tr.scans[good]
        order = np.argsort(ns, kind='stable')                   # each scan's points together, in their order
        ts, vs, ns = ts[order], vs[order], ns[order]
        cut = np.flatnonzero(np.diff(ns)) + 1
        geometry = (tr.name, unit, lo, hi, h)
        pairs = []
        runs = list(zip(np.split(ts, cut), np.split(vs, cut), np.split(ns, cut)))
        for t, v, n in runs:
            # the key stands for the values by their count and sum: a reading's arrays never change after they
            # are read (a new reading gives new objects)
            key = ('scan', int(n[0]), len(t), float(t[0]), float(t[-1]), float(np.sum(v)), geometry)
            pairs.append((key, lambda lane, t=t, v=v: [self._make_env(t, v, lo, scale, h, lane)]))
        pairs.append((('label', geometry, tip), lambda lane: [self._label(       # last: drawn over the paths
            '%s%s  %.4g – %.4g' % (tr.name, unit, lo, hi), 4, 1, colour='#00838f', tip=tip, size=7, parent=lane)]))
        got = self._sync('env', pairs)
        for (t, v, n), (item,) in zip(runs, got[:-1]):           # the tooltip says how many points: kept up to date
            text = 'S# %d · %s' % (int(n[0]), tip)
            if item.toolTip() != text:
                item.setToolTip(text)
            self.items['env'].append(item)

    def _make_env(self, ts, vs, lo, scale, h, lane):
        path = QPainterPath()
        for k, (t, v) in enumerate(zip(ts.tolist(), vs.tolist())):
            py = h - 7 - (v - lo) * scale if scale else h / 2.0
            (path.moveTo if k == 0 else path.lineTo)(self._x(t), py)
        item = _SmoothPath(path, lane)
        item.setPen(self._pen('#00838f', 1.4))
        return item

    def set_dose(self, track):
        """Colour the sx line by the dose each spot has received (F107), or
        not (None): that overlay alone redrawn (#477)."""
        self.dose = track
        if self.timeline is not None and self._frame is not None:
            self._redraw('dose')
        for m in self.mirrors:
            m.set_dose(track)

    def _dose(self, tl):
        """Each scan's span over the sx line, coloured by its spot's dose so far
        as a fraction of the burn test's dose to a 5 % change
        (lss_core.timeline.dose_colour: teal 0, yellow 50 %, red 100 %, dark red
        200 % and above; grey without a scale)."""
        tr = self.dose
        rows = tr.rows if tr is not None and self._sx_y is not None else []
        v = self._v

        def pairs():
            for r in rows:
                sc = tr.scales.get(r.burn) if r.burn is not None else None
                scale = None if sc is None else (sc.dose, sc.quantity, sc.lower_bound, sc.note)
                key = ('dose', r.scan, r.t0, r.t1, r.sx, r.spot, r.dose, r.cumulative, v(r.fraction), r.burn, r.own,
                       scale, tr.unit)
                yield key, lambda lane, r=r: [self._make_dose(r, tr, lane)]
        self.items['dose'] = [items[0] for items in self._sync('dose', pairs())]
        for r, line in zip(rows, self.items['dose']):          # on the sx line, at its scale
            y = self._sx_y(r.sx)
            if line.line().y1() != y:
                line.setLine(self._x(r.t0), y, self._x(r.t1), y)

    def _make_dose(self, r, tr, lane):
        from lss_core import timeline as timelinemod
        y = self._sx_y(r.sx)
        line = QGraphicsLineItem(self._x(r.t0), y, self._x(r.t1), y, lane)
        line.setPen(self._pen(QColor(*timelinemod.dose_colour(r.fraction)), 5.0))
        sc = tr.scales.get(r.burn) if r.burn is not None else None
        line.setToolTip('S# %d at sx %g mm (spot %d): %.3g %s during the scan, %.3g at this spot so far%s'
                        % (r.scan, r.sx, r.spot + 1, r.dose, tr.unit, r.cumulative,
                           ('\n= %s%.0f %% of %s%s' % ('≤ ' if sc.lower_bound else '', 100 * r.fraction,
                                                      sc.describe(tr.unit),
                                                      '' if r.own else ' (the nearest burn in time: this sample '
                                                                       'has none of its own)'))
                           if sc is not None and r.fraction is not None else '\nno burn test to scale it by'))
        line.setData(0, r.scan)
        return line

    def _events(self, tl):
        tall = self.total_height() - AXIS_H
        v = self._v
        shown = []
        rows = {'reset': ([], []), 'macro': ([], [])}

        def pairs():                                             # taken one at a time by _sync (#492)
            for e in tl.events:
                if e.kind in rows and e.t == e.t:                # a dot in its row (#477), none for a NaN time
                    rows[e.kind][0].append(self._x(e.t))
                    rows[e.kind][1].append(e)
                if e.kind in ('gap', 'macro'):
                    continue
                answer = self.answer_of(e) if e.kind == 'set-zero' else ''
                key = ('event', e.kind, v(e.t), e.after_scan, e.text, e.motor, v(e.old), v(e.new), answer)
                yield key, lambda lane, e=e, answer=answer: self._make_event(e, answer, tall, lane)
                shown.append(e)
        marks = [(('marks', kind), lambda lane, y=y, r=r, kind=kind: [_Marks(y, r, EVENT_COLOURS[kind], lane)])
                 for kind, y, r in (('reset', 26, 3.5), ('macro', 40, 2.0))]
        got = self._sync('events', itertools.chain(marks, pairs()))
        for kind, (row,) in zip(('reset', 'macro'), got[:2]):
            row.set_marks(rows[kind][0], rows[kind][1], self._mark_tip)
        got = got[2:]
        for e, items in zip(shown, got):
            if e.kind in ('set-zero', 'session') and items[0].line().y2() != tall:    # across every lane
                x = self._x(e.t)
                items[0].setLine(x, 0, x, tall)
            if e.kind != 'reset':                                # a re-reference's marker is in its row
                self.items['events'].append(items[0])
            if e.kind == 'set-zero':
                self.items['set_zero'].append((e, items[0], items[1]))
        self._crowd_of('events', got)

    def _mark_tip(self, e):
        local = self.clock(e.t, True)
        if e.kind == 'reset':
            return ('%s at %s (after scan %d): re-referenced by %+.1f µm' %
                    (e.text, local, e.after_scan, 1000.0 * (e.shift or 0.0)))
        return '%s at %s (%s)' % (e.text, local, 'file header' if e.after_scan == 0 else 'after scan %d' % e.after_scan)

    def _make_event(self, e, answer, tall, lane):
        """The items of event ``e``: the first is its line, marker or "×"; a set-zero's and a re-reference's label
        next. The lines across every lane belong to the 'lines' and 'sessions' groups (below the axis)."""
        y = 0                                                  # the events lane is the first: its top is the axis
        x = self._x(e.t)
        colour = EVENT_COLOURS.get(e.kind, '#555555')
        local = self.clock(e.t, True)
        if e.kind == 'set-zero':
            if answer == 'same sample':
                colour = '#8c8c8c'
            style = Qt.DashLine if not answer else Qt.SolidLine
            line = QGraphicsLineItem(x, 0, x, tall, self._lane('lines'))
            line.setPen(self._pen(colour, 2.0, style))      # whole pixels: 1.6 was 1 or 2 by x
            tip = ('%s: %s reset from %g to 0 at %s (after scan %d). "set sh 0" is almost always a new sample, '
                   'occasionally the same one after conditions changed (owner, F83). %s Right-click to answer; '
                   'the answer is kept in the workbook as a note.' %
                   (e.text, e.motor, e.old, local, e.after_scan,
                    ('Answered: %s.' % answer) if answer else 'Not answered yet: a guess to confirm.'))
            line.setToolTip(tip)
            line.setData(0, ('set-zero', e.t, e.after_scan))
            lab = self._label(answer or 'new sample?', x + 0, y + 2, colour=colour, tip=tip, bold=True, crowd=True,
                              parent=lane)
            lab.setData(0, ('set-zero', e.t, e.after_scan))
            return [line, lab]
        if e.kind == 'reset':                                    # its marker: a dot in the row (_Marks)
            return [self._label('%+.1f µm' % (1000.0 * (e.shift or 0.0)), x, y + 30, colour=colour,
                                tip=self._mark_tip(e), size=7, crowd=True, parent=lane)]
        if e.kind == 'abort':
            tip = '%s at %s (scan %d)' % (e.text, local, e.after_scan)
            return [self._label('×', x, y + 16, colour=colour, tip=tip, size=10, bold=True, crowd=True, parent=lane)]
        if e.kind == 'session':
            line = QGraphicsLineItem(x, 0, x, tall, self._lane('sessions'))
            line.setPen(self._pen(colour, 1.0, Qt.DotLine))
            line.setToolTip('%s before scan %d' % (e.text, e.after_scan + 1))
            return [line]
        raise ValueError(e.kind)                                 # a macro file loaded: a dot in its row

    def _notes(self):
        _y, h = self.lane_top('notes')
        pairs = ((('note', n.rid, n.version, n.t0, n.t1, n.label, n.text, h), lambda lane, n=n: self._make_note(n, h, lane))
                 for n in self.notes if not n.event)               # an answer: shown on its event
        got = self._sync('notes', pairs)
        self.items['notes'] = [items[-1] for items in got]
        self._crowd_of('notes', got)

    def _make_note(self, n, h, lane):
        x = self._x(n.t0)
        tip = '%s\n%s\n(note %s v%d in the workbook, at %s)' % (n.label, n.text, n.rid, n.version,
                                                                 self.clock(n.t0, True))
        out = []
        if n.t1 is not None and n.t1 > n.t0:
            r = QGraphicsRectItem(QRectF(x, 4, n.t1 - n.t0, h - 8), lane)
            r.setPen(self._pen(QColor(255, 230, 120, 120)))     # a 1 px outline: a short range stays visible
            r.setBrush(QBrush(QColor(255, 230, 120, 120)))
            r.setToolTip(tip)
            out.append(r)
        box = self._label(n.label[:40], x, 8, colour='#5a4500', tip=tip, crowd=True, parent=lane)
        box.setData(0, ('note', n.rid))
        return out + [box]


    def contextMenuEvent(self, ev):
        """Right-click: answer a "new sample?", or add a note at that time."""
        item = self.itemAt(ev.pos())
        data = item.data(0) if item is not None else None
        t = self.t0 + self.mapToScene(ev.pos()).x()
        menu = QMenu(self)
        if isinstance(data, tuple) and data[:1] == ('set-zero',):
            e = next((z for z, _line, _lab in self.items['set_zero'] if (z.t, z.after_scan) == tuple(data[1:])), None)
            if e is not None:                                  # none: its time is NaN (equal to nothing)
                for answer in ('new sample', 'same sample'):
                    act = menu.addAction('A new sample' if answer == 'new sample' else 'The same sample')
                    act.triggered.connect(lambda _=False, a=answer, e=e: self.answerGiven.emit(float(e.t),
                                                                                              int(e.after_scan), a))
                menu.addSeparator()
        act = menu.addAction('Add a note here…')
        act.triggered.connect(lambda _=False, t=t: self.noteWanted.emit(float(t)))
        self.contextMenu = menu
        menu.exec_(ev.globalPos())

    # ---- viewing

    def clock(self, t, seconds=False):
        """The file's local clock at Unix time t."""
        return time.strftime('%H:%M:%S' if seconds else '%H:%M', time.gmtime(t + self.offset))

    def day(self, t, year=False):
        """#322 (a): the date on the file's local clock at Unix time t ('Wed 23 Sep')."""
        return time.strftime('%a %d %b %Y' if year else '%a %d %b', time.gmtime(t + self.offset))

    def when(self, t):
        """The date and the clock at Unix time t ('Wed 23 Sep 2026 10:37:39')."""
        return '%s %s' % (self.day(t, True), self.clock(t, True))

    def describe(self, t):
        """#322 (e): what the readout says at Unix time t: the date and clock, and the scan running then (or the
        scans either side of it)."""
        text = self.when(t)
        order = self._order
        if not order:
            return text
        k = bisect.bisect_right(self._starts, t) - 1
        if k >= 0 and order[k].t1 >= t:
            s = order[k]
            return '%s · S# %d %s' % (text, s.scan, s.kind)
        before = order[k] if k >= 0 else None
        after = order[k + 1] if k + 1 < len(order) else None
        if before is not None and after is not None:
            return '%s · between S# %d and S# %d' % (text, before.scan, after.scan)
        return '%s · %s' % (text, 'before the first scan' if after is not None else 'after the last scan')

    def scans_between(self, t0, t1):
        """The scans running at any time from t0 to t1 (Unix s), in time order."""
        return [s.scan for s in self._order if s.t1 >= t0 and s.t0 <= t1]

    def fit_all(self):
        with self._still():
            w = max(self.viewport().width(), 100)
            self.setTransform(QTransform.fromScale(w / (1.04 * self.span), 1.0))
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().minimum())
            self.centerOn(self.span / 2.0, self.total_height() / 2.0)
        self.declutter()
        self.viewport().update()

    def zoom(self, factor):
        m = self.transform().m11()
        factor = max(min(factor, 2000.0 / m), 1e-4 / m)             # 1 px per 2 ms down to 1 px per 3 h
        with self._still():
            self.scale(factor, 1.0)
        self.declutter()
        self.viewport().update()

    def wheelEvent(self, ev):
        steps = ev.angleDelta().y() / 120.0
        if steps:
            self.zoom(1.25 ** steps)
        ev.accept()

    def mouseDoubleClickEvent(self, ev):
        self.fit_all()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            if self.timeline is not None and self.timeline.spans and ev.pos().y() < AXIS_H:
                self._drag = self.mapToScene(ev.pos()).x()           # #322 (d): a range along the axis
                self._band = self.scene().addRect(QRectF(self._drag, AXIS_H, 0, self.total_height() - AXIS_H),
                                                  self._pen('#257de0'), QBrush(QColor(37, 125, 224, 45)))
                self._band.setZValue(20)
                ev.accept()
                return
            item = self.itemAt(ev.pos())
            data = item.data(0) if item is not None else None
            if isinstance(data, tuple) and data[:1] == ('scan',):
                self.scanClicked.emit(int(data[1]))
                ev.accept()
                return
            if isinstance(data, tuple) and data[:1] == ('result',):
                self.resultClicked.emit(str(data[1]))
                ev.accept()
                return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self.timeline is not None and self.timeline.spans:
            self.hovered.emit(self.describe(self.t0 + self.mapToScene(ev.pos()).x()))
        if self._drag is not None:
            x = self.mapToScene(ev.pos()).x()
            a, b = sorted((self._drag, x))
            if self._band is not None:
                self._band.setRect(QRectF(a, AXIS_H, b - a, self.total_height() - AXIS_H))
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._drag is not None and ev.button() == Qt.LeftButton:
            x = self.mapToScene(ev.pos()).x()
            a, b = sorted((self._drag, x))
            self._drag = None
            if self._band is not None:
                self.scene().removeItem(self._band)
                self._band = None
            if (b - a) * self.transform().m11() >= 3:                  # a drag, not a click
                self.rangeSelected.emit(self.t0 + a, self.t0 + b)
            ev.accept()
            return
        super().mouseReleaseEvent(ev)

    def leaveEvent(self, ev):
        self.hovered.emit('')
        super().leaveEvent(ev)

    def viewportEvent(self, ev):
        if ev.type() == QEvent.ToolTip and ev.pos().y() < AXIS_H and self.timeline is not None:
            QToolTip.showText(ev.globalPos(), AXIS_TIP, self.viewport())
            return True
        if ev.type() == QEvent.ToolTip and self.timeline is not None:
            hit = self.mark_at(ev.pos())                       # an event marker's (#477: drawn in rows of dots)
            if hit is not None:
                QToolTip.showText(ev.globalPos(), hit[0].tip_of(hit[1]), self.viewport())
                return True
        return super().viewportEvent(ev)

    def resizeEvent(self, ev):
        refit = self.timeline is not None and self.is_fitted()
        super().resizeEvent(ev)
        changed = self.fit_lanes(declutter=not refit)           # a fit follows: it declutters (#477)
        if refit:
            self.fit_all()
        elif not changed and self.timeline is not None:         # a wider view: its new strip decluttered
            self.declutter()

    def visible_span(self):
        m = self.transform().m11()
        return self.viewport().width() / m if m else 0.0

    def axis_ticks(self):
        """#322 (a): the time axis at the current view: ([(x px, text, a date?)], the date at its left edge). A
        tick at midnight on the file's local clock says the date (so does every tick a day or more apart)."""
        vw = self.viewport().width()
        left, right = self.mapToScene(0, 0).x(), self.mapToScene(vw, 0).x()
        step = tick_step(max(right - left, 1.0))
        local0 = self.t0 + left + self.offset
        t = (int(local0 // step) + 1) * step - self.offset
        out = []
        while t < self.t0 + right:
            x = self.mapFromScene(t - self.t0, 0).x()
            midnight = int(round(t + self.offset)) % 86400 == 0
            if step >= 86400 or midnight:
                out.append((x, self.day(t), True))
            else:
                out.append((x, self.clock(t, step < 60), False))
            t += step
        return out, self.day(self.t0 + left)

    def drawForeground(self, painter, rect):
        """The time axis, on the local clock, at the top of the viewport: the date at the left, a tick at
        midnight labelled with its date and a faint line down through the lanes (#322 a)."""
        if self.timeline is None or self.timeline.range()[0] is None:
            return
        painter.save()
        painter.resetTransform()
        vw, vh = self.viewport().width(), self.viewport().height()
        painter.fillRect(0, 0, vw, AXIS_H - 4, QColor(250, 250, 250))
        ticks, first_day = self.axis_ticks()
        f = painter.font()
        f.setPointSize(8)
        bold = QFont(f)
        bold.setBold(True)
        painter.setFont(bold)
        box = QFontMetrics(bold).width(first_day) + 10
        painter.fillRect(0, 0, box, AXIS_H - 4, QColor(236, 240, 250))
        painter.setPen(QColor('#3949ab'))
        painter.drawText(4, AXIS_H - 9, first_day)
        for x, text, is_day in ticks:
            if is_day:
                painter.setPen(QPen(QColor('#c8cbe0'), 1, Qt.DotLine))
                painter.drawLine(x, AXIS_H - 4, x, vh)
            painter.setPen(QColor('#3949ab' if is_day else '#555555'))
            painter.setFont(bold if is_day else f)
            painter.drawLine(x, AXIS_H - 8, x, AXIS_H - 4)
            if x + 2 > box:                                     # the label would run under the date at the left
                painter.drawText(x + 2, AXIS_H - 9, text)
        painter.restore()


class TimelineTab(QWidget):
    """The tab: a toolbar line (Fit all, what is shown, the cursor's time), the legend, the lane labels and the
    view."""

    shown = pyqtSignal()        # 2026-12-23: on show (a follower's: the main window reads the timeline then)

    # a follower's view signals that are its leader's (the main window acts on the leader's)
    VIEW_SIGNALS = ('scanClicked', 'resultClicked', 'answerGiven', 'noteWanted', 'rangeSelected')

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('timelineTab')
        self.name = ''
        self.followers = []             # 2026-12-23: tabs drawn as this one (add_follower)
        self.leader = None
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        self.fitButton = QPushButton('Fit all', self)
        self.fitButton.setObjectName('timelineFitPushButton')
        addendumtip.tip(self.fitButton, 'Show the whole file.', 'timeline.fit-all')
        self.infoLabel = QLabel('', self)
        self.infoLabel.setObjectName('timelineInfoLabel')
        self.cursorLabel = QLabel('', self)
        self.cursorLabel.setObjectName('timelineCursorLabel')
        self.cursorLabel.setMinimumWidth(330)
        self.cursorLabel.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.cursorLabel.setStyleSheet('color: #3949ab;')
        self.cursorLabel.setToolTip('The date and the clock time under the cursor (the file\'s local clock), and '
                                    'the scan running then, or the scans either side')
        self.doseCheckBox = QCheckBox('Dose', self)
        self.doseCheckBox.setObjectName('timelineDoseCheckBox')
        addendumtip.tip(self.doseCheckBox, 'Colour the sx line by the dose each spot has received.', 'timeline.dose')
        self.envComboBox = QComboBox(self)
        self.envComboBox.setObjectName('timelineEnvComboBox')
        addendumtip.tip(self.envComboBox, 'The column drawn on the Environment lane.', 'timeline.environment')
        top.addWidget(self.fitButton)
        top.addWidget(self.doseCheckBox)
        top.addWidget(self.envComboBox)
        top.addWidget(self.infoLabel, 1)
        top.addWidget(self.cursorLabel)
        v.addLayout(top)
        self.legend = QWidget(self)                                  # #322 (c)
        self.legend.setObjectName('timelineLegend')
        self.legend.setToolTip('The colours of the scan bars: each kind\'s tooltip says what makes a scan that kind')
        self.legendRow = QHBoxLayout(self.legend)
        self.legendRow.setContentsMargins(0, 0, 0, 0)
        self.legendRow.setSpacing(12)
        self.legendLabels = {}
        v.addWidget(self.legend)
        body = QHBoxLayout()
        # #477: the lanes' labels placed by hand beside their lanes (_lanes): in a layout, their fixed heights made
        # the window's least height the grown lanes' (#322), so that it could not be made shorter again
        self.labelColumn = QWidget(self)                            # no name: not a control (docs/gui inventory)
        self.laneLabels = {}
        for key, text, h in LANES:
            lab = QLabel(text, self.labelColumn)
            lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lab.setStyleSheet('color: #444; padding-right: 4px;')
            self.laneLabels[key] = lab
        self.labelColumn.setFixedWidth(max(lab.sizeHint().width() for lab in self.laneLabels.values()))
        body.addWidget(self.labelColumn)
        self.view = TimelineView(self)
        body.addWidget(self.view, 1)
        v.addLayout(body, 1)
        self.fitButton.clicked.connect(self.view.fit_all)
        self.view.lanesChanged.connect(self._lanes)
        self.view.hovered.connect(self.cursorLabel.setText)
        self._lanes()

    def _lanes(self):
        """Each lane's label beside its lane, as high as it (#322 b), placed by hand (#477)."""
        y = AXIS_H
        for key, _text, h in self.view.lanes:
            self.laneLabels[key].setGeometry(0, y, self.labelColumn.width(), h)
            y += h

    def set_legend(self, tl):
        """The kinds of scan in ``tl``, each with its colour and how many; 'paler' for aborted scans when there are
        any."""
        while self.legendRow.count():
            w = self.legendRow.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.legendLabels = {}
        counts = {}
        if tl is None:
            return
        for s in tl.spans:
            k = s.kind if s.kind in KIND_TIPS else 'other'
            counts[k] = counts.get(k, 0) + 1
        for k in KIND_TIPS:
            if k not in counts:
                continue
            word, tip = KIND_TIPS[k]
            lab = QLabel('<span style="color:%s; font-size: 14px;">■</span> %s' % (KIND_COLOURS[k], word), self.legend)
            lab.setToolTip('%s. %d scan%s here' % (tip, counts[k], 's' if counts[k] != 1 else ''))
            self.legendRow.addWidget(lab)
            self.legendLabels[k] = lab
        extra = []
        if any(s.aborted for s in tl.spans):
            extra.append(('aborted', 'paler: aborted', 'A scan aborted before its last point is drawn paler'))
        for key, text, tip in extra:
            lab = QLabel(text, self.legend)
            lab.setStyleSheet('color: #666;')
            lab.setToolTip(tip)
            self.legendRow.addWidget(lab)
            self.legendLabels[key] = lab
        self.legendRow.addStretch(1)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.shown.emit()

    # ---- followers (the owner, 2026-12-23: the Timeline on the Experiment layout's Session page, live)

    def add_follower(self, other):
        """Show this tab's timeline on ``other`` (another TimelineTab) too, live: what this one draws, ``other``
        draws; its clicks, answers, notes and drags are this one's (the main window acts on them), and so are its
        Dose and Environment choices. Its zoom, scroll and cursor are its own."""
        self.followers.append(other)
        other.leader = self
        for name in self.VIEW_SIGNALS:
            getattr(other.view, name).connect(getattr(self.view, name))
        self.view.mirrors.append(other.view)
        other.doseCheckBox.toggled.connect(self.doseCheckBox.setChecked)
        other.envComboBox.activated.connect(self.envComboBox.setCurrentIndex)
        self.doseCheckBox.toggled.connect(lambda _on, o=other: self._follow_controls(o))
        self.envComboBox.currentIndexChanged.connect(lambda _i, o=other: self._follow_controls(o))
        other.destroyed.connect(lambda _x=None, o=other: self._drop_follower(o))
        self._follow(other)

    def _drop_follower(self, other):
        if other in self.followers:
            self.followers.remove(other)
        if other.view in self.view.mirrors:
            self.view.mirrors.remove(other.view)

    def _follow(self, f):
        """``f`` drawn as this tab is now: the timeline, its overlays and the controls."""
        if f not in self.followers:
            return
        v, fv = self.view, f.view
        fv.reduced, fv.env, fv.dose = v.reduced, v.env, v.dose
        if v.timeline is not None:
            f.show_timeline(v.timeline, self.name, v.notes)
        else:
            f.show_message(self.infoLabel.text())
        self._follow_controls(f)

    def _follow_controls(self, f):
        """``f``'s Dose and Environment as this tab's. The Environment list is made again only when its columns
        are others (#477: a live tick changes only its tooltips, and must not close the list while it is open)."""
        if f not in self.followers:
            return
        box, fbox = self.envComboBox, f.envComboBox
        fbox.blockSignals(True)
        items = [(box.itemText(i), box.itemData(i)) for i in range(box.count())]
        if items != [(fbox.itemText(i), fbox.itemData(i)) for i in range(fbox.count())]:
            fbox.clear()
            for text, data in items:
                fbox.addItem(text, data)
        for i in range(box.count()):
            fbox.setItemData(i, box.itemData(i, Qt.ToolTipRole), Qt.ToolTipRole)
        fbox.setCurrentIndex(box.currentIndex())
        fbox.blockSignals(False)
        f.doseCheckBox.blockSignals(True)
        f.doseCheckBox.setChecked(self.doseCheckBox.isChecked())
        f.doseCheckBox.blockSignals(False)
        f.doseCheckBox.setToolTip(self.doseCheckBox.toolTip())

    def show_timeline(self, tl, name='', notes=()):
        self.name = name
        self._show_timeline(tl, name, notes)
        for f in list(self.followers):
            self._follow(f)

    def _show_timeline(self, tl, name, notes):
        self.view.set_timeline(tl, notes)
        self.set_legend(tl)
        t0, t1 = tl.range()
        if t0 is None:
            self.infoLabel.setText('No scan of this file has a time.')
            self.infoLabel.setToolTip('\n'.join(tl.notes))
            return
        n_new = len(tl.of_kind('set-zero'))
        v = self.view
        span = ('%s to %s' % (v.clock(t0), v.clock(t1)) if v.day(t0) == v.day(t1) else
                '%s %s to %s %s' % (v.day(t0), v.clock(t0), v.day(t1), v.clock(t1)))
        text = '%s: %d scans, %s%s' % (name, len(tl.spans), span, ', %d "set sh 0" (new sample?)' % n_new if n_new else '')
        self.infoLabel.setText(text)
        self.infoLabel.setToolTip('Read from the SPEC file (lss_core.timeline): scan spans from #D and Epoch '
                                  '(or Tstart/Tend), events from the dated #C lines, sx from #P, sample-height '
                                  'scans with their super-Gaussian fits (F78). Times on the file\'s local clock.'
                                  + ('\nNotes: ' + '; '.join(tl.notes) if tl.notes else ''))

    def show_message(self, text):
        self.view.clear()
        self.set_legend(None)
        self.infoLabel.setText(text)
        self.infoLabel.setToolTip('')
        self.cursorLabel.setText('')
        for f in list(self.followers):
            f.show_message(text)
            self._follow_controls(f)
