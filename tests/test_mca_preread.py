"""#564: the first click on an MCA scan read its files in the window's thread (tens of seconds over a network share,
the window frozen). The window now reads the files not yet in memory on a worker thread (lss_core.mcafiles.preread,
through MainWindow.runInBackground) and builds its list from memory; a second listing of the same files reads
nothing."""
import threading

import pytest

import sweep
from lss_core import mcafiles
from lss_core import progress as progressmod
from test_pileup_note_gui import _spec


def _open(w, qapp, spec, tmp_path, elements):
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', elements)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()


@pytest.mark.parametrize('elements', [True, False])
def test_the_first_listing_reads_the_mca_files_off_the_window_s_thread(window, qapp, tmp_path, recorder,
                                                                       monkeypatch, elements):
    spec, mca = _spec(tmp_path / ('e%d' % elements), 1.0, name='p%d' % elements)
    threads = []                                                 # a new file under tmp_path: not in memory yet
    real = mcafiles.read_mca

    def spy(path, *a, **k):
        if path.endswith('_1_mca'):
            threads.append(threading.current_thread() is threading.main_thread())
        return real(path, *a, **k)
    monkeypatch.setattr(mcafiles, 'read_mca', spy)
    labels = []
    run = window.runInBackground

    def seen(label, *a, **k):
        labels.append(label)
        return run(label, *a, **k)
    monkeypatch.setattr(window, 'runInBackground', seen)
    w = window
    _open(w, qapp, spec, tmp_path, elements)
    sweep._select_scans(w, qapp, None)
    qapp.processEvents()
    assert labels.count('Reading MCA files') == 1
    assert threads and threads[0] is False                       # the first read of the file: on the worker
    assert w.ui.imageListWidget.count() == 3 and len(w.mcaData) == 3
    if elements:
        assert w.mcaElementsMulti and len(w.mcaElementSpectra) == 3
    w.mcaRebuildSpectra()                                        # listed again: from memory, no worker
    qapp.processEvents()
    assert labels.count('Reading MCA files') == 1 and w.ui.imageListWidget.count() == 3
    assert recorder.exceptions == []


def test_a_stopped_read_lists_nothing_and_says_so(window, qapp, tmp_path, recorder, monkeypatch):
    spec, _mca = _spec(tmp_path / 'stop', 1.0, name='q')

    def stopped(progress, paths, beamline='APS-15IDC', elements=False):
        raise progressmod.Cancelled()
    monkeypatch.setattr(mcafiles, 'preread', stopped)
    w = window
    _open(w, qapp, spec, tmp_path, True)
    sweep._select_scans(w, qapp, None)
    qapp.processEvents()
    assert w.ui.imageListWidget.count() == 0
    assert any('Reading the MCA files was stopped' in text for _s, _t, text in w.messages)
    assert recorder.exceptions == []
