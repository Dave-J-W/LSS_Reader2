"""#476: Experiment.point_times worked out the file's scans and series (lss_core.series.scan_info, all_series)
again for every scan it was asked about, so the timeline of N scans cost N² (measured 2026-12-05: 22 s at 1,005
scans, 3.6 minutes at 3,000, on every live tick). Now Experiment.series_info works them out once per reading of
the file. The times are as before, scan for scan.

The long files are NX school's 15 scans repeated, each copy renumbered and shifted in time (its #D and #C dates
and the Epoch column), as the measurement was made."""
import calendar
import os
import re
import time

import numpy as np
import pytest

from lss_core import series as sermod
from lss_core import timeline, timing
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
FMT = '%a %b %d %H:%M:%S %Y'
DATE = re.compile(r'(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +\d+ '
                  r'\d\d:\d\d:\d\d \d{4}')
PERIOD = 2.5 * 3600.0


def long_nx(path, copies):
    """NX school's scans ``copies`` times over, written to ``path``; a file of fewer copies is the start of it."""
    lines = open(NX, encoding='utf-8', errors='replace').read().splitlines()
    first = next(i for i, x in enumerate(lines) if x.startswith('#S '))
    header, body = lines[:first], lines[first:]
    nscan = sum(1 for x in body if x.startswith('#S '))

    def shift(line, dt):
        return DATE.sub(lambda m: time.strftime(
            FMT, time.gmtime(calendar.timegm(time.strptime(' '.join(m.group(0).split()), FMT)) + dt)), line)
    out = header[:]
    for c in range(copies):
        dt, epoch = c * PERIOD, None
        for x in body:
            if x.startswith('#S '):
                parts = x.split(' ', 2)
                x, epoch = '#S %d %s' % (int(parts[1]) + c * nscan, parts[2]), None
            elif x.startswith('#L '):
                names = re.split(r'  +', x[3:].strip())
                epoch = names.index('Epoch') if 'Epoch' in names else None
            elif x.startswith(('#D ', '#C ')):
                x = shift(x, dt) if dt else x
            elif epoch is not None and x and x[0] in '-0123456789.':
                f = x.split()
                if len(f) > epoch:
                    f[epoch] = '%d' % (int(float(f[epoch])) + int(dt))
                    x = ' '.join(f)
            out.append(x)
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(out) + '\n')
    return str(path)


def point_times_before(exp, scan):
    """point_times as it was before #476: the series worked out again for this scan (the reference)."""
    p = exp.scans[scan].parameters
    offset = timing.utc_offset(p.get('FileEpoch'), p.get('FileDate'))
    first_date = None
    if timing.time_format(exp.scans[scan].columns) == 'old':
        for g in sermod.all_series(sermod.scan_info(exp._data, exp._par)):
            members = set(g.scans.values()) | set(n for n, _ in g.aux)
            if scan in members:
                start = set(g.scans.values()) | set(n for n, r in g.aux if r != 'sh')
                first_date = exp.scans[min(start or members)].parameters.get('Date')
                break
    return timing.point_times(exp.scans[scan].columns, p.get('Date'), offset,
                              series_t0=p.get('SeriesT0'), series_first_date=first_date)


def same_times(a, b):
    for k in ('format', 'precision_s', 'notes'):
        assert getattr(a, k) == getattr(b, k), k
    for k in ('start', 'end', 'overhead', 'since_series'):
        x, y = getattr(a, k), getattr(b, k)
        assert (x is None) == (y is None), k
        if x is not None:
            assert np.array_equal(np.asarray(x), np.asarray(y), equal_nan=True), k


@pytest.mark.parametrize('copies', [1, 4])
def test_every_scan_has_the_times_it_had(tmp_path, copies):
    exp = Experiment(NX if copies == 1 else long_nx(tmp_path / 'long', copies))
    assert len(exp.scans) == 15 * copies
    for n in sorted(exp.scans):
        same_times(exp.point_times(n), point_times_before(exp, n))


def test_the_series_are_worked_out_once_for_the_whole_timeline(tmp_path, monkeypatch):
    exp = Experiment(long_nx(tmp_path / 'long', 20))             # 300 scans
    calls = {'scan_info': 0, 'all_series': 0}
    for name in calls:
        real = getattr(sermod, name)

        def counted(*a, _real=real, _name=name, **k):
            calls[_name] += 1
            return _real(*a, **k)
        monkeypatch.setattr(sermod, name, counted)
    for n in exp.scans:
        exp.point_times(n)
    tl = timeline.build(exp, fit_heights=False)
    assert len(tl.spans) == 300
    assert calls == {'scan_info': 1, 'all_series': 1}


def test_a_file_grown_live_is_a_new_reading_with_its_own_series(tmp_path):
    path = long_nx(tmp_path / 'live', 2)
    exp = Experiment(path)
    before = exp.series_info()
    long_nx(tmp_path / 'live', 3)                                 # the run went on: 15 scans more
    grown = exp.refreshed()
    assert len(grown.scans) == 45 and exp.series_info() is before   # the old reading is left as it was
    fresh = Experiment(path)
    for n in sorted(fresh.scans):
        same_times(grown.point_times(n), fresh.point_times(n))


def test_a_live_tick_refits_only_the_new_height_scans(tmp_path, monkeypatch):
    from lss_core.fitcore import peaks
    path = long_nx(tmp_path / 'live', 2)
    plain = timeline.build(Experiment(path))
    cache = {}
    first = timeline.build(Experiment(path), fit_cache=cache)
    assert [h.scan for h in first.heights] == [g.scan for g in plain.heights]
    for h, g in zip(first.heights, plain.heights):              # the cache gives the fits a plain build makes
        a, b = vars(h.fit), vars(g.fit)
        assert a.keys() == b.keys()
        for k in a:
            if isinstance(a[k], np.ndarray) or isinstance(b[k], np.ndarray):
                assert np.array_equal(np.asarray(a[k]), np.asarray(b[k]), equal_nan=True), k
            else:
                assert repr(a[k]) == repr(b[k]), k
    fitted = []
    real = peaks.fit_super_gaussian
    monkeypatch.setattr(peaks, 'fit_super_gaussian', lambda *a, **k: fitted.append(1) or real(*a, **k))
    long_nx(tmp_path / 'live', 3)                                 # 15 scans more
    grown = Experiment(path).refreshed()
    again = timeline.build(grown, fit_cache=cache)
    new = [h for h in again.heights if h.scan > 30]
    assert len(fitted) == len(new) > 0                            # only the new copy's height scans were fitted
    assert len(again.heights) == len(plain.heights) + len(new)


@pytest.mark.bench
def test_time_the_timeline_of_long_runs(tmp_path, capsys):
    """Not a pass/fail test: timeline.build at 300, 1,005 and 3,000 scans, a plain build and a live tick with the
    fit cache, printed (``python -m pytest tests/test_point_times_once.py -m bench -s -n0``). Measured 2026-12-05 on
    the owner's PC (loaded): 0.26-0.36 / 1.1-1.9 / 5.2-5.4 s plain, from 1.35 / 21.5 / 215 s before #476; a live
    tick with the cache 0.03 / 0.13 / 1.3 s."""
    rows = []
    for copies in (20, 67, 200):
        path = long_nx(tmp_path / ('long_%d' % copies), copies)
        exp = Experiment(path)
        t = time.perf_counter()
        timeline.build(exp)
        plain = time.perf_counter() - t
        cache = {}
        timeline.build(exp, fit_cache=cache)
        t = time.perf_counter()
        timeline.build(exp.refreshed(), fit_cache=cache)
        tick = time.perf_counter() - t
        rows.append((len(exp.scans), plain, tick))
    with capsys.disabled():
        print('\nscans | timeline.build | live tick with the fit cache')
        for n, a, b in rows:
            print('%5d | %6.2f s | %6.2f s' % (n, a, b))
