"""Reading MCA files through the memory cache (2026-11-23).

The window read every selected scan's MCA file again on each change of the
scan selection, so adding one scan to a series re-parsed the whole series
(about 1 ms per spectrum, more over a network drive, which the disk cache
does not cover for MCA files). ``read_mca`` parses a file once per version:
it shares the image cache (``lss_core.images.CACHE``: one budget for the
data of both, keyed by path, size and modification time, so a file still
being written is read again). Callers get copies and may change them.

``count_spectra`` counts a file's spectra without parsing it (#828), for the
window's frames-and-spectra count of each scan.
"""
import codecs
import mmap
import os
import re
import sys

import numpy as np

from .images import CACHE


def _nbytes(v):
    """Memory held, roughly: arrays by their size, lists and dicts by their
    items (a Python number in a list costs about 36 bytes; the spectra are
    lists of 2048 ints)."""
    if isinstance(v, np.ndarray):
        return v.nbytes
    if isinstance(v, dict):
        return 64 + sum(_nbytes(x) for x in v.values())
    if isinstance(v, (list, tuple)):
        if v and not isinstance(v[0], (dict, list, tuple, np.ndarray)):
            return 56 + 36 * len(v)
        return 56 + sum(_nbytes(x) for x in v)
    return 36


def _copy(v):
    """A copy deep enough that a caller's changes never reach the cache:
    dicts and lists rebuilt, arrays copied; numbers and strings shared
    (immutable). Several times faster than copy.deepcopy here."""
    if isinstance(v, dict):
        return {k: _copy(x) for k, x in v.items()}
    if isinstance(v, np.ndarray):
        return v.copy()
    if isinstance(v, list):
        if v and not isinstance(v[0], (dict, list, tuple, np.ndarray)):
            return list(v)                       # numbers (a spectrum): a shallow copy is enough
        return [_copy(x) for x in v]
    if isinstance(v, tuple):
        return tuple(_copy(x) for x in v)
    return v


def read_mca(path, beamline='APS-15IDC', cache=True):
    """``(Data, Par)`` of ``mca_routines.mcaread`` for ``path``, as copies."""
    from mca_routines import mcaread

    def load(p):
        r = mcaread(p, beamline=beamline)
        return (r.Data, r.Par)
    if not cache:
        return load(path)
    data, par = CACHE.get_or_load(path, load, _nbytes)
    return _copy(data), _copy(par)


def file_key(path, beamline='APS-15IDC'):
    """What identifies a version of the MCA file ``path`` for the window's per-element cache (MainWindow.mcaElementsRead):
    (modification time ns, size, beamline), or None where the file cannot be read for it."""
    import os
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size, beamline)


def preread(progress, paths, beamline='APS-15IDC', elements=False):
    """Read the MCA files ``paths`` off the window's thread (#564: the first click on a scan read its files in the
    window's thread, tens of seconds over a network share), so that the window then builds its list from memory.
    Each file goes through ``read_mca``'s memory cache. ``elements``: the per-element data too
    (lss_core.mcaelements.read; None where a file is read as a sum only, and why), returned as
    {path: (file_key, (Data, Par, ElementSpectra or None), why or '')} for the window's own cache; else {}.
    ``progress``: a lss_core.progress.Progress (one step per file; Cancel stops between files). No Qt is touched."""
    import os
    out = {}
    if progress is not None:
        progress.start(len(paths), 'reading %d MCA file(s)' % len(paths))
    for path in paths:
        if progress is not None:
            progress.check()
        key = file_key(path, beamline) if elements else None
        try:
            data, par = read_mca(path, beamline=beamline)
        except Exception:          # noqa: BLE001 - the window reads it again and says what is wrong
            data = None
        if elements and data is not None:
            from . import mcaelements
            es, why = None, ''
            try:
                es = mcaelements.read(path)
            except Exception as e:     # noqa: BLE001 - a file the sum reads: the elements are left out, not the file
                why = str(e)
            out[path] = (key, (data, par, es), why)
        if progress is not None:
            progress.step(1, os.path.basename(path))
    return out


MMAP_FROM = 64 * 1024 * 1024
"""``count_spectra``: a file of this many bytes or more is searched through a read-only memory map, so that the memory
it takes stays with the operating system's page cache. A smaller one is read whole: one allocation, freed at once, and
no mapped view held on a file that SPEC may be rewriting (Windows refuses to shorten a file while a view of it is
mapped). Both give the same count."""

_HEAD = re.compile(rb'#S[^\n\r]*')       # a literal start: the regex engine's fast search, not a lookbehind (#828)
_BYTEWISE = {}


def bytewise(encoding):
    """Whether a file in ``encoding``, read in text mode with errors='replace', gives exactly the lines got by
    splitting its bytes at \\n and \\r and decoding each piece alone, with '#S' at a line's start exactly where the
    bytes '#S' start a piece. True for UTF-8: a byte under 0x80 is never part of a longer character and ends a broken
    one, so the decoder starts afresh after every newline. True for ASCII and latin-1, and for a table codec (a
    stateless 256-entry ``decoding_table``: cp1252, cp437, iso8859-15, ...) that decodes each byte alone to one
    character and decodes no other byte to \\n, \\r, '#' or 'S'. False for the rest (UTF-16, utf-8-sig, which drops a
    leading byte order mark, EBCDIC, the East Asian multi-byte codecs, mbcs, an unknown name): those are counted line
    by line."""
    try:
        info = codecs.lookup(encoding)
    except (LookupError, TypeError):
        return False
    name = info.name
    if name not in _BYTEWISE:
        if name in ('utf-8', 'ascii', 'iso8859-1'):
            ok = True
        else:
            module = sys.modules.get(getattr(info.incrementaldecoder, '__module__', None) or '')
            table = getattr(module, 'decoding_table', None)
            try:
                chars = [bytes([b]).decode(name, 'replace') for b in range(256)]
                ok = (isinstance(table, str) and len(table) == 256
                      and all(len(c) == 1 for c in chars)
                      and ''.join(chars) == bytes(range(256)).decode(name, 'replace')
                      and all(chars.count(c) == 1 and chars.index(c) == ord(c) for c in '\n\r#S'))
            except Exception:      # noqa: BLE001 - a codec that cannot even do this is counted line by line
                ok = False
        _BYTEWISE[name] = ok
    return _BYTEWISE[name]


def _head_lines(raw, encoding):
    """The '#S' lines of the binary file ``raw``, each decoded alone: every match of '#S' up to the end of its line
    that starts the file or follows \\n or \\r (text mode's newlines: \\n, \\r\\n and a lone \\r). A '#S' inside a line
    takes the rest of that line only, so it never hides one that starts the next line."""
    view = None
    if os.fstat(raw.fileno()).st_size >= MMAP_FROM:
        try:
            view = mmap.mmap(raw.fileno(), 0, access=mmap.ACCESS_READ)
        except (OSError, ValueError):      # cannot be mapped (emptied since, a device): read instead
            view = None
    try:
        data = raw.read() if view is None else view
        return [m.group().decode(encoding, 'replace') for m in _HEAD.finditer(data)
                if m.start() == 0 or data[m.start() - 1] in (10, 13)]
    finally:
        if view is not None:
            view.close()


def count_spectra(path, encoding=None):
    """Spectra in the MCA file ``path``: one '#S' block each (a multi-element file holds one block per element and
    point: its distinct 'Point:' words); 0 where the file cannot be read. The window's count (MainWindow.countSpectra)
    held to the bit (#828): the same rule on the same decoded '#S' lines, but the lines are found at the byte level
    instead of reading the whole file line by line in Python, which was nearly all of opening a SPEC file with
    fluorescence scans. ``encoding``: open()'s (None, as the window: the locale's). An encoding ``bytewise`` does not
    vouch for is read line by line, as before."""
    blocks, points = 0, set()
    try:
        with open(path, encoding=encoding, errors='replace') as f:
            if bytewise(f.encoding):
                heads = _head_lines(f.buffer, f.encoding)
            else:
                heads = (line for line in f if line.startswith('#S'))
            for line in heads:
                blocks += 1
                for w in line.split():
                    if w.startswith('Point:'):
                        points.add(w)
    except OSError:
        return 0
    return len(points) if points else blocks
