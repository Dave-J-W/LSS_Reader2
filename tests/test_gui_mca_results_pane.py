"""The MCA tab as the owner asked on 2026-12-08, testing 2.1.5: column headers on the result rows, a click on a row shows
its fit in the Fit check (as the spectrum box does), the Fit check brought forward when Fit lines starts, the
integrals against energy by default, no loading window or progress left over from plotting the spectra, the
channel-width test's refusal said as information, and the spectra plot's text the size of the matplotlib tabs'.
Synthetic XFNTR spectra (synth.make_xfntr_dataset)."""
import numpy as np
import pytest
from PyQt5.QtWidgets import QProgressDialog, QApplication

import mcaresults
import sweep
import synth
from lss_core import progress as progressmod

pytestmark = pytest.mark.gui


def _open(window, qapp, tmp_path, n=None, monkeypatch=None):
    if n is not None:
        monkeypatch.setattr(synth, 'XF_QZ', np.round(np.linspace(0.012, 0.036, n), 4))
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText('5600:7200')
    return window


def test_split_row_names_the_cells():
    row = mcaresults.split_row('0.0150\t1.0620e-01\t7.8188e-04\tdI_width 2.0355e-05\tXeRay 1.0619e-01\t7.7136e-04')
    assert row == {'x': '0.0150', 'I': '1.0620e-01', 'dI': '7.8188e-04', 'dI width': '2.0355e-05',
                   'XeRay I': '1.0619e-01', 'XeRay dI': '7.7136e-04'}
    limit = mcaresults.split_row('3\t< 1.20e-03\t(95 % upper limit)\tXeRay 1.0e-04\t2.0e-04')
    assert limit['I'] == '< 1.20e-03' and limit['dI'] == '(95 % upper limit)' and 'dI width' not in limit


def test_the_result_rows_have_headers_and_energy_is_the_default_x(window, qapp, tmp_path, recorder):
    w = _open(window, qapp, tmp_path)
    lw = w.ui.mcaDataListWidget
    assert isinstance(lw, mcaresults.ResultsList) and lw.objectName() == 'mcaDataListWidget'
    assert w.ui.mcaXAxisComboBox.currentText() == 'Energy'
    w.ui.mcaXAxisComboBox.setCurrentIndex(0)                     # before any rows: quiet, nothing to show
    w.ui.mcaXAxisComboBox.setCurrentIndex(2)
    assert not any('integral data' in m for m in recorder.messages) and lw.count() == 0
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    heads = [lw.headerItem().text(c) for c in range(lw.columnCount())]
    assert heads == ['Energy (keV)', 'I', 'dI', 'dI width', 'XeRay I', 'XeRay dI'], heads
    assert all(lw.headerItem().toolTip(c) for c in range(lw.columnCount()))
    rows = w.mcaIntData
    assert lw.count() == len(rows) == len(w.selectedMcaScanNums)
    for i in range(lw.count()):                                  # the row's text as before; its cells under the heads
        text = lw.item(i).text()
        assert text.split('\t')[:3] == ['%.4f' % rows[i][2], '%.4e' % rows[i][3], '%.4e' % rows[i][4]]
        assert lw.item(i).text(1) == '%.4e' % rows[i][3] and lw.item(i).text(4) == '%.4e' % rows[i][5]
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)                     # Qz: the heading follows
    assert lw.headerItem().text(0) == 'Qz (Å⁻¹)' and lw.item(0).text(0) == '%.4f' % rows[0][1]
    lw.item(1).setSelected(True)                                 # Delete still takes the selected row
    w.ui.mcaDelPushButton.click()
    assert lw.count() == len(w.mcaIntData) == len(rows) - 1
    assert recorder.exceptions == []


def test_fit_lines_brings_the_fit_check_forward_and_a_row_click_picks_its_fit(window, qapp, tmp_path, recorder):
    w = _open(window, qapp, tmp_path)
    assert w.mcaSubTabs.currentIndex() == 0
    seen = []
    real = w.waitForTask

    def spy(task, *a, **k):     # what is on show while the fits run (#743 step 3: the Fit check comes forward with
        out = real(task, *a, **k)       # the live start's redraw, in the first passes of their wait; these fits may end
        w.mcaCheckSettle()              # before those passes, so what they would have made is made here, before the end)
        seen.append(w.mcaSubTabs.currentWidget())
        return out
    w.waitForTask = spy
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    check = w.mcaCheckPages[0]['page']                          # the Fit check (by its page: #738's Fit setup is 1)
    assert seen and seen[0] is check and w.mcaSubTabs.currentWidget() is check
    w.mcaSubTabs.setCurrentIndex(0)                              # back to the spectra, then a click on row 4
    lw = w.ui.mcaDataListWidget
    lw.rowClicked.emit(4)
    qapp.processEvents()
    e = w.mcaCheckPages[0]
    assert w.mcaSubTabs.currentWidget() is check
    assert e['pick'].value() == 5 and w.mcaCheckPicked == 4 and e['state']['picked'] == 4
    assert not w.mcaCheckTimer.isActive()                        # a pick stops Play, as the spectrum box does
    assert recorder.exceptions == []


def test_plotting_many_spectra_opens_no_window_and_leaves_nothing_tracked(window, qapp, tmp_path, recorder,
                                                                          monkeypatch):
    shown = []
    monkeypatch.setattr(QProgressDialog, 'show', lambda self: shown.append(self))
    events = []
    real = QApplication.processEvents
    monkeypatch.setattr(QApplication, 'processEvents', staticmethod(lambda *a: (events.append(1), real(*a))))
    w = _open(window, qapp, tmp_path, n=40, monkeypatch=monkeypatch)
    events.clear()
    del shown[:]                                                 # reading the SPEC file shows its own loading window
    w.updateMcaPlotData()
    assert len(w.nomMcaData) == 40 and shown == [] and events == []
    assert [p for p in progressmod.tracked() if p.label == 'Reading MCA spectra'] == []
    assert recorder.exceptions == []


def test_the_width_tests_refusal_is_information(window, qapp, tmp_path, recorder, monkeypatch):
    w = _open(window, qapp, tmp_path)
    levels = []
    real = type(w).notify

    def notify(self, text, title='Warning', level='warning', show=None):
        levels.append((str(text), level))
        return real(self, text, title, level)
    monkeypatch.setattr(type(w), 'notify', notify)
    for n in w.selectedMcaScanNums:                              # raw counts times a live-time factor, as real files
        w.mcaData[n]['Vortex'] = list(np.asarray(w.mcaData[n]['Vortex'], float) * 1.00002)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    said = [(t, lv) for t, lv in levels if 'channel-width' in t]
    assert said == [('Fit lines: ' + w.MCA_WIDTH_SKIPPED, 'info')], said
    assert recorder.exceptions == []


def test_the_spectra_plots_text_is_in_canvas_pixels(window, qapp, tmp_path, recorder):
    """A pyqtgraph font in points is drawn at the screen's logical DPI (168 at 175 % scaling, Qt's high-DPI scaling
    off), the matplotlib tabs' at 100 dpi: the spectra plot sets its text in pixels, pt x 100/72, whatever the DPI."""
    w = _open(window, qapp, tmp_path)
    from views import spectra
    panels = w.findChildren(spectra.SpectraPanel)
    assert len(panels) == 1
    view = panels[0]
    base = view._base_pt
    want = int(round(base * 100.0 / 72.0))
    bottom = view.plot.getAxis('bottom')
    assert bottom.style['tickFont'].pixelSize() == want
    assert '%dpx' % want in bottom.labelStyle.get('font-size', '')
    assert recorder.exceptions == []


def test_the_fit_lines_button_reads_stop_fitting_and_stops_it(window, qapp, tmp_path, recorder, monkeypatch):
    """Owner, 2026-12-08: "There doesn't seem to be a 'stop fitting' button anywhere". While Fit lines runs its
    button reads "Stop fitting"; a click stops the fit at its next step and leaves the rows as they were."""
    import threading
    import time
    from PyQt5.QtCore import QTimer
    from lss_core.fitcore import fluorescence
    w = _open(window, qapp, tmp_path)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    before = [list(r) for r in w.mcaIntData]

    def slow(data, options, progress=None, **k):                # 60 s of steps unless stopped
        pause = threading.Event()
        progress.start(total=600)
        for _ in range(600):
            pause.wait(0.1)
            progress.step()
    monkeypatch.setattr(fluorescence, 'fit_line_series', slow)
    seen = []

    def press():
        seen.append(w.mcaFitLinesPushButton.text())
        w.mcaFitLinesPushButton.click()
    QTimer.singleShot(400, press)
    t0 = time.perf_counter()
    w.mcaFitLinesPushButton.click()
    assert time.perf_counter() - t0 < 10
    assert seen == ["Stop fitting"] and w.mcaFitLinesPushButton.text() == 'Fit lines'
    assert any(m.startswith('Fit lines: stopped') for m in recorder.messages)
    assert [list(r) for r in w.mcaIntData] == before
    assert recorder.exceptions == []
