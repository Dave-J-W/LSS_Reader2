"""One long job in a process of its own, with progress and a Stop that takes effect at once (owner, 2026-12-08:
"the GUI is too slow when 'fit lines' is running. it's unusable. There doesn't seem to be a 'stop fitting' button
anywhere").

Why a process: Fit lines on a worker thread (``lss_core.progress.BackgroundTask``) runs scipy's fits, whose loops
are Python, so the thread holds the GIL nearly all the time; the window's thread, which paints in Python too
(pyqtgraph) and handles events every 20 ms, waits for the GIL at every step, and the window crawls. In a process of
its own the job holds its own GIL. Why not the pool (``lss_core.procpool``): a running pool task cannot be stopped,
and the pool's workers serve other work; a process made for the job is ended by Stop at once (1-2 s to start on
Windows, against tens of seconds of fitting).

``ProcessTask(fn, args, kwargs, label)`` has ``BackgroundTask``'s interface (``progress``, tracked for the status bar;
``done``, ``result``, ``error``, ``seconds``, ``cancelled``, ``wait``, ``cancel``, ``get``). ``fn(progress, *args,
**kwargs)`` runs in a spawned process with a Progress of its own, whose fraction and text are sent back about every
0.15 s and copied into ``progress``. Cancel (``cancel()`` or the status bar's Cancel on ``progress``) ends the process;
``error`` is then ``Cancelled``. With ``soft_stop_s`` (a soft stop, opt-in: the Alternative fits, whose Stop keeps the
points finished) the cancel is passed to the child's Progress instead, and the job's own result comes back
(``stopped``), within that bound or the process is ended (``StopTimedOut``); ``kill()`` ends it at once (the
window's close). ``fn``, the arguments and the result must pickle, and ``fn`` must be a module-level function of a
module that does not import Qt (the child never imports the window).

``start(fn, args, kwargs, label)``: a ProcessTask, or a BackgroundTask (a thread) when worker processes are off (the
pool was not started: ``$LSS_READER_PROCESSES=0``, as in the test suite, or Preferences' "on worker processes" off)
or a process cannot be started.
Either gives the same numbers: the same function on the same data.

``fit_line_series`` and ``fit_line_series_recommended``: the MCA tab's Fit lines, as such functions. With
``live=True``, ``fit_line_series`` emits each spectrum's fit as it is made: ``('xeray', k, XeRayFit)``, then
``('fit', k, peaks.FitResult)`` (``fluorescence.fit_line_series``' ``on_xeray`` and ``on_fit``), for the window to
draw before the job ends; the result does not depend on it. ``fit_line_series_recommended`` takes ``live`` and
ignores it: its core function has no such hooks yet.

A spare process is kept waiting, its imports made (``WARM``), so that a job does not wait the 1-2 s a process takes to
start on Windows: ``warm()`` starts one (the window does at its start, when worker processes are on); a job takes it,
and a new spare is started for the next. ``stop()`` ends the spare (the program's exit, tests).

In the child, ``progress.emit(obj)`` sends ``obj`` back at once (a result as it is made, for the window to show
before the job ends); the parent keeps them in ``ProcessTask.partials`` (a deque), in order.
"""
import collections
import multiprocessing
import threading
import time

from . import progress as progressmod

SEND_EVERY = 0.15        # s between the child's progress messages
SOFT_STOP_S = 10.0       # s a soft stop waits for the job's partial result (the Alternative fits) before ending it
_SCALE = 1000.0          # the parent's Progress counts the child's fraction in thousandths
WARM = ('numpy', 'scipy.optimize', 'lss_core.fitcore.fluorescence', 'lss_core.fitcore.peaks')

_lock = threading.Lock()
_spare = None            # (process, connection) of the spare waiting for a job, or None


def _spare_main(conn, warm, stop_event=None):
    """A spare: make the imports, then wait for one job (fn, args, kwargs) and run it; None ends it. ``stop_event``:
    the soft stop's request, inherited at the spare's start (one spare serves one job)."""
    import importlib
    for m in warm:
        try:
            importlib.import_module(m)
        except Exception:
            pass
    try:
        job = conn.recv()
    except (EOFError, OSError):
        return
    if job is None:
        return
    _child(conn, *job, stop_event=stop_event)


def _new_spare():
    """(process, connection, stop event) of a new spare. The event is made with the process and inherited: spawn's
    synchronisation objects cannot be sent through a pipe, and a second thread reading the child's connection while
    its report thread writes it is not documented as safe."""
    ctx = multiprocessing.get_context('spawn')
    parent, child = ctx.Pipe(duplex=True)
    ev = ctx.Event()
    proc = ctx.Process(target=_spare_main, args=(child, WARM, ev), daemon=True, name='lss-job')
    proc.start()
    child.close()
    return proc, parent, ev


def warm():
    """Start a spare process for the next job, if none waits (in the background: returns at once)."""
    def make():
        global _spare
        with _lock:
            if _spare is not None and _spare[0].is_alive():
                return
            try:
                _spare = _new_spare()
            except Exception:
                _spare = None
    threading.Thread(target=make, name='lss-job-warm', daemon=True).start()


def _take_spare():
    global _spare
    with _lock:
        s, _spare = _spare, None
    if s is not None and not s[0].is_alive():
        s = None
    return s


def stop():
    """End the spare process, if any."""
    s = _take_spare()
    if s is not None:
        try:
            s[1].send(None)
        except Exception:
            pass
        s[0].join(1.0)
        if s[0].is_alive():
            s[0].terminate()


class JobFailed(RuntimeError):
    """The job's process ended without a result (killed, out of memory), or its result could not be sent back."""


class StopTimedOut(progressmod.Cancelled):
    """A soft stop's bound (``soft_stop_s``) passed after Stop without the job's result: the process was ended and
    nothing is kept. A Cancelled, so that callers that catch Cancelled still do."""


def _child(conn, fn, args, kwargs, stop_event=None):
    """In the child: run ``fn`` with a Progress of its own, sending ('p', fraction, text) now and then, ('f', obj)
    for each ``progress.emit(obj)``, then ('r', result) or ('e', error). ``stop_event`` set (a soft stop): the report
    thread cancels the child's Progress at its next tick, so the job's next ``step``/``update``/``check`` raises
    Cancelled; a job that catches it returns what it finished."""
    p = progressmod.Progress('job')
    send_lock = threading.Lock()

    def emit(obj):
        with send_lock:
            conn.send(('f', obj))
    p.emit = emit
    stop = threading.Event()

    def report():
        last = None
        while not stop.wait(SEND_EVERY):
            if stop_event is not None and not p.cancelled and stop_event.is_set():
                p.cancel()
            s = p.snapshot()
            now = (s.fraction, s.text)
            if now != last:
                try:
                    with send_lock:
                        conn.send(('p',) + now)
                except Exception:
                    return
                last = now
    t = threading.Thread(target=report, daemon=True)
    t.start()
    try:
        out = ('r', fn(p, *args, **kwargs))
    except BaseException as e:                   # handed to the parent, which raises it from get()
        out = ('e', e)
    finally:
        stop.set()
        t.join(1.0)
    try:
        with send_lock:
            conn.send(out)
    except Exception as e:                       # a result or error that does not pickle
        conn.send(('e', JobFailed('the job\'s %s could not be sent back: %s'
                                     % ('result' if out[0] == 'r' else 'error', e))))
    conn.close()


class ProcessTask:
    """``fn(progress, *args, **kwargs)`` in a process of its own; see the module's docstring.

    ``soft_stop_s``: None (the default, Fit lines' jobs) ends the process at once on cancel. A number (a soft stop,
    ``SOFT_STOP_S`` for the Alternative fits) asks the child's job to stop instead: its Progress is cancelled, a job
    that catches that returns what it finished, and that result is ``result`` (``stopped`` True, ``error`` None); a
    job that does not ends with its own Cancelled. Without a result within ``soft_stop_s`` seconds of the cancel, the
    process is ended and ``error`` is StopTimedOut (a Cancelled). ``kill()`` ends it at once in either mode (the
    window's close, MainWindow.closeEvent).

    ``stopped`` says only that Stop was pressed and the job's result then came back: it can be True on a complete
    result, when Stop came just as the job finished. Whether points are missing is the result's to say (the
    window passes ``stopped`` to ``mcameta.build_alternatives``, whose ``partial`` is stopped with points missing).
    ``progress.keeps_partial`` is True for a soft stop, so that the status bar's Cancel says it keeps the points
    finished."""

    def __init__(self, fn, args=(), kwargs=None, label='', progress=None, track=True, soft_stop_s=None):
        self.fn, self.args, self.kwargs = fn, tuple(args), dict(kwargs or {})
        self.progress = progress if progress is not None else progressmod.Progress(label, track=track)
        self.progress.update(done=0, total=_SCALE)
        self.label = label or self.progress.label
        self.soft_stop_s = None if soft_stop_s is None else float(soft_stop_s)
        if self.soft_stop_s is not None:
            self.progress.keeps_partial = True   # the status bar's Cancel says Stop keeps the points finished
        self.result = None
        self.error = None
        self.seconds = None
        self.stopped = False                     # Stop was pressed and the job's result came back: perhaps whole,
        #                                          when Stop came as it finished (the result says: ``partial``)
        self.partials = collections.deque()
        self._kill = False
        self._done = threading.Event()
        self._t = time.perf_counter()
        spare = _take_spare()
        try:
            if spare is None:
                spare = _new_spare()
            self.process, self._conn, self._stop_event = spare
            self._conn.send((fn, self.args, self.kwargs))
        except BaseException:
            self.progress.finish()
            self._done.set()
            raise
        warm()                                   # the next job's spare
        self.thread = threading.Thread(target=self._watch, name='lss-job-watch', daemon=True)
        self.thread.start()

    def _watch(self):
        """In the parent: copy the child's progress, take its result, end it when cancelled (at once, or after a soft
        stop's bound)."""
        deadline = None
        try:
            while True:
                if self._kill or (self.progress.cancelled and self.soft_stop_s is None):
                    self._end()
                    self.error = progressmod.Cancelled('cancelled')
                    return
                if self.progress.cancelled:
                    if deadline is None:
                        self._stop_event.set()
                        deadline = time.monotonic() + self.soft_stop_s
                    elif time.monotonic() >= deadline:
                        if self._last_look():            # what was already waiting in the pipe ended the job
                            return
                        self._end()
                        self.error = StopTimedOut('cancelled: no result within %g s of Stop' % self.soft_stop_s)
                        return
                try:
                    ready = self._conn.poll(0.05)
                    msg = self._conn.recv() if ready else None
                except (EOFError, OSError):
                    self.error = (progressmod.Cancelled('cancelled') if self.progress.cancelled else
                                  JobFailed('the fitting process ended without a result (exit code %s)'
                                               % self.process.exitcode))
                    return
                if msg is None:
                    if not self.process.is_alive() and not self._conn.poll(0):
                        self.error = JobFailed('the fitting process ended without a result (exit code %s)'
                                                  % self.process.exitcode)
                        return
                    continue
                if self._take(msg, deadline is not None):
                    return
        finally:
            self.seconds = time.perf_counter() - self._t
            try:
                self._conn.close()
            except OSError:
                pass
            self.process.join(2.0)
            if self.process.is_alive():
                self._end()
            self.progress.finish()
            self._done.set()

    def _take(self, msg, soft_stopped):
        """Take one of the child's messages; True when it ended the job (its result or its error)."""
        kind = msg[0]
        if kind == 'f':
            self.partials.append(msg[1])
        elif kind == 'p':
            f, text = msg[1], msg[2]
            try:
                self.progress.update(done=None if f is None else f * _SCALE, text=text or None)
            except progressmod.Cancelled:
                pass
        elif kind == 'r':
            self.result = msg[1]
            self.stopped = soft_stopped
            return True
        else:
            self.error = msg[1]
            return True
        return False

    def _last_look(self, most=10000):
        """At a soft stop's bound, before the process is ended: take what is already waiting in the pipe (``poll(0)``,
        no wait), so that a result sent just before the bound is kept. True when it ended the job. At most ``most``
        messages: a child that keeps sending is ended all the same."""
        for _ in range(most):
            try:
                if not self._conn.poll(0):
                    return False
                msg = self._conn.recv()
            except (EOFError, OSError):
                return False
            if self._take(msg, True):
                return True
        return False

    def _end(self):
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(2.0)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1.0)

    @property
    def done(self):
        return self._done.is_set()

    @property
    def cancelled(self):
        return isinstance(self.error, progressmod.Cancelled)

    def wait(self, timeout=None):
        return self._done.wait(timeout)

    def cancel(self):
        self.progress.cancel()

    def kill(self):
        """End the process at once, in either mode (no result is kept): the window's close (MainWindow.closeEvent)."""
        self._kill = True
        self.progress.cancel()

    def get(self, timeout=None):
        if not self._done.wait(timeout):
            raise TimeoutError('%s still running after %s s' % (self.label or 'task', timeout))
        if self.error is not None:
            raise self.error
        return self.result


def start(fn, args=(), kwargs=None, label='', soft_stop_s=None, progress=None):
    """A ProcessTask for ``fn``, or a BackgroundTask (a thread) when worker processes are off or a process cannot be
    started; see the module's docstring. ``soft_stop_s``: ProcessTask's; a thread ignores it, as it already stops
    softly (the job and the window share one Progress). With ``soft_stop_s``, either task's ``progress.keeps_partial``
    is True (the status bar's Cancel then says Stop keeps the points finished). ``progress``: the caller's
    lss_core.progress.Progress (the experiment layout's Stop, #399): cancelling it stops the job, a process at once;
    None makes one, tracked for the status bar, as before."""
    from . import procpool
    if procpool.state() != 'off':
        try:
            return ProcessTask(fn, args, kwargs, label=label, soft_stop_s=soft_stop_s, progress=progress)
        except Exception:                         # no process (a frozen build without freeze_support, a limit)
            pass
    if progress is None:
        progress = progressmod.Progress(label, track=True)
    progress.keeps_partial = soft_stop_s is not None
    return progressmod.BackgroundTask(fn, args, kwargs, label=label, progress=progress)


# ---- the jobs: module-level, so that they pickle --------------------------------------------------------------

def fit_line_series(progress, data, options, live=False, **kwargs):
    """``fluorescence.fit_line_series(data, options, progress=progress, **kwargs)``: the MCA tab's Fit lines.
    ``live``: each fit emitted as it is made (``progress.emit``; the module's docstring)."""
    from .fitcore import fluorescence
    if live:
        kwargs['on_xeray'] = lambda k, fit: progress.emit(('xeray', k, fit))
        kwargs['on_fit'] = lambda k, fit: progress.emit(('fit', k, fit))
    return fluorescence.fit_line_series(data, options, progress=progress, **kwargs)


def fit_line_series_recommended(progress, data, options, live=False, **kwargs):
    """``fluorescence.fit_line_series_recommended(..., progress=progress)``: Fit lines with the method from the
    conditions (#485). ``live`` is ignored: the core function has no hooks for it."""
    from .fitcore import fluorescence
    return fluorescence.fit_line_series_recommended(data, options, progress=progress, **kwargs)


def fit_elements_job(progress, spectra, total, options, sum_result=None):
    """``mcaelements_fit.fit_elements(spectra, total, options, progress=progress)``: the seven MCA elements and their
    sum (#570). Two stages: the sum, as Fit lines fits it (stepped per spectrum), then fitbench's per-element fit
    (``lss_core.fitcore.elements``), stepped through its parts since xrf-fitbench #56 (the pull request that made the
    scatter's fits faster and passed them the progress): Cancel stops the job between any of them (a job in a process
    of its own is ended at once all the same). A failure of
    fitbench's stage returns the sum with no elements and ``failed`` saying why (``mcaelements_fit.fit_elements``).
    ``sum_result``: the sum's fit already made and drawn (Fit lines, owner 2026-12-10): only fitbench's stage runs."""
    from . import mcaelements_fit
    return mcaelements_fit.fit_elements(spectra, total, options, progress=progress, sum_result=sum_result)


def fit_alternatives_job(progress, x, ys, window, rates):
    """fitbench's candidate shapes on each point (#570, the MCA tab's Alternative fits):
    ``lss_core.fitcore.shapes.fit_candidates_series(x, ys, window=window, rates_mcps=rates, progress=..., stop=...)``.
    ``x``: the full energy axis (keV); ``ys``: the raw summed counts of the chosen elements, one whole spectrum per
    point; ``window``: Fit lines' (lo, hi) keV; ``rates``: the summed rate per point (Mcps), or None.

    fitbench's ``progress(i, n)`` (gidder: ``i`` the points done, 1..n, after each point, and once ``progress(0, n)``
    after the sum is fitted, before the first point: no step) sets the job's progress; its ``stop()``, checked
    between points, is True once the job is cancelled, and fitbench then returns the points it finished: so a cancel
    caught here (``Cancelled`` from ``check``) does not raise, and the job returns that partial ``CandidateSeries``
    (it pickles: it crosses the process boundary; in a worker process, ``soft_stop_s`` brings it back). The module is imported here only; without it
    (before gidder's sync) the job raises ImportError, and the window does not offer it
    (``mcameta.alternatives_available``). No stand-in numbers are made."""
    import importlib
    shapes = importlib.import_module('lss_core.fitcore.shapes')
    fit = getattr(shapes, 'fit_candidates_series', None)
    if fit is None:
        raise ImportError("lss_core.fitcore.shapes has no fit_candidates_series yet (fitbench, gidder's sync)")
    p = progressmod.ensure(progress)
    n = len(ys)
    p.start(total=n, text='Fitting the alternative shapes')

    def on_point(i, total):
        if i <= 0:                               # the sum is fitted, no point yet: nothing to step
            return
        try:
            p.update(done=min(float(i), float(total)), total=float(total))
        except progressmod.Cancelled:
            pass                                 # stop() says so at fitbench's next check

    def stop():
        try:
            p.check()
        except progressmod.Cancelled:
            return True
        return False
    return fit(x, ys, window=window, rates_mcps=rates, progress=on_point, stop=stop)
