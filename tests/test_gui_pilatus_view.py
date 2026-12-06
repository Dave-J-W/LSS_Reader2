"""The Pilatus tab's view (#465): a host with the frames' panel and the matplotlib page (GID map, GISAXS) in one
stack, the movie bar and the view's buttons below it, the ROI close-up beside it."""
import pytest
from PyQt5.QtWidgets import QSplitter, QStackedWidget

import sweep

pytestmark = pytest.mark.gui


def _frames(w, qapp):
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()


def test_the_view_host_holds_the_stack_and_the_buttons(window, recorder):
    w = window
    from views.image import ImagePanel
    assert isinstance(w.pilFrames, ImagePanel) and w.ui.pilFramesPanel is w.pilFrames
    s = w.ui.pilStack
    assert isinstance(s, QStackedWidget) and s.widget(0) is w.pilFrames and s.widget(1) is w.ui.pilMplWidget
    host = w.ui.pilViewHost
    assert s.parentWidget() is host and w.ui.pilMovieSlider.parentWidget() is host
    for b in (w.ui.pilHomePushButton, w.ui.pilFitAllPushButton):
        assert b.parentWidget() is host and b.toolTip()
        assert b not in w.ui.pilMplWidget.toolbar.findChildren(type(b))
    assert w.findChild(QSplitter, 'pilRoiSplitter').widget(0) is host
    assert recorder.exceptions == []


def test_the_gid_map_page_and_the_frames_page(loaded, qapp, recorder):
    w = loaded
    _frames(w, qapp)
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget      # this task: the frames are still matplotlib
    w.pilFigureReset()
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget
    assert recorder.exceptions == []
