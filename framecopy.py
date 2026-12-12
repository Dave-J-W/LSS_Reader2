"""Tools > Compress frames to a copy… (#581), the same in the main window and in the Experiment layout window.

The work is ``lss_core.tiffpack.copy_tree``: a copy of a folder with every TIFF frame stored with Deflate and
checked, every other file copied as it is, and a manifest that lets a stopped copy carry on. This module only asks
for the two folders, runs the copy on a worker thread (``work``, a ``lss_core.progress.BackgroundTask`` function)
and words the result. The windows show the progress in their status bars, where Cancel stops the copy after the
files under way; what was copied stays, and running it again on the same two folders carries on.
"""
import os
import threading

from PyQt5.QtWidgets import QAction, QFileDialog

from lss_core import progress as progressmod
from lss_core import tiffpack

LABEL = 'Compress frames'
TEXT = 'Compress frames to a copy…'
TIP = ('Copy a folder with every TIFF frame compressed losslessly (Deflate inside the .tif, the same file name), '
       'about 3 % of a Pilatus 100K frame\'s size and 8.5 % of a 1M frame\'s. You choose the folder, then where '
       'the copy goes (not inside it). The originals stay: delete them yourself to get the space back. MCA spectra '
       'and SPEC files are copied as they are, not compressed. Every frame is read back and compared; one that '
       'fails the exact check is copied uncompressed and listed in tiffpack_manifest.csv in the copy. Cancel in '
       'the status bar stops it after the files under way; run it again on the same folders to carry on where it '
       'stopped. The summary goes to Messages.')


def make_action(parent, slot):
    """The menu action (objectName actionCompressFrames); ``slot()`` when chosen."""
    act = QAction(TEXT, parent)
    act.setObjectName('actionCompressFrames')
    act.setToolTip(TIP)
    act.setStatusTip(TIP)
    act.triggered.connect(lambda _=False: slot())
    return act


def ask_folders(parent, start=''):
    """(source, destination) chosen by the user, or None when either chooser was cancelled."""
    src = QFileDialog.getExistingDirectory(parent, 'Compress frames: the folder to copy (left unchanged)', start)
    if not src:
        return None
    dst = QFileDialog.getExistingDirectory(parent, 'Compress frames: where the copy goes (not inside the folder)',
                                           start)
    if not dst:
        return None
    return src, dst


_RUNNING = set()                    # the destinations being written now (a copy outlives a closed Experiment layout)
_LOCK = threading.Lock()


class _Stop:
    """``copy_tree``'s stop: set once the task's Cancel was pressed."""

    def __init__(self, progress):
        self.progress = progress

    def is_set(self):
        return self.progress.cancelled


def work(progress, src, dst, workers=None):
    """``copy_tree(src, dst)`` on a worker thread (no Qt): ``progress`` counts the files, and its Cancel stops the
    copy after the files under way (the Summary then says ``stopped``; nothing is raised, so what was copied is
    reported). Raises ValueError when the folders are refused, a file in ``dst`` is not a copy, or another copy
    into ``dst`` is still running (its files under way, after a Cancel or a closed window)."""
    key = os.path.normcase(os.path.realpath(dst))
    with _LOCK:
        if any(_overlap(key, k) for k in _RUNNING):
            raise ValueError('a copy into %s (or a folder inside it or around it) is still running; wait for it to '
                             'end' % dst)
        _RUNNING.add(key)
    try:
        return _work(progress, src, dst, workers)
    finally:
        with _LOCK:
            _RUNNING.discard(key)


def _overlap(a, b):
    """Whether the folders ``a`` and ``b`` (normalised) are the same or one is inside the other."""
    try:
        return os.path.commonpath([a, b]) in (a, b)
    except ValueError:                      # on different drives
        return False


def _work(progress, src, dst, workers):
    try:
        progress.start(None, 'listing the files')
    except progressmod.Cancelled:           # cancelled before it began: copy_tree stops at once (Summary.stopped)
        pass

    def step(done, total, summary):
        try:
            progress.update(done=done, total=total,
                            text='%d / %d files, %.2f GB to %.2f GB' % (done, total, summary.bytes_in / 1e9,
                                                                       summary.bytes_out / 1e9))
        except progressmod.Cancelled:       # the copy sees it through _Stop and ends after the files under way
            pass
    return tiffpack.copy_tree(src, dst, workers=workers, progress=step, stop=_Stop(progress))


def summary_text(src, dst, summary):
    """What Messages says once the copy ended."""
    return 'Compressed %s to %s.\n%s' % (src, dst, summary.text())
