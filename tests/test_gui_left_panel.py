"""#295 (the owner, 2026-11-30): the left panel. "Select All" is ticked with every new scan selection (all the
frames are selected and read); the loading window opens over the selected scans, not over the middle of the
window; the background list opens 4 text rows high."""
import pytest
from PyQt5.QtCore import QRect

import sweep
import synth

pytestmark = pytest.mark.gui


def _open(w, qapp, tmp_path):
    spec = synth.make_dataset(tmp_path / 'data')
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    qapp.processEvents()


def test_select_all_is_on_for_every_new_scan_selection(window, qapp, recorder, tmp_path):
    w = window
    _open(w, qapp, tmp_path)
    box, il = w.ui.imageSelectAllCheckBox, w.ui.imageListWidget
    sweep._select_scans(w, qapp, [1])
    assert box.isChecked() and il.count() == 7
    assert len(il.selectedItems()) == 7 and len(w.selectedPilFramesNums) == 7       # all selected and read
    il.blockSignals(True)
    il.clearSelection()
    il.item(2).setSelected(True)
    il.blockSignals(False)
    w.unSelectedAllImages()                     # a click on one frame: Select All unticks, as before
    assert not box.isChecked()
    sweep._select_scans(w, qapp, [0])           # the next scan selection ticks it again
    assert box.isChecked() and len(il.selectedItems()) == il.count() == 9
    sweep._select_scans(w, qapp, [2])           # spectra too
    assert box.isChecked() and il.count() > 0 and len(il.selectedItems()) == il.count()
    assert box.toolTip()
    assert recorder.exceptions == []


def test_the_loading_window_sits_over_the_selected_scans(window, qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QProgressDialog
    w = window
    w.resize(1400, 900)
    w.show()
    qapp.processEvents()
    _open(w, qapp, tmp_path)
    sweep._select_scans(w, qapp, [1])           # reading the frames placed its window
    dialog, at = w.lastProgressPlace
    lw = w.ui.scanListWidget
    row = lw.visualItemRect(lw.item(1))
    assert at == lw.viewport().mapToGlobal(row.topLeft())
    plot = w.ui.specPlotMplWidget
    centre = plot.mapToGlobal(plot.rect().center())
    d = QProgressDialog('x', 'Abort', 0, 1)
    w.placeOverScans(d)
    assert not QRect(d.pos(), d.size()).contains(centre)        # not over the middle of the plot
    assert recorder.exceptions == []


def test_the_background_list_opens_four_rows_high(window, qapp, recorder):
    w = window
    w.resize(1400, 900)
    w.show()
    qapp.processEvents()
    bg = w.ui.backgroundListWidget
    bg.addItem('x')
    row = bg.sizeHintForRow(0)
    bg.takeItem(0)
    assert w.BACKGROUND_ROWS == 4
    assert 3.6 * row <= bg.viewport().height() <= 4.6 * row
    assert w.ui.imageListWidget.height() > bg.height()          # the frame list has the room
    assert recorder.exceptions == []


def test_the_scan_list_and_the_frame_list_share_the_sidebar(window, qapp, recorder):
    """#434 (owner, 2026-12-03): the scan list gets the most height, the frame list about as much, the background
    list a few rows; before, the frame list took all the room the background list left."""
    w = window
    w.resize(1400, 900)
    w.show()
    qapp.processEvents()
    a, b, c = (x.height() for x in (w.ui.scanListWidget, w.ui.imageListWidget, w.ui.backgroundListWidget))
    assert abs(a - b) <= max(4, 0.08 * (a + b)) and c < 0.5 * min(a, b)
    assert [w.ui.splitter.widget(k).sizePolicy().verticalStretch() for k in range(3)] == [1, 1, 0]
    assert recorder.exceptions == []


def test_live_is_on_when_a_file_opens_until_unticked(window, qapp, recorder, dataset, tmp_path, monkeypatch):
    """#434 (owner, 2026-12-03): "shouldn't 'Live' be enabled by default? If it works then it should." It works
    on a growing file (tests/test_gui_live.py); here: on at opening, and a click that unticks it is remembered."""
    monkeypatch.setenv('LSS_READER_LIVE_AT_OPEN', '1')       # on, as in the program (#439: may be off in the suite)
    w = window
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path)
    qapp.processEvents()
    assert w.liveCheckBox.isChecked() and w.liveTimer.isActive() and w.liveStamp == w.fileStamp()
    w.liveCheckBox.click()                                      # the user unticks it
    assert not w.liveCheckBox.isChecked() and w.prefs['live_on_open'] is False
    w.openSpecFile(fname=dataset)
    qapp.processEvents()
    assert not w.liveCheckBox.isChecked()
    w.liveCheckBox.click()
    assert w.prefs['live_on_open'] is True
    w.liveCheckBox.setChecked(False)                            # as live mode stopping by itself does
    assert w.prefs['live_on_open'] is True                      # not remembered
    assert recorder.exceptions == []
