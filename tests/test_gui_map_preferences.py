"""#415 (owner, 2026-12-03: "Add some plotting options to the global preferences. We can display data faster and less
accurate and save data and figures using the accurate processing"): File > Preferences > Plotting chooses how the
maps (the GID map, the hit map, GISAXS) are resampled on screen (default fast: each map pixel as it is, 'nearest')
and in saved figures (default smooth: bicubic, the look before; or pixels, or as on screen). The numbers never
change; the Pilatus frames stay pixel by pixel (Q-IMG-8).

NX school scans 11 + 12 (public; two Qz levels, the pinhole patch)."""
import os

import pytest

import mplwidget
from lss_core import display
from test_gui_gid_background import NX, _select

pytestmark = [pytest.mark.gui, pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]


@pytest.fixture
def saved(monkeypatch):
    """The resampling of each map at the moment a figure is saved."""
    seen = []
    orig = mplwidget.FigureCanvas.print_figure

    def spy(self, *a, **k):
        seen.append([im.get_interpolation() for ax in self.figure.axes for im in ax.images
                     if getattr(im, '_lss_map', False)])
        return orig(self, *a, **k)
    monkeypatch.setattr(mplwidget.FigureCanvas, 'print_figure', spy)
    return seen


def _map(w, qapp, tmp_path):
    _select(w, qapp, tmp_path)
    w.gidJob.wait(120)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert getattr(w.gid_p, '_lss_map', False)
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget         # the map's page is the one shown (#465)
    return w.gid_p


def test_fast_on_screen_smooth_when_saved(window, qapp, recorder, tmp_path, saved):
    w = window
    im = _map(w, qapp, tmp_path)
    assert im.get_interpolation() == 'nearest'                          # fast on screen, by default
    assert w.pilFrames.state()['interpolation'] == display.INTERPOLATION   # the frames: pixels (Q-IMG-8)
    fig = w.ui.pilMplWidget.canvas.fig
    fig.savefig(str(tmp_path / 'map.png'), dpi=40)
    assert saved == [['bicubic']]                                       # smooth in the saved figure...
    assert im.get_interpolation() == 'nearest'                          # ...and fast on screen after it
    assert os.path.getsize(str(tmp_path / 'map.png')) > 0
    assert recorder.exceptions == []


def test_the_preferences_apply_at_once_and_are_kept(window, qapp, recorder, tmp_path, saved):
    w = window
    im = _map(w, qapp, tmp_path)
    w.showPreferences()
    d = w.preferencesDialog
    shown = d.findChild(type(w.ui.pilAxesComboBox), 'prefMapDisplayComboBox')
    export = d.findChild(type(w.ui.pilAxesComboBox), 'prefMapExportComboBox')
    assert shown.toolTip() and export.toolTip()
    shown.setCurrentIndex(shown.findData('smooth'))
    assert im.get_interpolation() == 'bicubic' and w.prefs['map_display'] == 'smooth'
    export.setCurrentIndex(export.findData('fast'))
    w.ui.pilMplWidget.canvas.fig.savefig(str(tmp_path / 'a.png'), dpi=40)
    export.setCurrentIndex(export.findData(display.MAP_EXPORT_AS_SHOWN))
    w.ui.pilMplWidget.canvas.fig.savefig(str(tmp_path / 'b.png'), dpi=40)
    assert saved == [['nearest'], ['bicubic']]                          # pixels; then as on screen (smooth)
    assert w.prefs['map_export'] == display.MAP_EXPORT_AS_SHOWN
    shown.setCurrentIndex(shown.findData('fast'))
    export.setCurrentIndex(export.findData('smooth'))                   # back to the defaults (the prefs file is
    assert im.get_interpolation() == 'nearest'                          # the test's own)
    d.close()
    assert recorder.exceptions == []
