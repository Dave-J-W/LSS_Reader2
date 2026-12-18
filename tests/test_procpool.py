"""The pool of worker processes started with the program (#424, ``lss_core.procpool``): how many, results in item
order from other processes, an item's error where a loop would raise it, leaving early, a pool that breaks, and the
burn test's frame fits on it, the same bit for bit as in the loop (invariant I48)."""
import dataclasses
import math
import multiprocessing
import os
import struct
import threading
import time

import numpy as np
import pytest

from lss_core import burn, procpool
from synthetic import burn_profiles as bp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _nap(x):
    time.sleep(0.05)
    return x


def _dies_in_a_worker(x):
    """A worker process that dies (as a crash would): the pool breaks. On the calling thread: x."""
    if multiprocessing.parent_process() is not None:
        os._exit(3)
    return x


@pytest.fixture
def pool():
    """A ready pool of 2 processes (made again when a test before broke or stopped it); stopped at the end of the
    module by ``_stop_at_the_end``."""
    if procpool.state() != 'ready' or procpool.size() != 2:
        procpool.stop()
        procpool.start(2)
        assert procpool.wait(300) == 'ready', procpool.describe()
    return procpool


@pytest.fixture(autouse=True, scope='module')
def _stop_at_the_end():
    yield
    procpool.stop()


def _loop(monkeypatch):
    """From here on, ordered_map runs on the calling thread although the pool is ready (the loop of before)."""
    monkeypatch.setattr(procpool, '_usable', lambda: None)


# ---- the count, and the pool off ------------------------------------------------------------------------------

def test_how_many_processes(monkeypatch):
    monkeypatch.delenv(procpool.ENV, raising=False)
    for cpus, n in ((16, 4), (8, 4), (4, 3), (2, 1), (1, 0), (None, 0)):
        monkeypatch.setattr(os, 'cpu_count', lambda c=cpus: c)
        assert procpool.processes() == n
    monkeypatch.setattr(os, 'cpu_count', lambda: 8)
    for value, n in (('6', 6), ('0', 0), ('-2', 0), (' 2 ', 2), ('many', 4), ('', 4)):
        monkeypatch.setenv(procpool.ENV, value)
        assert procpool.processes() == n
    assert procpool.processes(3) == 3 and procpool.processes(0) == 0 and procpool.processes(-1) == 0


def test_without_a_pool_the_items_run_here_one_by_one():
    procpool.stop()
    assert procpool.start() == 'off'                # the suite's LSS_READER_PROCESSES=0 (conftest)
    assert procpool.state() == 'off' and procpool.size() == 0 and 'one by one' in procpool.describe()
    me = threading.get_ident()
    got = list(procpool.ordered_map(lambda x: (x * x, threading.get_ident()), range(5)))   # need not pickle
    assert got == [(k * k, me) for k in range(5)]
    with pytest.raises(ValueError):
        list(procpool.ordered_map(math.factorial, [3, -1]))


# ---- the pool ---------------------------------------------------------------------------------------------------

def test_the_pool_starts_in_the_background_and_hands_back_in_item_order(pool):
    assert pool.state() == 'ready' and pool.size() == 2 and len(pool.pids()) == 2
    assert os.getpid() not in pool.pids() and 'ready' in pool.describe()
    assert pool.start(5) == 'ready' and pool.size() == 2            # one pool: a second start changes nothing
    got = list(pool.ordered_map(procpool._hello, range(40)))         # each item tells the process that ran it
    assert set(got) <= set(pool.pids()) and len(set(got)) == 2       # both workers, none of it here
    assert list(pool.ordered_map(math.factorial, range(30))) == [math.factorial(k) for k in range(30)]
    assert list(pool.ordered_map(math.factorial, [])) == [] and list(pool.ordered_map(math.factorial, [6])) == [720]


def test_an_item_that_raises_raises_in_its_turn_after_the_items_before_it(pool):
    it = pool.ordered_map(math.factorial, [3, 4, 5, -1, 6, 7] + list(range(40)))
    assert [next(it), next(it), next(it)] == [6, 24, 120]
    with pytest.raises(ValueError, match='negative'):
        next(it)
    assert list(pool.ordered_map(math.factorial, range(10))) == [math.factorial(k) for k in range(10)]


def test_leaving_early_drops_the_items_not_started(pool):
    it = pool.ordered_map(_nap, range(400))                          # 20 s of naps on 2 workers
    assert next(it) == 0
    it.close()
    t = time.monotonic()
    assert list(pool.ordered_map(math.factorial, range(12))) == [math.factorial(k) for k in range(12)]
    assert time.monotonic() - t < 3.0 and pool.state() == 'ready'


def test_a_pool_that_breaks_is_given_up_and_the_rest_runs_here(pool):
    assert list(pool.ordered_map(_dies_in_a_worker, range(20))) == list(range(20))
    assert pool.state() == 'broken' and pool.size() == 0 and 'one by one' in pool.describe()
    assert list(pool.ordered_map(_dies_in_a_worker, range(3))) == [0, 1, 2]       # here, the pool given up
    pool.stop()
    assert pool.state() == 'off'


def test_a_start_that_cannot_make_a_pool_says_why(monkeypatch):
    procpool.stop()

    def no(*a, **k):
        raise OSError('no processes here')
    monkeypatch.setattr(procpool.futures, 'ProcessPoolExecutor', no)
    told = []
    assert procpool.start(2, on_ready=told.append) == 'broken'
    assert told == ['broken'] and 'no processes here' in procpool.describe()
    assert list(procpool.ordered_map(math.factorial, range(4))) == [1, 1, 2, 6]
    procpool.stop()


# ---- the burn test's frames: the same numbers on the pool and in the loop (I48) ---------------------------------

def _plain(result):
    """measure_gid's result as plain values (a FitResult reduced to its numbers), for a comparison bit for bit."""
    values, reference, window, details = result
    out = []
    for d in details:
        q = dict(d)
        if 'result' in q:
            r = q.pop('result')
            q['result'] = (r.chi2_dof, r.message, [(p.area, p.area_err, p.centre, p.centre_err, p.fwhm, p.fwhm_err)
                                                   for p in r.peaks])
        out.append(q)
    return values, window, out


def _same_bits(a, b):
    """Equal bit for bit, all the way down: arrays by their bytes, floats by their 8 bytes (a NaN equals the same
    NaN, -0.0 differs from 0.0), dicts in the same order, dataclasses (a preview refit's 'fit', #738 Task 9) field by
    field."""
    if dataclasses.is_dataclass(a) and not isinstance(a, type):
        return (type(a) is type(b) and
                all(_same_bits(getattr(a, f.name), getattr(b, f.name)) for f in dataclasses.fields(a)))
    if isinstance(a, dict):
        return isinstance(b, dict) and list(a) == list(b) and all(_same_bits(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return type(a) is type(b) and len(a) == len(b) and all(_same_bits(x, y) for x, y in zip(a, b))
    if isinstance(a, np.ndarray):
        return (isinstance(b, np.ndarray) and a.dtype == b.dtype and a.shape == b.shape
                and a.tobytes() == b.tobytes())
    if isinstance(a, float):
        return isinstance(b, float) and struct.pack('<d', a) == struct.pack('<d', b)
    return type(a) is type(b) and a == b


@pytest.mark.parametrize('estimator', ['stretched', 'separated', 'separated_held', 'fit', 'moments'])
def test_the_frames_fitted_on_the_pool_are_those_of_the_loop_bit_for_bit(pool, monkeypatch, estimator):
    got = {}
    for where in ('pool', 'loop'):
        if where == 'loop':
            _loop(monkeypatch)
        for change, amount, n, seed in (('fade', 0.2, 41, 1), ('shoulder', 0.3, 30, 2), ('shift', 0.004, 25, 4)):
            prof, _ = bp.profiles(n=n, change=change, amount=amount, seed=seed)
            calls = []

            def progress(stage, k, n_, values, reference, detail):
                calls.append((stage, k, n_, {q: list(v) for q, v in values.items()}, detail.get('ok')))
            got[where, change] = (_plain(burn.measure_gid(prof, estimator=estimator, progress=progress)), calls)
    for change in ('fade', 'shoulder', 'shift'):
        (res_p, calls_p), (res_l, calls_l) = got['pool', change], got['loop', change]
        assert [c[1] for c in calls_p] == list(range(len(calls_p)))        # every frame told, in frame order
        assert _same_bits(res_p, res_l) and _same_bits(calls_p, calls_l)


def test_a_progress_that_stops_the_measurement_stops_it_on_the_pool_too(pool):
    prof, _ = bp.profiles(n=60, change='fade', amount=0.2, seed=7)

    class Stop(Exception):
        pass
    seen = []

    def progress(stage, k, n, values, reference, detail):
        seen.append(k)
        if k == 4:
            raise Stop()
    with pytest.raises(Stop):
        burn.measure_gid(prof, progress=progress)
    assert seen == [0, 1, 2, 3, 4] and pool.state() == 'ready'
    assert len(burn.measure_gid(prof)[3]) == 60


def test_the_nx_burn_on_the_pool_is_that_of_the_loop_bit_for_bit(pool, monkeypatch):
    from lss_core.experiment import Experiment
    exp = Experiment(NX)
    pooled = exp.burn(14)
    _loop(monkeypatch)
    alone = exp.burn(14)
    for attr in ('values', 'window', 'x'):
        assert _same_bits(getattr(pooled, attr), getattr(alone, attr))
    assert _same_bits(pooled.companion['values'], alone.companion['values'])
    assert _same_bits(_plain((None, None, None, pooled.frame_fits))[2], _plain((None, None, None, alone.frame_fits))[2])
    for q in alone.trends:
        assert pooled.trends[q].best == alone.trends[q].best
        assert _same_bits({m: (f.params, f.chi2) for m, f in pooled.trends[q].fits.items()},
                          {m: (f.params, f.chi2) for m, f in alone.trends[q].fits.items()})


def test_the_edge_bootstrap_on_the_pool_is_that_of_the_loop_bit_for_bit(pool, monkeypatch):
    """#411: the σ_Q bootstrap's replicates fitted on the pool are those of the loop (NX 6-9, a synthetic edge)."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))
    import qoff_resolution_study as S
    from lss_core import fresnel
    from lss_core.experiment import Experiment
    d = np.asarray(Experiment(NX).reflectivity([6, 7, 8, 9]).ref, float)
    q, r, s = S.edge_scan(seed=[5, 3])
    args = [(d[:, 0], d[:, 1], d[:, 2], fresnel.QC_WATER, None, 10.0, None, fresnel.EDGE_Q_MAX, 100, 0, 2.0, 0.0),
            (q, r, s, S.QC, S.BETA, 10.0, None, fresnel.EDGE_Q_MAX, 60, 4, 2.0, 0.0)]
    pooled = [fresnel._fit_edge_resolution(*a) for a in args]
    _loop(monkeypatch)
    alone = [fresnel._fit_edge_resolution(*a) for a in args]
    for p, a in zip(pooled, alone):
        assert p.ok and np.isfinite(p.sigma_q_err) and _same_bits(vars(p), vars(a))


def test_the_fit_setup_previews_refits_on_the_pool_are_those_of_the_loop_bit_for_bit(pool, monkeypatch):
    """#738 Task 6: the Fit setup tab's preview refits (``fitpreview.refit_point``, one point each with the series'
    held shapes) on the pool are those of the loop, model, components and all (synthetic Cu Kα spectra)."""
    import test_fitpreview_core as T
    from lss_core import fitpreview
    from lss_core.fitcore import fluorescence as fluo
    data = T._series(counts=(2e4, 8e3, 3e4), n=8, width=1.5)
    held = fitpreview.held_from(fluo.fit_line_series(data, T._options(), poisson=True), poisson=True)
    tasks = [(5, k, data[k], held) for k in range(len(data))]
    pooled = list(procpool.ordered_map(fitpreview.refit_point, tasks))
    _loop(monkeypatch)
    alone = list(procpool.ordered_map(fitpreview.refit_point, tasks))
    assert [r['point'] for r in pooled] == list(range(len(data))) and all(r['area'] is not None for r in pooled)
    assert all(_same_bits(p, a) for p, a in zip(pooled, alone))


def test_the_program_starts_the_workers_unless_preferences_say_no(monkeypatch):
    import logging
    import LSS_Reader
    calls = []
    monkeypatch.setattr(procpool, 'start', lambda *a, **k: calls.append(sorted(k)))

    class Window:
        prefs = {'worker_processes': True}
        log = logging.getLogger('test_procpool')
    LSS_Reader.start_workers(Window())
    Window.prefs = {'worker_processes': False}
    LSS_Reader.start_workers(Window())
    assert calls == [['on_ready']]


def test_the_builds_self_test_starts_the_workers_and_finds_the_same_burn(pool):
    import LSS_Reader
    from lss_core.experiment import Experiment
    said = []
    assert LSS_Reader._self_test_workers(said.append, Experiment(NX)) is True
    assert len(said) == 1 and said[0].startswith('Worker processes: 2 ready') and 'identical to the loop' in said[0]
    assert procpool.state() == 'off'                                 # the self-test stops what it started
