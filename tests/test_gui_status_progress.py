"""The status bar's percent complete (#398, the owner, 2026-12-03: "functional status bar (percent complete
displays)"; better use of threads): statusprogress.StatusProgress polls lss_core.progress.tracked(); the window
mirrors its own loops into it (MainWindow.startProgress) and runs heavy computing on a worker thread
(MainWindow.runInBackground) while it keeps handling events. What the user sees is checked here; the Progress
object itself is tested in test_progress.py."""
import os
import threading
import time

import numpy as np
import pytest
from PyQt5.QtCore import QTimer

import statusprogress
import sweep
import synth
from lss_core.fitcore import fluorescence
from lss_core import gid as gidmod
from lss_core import progress as pg

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school',
                  '2026sep', '20260923')
pytestmark = pytest.mark.gui
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


@pytest.fixture(autouse=True)
def _nothing_left_tracked():
    """#497: a test that fails part way leaves its Progress in ``pg.tracked()``, and later tests on the same xdist
    worker then see it. Each test here starts with nothing tracked and leaves nothing behind (its own asserts on
    ``tracked()`` still run first, so a leak of its own still fails it)."""
    def clear():
        for p in pg.tracked():
            p.cancel()
            p.finish()
    clear()
    yield
    clear()


def test_the_widget_is_in_the_status_bar_and_hidden_when_idle(window, qapp, recorder):
    sp = window.statusProgress
    sp.refresh()
    assert not sp.isShowing() and pg.tracked() == []
    assert sp.cancelButton.text() == 'Cancel'
    assert recorder.exceptions == []


def test_the_parts_are_sized_from_their_font_not_in_fixed_pixels(qapp):
    """Owner, 2026-12-08 (175 % display scaling): "Why is the text and button clipped for the progress?" The bar
    was 14 px and Cancel 18 px high, the label 320 px wide, whatever the font: at 168 dpi the text is about 23 px.
    With a font twice as tall, every part is tall enough for its text and the label as wide in characters."""
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import QApplication
    import statusprogress
    app = qapp  # the fixture makes one; QApplication.instance() is None when this test runs first on a worker (main f0cb0abb)
    saved = app.font()
    try:
        for px in (saved.pointSizeF() * 1.0, saved.pointSizeF() * 2.0):
            f = QFont(saved)
            f.setPointSizeF(px)
            app.setFont(f)
            sp = statusprogress.StatusProgress()
            fm = sp.label.fontMetrics()
            assert sp.label.height() >= fm.height() and sp.bar.height() >= fm.height()
            assert sp.cancelButton.height() >= fm.height() + 2
            assert sp.cancelButton.width() >= fm.horizontalAdvance('Cancel')
            assert sp.labelWidth == statusprogress.LABEL_CHARS * fm.averageCharWidth()
            assert sp.height() >= sp.cancelButton.height()
            big = QFont(f)                                # the font changed after it was made, as the window does
            big.setPointSizeF(px * 1.5)
            sp.setFont(big)
            fm = sp.label.fontMetrics()
            assert sp.label.height() >= fm.height() and sp.bar.height() >= fm.height()
            assert sp.labelWidth == statusprogress.LABEL_CHARS * fm.averageCharWidth()
            sp.deleteLater()
    finally:
        app.setFont(saved)


def test_the_widget_keeps_its_own_width_in_a_wide_status_bar(window, qapp, recorder):
    # A progress bar's own size policy is Expanding, which made the whole widget take half the status bar's
    # spare room (a Cancel button 422 px wide in a 2705 px window, seen in a screenshot, 2026-12-03)
    sp = window.statusProgress
    p = pg.Progress('GID patch', total=5, text='Qz level 1 of 5', track=True)
    try:
        window.show()
        window.resize(max(window.minimumSizeHint().width(), 2000), 900)
        sp.refresh()
        for _ in range(5):
            qapp.processEvents()
        assert sp.isVisible() and sp.isShowing()
        assert sp.width() <= sp.sizeHint().width() + 2
        assert sp.cancelButton.width() <= sp.cancelButton.sizeHint().width() + 2
    finally:
        p.finish()
    assert recorder.exceptions == []


def test_showing_the_progress_never_lays_the_window_out_again(window, qapp, recorder):
    # Showing or hiding a widget in the status bar made the window lay itself out again and apply its minimum
    # size, which nothing else does after a file is opened: test_gui_timeline's window, asked for 700 px, kept
    # 945 (CI, 2026-12-03). The widget keeps a fixed size and shows or hides only its parts.
    from PyQt5.QtCore import QEvent, QObject
    window.show()
    for _ in range(30):                      # the window's own layout after show settles first (~0.6 s)
        threading.Event().wait(0.02)
        qapp.processEvents()
    sp, seen = window.statusProgress, []

    class Spy(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.LayoutRequest and obj in (window, window.ui.statusBar):
                seen.append(type(obj).__name__)
            return False
    spy = Spy()
    qapp.installEventFilter(spy)
    try:
        p = pg.Progress('Reading SPEC file', total=4, track=True)
        for step, showing in ((lambda: None, True), (lambda: p.step(2, 'a much longer stage text ' * 6), True),
                              (p.finish, False)):
            step()
            sp.refresh()
            for _ in range(3):
                qapp.processEvents()
            assert sp.isShowing() == showing
    finally:
        qapp.removeEventFilter(spy)
    assert seen == []
    assert recorder.exceptions == []


def test_a_background_task_shows_its_percent_then_hides(window, qapp, recorder):
    sp = window.statusProgress
    go, reached = threading.Event(), threading.Event()

    def work(p):
        p.start(4, 'starting')
        p.step(1, 'first of four')
        reached.set()
        go.wait(20)
        p.step(3)
        return 'ok'

    task = pg.BackgroundTask(work, label='Demo work')
    try:
        assert reached.wait(20)
        sp.refresh()
        # the label is elided to its fixed width by design (statusprogress.LABEL_CHARS; wider fonts elide sooner, as on
        # a scaled Windows display, #497); the tooltip has the whole text
        assert sp.isShowing() and sp.label.text().startswith('Demo work')
        assert sp.toolTip().splitlines()[0] == 'Demo work: first of four'
        assert sp.bar.maximum() == 100 and sp.bar.value() == 25
        assert 'Cancel stops' in sp.toolTip() and 'Elapsed' in sp.toolTip()
    finally:
        go.set()                                  # the worker never waits out its 20 s after a failed assert
    assert task.get(20) == 'ok'
    sp.refresh()
    assert not sp.isShowing() and pg.tracked() == []
    assert recorder.exceptions == []


def test_an_unknown_total_is_a_busy_bar_and_more_tasks_are_counted(window, qapp, recorder):
    sp = window.statusProgress
    a, b = pg.Progress('First job', track=True), pg.Progress('Second job', total=2, track=True)
    sp.refresh()
    # the oldest is shown, the others counted (the label may be elided, #497; the tooltip has it whole)
    assert sp.bar.maximum() == 0 and sp.label.text().startswith('First job')
    assert sp.toolTip().splitlines()[0] == 'First job' and '1 more task running' in sp.toolTip()
    a.finish()
    b.step()
    sp.refresh()
    assert sp.bar.maximum() == 100 and sp.bar.value() == 50 and sp.label.text().startswith('Second job')
    assert 'more task' not in sp.toolTip()
    b.finish()
    sp.refresh()
    assert not sp.isShowing()


def test_cancel_cancels_the_task_shown(window, qapp, recorder):
    sp = window.statusProgress
    started = threading.Event()

    def work(p):
        p.start(1000)
        started.set()
        while True:
            time.sleep(0.005)
            p.step()

    task = pg.BackgroundTask(work, label='Long work')
    assert started.wait(20)
    sp.refresh()
    assert sp.cancelButton.isEnabled()
    sp.cancelButton.click()
    assert task.wait(20) and task.cancelled and isinstance(task.error, pg.Cancelled)
    sp.refresh()
    assert not sp.isShowing()
    assert recorder.exceptions == []


def test_a_soft_stop_task_says_cancel_keeps_the_points_finished(window, qapp, recorder):
    """B4 (#570 review): a task run with ``soft_stop_s`` (the Alternative fits) keeps the points it finished when
    stopped, and Cancel's tooltips say so; any other task's are unchanged."""
    w, sp = window, window.statusProgress
    seen = {}

    def look(key):
        def read():
            sp.refresh()
            seen[key] = (sp.toolTip(), sp.cancelButton.toolTip())
            go.set()
        return read

    def work(p):
        p.start(2)
        p.step()
        go.wait(20)
        return 'ok'

    go = threading.Event()
    QTimer.singleShot(100, look('soft'))
    assert w.runInBackground('Soft work', work, process=True, soft_stop_s=5) == 'ok'
    go = threading.Event()
    QTimer.singleShot(100, look('plain'))
    assert w.runInBackground('Plain work', work) == 'ok'
    assert statusprogress.KEEPS_TIP in seen['soft'][0] and 'nothing it had not finished' not in seen['soft'][0]
    assert seen['soft'][1] == statusprogress.KEEPS_BUTTON_TIP and 'kept' in seen['soft'][1]
    # Compare presets (#636) is the soft stop's user now, and it stops per preset, not per point
    for tip in (statusprogress.KEEPS_TIP, statusprogress.KEEPS_BUTTON_TIP):
        assert 'point' not in tip and 'Compare presets: the presets finished' in tip
    assert 'nothing it had not finished is kept' in seen['plain'][0] and statusprogress.KEEPS_TIP not in seen['plain'][0]
    assert seen['plain'][1] == 'Stop this task after the step under way (it cannot be resumed)'
    assert pg.tracked() == [] and not w.backgroundLabels
    assert recorder.exceptions == []


def test_run_in_background_returns_raises_and_refuses_re_entry(window, qapp, recorder):
    w = window
    main = threading.get_ident()
    seen = {}

    def work(p, x, y=0):
        seen['thread'] = threading.get_ident()
        return x + y

    assert w.runInBackground('Adding', work, 2, y=3) == 5
    assert seen['thread'] != main and pg.tracked() == [] and not w.backgroundLabels

    def bad(p):
        raise ValueError('no good')
    with pytest.raises(ValueError, match='no good'):
        w.runInBackground('Failing', bad)
    assert not w.backgroundLabels

    go, again = threading.Event(), []

    def slow(p):
        go.wait(20)
        return 'first'

    def press_again():                                  # the same action pressed while it runs
        again.append(w.runInBackground('Slow', lambda p: 'second'))
        go.set()
    QTimer.singleShot(50, press_again)
    assert w.runInBackground('Slow', slow) == 'first'
    assert again == [statusprogress.BUSY]
    assert any('already running' in m for m in recorder.messages)

    def loop(p):
        p.start(10 ** 6)
        while True:
            time.sleep(0.005)
            p.step()
    QTimer.singleShot(50, w.statusProgress.cancelButton.click)   # Cancel in the status bar, while it runs
    with pytest.raises(pg.Cancelled):
        w.runInBackground('Looping', loop)
    assert pg.tracked() == [] and not w.backgroundLabels
    assert recorder.exceptions == []


def _xfntr(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText('5600:7200')
    return window


def test_mca_fit_lines_runs_in_the_background_with_the_same_rows(window, qapp, recorder, tmp_path, monkeypatch):
    w = _xfntr(window, qapp, tmp_path)
    threads = []
    real = fluorescence.fit_line_series

    def watch(*a, **k):
        threads.append(threading.get_ident())
        return real(*a, **k)
    monkeypatch.setattr(fluorescence, 'fit_line_series', watch)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert threads and threads[0] != threading.get_ident()
    rows = np.array(w.mcaIntData, float)
    assert len(rows) > 1 and np.isfinite(rows[:, 3]).any()
    # the same, computed on the window's thread (runInBackground replaced by a plain call)
    monkeypatch.setattr(type(w), 'runInBackground',
                        lambda self, label, fn, *a, process=False, on_partial=None, **k: fn(pg.Progress(), *a, **k))
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert np.array_equal(rows, np.array(w.mcaIntData, float), equal_nan=True)
    assert pg.tracked() == [] and recorder.exceptions == []


def test_a_cancelled_mca_fit_leaves_the_window_as_it_was(window, qapp, recorder, tmp_path, monkeypatch):
    w = _xfntr(window, qapp, tmp_path)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    before = [list(r) for r in w.mcaIntData]
    assert before

    def cancelled(*a, **k):
        raise pg.Cancelled('cancelled')
    monkeypatch.setattr(fluorescence, 'fit_line_series', cancelled)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert [list(r) for r in w.mcaIntData] == before
    assert any('Fit lines: stopped' in m for m in recorder.messages)       # "stopped" since 2026-12-08
    assert not w.backgroundLabels and pg.tracked() == []
    assert recorder.exceptions == []


@needs_nx
def test_reading_pilatus_frames_moves_the_bar_and_leaves_nothing_tracked(window, qapp, recorder, tmp_path, monkeypatch):
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    seen = []
    real = type(w).stepProgress

    def spy(self, p, n=1, text=None):
        r = real(self, p, n, text)
        if p is not None:
            seen.append((p.label, p.fraction, p.text))
        return r
    monkeypatch.setattr(type(w), 'stepProgress', spy)
    sweep._select_scans(w, qapp, [w.scanRow(11)])
    w.flushPendingSelection()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    w.flushPendingSelection()
    qapp.processEvents()
    mine = [s for s in seen if s[0] == 'Reading Pilatus images']
    assert len(mine) >= 2 and mine[-1][1] == 1.0
    fractions = [f for _, f, _ in mine]
    assert fractions[0] < 1.0 and len(set(fractions)) >= 2          # (a selection may read the frames more than once)
    assert all('frame #' in t for _, _, t in mine)
    assert [p for p in pg.tracked() if p.label == 'Reading Pilatus images'] == []
    w.statusProgress.refresh()
    assert not w.statusProgress.isShowing()
    assert recorder.exceptions == []


@needs_nx
def test_selected_frames_are_read_concurrently_first_and_shown_the_same(window, qapp, recorder, tmp_path,
                                                                         monkeypatch):
    """The window reads the selected frames into the memory cache on a worker thread before its own loop
    (MainWindow.prefetchFrames, lss_core.images.prefetch); the frames it shows are the frames it showed before."""
    from lss_core import images
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    monkeypatch.setattr(images, 'FAST_READ_S', 0.0)        # NX is on a local disk: take the threaded path anyway
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    calls, real = [], images.prefetch

    def spy(paths, workers=None, progress=None):
        n = real(paths, workers=workers, progress=progress)
        calls.append((list(paths), n, threading.current_thread() is not threading.main_thread()))
        return n
    monkeypatch.setattr(images, 'prefetch', spy)
    images.CACHE.clear()
    sweep._select_scans(w, qapp, [w.scanRow(11)])
    w.flushPendingSelection()
    sweep._select_images(w, qapp, None)
    w.flushPendingSelection()
    qapp.processEvents()
    assert calls and all(on_worker for _, _, on_worker in calls)
    wanted = {p for paths, _, _ in calls for p in paths}
    assert len(wanted) > 1 and sum(n for _, n, _ in calls) == len(wanted)      # each frame read once, beforehand
    assert [w.pilFileNames[i] for i in w.selectedPilFramesNums] == calls[-1][0]
    shown = {i: np.array(w.pilData[i]) for i in w.selectedPilFramesNums}
    images.CACHE.clear()
    monkeypatch.setattr(images, 'prefetch', lambda *a, **k: 0)                  # the code before #398
    w.pilSelectedScanChanged()
    assert set(shown) == set(w.selectedPilFramesNums)
    for i, a in shown.items():
        assert a.dtype == w.pilData[i].dtype and np.array_equal(a, w.pilData[i], equal_nan=True), i
    assert [p for p in pg.tracked() if p.label == 'Reading images'] == []
    assert recorder.exceptions == []


@needs_nx
def test_abort_in_the_loading_window_stops_the_reading_beforehand(window, qapp, recorder, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QProgressDialog
    from lss_core import images
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    monkeypatch.setattr(images, 'FAST_READ_S', 0.0)
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(11)])
    w.flushPendingSelection()
    qapp.processEvents()
    paths = list(w.pilFileNames)[:40]
    assert len(paths) > 10
    real, seen = images._read, []

    def slow(path):                         # a network drive: 50 ms a file (the recorder makes time.sleep a no-op)
        seen.append(path)
        threading.Event().wait(0.05)
        return real(path)
    monkeypatch.setattr(images, '_read', slow)
    images.CACHE.clear()
    dialog = QProgressDialog('Reading Pilatus Images', 'Abort', 0, 100)
    QTimer.singleShot(150, dialog.cancel)
    t = time.perf_counter()
    assert w.prefetchFrames(paths, dialog) == 0                                  # cancelled: nothing claimed
    assert time.perf_counter() - t < 5 and len(seen) < len(paths)
    assert [p for p in pg.tracked() if p.label == 'Reading images'] == []
    dialog.close()
    assert recorder.exceptions == []


@needs_nx
def test_no_live_update_or_remake_runs_in_the_middle_of_a_frame_read(window, qapp, recorder, tmp_path, monkeypatch):
    # The status bar's repaint handled events inside the window's loops, so the live and remake timers ran in
    # the middle of a frame read, and a remade burn went unshown (test_gui_live under CPU load, CI, 2026-12-03)
    from lss_core import images
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    monkeypatch.setattr(images, 'FAST_READ_S', 0.0)        # the threaded read too, whose wait handles events
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(11)])
    w.flushPendingSelection()
    sweep._select_images(w, qapp, None)
    w.flushPendingSelection()
    qapp.processEvents()
    assert len(w.selectedPilFramesNums) > 10
    real = images._read

    def slow(path):                         # 10 ms a frame: the read lasts many ticks of the timer below
        threading.Event().wait(0.01)
        return real(path)
    monkeypatch.setattr(images, '_read', slow)
    reading, calls = [False], []

    class Job:                              # a remake in flight: collectRemakes asks whether it is done
        def done(self):
            calls.append(('remake', reading[0]))
            return False
    monkeypatch.setattr(w, 'liveUpdate', lambda: calls.append(('live', reading[0])))
    w.remakeJobs = [(Job(), {'members': []})]
    w.liveStamp = 'before'                  # the file "changed": the next live tick updates
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(lambda: (w.liveTick(), w.collectRemakes()))
    images.CACHE.clear()
    timer.start()
    reading[0] = True
    try:
        w.pilSelectedScanChanged()
    finally:
        reading[0] = False
    for _ in range(5):
        threading.Event().wait(0.01)
        qapp.processEvents()
    timer.stop()
    w.remakeJobs = []
    assert [c for c in calls if c[1]] == []                             # nothing ran inside the read
    assert ('live', False) in calls and ('remake', False) in calls       # both ran once it was over
    assert recorder.exceptions == []


@needs_nx
def test_the_spec_read_is_mirrored_and_closed(window, qapp, recorder, monkeypatch):
    w = window
    w.prefs['auto_save'] = False
    seen = []
    real = statusprogress.MirroredDialog.setValue

    def spy(self, v):
        seen.append((self.progress.label, self.progress.fraction))
        return real(self, v)
    monkeypatch.setattr(statusprogress.MirroredDialog, 'setValue', spy)
    w.openSpecFile(fname=NX)
    qapp.processEvents()
    assert seen and all(l == 'Reading SPEC file' for l, _ in seen)
    assert pg.tracked() == []
    assert recorder.exceptions == []


@needs_nx
@pytest.mark.parametrize('distance', [pytest.param('header', id='header'),
                                      pytest.param('calibrate', id='calibrated', marks=pytest.mark.slow)])
def test_the_gid_background_job_reports_its_levels(window, qapp, recorder, tmp_path, monkeypatch, distance):
    """#439: in quick the patch at the header's S4-detector distance, so that the set's distance is not calibrated
    (12-20 s here, 34 s on CI, once in each process: the levels reported do not depend on it); nightly (slow) at the
    calibrated distance, as it ships."""
    import dataclasses
    w = window
    w.prefs['auto_save'] = False
    seen = []
    real = gidmod.pinhole_patch

    def watch(frames, params, log=None, progress=None):
        jp = progress.__self__.progress                      # GidPatchJob._progress is a bound method
        seen.append(('first', jp.fraction, jp in pg.tracked()))

        def p2(stage, k, n):
            progress(stage, k, n)
            seen.append((stage, jp.fraction, jp.text))
        return real(frames, params, log=log, progress=p2)
    monkeypatch.setattr(gidmod, 'pinhole_patch', watch)
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    w.gidParams = dataclasses.replace(w.gidParams, distance=distance)        # before the selection starts the job
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(11), w.scanRow(12)])
    w.flushPendingSelection()
    qapp.processEvents()
    job = w.gidJob
    assert job.wait(120) and job.error is None and job.levels_done == (2, 2)
    assert job.result['joins']['distance']['source'] == {'header': 'header', 'calibrate': 'calibrated'}[distance]
    assert seen[0] == ('first', None, True)                  # busy while the levels are not yet known
    levels = [s for s in seen if s[0] == 'level']
    assert [round(f, 2) for _, f, _ in levels] == [0.33, 0.67] and 'Qz level 2 of 2' in levels[-1][2]
    assert job.progress.finished and job.progress.fraction == 1.0 and job.progress not in pg.tracked()
    assert recorder.exceptions == []


def test_a_cancelled_gid_job_ends_cancelled(monkeypatch):
    import gidbackground

    def patch(frames, params, log=None, progress=None):
        progress('level', 0, 2)
        raise AssertionError('not reached')
    monkeypatch.setattr(gidmod, 'pinhole_patch', patch)
    real_update = pg.Progress.update

    def cancelling(self, *a, **k):
        self.cancel()
        return real_update(self, *a, **k)
    monkeypatch.setattr(pg.Progress, 'update', cancelling)
    job = gidbackground.GidPatchJob(('k',), [], None, 0.1, 1.0)
    assert job.wait(20) and isinstance(job.error, pg.Cancelled) and job.stage == 'cancelled'
    assert job.progress.finished
