"""Reading an ImagePanel's pixels from a grab (#465), for tests: the skill pyqtgraph's offscreen recipe. Also the
user's mouse on a panel, as real Qt events on its viewport (wheel, press, move, release)."""
import numpy as np
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets

MOVE_GAP_MS = 20        # pyqtgraph drops mouse moves closer than 1 / mouseRateLimit (10 ms) apart (READ
#                         GraphicsScene._moveEventIsAllowed), so the moves sent here are this far apart


def mpl_colours(data, log, vmin, vmax, cmap='viridis'):
    """matplotlib's own colours of ``data`` as the frames had them before #465 (uint8 RGB): the map with its bad
    colour the lowest (``with_extremes(bad=cm(0.0))``), LogNorm or Normalize. The reference the panel is checked
    against, made without the panel's code."""
    import matplotlib
    from matplotlib.colors import LogNorm, Normalize
    cm = matplotlib.colormaps[cmap]
    cm = cm.with_extremes(bad=cm(0.0))
    norm = LogNorm(vmin=vmin, vmax=vmax) if log else Normalize(vmin=vmin, vmax=vmax)
    return cm(norm(np.ma.masked_invalid(data)), bytes=True)[..., :3]


def same(a, b):
    """Two panel states (dicts, lists, tuples, arrays, numbers) equal; arrays exactly (NaN equal to NaN). A
    state holds arrays, so ``==`` on a whole state cannot be used."""
    if isinstance(a, dict) or isinstance(b, dict):
        return isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return (isinstance(a, np.ndarray) and isinstance(b, np.ndarray) and a.shape == b.shape
                and np.array_equal(a, b, equal_nan=a.dtype.kind in 'fc'))
    if isinstance(a, (list, tuple)) or isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b)
                and all(same(x, y) for x, y in zip(a, b)))
    return a == b


def flat_points(panel, k, n=3):
    """Up to ``n`` data points (x, y) of tile ``k``, spread over its frame, at the centres of pixels whose 3 x 3
    neighbourhood has one colour (panel.colours): a grab there reads that colour whatever the screen's scaling
    (skill pyqtgraph: sample inside pixels, away from edges). Make the window large first (e.g. 1600 x 1000)."""
    c = panel.colours(k).astype(int)
    f = panel.state()['frames'][k]
    x0, x1, y0, y1 = f['extent']
    rows, cols = c.shape[:2]
    centre = c[1:-1, 1:-1]
    flat = np.ones(centre.shape[:2], bool)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            flat &= (c[1 + dr:rows - 1 + dr, 1 + dc:cols - 1 + dc] == centre).all(axis=2)
    rr, cc = np.nonzero(flat)
    if not len(rr):
        return []
    pick = np.unique(np.linspace(0, len(rr) - 1, n).astype(int))
    return [((cc[i] + 1 + 0.5) * (x1 - x0) / cols + x0, (rr[i] + 1 + 0.5) * (y1 - y0) / rows + y0) for i in pick]


def _rgb(image):
    """A QImage as uint8 RGB (rows from the top), copied out of Qt's memory (skill pyqtgraph)."""
    q = image.convertToFormat(QtGui.QImage.Format.Format_RGB888)
    p = q.constBits()
    p.setsize(q.sizeInBytes())
    a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())[:, :3 * q.width()]
    return a.reshape(q.height(), q.width(), 3).copy()


def grab(panel):
    """The panel's viewport as uint8 RGB (rows from the top) and its device pixel ratio."""
    QtWidgets.QApplication.processEvents()
    q = panel.glw.viewport().grab().toImage()
    return _rgb(q), q.devicePixelRatio()


def bar_colours(panel):
    """The colours the colour bar paints, uint8 RGB (n, 3) from its lowest: its pixmap, a column of 256 (MEASURED
    2026-12-05: its row 0 is the lowest colour)."""
    return _rgb(panel._bar.bar.pixmap().toImage()).reshape(-1, 3)


def grab_rgb(panel, k, x, y):
    """(r, g, b) on screen at the data point (x, y) of tile ``k``."""
    rgb, dpr = grab(panel)
    vb = panel._tiles[k].vb
    p = panel.glw.mapFromScene(vb.mapViewToScene(QtCore.QPointF(float(x), float(y))))
    return tuple(int(v) for v in rgb[int(round(p.y() * dpr)), int(round(p.x() * dpr))])


# ---- the user's mouse

def settle(panel, passes=10):
    """Handle events until the tiles stop moving on the screen: pyqtgraph lays a panel out again after its first
    paints, as an axis's width follows its tick labels (MEASURED 2026-12-05, 900 x 500, after set_tiles(2): the
    first tile's view 362.5, 358.5, then 308.0 pixels wide over two passes). A mouse event placed by an older
    layout lands elsewhere. AssertionError if the tiles still move after ``passes`` passes."""
    last = None
    for _ in range(passes):
        QtWidgets.QApplication.processEvents()
        now = [tuple(t.vb.sceneBoundingRect().getRect()) for t in panel._tiles]
        if now == last:
            return
        last = now
    raise AssertionError('the panel\'s layout did not settle in %d event passes: the tiles still moved, last at %r'
                         % (passes, last))


def data_at(panel, k, p):
    """The data point (x, y) of tile ``k`` at the viewport's pixel ``p``, by the view shown now. No event is
    handled (it brings the view's transform up to date, as ViewBox.mapSceneToView does)."""
    back = panel._tiles[k].vb.mapSceneToView(panel.glw.mapToScene(p))
    return float(back.x()), float(back.y())


def viewport_point(panel, k, x, y):
    """(the viewport's whole pixel at the data point (x, y) of tile ``k``, the data point that pixel really is).
    Qt's mouse events carry whole pixels, so a test compares with the second."""
    vb = panel._tiles[k].vb
    p = panel.glw.mapFromScene(vb.mapViewToScene(QtCore.QPointF(float(x), float(y))))
    return p, data_at(panel, k, p)


def _send(panel, kind, p, button, buttons):
    ev = QtGui.QMouseEvent(kind, QtCore.QPointF(p), button, buttons, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(panel.glw.viewport(), ev)


def move_at(panel, p):
    """The mouse moved, no button held, to the viewport's pixel ``p`` (anywhere: on a tile or off every tile),
    ``MOVE_GAP_MS`` after the last move."""
    QtTest.QTest.qWait(MOVE_GAP_MS)
    _send(panel, QtCore.QEvent.Type.MouseMove, p, QtCore.Qt.MouseButton.NoButton, QtCore.Qt.MouseButton.NoButton)


def mouse_move(panel, k, x, y):
    """The mouse moved, no button held, to the data point (x, y) of tile ``k``; returns that pixel's data point."""
    QtTest.QTest.qWait(MOVE_GAP_MS)
    settle(panel)
    p, xy = viewport_point(panel, k, x, y)
    move_at(panel, p)
    return xy


def mouse_leave(panel):
    """The mouse left the panel's viewport (Qt's Leave event)."""
    QtWidgets.QApplication.sendEvent(panel.glw.viewport(), QtCore.QEvent(QtCore.QEvent.Type.Leave))


def mouse_drag(panel, k, start, end, button, steps=3, during=None):
    """A drag with ``button`` held from the data point ``start`` of tile ``k`` to ``end``: a move there, the
    press, ``steps`` moves (the last at ``end``) and the release, as pyqtgraph's scene turns them into its
    MouseDragEvents (start, moves, finish). ``during``: (i, f), f() called after the i-th move with the button
    still held (the program changing the view in the middle of a drag: a movie step). Returns the data points the
    press and the release really were at, by the view before the drag."""
    none = QtCore.Qt.MouseButton.NoButton
    mouse_move(panel, k, *start)                    # waits, and lets the layout settle
    a, a_xy = viewport_point(panel, k, *start)
    b, b_xy = viewport_point(panel, k, *end)
    _send(panel, QtCore.QEvent.Type.MouseButtonPress, a, button, button)
    for i in range(1, steps + 1):
        QtTest.QTest.qWait(MOVE_GAP_MS)
        p = QtCore.QPoint(int(round(a.x() + (b.x() - a.x()) * i / steps)),
                          int(round(a.y() + (b.y() - a.y()) * i / steps)))
        _send(panel, QtCore.QEvent.Type.MouseMove, p, none, button)
        if during is not None and i == during[0]:
            during[1]()
    QtTest.QTest.qWait(MOVE_GAP_MS)
    _send(panel, QtCore.QEvent.Type.MouseButtonRelease, b, button, none)
    QtWidgets.QApplication.processEvents()
    return a_xy, b_xy


def wheel_at(panel, p, notches=1):
    """The wheel turned by ``notches`` (120 each; > 0 away from the user, which zooms in) at the viewport's
    pixel ``p``. No event is handled before or after it, so a test can send several notches inside one wheel
    gesture whatever the machine's speed."""
    vp = panel.glw.viewport()
    ev = QtGui.QWheelEvent(QtCore.QPointF(p), QtCore.QPointF(vp.mapToGlobal(p)), QtCore.QPoint(0, 0),
                           QtCore.QPoint(0, 120 * int(notches)), QtCore.Qt.MouseButton.NoButton,
                           QtCore.Qt.KeyboardModifier.NoModifier, QtCore.Qt.ScrollPhase.NoScrollPhase, False)
    QtWidgets.QApplication.sendEvent(vp, ev)


def wheel(panel, k, x, y, notches=1):
    """The wheel turned by ``notches`` over the data point (x, y) of tile ``k``, once the layout has settled;
    returns that pixel's data point."""
    settle(panel)
    p, xy = viewport_point(panel, k, x, y)
    wheel_at(panel, p, notches)
    return xy
