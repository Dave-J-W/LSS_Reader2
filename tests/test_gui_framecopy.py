"""Tools > Compress frames to a copy… (#581, framecopy): the same action in the main window and in the Experiment
layout window, on lss_core.tiffpack.copy_tree. Synthetic frames only (test_tiffpack.py's writer)."""
import os
import time

import numpy as np

import framecopy
from lss_core import progress as progressmod
from views import addendumtip
from lss_core import tiffpack
from tests.test_tiffpack import tiff_bytes


def _folder(tmp_path):
    """A source folder: one int32 frame with camserver's padded header, one other file."""
    src = tmp_path / 'run'
    (src / 'pilatus').mkdir(parents=True)
    rng = np.random.default_rng(3)
    arr = rng.poisson(2.0, size=(60, 40)).astype(np.int32)
    (src / 'pilatus' / 'f_00001.tif').write_bytes(tiff_bytes(arr))
    (src / 'run.spec').write_bytes(b'#F run.spec\n#S 1 ascan\n')
    return src


def _snapshot(folder):
    return {p: open(os.path.join(r, p), 'rb').read() for r, _d, fs in os.walk(folder) for p in fs}


def test_the_tooltip_says_what_the_brief_asks():
    from lss_core import addendum
    text = addendum.cached().entries[framecopy.KEY].text       # the long text moved to the Addendum (#647)
    assert 'originals stay' in framecopy.TIP
    for words in ('originals stay', 'delete them yourself', 'MCA spectra', 'SPEC files', 'not compressed',
                  'tiffpack_manifest.csv', 'run it again'):
        assert words in text, words


def test_the_main_window_compresses_a_copy_and_says_so(window, recorder, qapp, tmp_path):
    act = window.ui.actionCompressFrames
    assert act in window.ui.menuTools.actions()
    assert act.text() == 'Compress frames to a copy…' and act.toolTip().startswith(framecopy.TIP + addendumtip.SEP)
    assert act.property('addendum') == 'main.compress-frames'          # the tooltip points to its Addendum entry
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    before = _snapshot(src)
    s = window.compressFramesToCopy(str(src), str(dst))
    assert recorder.exceptions == []
    assert (s.deflated, s.copied, s.kept, s.stopped) == (1, 1, 0, False)
    assert _snapshot(src) == before                                    # the originals stay
    out = dst / 'pilatus' / 'f_00001.tif'
    assert tiffpack.verify(str(src / 'pilatus' / 'f_00001.tif'), str(out)) == ''
    assert out.stat().st_size < (src / 'pilatus' / 'f_00001.tif').stat().st_size
    assert (dst / 'run.spec').read_bytes() == (src / 'run.spec').read_bytes()
    said = [m for m in recorder.messages if m.startswith('Compressed ')]
    assert len(said) == 1 and '1 frames compressed' in said[0]


def test_the_main_window_refuses_a_copy_inside_the_source(window, recorder, qapp, tmp_path):
    src = _folder(tmp_path)
    assert window.compressFramesToCopy(str(src), str(src / 'inside')) is None
    assert recorder.exceptions == []
    assert not (src / 'inside').exists()
    assert any('Not compressed: the destination is inside the source' in m for m in recorder.messages)


def test_the_main_window_says_a_file_it_would_overwrite(window, recorder, qapp, tmp_path):
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    dst.mkdir()
    (dst / 'run.spec').write_bytes(b'something else')
    assert window.compressFramesToCopy(str(src), str(dst)) is None
    assert recorder.exceptions == []
    assert (dst / 'run.spec').read_bytes() == b'something else'          # nothing overwritten
    assert any(m.startswith('Not compressed: run.spec already exists') for m in recorder.messages)


def test_the_folders_are_asked_for_and_a_cancelled_chooser_does_nothing(window, recorder, qapp, tmp_path,
                                                                         monkeypatch):
    from PyQt5 import QtWidgets
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    answers = iter([str(src), ''])
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getExistingDirectory', lambda *a, **k: next(answers))
    assert window.compressFramesToCopy() is None and not dst.exists()
    answers = iter([str(src), str(dst)])
    s = window.compressFramesToCopy()
    assert recorder.exceptions == [] and s.deflated == 1


def test_cancel_keeps_what_was_copied_and_says_how_to_carry_on(tmp_path):
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    p = progressmod.Progress('Compress frames')
    p.cancel()                                                         # Cancel pressed before the first file
    s = framecopy.work(p, str(src), str(dst))
    assert s.stopped and s.deflated == 0
    assert 'run it again' in s.text()
    s = framecopy.work(progressmod.Progress('Compress frames'), str(src), str(dst))     # again: carries on
    assert (s.deflated, s.copied, s.stopped) == (1, 1, False)


def _experiment_window(qapp, parent):
    from expgui import window as W
    w = W.ExperimentWindow(parent)
    w.timer.stop()
    return w


def _wait(qapp, w, t=60):
    end = time.time() + t
    while getattr(w, 'compressTask', None) is not None and time.time() < end:
        qapp.processEvents()
        time.sleep(0.02)
    qapp.processEvents()


def test_the_experiment_layout_has_the_same_action_and_reports_to_messages(window, recorder, qapp, tmp_path):
    w = _experiment_window(qapp, window)
    act = w.compressAction
    assert act.objectName() == 'actionCompressFrames' and act.toolTip().startswith(framecopy.TIP + addendumtip.SEP)
    assert act.property('addendum') == 'main.compress-frames'
    assert act in w.findChild(type(window.ui.menuTools), 'expToolsMenu').actions()
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    assert w.compress_frames(str(src), str(dst)) is not None
    assert w.compress_frames(str(src), str(dst)) is None               # one at a time
    _wait(qapp, w)
    assert recorder.exceptions == []
    assert w.compressSummary.deflated == 1
    assert any(m.startswith('Compressed ') for m in recorder.messages)            # the main window's Messages
    assert w.statusBar().currentMessage().startswith('2 files: 1 frames compressed')
    w.close()


def test_the_experiment_layout_refuses_and_says_why(window, recorder, qapp, tmp_path):
    w = _experiment_window(qapp, window)
    src = _folder(tmp_path)
    assert w.compress_frames(str(src), str(src)) is None
    assert recorder.exceptions == []
    assert w.compressMessage == 'Not compressed: the destination is the source.'
    assert any(m == w.compressMessage for m in recorder.messages)
    w.close()


def test_closing_the_experiment_layout_stops_the_copy_and_says_so(window, recorder, qapp, tmp_path, monkeypatch):
    import threading
    held = threading.Event()
    real = framecopy.work

    def slow(progress, src, dst, workers=None):
        held.wait(10)
        return real(progress, src, dst, workers)
    monkeypatch.setattr(framecopy, 'work', slow)
    w = _experiment_window(qapp, window)
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    task = w.compress_frames(str(src), str(dst))
    w.close()
    held.set()
    task.wait(30)
    assert recorder.exceptions == []
    assert task.result.stopped and task.result.deflated == 0
    assert any('stopped by closing the Experiment layout window' in m for m in recorder.messages)


def _more_frames(src, n):
    rng = np.random.default_rng(5)
    for k in range(2, n + 1):
        arr = rng.poisson(2.0, size=(60, 40)).astype(np.int32)
        (src / 'pilatus' / ('f_%05d.tif' % k)).write_bytes(tiff_bytes(arr))


def test_cancel_in_the_middle_keeps_what_was_copied_in_the_main_window(window, recorder, qapp, tmp_path,
                                                                       monkeypatch):
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    _more_frames(src, 4)
    real = tiffpack.pack_file
    calls = []

    def pack(s, d, level=tiffpack.LEVEL):
        out = real(s, d, level)
        calls.append(s)
        if len(calls) == 1:                    # Cancel pressed in the status bar after the first file:
            end = time.time() + 5              # not before the window holds the task (runInBackground registers it
            while framecopy.LABEL not in window.__dict__.get('backgroundTasks', {}) and time.time() < end:
                time.sleep(0.01)               # just after the thread starts; a fast runner reached here first)
            window.backgroundTasks[framecopy.LABEL].cancel()
        return out
    monkeypatch.setattr(tiffpack, 'pack_file', pack)
    s = window.compressFramesToCopy(str(src), str(dst), workers=1)
    assert recorder.exceptions == []
    assert s.stopped and len(calls) == 1 and s.deflated + s.copied == 1
    assert any(m.startswith('Compressed ') and 'run it again' in m for m in recorder.messages)
    monkeypatch.setattr(tiffpack, 'pack_file', real)
    s = window.compressFramesToCopy(str(src), str(dst))                 # again: the rest, the first not redone
    assert (s.skipped, s.deflated + s.copied, s.stopped) == (1, 4, False)


def _disk_full(*a, **k):
    raise OSError(28, 'No space left on device')


def test_a_disk_error_is_said_in_the_main_window(window, recorder, qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(tiffpack, 'pack_file', _disk_full)
    src = _folder(tmp_path)
    assert window.compressFramesToCopy(str(src), str(tmp_path / 'copy')) is None
    assert recorder.exceptions == []
    assert any(m.startswith('Compressing ') and 'No space left on device' in m for m in recorder.messages)


def test_a_disk_error_is_said_in_the_experiment_layout(window, recorder, qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(tiffpack, 'pack_file', _disk_full)
    w = _experiment_window(qapp, window)
    src = _folder(tmp_path)
    assert w.compress_frames(str(src), str(tmp_path / 'copy')) is not None
    _wait(qapp, w)
    assert recorder.exceptions == []
    assert 'stopped by an error' in w.compressMessage and 'No space left on device' in w.compressMessage
    assert any(m == w.compressMessage for m in recorder.messages)
    w.close()


def test_a_second_copy_into_a_folder_still_being_written_is_refused(window, recorder, qapp, tmp_path,
                                                                    monkeypatch):
    import threading
    held, inside = threading.Event(), threading.Event()
    real = tiffpack.copy_tree

    def slow(*a, **k):
        inside.set()
        held.wait(10)
        return real(*a, **k)
    monkeypatch.setattr(tiffpack, 'copy_tree', slow)
    w = _experiment_window(qapp, window)
    src, dst = _folder(tmp_path), tmp_path / 'copy'
    task = w.compress_frames(str(src), str(dst))
    assert inside.wait(10)
    w.close()                                  # the copy goes on with its files under way
    try:
        assert window.compressFramesToCopy(str(src), str(dst)) is None
        assert window.compressFramesToCopy(str(src), str(dst / 'inner')) is None      # a folder inside it too
        assert sum('a copy into' in m and 'is still running' in m for m in recorder.messages) == 2
    finally:
        held.set()
    assert task.wait(30)
    assert recorder.exceptions == []
    assert task.result.stopped                 # stopped by the close, after the files under way
