"""#302 (the owner, 2026-11-30): the GID tab and the Burn test tab.
- A static-angle GID burn's frames open the GID tab (not SpecPlot): the first and last frames, the band of Qz
  summed, the fits of their line cuts that the burn test uses; the band is set there.
- Burn test (on the GID tab or the Pilatus tab) opens the Burn test tab; the points appear as each frame is fitted,
  then the trends; every frame's fit is on the "Frame fits" page; little white space between the panels.
- A setting changed while measuring starts the measurement again."""
import numpy as np
import pytest

import burnview
import sweep
import synth

pytestmark = pytest.mark.gui


def _open(w, qapp, tmp_path, seed=5):
    spec = synth.make_gid_burn_dataset(tmp_path / 'data', seed=seed)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0])            # Select All: every frame read
    w.flushPendingSelection()
    qapp.processEvents()


def test_a_gid_burn_opens_the_gid_tab_with_its_frames_and_fits(window, qapp, recorder, tmp_path):
    w = window
    _open(w, qapp, tmp_path)
    tab = w.gidTab
    assert w.pilKind == 'burn-gid' and w.ui.PlotWidget.currentWidget() is tab
    st = tab.frames.state()
    titles = [f['title'] for f in st['frames']]
    assert st['tiles'] == 2 and 'first frame' in titles[0] and 'last frame' in titles[1]
    assert all(f['data'] is not None and f['ylabel'] in ('Qz (Å⁻¹)', '') for f in st['frames'])
    # #431 (owner, 2026-12-03): the first and last line cuts on one axis, each with its fit
    cut = tab.cut
    assert tab.plot.canvas.fig.axes == [cut]
    head = cut.get_title(loc='left')
    assert 'line cut' in head and 'first χ²/dof' in head and 'last χ²/dof' in head
    x0, x1 = st['frames'][0]['extent'][:2]
    assert cut.get_xlim() == pytest.approx((x0, x1))                       # one Qxy axis, the frames' extent
    assert tab.splitter.objectName() == 'gidBurnSplitter' and tab.frames.objectName() == 'gidFramesPanel'
    labels = [t.get_text() for t in cut.get_legend().get_texts()]
    assert any('first frame' in t for t in labels) and any('last frame' in t for t in labels)
    assert sum(t.startswith('fit') for t in labels) == 2
    assert st['band'] == pytest.approx(tab.band) and tab.band[0] < tab.band[1]
    assert all(f['shades'] and f['shades'][0]['orientation'] == 'vertical' for f in st['frames'])   # the window
    assert tab.autoBox.isChecked() and tab.burnButton.isEnabled() and not w.gidBurnState['typed']
    assert 'χ²/dof' in tab.statusLabel.text() and 'rows' in tab.infoLabel.text()
    assert recorder.exceptions == []


def test_the_burn_test_starts_by_itself_and_the_gid_tab_stays(window, qapp, recorder, tmp_path, monkeypatch):
    """#431 (owner, 2026-12-03): "The burn test should start processing automatically"; the GID tab stays."""
    monkeypatch.setenv('LSS_READER_GID_AUTO_BURN', '1')      # on, as in the program (#439: may be off in the suite)
    w = window
    _open(w, qapp, tmp_path)
    for _ in range(5):
        qapp.processEvents()
    assert w.burnResult is not None and not w._burnRunning
    assert w.ui.PlotWidget.currentWidget() is w.gidTab
    assert w.uipdburn.burnTrendPlotWidget.canvas.fig.axes                 # the Burn test tab is filled in
    assert recorder.exceptions == []


def test_a_band_set_on_the_gid_tab_is_measured_and_used_by_the_burn_test(window, qapp, recorder, tmp_path):
    w = window
    _open(w, qapp, tmp_path)
    tab = w.gidTab
    auto_rows = w.gidBurnState['rows']
    lo, hi = tab.band
    region = tab.frames._tiles[1].band                                   # the user drags the band on the last frame
    region.setRegion((lo, lo + 0.6 * (hi - lo)))
    region.sigRegionChangeFinished.emit(region)
    qapp.processEvents()
    st = w.gidBurnState
    assert st['typed'] and st['rows'][0] == auto_rows[0] and st['rows'][1] < auto_rows[1]
    assert not tab.autoBox.isChecked() and tab.band[1] < hi
    tab.burnButton.click()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.burnTab
    u = w.uipdburn
    assert not u.burnRowsAutoCheckBox.isChecked() and u.burnRowsLineEdit.text() == '%d:%d' % st['rows']
    assert tuple(w.burnResult.rows) == st['rows']
    assert recorder.exceptions == []


def test_the_points_come_in_as_the_fits_do(window, qapp, recorder, tmp_path, monkeypatch):
    w = window
    _open(w, qapp, tmp_path)
    seen, trends = [], []
    real_points, real_trend = burnview.LiveTrends.points, burnview.LiveTrends.trend
    monkeypatch.setattr(burnview.LiveTrends, 'points',
                        lambda self, v: (seen.append(len(v['intensity'][0])), real_points(self, v))[1])
    monkeypatch.setattr(burnview.LiveTrends, 'trend', lambda self, q, c: (trends.append(q), real_trend(self, q, c))[1])
    w.gidTab.burnButton.click()
    qapp.processEvents()
    res = w.burnResult
    n = len(res.t)
    assert seen == list(range(1, n + 1))                                 # frame by frame, as each fit came in
    assert trends == list(res.trends)
    fig = w.uipdburn.burnTrendPlotWidget.canvas.fig
    eng = fig.get_layout_engine()
    assert type(eng).__name__ == 'ConstrainedLayoutEngine' and eng.get()['h_pad'] == burnview.LIVE_HPAD
    labels = [a.get_ylabel() for a in fig.axes if a.get_ylabel()]
    assert any('\n' in t for t in labels)                                 # long labels on two lines
    page = w.uipdburn.burnFramesPage
    assert page.slider.maximum() == n - 1
    page.slider.setValue(n - 1)
    assert page.label.text() == '%d / %d' % (n, n) and 'Intensity' in page.values.text()
    assert any(l.get_label() == 'fit' for l in page.plot.canvas.fig.axes[0].lines)
    assert recorder.exceptions == []


def test_a_setting_changed_while_measuring_starts_again(window, qapp, recorder, tmp_path, monkeypatch):
    w = window
    _open(w, qapp, tmp_path)
    starts, changed = [], []
    real_start, real_points = burnview.LiveTrends.start, burnview.LiveTrends.points
    monkeypatch.setattr(burnview.LiveTrends, 'start', lambda self, *a, **k: (starts.append(1), real_start(self, *a, **k))[1])

    def points(self, v):
        real_points(self, v)
        if len(v['intensity'][0]) == 5 and not changed:
            changed.append(1)
            w.burnTrends()                     # as a changed option does, while the first run is measuring
    monkeypatch.setattr(burnview.LiveTrends, 'points', points)
    w.gidTab.burnButton.click()
    for _ in range(20):
        qapp.processEvents()
    assert changed and len(starts) == 2 and w.burnResult is not None and not w._burnRunning
    assert recorder.exceptions == []


def test_zooming_the_frames_moves_the_line_cut_with_them(window, qapp, recorder, tmp_path):
    """What sharex gave: the cut's Qxy limits follow the frames' zoom."""
    w = window
    _open(w, qapp, tmp_path)
    tab = w.gidTab
    (x0, x1), (y0, y1) = tab.frames.view_range(0)
    tab.frames.user_zoom(((x0 + 0.25 * (x1 - x0), x0 + 0.5 * (x1 - x0)), (y0, y1)))
    qapp.processEvents()
    assert tab.cut.get_xlim() == pytest.approx((x0 + 0.25 * (x1 - x0), x0 + 0.5 * (x1 - x0)))
    assert recorder.exceptions == []


def test_an_empty_gid_tab_clears_the_frames_and_the_cut(window, qapp, recorder, tmp_path):
    w = window
    _open(w, qapp, tmp_path)
    tab = w.gidTab
    tab.empty('nothing here')
    st = tab.frames.state()
    assert st['message'] == 'nothing here' and all(f['data'] is None and f['title'] == '' for f in st['frames'])
    assert st['band'] is None and tab.cut is None and not tab.burnButton.isEnabled()
    assert recorder.exceptions == []


def test_a_zoom_of_the_frames_is_kept_when_the_band_is_dragged(window, qapp, recorder, tmp_path):
    """The same frames drawn again for a new band keep the user's zoom, and the cut its Qxy; other frames are
    shown whole."""
    w = window
    _open(w, qapp, tmp_path)
    tab = w.gidTab
    (x0, x1), (y0, y1) = tab.frames.view_range(0)
    zoom = ((x0 + 0.25 * (x1 - x0), x0 + 0.5 * (x1 - x0)), (y0 + 0.1 * (y1 - y0), y0 + 0.9 * (y1 - y0)))
    tab.frames.user_zoom(zoom)
    qapp.processEvents()
    lo, hi = tab.band
    region = tab.frames._tiles[0].band
    region.setRegion((lo, lo + 0.6 * (hi - lo)))
    region.sigRegionChangeFinished.emit(region)
    qapp.processEvents()
    assert tab.band[1] < hi                                          # drawn again with the new band
    for k in range(tab.frames.tiles()):
        assert np.allclose(np.ravel(tab.frames.view_range(k)), np.ravel(zoom))
    assert tab.cut.get_xlim() == pytest.approx(zoom[0])
    tab.empty()
    _open(w, qapp, tmp_path / 'other', seed=6)                     # other frames: shown whole
    assert tab._view is None
    assert recorder.exceptions == []
