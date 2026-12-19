"""#828: an MCA file's spectra counted at the byte level (lss_core.mcafiles.count_spectra) give the count of the
window's line-by-line read they replace (MainWindow.countSpectra before #828), to the bit (AGENTS.md rule 1 (a)).

``_count_spectra_main`` is that old function, copied verbatim from main (94b0b1d2) as the reference. Every case is
counted both ways and compared: the edge cases named in #828 (a '#S' not at a line's start, whitespace and number
formats around 'Point:', a partial last line, an empty file, bytes the encoding cannot decode, the three newlines,
multi-element files, a file being written), seeded random files, every MCA file the synthetic generators write and
every text file of the public sample_data/NX_school (it holds no MCA file; its SPEC file has real '#S' lines).
Each is counted through a plain read and through a memory map (``MMAP_FROM``)."""
import mmap
import os
import random

import numpy as np
import pytest

import synth
from lss_core import mcafiles


def _count_spectra_main(path):
    """Spectra in an MCA file: one '#S' block each (a multi-element file
    holds one block per element and point: its distinct 'Point:' values)."""
    blocks,pointset=0,set()
    try:
        with open(path,errors='replace') as f:
            for line in f:
                if line.startswith('#S'):
                    blocks+=1
                    for w in line.split():
                        if w.startswith('Point:'):
                            pointset.add(w)
    except OSError:
        return 0
    return len(pointset) if pointset else blocks


def _count_spectra_main_in(path, encoding):
    """The reference above with open()'s encoding named (the only change), to compare under other locales."""
    blocks,pointset=0,set()
    try:
        with open(path,encoding=encoding,errors='replace') as f:
            for line in f:
                if line.startswith('#S'):
                    blocks+=1
                    for w in line.split():
                        if w.startswith('Point:'):
                            pointset.add(w)
    except OSError:
        return 0
    return len(pointset) if pointset else blocks


# name: (bytes, the count on any locale encoding, or None where it depends on the encoding's decoding)
CASES = {
    'lf': (b'#F x\n\n#S 1  getandsave_mca 1\n@A 1 2\n\n#S 2  getandsave_mca 1\n@A 3 4\n', 2),
    'not at line start': (b'x #S 1\n  #S 2\n\t#S 3\n\x0c#S 4\n\x0b#S 5\n\x1c#S 6\n#S 7\n@A #S\n', 1),
    'unicode separators are not newlines': (b'#S 1\n\xc2\x85#S 2\n\xe2\x80\xa8#S 3\n\x85#S 4\n', 1),
    'lower case and #s': (b'#s 1\n# S 2\n#S\n##S 3\n', 1),
    'point words': (b'#S 1 Point: 0\n#S 2 Point:0\n#S 3 Point:1\n#S 4 Point:1.0\n#S 5 Point:01\n'
                    b'#S 6\tPoint:1\x1cx\n#S 7 xPoint:9\n#S 8 Point:1e0 Point:2\n', 7),
    'point word only on some blocks': (b'#S 1 Point:3\n#S 2\n#S 3\n', 1),
    'point word glued to the next by odd whitespace': (b'#S 1 Point:1\x1fPoint:2\n#S 2 Point:1\x1dz\n', 2),
    'point word with a non-breaking space': (b'#S 1 Point:1\xa0\n#S 2 Point:1\n', None),
    'partial last line': (b'#S 1 Point:1\n#S 2 Point:2', 2),
    'cut inside the last #S line': (b'#S 1 Point:1\n#S 2 Poi', 1),
    'cut after the last #S': (b'#S 1 Point:1\n#S', 1),
    'cut inside the last #S': (b'#S 1\n#S 2\n#', 2),
    'only #S': (b'#S', 1),
    'empty': (b'', 0),
    'no #S at all': (b'@A 1 2 3\n#F x\n', 0),
    'crlf': (b'#S 1 Point:1\r\n@A 1\r\n#S 2 Point:2\r\n', 2),
    'lone cr': (b'#S 1 Point:1\r@A 1\r#S 2 Point:2\r#S 3 Point:2\r', 2),
    'mixed newlines': (b'#S 1\r\n#S 2\r#S 3\n\r#S 4\r\r\n#S 5\n\n#S 6', 6),
    'cr at the very end': (b'#S 1\r', 1),
    'crlf at the very end': (b'#S 1 Point:a\r\n', 1),
    'undecodable bytes': (b'#S 1 Point:\x81\n#S 2 Point:\x8d\n#S 3 Point:\x90\n#S 4 Point:\xe2\x82\n'
                          b'#S 5 Point:\xff\xfe\n\x81\n#S 6 Point:\xf0\x9f\x98\n', None),
    'undecodable byte before a newline': (b'@A \xe2\n#S 1\n@A \xe2\x82\r#S 2\n\xc3\r\n#S 3\n', 3),
    'utf-8 text': ('#S 1 Point:é\n#S 2 Point:é\n#S 3 Point:中\n'.encode('utf-8'), None),
    'utf-8 byte order mark': (b'\xef\xbb\xbf#S 1\n#S 2\n', None),
    'nul bytes': (b'\x00#S 1\n#S 2\x00Point:1\n#S\x003\n', 2),
}


def _elements_text(points=3, elements=7):
    """A multi-element file's layout: one block per element and point, each '#S' line naming its point."""
    out = []
    for p in range(points):
        for e in range(elements):
            out.append('#S %d  mca_save_point  Point:%d  Element:%d\n#@CALIB 0 0.01 0\n@A 1 2 3\n\n' % (p + 1, p, e))
    return ''.join(out).encode('ascii')


CASES['multi-element'] = (_elements_text(), 3)
CASES['multi-element, crlf'] = (_elements_text(4, 2).replace(b'\n', b'\r\n'), 4)


def _fuzz(seed, size):
    """Random bytes built from the pieces that matter here: '#S', 'Point:', the three newlines, whitespace of both
    kinds, digits and bytes the locale encodings cannot decode, so that newlines also fall on the text reader's
    8192-character chunk boundaries."""
    rng = random.Random(seed)
    pieces = [b'#S', b'#S ', b'Point:', b' Point:', b'\n', b'\r', b'\r\n', b' ', b'\t', b'\x1c', b'\x85', b'\xa0',
              b'1', b'2', b'0.5', b'#', b'S', b'@A 1 2 3', b'\x81', b'\xe2', b'\x80', b'\xc3\xa9', b'\x00', b'P']
    weights = [6, 6, 5, 5, 8, 4, 4, 4, 1, 1, 1, 1, 3, 3, 2, 2, 2, 4, 1, 1, 1, 1, 1, 1]
    out, n = [], 0
    while n < size:
        p = rng.choices(pieces, weights)[0]
        out.append(p)
        n += len(p)
    return b''.join(out)


@pytest.fixture(params=['read', 'mmap'])
def mode(request, monkeypatch):
    """Count through a plain read (the default threshold) or through a memory map (threshold 0: every file)."""
    if request.param == 'mmap':
        monkeypatch.setattr(mcafiles, 'MMAP_FROM', 0)
    return request.param


def _write(tmp_path, data, name='f_mca'):
    p = tmp_path / name
    p.write_bytes(data)
    return str(p)


@pytest.mark.parametrize('name', sorted(CASES))
def test_edge_cases_count_as_main(name, mode, tmp_path):
    data, expected = CASES[name]
    p = _write(tmp_path, data)
    old = _count_spectra_main(p)
    assert mcafiles.count_spectra(p) == old
    if expected is not None:
        assert old == expected


@pytest.mark.parametrize('encoding', ['utf-8', 'cp1252', 'latin-1', 'cp437', 'koi8-r', 'cp932', 'gbk', 'utf-16-le',
                                      'utf-8-sig', 'cp037'])
def test_edge_cases_count_as_main_under_other_encodings(encoding, mode, tmp_path):
    """The locale's encoding decides how the old count decoded odd bytes; under each, the new count is the old one
    (the encodings ``bytewise`` refuses take the old line-by-line path)."""
    for k, name in enumerate(sorted(CASES)):
        p = _write(tmp_path, CASES[name][0], 'f%d_mca' % k)
        assert mcafiles.count_spectra(p, encoding) == _count_spectra_main_in(p, encoding), name


def test_which_encodings_are_counted_at_the_byte_level():
    for enc in ('utf-8', 'UTF8', 'cp1252', 'latin-1', 'iso8859-15', 'cp437', 'koi8-r', 'ascii'):
        assert mcafiles.bytewise(enc), enc
    for enc in ('utf-8-sig', 'utf-16', 'utf-16-le', 'utf-32', 'cp932', 'shift_jis', 'gbk', 'big5', 'euc-jp',
                'cp037', 'utf-7', 'mbcs', 'no-such-codec', None):
        assert not mcafiles.bytewise(enc), enc


def test_the_line_by_line_path_is_taken_where_the_bytes_cannot_be_trusted(monkeypatch, tmp_path):
    """An encoding ``bytewise`` refuses never reaches the byte search."""
    def boom(*a, **k):
        raise AssertionError('byte search used')
    monkeypatch.setattr(mcafiles, '_head_lines', boom)
    p = _write(tmp_path, CASES['mixed newlines'][0])
    assert mcafiles.count_spectra(p, 'utf-16-le') == _count_spectra_main_in(p, 'utf-16-le')


@pytest.mark.parametrize('seed', range(12))
def test_random_files_count_as_main(seed, mode, tmp_path):
    size = [50, 900, 8191, 8193, 20000, 70000][seed % 6]
    p = _write(tmp_path, _fuzz(seed, size))
    old = _count_spectra_main(p)
    assert mcafiles.count_spectra(p) == old
    for enc in ('utf-8', 'latin-1', 'cp1252'):
        assert mcafiles.count_spectra(p, enc) == _count_spectra_main_in(p, enc), enc


def test_a_file_being_written(mode, tmp_path):
    """A file cut at every byte of its last two blocks (as a reader may find one SPEC is still writing): the same
    count at every cut, with and without a newline at the end."""
    p = synth.write_mca(str(tmp_path / 'whole_mca'), [np.arange(40) + 1] * 4)
    with open(p, 'rb') as f:
        whole = f.read()
    start = whole.rfind(b'#S', 0, whole.rfind(b'#S')) - 2
    for cut in list(range(max(start, 0), len(whole) + 1)) + list(range(0, start, 97)):
        q = _write(tmp_path, whole[:cut], 'cut_mca')
        assert mcafiles.count_spectra(q) == _count_spectra_main(q), cut


def test_unreadable_paths_count_zero(tmp_path):
    for p in (str(tmp_path / 'missing_mca'), str(tmp_path)):
        assert mcafiles.count_spectra(p) == _count_spectra_main(p) == 0


def test_the_memory_map_is_used_from_the_threshold_and_an_empty_file_is_read(monkeypatch, tmp_path):
    """From ``MMAP_FROM`` bytes the file is mapped (and the view closed); below it, and for an empty file, which
    cannot be mapped on Windows, it is read."""
    made = []
    real = mmap.mmap

    def spy(*a, **k):
        view = real(*a, **k)
        made.append(view)
        return view
    monkeypatch.setattr(mcafiles.mmap, 'mmap', spy)
    data = CASES['point words'][0]
    p = _write(tmp_path, data)
    monkeypatch.setattr(mcafiles, 'MMAP_FROM', len(data) + 1)
    assert mcafiles.count_spectra(p) == 7 and made == []
    monkeypatch.setattr(mcafiles, 'MMAP_FROM', len(data))
    assert mcafiles.count_spectra(p) == 7 and len(made) == 1 and made[0].closed
    monkeypatch.setattr(mcafiles, 'MMAP_FROM', 0)
    e = _write(tmp_path, b'', 'empty_mca')
    assert mcafiles.count_spectra(e) == 0


def _generated(root):
    """Write every synthetic data set that holds MCA files into ``root`` (one folder each)."""
    from synthetic import dynamics, elements_scan, interleaved, mca, mca_burn, mca_elements, xfntr
    synth.make_dataset(os.path.join(root, 'dataset'))
    synth.make_xfntr_dataset(os.path.join(root, 'xfntr'))
    synth.make_xfntr_dataset(os.path.join(root, 'xfntr_lead'), absorber=None, lead_absorber=2)
    dynamics.make_run(os.path.join(root, 'dynamics'))
    for preset in sorted(interleaved.PRESETS):
        interleaved.make_run(os.path.join(root, 'interleaved_' + preset), preset=preset)
    mca_burn.write(os.path.join(root, 'mca_burn'), nscans=2)
    elements_scan.write(os.path.join(root, 'elements_scan'))
    spectra = [mca.spectrum({'Cu': 2000.0 * (k + 1)}, elastic=2.0e4, background=0.5) for k in range(3)]
    counts = [np.round(s.expected) for s in spectra]
    mca.write_dataset(os.path.join(root, 'mca'), spectra, counts)
    del xfntr                       # written through mca.write_dataset (xfntr.write_dataset) and make_xfntr_dataset
    os.makedirs(os.path.join(root, 'elements', 'vortex'))
    for k, kw in enumerate([dict(), dict(scans=(1, 2)), dict(missing=(2,), dead=(3,)), dict(dct=False),
                            dict(channel_lines=False), dict(npts=5, nchan=4)]):
        mca_elements.write_mca_elements(os.path.join(root, 'elements', 'vortex', 'syn_%d_mca' % (k + 1)), **kw)


def test_every_generated_mca_file_counts_as_main(mode, tmp_path):
    _generated(str(tmp_path))
    seen = 0
    for folder, _dirs, files in os.walk(str(tmp_path)):
        for name in files:
            if name.endswith('_mca'):
                p = os.path.join(folder, name)
                assert mcafiles.count_spectra(p) == _count_spectra_main(p), p
                seen += 1
    assert seen >= 40


NX_SCHOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school')


@pytest.mark.skipif(not os.path.isdir(NX_SCHOOL), reason='the public sample data are not in this checkout')
def test_the_public_sample_files_count_as_main(mode):
    """sample_data/NX_school holds no MCA file; its SPEC file, do-files and tables are real text with real '#S'
    lines, counted both ways."""
    seen = 0
    for folder, _dirs, files in os.walk(NX_SCHOOL):
        for name in files:
            if name.lower().endswith('.tif'):
                continue
            p = os.path.join(folder, name)
            assert mcafiles.count_spectra(p) == _count_spectra_main(p), name
            seen += 1
    assert seen >= 1
