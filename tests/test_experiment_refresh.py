"""An Experiment brought up to date with its SPEC file (#414, part 2): ``Experiment.refreshed()`` holds what a new
``Experiment(specfile)`` holds, bit for bit (every scan's columns, with their layout, and parameters; the scan list;
each scan's Data and Par), whether the file grew (only the last scan read and what follows it are read, as the
window's live updates read them) or changed above it (read again in full). The Experiment it was called on is left
as it was. The window keeps one, for the timeline, the burn path and live remakes."""
import os
import re
import struct

import numpy as np
import pytest

import synth
from lss_core.experiment import Experiment

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  'sample_data', 'NX_school', '2026sep', '20260923')


def _same(a, b, path=''):
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        assert isinstance(a, np.ndarray) and isinstance(b, np.ndarray), path
        assert (a.dtype, a.shape, a.strides) == (b.dtype, b.shape, b.strides) and a.tobytes() == b.tobytes(), path
    elif isinstance(a, dict):
        assert isinstance(b, dict) and list(a) == list(b), path
        for k in a:
            _same(a[k], b[k], '%s/%s' % (path, k))
    elif isinstance(a, (list, tuple)):
        assert type(a) is type(b) and len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, '%s[%d]' % (path, i))
    elif isinstance(a, float):
        assert isinstance(b, float) and struct.pack('<d', a) == struct.pack('<d', b), path
    else:
        assert type(a) is type(b) and a == b, path


def _holds_the_same(got, new):
    assert list(got.scans) == list(new.scans)
    for n in new.scans:
        x, y = got.scans[n], new.scans[n]
        assert (x.number, x.command, x.detector) == (y.number, y.command, y.detector), n
        _same(x.columns, y.columns, 'columns %s' % n)
        _same(x.parameters, y.parameters, 'parameters %s' % n)
    _same(got._data.get('ScanNums'), new._data.get('ScanNums'), 'ScanNums')
    for n in set(new._data.get('ScanNums', [])):
        _same(got._data[n], new._data[n], 'Data %s' % n)
        _same(got._par[n], new._par[n], 'Par %s' % n)
    assert (got.specfile, got.folder, got.mca_folder) == (new.specfile, new.folder, new.mca_folder)


def _cuts(text):
    """Where a live file can stop: before each scan, after its #S line, after each of its lines, and in the
    middle of a line."""
    starts = [m.start() for m in re.finditer(r'(?m)^#S ', text)]
    out = set()
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(text)
        lines = [m.end() for m in re.finditer(r'\n', text[s:e])]
        out.update(s + x for x in lines[::max(1, len(lines) // 6)])
        out.update((s, (s + e) // 2))
    return sorted(c for c in out if c > starts[0]) + [len(text)]


def _grow(source, tmp_path):
    """Grow a copy of ``source`` cut by cut; at each cut the chained ``refreshed()`` against a new Experiment."""
    text = open(source, encoding='utf-8').read()
    live = tmp_path / os.path.basename(source)
    reads = []
    exp = None
    for c in _cuts(text):
        live.write_text(text[:c], encoding='utf-8', newline='')
        try:
            new = Experiment(str(live))
        except Exception as e:                                # a file ending in an #S line: neither reads it
            if exp is not None:
                with pytest.raises(type(e)):
                    exp.refreshed()
            exp = None
            continue
        if exp is None:
            exp = new
            continue
        before = {n: (id(s), id(s.columns), id(s.parameters)) for n, s in exp.scans.items()}
        nums = list(exp._data['ScanNums'])
        got = exp.refreshed()
        assert {n: (id(s), id(s.columns), id(s.parameters)) for n, s in exp.scans.items()} == before
        assert exp._data['ScanNums'] == nums                  # the one it was called on: left as it was
        _holds_the_same(got, new)
        assert got._read == new._read                         # the digest carried on is a fresh read's (#505)
        kept = [n for n in got.scans if got.scans[n] is exp.scans.get(n)]
        # #505: a scan whose entries the live read left as they were keeps its Scan; the one read again doesn't
        assert nums[-1] not in kept
        assert kept == [n for n in got.scans if n != nums[-1] and n in exp.scans
                        and got._data[n] is exp._data[n] and got._par[n] is exp._par[n]]
        reads.append(got)
        exp = got
    return reads


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_nx_grown_cut_by_cut(tmp_path):
    assert len(_grow(NX, tmp_path)) > 50


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_scans_numbered_from_5_with_a_gap_and_a_number_twice(tmp_path):
    """The reader's own check ('identical scans') answers otherwise read live than read in full; the scans don't."""
    k = [0]

    def renumber(m):
        k[0] += 1
        return '#S %d ' % {1: 5, 2: 6, 3: 9, 8: 9}.get(k[0], k[0] + 7)
    src = tmp_path / 'renumbered'
    src.write_text(re.sub(r'(?m)^#S (\d+) ', renumber, open(NX, encoding='utf-8').read()), encoding='utf-8')
    (tmp_path / 'grown').mkdir()
    _grow(str(src), tmp_path / 'grown')


@pytest.mark.parametrize('make', ['xfntr', 'identical', 'absorbers', 'burn'])
def test_synthetic_files_grown_cut_by_cut(tmp_path, make):
    """MCA scans whose absorber and monitor gain come from the scans above them, a scan number twice, absorbers
    changing between scans, a burn."""
    made = {'xfntr': lambda d: synth.make_xfntr_dataset(d, absorber=2, lead_absorber=1),
            'identical': synth.make_identical_scans_dataset,
            'absorbers': synth.make_absorber_patch_dataset,
            'burn': synth.make_burn_dataset}[make](str(tmp_path / 'src'))
    spec = made if isinstance(made, str) else made[0]
    (tmp_path / 'grown').mkdir()
    assert _grow(spec, tmp_path / 'grown')


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_only_what_the_file_gained_is_read(tmp_path, monkeypatch):
    import spec_routines
    text = open(NX, encoding='utf-8').read()
    live = tmp_path / 'live'
    cut = [m.start() for m in re.finditer(r'(?m)^#S ', text)][8]
    live.write_text(text[:cut], encoding='utf-8')
    exp = Experiment(str(live))
    starts = []
    real = spec_routines.specread

    def spy(*a, **k):
        starts.append(k.get('startLineNum', 0))
        return real(*a, **k)
    monkeypatch.setattr(spec_routines, 'specread', spy)
    live.write_text(text, encoding='utf-8')
    got = exp.refreshed()
    assert starts == [exp._read[0]] and starts[0] > 0         # one reading, from the last scan read on
    _holds_the_same(got, Experiment(str(live)))
    last = exp._data['ScanNums'][-1]                          # #505: only the last scan read and the new ones are built
    assert [n for n in got.scans if got.scans[n] is not exp.scans.get(n)] == [n for n in got.scans if n >= last]


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('change', ['above', 'shrank'])
def test_a_file_changed_above_the_last_scan_is_read_again_in_full(tmp_path, change):
    text = open(NX, encoding='utf-8').read()
    live = tmp_path / 'live'
    live.write_text(text, encoding='utf-8')
    exp = Experiment(str(live))
    if change == 'above':                                     # a value in scan 1 changed, the length too
        first = text.index('\n', text.index('#L', text.index('#S 1 '))) + 1
        line_end = text.index('\n', first)
        row = text[first:line_end].split()
        row[0] = repr(float(row[0]) + 0.125)
        text = text[:first] + ' '.join(row) + text[line_end:]
    else:                                                     # the last three scans gone
        text = text[:[m.start() for m in re.finditer(r'(?m)^#S ', text)][-3]]
    live.write_text(text, encoding='utf-8')
    got = exp.refreshed()
    _holds_the_same(got, Experiment(str(live)))
    assert not any(got.scans[n] is exp.scans.get(n) for n in got.scans)     # read in full: nothing kept (#505)
    assert list(got.scans) != list(exp.scans) or any(
        not np.array_equal(got.scans[n].columns[c], exp.scans[n].columns[c])
        for n in got.scans for c in got.scans[n].columns)


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_a_tick_with_no_scan_changed_keeps_the_series_and_a_grown_file_has_a_fresh_reads(tmp_path):
    """#505: series_info of a refreshed reading in which no scan changed is the reading's before (all_series is a
    function of the ScanInfo alone); once a scan grew, it is worked out again, as a fresh read's."""
    text = open(NX, encoding='utf-8').read()
    live = tmp_path / 'live'
    cut = [m.start() for m in re.finditer(r'(?m)^#S ', text)][12]
    live.write_text(text[:cut], encoding='utf-8', newline='')
    exp = Experiment(str(live))
    before = exp.series_info()
    same = exp.refreshed()                                    # the file did not change
    assert same.series_info() is before
    live.write_text(text[:cut + 200], encoding='utf-8', newline='')
    grown = same.refreshed()
    got, fresh = grown.series_info(), Experiment(str(live)).series_info()
    assert got is not before
    assert got[0] == fresh[0] and repr(got[1]) == repr(fresh[1]) and got[2] == fresh[2]
