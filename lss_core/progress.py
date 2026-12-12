"""Progress, cancellation and work on several threads, without Qt (#398, the owner, 2026-12-03: "functional
status bar (percent complete displays)" for the reduction and fitting, "and better multi threading
utilization").

The window shows a long task's percent complete in its status bar, with a Cancel button; a script can watch the
same object. Work reports into a ``Progress``; the window reads it from its own thread by polling (as it polls the
GID patch job, ``gidbackground``), so no Qt signal crosses threads and a window closed mid-run never meets a Qt
thread still running.

- ``Progress``: thread-safe; the fraction done (None while unknown), a short text, stages that are parts of the
  whole (``stage``), and a cancel flag shared by the whole tree. ``step`` and ``check`` raise ``Cancelled`` once
  the user cancelled.
- ``ensure(p)``: ``p``, or a silent ``Progress`` when ``p`` is None, so core code never tests for None.
- ``workers(n)``: how many threads to use: ``n``, else ``$LSS_READER_WORKERS``, else a default set with
  ``set_default_workers`` (nothing sets one yet: there is no window preference for it), else the CPUs, at most 8.
- ``parallel_map(fn, items)``: ``[fn(x) for x in items]`` on a pool of threads (or processes), results in item
  order, the first exception by item order raised, the progress stepped once per item. One worker, one item, or
  a call from inside another ``parallel_map``'s worker: a plain loop on the calling thread.
- ``BackgroundTask(fn)``: ``fn(progress, *args, **kwargs)`` on a daemon thread; ``done``, ``result``, ``error``,
  ``wait``, ``cancel``, ``get``.
- ``tracked()``: the unfinished tasks started with ``track=True`` (every ``BackgroundTask`` by default): what the
  window's status bar shows.

Results never depend on the number of workers: each item is computed by the same code alone, and the results are
put back in item order.
"""
import collections
import itertools
import os
import threading
import time
import weakref
from collections import namedtuple
from concurrent import futures

ENV_WORKERS = 'LSS_READER_WORKERS'
MAX_DEFAULT_WORKERS = 8

_default_workers = None            # set_default_workers (no caller yet); None: the CPUs
_pool_thread = threading.local()   # .active: this thread is a parallel_map worker (nested maps run in it)
_tracked = weakref.WeakSet()
_tracked_lock = threading.Lock()
_order = itertools.count()          # the tie-break of tracked(): time.monotonic() ticks every ~15 ms on Windows (#497)

Snapshot = namedtuple('Snapshot', 'label fraction text elapsed remaining finished cancelled')
Snapshot.__doc__ = """What the status bar draws: ``fraction`` in [0, 1] or None (not known: a busy bar),
``elapsed`` and ``remaining`` in seconds (``remaining`` None until it can be estimated)."""


class Cancelled(Exception):
    """The user cancelled the task (``Progress.cancel``): raised by ``Progress.step``, ``update`` and ``check``."""


class Progress:
    """How far a task is. ``total`` units of work (None: not known); ``step`` adds done units; a ``stage`` of
    ``weight`` units is a child Progress whose own fraction counts as that many of this one's units until it
    finishes, then all of them. One lock and one cancel flag per tree, so any part may be read, stepped or
    cancelled from any thread."""

    #: True for a task whose Cancel keeps what it finished (a soft stop, ``procjob.start(..., soft_stop_s=...)``):
    #: the status bar's Cancel tooltip then says so. Only what the status bar says; the task's stop is its own.
    keeps_partial = False

    def __init__(self, label='', total=None, text='', track=False, _parent=None, _weight=0.0):
        self.label = label
        self._parent = _parent
        self._weight = float(_weight)
        self._lock = threading.RLock() if _parent is None else _parent._lock
        self._cancel = threading.Event() if _parent is None else _parent._cancel
        self._total = None if total is None else float(total)
        self._done = 0.0
        self._text = text or ''
        self._children = []
        self._finished = False
        self._t0 = time.monotonic()
        self._seq = next(_order)
        self._t1 = None
        self.partials = collections.deque() if _parent is None else _parent.partials     # emit's, in order
        if track and _parent is None:
            with _tracked_lock:
                _tracked.add(self)

    # --- reported by the work -------------------------------------------------------------------------------

    def start(self, total=None, text=None):
        """(Re)start: ``total`` units (None: not known), nothing done yet. Returns self."""
        with self._lock:
            self._total = None if total is None else float(total)
            self._done = 0.0
            self._children = []
            self._finished = False
            self._t0, self._t1 = time.monotonic(), None
            if text is not None:
                self._text = text
        self.check()
        return self

    def step(self, n=1, text=None):
        """``n`` more units done (and the text, if given); raises Cancelled once the task was cancelled."""
        with self._lock:
            self._done += n
            if text is not None:
                self._text = text
        self.check()

    def update(self, done=None, total=None, text=None):
        """Set what is done, the total or the text outright; raises Cancelled once the task was cancelled."""
        with self._lock:
            if total is not None:
                self._total = float(total)
            if done is not None:
                self._done = float(done)
            if text is not None:
                self._text = text
        self.check()

    def emit(self, obj):
        """A result made before the task ends (one spectrum's fit), for whoever shows them as they come
        (``partials``, the root's deque; in a process job, sent back at once: lss_core.procjob)."""
        p = self
        while p._parent is not None:
            p = p._parent
        p.emit(obj) if p is not self else self.partials.append(obj)

    def stage(self, weight=1, total=None, text=''):
        """A part of this task worth ``weight`` of its units, with its own ``total``; finish it (or use it as a
        context manager) to count those units done."""
        with self._lock:
            child = Progress(self.label, total=total, text=text, _parent=self, _weight=weight)
            self._children.append(child)
        self.check()
        return child

    def finish(self, text=None):
        """Done (also when stopped by an error): a stage adds its weight to its parent's units."""
        with self._lock:
            if self._finished:
                return
            self._finished = True
            self._t1 = time.monotonic()
            if text is not None:
                self._text = text
            p = self._parent
            if p is not None:
                if self in p._children:
                    p._children.remove(self)
                p._done += self._weight

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.finish()
        return False

    # --- cancelling -----------------------------------------------------------------------------------------

    def cancel(self):
        """Ask the task to stop: its next ``step``, ``update`` or ``check`` raises Cancelled."""
        self._cancel.set()

    @property
    def cancelled(self):
        return self._cancel.is_set()

    def check(self):
        if self._cancel.is_set():
            raise Cancelled('cancelled')

    # --- read by the window ---------------------------------------------------------------------------------

    @property
    def finished(self):
        return self._finished

    @property
    def total(self):
        return self._total

    @property
    def done(self):
        return self._done

    @property
    def fraction(self):
        with self._lock:
            return self._fraction_locked()

    @property
    def text(self):
        with self._lock:
            return self._text_locked()

    def _fraction_locked(self):
        if self._finished:
            return 1.0
        if self._total is None:
            return None
        if self._total <= 0:
            return 1.0
        part = self._done + sum(c._weight * (c._fraction_locked() or 0.0) for c in self._children)
        return max(0.0, min(1.0, part / self._total))

    def _text_locked(self):
        for c in reversed(self._children):
            t = c._text_locked()
            if t:
                return t
        return self._text

    def snapshot(self):
        """Label, fraction, text, elapsed and remaining seconds, finished, cancelled: read at one instant."""
        with self._lock:
            f = self._fraction_locked()
            text = self._text_locked()
            end = self._t1 if self._t1 is not None else time.monotonic()
            elapsed = end - self._t0
            remaining = None
            if not self._finished and f is not None and f >= 0.02 and elapsed >= 0.5:
                remaining = elapsed * (1.0 - f) / f
            return Snapshot(self.label, f, text, elapsed, remaining, self._finished, self._cancel.is_set())

    def __repr__(self):
        s = self.snapshot()
        return '<Progress %r %s %r>' % (s.label, 'busy' if s.fraction is None else '%.0f %%' % (100 * s.fraction),
                                        s.text)


def ensure(progress):
    """``progress`` itself, or a silent Progress nobody reads when it is None."""
    if progress is None:
        return Progress()
    for name in ('start', 'step', 'stage', 'check', 'finish'):
        if not callable(getattr(progress, name, None)):
            raise TypeError('progress must be an lss_core.progress.Progress (or None), not %r' % (progress,))
    return progress


def tracked():
    """The unfinished Progress roots made with ``track=True``, oldest first (the status bar's list)."""
    with _tracked_lock:
        alive = [p for p in _tracked if not p.finished]
    return sorted(alive, key=lambda p: (p._t0, p._seq))


# --- threads --------------------------------------------------------------------------------------------------

def set_default_workers(n):
    """A default number of worker threads for this process (None: as many as CPUs, at most 8), for a caller such as
    a future window preference; nothing sets one yet. ``$LSS_READER_WORKERS`` and an explicit ``workers=`` win."""
    global _default_workers
    _default_workers = None if n in (None, 0, '') else max(1, int(n))


def workers(n=None):
    """Worker threads to use: ``n`` if given; else ``$LSS_READER_WORKERS``; else ``set_default_workers``'s; else
    the CPUs, at most 8. Never below 1."""
    if n is not None:
        return max(1, int(n))
    value = os.environ.get(ENV_WORKERS, '')
    if value.strip():
        try:
            return max(1, int(value))
        except ValueError:
            pass
    if _default_workers:
        return _default_workers
    return max(1, min(MAX_DEFAULT_WORKERS, os.cpu_count() or 1))


_count_workers = workers       # parallel_map's argument of the same name hides the function


def in_worker():
    """True on a thread of a ``parallel_map`` pool (a map started there runs on that thread)."""
    return getattr(_pool_thread, 'active', False)


def _in_pool(fn, item):
    _pool_thread.active = True
    try:
        return fn(item)
    finally:
        _pool_thread.active = False


def parallel_map(fn, items, workers=None, progress=None, kind='thread', text=None):
    """``[fn(x) for x in items]``, the items shared among ``workers(workers)`` threads (``kind='process'``:
    processes, started by spawn, for long pure-Python work; ``fn`` and the items must then pickle). The results
    come back in item order; if some items raised, the first of them by item order is raised again. ``progress``
    (this map's own Progress: pass ``p.stage(w)`` to make the map part of a larger task) is started with the
    number of items and stepped once per finished item, on the calling thread; once cancelled, items not yet
    started are dropped and Cancelled is raised. Runs as a plain loop on the calling thread when one worker is
    asked for, there is one item, or this is already a worker of another map (no pools within pools)."""
    if kind not in ('thread', 'process'):
        raise ValueError("kind must be 'thread' or 'process', not %r" % (kind,))
    items = list(items)
    p = ensure(progress)
    p.start(len(items), text)
    n = min(_count_workers(workers), len(items))
    if n <= 1 or (kind == 'thread' and in_worker()):
        out = []
        for x in items:
            p.check()
            out.append(fn(x))
            p.step()
        p.finish()
        return out
    if kind == 'process':
        import multiprocessing
        pool = futures.ProcessPoolExecutor(max_workers=n, mp_context=multiprocessing.get_context('spawn'))
        submit = lambda x: pool.submit(fn, x)
    else:
        pool = futures.ThreadPoolExecutor(max_workers=n, thread_name_prefix='lss-map')
        submit = lambda x: pool.submit(_in_pool, fn, x)
    index = {}
    first_error = len(items)               # items after the first that raised need not run
    try:
        for k, x in enumerate(items):
            index[submit(x)] = k
        pending = set(index)
        while pending:
            done, pending = futures.wait(pending, timeout=0.1, return_when=futures.FIRST_COMPLETED)
            if p.cancelled:
                for f in pending:
                    f.cancel()
                futures.wait(pending)
                raise Cancelled('cancelled')
            for f in done:
                if not f.cancelled() and f.exception() is not None and index[f] < first_error:
                    first_error = index[f]
                    for g in pending:
                        if index[g] > first_error:
                            g.cancel()
                p.step()
            pending = {f for f in pending if not f.cancelled()}
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if first_error < len(items):
        f = next(f for f, k in index.items() if k == first_error)
        raise f.exception()
    results = [None] * len(items)
    for f, k in index.items():
        results[k] = f.result()
    p.finish()
    return results


class BackgroundTask:
    """``fn(progress, *args, **kwargs)`` on a daemon thread, started at once. ``progress`` (made with ``label``
    when not given, and tracked for the status bar unless ``track=False``) is finished when ``fn`` returns or
    raises. ``done``; ``result``, or ``error`` (Cancelled once cancelled); ``seconds`` it took. ``wait(timeout)``
    returns ``done``; ``get()`` returns the result or raises the error."""

    def __init__(self, fn, args=(), kwargs=None, label='', progress=None, track=True, name='lss-task'):
        self.fn, self.args, self.kwargs = fn, tuple(args), dict(kwargs or {})
        self.progress = progress if progress is not None else Progress(label, track=track)
        self.label = label or self.progress.label
        self.result = None
        self.error = None
        self.seconds = None
        self._done = threading.Event()
        self.thread = threading.Thread(target=self._run, name=name, daemon=True)
        self.thread.start()

    def _run(self):
        t = time.perf_counter()
        try:
            self.result = self.fn(self.progress, *self.args, **self.kwargs)
        except BaseException as e:            # handed to whoever asks for the result (get)
            self.error = e
        finally:
            self.seconds = time.perf_counter() - t
            self.progress.finish()
            self._done.set()

    @property
    def done(self):
        return self._done.is_set()

    @property
    def cancelled(self):
        return isinstance(self.error, Cancelled)

    def wait(self, timeout=None):
        return self._done.wait(timeout)

    def cancel(self):
        self.progress.cancel()

    def get(self, timeout=None):
        """The result, once done (waiting up to ``timeout``); the error raised again if ``fn`` raised."""
        if not self._done.wait(timeout):
            raise TimeoutError('%s still running after %s s' % (self.label or 'task', timeout))
        if self.error is not None:
            raise self.error
        return self.result
