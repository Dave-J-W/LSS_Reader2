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
``error`` is then ``Cancelled``. With ``soft_stop_s`` (a soft stop, opt-in: Compare presets, whose Stop keeps the
presets finished) the cancel is passed to the child's Progress instead, and the job's own result comes back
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
Since #739 step 9 Fit lines runs them through the one entry of the fit (``fitcore.model``): given ``po`` they call its
first half, ``fit_sum``, and ``fit_elements_job`` its second, ``fit_rest`` (``lss_core.fitlines.Plan.engine_kwargs``);
the entry's ``on_xeray`` and ``on_fit`` (#807 gave ``fit_sum`` its ``on_xeray``) emit the same two kinds. With ``po``
and ``live`` each point also goes out as ``('point', k, fitlines.LivePoint)`` (#743: every display fills in point by
point), and ``fit_elements_job`` takes ``live`` too.
``partner_areas``: the Fit check's partner areas (#743), off the window's thread. ``read_experiment``: the window's
Experiment of a SPEC file read ahead when the file is opened (#743 step 4). ``count_spectra_paths``: the spectra in
the open file's MCA files, counted when the file is opened (#828 (b)).

A spare process is kept waiting, its imports made (``WARM``), so that a job does not wait the 1-2 s a process takes to
start on Windows: ``warm()`` starts one (the window does at its start, when worker processes are on); a job takes it,
and a new spare is started for the next. ``stop()`` ends the spare (the program's exit, tests).

In the child, ``progress.emit(obj)`` sends ``obj`` back at once (a result as it is made, for the window to show
before the job ends); the parent keeps them in ``ProcessTask.partials`` (a deque), in order.
"""
import collections
import io
import multiprocessing
import pickle
import sys
import threading
import time

from . import progress as progressmod

SEND_EVERY = 0.15        # s between the child's progress messages
SOFT_STOP_S = 10.0       # s a soft stop waits for the job's partial result (Compare presets) before ending it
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
    global _IN_CHILD
    _IN_CHILD = True                             # (read_experiment: its pair sent back with its layout)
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
    ``SOFT_STOP_S`` for Compare presets) asks the child's job to stop instead: its Progress is cancelled, a job
    that catches that returns what it finished, and that result is ``result`` (``stopped`` True, ``error`` None); a
    job that does not ends with its own Cancelled. Without a result within ``soft_stop_s`` seconds of the cancel, the
    process is ended and ``error`` is StopTimedOut (a Cancelled). ``kill()`` ends it at once in either mode (the
    window's close, MainWindow.closeEvent).

    ``stopped`` says only that Stop was pressed and the job's result then came back: it can be True on a complete
    result, when Stop came just as the job finished. Whether points are missing is the result's to say (the
    window passes ``stopped`` to ``mcacompare.build``).
    ``progress.keeps_partial`` is True for a soft stop, so that the status bar's Cancel says it keeps the points
    finished."""

    def __init__(self, fn, args=(), kwargs=None, label='', progress=None, track=True, soft_stop_s=None):
        self.fn, self.args, self.kwargs = fn, tuple(args), dict(kwargs or {})
        self.progress = progress if progress is not None else progressmod.Progress(label, track=track)
        self.progress.update(done=0, total=_SCALE)
        self.label = label or self.progress.label
        self.soft_stop_s = None if soft_stop_s is None else float(soft_stop_s)
        if self.soft_stop_s is not None:
            self.progress.keeps_partial = True   # the status bar's Cancel says Stop keeps the parts finished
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
    is True (the status bar's Cancel then says Stop keeps the parts finished). ``progress``: the caller's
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

def fit_line_series(progress, data, options, live=False, po=None, spectra=None, element_options=None, pileup=None,
                    **kwargs):
    """``fluorescence.fit_line_series(data, options, progress=progress, **kwargs)``: the MCA tab's Fit lines.
    ``live``: each fit emitted as it is made (``progress.emit``; the module's docstring).

    With ``po`` (the one entry's options, ``fitlines.Plan.engine_options``; #739 step 9): the first half of the one
    entry instead, ``fitcore.model.fit_sum`` (``mcaelements_fit.fit_sum``), as the window and the Experiment layout
    run Fit lines since; ``kwargs`` are then its keywords (``fitlines.Plan.engine_kwargs``), ``spectra`` and
    ``element_options`` the elements and the window's options for them, used where the preset's model fits the
    elements in this half. ``options`` is the plan's (``po``'s sum options are the same). ``live`` emits the same
    two kinds through the entry's ``on_xeray`` and ``on_fit``. It also emits ``('point', k, fitlines.LivePoint)``
    for each point (#743), made with the plan's pile-up correction ``pileup`` (not passed to the fit)."""
    if po is not None:
        from . import mcaelements_fit
        if live:
            from . import fitlines
            first = po.fit.get('model', 'two-models') != 'two-models' and element_options is not None
            rows = fitlines.LiveRows(data, spectra if first else None, pileup)

            def on_xeray(k, fit):
                rows.on_xeray(k, fit)
                progress.emit(('xeray', k, fit))

            def on_fit(k, fit):
                progress.emit(('fit', k, fit))
                if not rows.elements:            # the sum alone at this point: its row now
                    progress.emit(('point', k, rows.sum_point(k, fit)))
            kwargs['on_xeray'] = on_xeray
            kwargs['on_fit'] = on_fit
            if rows.elements:                    # 'per-element', 'fit-lines': the engine's point, elements and all
                kwargs['on_point'] = lambda k, pf: progress.emit(('point', k, rows.engine_point(k, pf, 'sum')))
        return mcaelements_fit.fit_sum(data, po, spectra, element_options, progress=progress, **kwargs)
    from .fitcore import fluorescence
    if live:
        kwargs['on_xeray'] = lambda k, fit: progress.emit(('xeray', k, fit))
        kwargs['on_fit'] = lambda k, fit: progress.emit(('fit', k, fit))
    return fluorescence.fit_line_series(data, options, progress=progress, **kwargs)


def fit_line_series_recommended(progress, data, options, live=False, po=None, spectra=None, element_options=None,
                                pileup=None, **kwargs):
    """``fluorescence.fit_line_series_recommended(..., progress=progress)``: Fit lines with the method from the
    conditions (#485). With ``po``: through the one entry, as ``fit_line_series`` (``kwargs`` then carry
    ``recommend=True``). ``live`` (#743 (d), the owner's m743d, 2026-12-20): the recommender's hooks emit each try as
    it starts, ``('method', i, words)`` (i from 1; ``fitlines.method_words``), then each point's fit as that try makes
    it, ``('fit', k, fit)`` and ``('point', k, fitlines.LivePoint)`` (the sum's row, corrected with ``pileup``, the
    plan's correction, not passed to the fit). The tries run in turn on this thread and k is the series' point index
    in every try (gidder's guarantees on #875), so a try's fits replace the last one's point for point. The result does
    not depend on them; the per-element points are not sent here (the recommender keeps the engine's on_point
    silent)."""
    if live:
        from . import fitlines
        rows = fitlines.LiveRows(data, None, pileup)
        tries = []

        def on_method(method):
            tries.append(method)
            progress.emit(('method', len(tries), fitlines.method_words(method)))

        def on_fit(k, fit):
            progress.emit(('fit', k, fit))
            progress.emit(('point', k, rows.sum_point(k, fit)))
        kwargs['on_method'] = on_method
        kwargs['on_fit'] = on_fit
    if po is not None:
        from . import mcaelements_fit
        return mcaelements_fit.fit_sum(data, po, spectra, element_options, progress=progress, **kwargs)
    from .fitcore import fluorescence
    return fluorescence.fit_line_series_recommended(data, options, progress=progress, **kwargs)


def fit_elements_job(progress, spectra, total, options, sum_result=None, po=None, named=False, live=False,
                     pileup=None):
    """Fit lines' second half (#570; #739 step 9): the elements of ``spectra`` after the sum ``total``, from the sum's
    result ``sum_result`` (made and drawn first, owner 2026-12-10: not fitted again), through the one entry
    (``mcaelements_fit.fit_rest``, ``fitcore.model.fit_rest``), which also names the main result. Under 'two-models'
    the fit code's per-element fit runs here, stepped through its parts since xrf-fitbench #56 (the pull request that
    made the scatter's fits faster and passed them the progress): Cancel stops the job between any of them (a job in
    a process of its own is ended at once all the same). A failure of the fit code's stage returns the sum with no
    elements and ``failed`` saying why. ``po``: the entry's options (``fitlines.Plan.engine_options``). Returns the
    ``ElementsFit``; with ``named`` (Fit lines' run: the window, ``fitlines.run_elements``) ``fit_rest``'s dict:
    'elements' (the ``ElementsFit``), 'main', 'main_asked', 'model', 'words' (``fitlines.take_main``).
    ``sum_result`` None (a script's): the sum is fitted first, ``mcaelements_fit.fit_elements``, and its
    ``ElementsFit`` returned. ``live`` (the window's Fit lines, #743): each point of the elements' fit emitted as it
    is made, ``('point', k, fitlines.LivePoint)``, corrected with ``pileup``, the plan's correction (under
    'two-models', where the engine runs here; under the other models the first job emitted them)."""
    from . import mcaelements_fit
    if sum_result is None:
        return mcaelements_fit.fit_elements(spectra, total, options, progress=progress)
    on_point = None
    if live:
        from . import fitlines
        rows = fitlines.LiveRows(total, spectra, pileup)
        on_point = lambda k, pf: progress.emit(('point', k, rows.engine_point(k, pf, 'elements')))  # noqa: E731
    out = mcaelements_fit.fit_rest(spectra, total, options, sum_result, po, progress=progress, on_point=on_point)
    return out if named else out['elements']


def partner_areas(progress, spectra, pl, half, main_fwhm, main_kev, lines_fit, default_options):
    """The Fit check's partner areas (#743): ``fitlines.partner_areas`` with the same arguments, unchanged, as a job,
    so that the window asks for them and draws them when they come (``MainWindow.mcaPartnerFits``). ``progress`` is
    not used: the fit has no steps to report, and a cancelled process is ended at once."""
    from . import fitlines
    return fitlines.partner_areas(spectra, pl, half, main_fwhm, main_kev, lines_fit, default_options)


def read_experiment(progress, spec):
    """The window's (key, Experiment) of SPEC file ``spec``, read ahead when the file is opened (#743 step 4):
    ``experiment.experiment_now(spec, None)``, the pair ``MainWindow.specExperiment`` then keeps up to date. In a
    process of its own (worker processes on), because a thread's parse shares the window's GIL and lengthened the
    window's own work at the opening. In a process the pair is sent back with its arrays' layout kept
    (``_ViewsKept``): a scan's columns are views of one array in a new reading, and a plain pickle would send each
    as a copy of its own, the same values with other strides, which BLAS may sum in another order. The caller gets
    the pair either way. ``progress`` is not used: the reading has no steps to report, and a process no longer
    wanted is ended at once."""
    from .experiment import experiment_now
    pair = experiment_now(spec, None)
    return _ViewsKept(pair) if _IN_CHILD else pair


def count_spectra_paths(progress, paths):
    """{path: (size, spectra)} of MCA files ``paths``, counted off the window's thread when a SPEC file is opened
    (#828 (b), ``MainWindow.mcaCountStart``): each file's size (``os.stat``) taken just before its spectra are counted
    (``mcafiles.count_spectra``), as the window's own count cache (``MainWindow.dataCounts``) takes them, so that a
    file that grew after its count is seen to have grown. A file that cannot be stat'ed is left out (the window then
    counts it as it always does: absent, no spectra). ``progress``: the files counted so far; on a thread, a count no
    longer wanted (cancelled) stops at the next file (Cancelled), and a process no longer wanted is ended at once."""
    import os
    from . import mcafiles
    paths = list(paths)
    out = {}
    for k, path in enumerate(paths):
        progress.update(done=k, total=len(paths))
        try:
            size = os.stat(path).st_size
        except OSError:
            continue
        out[path] = (size, mcafiles.count_spectra(path))
    return out


# ---- arrays sent back with their layout: a view stays a view of its base ---------------------------------------

_IN_CHILD = False        # True in a job's process (_child)


def _view(root, offset, shape, strides, dtype):
    """The view ``_ViewPickler`` sent: of ``root``, at byte ``offset``, with its shape, strides and dtype."""
    import numpy as np
    return np.ndarray(shape, dtype, buffer=root, offset=offset, strides=strides)


class _ViewPickler(pickle.Pickler):
    """A pickler that sends a numpy view of a C-contiguous array as (its base, where it lies in it), the base once
    however many views share it (the pickle's memo), so that the views are views again, with their strides, when
    loaded. Anything else as pickle sends it."""

    def reducer_override(self, obj):
        np = sys.modules.get('numpy')
        if np is None or type(obj) is not np.ndarray or obj.dtype.hasobject or obj.size == 0:
            return NotImplemented
        root = obj.base
        if type(root) is not np.ndarray:
            return NotImplemented
        while type(root.base) is np.ndarray:
            root = root.base
        if not root.flags.c_contiguous or root.dtype.hasobject:
            return NotImplemented
        offset = obj.__array_interface__['data'][0] - root.__array_interface__['data'][0]
        lo = offset + sum(min(0, (n - 1) * s) for n, s in zip(obj.shape, obj.strides))
        hi = offset + sum(max(0, (n - 1) * s) for n, s in zip(obj.shape, obj.strides)) + obj.itemsize
        if lo < 0 or hi > root.nbytes:
            return NotImplemented
        return _view, (root, offset, obj.shape, obj.strides, obj.dtype)


def _views_loaded(data):
    return pickle.loads(data)


class _ViewsKept:
    """``obj``, pickled by ``_ViewPickler``; loaded, it is ``obj`` itself (not this wrapper)."""

    def __init__(self, obj):
        self.obj = obj

    def __reduce__(self):
        buf = io.BytesIO()
        _ViewPickler(buf, protocol=pickle.HIGHEST_PROTOCOL).dump(self.obj)
        return _views_loaded, (buf.getvalue(),)
