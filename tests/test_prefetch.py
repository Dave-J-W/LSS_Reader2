"""Frames are read concurrently into the memory cache before a reduction (#398).

Invariants: a prefetched frame is the very array ``read_pilatus`` would have returned (same values, same dtype);
reductions give identical arrays whatever the number of workers (I47) and whether or not anything was
prefetched; two threads asking for one file read it once; a loader that fails does not hang the waiters.
"""
import glob
import os
import threading
import time

import numpy as np
import pytest

from lss_core import images, progress
from lss_core.cache import MemoryCache
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.fixture(autouse=True)
def _no_disk_cache(monkeypatch):
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    monkeypatch.setattr(images, 'FAST_READ_S', 0.0)      # a local disk is fast: always take the threaded path


@pytest.fixture
def cold():
    images.CACHE.clear()
    yield images.CACHE
    images.CACHE.clear()


@pytest.fixture(scope='module')
def exp():
    if not os.path.exists(NX):
        pytest.skip('NX sample data not present')
    return Experiment(NX)


def _paths(exp, scans=(6, 7, 8, 9)):
    return [f.path for f in exp.frames(list(scans))]


def test_prefetch_fills_the_cache_and_later_reads_are_hits(exp, cold):
    paths = _paths(exp)
    assert len(paths) > 50
    n = images.prefetch(paths, workers=4)
    assert n == len(paths) and len(cold) == len(paths)
    misses, hits = cold.misses, cold.hits
    for p in paths:
        images.read_pilatus(p)
    assert cold.misses == misses and cold.hits == hits + len(paths)
    assert images.prefetch(paths, workers=4) == 0          # already cached: nothing to read


def test_prefetched_values_equal_serial_reads(exp, cold):
    paths = _paths(exp)[:30]
    serial = [images.read_pilatus(p, cache=False) for p in paths]   # as read without the cache (#390: flat field exact)
    images.prefetch(paths, workers=4)
    for p, ref in zip(paths, serial):
        got = images.read_pilatus(p)
        assert got.dtype == ref.dtype and got.shape == ref.shape and np.array_equal(got, ref)
        assert not got.flags.writeable
    many = images.read_many(paths, workers=3)
    assert all(np.array_equal(a, b) for a, b in zip(many, serial))


def _reflectivity_arrays(exp, workers):
    images.CACHE.clear()
    r = exp.reflectivity([6, 7, 8, 9], workers=workers)
    out = {'ref': np.asarray(r.ref), 'rrf': np.asarray(r.rrf)}
    out.update({'scan%d' % k: np.asarray(v) for k, v in r.per_scan.items()})
    return out


def test_reflectivity_does_not_depend_on_workers_or_prefetch(exp, cold, monkeypatch):
    one = _reflectivity_arrays(exp, 1)
    four = _reflectivity_arrays(exp, 4)
    monkeypatch.setattr(images, 'prefetch', lambda *a, **k: 0)         # the code before #398
    plain = _reflectivity_arrays(exp, None)
    monkeypatch.undo()                                                 # undoes the autouse fixture too
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    monkeypatch.setattr(images, 'FAST_READ_S', 0.0)
    monkeypatch.setenv('LSS_READER_WORKERS', '4')
    env4 = _reflectivity_arrays(exp, None)
    assert set(one) == set(four) == set(plain) == set(env4)
    for k in one:
        for other in (four, plain, env4):
            assert one[k].dtype == other[k].dtype and np.array_equal(one[k], other[k], equal_nan=True), k


def test_cut_and_mean_frame_do_not_depend_on_workers(exp, cold):
    a = exp.cut([6, 7], 'Pix H', (100, 200), workers=1)
    cold.clear()
    b = exp.cut([6, 7], 'Pix H', (100, 200), workers=4)
    assert len(a.cuts) == len(b.cuts) > 0
    assert all(np.array_equal(x, y, equal_nan=True) for x, y in zip(a.cuts, b.cuts))
    frames = exp.frames([6, 7])
    cold.clear()
    m1 = exp.mean_frame(frames, workers=1)
    cold.clear()
    m4 = exp.mean_frame(frames, workers=4)
    assert np.array_equal(m1, m4)


def test_concurrent_get_or_load_of_one_key_loads_once(tmp_path):
    f = tmp_path / 'a.bin'
    f.write_bytes(b'x' * 10)
    cache = MemoryCache(10 ** 6)
    calls = []
    gate = threading.Event()

    def loader(p):
        calls.append(p)
        gate.wait(5)
        return np.arange(4)

    out = []
    threads = [threading.Thread(target=lambda: out.append(cache.get_or_load(str(f), loader, lambda a: a.nbytes)))
               for _ in range(6)]
    for t in threads:
        t.start()
    time.sleep(0.2)
    gate.set()
    for t in threads:
        t.join(10)
    assert len(calls) == 1 and len(out) == 6
    assert all(o is out[0] for o in out)
    assert cache.misses == 1 and cache.hits == 5 and not cache._inflight


def test_a_loader_that_raises_does_not_hang_the_waiter(tmp_path):
    f = tmp_path / 'a.bin'
    f.write_bytes(b'x' * 10)
    cache = MemoryCache(10 ** 6)
    first_in = threading.Event()
    release = threading.Event()
    state = {'n': 0}

    def loader(p):
        state['n'] += 1
        if state['n'] == 1:
            first_in.set()
            release.wait(5)
            raise OSError('network drive went away')
        return np.arange(3)

    results = {}

    def run(name):
        try:
            results[name] = cache.get_or_load(str(f), loader, lambda a: a.nbytes)
        except OSError as e:
            results[name] = e

    t1 = threading.Thread(target=run, args=('first',))
    t1.start()
    assert first_in.wait(5)
    t2 = threading.Thread(target=run, args=('second',))
    t2.start()
    time.sleep(0.1)
    release.set()
    t1.join(5)
    t2.join(5)
    assert not t1.is_alive() and not t2.is_alive()
    assert isinstance(results['first'], OSError)
    assert np.array_equal(results['second'], np.arange(3))     # the waiter loaded for itself
    assert not cache._inflight and len(cache) == 1


def test_prefetch_never_reads_more_than_the_cache_holds(exp, monkeypatch):
    paths = _paths(exp)
    one = images._read(paths[0]).nbytes
    small = MemoryCache(int(one * 10.5))
    monkeypatch.setattr(images, 'CACHE', small)
    n = images.prefetch(paths, workers=4)
    assert n == 10 and len(small) == 10 and small.used <= small.budget
    # what it read is what the caller reads first: the first ten, in order, and none was evicted
    misses = small.misses
    for p in paths[:10]:
        images.read_pilatus(p)
    assert small.misses == misses
    off = MemoryCache(0)
    monkeypatch.setattr(images, 'CACHE', off)
    assert images.prefetch(paths) == 0


def test_prefetch_progress_reaches_one_and_cancel_stops_it(exp, cold, monkeypatch):
    paths = _paths(exp)
    p = progress.Progress('read')
    images.prefetch(paths, workers=2, progress=p)
    assert p.fraction == 1.0 and p.finished
    cold.clear()
    c = progress.Progress('read')
    real, seen = images._read, []

    def reading(path):
        seen.append(path)
        if len(seen) == 5:
            c.cancel()
        return real(path)

    monkeypatch.setattr(images, '_read', reading)
    with pytest.raises(progress.Cancelled):
        images.prefetch(paths, workers=1, progress=c)
    assert 5 <= len(cold) < len(paths) and len(seen) < len(paths)


def test_a_file_that_cannot_be_read_is_left_to_the_caller(exp, cold, tmp_path):
    paths = _paths(exp)[:5] + [str(tmp_path / 'missing.tif')]
    images.prefetch(paths, workers=2)
    assert len(cold) == 5
    with pytest.raises(OSError):
        images.read_pilatus(paths[-1])


def test_disk_cache_with_threads(exp, cold, monkeypatch, tmp_path):
    """Several threads writing entries at once: every entry is whole and equal to the file's frame."""
    from lss_core import diskcache
    monkeypatch.setenv('LSS_READER_DISK_CACHE', str(tmp_path / 'dc'))
    monkeypatch.setenv('LSS_READER_DISK_CACHE_ALL', '1')
    paths = _paths(exp)[:24]
    images.prefetch(paths, workers=6)
    assert len(glob.glob(str(tmp_path / 'dc' / '*' / '*.npy'))) == 24
    assert not glob.glob(str(tmp_path / 'dc' / '*' / '*.tmp'))
    cold.clear()
    for p in paths:
        assert np.array_equal(images.read_pilatus(p), images.read_pilatus(p, cache=False))
    diskcache.clear()


def test_a_fast_first_read_leaves_the_rest_to_the_caller(exp, cold, monkeypatch):
    paths = _paths(exp)
    monkeypatch.setattr(images, 'FAST_READ_S', 10.0)
    assert images.prefetch(paths, workers=4) == 1 and len(cold) == 1


def test_a_slow_first_read_alone_does_not_send_a_local_disk_to_the_threads(exp, cold, monkeypatch):
    """The first read of a process pays one-time costs (PIL's plugins, measured 3.3-3.9 ms against 0.5-1 ms after):
    a slow first read and a fast second one are a local disk, left to the caller's own reads (the benchmark of
    2026-12-03 found a local reflectivity 13 % slower when one first read decided)."""
    paths = _paths(exp)
    monkeypatch.setattr(images, 'FAST_READ_S', 0.05)
    real, calls = images._read, []

    def first_slow(path):
        calls.append(path)
        if len(calls) == 1:
            time.sleep(0.1)
        return real(path)
    monkeypatch.setattr(images, '_read', first_slow)
    assert images.prefetch(paths, workers=4) == 2 and len(cold) == 2
