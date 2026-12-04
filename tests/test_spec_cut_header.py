"""A scan whose header holds no #L line (LSS_Reader2 #450, check A, on every real SPEC file of the owner's PC).

Two ways it happens:
- SPEC aborted the scan at once and wrote only '#S' and '#D' (twice in one real file of 2019, then "Scan aborted
  after 0 points");
- a live file read while SPEC writes a scan's header (after '#S', before '#L'), or right after its '#S' line.

Before: ``specread`` raised KeyError 'ScanVar' (or IndexError at the file's end), so the whole file, finished
scans included, could not be read. Now such a scan reads as a scan with no columns and no rows, and the others are
read as they would be without it."""
import numpy as np
import pytest

from lss_core.experiment import Experiment
from spec_routines import specread


def _same(a, b):
    assert sorted(a.columns) == sorted(b.columns) and a.command == b.command
    for k in a.columns:
        assert np.array_equal(a.columns[k], b.columns[k], equal_nan=True)


def test_a_scan_with_only_its_s_and_d_lines(dataset):
    full = Experiment(dataset)
    text = open(dataset).read()
    i = text.index('#S 3 ')
    cut = ('#S 3  a2scan  mir_st -0.9 1.1  mir_sb -1.1 0.9  20 1\n#D Fri Oct 11 08:32:18 2019\n\n'
           '#C Fri Oct 11 08:32:33 2019.  Scan aborted after 0 points.\n\n')
    renum = text[i:].replace('#S 3 ', '#S 99 ', 1)       # the old scan 3 is still there, as scan 99
    open(dataset, 'w').write(text[:i] + cut + renum)
    exp = Experiment(dataset)
    assert exp.scans[3].columns == {} and specread(dataset).Data[3]['ScanVar'] == []
    assert exp.scans[3].parameters.get('AbortedAfter') == 0
    # #452: it is said, not only read silently: the flag, and the reason a reduction of it gives
    assert exp.scans[3].parameters.get('NoLLine') is True
    assert not any(s.parameters.get('NoLLine') for s in full.scans.values())
    assert 'no #L line' in exp._missing_columns(3, ['L'])
    for n in full.scans:
        if n != 3:
            _same(exp.scans[n], full.scans[n])
    _same(exp.scans[99], full.scans[3])


def test_a_live_file_caught_inside_the_last_scans_header(dataset):
    """The file cut at every line, and inside every line, from the last scan's '#S' to its '#L': every scan
    before it reads as in the whole file, and the last one reads with no columns (or, once its '#L' is whole,
    with its columns and the rows written so far)."""
    full = Experiment(dataset)
    last = max(full.scans)
    text = open(dataset).read()
    i = text.index('#S %d ' % last)
    j = text.index('\n', text.index('#L', i)) + 1
    cuts = sorted({k for k in range(i + 1, j + 1) if text[k - 1] == '\n'} | set(range(i + 2, j, 7)))
    for k in cuts:
        open(dataset, 'w').write(text[:k])
        exp = Experiment(dataset)
        for n in full.scans:
            if n != last:
                _same(exp.scans[n], full.scans[n])
        if k <= text.index('\n', i):                # its '#S' line not yet whole: not a scan yet
            assert last not in exp.scans, k
            continue
        got = exp.scans[last].columns
        assert got == {} or all(len(v) == 0 for v in got.values()), k


def test_refreshing_across_the_header_gives_the_whole_file(dataset):
    """A live update that read the file mid-header, then the finished file: the same as reading it whole."""
    full = Experiment(dataset)
    last = max(full.scans)
    text = open(dataset).read()
    i = text.index('#S %d ' % last)
    open(dataset, 'w').write(text[:text.index('\n', i) + 1])       # the '#S' line and nothing after it
    early = Experiment(dataset)
    assert early.scans[last].columns == {}
    open(dataset, 'w').write(text)
    later = early.refreshed()
    assert sorted(later.scans) == sorted(full.scans)
    for n in full.scans:
        _same(later.scans[n], full.scans[n])


@pytest.mark.gui
def test_the_window_opens_the_file_and_selects_the_empty_scan(window, dataset, qapp, recorder):
    import sweep
    text = open(dataset).read()
    open(dataset, 'w').write(text + '#S 99  a2scan  mir_st -0.9 1.1  mir_sb -1.1 0.9  20 1\n'
                                    '#D Fri Oct 11 08:32:18 2019\n\n'
                                    '#C Fri Oct 11 08:32:33 2019.  Scan aborted after 0 points.\n')
    window.openSpecFile(fname=dataset)
    qapp.processEvents()
    assert 99 in window.specData['ScanNums']
    assert any('99' in m and 'no #L line' in m for m in recorder.messages), recorder.messages     # #452
    row = window.specData['ScanNums'].index(99)
    sweep._select_scans(window, qapp, [row])
    qapp.processEvents()
    assert recorder.exceptions == []
