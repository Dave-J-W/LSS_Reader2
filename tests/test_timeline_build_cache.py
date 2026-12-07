"""#502: lss_core.timeline.build's ``cache``: a live tick makes again only what changed, and what it builds is what a
build without the cache builds, whether the file grew, has a line still being written, or changed above its end."""
import dataclasses
import os

import numpy as np
import pytest

from lss_core import timeline
from lss_core.experiment import Experiment
from test_point_times_once import NX, long_nx

needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def same(a, b, where='tl'):
    """Assert ``a`` and ``b`` are the same value all the way down (arrays by their values, NaN equal to NaN)."""
    if dataclasses.is_dataclass(a) and not isinstance(a, type):
        assert type(a) is type(b), where
        for f in dataclasses.fields(a):
            same(getattr(a, f.name), getattr(b, f.name), '%s.%s' % (where, f.name))
    elif isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        assert np.array_equal(np.asarray(a), np.asarray(b), equal_nan=True), where
    elif isinstance(a, (list, tuple)):
        assert type(a) is type(b) and len(a) == len(b), where
        for k, (x, y) in enumerate(zip(a, b)):
            same(x, y, '%s[%d]' % (where, k))
    elif isinstance(a, dict):
        assert type(a) is type(b) and list(a) == list(b), where
        for k in a:
            same(a[k], b[k], '%s[%r]' % (where, k))
    elif isinstance(a, float):
        assert isinstance(b, float) and (a == b or (a != a and b != b)), (where, a, b)
    else:
        assert a == b, (where, a, b)


def _grow(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


@needs_nx
def test_a_live_run_built_with_the_cache_is_built_as_without_it_and_keeps_what_did_not_change(tmp_path):
    path = str(tmp_path / 'live')
    long_nx(tmp_path / 'live', 4)
    full = open(path, encoding='utf-8').read()
    starts = [k for k in range(len(full)) if full.startswith('\n#S ', k)]
    cuts = [starts[29] + 1,                        # two copies: whole scans
            starts[33] + 200,                      # a line of the next scan still being written
            starts[33] + 1200,
            starts[44] + 1,                        # three copies
            len(full)]                             # four
    _grow(path, full[:cuts[0]])
    cache, fits, exp, last = {}, {}, None, None
    for cut in cuts:
        _grow(path, full[:cut])
        prev = exp
        exp = exp.refreshed() if exp is not None else Experiment(path)
        tl = timeline.build(exp, fit_cache=fits, cache=cache)
        same(tl, timeline.build(exp))
        if last is not None:                       # the scans before the last one read then: taken over
            before = {s.scan: s for s in last.spans}
            first = prev.series_info()[2]          # (not those whose series' clock starts at that last scan)
            keep = [s for s in tl.spans if s.scan in before and s.scan < max(before)
                    and first.get(s.scan) != max(before)]
            assert keep and all(s is before[s.scan] for s in keep)
            old = {id(e) for e in last.events}
            assert sum(id(e) in old for e in tl.events) >= len([e for e in last.events if e.after_scan < max(before)])
            hs = {h.scan: h for h in last.heights}
            kept = {s.scan for s in keep}                 # a height scan: taken over with its span
            assert any(h.scan in kept for h in tl.heights)
            assert all(h is hs[h.scan] for h in tl.heights if h.scan in kept)
        last = tl


@needs_nx
def test_a_file_changed_above_its_end_is_built_as_without_the_cache(tmp_path):
    path = str(tmp_path / 'live')
    long_nx(tmp_path / 'live', 2)
    cache = {}
    exp = Experiment(path)
    timeline.build(exp, cache=cache)
    text = open(path, encoding='utf-8').read()
    k = text.index('\n#C ') + 1                    # the first dated comment, now another one
    end = text.index('\n', k)
    changed = text[:k] + '#C Wed Sep 23 10:00:00 2026.  Sample_H reset from 1.5 to 0.' + text[end:]
    _grow(path, changed + text[text.index('\n#S ') + 1:])          # changed above, and grown
    exp = exp.refreshed()
    tl = timeline.build(exp, cache=cache)
    same(tl, timeline.build(exp))
    assert any(e.kind == 'set-zero' and e.old == 1.5 for e in tl.events)


@needs_nx
def test_the_comments_read_on_are_the_comments_read_in_full(tmp_path):
    """The dated comments read on from the last whole line read, as a live file grows (a line still being written,
    and CRLF line ends), are those comments() reads from the whole file."""
    path = str(tmp_path / 'live')
    long_nx(tmp_path / 'live', 2)
    text = open(path, encoding='utf-8').read().replace('\n', '\r\n')
    cache = {}
    for cut in (len(text) // 3, len(text) // 3 + 7, len(text) // 2 + 1, len(text) - 5, len(text)):
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text[:cut])
        found, sessions, kept = timeline._comments_read_on(path, cache)
        assert (found, sessions) == timeline.comments(path)
        assert kept <= len(found)


def test_events_sorted_without_key_tuples_are_in_the_same_order():
    """The two stable sorts (by scan, then by time) give the order of the sort by (time, scan) they replace."""
    import random
    rnd = random.Random(502)
    events = [timeline.Event(float(rnd.choice([1.0, 2.0, 3.0, 2.5])), 'gap', rnd.randrange(4), str(k))
              for k in range(200)]
    want = sorted(events, key=lambda e: (e.t, e.after_scan))
    got = sorted(events, key=timeline._after_scan)
    got.sort(key=timeline._time)
    assert [e.text for e in got] == [e.text for e in want]


def _built_both_ways(path, texts, nl='\n', options=None):
    """Each text written to ``path`` in turn (line ends ``nl``), read as a live run reads it, and built with one
    cache and without: the two builds are the same every time."""
    cache, fits, exp = {}, {}, None
    for j, text in enumerate(texts):
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text.replace('\n', nl))
        exp = exp.refreshed() if exp is not None else Experiment(path)
        kw = options[j % len(options)] if options else {}
        same(timeline.build(exp, fit_cache=fits, cache=cache, **kw), timeline.build(exp, **kw))


@needs_nx
def test_options_changed_and_a_file_shrunk_or_replaced_are_built_as_without_the_cache(tmp_path):
    long_nx(tmp_path / 'src', 2)
    full = open(str(tmp_path / 'src'), encoding='utf-8').read()
    starts = [k for k in range(len(full)) if full.startswith('\n#S ', k)]
    cuts = [s + 1 for s in starts[1:]] + [len(full)]
    path = str(tmp_path / 'live')
    _built_both_ways(path, [full[:c] for c in cuts[::3]], options=[
        dict(gap_minutes=20.0), dict(gap_minutes=5.0), dict(fit_heights=False),
        dict(motors=('Sample_X', 'Sample_H'))])
    other = full.replace('Sample_H', 'Sample_Z')                       # another file under the same name
    _built_both_ways(path, [full[:cuts[20]], full[:cuts[5]], other[:cuts[12] + 10], other, full])


@needs_nx
def test_crlf_and_lone_cr_files_are_built_as_without_the_cache(tmp_path):
    long_nx(tmp_path / 'src', 2)
    full = open(str(tmp_path / 'src'), encoding='utf-8').read()
    starts = [k for k in range(len(full)) if full.startswith('\n#S ', k)]
    texts = [full[:s + 300] for s in starts[1::4]] + [full]
    _built_both_ways(str(tmp_path / 'crlf'), texts, nl='\r\n')
    _built_both_ways(str(tmp_path / 'cr'), texts[::2], nl='\r')


@needs_nx
def test_the_comments_read_on_are_those_read_in_full_when_a_byte_cut_splits_a_line_end_or_a_character(tmp_path):
    long_nx(tmp_path / 'src', 2)
    full = open(str(tmp_path / 'src'), encoding='utf-8').read()
    k = full.index('\n#C ') + 1
    text = full[:k] + '#C Wed Sep 23 09:00:00 2026.  Sample_H reset from 1.5 to 0. éµÅ\n' + full[k:]
    raw = text.replace('\n', '\r\n').encode('utf-8')
    cuts = [raw.index(b'\xc3') + 1, raw.index(b'\xc3') + 2]              # inside a two-byte character
    cuts += [i + 1 for i in range(len(raw)) if raw[i:i + 1] == b'\r'][::60]   # between CR and LF
    cuts += list(range(1, len(raw), len(raw) // 37)) + [len(raw)]
    path, cache = str(tmp_path / 'bytes'), {}
    for c in sorted(set(cuts)):
        with open(path, 'wb') as f:
            f.write(raw[:c])
        found, sessions, _kept = timeline._comments_read_on(path, cache)
        assert (found, sessions) == timeline.comments(path), c


def test_events_with_a_time_of_nan_are_sorted_by_the_tuple_as_before():
    nan = float('nan')
    events = [timeline.Event(t, 'session', s, str(k)) for k, (t, s) in
              enumerate([(2.0, 1), (nan, 3), (1.0, 2), (nan, 1), (2.0, 0), (1.0, 2)])]
    want = sorted(events, key=lambda e: (e.t, e.after_scan))
    got = list(events)
    timeline._sort_events(got)
    assert [e.text for e in got] == [e.text for e in want]


@needs_nx
def test_a_scan_whose_kind_or_abort_changed_is_made_again(tmp_path):
    """A scan's span is taken over only while its kind and whether it was aborted are as they were: a series that
    took the scan in, or an abort read after it, makes it again (here simulated in the cache, as NX's growth never
    changes them)."""
    path = str(tmp_path / 'live')
    long_nx(tmp_path / 'live', 2)
    exp = Experiment(path)
    cache = {}
    tl = timeline.build(exp, cache=cache)
    n = tl.spans[3].scan
    for k, value in ((2, 'another kind'), (3, not tl.spans[3].aborted)):
        entry = list(cache['spans'][n])
        entry[k] = value
        entry[5] = dataclasses.replace(entry[5], kind='stale', aborted=value if k == 3 else entry[5].aborted)
        cache['spans'][n] = tuple(entry)
        again = timeline.build(exp, cache=cache)
        same(again, timeline.build(exp))
        assert next(s for s in again.spans if s.scan == n).kind != 'stale'
