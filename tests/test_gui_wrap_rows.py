"""#587: the main window fits the owner's portrait monitor (2160 px wide at 175 % scaling). Its widest rows of
controls (the Pilatus tab's tool row, the Reflectivity tab's export and display row, the Plot tab's buttons) wrap
onto more lines when the window is narrow (``flowrow``), instead of holding the window 3180 px wide."""
import os

import pytest
from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QGuiApplication

import flowrow
from mainwindow import MainWindow

pytestmark = pytest.mark.gui

NAMES = [name for _, name, _ in MainWindow.WRAP_ROWS]


def _show(w, qapp, width, height=1000):
    w.resize(width, height)
    w.show()
    for _ in range(5):
        qapp.processEvents()


def test_the_wide_rows_wrap(window, qapp, recorder):
    w = window
    assert [name for _, name, _ in MainWindow.WRAP_ROWS] == sorted(w.wrapRows, key=list(w.wrapRows).index)
    for _, name, _ in MainWindow.WRAP_ROWS:
        row = w.wrapRows[name]
        assert isinstance(row, flowrow.FlowRow) and isinstance(row.layout(), flowrow.FlowLayout)
        assert row.objectName() == name and row.layout().count() > 3
    assert w.ui.pilRefPushButton.parentWidget() is w.wrapRows['pilToolsRow']
    assert w.ui.pilHSlitLineEdit.parentWidget().parentWidget() is w.wrapRows['pilToolsRow']   # with its label
    assert recorder.exceptions == []


def _page(w, row):
    """The tab page that holds ``row``."""
    tabs, page = w.ui.PlotWidget, row
    while tabs.indexOf(page) < 0:
        page = page.parentWidget()
    return page


@pytest.mark.parametrize('name', NAMES)
def test_a_row_no_longer_holds_its_tab_wide(window, qapp, recorder, name):
    """Each row on one line is about twice as wide as its tab's least width now (Pilatus 2604 px against 1341 px at
    175 %): the row wraps instead of holding the tab, and so the window, at its one-line width."""
    w = window
    w.show()
    qapp.processEvents()
    row = w.wrapRows[name]
    one_line = row.layout().sizeHint().width()
    assert row.parentWidget().minimumSizeHint().width() < one_line
    assert _page(w, row).minimumSizeHint().width() < one_line
    assert recorder.exceptions == []


@pytest.mark.skipif(os.environ.get('LSS_TEST_SCREEN') != 'portrait' or os.environ.get('QT_QPA_PLATFORM') != 'windows',
                    reason='needs the real portrait monitor: QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait')
def test_the_window_fits_the_portrait_monitor(window, qapp, recorder):
    """On the owner's PC: the least width was 3178 px at 175 %, wider than the 2160 px portrait monitor; now 1850 px.
    (Offscreen, at another font and dpi, the widths say nothing about that monitor.)"""
    screens = [s for s in QGuiApplication.screens() if s.geometry().height() > s.geometry().width()]
    if not screens:
        pytest.skip('no portrait monitor')
    assert window.minimumSizeHint().width() <= screens[0].availableGeometry().width()
    assert recorder.exceptions == []


@pytest.mark.skipif(os.environ.get('LSS_TEST_SCREEN') != 'portrait' or os.environ.get('QT_QPA_PLATFORM') != 'windows',
                    reason='needs the real portrait monitor: QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait')
def test_the_window_fits_the_portrait_monitor_with_the_longest_sigma_q_label(window, qapp, recorder):
    """The σQ label beside Qoff's field (a box that does not wrap) grew with the run's median (#864, #870) and its
    unit: at its longest the window still fits the portrait monitor."""
    screens = [s for s in QGuiApplication.screens() if s.geometry().height() > s.geometry().width()]
    if not screens:
        pytest.skip('no portrait monitor')
    window.refSigmaQLabel.setText('\u03c3Q 3.85e-04 \u00b7 run 4.44e-04 1/\u00c5')
    window.ui.PlotWidget.setCurrentWidget(window.ui.refTab)
    for _ in range(3):
        qapp.processEvents()
    assert window.minimumSizeHint().width() <= screens[0].availableGeometry().width()
    assert recorder.exceptions == []


@pytest.mark.parametrize('name', NAMES)
def test_a_wrapped_row_shows_every_control_and_no_spare_height(window, qapp, recorder, name):
    """At the least width the row takes more lines, each control inside it and none overlapping; on a wide window
    it is one line again. Its height is what its lines need (the grid gave it 650 px of spare height once, and a
    fixed policy clipped it to one line)."""
    w = window
    row = w.wrapRows[name]
    w.ui.PlotWidget.setCurrentWidget(_page(w, row))
    least = w.minimumSizeHint().width()
    heights = {}
    for width in (least, 4000):
        _show(w, qapp, width)
        boxes = [row.layout().itemAt(k).geometry() for k in range(row.layout().count())
                 if not row.layout().itemAt(k).isEmpty()]
        inside = QRect(0, 0, row.width(), row.height())
        assert all(inside.contains(b) for b in boxes), (width, row.size(), boxes)
        assert not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
        assert row.height() == row.layout().heightForWidth(row.width())
        heights[width] = (row.height(), len({b.y() for b in boxes}))
    narrow, wide = heights[least], heights[4000]
    assert wide[1] == 1 and narrow[1] >= wide[1] and narrow[0] >= wide[0]
    if name == 'pilToolsRow':                       # the widest: it wraps at the least width on every platform
        assert narrow[1] > 1 and narrow[0] > wide[0]
    assert recorder.exceptions == []


def test_what_the_owner_placed_side_by_side_stays_on_one_line(window, qapp, recorder):
    """A label with its field; GID Patch beside the GID drop-down and its worksheet (Q-GID-1/5); the box setting
    Qoff and the fitted σ_Q beside Qoff's field (F79, #864), R_F with resolution beside R/RF; the cut axis right of
    the cut direction (F97). Not the GID drop-down with the
    HSlits field before it (an action of its own)."""
    ui = window.ui
    for names in (('label_19', 'pilHSlitLineEdit'), ('gidComboBox', 'gidPatchPushButton', 'gidWorksheetPushButton'),
                  ('pilCutDirComboBox', 'cutAxisComboBox'), ('label_17', 'pilIntRangeLineEdit'),
                  ('label_8', 'refQcLineEdit', 'refQcSubphaseToolButton'),
                  ('label_14', 'refQoffLineEdit', 'refQoffModeComboBox', 'refSigmaQLabel'),
                  ('refRRFCheckBox', 'refRrfResolutionCheckBox'),
                  ('refLegendCheckBox', 'refLegendLocComboBox'), ('plotLegendCheckBox', 'plotLegendLocComboBox')):
        boxes = {(getattr(ui, n, None) or getattr(window, n)).parentWidget() for n in names}   # GID Patch: the window's
        assert len(boxes) == 1 and not isinstance(boxes.pop(), flowrow.FlowRow), names
    assert ui.gidComboBox.parentWidget() is not ui.pilHSlitLineEdit.parentWidget()
    groups = [row.layout().itemAt(k).widget() for row in window.wrapRows.values()
              for k in range(row.layout().count()) if row.layout().itemAt(k).widget().layout() is not None]
    assert groups and all(b.objectName().endswith('Group') for b in groups)    # no name controls.md takes for a control
    assert recorder.exceptions == []


def test_a_row_on_a_hidden_tab_says_one_line(window, qapp, recorder):
    """Its width is stale while its tab is hidden (640 px at first), and the tab widget's least height is its
    tallest page's: a hidden row says one line, and its lines once shown."""
    w = window
    tabs, row = w.ui.PlotWidget, w.wrapRows['pilToolsRow']
    tabs.setCurrentWidget(w.ui.refTab)
    _show(w, qapp, w.minimumSizeHint().width())
    assert not row.isVisible() and row.sizeHint().height() == row.layout().sizeHint().height()
    tabs.setCurrentWidget(w.ui.pilatusTab)
    for _ in range(5):
        qapp.processEvents()
    assert row.isVisible() and row.height() == row.layout().heightForWidth(row.width())
    assert recorder.exceptions == []


def test_at_the_least_width_no_pane_is_squeezed_away_and_the_notes_wrap(window, qapp, recorder):
    """The narrow window #587 makes reachable: every splitter of every tab keeps each pane on show; the Dynamics and
    GID tabs' one-line notes wrap their words."""
    from PyQt5.QtWidgets import QLabel, QSplitter
    w = window
    _show(w, qapp, w.minimumSizeHint().width())
    tabs = w.ui.PlotWidget
    for k in range(tabs.count()):
        tabs.setCurrentIndex(k)
        for _ in range(3):
            qapp.processEvents()
        for split in tabs.widget(k).findChildren(QSplitter):
            if not split.isVisible():
                continue
            along = (lambda s: s.width()) if split.orientation() == Qt.Horizontal else (lambda s: s.height())
            for j, n in enumerate(split.sizes()):
                pane = split.widget(j)
                if pane.isHidden():             # hidden on purpose (the close-up until a box is drawn): its size is 0;
                    assert not split.childrenCollapsible(), split.objectName()   # never one Qt collapsed itself
                    continue
                assert n >= max(along(pane.minimumSizeHint()), 1), (tabs.tabText(k), split.objectName(), j,
                                                                     split.sizes())
    notes = [l for l in w.findChildren(QLabel) if l.objectName() in ('dynamicsInfoLabel', 'gidInfoLabel')]
    assert len(notes) == 2 and all(l.wordWrap() for l in notes)
    assert recorder.exceptions == []
