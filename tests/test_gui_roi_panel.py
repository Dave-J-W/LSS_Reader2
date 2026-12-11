"""The ROI close-up panel in the window (F71; image_display.md §2.4 R1-R6).

Owner, 2026-11-23: a side panel, always visible beside the frame, the same
for both tabs (Q-IMG-7); one panel, the box moved to the found peak and the
old box dashed (Q-IMG-16). The numbers shown are the reduction's own sums:
Ref Patch's rows on the Pilatus tab, Analyze's R on the Reflectivity tab.
Synthetic data: scans 1 and 2, a Gaussian reflected peak (σ = 2 px)."""
import numpy as np
import pytest

import sweep
from lss_core import display, reflectivity
from TwoDDetector import TwoDDetector

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _ticks_by_hand(request):
    """The movie is stepped by hand (as in test_gui_movie.py): real ticks race on a loaded machine."""
    if 'loaded' in request.fixturenames:
        w = request.getfixturevalue('loaded')
        w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    yield


def _all_of(w, qapp, rows):
    sweep._select_scans(w, qapp, rows)
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()


def _as_ref_patch(w, i):
    """frame_row on a fresh detector, with the window's fields: Ref Patch's row of frame i."""
    d = TwoDDetector('Pilatus')
    d.errors = w.pilatus.errors
    slit = [int(v) for v in w.ui.refSlitLineEdit.text().split(',')]
    frames = list(w.selectedPilFramesNums)
    first = next(j for j in frames if w.pilScanNum[j] == w.pilScanNum[i]) == i
    row, info = reflectivity.frame_row(d, w.pilData[i], w.pilErrorData[i], w.pilMonc[i], (w.pilX[i], w.pilY[i]),
                                       w.pilFileQzs[i], slit, float(w.ui.refBGOffLineEdit.text()),
                                       str(w.ui.refBGDirComboBox.currentText()), w.pil_Dist[i], low_qz_slit=first)
    return row, info, d


def _rect(box, shape):
    """The outline of ``box`` (r0, r1, c0, c1) on the close-up, as the matplotlib Rectangle's bounds were before
    #465 plan 2: (x, y, w, h) on the extent (-0.5, columns - 0.5, -0.5, rows - 0.5), the pixels numpy sums."""
    r0, r1, c0, c1 = display.box_on_frame(box, shape)
    return (c0 - 0.5, r0 - 0.5, float(c1 - c0), float(r1 - r0))


def _shows_region(view, region):
    """``view`` ((x0, x1), (y0, y1)) is ``region`` (r0, r1, c0, c1) whole, padded along one axis only (the
    aspect lock keeps the pixels square)."""
    (x0, x1), (y0, y1) = view
    r0, r1, c0, c1 = region
    eps = 1e-6
    whole = x0 <= c0 - 0.5 + eps and x1 >= c1 - 0.5 - eps and y0 <= r0 - 0.5 + eps and y1 >= r1 - 0.5 - eps
    tight = ((abs(x0 - (c0 - 0.5)) < eps and abs(x1 - (c1 - 0.5)) < eps)
             or (abs(y0 - (r0 - 0.5)) < eps and abs(y1 - (r1 - 0.5)) < eps))
    return whole and tight


def test_the_pilatus_panel_follows_the_movie_with_ref_patchs_sums(loaded, qapp, recorder):
    w = loaded
    _all_of(w, qapp, [0])
    assert w.pilMode == 'movie' and not w.ui.pilRoiPanel.isHidden()
    frames = list(w.selectedPilFramesNums)
    for k in (0, 1, 4):
        w.pilMovieShowFrame(k)
        qapp.processEvents()
        v = w.pilRoi.view
        assert v is not None and v['frame'] == frames[k] and v['title'].startswith('S# 1 pt %d' % k)
        row, info, d = _as_ref_patch(w, frames[k])
        assert v['sums'] == tuple(d.roiParts['values']) + (row[1], row[2])            # exactly
        assert v['boxes'] == display.roi_boxes(info['slit'], info['centre'], info['bg'], 'H')
        for name, b in v['boxes']:                                                    # the pixels outlined: summed
            assert display.box_sum(d.imageData, b) in d.roiParts['values']
        # R2: the same boxes outlined on the frame (tile 0, the movie's), in its axes' coordinates
        f0 = w.pilFrames.state()['frames'][0]
        x0, x1, y0, y1 = f0['extent']
        shape = w.pilData[frames[k]].shape
        dx, dy = (x1 - x0) / shape[1], (y1 - y0) / shape[0]
        assert len(f0['boxes']) == len(v['boxes'])                                   # every one outlined
        for (name, b), box in zip(v['boxes'], f0['boxes']):
            assert box['role'] == ('signal' if name == 'signal' else 'bg') and not box['dashed']
            bx, by, bw, bh = box['rect']
            assert bx == pytest.approx(x0 + b[2] * dx)
            assert by == pytest.approx(y0 + b[0] * dy)
            assert bw == pytest.approx((b[3] - b[2]) * dx)
            assert bh == pytest.approx((b[1] - b[0]) * dy)
    assert 'net' in w.ui.pilRoiNumbersLabel.text()
    assert w.ui.pilRoiCuesLabel.text()                                                # a cue or 'no cue'
    for name in ('pilRoiLogCheckBox', 'pilRoiNumbersLabel', 'pilRoiCuesLabel', 'pilRoiCursorLabel'):
        assert getattr(w.ui, name).toolTip(), name
    assert 'P12' in w.ui.pilRoiNumbersLabel.toolTip() and 'Q-IMG-7' in w.ui.pilRoiCuesLabel.toolTip()
    assert recorder.exceptions == []


def test_the_panel_numbers_are_ref_patchs_rows(loaded, qapp, recorder):
    """Ref Patch run over both scans; each frame's close-up shows that frame's row of the patch (S, B1,
    B2, net, σ), value for value, before any join factor."""
    w = loaded
    _all_of(w, qapp, [0, 1])
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    rows = {k: np.array(v, dtype=float, copy=True) for k, v in w.scanqzframe.items()}
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    frames = list(w.selectedPilFramesNums)
    seen = {}
    for k, i in enumerate(frames):
        w.pilMovieShowFrame(k)
        s = w.pilRoi.view['sums']
        scan = int(w.pilScanNum[i])
        r = rows[scan][seen.setdefault(scan, 0)]
        seen[scan] += 1
        assert (r[1], r[2], r[3], r[4], r[5], r[6]) == (s[6], s[7], s[0], s[1], s[2], s[4])
    assert seen == {1: 9, 2: 7}
    assert recorder.exceptions == []


def test_typed_roi_fields_move_the_boxes_at_once(loaded, qapp, recorder):
    w = loaded
    _all_of(w, qapp, [0])
    w.ui.refSlitLineEdit.setText('15,7')
    w.ui.refSlitLineEdit.returnPressed.emit()
    qapp.processEvents()
    sig = dict(w.pilRoi.view['boxes'])['signal']
    assert (sig[1] - sig[0], sig[3] - sig[2]) == (7, 15)
    w.ui.refBGDirComboBox.setCurrentIndex(w.ui.refBGDirComboBox.findText('V'))
    qapp.processEvents()
    assert [n for n, _ in w.pilRoi.view['boxes']] == ['signal', 'up', 'down']
    w.ui.refSlitLineEdit.setText('abc')
    w.ui.refSlitLineEdit.returnPressed.emit()
    qapp.processEvents()
    assert w.pilRoi.view is None and w.pilFrames.state()['frames'][0]['boxes'] == []
    assert recorder.exceptions == []


def test_the_panel_is_hidden_for_frames_without_a_roi(loaded, qapp, recorder, monkeypatch):
    w = loaded
    _all_of(w, qapp, [0])
    assert not w.ui.pilRoiPanel.isHidden()
    monkeypatch.setattr(w, 'scanSeriesKind', lambda n: 'gid')                       # as if a GID series
    w.pilSetKind()
    w.pilDrawFrames()
    assert w.ui.pilRoiPanel.isHidden()
    assert w.pilFrames.state()['frames'][0]['boxes'] == []
    monkeypatch.undo()
    sweep._select_images(w, qapp, [0])                                               # one frame, summed
    w.flushPendingSelection()
    w.ui.gixSumCheckBox.setChecked(True)                                             # "Sum All": no ROI drawn
    w.pilDrawFrames()
    assert w.pilMode == 'sum' and not w.ui.pilRoiPanel.isHidden() and w.pilRoi.view is None
    assert 'Sum All' in w.pilRoi.panel.state()['message']
    assert w.pilFrames.state()['frames'][0]['boxes'] == []
    assert recorder.exceptions == []


def test_boxes_moved_by_the_peak_search_leave_dashed_ones(loaded, qapp, recorder):
    """Q-IMG-16: the box moved to the found peak, the old box dashed. Ref Patch's peakLocate starts
    from the SPEC beam position; here that is put 2 columns off the peak, which it finds again."""
    w = loaded
    _all_of(w, qapp, [0])
    i = w.selectedPilFramesNums[0]
    w.pilX[i] = w.pilX[i] + 2
    w.pilMovieShowFrame(0)
    v = w.pilRoi.view
    assert dict(v['boxes'])['signal'][2:] == (87, 108)                            # centred on column 97
    assert dict(v['old'])['signal'][2:] == (85, 106)                              # the SPEC position
    boxes = w.pilRoi.panel.state()['frames'][0]['boxes']
    shape = v['image'].shape
    assert [b['rect'] for b in boxes if b['dashed']] == [_rect(b, shape) for _, b in v['old']]    # all three
    assert [b['rect'] for b in boxes if not b['dashed']] == [_rect(b, shape) for _, b in v['boxes']]
    assert [b['role'] for b in boxes if b['dashed']] == ['signal', 'bg', 'bg']
    assert 'dashed' in w.ui.pilRoiNumbersLabel.toolTip()
    w.pilMovieShowFrame(1)                                                          # a frame where it did not move
    assert w.pilRoi.view['old'] is None and not any(b['dashed'] for b in w.pilRoi.panel.state()['frames'][0]['boxes'])
    assert recorder.exceptions == []


def test_log_is_one_setting_for_both_panels(loaded, qapp, recorder):
    w = loaded
    _all_of(w, qapp, [0])
    assert w.ui.pilRoiLogCheckBox.isChecked() and w.ui.refRoiLogCheckBox.isChecked()   # log by default (F71)
    w.ui.pilRoiLogCheckBox.setChecked(False)
    qapp.processEvents()
    assert not w.ui.refRoiLogCheckBox.isChecked() and w.pilDisplay['roi_log'] is False
    assert w.pilRoi.panel.state()['scale']['log'] is False                            # was: a Normalize norm
    assert w.pilRoi.art['axc'].get_yscale() == 'linear'
    w.ui.refRoiLogCheckBox.setChecked(True)
    assert w.ui.pilRoiLogCheckBox.isChecked() and w.pilRoi.art['axc'].get_yscale() == 'log'
    assert w.pilRoi.panel.state()['scale']['log'] is True
    assert recorder.exceptions == []


def test_the_reflectivity_tab_shows_the_same_panel_and_analyzes_r(loaded, qapp, recorder):
    """One panel (Q-IMG-16): before Analyze the boxes at the starting centre (typed here); after it,
    the numbers are R and R_Err. Analyze's peakFind keeps the centre fixed (cenfit, as coded: "Peak
    searching is dummy"), so the boxes stay and none is dashed. Before 2026-11-24 two strips with the
    box borders burned into their pixels (setROI) and a right background box drawn 2 px away from the
    one summed (image_display.md §1.5)."""
    w = loaded
    _all_of(w, qapp, [0])
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    w.ui.refCenCheckBox.setChecked(True)                      # Ref unticks it
    w.ui.refCenLineEdit.setText('100,98')                     # the box 3 px right of the peak, 2 rows low
    w.ui.refQzListWidget.clearSelection()
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    v = w.refRoi.view
    assert v is not None and v['old'] is None and dict(v['boxes'])['signal'] == (93, 104, 90, 111)
    assert 'before Analyze' in w.ui.refRoiNumbersLabel.toolTip()
    assert 'off centre' in w.ui.refRoiCuesLabel.text()        # 3 px > 25 % of the half-width (2.6 px)
    w.ui.refAnalyzePushButton.click()
    qapp.processEvents()
    v = w.refRoi.view
    s = v['sums']
    assert ('%.4e' % s[6], '%.4e' % s[7]) == (w.ui.refRLineEdit.text(), w.ui.refRErrLineEdit.text())
    assert dict(v['boxes'])['signal'] == (93, 104, 90, 111) and v['old'] is None
    state = w.refRoi.panel.state()
    assert not any(b['dashed'] for b in state['frames'][0]['boxes'])
    assert 'after Analyze' in w.ui.refRoiNumbersLabel.toolTip()
    images = [f['data'] for f in state['frames'] if f['data'] is not None]
    assert state['tiles'] == 1 and len(images) == 1             # one close-up, no burned strip
    assert np.max(images[0]) == np.max(w.pilatus.imageData)     # no border written as 100 x max
    assert w.ui.refADDataPlotWidget.isAncestorOf(w.refRoi.panel)          # the close-up's host keeps the name
    assert w.refRoi.panel.parentWidget().objectName() == 'refRoiSplitter'  # #585: beside its profiles in a splitter
    assert recorder.exceptions == []


def test_the_close_ups_cursor_reads_the_pixel_under_it(loaded, qapp, recorder):
    """R6: before, format_coord_ref swapped rows and columns and used the Pilatus tab's extent. A real mouse move
    over the close-up's image panel (#465 plan 2), then out of it."""
    import panelpix
    w = loaded
    w.resize(1600, 1000)
    qapp.processEvents()
    _all_of(w, qapp, [0])
    panel = w.pilRoi
    x, y = panelpix.mouse_move(panel.panel, 0, 97.0, 100.0)
    col, row = int(np.floor(x + 0.5)), int(np.floor(y + 0.5))
    assert (col, row) == (97, 100)
    img = panel.view['image']
    assert w.ui.pilRoiCursorLabel.text() == 'col 97, row 100: %.4g' % img[100, 97]
    panelpix.mouse_leave(panel.panel)
    assert w.ui.pilRoiCursorLabel.text() == ''
    assert recorder.exceptions == []


def test_the_close_up_is_the_whole_frame_on_the_image_panel(loaded, qapp, recorder):
    """#465 plan 2: the close-up is the whole frame on a one-tile image panel, on the close-up's own scale
    (display.roi_limits), square pixels, the view on the region; the boxes outlined as they were, the beam a
    white ×, the pixels above the count-rate limits tinted as on the frames (display.saturation_rgba)."""
    w = loaded
    _all_of(w, qapp, [0])
    v = w.pilRoi.view
    s = w.pilRoi.panel.state()
    f = s['frames'][0]
    img = np.asarray(v['image'], dtype=float)
    rows, cols = img.shape
    assert s['tiles'] == 1 and s['aspect'] == 'equal' and s['colorbar']
    assert f['data'].shape == img.shape and np.array_equal(f['data'], img, equal_nan=True)      # not cut
    assert f['extent'] == (-0.5, cols - 0.5, -0.5, rows - 0.5)
    lo, hi = display.safe_limits(*display.roi_limits(img, v['boxes'], v['region'], True), True)
    assert (s['scale']['log'], s['scale']['vmin'], s['scale']['vmax']) == (True, lo, hi)
    assert s['scale']['cmap'] == display.map_name(str(w.ui.pilCMapComboBox.currentText()))
    assert v['title'] in f['title'] and v['units'] in f['title']
    assert _shows_region(f['view'], v['region'])
    assert [b['rect'] for b in f['boxes']] == [_rect(b, img.shape) for _, b in v['boxes']]
    assert [b['role'] for b in f['boxes']] == ['signal', 'bg', 'bg'] and not any(b['dashed'] for b in f['boxes'])
    beam = v['beam']
    if beam is not None and -0.5 <= beam[0] <= rows - 0.5 and -0.5 <= beam[1] <= cols - 0.5:
        assert f['marks'] == [dict(x=float(beam[1]), y=float(beam[0]), symbol='x', colour='w', size=9.0)]
    else:
        assert f['marks'] == []
    # the saturation overlay from the view's masks
    soft = np.zeros(img.shape, bool)
    hard = np.zeros(img.shape, bool)
    soft[100, 95:99] = True
    hard[100, 97] = True
    w.pilRoi.show(dict(v, saturated=(soft, hard)))
    sat = w.pilRoi.panel.state()['frames'][0]['saturated']
    assert np.array_equal(sat, display.saturation_rgba(soft & ~hard, hard))
    w.pilRoi.show(dict(v, saturated=(np.zeros_like(soft), np.zeros_like(hard))))  # nothing above a limit: none
    assert w.pilRoi.panel.state()['frames'][0]['saturated'] is None
    w.pilRoi.show(dict(v, saturated=(soft[:-1], hard[:-1])))                     # another shape: none drawn
    assert w.pilRoi.panel.state()['frames'][0]['saturated'] is None
    w.pilRoi.show(dict(v, beam=(rows + 5.0, 3.0)))                               # the beam off the frame: no ×
    assert w.pilRoi.panel.state()['frames'][0]['marks'] == []
    assert recorder.exceptions == []


def test_a_message_hides_the_close_ups_colour_bar_and_the_beam_keeps_its_halo(loaded, qapp, recorder):
    """#465 plan 2 (Task 5's review): under a message the colour bar is hidden (its scale was the frame's that is
    gone) and comes back with the next frame; the beam's white × has its black halo again (as the boxes' halo, on
    the screen and in a saved file), drawn just under it."""
    from matplotlib import patheffects
    from views import image_save
    w = loaded
    _all_of(w, qapp, [0])
    v = w.pilRoi.view
    P = w.pilRoi.panel
    assert P.state()['colorbar_shown']
    w.pilRoi.show(dict(v, beam=(100.0, 97.0)))                 # the beam on the frame
    t = P._tiles[0]
    mark, halo = t.marks.points(), t.mark_halo.points()
    assert len(mark) == len(halo) == 1 and t.marks.isVisible() and t.mark_halo.isVisible()
    assert (halo[0].pos(), halo[0].symbol(), halo[0].size()) == (mark[0].pos(), mark[0].symbol(), mark[0].size())
    assert halo[0].pen().color().name() == '#000000' and mark[0].pen().color().name() == '#ffffff'
    assert halo[0].pen().widthF() == pytest.approx(display.MARK_HALO) and display.MARK_HALO > display.MARK_WIDTH
    assert mark[0].pen().widthF() == pytest.approx(display.MARK_WIDTH)
    assert t.mark_halo.zValue() < t.marks.zValue()
    fig = image_save.figure_for(P.state())                     # the saved file: the × with a black stroke
    xs = [ln for ax in fig.axes for ln in ax.lines if ln.get_marker() == 'x']
    fig.canvas.draw()
    effects = xs[0].get_path_effects() if len(xs) == 1 else []
    assert len(xs) == 1 and [type(e) for e in effects] == [patheffects.withStroke]

    def black():                                               # the near-black pixels drawn
        fig.canvas.draw()
        return int((np.asarray(fig.canvas.buffer_rgba())[..., :3] < 30).all(axis=-1).sum())
    with_halo = black()
    xs[0].set_path_effects([])
    assert with_halo > black()                                 # the stroke is drawn: black around the ×
    w.pilRoi.clear('No ROI here')
    s = P.state()
    assert s['message'] == 'No ROI here' and not s['colorbar_shown']
    assert not t.marks.isVisible() and not t.mark_halo.isVisible()
    w.pilRoi.show(v)
    s = P.state()
    assert s['message'] == '' and s['colorbar_shown'] and s['frames'][0]['data'] is not None
    assert recorder.exceptions == []


def test_the_reflectivity_close_ups_profiles_keep_their_plot_option_keys(loaded, qapp, recorder):
    """#465 plan 2 (Task 5's review): Plot options key each plot by its canvas's name and its place among the
    canvas's plots. The close-up's canvas held the image (plot 0) before its profiles until the image moved to the
    panel, which shifted the profiles' keys by one: an entry kept for the row profile ('...:2') would have landed
    nowhere and the column profile's ('...:1') on the row profile. The profiles keep keys 1 and 2."""
    import mplwidget
    w = loaded
    _all_of(w, qapp, [0])
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    w.ui.refQzListWidget.clearSelection()
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    pw = w.ui.PlotWidget
    i = next(k for k in range(pw.count()) if pw.widget(k).isAncestorOf(w.ui.refADDataPlotWidget))
    pw.setCurrentIndex(i)
    qapp.processEvents()
    key = w.plotTabKey(i)
    art = w.refRoi.art
    ids = {pid: ax for pid, _name, ax in w.plotTabAxes(key) if pid.startswith('refADDataPlotWidget:')}
    assert ids == {'refADDataPlotWidget:1': art['axc'], 'refADDataPlotWidget:2': art['axr']}
    views = dict(w.plotTabViews(i))[w.ui.refRoiCanvas]
    assert [v[0] for v in views] == ['refADDataPlotWidget:1', 'refADDataPlotWidget:2']
    # an entry kept for the row profile lands on the row profile, and not on the column profile
    opts = dict(mplwidget.PLOT_OPTION_DEFAULTS, plots={'refADDataPlotWidget:2': {'labels': {'Σ columns': 'by row'}}})
    w.setPlotOptions(key, opts)
    qapp.processEvents()
    w.ui.refRoiCanvas.draw()
    assert art['axr'].yaxis.label.get_text() == 'by row' and art['axc'].yaxis.label.get_text() == 'Σ rows'
    assert recorder.exceptions == []


def test_a_zoom_of_the_close_up_is_kept_while_its_region_stays(loaded, qapp, recorder):
    """The user's wheel zoom or pan of a close-up stays for the next frame of the movie while the region is the
    same, and gives way to the region when it changes; the Reflectivity tab's Fit shows the region again."""
    w = loaded
    _all_of(w, qapp, [0])
    roi = w.pilRoi
    v = roi.view
    r0, r1, c0, c1 = v['region']
    first = roi.panel.view_range()
    zoom = ((c0 + 2.0, c0 + 12.0), (r0 + 1.0, r0 + 6.0))
    roi.panel.user_zoom(zoom, 'box')
    kept = roi.panel.view_range()
    assert kept != first
    roi.show(dict(v))                                                            # the next frame, same region
    assert np.ravel(roi.panel.view_range()) == pytest.approx(np.ravel(kept))
    wheel = ((c0 + 3.0, c0 + 11.0), (r0 + 1.0, r0 + 5.0))
    roi.panel.user_zoom(wheel, 'wheel')                                          # a wheel's report is still pending
    turned = roi.panel.view_range()
    roi.show(dict(v))
    assert np.ravel(roi.panel.view_range()) == pytest.approx(np.ravel(turned))
    w.pilMovieShowFrame(1)                                                       # the movie's next frame
    assert w.pilRoi.view['frame'] != v['frame'] and tuple(w.pilRoi.view['region']) == tuple(v['region'])
    assert np.ravel(roi.panel.view_range()) == pytest.approx(np.ravel(turned))   # its region is the same: kept
    v = w.pilRoi.view
    r0, r1, c0, c1 = v['region']
    roi.panel.user_zoom(zoom, 'box')
    moved = (r0, r1 + 2, c0, c1)                                                 # another region: shown whole
    roi.show(dict(v, region=moved))
    assert _shows_region(roi.panel.view_range(), moved)
    # the Reflectivity tab: Fit shows the region again
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    w.ui.refQzListWidget.clearSelection()
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    ref = w.refRoi
    assert _shows_region(ref.panel.view_range(), ref.view['region'])
    ref.panel.user_zoom(((90.0, 95.0), (95.0, 99.0)), 'drag')
    assert not _shows_region(ref.panel.view_range(), ref.view['region'])
    button = w.ui.refRoiFitPushButton
    assert button.toolTip() and button.text() == 'Fit'
    button.click()
    assert _shows_region(ref.panel.view_range(), ref.view['region'])
    assert w.ui.pilRoiFitPushButton.toolTip()
    assert recorder.exceptions == []
