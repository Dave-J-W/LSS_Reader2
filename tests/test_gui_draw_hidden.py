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


def _of(draws, canvas):
    """The sizes ``canvas`` was drawn at, in order."""
    return [(wd, ht) for c, wd, ht in draws if c is canvas]


def _once(sizes):
    """Drawn, and never twice in a row at one size. A draw after the first at a new size is a real resize (the
    tab's layout settling after it was drawn, which depends on the platform's fonts and timing: seen on Linux CI,
    2026-12-04), and the picture must follow it; the same picture twice at one size is the waste #415 removed."""
    return bool(sizes) and all(a != b for a, b in zip(sizes, sizes[1:]))


def test_a_hidden_tab_is_drawn_when_shown(loaded, qapp, recorder, draws):
    w = loaded
    pil = w.ui.pilMplWidget.canvas
    sweep._select_scans(w, qapp, [0])          # a reflectivity: the window stays on SpecPlot (#427)
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.specPlotTab
    assert not _of(draws, pil) and pil._lss_draw_waiting   # set up, not drawn
    assert w.pilView['images'][0].get_array().shape[0] > 2  # the frame is in its image already
    del draws[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert _once(_of(draws, pil)) and not pil._lss_draw_waiting
    del draws[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)     # shown again, nothing changed: not drawn again
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert not _of(draws, pil)
    assert recorder.exceptions == []


def test_a_tab_shown_then_drawn_is_drawn_once(loaded, qapp, recorder, draws):
    w = loaded
    pil = w.ui.pilMplWidget.canvas
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    del draws[:]
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)      # shown (its first paint would draw)...
    w.updatePilPlotData()                                  # ...and drawn by the code at once
    qapp.processEvents()
    assert _once(_of(draws, pil))                          # not the old picture first, then the new one
    del draws[:]
    pil.draw_idle()                                        # a resize's idle draw, then an explicit draw
    pil.draw()
    qapp.processEvents()
    assert _once(_of(draws, pil))
    assert recorder.exceptions == []


def test_drawn_at_once_when_asked_or_not_in_a_shown_window(loaded, qapp, recorder, draws, monkeypatch):
    w = loaded
    pil = w.ui.pilMplWidget.canvas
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
