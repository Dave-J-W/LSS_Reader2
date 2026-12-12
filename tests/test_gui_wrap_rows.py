"""#587: the main window fits the owner's portrait monitor (2160 px wide at 175 % scaling). Its widest rows of
controls (the Pilatus tab's tool row, the Reflectivity tab's export and display row, the Plot tab's buttons) wrap
onto more lines when the window is narrow (``flowrow``), instead of holding the window 3180 px wide."""
import os

import pytest
from PyQt5.QtCore import QRect
from PyQt5.QtGui import QGuiApplication

import flowrow
from mainwindow import MainWindow

pytestmark = pytest.mark.gui

NAMES = [name for _, name in MainWindow.WRAP_ROWS]


def _show(w, qapp, width, height=1000):
    w.resize(width, height)
    w.show()
    for _ in range(5):
        qapp.processEvents()


def test_the_wide_rows_wrap(window, qapp, recorder):
    w = window
    assert [name for _, name in MainWindow.WRAP_ROWS] == sorted(w.wrapRows, key=list(w.wrapRows).index)
    for _, name in MainWindow.WRAP_ROWS:
        row = w.wrapRows[name]
        assert isinstance(row, flowrow.FlowRow) and isinstance(row.layout(), flowrow.FlowLayout)
        assert row.objectName() == name and row.layout().count() > 3
    assert w.ui.pilRefPushButton.parentWidget() is w.wrapRows['pilToolsRow']
    assert w.ui.pilHSlitLineEdit.parentWidget().parentWidget() is w.wrapRows['pilToolsRow']   # with its label
    assert recorder.exceptions == []


def _page(w, row):
    """The tab page that holds ``row``."""
    tabs, page = w.ui.PlotWidget, row
    while tabs.indexOf(page) < 0:
        page = page.parentWidget()
    return page


@pytest.mark.parametrize('name', NAMES)
def test_a_row_no_longer_holds_its_tab_wide(window, qapp, recorder, name):
    """Each row on one line is about twice as wide as its tab's least width now (Pilatus 2604 px against 1341 px at
    175 %): the row wraps instead of holding the tab, and so the window, at its one-line width."""
    w = window
    w.show()
    qapp.processEvents()
    row = w.wrapRows[name]
    one_line = row.layout().sizeHint().width()
    assert row.parentWidget().minimumSizeHint().width() < one_line
    assert _page(w, row).minimumSizeHint().width() < one_line
    assert recorder.exceptions == []


@pytest.mark.skipif(os.environ.get('LSS_TEST_SCREEN') != 'portrait' or os.environ.get('QT_QPA_PLATFORM') != 'windows',
                    reason='needs the real portrait monitor: QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait')
def test_the_window_fits_the_portrait_monitor(window, qapp, recorder):
    """On the owner's PC: the least width was 3178 px at 175 %, wider than the 2160 px portrait monitor; now 1850 px.
    (Offscreen, at another font and dpi, the widths say nothing about that monitor.)"""
    screens = [s for s in QGuiApplication.screens() if s.geometry().height() > s.geometry().width()]
    if not screens:
        pytest.skip('no portrait monitor')
    assert window.minimumSizeHint().width() <= screens[0].availableGeometry().width()
    assert recorder.exceptions == []


@pytest.mark.parametrize('name', NAMES)
def test_a_wrapped_row_shows_every_control_and_no_spare_height(window, qapp, recorder, name):
    """At the least width the row takes more lines, each control inside it and none overlapping; on a wide window
    it is one line again. Its height is what its lines need (the grid gave it 650 px of spare height once, and a
    fixed policy clipped it to one line)."""
    w = window
    row = w.wrapRows[name]
    w.ui.PlotWidget.setCurrentWidget(_page(w, row))
    heights = {}
    for width in (w.minimumSizeHint().width(), 4000):
        _show(w, qapp, width)
        boxes = [row.layout().itemAt(k).geometry() for k in range(row.layout().count())
                 if not row.layout().itemAt(k).isEmpty()]
        inside = QRect(0, 0, row.width(), row.height())
        assert all(inside.contains(b) for b in boxes), (width, row.size(), boxes)
        assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
        assert row.height() == row.layout().heightForWidth(row.width())
        heights[width] = (row.height(), len({b.y() for b in boxes}))
    narrow, wide = heights[w.minimumSizeHint().width()], heights[4000]
    assert wide[1] == 1 and narrow[1] >= wide[1] and narrow[0] >= wide[0]
    assert recorder.exceptions == []
