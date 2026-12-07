"""Timing the timeline tab at thousands of scans (#477), for its bench (test_bench_timeline.py) and the quick suite's
guard (test_gui_timeline_live.py): NX school's 15 scans repeated (test_point_times_once.long_nx, as #476 and #477
measured), in the real window, offscreen. Public data only; every file under the caller's folder.

Each step is timed from the call until the view has painted once (``repaint`` of the viewport; the update the
step asked for is let through after the timing, as the event loop would paint it instead). A step that may hand
work to a thread is also timed by its longest freeze: the longest gap between two ticks of a 5 ms timer while it
runs, that is, the longest time the window could not handle an event (Beat)."""
import time

import numpy as np
from PyQt5.QtCore import QEvent, QPointF, QTimer, Qt
from PyQt5.QtGui import QFontDatabase, QMouseEvent
from PyQt5.QtWidgets import QApplication

from test_point_times_once import long_nx

STEPS = ('first', 'fresh', 'paint', 'live', 'tick', 'zoom', 'hover', 'env', 'resize')


class Beat:
    """(seconds, longest freeze) of a call: the freeze is the longest gap between two ticks of a 5 ms timer."""

    def __init__(self):
        self.last, self.gap = None, 0.0
        self.timer = QTimer()
        self.timer.setInterval(5)
        self.timer.timeout.connect(self._tick)

    def _tick(self):
        now = time.perf_counter()
        self.gap = max(self.gap, now - self.last)
        self.last = now

    def run(self, fn):
        self.last, self.gap = time.perf_counter(), 0.0
        self.timer.start()
        t = time.perf_counter()
        try:
            fn()
        finally:
            total = time.perf_counter() - t
            self._tick()
            self.timer.stop()
            QApplication.processEvents()                       # the update the step asked for: not timed
        return total, self.gap


def growing(folder, copies):
    """(the path of a SPEC file of ``copies`` × 15 scans, a function that adds the next scan to it as a live run
    writes it)."""
    full = long_nx(folder / 'full', copies + 1)
    lines = open(full, encoding='utf-8').read().splitlines(True)
    starts = [k for k, line in enumerate(lines) if line.startswith('#S ')] + [len(lines)]
    path = str(folder / 'live')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(lines[:starts[copies * 15]])
    at = [copies * 15]

    def add():
        k = at[0]
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.writelines(lines[starts[k]:starts[k + 1]])
        at[0] += 1
    return path, add


def _move(view, x, y):
    ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), ev)
    QApplication.processEvents()


def fonts():
    """How many font families Qt has: offscreen on some PCs none, and then no label is drawn (the times are less)."""
    return len(QFontDatabase().families())


def _quiet(w, qapp, seconds=10.0):
    """Handle events until two checks in a row find no 'Timeline' task and no follow-up asked for (a follow-up is
    queued with a zero timer, so events are handled before each check); fail after ``seconds`` of wall time."""
    import threading
    pause = threading.Event()
    end, clear = time.perf_counter() + seconds, 0
    while clear < 2:
        qapp.processEvents()
        busy = (w.TIMELINE_TASK in w.backgroundLabels or getattr(w, 'timelineAgain', None) is not None
                or getattr(w, 'timelineDoseAgain', False))
        clear = 0 if busy else clear + 1
        if time.perf_counter() > end:
            raise AssertionError('the timeline was still being read or followed up after %.0f s' % seconds)
        pause.wait(0.005)


def measure(window, qapp, folder, copies, steps=STEPS, reps=1):
    """{step: value} of the timeline at ``copies`` × 15 scans, for the ``steps`` asked (STEPS):
    'first': (s, freeze) of the tab shown, the file read and drawn; 'fresh': s, the view drawn again from nothing;
    'paint': s, a paint at Fit all; 'live': (s, freeze, items made) of the timeline's update after one scan more;
    'tick': (s, freeze) of a whole live tick (liveUpdate, until the timeline has the new scan); 'zoom': s, the worst
    of 5 zoom steps in from Fit all, painted; 'hover': (s, s) average and worst of 60 mouse moves over the lanes;
    'env': (s, freeze, s, freeze) the Environment lane on (Monc) and off, painted (its column is read on a worker); 'resize': s, the window 80 px taller (the lanes
    grow), painted. With ``reps`` > 1 the 'live' and 'tick' values are lists of ``reps`` such tuples."""
    path, add = growing(folder, copies)
    w = window
    w.resize(1600, 1000)
    w.show()
    qapp.processEvents()
    w.resize(1600, 1)                                          # its least height: the lanes below their most, so that a
    #                                                            resize changes them
    w.ui.PlotWidget.setCurrentIndex(0)                         # another tab: 'first' shows the timeline's
    w.openSpecFile(fname=path)
    w.directory = str(folder)
    qapp.processEvents()
    tab = w.timelineTab
    v = tab.view
    paint = v.viewport().repaint
    beat = Beat()
    out = {}
    out['first'] = beat.run(lambda: (w.ui.PlotWidget.setCurrentWidget(tab), paint()))
    if 'fresh' in steps:
        tl, notes = v.timeline, v.notes

        def fresh():
            if hasattr(v, '_drop'):
                v._drop()
            else:                                               # before #477
                v.scene().clear()
            v.set_timeline(tl, notes)
            paint()
        out['fresh'] = min(beat.run(fresh)[0] for _ in range(2))
    if 'paint' in steps:
        v.fit_all()
        paint()
        out['paint'] = min(beat.run(paint)[0] for _ in range(3))
    if 'live' in steps:
        got = []
        for _ in range(reps):
            add()
            made = getattr(v, 'made', 0)
            total, freeze = beat.run(lambda: (w.updateTimeline(), paint()))
            got.append((total, freeze, getattr(v, 'made', 0) - made))
        out['live'] = got if reps > 1 else got[0]
    if 'tick' in steps:
        got = []
        for _ in range(reps):
            add()
            n = len(v.items['scans'])

            def tick():
                w.liveUpdate()
                for _ in range(200):
                    qapp.processEvents()                        # the timeline follows the tick, and is painted
                    if len(v.items['scans']) > n:
                        break
            got.append(beat.run(tick))
            assert len(v.items['scans']) == n + 1 == len(v.timeline.spans),                 'the tick did not draw the new scan: %d items, %d scans in the timeline' % (
                    len(v.items['scans']), len(v.timeline.spans))
        out['tick'] = got if reps > 1 else got[0]
    if 'zoom' in steps:
        v.fit_all()
        paint()
        out['zoom'] = max(beat.run(lambda: (v.zoom(1.25), paint()))[0] for _ in range(5))
        v.fit_all()
        paint()
    if 'hover' in steps:
        qapp.processEvents()
        vw = v.viewport().width()
        rows = [v.lane_top(k)[0] + 20 for k in ('events', 'height', 'scans')]
        times = [beat.run(lambda x=int(vw * (k + 0.5) / 20), y=y: _move(v, x, y))[0] for k in range(20) for y in rows]
        out['hover'] = (float(np.mean(times)), max(times))
    if 'env' in steps:
        box = tab.envComboBox
        on = beat.run(lambda: (box.setCurrentIndex(box.findData('Monc')), paint()))
        off = beat.run(lambda: (box.setCurrentIndex(0), paint()))
        out['env'] = on + off                                  # (s, freeze) on, then off: the read runs on a worker
    if 'resize' in steps:
        h = w.height()
        out['resize'] = beat.run(lambda: (w.resize(1600, h + 80), paint()))[0]
        w.resize(1600, h)
        qapp.processEvents()
    _quiet(w, qapp)
    return out
