"""The GID patched result (#465 plan 2): the map on an image panel, its three profiles on matplotlib canvases around
it, in the layout the owner chose on #465 (layout A, 2026-12-07: "Build version A of the figure, we can do fine
tuning later"; docs/gui/screens/2026-12-07-gid-layout-candidates.png, top right). Today's arrangement, rebuilt:

- the map with its colour bar at the top left (views.image.ImagePanel: wheel zoom, left-drag pan, right-drag box
  zoom, the readout; Home and Fit all are the window's);
- the profile integrated over Qxy (intensity against Qz) to its right, on the map's Qz;
- the profile integrated over Qz (against Qxy) below it, on the map's Qxy;
- the four Qz-binned cuts at the bottom right, on the map's Qxy range.

The profiles follow the map (``register``): the axes of the profile below span the map's plot area across, those of
the profile beside it span it from top to bottom, in pixels, and their limits on that shared axis are the map's view
range; the cuts take the map's Qxy range. The limits follow every step of a move of the view; the places are redone
at every resize, every layout change of the panel and the end of every move. The window decides what is shown (the
numbers, the scale, the preferences); this widget lays it out and draws it. ``figure_for`` / ``save_image`` write
the whole result as one matplotlib figure laid out as before (the map, its colour bar and the three profiles in a
2 x 3 grid), at the map's zoom.

The profiles' drawing is the window's pilGIDPlot code before #465 plan 2, moved here (``draw_qz_profile``,
``draw_qxy_profile``, ``draw_cuts``): the same errorbars, log scales on Log Int, offsets and separators, and titles
inside the panels.
"""
import math

import numpy as np
from PyQt5 import QtCore, QtWidgets      # PyQt5 first: pyqtgraph takes the binding already imported (skill)
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

import mplwidget
from views import plot as V
from views import image_save
from views.image import ImagePanel

# the axis names and the profiles' titles, as pilGIDPlot set them (mathtext; the panel shows display.screen_label)
LABELS = {
    'Angles': dict(x=r'$2\theta$ $[\deg]$', y=r'$\beta$ $[\deg]$',
                   h_title=r'Integrated over $\beta$', v_title=r'Integrated over $2\theta$',
                   vc_title=r'$\beta$-binned'),
    'Q': dict(x=r'$Q_{xy}$ $[\AA^{-1}]$', y=r'$Q_z$ $[\AA^{-1}]$',
              h_title=r'Integrated over $Q_z$', v_title=r'Integrated over $Q_{xy}$',
              vc_title=r'$Q_z$-binned'),
}
MAP_TITLE = 'Two-dimensional Data'
# the layout (the owner's version A): today's gridspec ratios, the map's column 5.2 + 0.14 (its colour bar) : 1.7,
# its row 2.7 : 1.0
COLUMN_STRETCH = (52, 17)
ROW_STRETCH = (27, 10)
PAD_PX = 4              # room left around a profile's labels inside its canvas, in pixels
MIN_AXES_PX = 20        # a profile's axes never smaller than this on a side its labels decide (CI red, 2026-12-08)
SETTLE_MS = 150         # a view moved by the program (Fit all, Home) is registered whole once it has stopped


def labels_for(axes):
    """The axis names and titles of the map and its profiles in ``axes`` ('Angles' or 'Q')."""
    return dict(LABELS[axes])


def title_inside(ax, text):
    """A panel's title inside it, top left, on a white round box (#303: the titles sat on the panels above)."""
    if text:
        # 4 pt in from the top left corner (it was 1.5 % and 3 % of the panel: on a short panel with large fonts
        # its box reached over the top spine), clipped to the panel
        t = ax.annotate(text, xy=(0, 1), xycoords='axes fraction', xytext=(4, -4), textcoords='offset points',
                        ha='left', va='top', fontsize='small', zorder=6,
                        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='none', alpha=0.75))
        t.set_clip_on(True)
        # inside the panel by design: not a label the layout makes room for (on a panel smaller than the title,
        # its overhang asked for room that made the panel smaller still, down to nothing)
        t.set_in_layout(False)


def draw_qz_profile(ax, gid_v, log, labels):
    """The profile integrated over Qxy (or 2θ): intensity across, Qz (or β) up, its ticks and name on the right."""
    s = np.where(np.isfinite(gid_v[:, 2]), gid_v[:, 2], 0.0)       # the bars run across: along x, not y
    V.points(ax, gid_v[:, 1], gid_v[:, 0], None, k=0, joined=True, markers=False,
             xerr=np.vstack([np.maximum(V.lower_error(gid_v[:, 1], s, log), 0.0), s]))
    ax.set_ylabel(labels['y'])
    # the panels are short: a rotated 'Intensity (a.u.)' ran past them into the panel above (#303)
    ax.set_xlabel('Intensity (a.u.)')
    ax.yaxis.tick_right()
    ax.yaxis.set_label_position('right')
    ax.set_ylim(gid_v[:, 0][0], gid_v[:, 0][-1])
    ax.set_xscale('log' if log else 'linear')
    title_inside(ax, labels['v_title'])


def draw_qxy_profile(ax, gid_h, log, labels):
    """The profile integrated over Qz (or β): Qxy (or 2θ) across, intensity up."""
    V.points(ax, gid_h[:, 0], gid_h[:, 1], gid_h[:, 2], k=0, joined=True, markers=False, log=log)
    ax.set_xlabel(labels['x'])
    ax.set_ylabel('I (a.u.)')
    ax.set_xlim(gid_h[:, 0][0], gid_h[:, 0][-1])
    ax.set_yscale('log' if log else 'linear')
    title_inside(ax, labels['h_title'])


def draw_cuts(ax, gid_vc, labels):
    """The four Qz-binned (or β-binned) cuts, each raised by the largest of them above the one before, with red
    dashed lines between them."""
    vc_max = max(np.max(gid_vc[0][:, 1]), np.max(gid_vc[1][:, 1]), np.max(gid_vc[2][:, 1]), np.max(gid_vc[3][:, 1]))
    for i in range(4):
        V.points(ax, gid_vc[i][:, 0], gid_vc[i][:, 1] + vc_max * i, gid_vc[i][:, 2], k=i, joined=True, markers=False)
    for i in range(3):
        V.ref_line(ax, y=(i + 1) * vc_max, colour_='r', ls='--')
    ax.set_ylabel('I (a.u.)')
    ax.set_xlabel(labels['x'])
    ax.locator_params(axis='x', nbins=4)
    title_inside(ax, labels['vc_title'])


class GidResultView(QtWidgets.QWidget):
    """The GID patched result on screen: ``panel`` (the map, an ImagePanel with its colour bar) at the top left;
    ``qz`` (the profile against Qz) beside it; ``qxy`` (the profile against Qxy) below it; ``cuts`` (the binned
    cuts) at the bottom right; each profile an mplwidget.MplCanvas (its ``ax``), so the plot options and the
    draw-hidden deferral apply to them as to every canvas. Each canvas sits in a host named ``gidQzProfile``,
    ``gidQxyProfile`` and ``gidCutsProfile`` (the plot options key a canvas by its parent's name).

    The window draws the map on ``panel`` (set_scale, set_labels, set_aspect, set_title, set_curves) with
    ``set_map`` (which keeps the zoom while the extent is the same) and ``set_interpolation``, and the profiles with
    ``set_profiles``; ``state()`` is what is shown, for ``figure_for``."""

    def __init__(self, parent=None):
        super().__init__(parent)
        grid = QtWidgets.QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        self.panel = ImagePanel(self)
        self.panel.setObjectName('pilGidPanel')
        self.qz = self._canvas('gidQzProfile')
        self.qxy = self._canvas('gidQxyProfile')
        self.cuts = self._canvas('gidCutsProfile')
        ignored = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        self.panel.setSizePolicy(ignored)       # the stretch factors share the room, not the widgets' size hints
        grid.addWidget(self.panel, 0, 0)
        grid.addWidget(self.qz.parentWidget(), 0, 1)
        grid.addWidget(self.qxy.parentWidget(), 1, 0)
        grid.addWidget(self.cuts.parentWidget(), 1, 1)
        for k, s in enumerate(COLUMN_STRETCH):
            grid.setColumnStretch(k, s)
        for k, s in enumerate(ROW_STRETCH):
            grid.setRowStretch(k, s)
        self._shown = False                     # a result drawn (set_profiles)
        self._map_on = False                    # a map on the panel (set_map; clear and clear_map end it)
        self._h = self._v = self._vc = None
        self._log = False
        self._labels = labels_for('Q')
        self._interp = None
        self._room = {'bottom': None, 'left': None}     # the map's axes widened for the profiles' labels (px)
        # the next turn of the event loop: the whole registration (a resize, a layout change, a user's move ended),
        # or the limits alone (every step of a move: placing the axes measures their labels, about 50 ms), then
        # the whole once the view has settled (the shared axis's tick labels may need other room)
        self._timer = self._single(0, self.register)
        self._limits = self._single(0, self.follow)
        self._settle = self._single(SETTLE_MS, self.register)
        # the profiles drawn after a registration, on a turn of their own: a layout pass of the panel that comes in
        # between (its colour bar's labels widened by a new Max, after a live update) asks for another
        # registration, and stops this draw, so the profiles are drawn once, in their last places (review M3)
        self._paint = self._single(0, self._draw)
        vb = self.panel.viewbox(0)
        vb.sigRangeChanged.connect(self._moved)
        vb.geometryChanged.connect(self._later)
        self.panel.view_changed.connect(self._later)

    def _single(self, ms, slot):
        t = QtCore.QTimer(self)
        t.setSingleShot(True)
        t.setInterval(ms)
        t.timeout.connect(slot)
        return t

    def _canvas(self, name):
        host = QtWidgets.QWidget(self)
        host.setObjectName(name)
        lay = QtWidgets.QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        c = mplwidget.MplCanvas()
        c.setObjectName(name + 'Canvas')
        # nothing drawn yet: no empty frame, and not a plot of the Plot options (ax.clear switches it on again at the
        # first set_profiles)
        c.ax.set_axis_off()
        lay.addWidget(c)
        ignored = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        host.setSizePolicy(ignored)
        c.setSizePolicy(ignored)
        c.installEventFilter(self)
        return c

    def canvases(self):
        """The three profiles' canvases: (beside the map, below it, the binned cuts)."""
        return self.qz, self.qxy, self.cuts

    # ---- what is shown
    def set_map(self, data, extent):
        """The map ``data`` (rows x columns, row 0 at the bottom; the values, not their log: the panel logs them on
        a log scale) over ``extent`` (x0, x1, y0, y1) on the panel's scale. The view is kept when the extent is the
        one shown (a live update, a new scale or colour map); else the whole map is shown. Returns True when the
        view was kept."""
        old = self.panel.state()['frames'][0]['extent']
        new = tuple(float(v) for v in extent)
        self.panel.set_frame(0, data, new, '')
        was_on, self._map_on = self._map_on, True
        kept = old is not None and tuple(old) == new
        if not kept:
            self.panel.fit_all()
        if not was_on:
            self._later()                       # the profiles follow the map again (clear_map left them be)
        return kept

    def clear_map(self, message):
        """No map on the panel, ``message`` over it (the window's Axes in Pixels or mm: the map has only Angles or
        Q, and before #465 plan 2 its axes were left empty there); the profiles stay as drawn, on their own
        ranges, until the next set_map."""
        self.panel.clear(message)
        self.panel.set_curves(0, [])
        self.panel.set_title('')
        self._map_on = False

    def clear(self, message):
        """Nothing shown: no map (``message`` over the panel, e.g. why a patch was refused) and no profiles."""
        self.clear_map(message)
        for t in (self._timer, self._limits, self._settle, self._paint):
            t.stop()
        for c in self.canvases():
            c.ax.clear()
            c.ax.set_axis_off()
            c.draw_idle()
        self._shown = False
        self._h = self._v = self._vc = None

    def set_interpolation(self, screen, saved):
        """The map's resampling on screen and in a saved figure (ImagePanel.set_interpolation), set only when it
        changes (each change redraws the map)."""
        if (screen, saved) != self._interp:
            self.panel.set_interpolation(screen, saved)
            self._interp = (screen, saved)

    def set_profiles(self, gid_h, gid_v, gid_vc, log, labels):
        """The three profiles drawn afresh on their canvases (the same axes: their places are kept), then laid
        against the map (``register``, on the next turn of the event loop, so that the panel's own layout pass
        after a new map, e.g. its colour bar's labels widened by a new Max, is one registration with it). Left as
        they are when the profiles shown are these (the same values, scale and labels: a change of the map's
        colour map, limits, aspect or interpolation) and no change of plot options asked for a redraw
        (mplwidget.reset_plot_options marks the figure). Returns True when they were drawn."""
        labels = dict(labels)
        restyled = any(getattr(c.figure, '_lss_restyled', False) for c in self.canvases())
        if (self._shown and not restyled and bool(log) == self._log and labels == self._labels
                and _same(gid_h, self._h) and _same(gid_v, self._v) and _same(gid_vc, self._vc)):
            return False
        self._h, self._v, self._vc, self._log, self._labels = gid_h, gid_v, gid_vc, bool(log), labels
        for c in self.canvases():
            c.ax.clear()
            c.figure._lss_restyled = False
        draw_qz_profile(self.qz.ax, gid_v, log, labels)
        draw_qxy_profile(self.qxy.ax, gid_h, log, labels)
        draw_cuts(self.cuts.ax, gid_vc, labels)
        self._shown = True
        self._shared_limits()                   # right at any draw before the registration
        self._timer.start()
        return True

    def state(self):
        """What is shown, for figure_for: the map panel's state and the profiles' data, scale and labels."""
        return dict(map=self.panel.state(), h=self._h, v=self._v, vc=self._vc, log=self._log,
                    labels=dict(self._labels))

    # ---- the profiles follow the map
    def _later(self, *args):
        self._paint.stop()                      # registered again first, then drawn
        self._timer.start()

    def _draw(self):
        for c in self.canvases():
            c.draw_idle()

    def _moved(self, *args):
        self._limits.start()
        self._settle.start()

    def follow(self):
        """The profiles' limits on the shared axis the map's view range (the Qxy profile's and the cuts' x, the Qz
        profile's y), their places as they are: at every step of a zoom or pan."""
        self._limits.stop()
        if not self._shown or not self._map_on:
            return
        self._shared_limits()
        for c in self.canvases():
            c.draw_idle()

    def _shared_limits(self):
        """The shared axes' limits the map's view range (none while no map is on the panel: the profiles keep
        their own)."""
        if not self._map_on:
            return
        (x0, x1), (y0, y1) = self.panel.view_range(0)
        self.qxy.ax.set_xlim(x0, x1)
        self.cuts.ax.set_xlim(x0, x1)
        self.qz.ax.set_ylim(y0, y1)

    def eventFilter(self, obj, ev):
        if ev.type() in (QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.Show) and obj in self.canvases():
            self._later()
        return super().eventFilter(obj, ev)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._later()

    def map_rect(self):
        """The map's plot area (the tile's ViewBox) in this widget's pixels, a QRectF; None before it is laid
        out."""
        view = self.panel.glw
        r = view.viewportTransform().mapRect(self.panel.viewbox(0).sceneBoundingRect())
        o = view.viewport().mapTo(self, QtCore.QPoint(0, 0))
        r.translate(o.x(), o.y())
        if r.width() < 2 or r.height() < 2:
            return None
        return r

    def register(self):
        """The profiles on the map's axes: the limits on the shared axis the map's view range (the Qxy profile's
        and the cuts' x, the Qz profile's y), and the axes of the Qxy profile across, of the Qz profile up and
        down, exactly over the map's plot area (each other side keeps the room its labels need). Where a
        profile's labels need more room than the map's axis beside them leaves, that axis is widened. Called at
        resize and layout change and at the end of a user's move (on the next turn of the event loop), once a
        view moved by the program has settled (SETTLE_MS), and after set_profiles; every step of a move in between
        sets the limits alone (``follow``). The profiles are drawn on the next turn (``_paint``)."""
        for t in (self._timer, self._limits, self._settle):
            t.stop()
        if not self._shown:
            return
        self._shared_limits()
        rect = self.map_rect()
        if rect is not None:
            self._place(rect)
        self._paint.start()

    def _origin(self, c):
        p = c.mapTo(self, QtCore.QPoint(0, 0))
        return float(p.x()), float(p.y())

    def _place(self, rect):
        cx, cy = self._origin(self.qxy)
        w, h = float(self.qxy.width()), float(self.qxy.height())
        if w < 20 or h < 20:
            return
        across = ((rect.left() - cx) / w, (rect.right() - cx) / w)
        ya = _fit(self.qxy, self.qxy.ax, x=across)
        yb = _fit(self.cuts, self.cuts.ax)
        if ya is not None and yb is not None and self.cuts.height() == self.qxy.height():
            # the two lower panels level with each other: the larger room below and above for both (each kept as
            # fitted where the two together would leave too little)
            lo, hi = max(ya[1][0], yb[1][0]), min(ya[1][1], yb[1][1])
            if _usable((lo, hi), float(self.qxy.figure.bbox.height)):
                _set(self.qxy.ax, ya[0], (lo, hi))
                _set(self.cuts.ax, yb[0], (lo, hi))
        qx, qy = self._origin(self.qz)
        qh = float(self.qz.height())
        if qh >= 20 and self.qz.width() >= 20:
            up = (1.0 - (rect.bottom() - qy) / qh, 1.0 - (rect.top() - qy) / qh)
            _fit(self.qz, self.qz.ax, y=up)
        # room for the profiles' labels beside the map: below it for the Qz profile's intensity axis (its canvas
        # ends where the map's panel does), left of it for the Qxy profile's intensity axis
        self._make_room('bottom', _need(self.qz, self.qz.ax, 'bottom'), (qy + qh) - rect.bottom())
        self._make_room('left', _need(self.qxy, self.qxy.ax, 'left'), rect.left() - cx)

    def _make_room(self, side, need, room):
        """The map's ``side`` axis made larger by what the profile's labels need beyond ``room`` (px), or back to
        its own size when that is enough."""
        if need is None:
            return
        axis = self.panel.axis(0, side)
        size = axis.size().height() if side == 'bottom' else axis.size().width()
        want = size + (need - room)
        fixed = self._room[side]
        natural = _natural_size(axis, side)
        if want <= natural + 0.5:
            if fixed is not None:
                self._room[side] = None
                (axis.setHeight if side == 'bottom' else axis.setWidth)(None)
            return
        want = int(math.ceil(want))
        if fixed is None or abs(want - fixed) > 1:
            self._room[side] = want
            (axis.setHeight if side == 'bottom' else axis.setWidth)(want)


def _same(a, b):
    """Whether two profiles' data are the same values: arrays (NaN equal to NaN), or dicts, lists or tuples of
    them."""
    if a is b:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, dict) or isinstance(b, dict):
        return (isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys()
                and all(_same(a[k], b[k]) for k in a))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    try:
        a, b = np.asarray(a), np.asarray(b)
        if a.shape != b.shape:
            return False
        return bool(np.array_equal(a, b, equal_nan=a.dtype.kind in 'fc' and b.dtype.kind in 'fc'))
    except (TypeError, ValueError):
        return False


def _ratio(c):
    try:
        return float(c.device_pixel_ratio) or 1.0
    except AttributeError:
        return 1.0


def _set(ax, xs, ys):
    ax.set_position([xs[0], ys[0], max(xs[1] - xs[0], 1e-3), max(ys[1] - ys[0], 1e-3)])


def _fit(c, ax, x=None, y=None):
    """Place ``ax`` in canvas ``c``: across at the figure fractions ``x`` (x0, x1) and up at ``y`` (y0, y1) where
    given; on the other sides as far out as its labels allow (their tight box PAD_PX inside the canvas). Returns the
    fractions set, ((x0, x1), (y0, y1)), or None for a canvas too small to lay out."""
    fig = c.figure
    W, H = fig.bbox.width, fig.bbox.height
    if W < 20 or H < 20:
        return None
    pad = PAD_PX * _ratio(c)
    p = ax.get_position()
    xs = tuple(x) if x is not None else (p.x0, p.x1)
    ys = tuple(y) if y is not None else (p.y0, p.y1)
    # a place left too small (or not one) is not a start: the labels of a collapsed axes are not the labels of
    # an axes of its size (CI red, 2026-12-08: both profiles' free sides collapsed to nothing at 760 x 430)
    if x is None and not _usable(xs, W):
        xs = (0.15, 0.85)
    if y is None and not _usable(ys, H):
        ys = (0.2, 0.9)
    for _ in range(4):                  # more passes for tick labels that change with the axes' size
        _set(ax, xs, ys)
        r = c.get_renderer()
        tb = ax.get_tightbbox(r)
        e = ax.get_window_extent(r)
        if tb is None:
            break
        nx, ny = xs, ys
        if x is None:
            nx = ((e.x0 - tb.x0 + pad) / W, 1.0 - (tb.x1 - e.x1 + pad) / W)
        if y is None:
            ny = ((e.y0 - tb.y0 + pad) / H, 1.0 - (tb.y1 - e.y1 + pad) / H)
        moved = max(abs(nx[0] - xs[0]) * W, abs(nx[1] - xs[1]) * W, abs(ny[0] - ys[0]) * H, abs(ny[1] - ys[1]) * H)
        xs, ys = nx, ny
        if moved < 0.5:
            break
    # a canvas too small for its labels: the axes kept at a usable size (its labels may then be cut), never
    # collapsed
    if x is None and not _usable(xs, W):
        xs = _least(xs, W)
    if y is None and not _usable(ys, H):
        ys = _least(ys, H)
    _set(ax, xs, ys)
    return xs, ys


def _usable(span, size):
    """Whether the figure fractions ``span`` (lo, hi) lie inside the figure and give at least MIN_AXES_PX of
    ``size`` pixels."""
    return 0.0 <= span[0] < span[1] <= 1.0 and (span[1] - span[0]) * size >= MIN_AXES_PX


def _least(span, size):
    """``span`` made usable: MIN_AXES_PX (or the whole figure, if smaller) about its middle, inside the figure."""
    half = min(MIN_AXES_PX / size, 1.0) / 2.0
    mid = min(max((span[0] + span[1]) / 2.0, half), 1.0 - half)
    return mid - half, mid + half


def _need(c, ax, side):
    """The pixels (logical, as Qt's) the labels of ``ax`` take beyond its ``side`` ('bottom' or 'left'), with
    PAD_PX; None before it can be measured."""
    fig = c.figure
    if fig.bbox.width < 20 or fig.bbox.height < 20:
        return None
    r = c.get_renderer()
    tb = ax.get_tightbbox(r)
    e = ax.get_window_extent(r)
    if tb is None:
        return None
    out = (e.y0 - tb.y0) if side == 'bottom' else (e.x0 - tb.x0)
    return max(0.0, out) / _ratio(c) + PAD_PX


def _natural_size(axis, side):
    """The size pyqtgraph gives an axis by itself (pyqtgraph 0.14's AxisItem._updateHeight / _updateWidth)."""
    st = axis.style
    if not st.get('showValues', True):
        n = 0.0
    elif st.get('autoExpandTextSpace', True):
        n = float(getattr(axis, 'textHeight' if side == 'bottom' else 'textWidth', 0) or 0)
    else:
        n = float(st.get('tickTextHeight' if side == 'bottom' else 'tickTextWidth', 0) or 0)
    if st.get('showValues', True):
        n += st['tickTextOffset'][1 if side == 'bottom' else 0]
    n += max(0, st.get('tickLength', 0))
    if axis.label.isVisible():
        n += axis.label.boundingRect().height() * 0.8
    return n


def figure_for(state, size=(11.0, 6.5)):
    """The GID result of ``state`` (GidResultView.state()) as one matplotlib figure laid out as before #465 plan 2:
    a 2 x 3 grid (widths 5.2 : 0.14 : 1.7, heights 2.7 : 1.0, constrained layout), the map (views.image_save's
    drawing of the panel's tile: its values, scale, colour map, interpolation, form-factor curves) with its colour
    bar, the profile against Qz beside it sharing its Qz, the profile against Qxy below it sharing its Qxy (the map's
    Qxy tick labels left to it), the binned cuts at the bottom right; the map's view on every shared axis, the
    titles inside the panels, the panel's title above."""
    m = state['map']
    labels = state['labels']
    fig = Figure(figsize=size)
    FigureCanvasAgg(fig)
    fig.set_layout_engine('constrained', h_pad=0.02, w_pad=0.02, hspace=0.02, wspace=0.02)
    gs = fig.add_gridspec(2, 3, width_ratios=[5.2, 0.14, 1.7], height_ratios=[2.7, 1.0])
    ax = fig.add_subplot(gs[0, 0])                          # the map
    cax = fig.add_subplot(gs[0, 1])                         # its colour bar
    ax_v = fig.add_subplot(gs[0, 2], sharey=ax)             # integrated over Qxy: the map's Qz
    ax_h = fig.add_subplot(gs[1, 0], sharex=ax)             # integrated over Qz: the map's Qxy
    ax_vc = fig.add_subplot(gs[1, 2])                       # Qz-binned, on the map's Qxy range
    f = dict(m['frames'][0], title='', xlabel='', ylabel=labels['y'])
    im = image_save.draw_tile(ax, f, m)
    if im is not None:
        bar = fig.colorbar(im, cax=cax, format='%.1e')
        bar.set_label(m['scale'].get('unit', ''))
    else:
        cax.set_axis_off()
    if state.get('v') is not None:
        draw_qz_profile(ax_v, state['v'], state['log'], labels)
        draw_qxy_profile(ax_h, state['h'], state['log'], labels)
        draw_cuts(ax_vc, state['vc'], labels)
    (vx0, vx1), (vy0, vy1) = f['view']
    ax.set_xlim(vx0, vx1)                                   # also the Qxy profile's (shared)
    ax.set_ylim(vy0, vy1)                                   # also the Qz profile's (shared)
    ax_vc.set_xlim(vx0, vx1)
    title_inside(ax, MAP_TITLE)
    ax.tick_params(axis='x', labelbottom=False)
    if m.get('title'):
        fig.suptitle(m['title'])
    return fig


def save_image(state, path, dpi=150):
    """The GID result of ``state`` written to ``path`` (its type from the extension) at ``dpi``."""
    figure_for(state).savefig(path, dpi=dpi)
