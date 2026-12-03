"""#427 (owner, 2026-12-03): which tab a selection shows.
- sh scans and reflectivity stay on the tab on show (SpecPlot after a scan is picked), never jump to Pilatus;
- a GID burn opens the GID tab, and with the GID tab on show a change of the frames keeps it;
- other kinds open the Pilatus tab, as before."""
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui


@pytest.mark.parametrize('kind,stays', [('ref', True), ('direct', True), ('burn-gid', True), ('gisaxs', False),
                                        ('other', False)])
def test_the_kinds_that_stay(kind, stays, loaded, qapp, recorder):
    w = loaded
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)
    w.pilKind = kind
    w.pilShowTab()
    assert (w.ui.PlotWidget.currentWidget() is w.ui.specPlotTab) == stays
    assert recorder.exceptions == []


def test_a_frame_change_on_the_gid_tab_keeps_it(window, qapp, recorder, tmp_path):
    w = window
    spec = synth.make_gid_burn_dataset(tmp_path / 'data', seed=5)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0])
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.gidTab
    n = w.ui.imageListWidget.count()
    sweep._select_images(w, qapp, list(range(0, n, 2)))      # fewer frames
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.gidTab
    assert recorder.exceptions == []
