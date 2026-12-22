"""#864 (the owner, 2026-12-22: "Add per-run median"): after a Ref Patch result the window works out, by itself and on a
thread, the median σ_Q of the Qres and Qoff joint fit over the run's edges (lss_core.qres_run), with the window's own
reduction settings; it shows it after the curve's own σ_Q, says it in Messages once, and keeps it in the workbook's
Settings (section qres_run: the SPEC file's, so a result saved before it was done is not saved again for it). Cancel
in the status bar stops it and says so. No SPEC file, no run's median."""
import threading

import numpy as np
import pytest

import sweep
from lss_core import absorbers, fresnel, qres_run as QR, workbook

pytestmark = pytest.mark.gui

RUN = 'Qz resolution of the run'


def _patched(w, qapp, tmp_path):
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    qapp.processEvents()


def _kept(w):
    """The workbook's section qres_run, as written."""
    return workbook.Workbook(w.workbookPath(), read_only=True).settings('qres_run')


def _said(recorder):
    return [m for m in recorder.messages if m.startswith(RUN)]


def test_the_sample_s_run_is_worked_out_by_itself_and_said_once(loaded, qapp, recorder, tmp_path):
    """The synthetic sample's one edge (scan 1: 4 points from 0.013 to 0.030, 2 above Qc) cannot be fitted, and the
    window says so; NX school's real edges are tests/test_qres_run.py's."""
    w = loaded
    _patched(w, qapp, tmp_path)
    w.refRunResWait()
    assert w.refRunTask is None and w.refRunResNow() is not None
    assert w.refSigmaQLabel.text().endswith('\u00b7 run \u2013')
    (line,) = _said(recorder)
    assert 'no edge read a width (1 edge of the SPEC file; 0 read no width, 0 below the floor (1e-04), 1 could not be fitted)' in line
    saved = w.refRunSettings()
    assert (saved['n_edges'], saved['n_read'], saved['n_no_width'], saved['n_not_fitted']) == (1, 0, 0, 1)
    (edge,) = saved['edges']
    assert edge['scan'] == 1 and edge['error'].startswith('not fitted') and saved['energies'] == []
    assert 'qres_run' not in w.refExportSettings()           # not a result's: no new version when it arrives
    kept = _kept(w)
    assert kept['n_edges'] == 1 and kept['edges'][0]['scan'] == 1 and kept['reduce']['slit'] == list(saved['reduce']['slit'])
    w.refRunResStart()                                      # again (the next result): the same line is not repeated
    w.refRunResWait()
    assert len(_said(recorder)) == 1
    assert recorder.exceptions == []


def _known(qc):
    lam = absorbers.HC_KEV_ANGSTROM / 10.0
    edges = [QR.EdgeWidth(n, 10.0, s, s / (4 * np.pi / lam) * 1e6, -1.6e-4, 2.0, (), True, '', 40)
             for n, s in ((3, 3.6e-4), (6, 4.0e-4), (9, 4.4e-4))]
    edges.append(QR.EdgeWidth(12, 10.0, 1e-7, 0.01, -2.7e-4, 100.0, ('sigma_q at its bound',), False, '', 11))
    return QR.RunResolution(qc, edges, QR.medians(edges))


def test_the_run_s_median_is_shown_after_the_curve_s_said_and_saved(loaded, qapp, recorder, tmp_path, monkeypatch):
    w = loaded
    seen = []
    monkeypatch.setattr(QR, 'run_resolution',
                        lambda exp, qc, reduce=None, progress=None, **k: seen.append((qc, reduce)) or _known(qc))
    _patched(w, qapp, tmp_path)
    w.refRunResWait()
    assert w.refSigmaQLabel.text().endswith('\u00b7 run 4.00e-04 1/\u00c5')   # the unit once, after the last number
    qc, reduce = seen[-1]
    assert qc == float(w.ui.refQcLineEdit.text())
    assert reduce['slit'] == tuple(int(x) for x in w.ui.refSlitLineEdit.text().split(','))     # the window's own
    assert reduce['bg_offset'] == float(w.ui.refBGOffLineEdit.text()) and reduce['errors'] is not None
    (line,) = _said(recorder)
    assert 'sigma_Q median 4.00e-04' in line and 'over 3 of 4 edges at 10.0 keV; 1 read no width' in line
    saved = w.refRunSettings()
    assert saved['n_read'] == 3 and saved['energies'][0]['sigma_q'] == 4.0e-4
    assert saved['energies'][0]['sigma_q_q1'] == pytest.approx(3.8e-4)
    assert _kept(w)['energies'][0]['sigma_q'] == 4.0e-4
    w.ui.refQcLineEdit.setText('0.0220')                    # a new Qc: the run's median is made again for it
    w.ui.refQcLineEdit.returnPressed.emit()
    qapp.processEvents()
    w.refRunResWait()
    assert seen[-1][0] == 0.022 and w.refRunSettings()['qc'] == 0.022 and _kept(w)['qc'] == 0.022
    assert recorder.exceptions == []


def test_cancel_stops_the_run_s_median_and_says_so(loaded, qapp, recorder, tmp_path, monkeypatch):
    w = loaded
    started = threading.Event()

    def slow(exp, qc, reduce=None, progress=None, **k):
        progress.start(10, 'slow')
        started.set()
        while True:
            progress.check()                                # Cancelled once the status bar's Cancel is pressed
            threading.Event().wait(0.01)
    monkeypatch.setattr(QR, 'run_resolution', slow)
    _patched(w, qapp, tmp_path)
    assert started.wait(10)
    assert w.refSigmaQLabel.text().endswith('\u00b7 run \u2026')            # under way
    w.refRunTask[1].cancel()
    w.refRunResWait()
    assert w.refRunTask is None and w.refRunResNow() is None
    assert any(m.startswith(RUN + ': stopped') for m in recorder.messages)
    assert '\u00b7 run' not in w.refSigmaQLabel.text()
    assert w.refRunSettings() is None
    assert recorder.exceptions == []


def test_closing_the_window_stops_the_run_s_median_and_nothing_follows(loaded, qapp, recorder, tmp_path, monkeypatch):
    """Closing the window while the run's median is under way stops it (main man, 2026-12-22, on #870): its thread
    was left fitting edges and its poll ticking, so Messages could speak and the workbook be written after Close. Now
    the task is cancelled, the poll stopped, nothing is said or written after, and its thread ends."""
    from PyQt5.QtGui import QCloseEvent
    w = loaded
    started = threading.Event()

    def slow(exp, qc, reduce=None, progress=None, **k):
        progress.start(10, 'slow')
        started.set()
        while True:
            progress.check()                                # Cancelled once the window closes
            threading.Event().wait(0.01)
    monkeypatch.setattr(QR, 'run_resolution', slow)
    _patched(w, qapp, tmp_path)
    assert started.wait(10)
    task = w.refRunTask[1]
    threads = [t for t in threading.enumerate() if t.name.startswith(w.REF_RUN_THREAD)]
    assert threads
    written = []
    monkeypatch.setattr(w, 'refRunWrite', lambda: written.append(1))
    said = len(recorder.messages)
    w.closeEvent(QCloseEvent())
    assert w.refRunTask is None and task.progress.cancelled and not w.refRunTimer.isActive()
    for t in threads:
        t.join(10)
    assert not any(t.is_alive() for t in threads)
    for _ in range(5):                                      # the poll's interval, five times over
        threading.Event().wait(w.REF_RUN_POLL_MS / 1000)
        qapp.processEvents()
    assert written == [] and not any(m.startswith(RUN) for m in recorder.messages[said:])
    assert recorder.exceptions == []


def test_no_spec_file_no_run_s_median(window, qapp, recorder):
    w = window
    q = np.linspace(0.012, 0.06, 60)
    w.refData = [[a, b, 0.02 * b] for a, b in zip(q, fresnel.fresnel(q, fresnel.QC_WATER) * 3e5)]
    w.refpatchindex = 1
    w.ui.refQcLineEdit.setText('%.5f' % fresnel.QC_WATER)
    w.refAutoProposeQoff()
    assert getattr(w, 'refRunTask', None) is None and w.refRunResNow() is None
    assert '\u00b7 run' not in w.refSigmaQLabel.text()
    assert recorder.exceptions == []
