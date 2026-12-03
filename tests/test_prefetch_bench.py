"""Wall-clock of reading frames one by one against ``images.prefetch`` (#398). Not a pass/fail test.

    pytest -m bench -s tests/test_prefetch_bench.py

A network drive is simulated by a fixed latency added to every file read (``LATENCY`` seconds, a sleep, which
releases the GIL as a wait for the network does); local disk adds none. Cold memory cache, disk cache off. The
table is printed, and appended to the file in LSS_PREFETCH_BENCH_OUT when that is set (docs/timings.md is
written by test_bench_selection.py only). Each case is the median of REPEATS runs, the serial and the
prefetch runs interleaved.
"""
import os
import statistics
import time

import pytest

from lss_core import images
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
LATENCY = float(os.environ.get('LSS_PREFETCH_LATENCY', '0.02'))
REPEATS = int(os.environ.get('LSS_PREFETCH_REPEATS', '5'))
SCANS = [6, 7, 8, 9]

pytestmark = pytest.mark.bench


def _median(fn, repeats=REPEATS):
    times = []
    for _ in range(repeats):
        images.CACHE.clear()
        t = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t)
    return statistics.median(times)


def test_prefetch_timings(monkeypatch):
    if not os.path.exists(NX):
        pytest.skip('NX sample data not present')
    monkeypatch.setenv('LSS_READER_DISK_CACHE', 'off')
    exp = Experiment(NX)
    paths = [f.path for f in exp.frames(SCANS)]
    real = images._read
    lines = ['| case | latency/file | workers | seconds | speed-up |', '|---|---|---|---|---|']

    def slow(path):
        time.sleep(LATENCY)
        return real(path)

    def serial():
        for p in paths:
            images.read_pilatus(p)

    exp.reflectivity(SCANS, workers=1)                  # imports and parsing paid once, outside the timings
    for latency in (LATENCY, 0.0):
        monkeypatch.setattr(images, '_read', slow if latency else real)
        base = _median(serial)
        lines.append('| read %d frames, one by one | %g s | 1 | %.3f | 1.0 |' % (len(paths), latency, base))
        for n in (1, 2, 4, 8):
            t = _median(lambda: images.prefetch(paths, workers=n) and None or [images.read_pilatus(p) for p in paths])
            lines.append('| read %d frames, prefetch | %g s | %d | %.3f | %.2f |' % (len(paths), latency, n, t, base / t))
        # warm: everything cached
        for p in paths:
            images.read_pilatus(p)
        t0 = time.perf_counter()
        for p in paths:
            images.read_pilatus(p)
        lines.append('| the same, warm cache | %g s | - | %.4f | - |' % (latency, time.perf_counter() - t0))
        old = images.prefetch
        for label, n in (('no prefetch', None), ('prefetch', 1), ('prefetch', 2), ('prefetch', 4), ('prefetch', 8)):
            if n is None:
                monkeypatch.setattr(images, 'prefetch', lambda *a, **k: 0)
                t = _median(lambda: exp.reflectivity(SCANS, workers=1))
                ref = t
                monkeypatch.setattr(images, 'prefetch', old)
            else:
                t = _median(lambda: exp.reflectivity(SCANS, workers=n))
            lines.append('| reflectivity(%s), %s | %g s | %s | %.3f | %.2f |'
                         % (SCANS, label, latency, n or '-', t, ref / t))
    text = '\n'.join(lines)
    print('\n' + text)
    out = os.environ.get('LSS_PREFETCH_BENCH_OUT')
    if out:
        with open(out, 'a') as f:
            f.write(text + '\n')
