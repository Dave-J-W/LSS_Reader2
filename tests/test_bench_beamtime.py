"""Timings of every reduction of a synthetic beamtime (#398; ``synthetic.beamtime``): each manifest call, cold
(the frames' memory cache cleared first, ``lss_core.images.CACHE.clear()``) and warm (the same ``Experiment``,
called again), in this process, printed as a table.

    LSS_BENCH_SIZE=medium python -m pytest tests/test_bench_beamtime.py -m bench -s -n0
    LSS_BENCH_SIZE=large  LSS_BENCH_ONLY=gid,burn_gid python -m pytest tests/test_bench_beamtime.py -m bench -s -n0

``LSS_BENCH_SIZE``: small, medium (default) or large. ``LSS_BENCH_ONLY``: a comma-separated list of data set
names or kinds to time (default all). The beamtime is built once into ``$LSS_SYNTHETIC_CACHE`` (default: a folder
in the system's temp folder) and reused by every later run; nothing is written into the repository (and, unlike
``-m bench``'s other tests, ``docs/timings.md`` is not touched). "Cold" clears the reader's own cache only: the
operating system's file cache stays warm after the first run, so the cold column is the reader's work and the
decoding of the frames, not the disk.
"""
import os
import time

import pytest

from lss_core import images
from synthetic import beamtime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _clock(f):
    t = time.perf_counter()
    out = f()
    return time.perf_counter() - t, out


@pytest.mark.bench
def test_time_every_call_of_the_beamtime(capsys):
    size = os.environ.get('LSS_BENCH_SIZE', 'medium')
    only = [x for x in os.environ.get('LSS_BENCH_ONLY', '').split(',') if x]
    assert not os.path.abspath(beamtime.cache_root()).startswith(ROOT), 'the cache must not be inside the repository'
    built, m = _clock(lambda: beamtime.cached(size))
    rows = []
    for d in m.datasets:
        if only and d.name not in only and d.kind not in only:
            continue
        t_open, exp = _clock(lambda: m.experiment(d))
        images.CACHE.clear()
        cold, res = _clock(lambda: m.run(d, exp))
        warm, _ = _clock(lambda: m.run(d, exp))
        assert res is not None
        rows.append((d, t_open, cold, warm))
    with capsys.disabled():
        print('\n\nsynthetic beamtime %r (seed %d): %d frames, %d spectra, %.0f MB in %s; %s' % (
            m.size, m.seed, m.frames, m.spectra, m.bytes / 1e6, m.root,
            'built now in %.1f s' % built if built > 2.0 else 'reused (%.2f s)' % built))
        print('%-10s %-9s %6s %7s %7s %8s %8s  %s' % ('data set', 'kind', 'frames', 'spectra', 'open s', 'cold s', 'warm s', 'call'))
        for d, t_open, cold, warm in rows:
            print('%-10s %-9s %6d %7d %7.2f %8.2f %8.2f  %s' % (d.name, d.kind, d.frames, d.spectra, t_open, cold, warm,
                                                                   d.call if len(d.call) < 56 else d.call[:53] + '...'))
        print('%-10s %-9s %6d %7d %7.2f %8.2f %8.2f' % ('total', '', sum(r[0].frames for r in rows),
                                                        sum(r[0].spectra for r in rows), sum(r[1] for r in rows),
                                                        sum(r[2] for r in rows), sum(r[3] for r in rows)))
    assert rows and all(r[2] >= 0 for r in rows)
