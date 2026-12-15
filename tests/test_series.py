"""Scan series, "scan i of N" (F39, Stage 3): the proposed '#U Series' line
(docs/handoff_out/05-scan-series-syntax.md), SPEC's abort comment, and the
guess for files without the line. Every row of the proposal's table of
cancellation cases has a test here."""
import os

import numpy as np
import pytest

import synth
from lss_core import series
from spec_routines import specread

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _scan(num, npts=5, planned=5, sid=None, i=None, n=None, kind='reflectivity', role=None, aborted=None,
          end=None, command=None, header='', macro=None, q0=None):
    q0 = 0.02 * num if q0 is None else q0          # consecutive scan numbers overlap in Qz
    qz = np.linspace(q0, q0 + 0.03, npts)
    text = synth.spec_scan(num, 's', synth.REF_COLUMNS, synth.ref_rows(qz),
                           command=command or 'hklscan 0 0 0 0 %g %g %d 1' % (qz[0], qz[0] + 0.03, planned - 1))
    head, body = text.split('\n', 1)
    extra = ''
    if sid is not None:
        words = ['id=%s' % sid, 'kind=%s' % kind] + (['i=%d' % i] if i else []) + (['n=%d' % n] if n else [])
        words += ['role=%s' % role] if role else []
        extra = '#U Series ' + ' '.join(words) + '\n'
    if macro is not None:
        extra += '#U SeriesMacro %s\n' % macro
    extra += header
    if '#V' in header:              # a fluorescence scan (fluo_p) has no image line
        body = ''.join(l for l in body.splitlines(True) if not l.startswith('#B0'))
    tail = ''
    if aborted is not None:
        tail += '#C Thu Nov 19 10:00:00 2026.  Scan aborted after %d points.\n' % aborted
    if end is not None:
        tail += '#C Series id=%s end %s\n' % (sid, end)
    return head + '\n' + extra + body.rstrip('\n') + '\n' + tail + '\n'


def _groups(tmp_path, scans, growing=False):
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    info = series.scan_info(r.Data, r.Par)
    return series.group(info, growing=growing), info


def test_parsing_the_line_and_the_command():
    assert series.parse_series('id=6-17 i=2 n=4 kind=gid level=1 junk'.split()) == \
        dict(id='6-17', i=2, n=4, kind='gid', level='1')
    assert series.planned_points('ascan dth 14 18 40 7') == 41
    assert series.planned_points('hklscan 0 0 0 0 0.0175 0.04 18 2') == 19
    assert series.planned_points('getandsave_mca 10') is None
    assert series.aborted_after('#C Wed Sep 23 11:12:13 2026.  Scan aborted after 4 points.') == 4


def test_reader_keeps_series_macro_and_abort(tmp_path):
    scans = [_scan(1, sid='a', i=1, n=2), _scan(2, npts=3, sid='a', i=2, n=2, aborted=3, end='status=aborted after=2')]
    scans[0] = scans[0].replace('#U Series', '#U SeriesMacro xr_ref 0.02 0.1\n#U Series')
    r = specread(synth.write_spec(str(tmp_path / 's'), scans), data={}, par={})
    assert r.Par[1]['Series'] == dict(id='a', kind='reflectivity', i=1, n=2)
    assert r.Par[1]['SeriesMacro'] == 'xr_ref 0.02 0.1'
    assert r.Par[2]['AbortedAfter'] == 3 and r.Par[2]['SeriesEnd'] == dict(id='a', status='aborted', after=2)
    assert len(r.Data[2]['L']) == 3                      # the data are still read in full


def test_complete(tmp_path):
    (s,), _ = _groups(tmp_path, [_scan(k, sid='a', i=k, n=3) for k in (1, 2, 3)])
    assert (s.status, s.data_scans, s.missing, s.label()) == ('complete', [1, 2, 3], [], 'reflectivity 3/3')


def test_partial_when_a_scan_is_short(tmp_path):
    (s,), _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=2), _scan(2, npts=2, sid='a', i=2, n=2, aborted=2)])
    assert s.status == 'partial' and 'scan 2 (2 of 2) aborted after 2 of 5 points' in s.why


def test_stopped_at_the_last_point_is_complete(tmp_path):
    (s,), _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=1, aborted=5)])      # NX scan 13: 21 of 21
    assert s.status == 'complete'


def test_aborted_by_the_macros_end_line(tmp_path):
    (s,), _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=3), _scan(2, sid='a', i=2, n=3, end='status=aborted after=2')],
                      growing=True)
    assert s.status == 'aborted' and s.missing == [3] and 'aborted after scan 2 of 3' in s.why


def test_aborted_when_another_scan_follows(tmp_path):
    groups, _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=3), _scan(2, sid='a', i=2, n=3),
                                   _scan(3, command='ascan sh -1 1 4 1')], growing=True)
    assert groups[0].status == 'aborted' and 'other scans follow it' in groups[0].why
    groups, _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=3), _scan(2, sid='b', i=1, n=1)], growing=True)
    assert [g.status for g in groups] == ['aborted', 'complete']


def test_aborted_when_the_last_scan_is_short(tmp_path):
    (s,), _ = _groups(tmp_path, [_scan(1, sid='a', i=1, n=3), _scan(2, npts=2, sid='a', i=2, n=3, aborted=2)],
                      growing=True)
    assert s.status == 'aborted' and 'missing' in s.why and 'aborted after 2' in s.why


def test_in_progress_only_while_the_file_grows(tmp_path):
    scans = [_scan(1, sid='a', i=1, n=3), _scan(2, sid='a', i=2, n=3)]
    (s,), _ = _groups(tmp_path, scans, growing=True)
    assert s.status == 'in_progress' and s.label() == 'reflectivity 2/3 (in progress)'
    (s,), _ = _groups(tmp_path, scans, growing=False)
    assert s.status == 'aborted' and 'not growing' in s.why


def test_alignment_scans_and_a_resumed_series(tmp_path):
    scans = [_scan(1, sid='a', i=1, n=3), _scan(2, sid='a', role='align', command='a2scan sh -1 1 oh -1 1 4 1'),
             _scan(3, sid='a', i=2, n=3), _scan(4, sid='b', i=1, n=1), _scan(5, sid='a', i=3, n=3)]
    groups, _ = _groups(tmp_path, scans)
    a = groups[0]
    assert a.data_scans == [1, 3, 5] and a.aux == [(2, 'align')] and a.status == 'complete'


def test_inference_on_files_without_the_line(tmp_path):
    scans = [_scan(1), _scan(2, command='a2scan sh -1 1 oh -1 1 4 1'), _scan(2 + 1), _scan(4),
             _scan(5, command='ascan ih 0 0 4 10'), _scan(6)]
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    got = series.infer(series.scan_info(r.Data, r.Par))
    # scans 1, 3, 4 move up in Qz and overlap (0.02k .. 0.02k+0.03); 5 is a fixed position, not alignment:
    # a burn scan (ascan ih without movement, the beamline's standard; owner, 2026-11-21). The sh scan 2
    # belongs to the series after it (owner, 2026-12-02, #381; it was 1's 'align' scan before)
    assert [(g.kind, g.data_scans, g.aux) for g in got] == [('reflectivity', [1], []),
                                                            ('reflectivity', [3, 4], [(2, 'sh')]),
                                                            ('burn', [5], []),
                                                            ('reflectivity', [6], [])]
    assert all(g.inferred and g.n is None for g in got)


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_inference_on_the_nx_school_file():
    r = specread(NX, data={}, par={})
    info = series.scan_info(r.Data, r.Par)
    assert [(x.num, x.points, x.planned) for x in info if x.aborted] == [(4, 15, 21), (12, 4, 41)]
    got = [(g.kind, g.data_scans, [a for a, _ in g.aux], g.status) for g in series.infer(info)]
    # scans 4, 5, 10 and 13 are sh scans (a2scan sh oh): each belongs to the experiment after it (owner,
    # 2026-12-02, #381); before, each was attached to the series before it
    assert got == [('reflectivity', [3], [], 'complete'), ('reflectivity', [6, 7, 8, 9], [4, 5], 'complete'),
                   ('gid', [11, 12], [10], 'partial'), ('burn', [14], [13], 'complete'),
                   ('burn', [15], [], 'complete')]          # burn scans: ascan ih without movement (2026-11-21)
    assert {r for g in series.infer(info) for _, r in g.aux} == {'sh'}
    assert series.group(info) == []                      # no '#U Series' lines in this file


def test_a_scan_without_parameters_is_still_said_to_have_none(tmp_path):
    """Reading the abort comment must not hide 'No parameters!!' (the
    'parameters' check counts header values only; seen on a bu file)."""
    text = '#S 1  getandsave_mca 10\n\n#C Thu Nov 19 10:00:00 2026.  Scan aborted after 0 points.\n\n'
    r = specread(synth.write_spec(str(tmp_path / 's'), [text]), data={}, par={})
    assert r.Par[1]['Message'] == 'No parameters!!' and r.Par[1]['AbortedAfter'] == 0


# ---- the review of 2026-11-21 (section 3, step R1) ------------------------------

def test_xfntr_and_energy_scans_are_not_reflectivity(tmp_path):
    """Measured for the review: every `fluo_p` scan (an hklscan with a '#V'
    line) of the owner's XFNTR file was inferred as reflectivity. Now:
    consecutive '#V' hklscans are one xfntr series, escans energy series
    (each its own since #563, owner 2026-12-09: "escans generally
    standalone"; before, [7, 8] was one), plain hklscans still
    reflectivity."""
    v = '#V 1\n'
    scans = [_scan(1, header=v), _scan(2, header=v), _scan(3, command='a2scan sh -1 1 oh -1 1 4 1'),
             _scan(4, header=v), _scan(5), _scan(6),
             _scan(7, command='escan 10 9.9 10.1 1 0 3 6 0.5'), _scan(8, command='escan 10 9.9 10.1 1 0 3 6 0.5')]
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    got = [(g.kind, g.data_scans, g.aux) for g in series.infer(series.scan_info(r.Data, r.Par))]
    assert got == [('xfntr', [1, 2, 4], [(3, 'sh')]), ('reflectivity', [5, 6], []), ('energy', [7], []),
                   ('energy', [8], [])]


ESCAN = 'escan 10 9.9 10.1 1 0 3 6 0.5'


def test_each_escan_is_its_own_series_with_the_sh_scan_before_it(tmp_path):
    """#563 (owner, 2026-12-09, on a real file: clicking one escan selected every escan): escan, sh, escan, sh,
    escan gives one energy series per escan, each with the sh scan just before it (#381); the last sh scan, with no
    series after it, forms an alignment series of its own, as one after a burn scan does."""
    scans = [_scan(1, command='a2scan sh -1 1 oh -1 1 4 1'), _scan(2, command=ESCAN),
             _scan(3, command='a2scan sh -1 1 oh -1 1 4 1'), _scan(4, command=ESCAN),
             _scan(5, command='a2scan sh -1 1 oh -1 1 4 1'), _scan(6, command=ESCAN), _scan(7, command=ESCAN),
             _scan(8, command='a2scan sh -1 1 oh -1 1 4 1')]
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    got = [(g.kind, g.data_scans, g.aux) for g in series.infer(series.scan_info(r.Data, r.Par))]
    assert got == [('energy', [2], [(1, 'sh')]), ('energy', [4], [(3, 'sh')]), ('energy', [6], [(5, 'sh')]),
                   ('energy', [7], []), ('alignment', [8], [])]


# ---- sh scans (#381; owner, 2026-12-02) -------------------------------------------

SH = 'a2scan sh -1 1 oh -1 1 4 1'


def _infer(tmp_path, scans):
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    return [(g.kind, g.data_scans, g.aux) for g in series.infer(series.scan_info(r.Data, r.Par))]


@pytest.mark.parametrize('order, want', [
    # the issue's table: S an sh scan, R reflectivity scans that join one series (each R's Qz overlaps the last)
    ('S', [('alignment', [1], [])]),                                        # alone: listed, as its own series
    ('SRR', [('reflectivity', [2, 3], [(1, 'sh')])]),                       # before: the series after it
    ('RSR', [('reflectivity', [1, 3], [(2, 'sh')])]),                       # between: stays inside
    ('RRS', [('reflectivity', [1, 2], [(3, 'sh')])]),                       # after, nothing follows: as before
])
def test_an_sh_scan_belongs_to_the_series_after_it(tmp_path, order, want):
    scans, nr = [], 0
    for k, c in enumerate(order, 1):
        if c == 'S':
            scans.append(_scan(k, command=SH))
        else:
            nr += 1
            scans.append(_scan(k, q0=0.02 * nr))
    assert _infer(tmp_path, scans) == want


def test_sh_scan_edges(tmp_path):
    """An sh scan before a new series goes to it, not to the series before; before a burn it is the burn's;
    an alignment scan right after it goes with it; only an a2scan of sh and oh over a range is an sh scan."""
    assert _infer(tmp_path, [_scan(1), _scan(2, command=SH), _scan(3, q0=0.3)]) == [     # 3 starts a series
        ('reflectivity', [1], []), ('reflectivity', [3], [(2, 'sh')])]
    assert _infer(tmp_path, [_scan(1, command=SH), _scan(2, command='ascan th -1 1 4 1'), _scan(3)]) == [
        ('reflectivity', [3], [(1, 'sh'), (2, 'align')])]
    assert _infer(tmp_path, [_scan(1, command=SH), _scan(2, command='ascan ih 0 0 4 10')]) == [
        ('burn', [2], [(1, 'sh')])]
    assert _infer(tmp_path, [_scan(1, command=SH), _scan(2, command='getandsave_mca 10'), _scan(3)]) == [
        ('alignment', [1], []), ('reflectivity', [3], [])]                # something else in between
    assert series.is_sh_scan(SH) and series.is_sh_scan('a2scan  sh -2.2785 -2.1185  oh -1.37 -1.05  20 1')
    for other in ('ascan oh -1 1 4 1', 'ascan ih -1 1 4 1', 'ascan sh -1 1 4 1', 'a2scan sh 1 1 oh -1 1 4 1',
                  'a2scan oh -1 1 sh -1 1 4 1', 'a2scan sh -1'):
        assert not series.is_sh_scan(other), other
    # an ordinary alignment scan keeps its old handling: inside an open series as 'align', else nowhere
    assert _infer(tmp_path, [_scan(1), _scan(2, command='ascan oh -1 1 4 1'), _scan(3, q0=0.04)]) == [
        ('reflectivity', [1, 3], [(2, 'align')])]
    assert series.aux_kind('sh', 'gid') == series.aux_kind('align', 'gid') == 'alignment'
    assert series.aux_kind('direct', 'gid') == 'gid'


def test_lined_and_plain_scans_together(tmp_path):
    """A file whose later scans have '#U Series' lines and earlier ones not:
    both kinds of series (before: `group(info) or infer(info)` dropped the
    guessed ones); '#U SeriesMacro' reaches the series."""
    scans = [_scan(1), _scan(2), _scan(3, sid='r9', i=1, n=2, macro='refl_run 0.02 0.5'),
             _scan(4, sid='r9', i=2, n=2)]
    spec = synth.write_spec(str(tmp_path / 's'), scans)
    r = specread(spec, data={}, par={})
    info = series.scan_info(r.Data, r.Par)
    allof = series.all_series(info)
    assert [(g.id, g.kind, g.data_scans, g.inferred) for g in allof] == [
        ('inferred-1', 'reflectivity', [1, 2], True), ('r9', 'reflectivity', [3, 4], False)]
    assert allof[1].macro == 'refl_run 0.02 0.5' and allof[1].status == 'complete'
    assert series.all_series([]) == []


def test_an_update_lists_each_scan_once(tmp_path):
    """"Update Specfile" re-reads the last scan (it may have grown); its
    number was appended again, so every update warned of a repeated scan
    and the series guess split (found 2026-11-22 while tying saved results
    to series)."""
    spec = synth.write_spec(str(tmp_path / 's'), [_scan(1), _scan(2)])
    r = specread(spec, data={}, par={})
    with open(spec, 'a') as f:
        f.write(_scan(3))
    r2 = specread(spec, startLineNum=r.endLineNum, endScanNum=r.Data['NumOfScans'], data=r.Data, par=r.Par)
    assert r2.Data['ScanNums'] == [1, 2, 3]
    got = series.infer(series.scan_info(r2.Data, r2.Par))
    assert [(g.kind, g.data_scans) for g in got] == [('reflectivity', [1, 2, 3])]


def test_scan_info_keeps_only_the_scans_a_live_read_left_alone(tmp_path):
    """#493: with a cache, scan_info gives what it gives without one. A scan that is not the last, and whose
    entries a live read left as they were, keeps its ScanInfo (the same object). The last scan, which a live
    read re-reads, is never kept, and an entry that was replaced is read again."""
    spec = synth.write_spec(str(tmp_path / 's'), [_scan(1), _scan(2)])
    r = specread(spec, data={}, par={})
    cache = {}
    first = series.scan_info(r.Data, r.Par, cache)
    assert first == series.scan_info(r.Data, r.Par) and set(cache) == {1}
    with open(spec, 'a') as f:                                   # the file grows, read as liveRead reads it
        f.write(_scan(3))
    r2 = specread(spec, startLineNum=r.endLineNum, endScanNum=r.Data['NumOfScans'], data=r.Data, par=r.Par)
    again = series.scan_info(r2.Data, r2.Par, cache)
    assert again == series.scan_info(r2.Data, r2.Par) and [x.num for x in again] == [1, 2, 3]
    assert again[0] is first[0] and set(cache) == {1, 2}
    r2.Data[1] = dict(r2.Data[1], ScanLine=r2.Data[1]['ScanLine'].replace('hklscan', 'ascan', 1))
    third = series.scan_info(r2.Data, r2.Par, cache)
    assert third[0] is not first[0] and third[0].command.startswith('ascan')
    assert third == series.scan_info(r2.Data, r2.Par)
