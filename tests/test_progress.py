"""lss_core.progress (#398): the progress that the status bar shows, cancelling, and work on several threads.
Invariant (physics_notes I-table): parallel_map's results never depend on the number of workers."""
import math
import random
import threading
import time

import pytest

from lss_core import progress as pg


def test_steps_and_fraction():
    p = pg.Progress('Reading', total=4, text='frames')
    assert p.fraction == 0.0 and p.text == 'frames'
    p.step()
    p.step(2, text='frame 3 of 4')
    assert p.fraction == pytest.approx(0.75) and p.text == 'frame 3 of 4'
    p.finish()
    assert p.fraction == 1.0 and p.finished
    s = p.snapshot()
    assert s.label == 'Reading' and s.fraction == 1.0 and s.finished and not s.cancelled and s.remaining is None


def test_unknown_total_is_busy_until_finished():
    p = pg.Progress('Fitting')
    assert p.fraction is None                 # a busy bar
    p.step()
    assert p.fraction is None
    p.update(total=10, done=5)
    assert p.fraction == pytest.approx(0.5)
    p.start(0)
    assert p.fraction == 1.0                  # nothing to do


def test_stages_count_as_parts_of_the_whole():
    p = pg.Progress('Reduce', total=10)
    with p.stage(4, total=2, text='reading') as s:
        assert p.text == 'reading'
        s.step()
        assert p.fraction == pytest.approx(0.2)          # 4 units × one half, of 10
        inner = s.stage(1, total=4, text='frame 1')
        inner.step()
        assert p.text == 'frame 1'                       # the deepest stage speaks
        assert p.fraction == pytest.approx((4 * (1 + 0.25) / 2) / 10)
        inner.finish()
    assert p.fraction == pytest.approx(0.4) and p.text == ''
    p.step(6)
    assert p.fraction == 1.0


def test_cancel_reaches_every_stage_and_stops_the_next_step():
    p = pg.Progress('x', total=3)
    s = p.stage(1, total=10)
    p.step()
    s.cancel()                                # from any part of the tree
    assert p.cancelled and s.cancelled and p.snapshot().cancelled
    with pytest.raises(pg.Cancelled):
        p.step()
    with pytest.raises(pg.Cancelled):
        s.check()
    with pytest.raises(pg.Cancelled):
        p.stage(1)
    with pytest.raises(pg.Cancelled):
        p.start(5)


def test_steps_from_many_threads_are_all_counted():
    p = pg.Progress('t', total=8000)

    def work():
        for _ in range(1000):
            p.step()

    ts = [threading.Thread(target=work) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert p.done == 8000 and p.fraction == 1.0


def test_ensure():
    q = pg.ensure(None)
    assert isinstance(q, pg.Progress) and not q.finished
    p = pg.Progress()
    assert pg.ensure(p) is p
    with pytest.raises(TypeError):
        pg.ensure(lambda stage, *a: None)     # the older (stage, *args) callbacks are not Progress objects


def test_workers(monkeypatch):
    monkeypatch.delenv(pg.ENV_WORKERS, raising=False)
    monkeypatch.setattr(pg, '_default_workers', None)
    assert 1 <= pg.workers() <= pg.MAX_DEFAULT_WORKERS
    assert pg.workers(3) == 3 and pg.workers(0) == 1
    pg.set_default_workers(2)
    assert pg.workers() == 2
    monkeypatch.setenv(pg.ENV_WORKERS, '5')
    assert pg.workers() == 5                  # the environment wins over the preference
    monkeypatch.setenv(pg.ENV_WORKERS, 'many')
    assert pg.workers() == 2
    pg.set_default_workers(None)


@pytest.mark.parametrize('n', [1, 2, 4])
def test_parallel_map_keeps_the_order_and_the_values(n):
    rnd = random.Random(1)
    delays = [rnd.uniform(0, 0.01) for _ in range(25)]

    def f(k):
        time.sleep(delays[k])
        return math.sqrt(k) * 1e-3 + k

    p = pg.Progress('map')
    out = pg.parallel_map(f, range(25), workers=n, progress=p, text='items')
    assert out == [f(k) for k in range(25)]   # exactly, whatever the number of workers
    assert p.finished and p.done == 25


def test_parallel_map_one_worker_runs_on_the_calling_thread():
    me = threading.get_ident()
    assert pg.parallel_map(lambda x: threading.get_ident(), [1, 2, 3], workers=1) == [me] * 3
    assert pg.parallel_map(lambda x: threading.get_ident(), [1], workers=4) == [me]
    assert pg.parallel_map(lambda x: x, [], workers=4) == []


def test_parallel_map_raises_the_first_error_by_item_order():
    def f(k):
        if k == 3:
            time.sleep(0.05)                  # finishes after item 7 has raised
            raise ValueError('three')
        if k == 7:
            raise KeyError('seven')
        return k

    with pytest.raises(ValueError, match='three'):
        pg.parallel_map(f, range(10), workers=4)


def test_parallel_map_within_a_worker_runs_in_that_worker():
    def outer(k):
        mine = threading.get_ident()
        inner = pg.parallel_map(lambda j: threading.get_ident(), range(4), workers=4)
        return pg.in_worker(), set(inner) == {mine}

    assert pg.parallel_map(outer, range(3), workers=3) == [(True, True)] * 3
    assert not pg.in_worker()


def test_parallel_map_cancelled():
    p = pg.Progress('map')
    started = []

    def f(k):
        started.append(k)
        if k == 0:
            p.cancel()
        time.sleep(0.02)
        return k

    with pytest.raises(pg.Cancelled):
        pg.parallel_map(f, range(200), workers=2, progress=p)
    assert len(started) < 200                 # the items not started were dropped


def test_parallel_map_on_processes():
    assert pg.parallel_map(math.factorial, [5, 3, 10, 0], workers=2, kind='process') == [120, 6, 3628800, 1]
    with pytest.raises(ValueError):
        pg.parallel_map(abs, [1], kind='fibres')


def test_background_task_result_error_and_tracking():
    gate = threading.Event()

    def work(progress, n, scale=1):
        progress.start(n, 'working')
        for _ in range(n):
            gate.wait(5)
            progress.step()
        return n * scale

    t = pg.BackgroundTask(work, args=(3,), kwargs=dict(scale=2), label='Test task')
    assert t.progress in pg.tracked() and not t.done
    gate.set()
    assert t.get(timeout=5) == 6 and t.done and t.seconds is not None
    assert t.progress not in pg.tracked() and t.progress.fraction == 1.0

    bad = pg.BackgroundTask(lambda progress: 1 / 0, label='bad')
    assert bad.wait(5)
    assert isinstance(bad.error, ZeroDivisionError)
    with pytest.raises(ZeroDivisionError):
        bad.get()

    quiet = pg.BackgroundTask(lambda progress: 1, track=False)
    assert quiet.get(5) == 1 and quiet.progress not in pg.tracked()


def test_background_task_cancelled():
    def loop(progress):
        progress.start(None, 'until cancelled')
        while True:
            progress.step()
            time.sleep(0.001)

    t = pg.BackgroundTask(loop, label='forever')
    time.sleep(0.02)
    t.cancel()
    assert t.wait(5) and t.cancelled
    with pytest.raises(pg.Cancelled):
        t.get()
    with pytest.raises(TimeoutError):
        pg.BackgroundTask(lambda p: time.sleep(0.5), track=False).get(timeout=0.01)


def test_snapshot_estimates_the_time_left():
    p = pg.Progress('slow', total=10)
    p._t0 -= 2.0                              # two seconds ago
    p.step(4)
    s = p.snapshot()
    assert s.elapsed >= 2.0 and s.remaining == pytest.approx(s.elapsed * 0.6 / 0.4, rel=1e-6)
    assert '40 %' in repr(p)
