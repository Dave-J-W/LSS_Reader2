"""A pool of worker processes started once, when the program opens, for many small fits (#424; the owner,
2026-12-03: "prioritize reader's pool improvement").

Why processes, and why one pool kept warm: the burn test fits every frame with scipy's ``least_squares``, whose
trust-region loop runs in Python, so threads cannot run those fits side by side (the GIL: 1,000 small fits took
5.36 s on 4 threads against 2.19 s one by one), and a pool made for each task pays its start every time (each
process imports numpy and scipy itself; on Windows 1-2 s a process). This pool is started in the background when
the program opens, each worker imports what the fits need (``WARM``), and work is sent to it item by item: 1,000
such fits took 0.58 s on 4 warm processes (3.8x; ``tests/tools/bench_pool_vs_threads.py``,
``docs/notes/2026-12-03-compiled-code-and-processes.md``).

- ``start(n=None, on_ready=None)``: start the pool in the background and return at once (``n`` processes, else
  ``processes()``); nothing when one is running or ``n`` is 0. ``on_ready(state)`` is called on the background
  thread once it is ready or broken (no Qt there: a log line). ``wait(timeout)``: until it is ready (or broken).
- ``processes(n=None)``: how many: ``n``, else ``$LSS_READER_PROCESSES`` (0: no pool), else the CPUs less one (the
  window keeps one), at most ``MAX_DEFAULT``.
- ``state()``: 'off', 'starting', 'ready' or 'broken'; ``describe()``: one line for the log and the self-test.
- ``ordered_map(fn, items)``: ``fn(item)`` for each item, as an iterator in item order: on the pool when it is
  ready, else on the calling thread one by one (the pool off, still starting, or broken: the same numbers either
  way). An item that raised raises when its turn comes, after the items before it, as in a loop. Leaving the
  iteration early (an exception, a break; use it with ``contextlib.closing``) cancels the items not started. A
  pool that breaks partway (a worker killed) is given up and the rest run on the calling thread.
- ``stop()``: shut the pool down (the program's exit, the Preferences switch, tests).

Results never depend on the pool (invariant I47): each item is computed by the same function, alone, in a process
running the same code and libraries, and put back in item order. ``fn`` and the items must pickle: ``fn`` is a
module-level function of a module that does not import Qt (the workers never import the window).
"""
import importlib
import multiprocessing
import os
import threading
import time
from concurrent import futures
from concurrent.futures.process import BrokenProcessPool

ENV = 'LSS_READER_PROCESSES'
MAX_DEFAULT = 4                 # each worker holds numpy and scipy (~60-100 MB); $LSS_READER_PROCESSES for more
WARM = ('numpy', 'scipy.optimize', 'scipy.interpolate', 'lss_core.fitcore.peaks', 'lss_core.burn', 'lss_core.fresnel')
MAX_CHUNK = 8                   # items per task at most: a frame's fit is ~5-50 ms, and results come back in order

_lock = threading.Lock()
_pool = None                    # the executor, once made
_n = 0                          # its processes
_state = 'off'
_reason = ''                    # why it is broken
_pids = ()                      # the workers' process ids, once ready
_ready = threading.Event()      # set when the pool is ready or broken (or stopped)
_t_start = None
_seconds = None                 # how long it took to be ready


def processes(n=None):
    """Worker processes to start: ``n`` if given; else ``$LSS_READER_PROCESSES`` (0: none); else the CPUs less
    one, at most MAX_DEFAULT. Never below 0."""
    if n is not None:
        return max(0, int(n))
    value = os.environ.get(ENV, '').strip()
    if value:
        try:
            return max(0, int(value))
        except ValueError:
            pass
    return max(0, min(MAX_DEFAULT, (os.cpu_count() or 1) - 1))


def _warm(modules):
    """Run once in each new worker: import what the fits need, so the first item does not pay for it."""
    for m in modules:
        try:
            importlib.import_module(m)
        except Exception:           # a module that does not import is imported (and fails) where it is used
            pass


def _hello(_k):
    """A worker says it is up (its initializer, ``_warm``, has run): its process id, after a short pause, so that
    a worker that is up does not answer every hello of a round alone."""
    time.sleep(0.05)
    return os.getpid()


def _run_chunk(fn, items):
    """``fn`` over ``items`` in a worker, as a loop would: the results up to the first item that raised, and that
    exception (None when none raised)."""
    out = []
    for x in items:
        try:
            out.append(fn(x))
        except Exception as e:
            return out, e
    return out, None


def state():
    """'off' (never started, stopped, or 0 processes), 'starting', 'ready' or 'broken'."""
    return _state


def size():
    """The pool's processes (0 when off or broken)."""
    return _n if _state in ('starting', 'ready') else 0


def describe():
    """One line: what the pool is doing, for the log and the self-test."""
    if _state == 'ready':
        return '%d worker processes ready (started in %.1f s)' % (_n, _seconds or 0.0)
    if _state == 'starting':
        return '%d worker processes starting' % _n
    if _state == 'broken':
        return 'no worker processes (%s); fits run one by one' % (_reason or 'broken')
    return 'no worker processes; fits run one by one'


def pids():
    """The ready workers' process ids (empty until ready)."""
    return tuple(_pids)


def start(n=None, warm=WARM, on_ready=None):
    """Start a pool of ``processes(n)`` workers in the background and return its state at once ('starting', or
    the state of the pool already there; 'off' when the count is 0). The processes are made and warmed on a
    background thread, so the window never waits for them; ``on_ready(state)`` is called there once the pool is
    ready or broken."""
    global _pool, _n, _state, _reason, _pids, _t_start, _seconds
    count = processes(n)
    with _lock:
        if _pool is not None:
            return _state
        if count <= 0:
            return _state
        _n, _state, _reason, _pids, _t_start, _seconds = count, 'starting', '', (), time.monotonic(), None
        _ready.clear()
        try:
            _pool = futures.ProcessPoolExecutor(max_workers=count, mp_context=multiprocessing.get_context('spawn'),
                                                initializer=_warm, initargs=(tuple(warm),))
        except Exception as e:      # no processes on this system: fits run one by one
            _pool, _state, _reason = None, 'broken', '%s: %s' % (type(e).__name__, e)
            _ready.set()
            _tell(on_ready)
            return _state
        pool = _pool
    threading.Thread(target=_bring_up, args=(pool, count, on_ready), name='lss-procpool-start', daemon=True).start()
    return 'starting'


def _tell(on_ready):
    if on_ready is not None:
        try:
            on_ready(_state)
        except Exception:               # a log line that failed must not stop the pool
            pass


def _bring_up(pool, count, on_ready=None, timeout=300.0):
    """On a background thread: the first ``count`` hellos start every process now (none is idle yet, so each
    makes one); hellos go on until every process has answered once, so each has run ``_warm``: the pool is then
    ready, or broken with the reason."""
    global _pool, _state, _reason, _pids, _seconds
    seen = set()
    try:
        end = time.monotonic() + timeout
        while len(seen) < count:
            if time.monotonic() > end:
                raise TimeoutError('%d of %d worker processes answered in %.0f s' % (len(seen), count, timeout))
            hellos = [pool.submit(_hello, k) for k in range(count)]
            seen.update(f.result(timeout=timeout) for f in hellos)
        got = seen
    except Exception as e:
        with _lock:
            if _pool is pool:
                _pool, _state, _reason = None, 'broken', '%s: %s' % (type(e).__name__, e)
        _shutdown(pool)
        _ready.set()
        _tell(on_ready)
        return
    with _lock:
        if _pool is pool:
            _state, _pids, _seconds = 'ready', tuple(sorted(set(got))), time.monotonic() - _t_start
    _ready.set()
    _tell(on_ready)


def wait(timeout=None):
    """Wait until the pool is ready or broken (or none is starting), at most ``timeout`` seconds; returns
    ``state()``. (It looks at the state itself: a start-up thread of a pool stopped meanwhile may still be ending.)"""
    end = None if timeout is None else time.monotonic() + timeout
    while _state == 'starting':
        left = None if end is None else end - time.monotonic()
        if left is not None and left <= 0:
            break
        _ready.wait(0.1 if left is None else min(0.1, left))
    return _state


def _shutdown(pool):
    try:
        pool.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass


def stop():
    """Shut the pool down (items not started are dropped; the workers exit once their item is done)."""
    global _pool, _n, _state, _reason, _pids
    with _lock:
        pool, _pool = _pool, None
        _n, _state, _reason, _pids = 0, 'off', '', ()
        _ready.set()
    if pool is not None:
        _shutdown(pool)


def _broken(pool, e):
    """The pool broke while working (a worker died): give it up; what remains runs on the calling thread."""
    global _pool, _state, _reason, _n
    with _lock:
        if _pool is pool:
            _pool, _state, _reason, _n = None, 'broken', '%s: %s' % (type(e).__name__, e), 0
    _shutdown(pool)


def _usable():
    with _lock:
        return _pool if _state == 'ready' else None


def chunk_size(n_items, n_workers):
    """Items per task: about four tasks a worker, so a slow item does not hold the rest, at most MAX_CHUNK."""
    return max(1, min(MAX_CHUNK, n_items // max(1, 4 * n_workers)))


def ordered_map(fn, items, pool=True):
    """``fn(item)`` for each item, yielded in item order: on the pool when it is ready (and ``pool``), else on the
    calling thread one by one. See the module's text."""
    items = list(items)
    ex = _usable() if pool and len(items) > 1 else None
    if ex is None:
        for x in items:
            yield fn(x)
        return
    size_ = chunk_size(len(items), _n)
    starts = list(range(0, len(items), size_))
    try:
        tasks = [ex.submit(_run_chunk, fn, items[i:i + size_]) for i in starts]
    except (RuntimeError, BrokenProcessPool) as e:          # shut down or broken just now: the calling thread
        _broken(ex, e)
        for x in items:
            yield fn(x)
        return
    done = 0                                                # items handed out so far
    try:
        for f in tasks:
            try:
                out, err = f.result()
            except BrokenProcessPool as e:
                _broken(ex, e)
                for x in items[done:]:
                    yield fn(x)
                return
            for r in out:
                done += 1
                yield r
            if err is not None:
                raise err
    finally:
        for f in tasks:
            f.cancel()
