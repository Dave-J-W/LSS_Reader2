"""The SPEC reader's data rows read with one regular expression and float() (#414): every value bit for bit the one
the per-value path (spec_numbers) gives once the row is a float array; the rows that path reads otherwise (an
integer minus zero, an integer too large for a float, nan, inf, underscores) go that way. Each scan's table is made
once, its columns views of it, laid out as before."""
import os
import struct

import numpy as np
import pytest

import spec_routines
from lss_core.numbers import spec_numbers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

ROWS = ['1 2 3', '-0 1 2', '-00 5', '-0.0 1', '+0 -0', '1e5 4 .5 5.', '-0.5 6 -0', '-1e-5 1.5E+3 +.25',
        '9' * 300 + ' 1', '9' * 301 + ' 1', '9' * 400 + ' 1', '9' * 350 + '.5 2', '1.' + '5' * 350, '0.1 nan', 'inf 1', '1_0 2',
        '', '   ', '1\t2\t3', '0x10 1']


def _bits(values):
    return [struct.pack('<d', v) for v in np.asarray(values, float).ravel()]


@pytest.mark.parametrize('line', ROWS)
def test_a_row_reads_as_the_per_value_path_gives_it(line):
    try:
        old = spec_numbers(line.split())
    except ValueError:
        with pytest.raises(ValueError):
            spec_routines.row_numbers(line)
        return
    new = spec_routines.row_numbers(line)
    try:
        want = np.array([old], dtype='float')
    except OverflowError:                                 # an integer too large: the whole table is refused
        with pytest.raises(OverflowError):
            np.array([new], dtype='float')
        return
    assert len(new) == len(old) and _bits(np.array([new], dtype='float')) == _bits(want), line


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


def _file(tmp_path):
    rows = ROWS[:8] + ['9' * 300 + ' 1 2 3 4']
    body = '\n'.join(r + (' 7' * (5 - len(r.split()))) if r.strip() else r for r in rows)
    text = ('#F x\n#E 1\n\n#S 1  ascan oh -0.1 0.1 9 1\n#L oh Epoch Seconds Monc Pilatus\n' + body + '\n\n'
            '#S 2  ascan oh 0 1 2 1\n#L a b\n1 ' + '9' * 400 + '\n2 3\n\n'
            '#S 3  ascan oh 0 1 2 1\n#L a b\n1 2\n3 nan\n')
    path = tmp_path / 'rows.spec'
    path.write_text(text)
    return str(path)


@pytest.mark.parametrize('which', ['crafted', 'nx'])
def test_specread_gives_what_the_per_value_path_gives(tmp_path, monkeypatch, which):
    path = _file(tmp_path) if which == 'crafted' else NX
    new = spec_routines.specread(path)
    monkeypatch.setattr(spec_routines, 'row_numbers', lambda line: spec_numbers(line.split()))
    old = spec_routines.specread(path)
    _same(new.Data, old.Data, 'Data')
    _same(new.Par, old.Par, 'Par')


def test_a_scans_columns_are_views_of_one_table():
    """One table per scan (not one copy of it per column), each column laid out as before: a column of it."""
    r = spec_routines.specread(NX)
    checked = 0
    for n in r.Data['ScanNums']:
        cols = [r.Data[n][v] for v in r.Data[n]['ScanVar'] if isinstance(r.Data[n].get(v), np.ndarray)]
        if len(cols) < 2:
            continue
        table = cols[0].base
        assert table is not None and table.ndim == 2 and all(c.base is table for c in cols), n
        assert all(c.strides == (table.strides[0],) for c in cols), n
        checked += 1
    assert checked >= 10
