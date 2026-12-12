"""The MCA spectra panel (views.spectra, #475) for tests: synthetic spectra, its pixels from a grab, and the mouse
over it as real Qt events. Public or synthetic data only."""
import os

import numpy as np
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets

MOVE_GAP_MS = 20        # pyqtgraph drops mouse moves closer than 10 ms apart (panelpix.MOVE_GAP_MS)


def spectra(n, channels=2048, seed=0, step=10.0):
    """``n`` spectra of ``channels`` channels (x in eV, ``step`` per channel): a flat background of 0.25 counts (so
    about 74 % of the channels are 0), a line at 30 % and one at 80 % of the range; e = sqrt(y)."""
    rng = np.random.default_rng(seed)
    c = np.arange(channels, dtype=float)
    out = []
    for k in range(n):
        mu = 0.25 + 300 * np.exp(-(c - 0.8 * channels) ** 2 / 72) + (50 + k) * np.exp(-(c - 0.3 * channels) ** 2 / 50)
        y = rng.poisson(mu).astype(float)
        out.append(dict(x=c * step, y=y, e=np.sqrt(y), label='%d Qz=%.4f' % (k + 1, 0.01 * k)))
    return out


def place(window):
    """Opt-in, for runs on a real display (QT_QPA_PLATFORM=windows): LSS_TEST_SCREEN=portrait puts ``window`` on the
    first monitor taller than wide, or LSS_TEST_SCREEN=<name> on the monitor whose name ends so (QScreen.name), so that
    test windows stay off the screen being worked on. Unset, or no such monitor: where Qt puts it."""
    want = os.environ.get('LSS_TEST_SCREEN', '').strip()
    if not want:
        return
    for s in QtGui.QGuiApplication.screens():
        g = s.geometry()
        if (want == 'portrait' and g.height() > g.width()) or s.name().endswith(want):
            a = s.availableGeometry()
            window.move(a.x() + 20, a.y() + 20)
            return


def host(qapp, panel, size=(1200, 700)):
    """``panel`` in a shown window of ``size``, laid out (on LSS_TEST_SCREEN's monitor: place)."""
    w = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(w)
    lay.addWidget(panel)
    w.resize(*size)
    place(w)
    w.show()
    for _ in range(5):
        qapp.processEvents()
    return w


def grab(panel):
    """The panel's plot viewport as uint8 RGB (rows from the top) and its device pixel ratio."""
    QtWidgets.QApplication.processEvents()
    q = panel.glw.viewport().grab().toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888)
    p = q.constBits()
    p.setsize(q.sizeInBytes())
    a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())[:, :3 * q.width()]
    return a.reshape(q.height(), q.width(), 3).copy(), q.devicePixelRatio()


def pixel(panel, x, y):
    """The viewport's pixel (QPoint) at the drawn point (x, y): log10 of the data on a log axis."""
    p = panel.glw.mapFromScene(panel.vb.mapViewToScene(QtCore.QPointF(float(x), float(y))))
    return QtCore.QPoint(int(round(p.x())), int(round(p.y())))


def column(panel, x, y0, y1, colour, reach=1):
    """Of the device-pixel rows between the drawn points (x, y0) and (x, y1), the fraction with ``colour`` (hex)
    within ``reach`` pixels of x (3 rows trimmed at each end)."""
    rgb, dpr = grab(panel)
    want = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)])
    p0, p1 = pixel(panel, x, y0), pixel(panel, x, y1)
    cx = int(round(p0.x() * dpr))
    ra, rb = sorted((int(round(p0.y() * dpr)), int(round(p1.y() * dpr))))
    rows = range(ra + 3, rb - 2)
    hit = sum(np.any(np.all(np.abs(rgb[r, cx - reach:cx + reach + 1].astype(int) - want) <= 40, axis=1)) for r in rows)
    return hit / float(max(len(rows), 1))


def move(panel, x, y, dx=0):
    """The mouse moved, no button held, to the drawn point (x, y), ``dx`` pixels to its right."""
    QtTest.QTest.qWait(MOVE_GAP_MS)
    p = pixel(panel, x, y) + QtCore.QPoint(int(dx), 0)
    ev = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, QtCore.QPointF(p), QtCore.Qt.MouseButton.NoButton,
                           QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(panel.glw.viewport(), ev)
    QtWidgets.QApplication.processEvents()


def view_items(panel, kind=None):
    """The items shown in the panel's view (the ViewBox's child group), of ``kind`` if given."""
    return [i for i in panel.vb.childGroup.childItems() if i.isVisible() and (kind is None or isinstance(i, kind))]


def drag(panel, start, end, button=QtCore.Qt.MouseButton.LeftButton, steps=4, during=None):
    """A drag with ``button`` held from the drawn point ``start`` to ``end`` as real Qt mouse events (a move there,
    the press, ``steps`` moves, the release; MOVE_GAP_MS between them). ``during``: (i, f), f() called after the
    i-th move with the button still held. Returns the drawn points the press and the release really were at."""
    none = QtCore.Qt.MouseButton.NoButton

    def send(kind, p, b, bs):
        ev = QtGui.QMouseEvent(kind, QtCore.QPointF(p), b, bs, QtCore.Qt.KeyboardModifier.NoModifier)
        QtWidgets.QApplication.sendEvent(panel.glw.viewport(), ev)

    def data(p):
        q = panel.vb.mapSceneToView(panel.glw.mapToScene(p))
        return float(q.x()), float(q.y())

    move(panel, *start)
    a, b = pixel(panel, *start), pixel(panel, *end)
    a_xy, b_xy = data(a), data(b)
    send(QtCore.QEvent.Type.MouseButtonPress, a, button, button)
    for i in range(1, steps + 1):
        QtTest.QTest.qWait(MOVE_GAP_MS)
        p = QtCore.QPoint(int(round(a.x() + (b.x() - a.x()) * i / steps)), int(round(a.y() + (b.y() - a.y()) * i / steps)))
        send(QtCore.QEvent.Type.MouseMove, p, none, button)
        if during is not None and i == during[0]:
            during[1]()
    QtTest.QTest.qWait(MOVE_GAP_MS)
    send(QtCore.QEvent.Type.MouseButtonRelease, b, button, none)
    QtWidgets.QApplication.processEvents()
    return a_xy, b_xy
