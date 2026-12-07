"""The timeline tab on a growing SPEC file (#477): what a live tick does at thousands of scans. Public data only:
NX school's 15 scans repeated (tests/test_point_times_once.long_nx, as #476 measured), files under tmp_path."""
import os

import pytest

from lss_core import timeline as timelinemod
from test_point_times_once import long_nx

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


class _CountedPeaks:
    """lss_core.timeline's ``peaks`` with its super-Gaussian fits counted (and done as before)."""

    def __init__(self, real):
        self.real, self.fitted = real, []

    def __getattr__(self, name):
        return getattr(self.real, name)

    def fit_super_gaussian(self, *a, **k):
        self.fitted.append(1)
        return self.real.fit_super_gaussian(*a, **k)


def _open(w, qapp, spec, tmp_path):
    w.resize(1600, 1000)
    w.show()
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    return w


@needs_nx
def test_a_live_tick_fits_only_the_new_height_scans(window, qapp, recorder, tmp_path, monkeypatch):
    """#476's fit_cache, wired (#477): one dict per open SPEC file, passed on every build; a file that grew is
    rebuilt with only its new height scans fitted; another file opened starts a new dict."""
    counted = _CountedPeaks(timelinemod.peaks)
    monkeypatch.setattr(timelinemod, 'peaks', counted)
    spec = long_nx(tmp_path / 'live', 2)                            # 30 scans, 8 of them height scans
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    assert len(counted.fitted) == 8 and sorted(v.items['heights']) == [4, 5, 10, 13, 19, 20, 25, 28]
    cache = window.timelineFitCache(spec)
    assert len(cache) == 8 and window.timelineFitCache(spec) is cache
    long_nx(tmp_path / 'live', 3)                                    # 15 scans more, as a live run adds them
    window.updateTimeline()
    assert len(counted.fitted) == 8 + 4                              # only the new copy's 4 height scans fitted
    assert sorted(v.items['heights'])[-4:] == [34, 35, 40, 43] and len(v.items['scans']) == 45
    assert window.timelineFitCache(spec) is cache and len(cache) == 12
    _open(window, qapp, NX, tmp_path)                                # another file: a new dict, so NX's 4 height
    window.updateTimeline()                                          # scans (the same columns as the first copy's)
    assert len(counted.fitted) == 12 + 4                             # are fitted again, not taken from the other's
    assert window.timelineFitCache(NX) is not cache and len(window.timelineFitCache(NX)) == 4
    assert recorder.exceptions == []


def _blocking_build(monkeypatch, release=None, seconds=0.25):
    """lss_core.timeline.build, recording the thread it ran on and waiting ``seconds`` (or until ``release`` is set)
    first, as a long file's build takes (the recorder makes time.sleep do nothing: an Event's wait is used)."""
    import threading
    threads = []
    real = timelinemod.build

    def build(exp, *a, **k):
        threads.append(threading.current_thread())
        (release or threading.Event()).wait(seconds)
        return real(exp, *a, **k)
    monkeypatch.setattr(timelinemod, 'build', build)
    return threads


@needs_nx
def test_the_reading_runs_on_a_worker_while_the_window_handles_events(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: the core build runs on a worker (runInBackground); the window's thread keeps handling events (a 5 ms
    timer ticks all along) and draws what the worker read once it is done."""
    import threading
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    threads = _blocking_build(monkeypatch)
    ticks = []
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start()
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)          # shown: read and drawn
    timer.stop()
    assert threads and all(t is not threading.main_thread() for t in threads)
    assert len(ticks) >= 10                                             # 0.25 s of waiting: about 50 ticks
    assert len(window.timelineTab.view.items['scans']) == 30 and window.timelineKey is not None
    assert window.TIMELINE_TASK not in window.backgroundLabels
    assert recorder.exceptions == []


@needs_nx
def test_a_live_tick_asks_for_the_timeline_after_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: a live tick does not read the timeline in its middle (the rest of the tick would run inside the wait
    for the worker); it asks for it, and the timeline follows once the tick is over. The Environment list is not
    made again by a tick (it would close it while open); its tooltips say the new counts."""
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v, box = window.timelineTab.view, window.timelineTab.envComboBox
    cleared = []
    real_clear = box.clear
    monkeypatch.setattr(box, 'clear', lambda: cleared.append(1) or real_clear())
    k = box.findData('Monc')
    assert 'in 30 scans' in box.itemData(k, 3)                          # 3: Qt.ToolTipRole
    threads = _blocking_build(monkeypatch, seconds=0.0)
    long_nx(tmp_path / 'live', 3)                                        # 15 scans more
    window.liveUpdate()
    assert threads == [] and len(v.items['scans']) == 30                 # not in the middle of the tick
    for _ in range(50):
        qapp.processEvents()
        if len(v.items['scans']) == 45:
            break
    assert len(threads) == 1 and len(v.items['scans']) == 45            # once it is over
    assert cleared == [] and 'in 45 scans' in box.itemData(box.findData('Monc'), 3)
    assert recorder.exceptions == []


@needs_nx
def test_another_file_opened_during_a_reading_is_not_drawn_over(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: the window handles events while the worker reads, so another file can be opened meanwhile: what was
    read of the first one is then dropped, not drawn over the second."""
    import threading
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    key = window.timelineKey
    long_nx(tmp_path / 'live', 3)
    release = threading.Event()
    _blocking_build(monkeypatch, release=release, seconds=20.0)

    def other():
        window.openSpecFile(fname=NX)
        window.directory = str(tmp_path)
        release.set()
    QTimer.singleShot(50, other)
    window.updateTimeline()
    assert window.specFileName == NX
    assert len(v.items['scans']) == 30 and window.timelineKey == key    # the long file's 45 scans: not drawn
    window.updateTimeline()
    assert sorted(v.items['scans']) == list(range(1, 16)) and window.timelineKey[0] == NX
    assert recorder.exceptions == []


@needs_nx
def test_cancel_leaves_the_timeline_as_it_was(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: Cancel during a reading (the status bar's button cancels the task's Progress; here that Progress
    itself, so that a task another test left tracked cannot take the click) stops it after its step: the timeline
    stays as it was drawn, and the next update reads the file again."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    key = window.timelineKey
    long_nx(tmp_path / 'live', 3)
    _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                     if p.label == window.TIMELINE_TASK and not p.finished])
    window.updateTimeline()
    assert len(v.items['scans']) == 30 and window.timelineKey == key
    window.updateTimeline()
    assert len(v.items['scans']) == 45 and window.timelineKey != key
    assert recorder.exceptions == []
