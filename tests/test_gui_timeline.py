"""The sample timeline tab in the main window (F83 phase 1c; owner,
2026-11-24: "Main window tab"): a view of lss_core.timeline. On the NX
school file it draws what tests/test_timeline.py measures: 15 scan bars,
the "set sh 0" line, three re-references, four aborts, the sx steps and
the four sample-height scans."""
import os

import pytest
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QWheelEvent

import timelineview

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _show(w, qapp):
    w.ui.PlotWidget.setCurrentWidget(w.timelineTab)
    qapp.processEvents()
    return w.timelineTab


@pytest.fixture
def nx(window, qapp, tmp_path):
    window.resize(1600, 1000)
    window.show()
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    return window


def test_the_tab_is_last_and_says_what_to_do_before_a_file(window, qapp, recorder):
    """Owner, 2026-11-24: "Put the timeline tab in main window, furthest to the right"."""
    pw = window.ui.PlotWidget
    assert pw.tabText(pw.count() - 1) == 'Timeline' and pw.widget(pw.count() - 1) is window.timelineTab
    tab = _show(window, qapp)
    assert 'Open a SPEC file' in tab.infoLabel.text()
    assert tab.fitButton.toolTip() and pw.tabToolTip(pw.count() - 1)
    assert recorder.exceptions == []


@needs_nx
def test_the_nx_timeline_is_drawn_when_the_tab_is_shown(nx, qapp, recorder):
    assert nx.timelineKey is None                               # nothing is read until the tab is shown
    tab = _show(nx, qapp)
    v = tab.view
    assert nx.timelineKey is not None
    assert sorted(v.items['scans']) == list(range(1, 16))
    assert sorted(v.items['heights']) == [4, 5, 10, 13]
    assert 'no reflected beam' in v.items['heights'][4].toolTip()
    assert 'µm' in v.items['heights'][10].toolTip() and 'p 3.' in v.items['heights'][10].toolTip()
    tips = [i.toolTip() for i in v.items['events']] + v.mark_tips()     # #477: the markers, rows of dots
    assert sum('new sample?' in t for t in tips) == 1
    assert sum('re-referenced by' in t for t in tips) == 3
    assert sum('aborted' in t for t in tips) == 4
    assert len(v.items['steps']) == 5 and '18 → 16' in v.items['steps'][1].toolTip()
    assert len(v.items['gaps']) == 1
    assert 'scans' in tab.infoLabel.text() and 'new sample?' in tab.infoLabel.text()
    assert '10:37:39' in [t for t in tips if 'new sample?' in t][0]      # the file's local clock
    bar = v.items['scans'][6]
    assert 'reflectivity' in bar.toolTip()
    assert bar.brush().color().name() == timelineview.KIND_COLOURS['reflectivity']
    assert v.items['scans'][4].brush().color().alpha() < 255                # aborted: paler
    key = nx.timelineKey
    nx.ui.PlotWidget.setCurrentWidget(nx.ui.specPlotTab)
    _show(nx, qapp)
    assert nx.timelineKey == key                                 # the file did not change: not read again
    assert recorder.exceptions == []


@needs_nx
def test_zoom_pan_and_fit(nx, qapp, recorder):
    v = _show(nx, qapp).view
    full = v.visible_span()
    assert full == pytest.approx(1.04 * v.span, rel=1e-3)
    centre = v.viewport().rect().center()
    ev = QWheelEvent(QPointF(centre), QPointF(v.mapToGlobal(centre)), QPoint(0, 0), QPoint(0, 240),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    v.wheelEvent(ev)
    assert v.visible_span() == pytest.approx(full / 1.25 ** 2, rel=1e-3)
    assert v.transform().m22() == 1.0                             # the time axis only
    v.fit_all()
    assert v.visible_span() == pytest.approx(full, rel=1e-3)
    v.viewport().repaint()                                       # the axis draws (drawForeground)
    assert recorder.exceptions == []


@needs_nx
def test_a_click_on_a_scan_selects_it(nx, qapp, recorder):
    v = _show(nx, qapp).view
    bar = v.items['scans'][10]
    v.centerOn(bar)
    qapp.processEvents()
    v.scanClicked.emit(10)
    qapp.processEvents()
    assert list(nx.selectedScanNums) == [10]
    assert nx.specHeightFit is not None and nx.specHeightFit.ok       # its sh fit drawn on SpecPlot
    nx.timelineScanClicked(99)                                         # not in the file: said, nothing raised
    assert any('not in the scan list' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_a_file_without_times_says_so(loaded, qapp, recorder):
    """The synthetic files have one #D for every scan and no Epoch: spans
    still get times, so the timeline draws; it never raises."""
    tab = _show(loaded, qapp)
    assert recorder.exceptions == []
    assert tab.infoLabel.text()


def test_tick_steps_are_clock_friendly():
    assert timelineview.tick_step(60) == 10
    assert timelineview.tick_step(3600) == 600
    assert timelineview.tick_step(7 * 3600) == 3600
    assert timelineview.tick_step(10 * 86400) >= 86400


@needs_nx
def test_the_sample_height_scans_are_drawn_as_thumbnails(nx, qapp, recorder):
    """Each sh scan small: its Pilatus/Monc points and, when fitted, the
    super-Gaussian; a fixed size in pixels at every zoom; a click opens it."""
    v = _show(nx, qapp).view
    th = v.items['heights']
    assert all(isinstance(t, timelineview.HeightThumb) for t in th.values())
    assert len(th[10].points) == len(nx.timelineTab.view.timeline.heights[2].x) and th[10].fit and th[10].ok
    assert th[4].points and not th[4].fit and not th[4].ok          # no beam: the points, no fit, grey
    r = th[10].mapRectToScene(th[10].boundingRect())
    v.zoom(4.0)
    assert th[10].boundingRect().width() == v.thumb[0] >= timelineview.THUMB_W    # ignores the zoom (#322: the
                                                                                    # lane's size, at least the least)
    assert th[10].data(0) == ('scan', 10)
    assert recorder.exceptions == []



@needs_nx
def test_a_new_sample_answer_is_kept_in_the_workbook_and_drawn(nx, qapp, recorder):
    v = _show(nx, qapp).view
    (event, line, label), = v.items['set_zero']
    assert label.text() == 'new sample?'
    nx.timelineAnswer(event.t, event.after_scan, 'same sample')
    (event, line, label), = nx.timelineTab.view.items['set_zero']
    assert label.text() == 'same sample' and 'Answered: same sample' in line.toolTip()
    nx.timelineAnswer(event.t, event.after_scan, 'new sample')
    (event, line, label), = nx.timelineTab.view.items['set_zero']
    assert label.text() == 'new sample'
    from lss_core import workbook
    rows = workbook.Workbook(nx.workbookPath()).results('note')
    assert [r['label'] for r in rows] == ['same sample', 'new sample'] and rows[0]['scans'] == '4'
    assert recorder.exceptions == []


@needs_nx
def test_a_note_is_added_at_a_time(nx, qapp, recorder, monkeypatch):
    from PyQt5 import QtWidgets
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getMultiLineText',
                        lambda *a, **k: ('Trough cleaned\nwith ethanol', True))
    v = _show(nx, qapp).view
    t = v.items and nx.timelineTab.view.timeline.spans[5].t0 + 10
    nx.timelineAddNote(t)
    (box,) = nx.timelineTab.view.items['notes']
    assert box.text() == 'Trough cleaned' and 'with ethanol' in box.toolTip()
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getMultiLineText', lambda *a, **k: ('', False))
    nx.timelineAddNote(t)                                        # cancelled: nothing added
    assert len(nx.timelineTab.view.items['notes']) == 1
    assert recorder.exceptions == []


@needs_nx
def test_the_right_click_menu(nx, qapp, recorder):
    from PyQt5.QtGui import QContextMenuEvent
    v = _show(nx, qapp).view
    (event, line, label), = v.items['set_zero']
    pos = v.mapFromScene(label.scenePos()) + QPoint(3, 3)
    v.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse, pos, v.mapToGlobal(pos)))
    assert [a.text() for a in v.contextMenu.actions() if a.text()] == ['A new sample', 'The same sample',
                                                                         'Add a note here…']
    got = []
    v.answerGiven.connect(lambda t, n, a: got.append((n, a)))
    v.contextMenu.actions()[1].trigger()
    assert got == [(4, 'same sample')]
    empty = v.mapFromScene(v.items['scans'][8].rect().center()) + QPoint(0, 200)
    v.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse, empty, v.mapToGlobal(empty)))
    assert [a.text() for a in v.contextMenu.actions()] == ['Add a note here…']
    assert recorder.exceptions == []


def _rows(v):
    """{row y: [(x px, width px, visible)]} of the view's crowding items, left to right."""
    m = v.transform().m11()
    rows = {}
    for it in v.crowd:
        rows.setdefault(round(it.scenePos().y()), []).append((it.scenePos().x() * m, it.boundingRect().width(),
                                                              it.isVisible()))
    return {k: sorted(r) for k, r in rows.items()}


@needs_nx
def test_labels_and_thumbnails_show_only_where_they_fit(nx, qapp, recorder):
    """#306 (the owner, 2026-12-01: "The timeline looks like garbage"): labels and thumbnails keep their pixel size,
    so on a long file they piled up. In each row only those that clear the one before are shown; zooming in brings
    them back; every sample-height scan keeps a tick; sx labels to 10 µm."""
    from timelineview import CROWD_GAP
    v = _show(nx, qapp).view
    assert v.crowd and all(r for r in _rows(v).values())
    # a pile-up of our own: twenty labels 1 s apart on one row, at the fitted (whole-day) zoom
    t = v.span / 2.0
    for k in range(20):
        v._label('new sample?', t + k, 3.0, crowd=True)
    v.declutter()
    m = v.transform().m11()
    shown = [(it.scenePos().x() * m, it.scenePos().y(), it.boundingRect().width(), it.boundingRect().height())
             for it in v.crowd if it.isVisible()]
    for i, a in enumerate(shown):                                       # no two shown items overlap, at any height
        for b in shown[i + 1:]:
            apart_x = a[0] + a[2] + CROWD_GAP <= b[0] + 1e-6 or b[0] + b[2] + CROWD_GAP <= a[0] + 1e-6
            apart_y = a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
            assert apart_x or apart_y
    pile = [it for it in v.crowd if round(it.scenePos().y()) == 3]
    hidden = sum(not it.isVisible() for it in pile)
    assert hidden >= 15                                                 # most of the pile is hidden
    v.zoom(1500.0)                                                      # in: the labels have room again
    v.centerOn(t, 50)
    assert sum(not it.isVisible() for it in pile) < hidden
    v.fit_all()
    assert sum(not it.isVisible() for it in pile) == hidden
    # every sample-height scan is ticked, thumbnail or not; sx labels short
    from PyQt5.QtWidgets import QGraphicsLineItem
    ticks = [it for it in v.scene().items() if isinstance(it, QGraphicsLineItem)
             and isinstance(it.data(0), tuple) and it.data(0)[0] == 'scan']
    assert len(ticks) == len(v.items['heights'])
    assert v.mm(24.0001) == '24.00' and v.mm(5.99994) == '6.00'
    assert recorder.exceptions == []


# ---- #322 (the owner, 2026-12-01: "Do everything you suggest"): dates, lanes to the tab's height, a legend, a drag
# along the axis to select, the time under the cursor

def _midnight_spec(tmp_path):
    """Three reflectivity-like L scans and a sample-height scan either side of midnight (Fri 14 to Sat 15 Nov
    2025, UTC), 2 s per point; the header's #E is the file's epoch, so the clock is UTC."""
    import calendar
    import time
    import numpy as np
    import synth
    cols = ['L', 'Epoch', 'Seconds', 'Monc', 'Pilatus']
    scans = []
    for n, when, day in ((1, '23:40:00', 'Fri Nov 14'), (2, '23:52:00', 'Fri Nov 14'), (3, '00:10:00', 'Sat Nov 15'),
                         (4, '00:40:00', 'Sat Nov 15')):
        q = np.linspace(0.02 * n, 0.02 * n + 0.03, 6)
        rows = np.column_stack([q, np.arange(6) * 2.0, q * 0 + 2.0, q * 0 + 1e5, q * 0 + 50.0])
        cmd = 'hklscan 0 0 0 0 %g %g 5 2' % (q[0], q[-1]) if n < 4 else 'ascan sh -0.1 0.1 5 2'
        if n == 4:
            cols4 = ['Sample_H', 'Epoch', 'Seconds', 'Monc', 'Pilatus']
            x = np.linspace(-0.1, 0.1, 6)
            rows = np.column_stack([x, np.arange(6) * 2.0, x * 0 + 2.0, x * 0 + 1e5, 50.0 + 1000 * np.exp(-x ** 2 / 0.002)])
            s = synth.spec_scan(n, 'mid', cols4, rows, command=cmd)
        else:
            s = synth.spec_scan(n, 'mid', cols, rows, command=cmd)
        scans.append(s.replace('#D Sat Nov 14 12:00:00 2026', '#D %s %s 2025' % (day, when), 1))
    epoch = calendar.timegm(time.strptime('2025-11-14 23:39:00', '%Y-%m-%d %H:%M:%S'))
    path = str(tmp_path / 'mid')
    with open(path, 'w') as f:
        f.write('#F mid\n#E %d\n#D Fri Nov 14 23:39:00 2025\n\n' % epoch + ''.join(scans))
    return path


@pytest.fixture
def midnight(window, qapp, tmp_path):
    spec = _midnight_spec(tmp_path)
    window.resize(1600, 1000)
    window.show()
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    return window


def test_the_axis_and_the_tooltips_give_the_date(midnight, qapp, recorder):
    """(a) A file crossing midnight: the axis says the date at its left and at the midnight tick; a scan's tooltip
    and the info line give the date."""
    tab = _show(midnight, qapp)
    v = tab.view
    assert sorted(v.items['scans']) == [1, 2, 3, 4]
    ticks, left = v.axis_ticks()
    assert left == 'Fri 14 Nov'
    days = [text for _x, text, is_day in ticks if is_day]
    assert days == ['Sat 15 Nov']                                  # the midnight tick, and only it
    assert all(':' in text for _x, text, is_day in ticks if not is_day)
    assert 'Sat 15 Nov 2025 00:10:00' in v.items['scans'][3].toolTip()
    assert 'Fri 14 Nov 23:40 to Sat 15 Nov' in tab.infoLabel.text()
    v.viewport().repaint()                                         # the axis draws with its dates
    assert recorder.exceptions == []


def test_the_lanes_share_out_the_tabs_height():
    """(b) The spare height goes to the thumbnail lanes most, none beyond its most; none spare: the old lanes."""
    base = {k: h for k, _l, h in timelineview.LANES}
    assert timelineview.lane_heights(0) == timelineview.LANES
    grown = {k: h for k, _l, h in timelineview.lane_heights(80)}
    n = len(timelineview.LANE_GROWTH)
    assert 80 - n < sum(grown.values()) - sum(base.values()) <= 80        # all of it, to a pixel a lane
    assert grown['height'] - base['height'] == grown['reduced'] - base['reduced'] >= 3 * (grown['sx'] - base['sx']) - 2
    assert grown['scans'] == base['scans']                                 # the scan bars keep their height
    most = {k: c for k, _w, c in timelineview.LANE_GROWTH}
    full = {k: h for k, _l, h in timelineview.lane_heights(5000)}
    assert all(full[k] - base[k] == most[k] for k in most)                 # capped; the rest stays below


@pytest.fixture
def landscape_layouts(monkeypatch):
    """The window built with its landscape layouts, whatever the test screen: the MCA tab's portrait Fit setup
    (views.fitsetup.portrait_screen, LSS_TEST_SCREEN=portrait) holds the whole window at least 876 px high, where the
    timeline's thumbnails are already at their largest. The timeline itself does not depend on the screen. Ask for it
    before ``window`` (or ``nx``), which builds the window."""
    monkeypatch.setenv('LSS_TEST_SCREEN', 'landscape')


@needs_nx
def test_a_taller_tab_gives_taller_lanes_and_bigger_thumbnails(landscape_layouts, nx, qapp, recorder):
    tab = _show(nx, qapp)
    v = tab.view
    nx.resize(1600, 700)
    qapp.processEvents()
    assert nx.height() == 700                         # small enough for the thumbnails to grow from here
    small = (v.thumb, v.total_height(), tab.laneLabels['height'].height())
    nx.resize(1600, 1300)
    qapp.processEvents()
    assert v.thumb[1] > small[0][1] and v.thumb[0] > small[0][0]
    assert v.total_height() > small[1] and tab.laneLabels['height'].height() > small[2]
    assert tab.laneLabels['height'].height() == v.lane_top('height')[1]       # the labels follow the lanes
    th = v.items['heights'][10]
    assert th.boundingRect().height() == v.thumb[1]                           # drawn again at the new size
    assert v.visible_span() == pytest.approx(1.04 * v.span, rel=1e-3)         # still fitted
    assert recorder.exceptions == []


@needs_nx
def test_the_legend_names_the_kinds_present(nx, qapp, recorder):
    """(c) One entry per kind of scan in the file, its colour and a tooltip saying what makes a scan that kind."""
    tab = _show(nx, qapp)
    kinds = {s.kind for s in tab.view.timeline.spans}
    got = set(tab.legendLabels) - {'aborted'}
    assert got == {k if k in timelineview.KIND_TIPS else 'other' for k in kinds}
    lab = tab.legendLabels['reflectivity']
    assert timelineview.KIND_COLOURS['reflectivity'] in lab.text() and 'Qz ranges' in lab.toolTip()
    assert 'aborted' in tab.legendLabels and tab.legendLabels['aborted'].toolTip()
    assert recorder.exceptions == []


def _drag(v, qapp, x0, x1, y=8):
    from PyQt5.QtGui import QMouseEvent
    from PyQt5.QtCore import QEvent
    for kind, x, button, buttons in ((QEvent.MouseButtonPress, x0, Qt.LeftButton, Qt.LeftButton),
                                     (QEvent.MouseMove, (x0 + x1) // 2, Qt.NoButton, Qt.LeftButton),
                                     (QEvent.MouseMove, x1, Qt.NoButton, Qt.LeftButton),
                                     (QEvent.MouseButtonRelease, x1, Qt.LeftButton, Qt.NoButton)):
        ev = QMouseEvent(kind, QPointF(x, y), button, buttons, Qt.NoModifier)
        {QEvent.MouseButtonPress: v.mousePressEvent, QEvent.MouseMove: v.mouseMoveEvent,
         QEvent.MouseButtonRelease: v.mouseReleaseEvent}[kind](ev)
    qapp.processEvents()


def test_a_drag_along_the_axis_selects_the_scans_in_it(midnight, qapp, recorder):
    """(d) Press on the time axis, drag, release: the scans running in that range are selected in the scan list as
    one action; a drag in the lanes still pans; a range with no scan says so."""
    midnight.prefs['select_whole_series'] = False
    tab = _show(midnight, qapp)
    v = tab.view
    px = lambda t: int(round(v.mapFromScene(t - v.t0, 50).x()))
    sp = {s.scan: s for s in v.timeline.spans}
    _drag(v, qapp, px(sp[2].t0 + 1), px(sp[3].t1 - 1))
    assert sorted(midnight.selectedScanNums) == [2, 3]
    assert v._band is None and v._drag is None                    # the band goes when the mouse is let go
    sel = sorted(midnight.selectedScanNums)
    _drag(v, qapp, px(sp[1].t0 + 1), px(sp[2].t1), y=v.lane_top('notes')[0] + 10)     # in a lane: a pan
    assert sorted(midnight.selectedScanNums) == sel
    gap = (sp[3].t1 + sp[4].t0) / 2.0
    _drag(v, qapp, px(gap - 30), px(gap + 30))                    # nothing runs there
    assert sorted(midnight.selectedScanNums) == sel and any('no scan in the list' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_the_time_under_the_cursor_is_read_out(midnight, qapp, recorder):
    """(e) The date, the clock and the scan running at the cursor, or the scans either side."""
    from PyQt5.QtGui import QMouseEvent
    from PyQt5.QtCore import QEvent
    tab = _show(midnight, qapp)
    v = tab.view
    sp = {s.scan: s for s in v.timeline.spans}
    assert v.describe(sp[3].t0 + 4) == 'Sat 15 Nov 2025 00:10:04 · S# 3 reflectivity'
    assert v.describe(sp[2].t1 + 60).endswith('· between S# 2 and S# 3')
    assert v.describe(sp[1].t0 - 30).endswith('before the first scan')
    assert v.describe(sp[4].t1 + 30).endswith('after the last scan')
    x = v.mapFromScene(sp[3].t0 + 4 - v.t0, 50).x()
    v.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(x, 100), Qt.NoButton, Qt.NoButton, Qt.NoModifier))
    assert tab.cursorLabel.text().startswith('Sat 15 Nov 2025 00:10') and 'S# 3' in tab.cursorLabel.text()
    v.leaveEvent(QEvent(QEvent.Leave))
    assert tab.cursorLabel.text() == ''
    assert tab.cursorLabel.toolTip()
    assert recorder.exceptions == []
