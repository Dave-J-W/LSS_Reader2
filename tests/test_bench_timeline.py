"""Wall-clock timing of the timeline tab (#477) at 300 and 3,000 scans: NX school's 15 scans repeated, the real
window, offscreen (tests/timelinebench.py says how each step is timed).

Not a pass/fail test: it writes its section of docs/timings.md (or of the file in LSS_BENCH_OUT), between the
marks ``<!-- bench:timeline -->`` (tests/benchout.py). Run with

    pytest -m bench -n0 -s tests/test_bench_timeline.py

The aims are #477's: a live tick under 100 ms and an interaction under 50 ms at 3,000 scans."""
import os
import platform
import statistics

import pytest

import benchout
import timelinebench as tb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('LSS_BENCH_OUT', os.path.join(ROOT, 'docs', 'timings.md'))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

pytestmark = [pytest.mark.gui, pytest.mark.bench,
              pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]

ROWS = (('first', 'the tab shown: the file read and drawn (s; longest freeze)', ''),
        ('fresh', 'the view drawn again from nothing', ''),
        ('paint', 'a paint at Fit all', ''),
        ('live', 'one scan more: the timeline\'s update (s; longest freeze; items made)', 'freeze < 0.1'),
        ('tick', 'one scan more: the whole live tick (s; longest freeze)', 'freeze < 0.1'),
        ('zoom', 'a zoom step in from Fit all, painted (worst of 5)', '< 0.05'),
        ('hover', 'a mouse move over the lanes (average; worst of 60)', '< 0.05'),
        ('env', 'the Environment lane on (Monc); off (each: s; longest freeze)', ''),
        ('resize', 'the window 80 px taller: the lanes grow', ''))


def _cell(v):
    if isinstance(v, list):                                    # runs of one step: median (range) of each value
        cols = list(zip(*v))
        return '; '.join(('%d' % statistics.median(c)) if isinstance(c[0], int) else
                         '%.3f (%.3f-%.3f)' % (statistics.median(c), min(c), max(c)) for c in cols)
    if isinstance(v, tuple):
        return '; '.join(('%d' % x) if isinstance(x, int) else ('%.3f' % x) for x in v)
    return '%.3f' % v


def test_timeline_timings(window, qapp, recorder, tmp_path):
    got = {}
    for copies in (20, 200):
        folder = tmp_path / ('n%d' % copies)
        folder.mkdir()
        got[copies] = tb.measure(window, qapp, folder, copies, reps=3)
    lines = ['## The timeline tab at thousands of scans (#477)', '',
             'Written by `pytest -m bench -n0 tests/test_bench_timeline.py`. NX school\'s 15 scans repeated (public '
             'data), the real window at its least height, offscreen Qt (%d font families: with none, no label is '
             'drawn), %s, Python %s. Seconds; one run, except "one scan more": median (range) of 3 runs. "Longest freeze": the longest time the window handled no '
             'event. The freeze varies with where Python\'s full garbage collection falls (about 0.04 s: measured 0.057-0.080 s '
             'with it disabled, 0.104-0.142 s with it). The aims are #477\'s, at 3,000 scans.' % (tb.fonts(), platform.machine(),
                                                                platform.python_version()), '',
             '| Step | 300 scans | 3,000 scans | Aim at 3,000 |', '|---|---|---|---|']
    lines += ['| %s | %s | %s | %s |' % (text, _cell(got[20][k]), _cell(got[200][k]), aim) for k, text, aim in ROWS]
    benchout.write_section(OUT, 'timeline', lines)
    print('\n'.join(lines))
    assert recorder.exceptions == []
