"""A heartbeat on the window's thread: where the window stalls while Fit lines runs (#743, the issue on drawing Fit
lines' results as they come; its second half, "and not freeze").

**A developer's instrument.** It is off unless the environment variable ``LSS_GUI_HEARTBEAT`` is set, and it has no
preference, menu item or control. ``LSS_GUI_HEARTBEAT=<path>`` writes the summary to that file; ``1`` (or ``on``,
``yes``, ``true``) to ``lss_gui_heartbeat.json`` in the system's temporary folder. ``LSS_GUI_HEARTBEAT_MS`` sets the
stall threshold in ms (``STALL_MS``, 200, by default). Off, :func:`section` returns one shared object that does nothing,
the decorators call straight through, and no timer is made.

**How it measures.** On, a timer on the window's thread fires every ``TICK_MS`` (20 ms). While the thread is busy it
cannot fire, so the time between two ticks is how long the thread was held: a gap over the threshold is a *stall*.
The code names what it runs with ``with heartbeat.section('name'):`` (or the ``timed`` decorator); the canvases' draws
and paints are named by the plot they draw (``watch``). Sections nest; the time of each is charged to the innermost
one running (its own time, as a profiler's "self" time), and the time inside a nested event loop (``event_loop``:
the wait for a worker, which handles events) to no section, so that the handlers it runs are charged to themselves
and not to the section that started the wait.

**What it records: aggregates only, never a timeline** (a privacy rule: a timeline per point would show a run's
shape). No timestamp per event, no sequence and no file or scan name; the names are the code's own and the widgets'
object names. The summary (``Recorder.summary``) holds:

- ``sections``: per name, how often it ran (``count``), its time in all (``total_s``, its own and its nested
  sections') and its longest (``max_s``);
- ``stalls``: their ``count``, ``total_s`` and ``max_s``; the time in them charged to no section (``unlabelled_s``);
  and ``by_section``, per name, the stalls it ran in (``count``, ``total_s``, ``max_s`` of those stalls), its own time
  in them (``self_s``) and how many of them it had the largest share of (``lead``). A stall in which no section ran,
  or whose time charged to no section is itself over the threshold, is also counted under ``'(unlabelled)'``;
- ``runs``, the runs recorded; ``wall_s``, their wall time in all; ``ticks``, the timer's own ticks in them;
  ``max_gap_s``, the longest gap between two ticks; and the settings (``tick_ms``, ``stall_ms``).

**When it records.** Only during a run: from the press of Fit lines (``run``, on ``MainWindow.mcaFitLines``), or
from the opening of a SPEC file once it is named (``MainWindow.openSpecFileNamed``, #828), until the window has
settled after it. The run's own code returning (done, refused or stopped) ends it, but the recording
goes on while the window says something of the run is still to come (``pending``: the automatic save, the Fit check's
play) and ``SETTLE_S`` longer; then the summary is written. Runs add up in one summary, written again after each. At
exit (``atexit``, the application's ``aboutToQuit``) a run still open is closed and the summary written, as a
fallback.

The measurement changes nothing it measures: no reduction, saved file, default or number."""
import atexit
import functools
import json
import logging
import os
import tempfile
import threading
import time

ENV = 'LSS_GUI_HEARTBEAT'
ENV_MS = 'LSS_GUI_HEARTBEAT_MS'
TICK_MS = 20                # the timer's interval
STALL_MS = 200              # a gap between two ticks longer than this is a stall (LSS_GUI_HEARTBEAT_MS)
SETTLE_S = 0.5              # how long the window must have nothing of the run to come before the run is closed
DEFAULT_NAME = 'lss_gui_heartbeat.json'
UNLABELLED = '(unlabelled)'
TIMER_NAME = 'lssHeartbeatTimer'
_ON_WORDS = ('1', 'on', 'yes', 'true')
_OFF_WORDS = ('', '0', 'off', 'no', 'false')

_rec = None                 # the Recorder while on (install), else None
_atexit_done = []


class _Null:
    """What ``section`` gives when off: a context that does nothing."""
    __slots__ = ()

    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


_NULL = _Null()


def output_path(env=None):
    """The summary's file from ``LSS_GUI_HEARTBEAT``, or None when it is off."""
    v = (os.environ if env is None else env).get(ENV, '')
    v = str(v).strip()
    if v.lower() in _OFF_WORDS:
        return None
    if v.lower() in _ON_WORDS:
        return os.path.join(tempfile.gettempdir(), DEFAULT_NAME)
    return v


def stall_ms(env=None):
    """The stall threshold in ms (``LSS_GUI_HEARTBEAT_MS``, else ``STALL_MS``)."""
    v = (os.environ if env is None else env).get(ENV_MS, '')
    try:
        ms = float(v)
    except (TypeError, ValueError):
        return float(STALL_MS)
    return ms if ms > 0 else float(STALL_MS)


def recorder():
    """The Recorder while the heartbeat is on, else None."""
    return _rec


def section(name):
    """``with heartbeat.section('name'):`` the time of the block, charged to ``name``. Off, or on another thread
    than the window's: nothing."""
    r = _rec
    if r is None:
        return _NULL
    return r.frame(name)


def event_loop():
    """``with heartbeat.event_loop():`` around a nested event loop (a wait for a worker): its time is charged to no
    section, so that the section that started the wait is not charged with what the loop handled."""
    r = _rec
    if r is None:
        return _NULL
    return r.frame(None)


def timed(name):
    """A decorator: every call of the function is the section ``name``. Only for functions called from Python or
    from a signal without arguments (the wrapper passes on every argument it is given)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            r = _rec
            if r is None:
                return fn(*a, **k)
            with r.frame(name):
                return fn(*a, **k)
        return wrapper
    return deco


def run(fn):
    """A decorator for the method that starts a run (``MainWindow.mcaFitLines``, ``MainWindow.openSpecFileNamed``): the
    recording opens when it is called, and the run is to end once it has returned, however (done, refused, stopped or
    raised); see ``Recorder``. Called while a run is going on (open, its method not yet returned: from inside it, or
    from a nested event loop of it), it is part of that run: it neither begins nor ends one, so it cannot close the
    outer run early. Called while a run is settling (its method returned), it begins again, as ``Recorder.begin``
    says."""
    @functools.wraps(fn)
    def wrapper(*a, **k):
        r = _rec
        if r is None or (r.is_open and not r.ended):
            return fn(*a, **k)
        r.begin()
        try:
            return fn(*a, **k)
        finally:
            r.end()
    return wrapper


def install(window, pending=None, labels=None):
    """Turn the heartbeat on for ``window`` (a QObject on the thread that runs it) when ``LSS_GUI_HEARTBEAT`` says so;
    the Recorder, or None when off (then nothing is made). ``pending()``: True while something of a run is still to
    come after its method returned. ``labels()``: {canvas or view: its name} for ``watch``, else the widgets' object
    names name them. A window made later replaces the one before."""
    global _rec
    path = output_path()
    if path is None:
        return None
    uninstall()
    _rec = Recorder(window, path, stall_ms(), pending=pending, labels=labels)
    if not _atexit_done:
        atexit.register(_at_exit)
        _atexit_done.append(True)
    try:
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(_at_exit)
    except Exception:       # noqa: BLE001 (atexit is the fallback)
        pass
    return _rec


def uninstall():
    """Turn the heartbeat off (its timer stopped), without writing."""
    global _rec
    r, _rec = _rec, None
    if r is not None:
        r.stop_timer()


def _at_exit():
    r = _rec
    if r is not None:
        r.finish()


def _new_stats():
    return [0, 0.0, 0.0]


def _add(stats, seconds):
    stats[0] += 1
    stats[1] += seconds
    if seconds > stats[2]:
        stats[2] = seconds


class _Frame:
    """One section entered: a context manager (``Recorder.frame``)."""
    __slots__ = ('rec', 'name', 't0')

    def __init__(self, rec, name):
        self.rec = rec
        self.name = name
        self.t0 = 0.0

    def __enter__(self):
        self.rec._enter(self)
        return self

    def __exit__(self, *exc):
        self.rec._exit(self)
        return False


class Recorder:
    """The heartbeat's state (see the module's text). Its numbers are aggregates; it keeps no event's time."""

    def __init__(self, window, path, stall_ms_, pending=None, labels=None, tick_ms=TICK_MS):
        self.window = window
        self.path = path
        self.stall_s = float(stall_ms_) / 1000.0
        self.tick_ms = int(tick_ms)
        self.pending = pending
        self.labels = labels
        self.thread = threading.get_ident()
        self.log = logging.getLogger('lss_reader')
        self.stack = []             # the frames entered, innermost last
        self.is_open = False        # a run is being recorded
        self.ended = False          # its method has returned; closed once the window has settled
        self.quiet_since = None
        self.sections = {}          # name -> [count, total s, max s]
        self.causes = {}            # name -> [count, total s, max s, self s, lead]
        self.stalls = _new_stats()
        self.unlabelled_s = 0.0
        self.runs = 0
        self.wall_s = 0.0
        self.ticks = 0
        self.max_gap = 0.0
        self.closed_at_exit = 0
        self.written = 0
        self._own = {}              # this interval: name (or UNLABELLED) -> its own seconds
        self._ran = set()           # this interval: the sections that ran
        self._mark = time.perf_counter()
        self._last = self._mark
        self._t_open = self._mark
        self._dirty = False
        self._watched = set()
        self.timer = None
        from PyQt5.QtCore import QTimer, Qt
        self.timer = QTimer(window)
        self.timer.setObjectName(TIMER_NAME)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(self.tick_ms)
        self.timer.timeout.connect(self.tick)

    # ---- sections ----

    def frame(self, name):
        if threading.get_ident() != self.thread:
            return _NULL
        return _Frame(self, name)

    def _charge(self, now):
        top = self.stack[-1].name if self.stack else None
        key = UNLABELLED if top is None else top
        self._own[key] = self._own.get(key, 0.0) + (now - self._mark)
        self._mark = now

    def _enter(self, f):
        now = time.perf_counter()
        self._charge(now)
        f.t0 = now
        self.stack.append(f)
        if f.name is not None:
            self._ran.add(f.name)

    def _exit(self, f):
        now = time.perf_counter()
        self._charge(now)
        if self.stack and self.stack[-1] is f:
            self.stack.pop()
        elif f in self.stack:
            self.stack.remove(f)
        if f.name is not None and self.is_open:
            _add(self.sections.setdefault(f.name, _new_stats()), now - f.t0)
            self._dirty = True

    # ---- runs ----

    def begin(self):
        """A run starts (the press of Fit lines): the recording opens, or stays open if a run is still settling."""
        self.ended = False
        self.quiet_since = None
        if self.is_open:
            return
        now = time.perf_counter()
        self._charge(now)
        self.is_open = True
        self.runs += 1
        self._t_open = self._last = now
        self._own = {}
        self._ran = {f.name for f in self.stack if f.name is not None}
        self._dirty = True
        try:
            with self.frame('heartbeat: watching the canvases'):     # its own cost, named
                self.watch()
        except Exception:       # noqa: BLE001 (an instrument: the run goes on unwatched)
            self.log.info('heartbeat: the canvases were not watched', exc_info=True)
        self.start_timer()

    def end(self):
        """The run's method has returned: the run is closed once the window has settled (``tick``)."""
        if self.is_open:
            self.ended = True
            self.quiet_since = None

    def tick(self):
        now = time.perf_counter()
        if not self.is_open:
            return
        self.ticks += 1
        self._beat(now)
        if self.ended:
            busy = False
            try:
                busy = bool(self.pending()) if self.pending is not None else False
            except Exception:   # noqa: BLE001
                busy = False
            if busy:
                self.quiet_since = None
            elif self.quiet_since is None:
                self.quiet_since = now
            elif now - self.quiet_since >= SETTLE_S:
                self.close()

    def _beat(self, now):
        """The interval since the last tick ends at ``now``: a stall if it is over the threshold."""
        self._charge(now)
        gap = now - self._last
        if gap > self.max_gap:
            self.max_gap = gap
        if gap > self.stall_s:
            self._stall(gap)
        self._own = {}
        self._ran = {f.name for f in self.stack if f.name is not None}
        self._last = now

    def _stall(self, gap):
        _add(self.stalls, gap)
        unl = self._own.get(UNLABELLED, 0.0)
        self.unlabelled_s += unl
        names = set(self._ran)
        if not names or unl > self.stall_s:
            names.add(UNLABELLED)
        for n in names:
            c = self.causes.setdefault(n, [0, 0.0, 0.0, 0.0, 0])
            c[0] += 1
            c[1] += gap
            c[2] = max(c[2], gap)
            c[3] += self._own.get(n, 0.0)
        if self._own:
            lead = max(sorted(self._own), key=lambda k: self._own[k])
            self.causes.setdefault(lead, [0, 0.0, 0.0, 0.0, 0])[4] += 1
        self._dirty = True

    def close(self, at_exit=False):
        """The run is over: the last interval counted, the timer stopped and the summary written."""
        if not self.is_open:
            return
        now = time.perf_counter()
        self._beat(now)
        self.wall_s += now - self._t_open
        self.is_open = False
        self.ended = False
        if at_exit:
            self.closed_at_exit += 1
        self.stop_timer()
        self.write()

    def finish(self):
        """At exit: a run still open is closed; anything not yet written is written."""
        if self.is_open:
            self.close(at_exit=True)
        elif self._dirty:
            self.write()

    def start_timer(self):
        try:
            if self.timer is not None:
                self.timer.start()
        except RuntimeError:        # the window, and its timer, are deleted
            self.timer = None

    def stop_timer(self):
        try:
            if self.timer is not None:
                self.timer.stop()
        except RuntimeError:
            self.timer = None

    # ---- the canvases ----

    def watch(self):
        """Name every canvas's draw and paint of the window (matplotlib's FigureCanvasQTAgg: ``draw``, ``draw_part``
        where it has one, ``paintEvent``; pyqtgraph's GraphicsView: ``paintEvent``), once per canvas, by its plot:
        ``labels()``'s name, else its object name or its nearest parent's. The draw is wrapped, not the request
        (draw_idle defers the work to the draw)."""
        from PyQt5.QtWidgets import QWidget
        import sys
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        pg = sys.modules.get('pyqtgraph')
        views = (pg.GraphicsView,) if pg is not None else ()
        named = {}
        if self.labels is not None:
            try:
                named = {id(k): v for k, v in (self.labels() or {}).items()}
            except Exception:       # noqa: BLE001
                named = {}
        for w in self.window.findChildren(QWidget):
            if id(w) in self._watched:
                continue
            if isinstance(w, FigureCanvasQTAgg):
                name = named.get(id(w)) or _widget_name(w)
                _wrap(w, 'draw', 'draw: ' + name)
                if hasattr(w, 'draw_part'):
                    _wrap(w, 'draw_part', 'draw part: ' + name)
                _wrap(w, 'paintEvent', 'paint: ' + name)
            elif views and isinstance(w, views):
                name = named.get(id(w)) or _widget_name(w)
                _wrap(w, 'paintEvent', 'paint: ' + name)
            else:
                continue
            self._watched.add(id(w))

    # ---- the summary ----

    def summary(self):
        """The aggregates as a dict (JSON-ready): see the module's text."""
        r6 = lambda v: round(float(v), 6)       # noqa: E731
        return dict(
            what='LSS_Reader2 GUI heartbeat (#743): aggregates only, no timeline',
            tick_ms=self.tick_ms, stall_ms=r6(1000 * self.stall_s), settle_s=SETTLE_S,
            runs=self.runs, wall_s=r6(self.wall_s), ticks=self.ticks, max_gap_s=r6(self.max_gap),
            open=bool(self.is_open), closed_at_exit=self.closed_at_exit,
            sections={n: dict(count=s[0], total_s=r6(s[1]), max_s=r6(s[2])) for n, s in sorted(self.sections.items())},
            stalls=dict(count=self.stalls[0], total_s=r6(self.stalls[1]), max_s=r6(self.stalls[2]),
                        unlabelled_s=r6(self.unlabelled_s),
                        by_section={n: dict(count=c[0], total_s=r6(c[1]), max_s=r6(c[2]), self_s=r6(c[3]), lead=c[4])
                                    for n, c in sorted(self.causes.items())}))

    def write(self, path=None):
        """Write the summary (to ``path``, else the heartbeat's file) and return its path; never raises."""
        path = path or self.path
        try:
            d = os.path.dirname(os.path.abspath(path))
            os.makedirs(d, exist_ok=True)
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(self.summary(), f, indent=1, sort_keys=True)
            os.replace(tmp, path)
        except Exception:           # noqa: BLE001 (an instrument must never stop the program)
            self.log.info('heartbeat: the summary was not written', exc_info=True)
            return None
        self._dirty = False
        self.written += 1
        return path


def _widget_name(w):
    """A widget's object name, else its nearest parent's that has one, else its class's name."""
    p = w
    while p is not None:
        try:
            n = p.objectName()
        except RuntimeError:
            break
        if n:
            return n
        p = p.parentWidget()
    return type(w).__name__


def _wrap(obj, attr, name):
    """``obj.attr`` replaced, on this object only, by the same call inside ``section(name)``."""
    real = getattr(obj, attr)

    def timed_call(*a, **k):
        r = _rec
        if r is None:
            return real(*a, **k)
        with r.frame(name):
            return real(*a, **k)
    timed_call.heartbeat_real = real
    setattr(obj, attr, timed_call)
