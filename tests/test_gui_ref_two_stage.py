"""Ref Patch in two stages (#374; owner, 2026-12-08: "Show the join from initial fits then keep chomping on it and
update the error bar on the plot later"). The stitched output is shown at once with the fits' own step errors
(sandwich); the bootstrap of the whole guard runs on a thread and its error bars replace them when it is done.

Invariants: the curve the window ends with, its Export and its script line give the same files (the bootstrap's);
Export waits for the bootstrap; the workbook gets one version, the bootstrap's; a new patch or Cancel keeps the fits'
own errors, and says so. The bootstrap is held behind a gate here, so that each stage can be looked at."""
import threading
import time

import numpy as np
import pytest

import sweep
from lss_core import experiment as expmod

pytestmark = pytest.mark.gui


@pytest.fixture
def gate(monkeypatch):
    """The bootstrap's output_curve waits for this event (the first stage's does not)."""
    monkeypatch.delenv('LSS_READER_STEP_ERROR', raising=False)        # the bootstrap is the default here
    ev = threading.Event()
    real = expmod.output_curve

    def held(*a, **k):
        if k.get('step_error', a[7] if len(a) > 7 else None) == 'bootstrap':
            ev.wait(60)
        return real(*a, **k)
    monkeypatch.setattr(expmod, 'output_curve', held)
    yield ev
    ev.set()


def _pump(qapp, done, timeout=60):
    pause = threading.Event()
    t0 = time.monotonic()
    while not done():
        assert time.monotonic() - t0 < timeout, 'timed out'
        qapp.processEvents()
        pause.wait(0.02)


def _patch(w, qapp, recorder, dataset, tmp_path):
    w.openSpecFile(fname=dataset)
    qapp.processEvents()
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'
    assert recorder.exceptions == []


def _mode(cd):
    return (cd.provenance or {}).get('step_error')


def _saved(w):
    return [r for r in w.openWorkbook().results(kind='reflectivity') if r['label'] == 'R']


def test_the_fits_errors_first_then_the_bootstraps(gate, window, qapp, recorder, dataset, tmp_path):
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    first = w.refOutputCD
    assert w.refBoot is not None and _mode(first) == 'sandwich'
    assert np.array_equal(np.asarray(w.refData, float), first.array())
    w.statusProgress.refresh()
    assert 'Ref Patch: error bars' in w.statusProgress.label.text()
    _pump(qapp, lambda: not w.autoSavePending)
    assert _saved(w) == []                          # the automatic save waits for the bootstrap
    gate.set()
    _pump(qapp, lambda: w.refBoot is None)
    cd = w.refOutputCD
    assert cd is not first and _mode(cd) == 'bootstrap'
    shown = np.asarray(w.refData, float)
    assert np.array_equal(shown, cd.array())
    assert not np.array_equal(shown[:, 2], first.array()[:, 2])        # the error bars changed
    assert w.ui.refDataListWidget.count() == len(shown)
    assert any("error bars are now the bootstrap's" in m for m in recorder.messages), recorder.messages
    _pump(qapp, lambda: not w.autoSavePending and _saved(w))
    assert len(_saved(w)) == 1                      # one version, the bootstrap's
    assert "step_error='bootstrap'" in w.reflectivityScript(str(tmp_path / 's'))
    assert recorder.exceptions == []


def test_export_waits_and_gives_the_scripts_files(gate, window, qapp, recorder, dataset, tmp_path):
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    pending = []
    real = w.refWaitForErrors

    def wait():
        pending.append(w.refBoot is not None)
        gate.set()
        real()
    w.refWaitForErrors = wait
    out = str(tmp_path / 'win')
    recorder.save_name = out
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    assert pending and pending[0], 'Export did not find the bootstrap under way'
    assert w.refBoot is None and _mode(w.refOutputCD) == 'bootstrap'
    line = w.reflectivityScript(str(tmp_path / 'scripted'))
    assert "step_error='bootstrap'" in line
    ns = {}
    exec(compile('from lss_core.experiment import Experiment\nexp = Experiment(%r)\n' % dataset + line,
                 'script', 'exec'), ns)
    for kind in ('ref', 'rrf'):
        with open(out + '_%s.txt' % kind, 'rb') as a, open(str(tmp_path / 'scripted') + '_%s.txt' % kind, 'rb') as b:
            assert a.read() == b.read(), kind
    assert recorder.exceptions == []


def test_a_new_patch_drops_the_bootstrap(gate, window, qapp, recorder, dataset, tmp_path):
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    first, old = w.refOutputCD, w.refBoot
    w.ui.pilRefPatchPushButton.click()              # a new patch: the old bootstrap is not used
    qapp.processEvents()
    assert w.refBoot is None
    w.uirefpatch.reject()                           # ... and that patch cancelled: the result before stays
    qapp.processEvents()
    gate.set()
    assert old['task'].wait(60)
    _pump(qapp, lambda: not w.autoSavePending)
    assert w.refOutputCD is first and _mode(first) == 'sandwich'
    assert np.array_equal(np.asarray(w.refData, float), first.array())
    assert len(_saved(w)) == 1                      # the save that waited is made, with the fits' own errors
    assert recorder.exceptions == []


def test_cancel_keeps_the_fits_errors(gate, window, qapp, recorder, dataset, tmp_path):
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    first, b = w.refOutputCD, w.refBoot
    w.statusProgress.refresh()
    w.statusProgress.cancelShown()
    _pump(qapp, lambda: w.refBoot is None)
    assert w.refOutputCD is first and _mode(first) == 'sandwich'
    assert any('bootstrap of the step errors was stopped' in m for m in recorder.messages), recorder.messages
    gate.set()
    assert b['task'].wait(60)
    _pump(qapp, lambda: not w.autoSavePending)
    assert w.refOutputCD is first
    assert recorder.exceptions == []


def test_not_applied_in_the_middle_of_other_work(gate, window, qapp, recorder, dataset, tmp_path):
    """While the window waits for other work (the Qoff proposal of the same Finish!), the bootstrap's curve waits for
    the next tick, so that the curve is not redrawn in the middle of it."""
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    first, b = w.refOutputCD, w.refBoot
    gate.set()
    assert b['task'].wait(60)
    w.waitingForTask = 1
    try:
        w.refBootPoll()
        assert w.refBoot is b and w.refOutputCD is first
    finally:
        w.waitingForTask = 0
    w.refBootPoll()
    assert w.refBoot is None and _mode(w.refOutputCD) == 'bootstrap'
    assert recorder.exceptions == []


def test_closing_waits_and_saves_the_bootstraps(gate, window, qapp, recorder, dataset, tmp_path):
    w = window
    _patch(w, qapp, recorder, dataset, tmp_path)
    assert w.refBoot is not None
    real = w.refWaitForErrors

    def wait():
        gate.set()
        real()
    w.refWaitForErrors = wait
    w.close()
    assert w.refBoot is None and _mode(w.refOutputCD) == 'bootstrap'
    from lss_core import workbook as workbookmod
    wb = workbookmod.Workbook(w.workbookPath())
    saved = [r for r in wb.results(kind='reflectivity') if r['label'] == 'R']
    assert len(saved) == 1
    assert recorder.exceptions == []
