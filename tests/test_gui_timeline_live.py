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
    assert len(ticks) >= 3          # the wait handles events every 20 ms, so a 5 ms timer fires at most once per poll:
    #                                 14-15 measured in 0.25 s; 3 only needs the window to keep running (not 0)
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


def _slow_columns(monkeypatch, seconds=0.4):
    """lss_core.timeline.column_track waiting ``seconds`` first (the chosen column's read, on a worker)."""
    import threading
    real = timelinemod.column_track

    def column_track(exp, name):
        threading.Event().wait(seconds)
        return real(exp, name)
    monkeypatch.setattr(timelinemod, 'column_track', column_track)


def _settle(qapp, polls=100):
    import threading
    pause = threading.Event()
    for _ in range(polls):
        qapp.processEvents()
        pause.wait(0.005)


def _other_columns(box):
    return [box.itemData(i) for i in range(1, box.count()) if box.itemData(i) != box.currentData()]


@needs_nx
def test_two_quick_environment_changes_leave_the_lane_on_the_combos_choice(window, qapp, recorder, tmp_path,
                                                                           monkeypatch):
    """#477: the Environment column is read on a worker; a second change made while the first column is read is
    not lost: the lane ends up on the column the combo (and the saved preference) say."""
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    box, v = window.timelineTab.envComboBox, window.timelineTab.view
    a, b = _other_columns(box)[:2]
    _slow_columns(monkeypatch)
    QTimer.singleShot(100, lambda: box.setCurrentIndex(box.findData(b)))
    box.setCurrentIndex(box.findData(a))
    _settle(qapp, 200)
    assert box.currentData() == b and v.env.name == b and window.prefs.get('timeline_env') == b
    assert recorder.exceptions == []


@needs_nx
def test_a_live_tick_during_a_column_read_is_drawn_after_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: a live tick's request for the timeline made while a chosen column is read is not lost: the grown
    file is drawn once the read is over."""
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    box, v = window.timelineTab.envComboBox, window.timelineTab.view
    a = _other_columns(box)[0]
    _slow_columns(monkeypatch)

    def tick():
        long_nx(tmp_path / 'live', 3)
        window.updateSpecFile()
    QTimer.singleShot(100, tick)
    box.setCurrentIndex(box.findData(a))
    _settle(qapp, 200)
    assert len(v.items['scans']) == 45 and v.env.name == a and window.timelineAgain is None
    assert recorder.exceptions == []


@needs_nx
def test_cancel_of_a_column_read_puts_the_combo_back(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: Cancel during a column read leaves the lane as it was; the combo and the saved preference go back to
    the column the lane still shows and the preference to what it was (absent stays absent: saving '' would
    count as a chosen "Environment: none")."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    box, v = window.timelineTab.envComboBox, window.timelineTab.view
    shown = box.currentData()
    before = window.prefs.get('timeline_env')                            # nothing saved: the file has no such column
    assert before is None
    a = _other_columns(box)[0]
    _slow_columns(monkeypatch, 0.5)
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                    if p.label == window.TIMELINE_TASK and not p.finished])
    box.setCurrentIndex(box.findData(a))
    _settle(qapp, 20)
    assert box.currentData() == shown and window.prefs.get('timeline_env') == before
    assert 'timeline_env' not in window.prefs                            # not a chosen "none": a later file may pick
    assert getattr(v.env, 'name', '') == (shown or '')
    assert recorder.exceptions == []


@needs_nx
def test_the_failed_reading_of_another_file_is_not_shown_on_the_new_one(window, qapp, recorder, tmp_path,
                                                                        monkeypatch):
    """#477: a reading that fails after another file was opened is only logged: its message is not put on the new
    file's timeline and the new file's key is not cleared."""
    import threading
    import mainwindow
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    tab = window.timelineTab
    long_nx(tmp_path / 'live', 3)
    release = threading.Event()
    real = mainwindow.timelineWork
    calls = []

    def work(*a, **k):
        if not calls:
            calls.append(1)
            release.wait(20.0)
            raise RuntimeError('boom')
        return real(*a, **k)
    monkeypatch.setattr(mainwindow, 'timelineWork', work)
    messages = []
    real_message = tab.show_message
    monkeypatch.setattr(tab, 'show_message', lambda text, *a, **k: messages.append(text) or real_message(text, *a, **k))

    def other():
        window.openSpecFile(fname=NX)
        window.directory = str(tmp_path)
        release.set()
    QTimer.singleShot(50, other)
    window.updateTimeline()
    assert window.specFileName == NX and messages == []
    window.updateTimeline()
    assert messages == [] and sorted(tab.view.items['scans']) == list(range(1, 16)) and window.timelineKey[0] == NX
    assert recorder.exceptions == []


@needs_nx
def test_environment_none_is_kept_across_ticks(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: "Environment: none" is a choice and stays chosen at the next tick, even on a file that has an
    environment-like column (only no saved choice, or a column no longer in the file, takes the first such one)."""
    real = timelinemod.environment_columns
    monkeypatch.setattr(timelinemod, 'environment_columns',
                        lambda exp: [(c, k, True) for c, k, _e in real(exp)])
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    box, v = window.timelineTab.envComboBox, window.timelineTab.view
    assert box.currentData() and v.env is not None                      # nothing saved yet: the first such column
    box.setCurrentIndex(0)                                              # Environment: none
    assert window.prefs.get('timeline_env') == '' and v.env is None
    long_nx(tmp_path / 'live', 3)
    window.updateTimeline()
    assert len(v.items['scans']) == 45 and box.currentData() == '' and v.env is None
    assert recorder.exceptions == []


@needs_nx
def test_the_dose_is_worked_out_on_a_worker_and_only_new_burns_are_analysed(window, qapp, recorder, tmp_path,
                                                                           monkeypatch):
    """#477: with Dose ticked, a live tick worked the dose out in the window's thread, the burn tests analysed again
    every time (seconds: the beam's height alone fits every sample-height scan). Now on a worker, with the burns'
    scales kept for the file: a tick analyses only the burns that are new. A stand-in scale, as
    tests/test_gui_timeline_dose.py uses."""
    import threading
    asked = []

    def scale(exp, n, beam_mm, unit='photons', **kw):
        asked.append((n, threading.current_thread() is threading.main_thread()))
        return timelinemod.DoseScale(n, 1.0e13, 'intensity'), 'photons/mm2'
    monkeypatch.setattr(timelinemod, 'burn_scale', scale)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    tab.doseCheckBox.setChecked(True)
    qapp.processEvents()
    first = sorted({n for n, _main in asked})
    assert first and set(first) <= {14, 15, 29, 30} and not any(main for _n, main in asked)
    rows = len(tab.view.items['dose'])
    assert rows == len(tab.view.dose.rows) > 0
    long_nx(tmp_path / 'live', 3)                                        # 15 scans more: burns 44 and 45
    window.updateTimeline()
    again = [n for n, _main in asked[len(first):]]
    assert again and set(again) <= {44, 45} and not any(main for _n, main in asked)
    assert len(tab.view.items['dose']) == len(tab.view.dose.rows) > rows
    assert recorder.exceptions == []


@needs_nx
def test_a_timeline_asked_for_during_the_dose_is_read_after_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: the dose runs under the Timeline task; a reading asked for while it runs is not lost."""
    import threading
    release = threading.Event()
    started = threading.Event()
    real = timelinemod.dose_track

    def slow(*a, **kw):
        started.set()
        release.wait(5)
        return real(*a, **kw)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    monkeypatch.setattr(timelinemod, 'dose_track', slow)
    reads = []
    real_update = window.updateTimeline
    monkeypatch.setattr(window, 'updateTimeline', lambda force=False: (reads.append(force), real_update(force))[1])
    from PyQt5.QtCore import QTimer

    def during():
        window.updateTimeline(force=True)                                # asked for while the dose runs
        release.set()
    QTimer.singleShot(50, during)
    tab.doseCheckBox.setChecked(True)
    _settle(qapp)
    assert reads[:1] == [True] and reads.count(True) >= 2               # the request itself, then its follow-up
    assert window.TIMELINE_TASK not in window.backgroundLabels
    assert recorder.exceptions == []


def _stand_in_scale(monkeypatch, asked=None):
    def scale(exp, n, beam_mm, unit='photons', **kw):
        if asked is not None:
            asked.append((n, tuple(beam_mm)))
        return timelinemod.DoseScale(n, 1.0e13, 'intensity'), 'photons/mm2'
    monkeypatch.setattr(timelinemod, 'burn_scale', scale)


def _fake_frames(spec, scans, count=5):
    """Empty image files named as the detector's (``<spec>_SCAN-<n>_<i>.tif``) in the Experiment's image folder."""
    from lss_core.experiment import Experiment
    exp = Experiment(spec)
    for n in scans:
        folder = exp.image_folder(n)
        os.makedirs(folder, exist_ok=True)
        for i in range(count):
            open(os.path.join(folder, '%s_SCAN-%d_%d.tif' % (os.path.basename(spec), n, i)), 'wb').close()


def _dose_worker_inputs(tmp_path, scans=2):
    from lss_core.experiment import Experiment
    spec = long_nx(tmp_path / 'live', scans)
    tl = timelinemod.build(Experiment(spec))
    return spec, tl


@needs_nx
def test_a_burn_that_fails_keeps_no_growing_traceback_across_doses(recorder, tmp_path, monkeypatch):
    """#477 review: the burn's error is cached as its message and raised anew each time; re-raising one exception
    object grew its traceback by every dose's frames (each holding that dose's Experiment and Timeline)."""
    import mainwindow
    import traceback

    def failing(exp, n, beam_mm, unit='photons', **kw):
        raise ValueError('scan %d: a burn test needs at least 3 frames with images (0)' % n)
    monkeypatch.setattr(timelinemod, 'burn_scale', failing)
    spec, tl = _dose_worker_inputs(tmp_path)
    lengths = []
    real = timelinemod.dose_track

    def probing(exp, tl_, beam, notes=(), scale_of=None, **kw):
        def wrapped(n, unit='photons'):
            try:
                return scale_of(n, unit)
            except Exception as e:
                lengths.append((n, len(traceback.extract_tb(e.__traceback__)), str(e)))
                raise
        return real(exp, tl_, beam, notes=notes, scale_of=wrapped, **kw)
    monkeypatch.setattr(timelinemod, 'dose_track', probing)
    scales, held = {}, None
    for _ in range(10):
        held = mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales)[0]
    assert lengths and len({(n, depth) for n, depth, _m in lengths}) == len({n for n, _d, _m in lengths})
    assert all('at least 3 frames' in m for _n, _d, m in lengths)
    assert recorder.exceptions == []


@needs_nx
def test_a_burn_is_analysed_again_when_its_frames_appear(recorder, tmp_path, monkeypatch):
    """#477 review: a burn analysed while its frames were not yet on disk is analysed again once they are (the
    number of its frames found is part of what its scale is kept under)."""
    import mainwindow
    asked = []
    _stand_in_scale(monkeypatch, asked)
    spec, tl = _dose_worker_inputs(tmp_path)                            # no image folder yet: 0 frames
    scales, folders, held = {}, {}, None
    held = mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)[0]
    first = len(asked)
    assert first
    held = mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)[0]
    assert len(asked) == first                                          # nothing changed: kept
    _fake_frames(spec, [14, 15, 29, 30], 20)                            # the frames arrive
    mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)
    assert len(asked) == 2 * first
    assert recorder.exceptions == []


@needs_nx
def test_the_scale_cache_keeps_only_the_keys_the_last_dose_used(recorder, tmp_path, monkeypatch):
    """#477 review: a dose with another beam size analyses the burns again and leaves no entries of the old one."""
    import mainwindow
    _stand_in_scale(monkeypatch)
    spec, tl = _dose_worker_inputs(tmp_path)
    scales = {}
    held = mainwindow.timelineDoseWork(None, spec, None, tl, 1.0, [], scales)[0]
    first = set(scales)
    assert first
    mainwindow.timelineDoseWork(None, spec, held, tl, 2.0, [], scales)
    assert scales and not (set(scales) & first) and len(scales) == len(first)
    assert recorder.exceptions == []


@needs_nx
def test_dose_ticked_during_a_reading_that_is_cancelled_waits_for_the_next_request(window, qapp, recorder, tmp_path,
                                                                                   monkeypatch):
    """#477 review, changed by the final review (Cancel drops what was asked meanwhile): Dose ticked while a reading
    runs and that reading cancelled: no dose at once; the next request draws it."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    _stand_in_scale(monkeypatch)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    long_nx(tmp_path / 'live', 3)
    _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(50, lambda: tab.doseCheckBox.setChecked(True))
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                     if p.label == window.TIMELINE_TASK and not p.finished])
    window.updateTimeline()
    _settle(qapp, 200)
    assert tab.doseCheckBox.isChecked() and tab.view.dose is None
    assert window.TIMELINE_TASK not in window.backgroundLabels
    window.updateTimeline(force=True)
    assert tab.view.dose is not None and len(tab.view.items['dose']) > 0
    assert recorder.exceptions == []


@needs_nx
def test_dose_ticked_during_a_column_read_is_drawn_after_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#477 review: a column read never draws the dose itself; Dose ticked meanwhile is drawn after it."""
    from PyQt5.QtCore import QTimer
    _stand_in_scale(monkeypatch)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    box = tab.envComboBox
    a = _other_columns(box)[0]
    _slow_columns(monkeypatch)
    QTimer.singleShot(100, lambda: tab.doseCheckBox.setChecked(True))
    box.setCurrentIndex(box.findData(a))
    _settle(qapp, 200)
    assert tab.view.dose is not None and len(tab.view.items['dose']) > 0
    assert recorder.exceptions == []


@needs_nx
def test_the_frames_counted_from_one_listing_equal_those_of_the_experiment(recorder, tmp_path):
    """#477 review: the burn's frames counted from the folder's listing (timelineFrameCount) are those of
    Experiment.frames, for every Pilatus scan of NX school and of the long copy."""
    import mainwindow
    from lss_core.experiment import Experiment
    copy = long_nx(tmp_path / 'live', 2)
    _fake_frames(copy, [14, 15, 29], 5)
    _fake_frames(copy, [30], 2)                                         # fewer than its points
    for spec in (NX, copy):
        exp = Experiment(spec)
        folders = {}
        counted = 0
        for n, scan in exp.scans.items():
            if 'Pilatus' not in scan.detectors:
                continue
            assert mainwindow.timelineFrameCount(exp, n, folders) == len(exp.frames([n]))
            counted += 1
        assert counted > 0
    assert recorder.exceptions == []


@needs_nx
def test_a_folder_is_listed_once_by_doses_with_no_change_on_disk(recorder, tmp_path, monkeypatch):
    """#477 review: a dose lists each image folder at most once (not once per burn), and not again while the
    folder's modification time is the same."""
    import mainwindow
    _stand_in_scale(monkeypatch)
    spec, tl = _dose_worker_inputs(tmp_path)
    _fake_frames(spec, [14, 15, 29, 30])
    listed = []
    real = os.scandir
    monkeypatch.setattr(mainwindow.os, 'scandir', lambda p='.': (listed.append(os.fspath(p)) if not isinstance(p, int) else None, real(p))[1])
    scales, folders, held = {}, {}, None
    for _ in range(3):
        held = mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)[0]
    assert len(listed) == 1
    assert recorder.exceptions == []


@needs_nx
def test_a_frame_added_to_the_folder_lists_it_again_and_analyses_its_burn_again(recorder, tmp_path, monkeypatch):
    """#477 review: a frame arriving in the image folder changes its modification time: the next dose lists it
    again and analyses the burn that gained it again."""
    import mainwindow
    from lss_core.experiment import Experiment
    asked = []
    _stand_in_scale(monkeypatch, asked)
    spec, tl = _dose_worker_inputs(tmp_path)
    _fake_frames(spec, [14, 15, 29, 30])
    exp = Experiment(spec)
    n = 14
    folder = exp.image_folder(n)
    assert os.path.isdir(folder)
    scales, folders, held = {}, {}, None
    held = mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)[0]
    first = len(asked)
    assert first
    name = os.path.basename(spec)
    extra = [f for f in os.listdir(folder) if f.startswith('%s_SCAN-%d_' % (name, n))][0]
    path = os.path.join(folder, extra)
    new = os.path.join(folder, '%s_SCAN-%d_%d.%s' % (name, n, 5, extra.split('.')[-1]))
    import shutil
    shutil.copy(path, new)
    st = os.stat(folder)
    os.utime(folder, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))      # whatever the filesystem did
    listed = []
    real = os.scandir
    monkeypatch.setattr(mainwindow.os, 'scandir', lambda p='.': (listed.append(os.fspath(p)) if not isinstance(p, int) else None, real(p))[1])
    mainwindow.timelineDoseWork(None, spec, held, tl, 1.0, [], scales, folders)
    assert listed and len(asked) > first
    assert recorder.exceptions == []


@needs_nx
def test_dose_and_forced_reading_asked_during_a_reading_run_one_dose(window, qapp, recorder, tmp_path,
                                                                    monkeypatch):
    """#477 review: a Dose request and a forced reading made during one reading: the reading's end draws the
    dose, and the follow-up reading does not work it out a second time."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    _stand_in_scale(monkeypatch)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    long_nx(tmp_path / 'live', 3)
    doses = []
    real = timelinemod.dose_track

    def counting(*a, **k):
        doses.append(1)
        return real(*a, **k)
    monkeypatch.setattr(timelinemod, 'dose_track', counting)
    _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(40, lambda: tab.doseCheckBox.setChecked(True))
    QTimer.singleShot(60, lambda: window.updateTimeline(force=True))
    window.updateTimeline()
    _settle(qapp, 300)
    assert len(tab.view.items['scans']) == 45 and len(tab.view.items['dose']) > 0
    assert len(doses) == 1 and not window.timelineDoseAgain
    assert recorder.exceptions == []


@needs_nx
def test_a_live_tick_at_300_scans_stays_quick_and_makes_only_the_new_scans_items(window, qapp, recorder, tmp_path):
    """The quick suite's guard (#477), at 300 scans (NX school repeated; tests/timelinebench.py): one scan more makes a
    handful of items, and its update, its longest freeze, a zoom step and a mouse move stay quick. MEASURED in the
    plan's dry run (the CPU shared with other sessions): the update 0.04-0.05 s, its longest freeze 0.02-0.03 s, 5
    items made; a zoom step 0.006-0.009 s; a mouse move 0.001 s. Before #477: the update 0.27 s, all of it a freeze,
    and every item made again. The item count is the check of substance (it does not depend on the machine); the time
    limits are about 30 times the local values, for CI's slower runners."""
    import timelinebench as tb
    got = tb.measure(window, qapp, tmp_path, 20, steps=('live', 'zoom', 'hover'))
    total, freeze, made = got['live']
    assert 0 < made <= 20, made
    assert total < 1.5 and freeze < 0.75, got['live']
    assert got['zoom'] < 0.3 and got['hover'][0] < 0.15, got
    assert recorder.exceptions == []


@needs_nx
def test_cancel_of_a_newly_opened_files_reading_clears_the_old_timeline(window, qapp, recorder, tmp_path,
                                                                        monkeypatch):
    """#477 final review: Cancel of another file's first reading left the previous file's timeline on show and
    live (Dose drew the new file's dose over it). Now the tab is cleared, with a message."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    _stand_in_scale(monkeypatch)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    v = tab.view
    assert len(v.items['scans']) == 30
    _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                     if p.label == window.TIMELINE_TASK and not p.finished])
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    window.updateTimeline()                                              # shown for B: its reading, cancelled
    _settle(qapp, 150)
    assert window.specFileName == NX
    assert not v.items['scans'] and v.timeline is None and window.timelineKey is None
    assert 'cancelled' in tab.infoLabel.text()
    monkeypatch.undo()
    tab.doseCheckBox.setChecked(True)
    _settle(qapp, 100)
    assert v.dose is None and not v.items['dose']
    assert recorder.exceptions == []


@needs_nx
def test_cancel_drops_the_requests_queued_meanwhile(window, qapp, recorder, tmp_path, monkeypatch):
    """#477 final review: Cancel of a reading drops the requests made meanwhile (a live tick, Dose): no reading
    follows until the next tick or action asks again."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    long_nx(tmp_path / 'live', 3)
    threads = _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(40, lambda: tab.doseCheckBox.setChecked(True))
    QTimer.singleShot(60, lambda: window.updateTimeline(force=True))
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                     if p.label == window.TIMELINE_TASK and not p.finished])
    window.updateTimeline()
    _settle(qapp, 300)
    assert len(threads) == 1 and len(tab.view.items['scans']) == 30      # no second reading began
    assert not window.timelineAgain and not window.timelineDoseAgain
    window.updateTimeline()                                              # the next tick asks again
    assert len(tab.view.items['scans']) == 45
    assert recorder.exceptions == []


@needs_nx
def test_the_workbook_is_read_once_by_ticks_that_leave_it_unchanged(window, qapp, recorder, tmp_path, monkeypatch):
    """#477 final review: the saved results and notes are kept by the workbook's modification time and size, not
    read in the window's thread at every tick; a result saved between ticks is shown at the next one."""
    import numpy as np
    from lss_core import workbook
    calls = []
    real = workbook.Workbook.all_data
    monkeypatch.setattr(workbook.Workbook, 'all_data', lambda self: (calls.append(1), real(self))[1])
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    wb = window.openWorkbook()
    ref = np.column_stack([np.linspace(0.02, 0.4, 30), np.logspace(0, -6, 30), np.logspace(-2, -8, 30)])
    wb.add_result('reflectivity', scans=[6, 7, 8, 9], data=ref, columns=['Qz', 'R', 'dR'], label='R')
    window.saveWorkbook(wb)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    window.updateTimeline(force=True)
    n = len(calls)
    assert n >= 1
    window.updateTimeline(force=True)
    window.updateTimeline(force=True)
    assert len(calls) == n                                               # unchanged workbook: read once
    wb = window.openWorkbook()
    rid = wb.add_result('reflectivity', scans=[11, 12], data=ref, columns=['Qz', 'R', 'dR'], label='R')
    window.saveWorkbook(wb)
    window.updateTimeline()
    assert len(calls) > n
    assert rid in {t.item.rid for t in window.timelineTab.view.items['reduced'] if t.item.rid}
    assert recorder.exceptions == []


@needs_nx
def test_a_file_opened_with_the_tab_on_show_replaces_the_previous_files_timeline(window, qapp, recorder, tmp_path):
    """#499 (found by #477's final review): opening a file while the Timeline tab was on show left the previous
    file's timeline drawn and live (Dose, clicks and Environment then acted on it) until the tab was shown again or a
    live tick came. Now the new file's timeline is read and drawn after the opening."""
    first = long_nx(tmp_path / 'first', 2)                          # 30 scans
    _open(window, qapp, first, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    _settle(qapp)
    v = window.timelineTab.view
    assert len(v.items['scans']) == 30 and window.timelineDrawn == first
    _open(window, qapp, NX, tmp_path)                                # 15 scans, the tab still on show
    _settle(qapp)
    assert window.timelineDrawn == NX and len(v.items['scans']) == 15
    assert window.TIMELINE_TASK not in window.backgroundLabels
    assert recorder.exceptions == []
