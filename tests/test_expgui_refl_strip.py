"""Reflectivity › Reduce & fit as the owner chose it in mockup m882rf (2026-12-25: "Strip above, always show point
details (show first point by default), make the 'compare' (simple plot) the default"): the settings in a slim strip
above the atlas, no left column; the point's frame shows the first point on arrival and keeps the point picked when
the same series is reduced again; the View box opens on Comparison; in Detail each track lane's name is inside the
lane, and the atlas's left margin is 72 px whatever the width. NX school scans 6-9 (public); the workbook goes to
tmp_path."""
import os
import time

import numpy as np
import pytest

from expgui import refl as R

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _settle(qapp, model, t=90):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        R.wait_workers(200)
        qapp.processEvents()
        if not model.running and not R._LIVE:
            break
    for _ in range(5):
        qapp.processEvents()


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """5 bootstrap replicates for the edge fits instead of 50, as test_expgui_atlas.py: the wiring is checked here."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


@pytest.fixture
def page(qapp, tmp_path):
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [('S# 6–9', [6, 7, 8, 9], 'reflectivity')])
    p = R.ReducePage(m)
    p.resize(1400, 1000)
    p.show()
    m.reduce_series([6, 7, 8, 9])
    _settle(qapp, m)
    yield p
    R.wait_workers()
    p.close()
    p.deleteLater()
    qapp.processEvents()


SETTINGS = ('reflSlitLineEdit', 'reflBgOffsetSpinBox', 'reflDirectionComboBox', 'reflQcSpinBox', 'reflQoffSpinBox',
            'reflNormCheckBox', 'reflNormSpinBox', 'reflErrorsComboBox', 'reflLowQzCheckBox',
            'reflRoiBadPixelCheckBox')
RESULT = ('reflAutoReduceCheckBox', 'reflReducePushButton', 'reflSavePushButton', 'reflStatusLabel')


# the strip's lines at a page width of 1400 px, measured for the page alone at the default font (gui man's M3
# ruling, 2026-12-25); in the layout window, whose pages take a 9 pt font, it is 2
MEASURED_LINES_1400 = 4


def _y(page, w):
    return w.mapTo(page, w.rect().topLeft()).y()


def _strip_lines(page):
    """(lines, an item's height, the gap between lines) of the strip's wrapping row."""
    from PyQt5.QtWidgets import QWidget
    lay = page.strip.findChild(QWidget, 'reflReduceStripRow').layout()
    items = [lay.itemAt(k) for k in range(lay.count()) if not lay.itemAt(k).isEmpty()]
    return len({it.geometry().y() for it in items}), max(it.geometry().height() for it in items), lay.vspacing


@needs_nx
def test_the_settings_sit_in_a_strip_above_the_atlas(page, recorder):
    from PyQt5.QtWidgets import QFrame, QGroupBox, QScrollArea, QWidget
    strip = page.findChild(QFrame, 'reflReduceStrip')
    assert strip is page.strip and strip.isVisible()
    for name in SETTINGS + RESULT:
        w = page.findChild(QWidget, name)
        assert w is not None and strip.isAncestorOf(w), name
    aw = page.atlasWidget                       # no left column: the one scroll area is the point's frame's texts
    assert [s for s in page.findChildren(QScrollArea) if not aw.isAncestorOf(s)] == []
    assert not [g.title() for g in page.findChildren(QGroupBox) if g.title()]   # no "ROI and corrections" box
    assert _y(page, strip) + strip.height() <= _y(page, aw)                 # above the atlas
    assert aw.width() > page.width() - 40                                   # which takes the width
    assert _y(page, page.status) > _y(page, page.slitEdit)                  # the status line under the row
    assert page.width() == 1400
    lines, h, gap = _strip_lines(page)                                     # slim: no more lines than measured
    assert lines <= MEASURED_LINES_1400, lines
    v = strip.layout()
    under = page.status.height() + (page.dropEffect.height() + v.spacing() if page.dropEffect.isVisible() else 0)
    m = v.contentsMargins()
    bound = (MEASURED_LINES_1400 * h + (MEASURED_LINES_1400 - 1) * gap + v.spacing() + under + m.top() + m.bottom()
             + 2 * strip.frameWidth())
    assert strip.height() <= bound, (strip.height(), bound)
    assert page.normCheck.text() == '÷ by' and page.lowCheck.text() == 'low-Qz slit'
    assert page.badCheck.text() == 'ROI bad pixels ×%d' % R.ROI_BAD_PIXEL_FACTOR
    assert recorder.exceptions == []


def test_each_short_label_keeps_its_old_name_in_the_tooltip(qapp):
    from views import addendumtip
    m = R.ReflModel()
    page = R.ReducePage(m)
    old = {page.slitEdit: 'Slit (H,V) px', page.bgSpin: 'Background offset', page.dirCombo: 'Background direction',
           page.normCheck: 'Normalise', page.normSpin: 'Normalise',
           page.lowCheck: 'low-Qz slit (height 5 at 0.02 < Qz < 0.03)',
           page.badCheck: 'ROI bad-pixel pass (factor %d)' % R.ROI_BAD_PIXEL_FACTOR}
    for w, name in old.items():
        tip = addendumtip.short_part(w.toolTip(), bool(w.property('addendum')))
        assert tip.startswith(name), (w.objectName(), tip)
        assert len(tip) <= 150 and tip.rstrip('.').count('. ') == 0, (w.objectName(), tip)
    assert page.slitEdit.property('addendum') == 'exp.ref.slit'              # the Addendum keys stay
    assert page.errCombo.property('addendum') == 'main.error-model'
    page.deleteLater()


@needs_nx
def test_the_view_opens_on_comparison_and_detail_draws_the_lanes(page, recorder):
    import atlasplot as P
    w = page.atlasWidget
    assert w.presetCombo.currentData() == 'comparison' and w.presetCombo.currentText() == 'Comparison (clutter off)'
    assert w.style == P.COMPARE
    assert not w.layerActions['joins'].isChecked() and not any(w.layerActions['track:' + k].isChecked()
                                                               for k, _ in P.TRACKS)
    assert w.errorsCombo.currentData() == P.COMPARE.errors and not w.rrfCheck.isChecked()
    assert len(w.fig.axes) == 1 and not w.picks.joins                      # the plain plot
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('detail'))       # one choice away
    assert w.style == P.DETAIL and w.layerActions['joins'].isChecked()
    assert len(w.fig.axes) >= 1 + len(P.TRACKS) and len(w.picks.joins) == 3
    assert recorder.exceptions == []


@needs_nx
def test_in_detail_each_lanes_name_is_inside_the_lane(page, recorder):
    import atlasplot as P
    from expgui import base
    w = page.atlasWidget
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('detail'))
    fig = w.fig
    lanes = [ax for ax in fig.axes[1:] if ax.get_subplotspec() is not None]
    assert all(ax.get_ylabel() == '' for ax in lanes)                      # no y label outside a lane
    texts = [t for ax in lanes for t in ax.texts if t.get_gid() == P.LANE_LABEL]
    w.canvas.draw()
    r = w.canvas.get_renderer()
    for _key, name in P.TRACKS:
        mine = [t for t in texts if t.get_text() == name]
        assert len(mine) == 1, (name, [t.get_text() for t in texts])
        t = mine[0]
        x, y = t.get_position()
        assert t.get_transform() == t.axes.transAxes and x < 0.1 and 0.5 < y <= 1        # inside, top left
        box = t.get_window_extent(r)
        inside = t.axes.get_window_extent(r)
        assert inside.x0 <= box.x0 and box.x1 <= inside.x1 and inside.y0 <= box.y0 and box.y1 <= inside.y1
        tags = [u for u in t.axes.texts if u.get_gid() == P.LANE_LABEL and u is not t]
        for u in tags:                                                  # its tag after it, never over it
            assert u.get_text().startswith('· ') and u.get_window_extent(r).x0 >= box.x1, u.get_text()
        for u in [t] + tags:
            assert u.get_fontsize() == pytest.approx(6.5) and u.get_color() == '#374151'
            assert base.title_problem(u.get_text()) == '', u.get_text()                 # each a short label
    assert fig.axes[0].get_ylabel() == 'R'                                 # the main plot keeps its label
    assert recorder.exceptions == []


def _left_px(fig):
    ratio = getattr(fig.canvas, 'device_pixel_ratio', 1) or 1
    return [ax.get_position().x0 * fig.bbox.width / ratio for ax in fig.axes if ax.get_subplotspec() is not None]


@needs_nx
def test_the_left_margin_is_72_px_after_a_draw_and_a_resize(page, qapp, recorder):
    w = page.atlasWidget
    for view in ('comparison', 'detail'):
        w.presetCombo.setCurrentIndex(w.presetCombo.findData(view))
        w.canvas.draw()
        assert all(abs(x - 72) <= 1 for x in _left_px(w.fig)), (view, _left_px(w.fig))
    width = w.fig.bbox.width
    page.resize(2400, 1000)
    for _ in range(10):
        qapp.processEvents()
    w.canvas.draw()
    assert w.fig.bbox.width > width + 200                                  # the canvas did widen
    assert all(abs(x - 72) <= 1 for x in _left_px(w.fig)), _left_px(w.fig)
    assert recorder.exceptions == []


@needs_nx
def test_a_new_series_shows_its_first_point_and_a_change_keeps_the_one_picked(page, qapp, recorder):
    m, w = page.model, page.atlasWidget
    assert w.selected == 0 and w.roi.view is not None                      # on arrival: the first point
    assert w.roi.view['title'].startswith('S# 6 point 0') and 'S# 6 point 0' in w.pointLabel.text()
    i = len(m.atlas.qz) // 2
    w.show_point(i)                                                        # the user picks one
    before = m.atlas
    page.bgSpin.setValue(0.45)                                             # a setting changed: the same series
    page.timer.stop()
    assert m.reduce()
    _settle(qapp, m)
    assert m.atlas is not before and w.atlas is m.atlas
    assert w.selected == i and ('Qz %.5f' % m.atlas.qz[i]) in w.pointLabel.text()   # shown again, from the new atlas
    m.reduce_series([6, 7])                                                # another series: its first point
    _settle(qapp, m)
    assert w.atlas is m.atlas and w.selected == 0 and 'S# 6 point 0' in w.pointLabel.text()
    assert recorder.exceptions == []


@needs_nx
def test_showing_the_first_point_reduces_and_saves_nothing(qapp, tmp_path, recorder):
    from lss_core import workbook
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [('S# 6–9', [6, 7, 8, 9], 'reflectivity')])
    m.reduce_series([6, 7, 8, 9])
    _settle(qapp, m)
    saved, atlas = m.last_saved, m.atlas
    n = len(workbook.Workbook(m.workbook_path()).results(kind='reflectivity')) if os.path.exists(
        m.workbook_path()) else 0
    page = R.ReducePage(m)                                                 # arrives on a result already made
    for _ in range(5):
        qapp.processEvents()
    w = page.atlasWidget
    assert w.selected == 0 and w.roi.view is not None
    assert not m.running and not page.timer.isActive() and m.current() and m.atlas is atlas
    assert m.last_saved == saved
    after = len(workbook.Workbook(m.workbook_path()).results(kind='reflectivity')) if os.path.exists(
        m.workbook_path()) else 0
    assert after == n
    page.deleteLater()
    assert recorder.exceptions == []


@needs_nx
def test_a_click_on_a_point_picks_it_after_the_margin_moved(page, qapp, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = page.atlasWidget
    w.canvas.draw()
    assert all(abs(x - 72) <= 1 for x in _left_px(w.fig))
    ax = w.fig.axes[0]
    a = w.atlas
    y = a.scaled(w.style.rrf)[0]
    xy = ax.transData.transform(np.column_stack([a.qz, y]))
    ok = np.isfinite(xy).all(axis=1)
    # a point with no other within the pick radius, so the click can mean only it
    far = [i for i in range(len(a.qz)) if ok[i] and np.all(np.hypot(*(xy[ok] - xy[i]).T)[
        np.arange(len(a.qz))[ok] != i] > 8)]
    assert far, 'no isolated point to click'
    i = far[len(far) // 2]
    w.show_point(0)
    MouseEvent('button_press_event', w.canvas, float(xy[i, 0]), float(xy[i, 1]), button=1)._process()
    qapp.processEvents()
    assert w.selected == i and ('Qz %.5f' % a.qz[i]) in w.pointLabel.text()
    assert recorder.exceptions == []


@needs_nx
def test_a_drop_keeps_the_point_picked_by_its_scan_and_frame(page, qapp, recorder):
    """gui man's M1 ruling: the point picked is kept as itself (its scan and frame), not its index. A drop at join 1
    takes a row out of the curve below it, so the same frame of S# 9 has another index after the reduction."""
    m, w = page.model, page.atlasWidget
    a = m.atlas
    nine = [k for k in range(len(a.qz)) if a.frames[k] and a.frames[k][0][0] == 9]
    i = nine[len(nine) // 2]
    frame = tuple(a.frames[i][0])
    w.show_point(i)
    n = len(a.qz)
    R.apply_join(m, 0, [-2], None, False)                 # S# 6's last but one point out: one row fewer
    _settle(qapp, m)
    assert m.error is None and w.atlas is m.atlas and len(m.atlas.qz) == n - 1
    k = w.selected
    assert k == i - 1 and tuple(m.atlas.frames[k][0]) == frame
    assert 'S# %d point %d' % frame in w.pointLabel.text() and w.roi.view['title'].startswith('S# %d point %d' % frame)
    assert recorder.exceptions == []


@needs_nx
def test_the_same_scans_of_another_spec_file_open_on_point_0(page, monkeypatch, recorder):
    m, w = page.model, page.atlasWidget
    w.show_point(10)
    key = w.series_key()
    monkeypatch.setattr(m, 'spec', str(m.spec) + '-another')     # the same scan numbers, another SPEC file
    assert w.series_key() != key and w.series_key()[1] == key[1]
    w.set_atlas(m.atlas)
    assert w.selected == 0
    assert recorder.exceptions == []


@needs_nx
def test_a_point_not_in_the_new_atlas_falls_back_to_point_0(page, recorder):
    from lss_core import atlas as A
    w = page.atlasWidget
    w.show_point(10)
    q = np.linspace(0.02, 0.3, 40)
    w.set_atlas(A.from_curve(q, np.exp(-30 * q), 0.02 * np.exp(-30 * q)))   # the same series, no scan 6 in it
    assert w.selected == 0
    assert recorder.exceptions == []


@needs_nx
def test_a_message_clears_the_side_and_the_point_comes_back(page, monkeypatch, recorder):
    from expgui import atlas as EA
    from lss_core import atlas as A
    m, w = page.model, page.atlasWidget
    atlas = m.atlas
    w.show_point(10)
    w.show_message('Reducing…')
    assert w.atlas is None and w.roi.view is None and w.pointLabel.text() == EA.NO_POINT
    w.set_atlas(atlas)                                     # the same series again: the point kept
    assert w.selected == 10 and w.roi.view is not None
    monkeypatch.setattr(m, 'result', None)                 # a failed reduction says so
    monkeypatch.setattr(m, 'error', ValueError('no frames'))
    page.draw_curves()
    assert w.roi.view is None and w.pointLabel.text() == EA.NO_FRAME_FAILED
    w.set_atlas(A.from_curve([], [], []))                  # an atlas with no points clears it too
    assert w.selected is None and w.roi.view is None and w.pointLabel.text() == EA.NO_FRAME_EMPTY
    assert recorder.exceptions == []


def test_the_roi_head_carries_the_old_columns_subtitle(qapp):
    from PyQt5.QtWidgets import QLabel
    page = R.ReducePage(R.ReflModel())
    head = next(lab for lab in page.strip.findChildren(QLabel) if lab.text() == '<b>ROI</b>')
    assert head.toolTip() == ('Configure the reduction and see it made at once; Experiment.reflectivity, the code of '
                              'the reader\'s Ref Patch and of scripts')
    page.deleteLater()


@needs_nx
def test_the_points_frame_side_is_readable(page, qapp, recorder):
    """Main man's request before #911 merges: the details always on show must be readable. The side takes a third
    of the width and never less than SIDE_MIN; its image has room; the image's title is one line, off the image; the
    sums, the checks and the point's numbers sit in one scroll area, word-wrapped, none cut."""
    from PyQt5.QtWidgets import QFrame, QWIDGETSIZE_MAX
    from expgui import atlas as EA
    w = page.atlasWidget
    w.show_point(len(w.atlas.qz) // 2)
    for _ in range(10):
        qapp.processEvents()
    side = w.findChild(QFrame, 'reflAtlasRoiSide')
    assert side.minimumWidth() == EA.SIDE_MIN and side.width() >= EA.SIDE_MIN
    assert w.roiImage.width() >= 400 and w.roiImage.height() >= 200, (w.roiImage.width(), w.roiImage.height())
    assert w.canvas.width() >= 760                                         # the atlas keeps its room
    for lab in (w.roiNumbers, w.roiCues, w.pointLabel):
        assert w.roiTexts.isAncestorOf(lab) and lab.wordWrap() and lab.maximumHeight() == QWIDGETSIZE_MAX
        assert lab.height() >= lab.heightForWidth(lab.width()), (lab.text(), lab.height())
    assert w.roiTexts.horizontalScrollBarPolicy() == R.Qt.ScrollBarAlwaysOff and w.roiTexts.widgetResizable()
    assert w.pointLabel.objectName() == 'reflAtlasPointLabel' and w.pointLabel.toolTip()
    # the units, off the image's title: per Monc with the absorbers in, not "as Ref Patch sums" (#961)
    assert 'the frame in counts / Monc, absorbers in' in w.pointLabel.text()
    # the title is a label of its own above the image (on the plot it set the panel's least width wider than the
    # side, and the colour bar's labels were cut): one line, over the image, nothing on the plot
    tile = w.roiImage._tiles[0]
    assert tile.title == '' and w.roiTitle.text().startswith('S# ') and '<br>' not in w.roiTitle.text()
    assert w.roiTitle.geometry().bottom() <= w.roiImage.geometry().top()
    assert recorder.exceptions == []


def _bar_labels(qapp, panel):
    """(the colour bar axis's tick labels as drawn: [(text, scene rect)], the panel's visible scene rect, the
    axis's scene rect), from the axis's own draw specs while the scene is rendered (twice, so that the axis has
    grown to its labels)."""
    from PyQt5.QtCore import QRectF
    from PyQt5.QtGui import QImage, QPainter
    glw, ax = panel.glw, panel._bar.axis
    seen = []
    draw = ax.drawPicture

    def record(p, axis_spec, tick_specs, text_specs):
        seen[:] = list(text_specs)
        return draw(p, axis_spec, tick_specs, text_specs)
    ax.drawPicture = record
    try:
        vis = glw.mapToScene(glw.viewport().rect()).boundingRect()
        for _ in range(2):
            ax.picture = None
            img = QImage(glw.viewport().size(), QImage.Format_ARGB32)
            p = QPainter(img)
            glw.scene().render(p, QRectF(img.rect()), vis)
            p.end()
            for _ in range(10):
                qapp.processEvents()
            vis = glw.mapToScene(glw.viewport().rect()).boundingRect()
    finally:
        del ax.drawPicture
    return [(text, ax.mapRectToScene(rect)) for rect, _f, text in seen], vis, ax.sceneBoundingRect()


@needs_nx
def test_the_colour_bars_tick_labels_are_whole(page, qapp, recorder):
    """The frame's colour bar stands at the side's right edge: every tick label it draws lies inside the panel's
    visible area and its own axis, at the page's font and at a larger one (16 pt, as a scaled screen's)."""
    from PyQt5.QtWidgets import QApplication
    w = page.atlasWidget
    w.show_point(len(w.atlas.qz) // 2)
    for _ in range(10):
        qapp.processEvents()
    font = QApplication.font()
    try:
        for size in (None, 16.0):
            if size is not None:
                big = QApplication.font()
                big.setPointSizeF(size)
                QApplication.setFont(big)
                w.roi._scale = None
                w.show_point(len(w.atlas.qz) // 2)
                for _ in range(10):
                    qapp.processEvents()
            labels, vis, axis = _bar_labels(qapp, w.roiImage)
            assert labels, 'no tick label drawn'
            for text, r in labels:
                assert vis.contains(r) and axis.contains(r), (size, text, r, vis, axis)
    finally:
        QApplication.setFont(font)
    assert recorder.exceptions == []


@needs_nx
def test_the_roi_panel_keeps_its_units_on_the_old_tabs(page, qapp):
    """The option is the atlas's alone: by default (the Pilatus and Reflectivity tabs) the units stay the title's
    second line and the colour bar's label; with units_on_panel=False (the atlas) neither."""
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    from PyQt5.QtWidgets import QCheckBox, QLabel
    from expgui import atlas as EA
    from roipanel import RoiPanel
    from views.image import ImagePanel
    view = EA.roi_view(page.model, 6, 0)
    assert view['units']
    log = QCheckBox()
    log.setChecked(True)
    for on in (True, False):
        panel = ImagePanel()
        roi = RoiPanel(panel, FigureCanvasQTAgg(Figure()), QLabel(), QLabel(), QLabel(), log, units_on_panel=on) \
            if not on else RoiPanel(panel, FigureCanvasQTAgg(Figure()), QLabel(), QLabel(), QLabel(), log)
        roi.show(view)
        st = panel.state()
        if on:
            assert st['frames'][0]['title'] == '%s<br>%s' % (view['title'], view['units'])
            assert st['scale']['unit'] == view['units']
            assert panel._bar.axis.fixedWidth == 45                     # pyqtgraph's bar width, as before
        else:
            assert st['frames'][0]['title'] == view['title'] and st['scale']['unit'] == ''
        panel.deleteLater()
    panel, title = ImagePanel(), QLabel()                              # the atlas's: the title in a label of its own
    panel.fit_bar_axis()
    roi = RoiPanel(panel, FigureCanvasQTAgg(Figure()), QLabel(), QLabel(), QLabel(), log, units_on_panel=False,
                   title_label=title)
    roi.show(view)
    assert panel.state()['frames'][0]['title'] == '' and title.text() == view['title']
    assert panel._bar.axis.fixedWidth is None                          # the bar's axis fits its labels
    roi.clear('gone')
    assert title.text() == ''
    panel.deleteLater()
