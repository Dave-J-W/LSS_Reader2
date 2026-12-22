"""#430 (owner, 2026-12-03): a Qoff or Qc typed on the Reflectivity tab redraws at once. The automatic save of the
curve waits until typing pauses (MainWindow.REF_TYPED_SAVE_DELAY_MS), and the provenance line's saved state no
longer refits the edge's sQz. Measured on NX school scans 6–9 (Enter, the redraw and its events): Qoff 0.40 s →
0.07 s, Qc 1.09 s → 0.06 s."""
import threading

import numpy as np
import pytest

import sweep

pytestmark = pytest.mark.gui


def _patched(w, qapp, tmp_path):
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    qapp.processEvents()


def _versions(w):
    from lss_core import workbook
    return len([r for r in workbook.Workbook(w.workbookPath()).results(kind='reflectivity') if r['label'] == 'R'])


def test_a_typed_qoff_draws_now_and_saves_after_a_pause(loaded, qapp, recorder, tmp_path):
    w = loaded
    _patched(w, qapp, tmp_path)
    before = _versions(w)
    assert before >= 1                                      # the patch result, saved by itself
    q0 = np.array(w.RrfData)[:, 0].copy()
    for typed in ('0.0001', '0.0002'):                       # two values typed in a row
        w.ui.refQoffLineEdit.setText(typed)
        w.ui.refQoffLineEdit.returnPressed.emit()
        qapp.processEvents()
        assert np.array(w.RrfData)[:, 0] == pytest.approx(q0 + float(typed) - float(w.refQoffAuto or 0.0))
        assert w.refSaveTimer.isActive() and _versions(w) == before     # drawn, not saved yet
    w.refSaveTimer.stop()
    w.refSaveTimer.timeout.emit()                            # the pause is over
    qapp.processEvents()
    assert _versions(w) == before + 1                        # one save for the two values
    assert recorder.exceptions == []


def test_the_saved_state_needs_no_covariance(loaded, qapp, recorder, tmp_path, monkeypatch):
    w = loaded
    _patched(w, qapp, tmp_path)
    called = []
    real = w.refCovariancePayload
    monkeypatch.setattr(w, 'refCovariancePayload', lambda: called.append(1) or real())
    w.refSavedState()
    assert called == []
    assert w.refWorkbookItems()[0].get('covariance') is not None and called == [1]
    assert recorder.exceptions == []


def test_the_fit_parameters_are_made_once_for_the_same_curve(loaded, qapp, recorder, tmp_path, monkeypatch):
    from lss_core import fresnel
    w = loaded
    _patched(w, qapp, tmp_path)
    w.refRunResWait()
    calls = []
    real = fresnel.fit_edge_resolution
    run = w.REF_RUN_THREAD           # the run's median (#864, 2026-12-22) fits the run's edges on its own thread
    monkeypatch.setattr(fresnel, 'fit_edge_resolution',
                        lambda *a, **k: (threading.current_thread().name != run and calls.append(1)) or real(*a, **k))
    ref, _ = w.refCovData()
    one, two = w.refFitParameters(ref), w.refFitParameters(ref)
    assert one == two and calls == []                          # made at the patch's save, kept
    w.ui.refQcLineEdit.setText('0.0220')
    w.ui.refQcLineEdit.returnPressed.emit()
    qapp.processEvents()
    ref, _ = w.refCovData()
    w.refFitParameters(ref)
    assert len(calls) == 1                                     # a new Qc: made again, once
    assert recorder.exceptions == []
