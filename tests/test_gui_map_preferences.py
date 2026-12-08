"""#415 (owner, 2026-12-03: "Add some plotting options to the global preferences. We can display data faster and less
accurate and save data and figures using the accurate processing"): File > Preferences > Plotting chooses how the
maps (the GID map, the hit map, GISAXS) are resampled on screen (default fast: each map pixel as it is, 'nearest')
and in saved figures (default smooth: bicubic, the look before; or pixels, or as on screen). The numbers never
change; the Pilatus frames stay pixel by pixel (Q-IMG-8).

The GID map is on its image panel since #465 plan 2: on screen, the panel's resampling; saved, the map's image in
the figure Save image… writes (views.gid_result.figure_for).

NX school scans 11 + 12 (public; two Qz levels, the pinhole patch)."""
import os

import pytest

from lss_core import display
from test_gui_gid_background import NX, _select

pytestmark = [pytest.mark.gui, pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]


@pytest.fixture
def saved(monkeypatch):
    """The resampling of the map in each figure Save image… makes of the GID result."""
    from views import gid_result
    seen = []
    real = gid_result.figure_for

    def spy(state, *a, **k):
        fig = real(state, *a, **k)
        seen.append([im.get_interpolation() for ax in fig.axes for im in ax.images])
        return fig
    monkeypatch.setattr(gid_result, 'figure_for', spy)
    return seen


def _map(w, qapp, tmp_path):
    _select(w, qapp, tmp_path)
    w.gidJob.wait(120)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    P = w.pilGid.panel
    assert P.state()['frames'][0]['data'] is not None
    assert w.ui.pilStack.currentWidget() is w.ui.pilGidPage           # the map's page is the one shown (#465)
    return P


def _save(w, recorder, path):
    recorder.save_name = str(path)
    w.ui.pilSaveImagePushButton.click()
    assert os.path.getsize(str(path)) > 0


def test_fast_on_screen_smooth_when_saved(window, qapp, recorder, tmp_path, saved):
    w = window
    P = _map(w, qapp, tmp_path)
    assert P._interp['screen'] == 'nearest'                             # fast on screen, by default
    assert w.pilFrames.state()['interpolation'] == display.INTERPOLATION   # the frames: pixels (Q-IMG-8)
    _save(w, recorder, tmp_path / 'map.png')
    assert saved == [['bicubic']]                                       # smooth in the saved figure...
    assert P._interp['screen'] == 'nearest'                             # ...and fast on screen after it
    assert recorder.exceptions == []


def test_the_preferences_apply_at_once_and_are_kept(window, qapp, recorder, tmp_path, saved):
    w = window
    P = _map(w, qapp, tmp_path)
    w.showPreferences()
    d = w.preferencesDialog
    shown = d.findChild(type(w.ui.pilAxesComboBox), 'prefMapDisplayComboBox')
    export = d.findChild(type(w.ui.pilAxesComboBox), 'prefMapExportComboBox')
    assert shown.toolTip() and export.toolTip()
    shown.setCurrentIndex(shown.findData('smooth'))
    assert P._interp['screen'] == 'bicubic' and w.prefs['map_display'] == 'smooth'
    export.setCurrentIndex(export.findData('fast'))
    _save(w, recorder, tmp_path / 'a.png')
    export.setCurrentIndex(export.findData(display.MAP_EXPORT_AS_SHOWN))
    _save(w, recorder, tmp_path / 'b.png')
    assert saved == [['nearest'], ['bicubic']]                          # pixels; then as on screen (smooth)
    assert w.prefs['map_export'] == display.MAP_EXPORT_AS_SHOWN
    shown.setCurrentIndex(shown.findData('fast'))
    export.setCurrentIndex(export.findData('smooth'))                   # back to the defaults (the prefs file is
    assert P._interp['screen'] == 'nearest'                             # the test's own)
    d.close()
    assert recorder.exceptions == []
