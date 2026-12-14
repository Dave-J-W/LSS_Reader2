"""Reading MCA files through the memory cache (2026-11-23).

The window read every selected scan's MCA file again on each change of the
scan selection, so adding one scan to a series re-parsed the whole series
(about 1 ms per spectrum, more over a network drive, which the disk cache
does not cover for MCA files). ``read_mca`` parses a file once per version:
it shares the image cache (``lss_core.images.CACHE``: one budget for the
data of both, keyed by path, size and modification time, so a file still
being written is read again). Callers get copies and may change them.
"""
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
