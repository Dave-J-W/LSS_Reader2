"""#415 (speed survey, 2026-12-03): a canvas on a tab that is not in front is not drawn; it is drawn once, when its
tab is shown. Most draws were of hidden tabs: the Pilatus frames and ROI panel behind SpecPlot at every scan
selection, the Burn test tab 18 times during a burn test. And an explicit draw clears the idle draw a resize asked
for just before it (the same picture drawn twice). A window not shown (a script) draws as before."""
import pytest

import mplwidget
import sweep

pytestmark = pytest.mark.gui


@pytest.fixture
def draws(monkeypatch):
    """The draws, in order: (canvas, width, height) (the pixels, FigureCanvasAgg's draw: not a deferred call)."""
    seen = []
    orig = mplwidget.FigureCanvas.draw

    def draw(self, *a, **k):
        seen.append((self, self.width(), self.height()))
        return orig(self, *a, **k)
    monkeypatch.setattr(mplwidget.FigureCanvas, 'draw', draw)
    return seen


@pytest.fixture
def renders(monkeypatch):
    """Every pyqtgraph image render (frame, overlay, colour bar), in order: the frames' panel (views.image, #465)
    colours an image when it is painted, never before."""
    import pyqtgraph as pg
    seen, orig = [], pg.ImageItem.render
    monkeypatch.setattr(pg.ImageItem, 'render', lambda self, *a, **k: (seen.append(self), orig(self, *a, **k))[1])
    return seen


def _mine(renders, P):
    """The renders of the image items of panel ``P``."""
    return [it for it in renders if it.getViewWidget() is P.glw]


def _of(draws, canvas):
    """The sizes ``canvas`` was drawn at, in order."""
    return [(wd, ht) for c, wd, ht in draws if c is canvas]


# One frame selected, not the scan's nine: nine frames are the movie, which starts when the Pilatus tab is shown
# (#427) and draws its next frame at every tick, a new picture at the same size. On Linux CI a tick came inside
# processEvents (2026-12-04: two draws at (1713, 347)); here, waiting 1.5 s gave four. The movie's draws are
# right; these tests are about the one picture of a shown tab.
_ONE_FRAME = [0]


def test_a_hidden_tab_is_drawn_when_shown(loaded, qapp, recorder, renders):
    w = loaded
    P = w.pilFrames
    sweep._select_scans(w, qapp, [0])          # a reflectivity: the window stays on SpecPlot (#427)
    sweep._select_images(w, qapp, _ONE_FRAME)  # one frame: not the movie (see _ONE_FRAME)
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.specPlotTab
    assert _mine(renders, P) == [] and not P.glw.isVisible()   # set up, not drawn
    assert P.state()['frames'][0]['data'].shape[0] > 2      # the frame is in its image already
    del renders[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    m = _mine(renders, P)
    assert m and len(m) == len({id(i) for i in m})          # drawn when shown, each image once
    del renders[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)     # shown again, nothing changed: not drawn again
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert _mine(renders, P) == []
    assert recorder.exceptions == []


def test_a_tab_shown_then_drawn_is_drawn_once(loaded, qapp, recorder, renders):
    w = loaded
    P = w.pilFrames
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, _ONE_FRAME)  # one frame: not the movie (see _ONE_FRAME)
    w.flushPendingSelection()
    qapp.processEvents()
    del renders[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)      # shown (its first paint would draw)...
    w.updatePilPlotData()                                  # ...and drawn by the code at once
    qapp.processEvents()
    m = _mine(renders, P)                                  # not the old picture, then the new: each image once
    assert m and len(m) == len({id(i) for i in m}), (m, w.ui.PlotWidget.currentWidget().objectName())
    assert recorder.exceptions == []


def test_an_idle_draw_asked_before_an_explicit_draw_is_not_made(qapp, draws):
    """A resize's idle draw, then the code's own draw: one draw. On a canvas in a small window of its own, so that
    nothing of the main window's timing (a tab it returns to, a layout still settling) enters: on Linux CI the main
    window's Pilatus tab could be left again by then (2026-12-04), and a hidden canvas waits."""
    from PyQt5 import QtWidgets
    host = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(host)
    c = mplwidget.MplCanvas()
    lay.addWidget(c)
    host.resize(400, 300)
    host.show()
    for _ in range(3):
        qapp.processEvents()
    c.draw()
    qapp.processEvents()
    del draws[:]
    c.draw_idle()
    c.draw()
    for _ in range(3):
        qapp.processEvents()
    assert len(_of(draws, c)) == 1, _of(draws, c)
    host.close()
    host.deleteLater()


def test_drawn_at_once_when_asked_or_not_in_a_shown_window(loaded, qapp, recorder, draws, monkeypatch):
    w = loaded
    pil = w.ui.pilRoiCanvas              # a canvas of the Pilatus tab, behind SpecPlot (#465 plan 2: no other there)
    monkeypatch.setattr(mplwidget.MplCanvas, 'defer_hidden', False)     # LSS_READER_DRAW_HIDDEN=1
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)
    qapp.processEvents()
    del draws[:]
    pil.draw()
    assert [c for c, _, _ in draws] == [pil]
    monkeypatch.setattr(mplwidget.MplCanvas, 'defer_hidden', True)
    alone = mplwidget.MplCanvas()                          # a canvas in no shown window (a script)
    del draws[:]
    alone.draw()
    assert [c for c, _, _ in draws] == [alone]
    alone.deleteLater()
    assert recorder.exceptions == []
