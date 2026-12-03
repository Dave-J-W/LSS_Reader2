"""Reading detector images.

``read_pilatus`` returns a Pilatus TIFF frame as the reader has always
presented it — the file's image rotated by 270° (PIL ``ROTATE_270``), shape
(width, height) of the file, integer images as int64 and floating-point
images as float64 — bit for bit identical to the earlier
``TwoDDetector.openFile`` code (checked on every image of the sample sets
in ``tests/test_lss_core.py``), about ten times faster, and cached in
memory so that selecting a frame again does not read the file again.
Since 2026-12-03 (#390) a PILATUS3 frame whose camserver flat field is in
``lss_core/data/pilatus`` gets that flat field exactly (float64; see
``read_pilatus``); ``exact_flat_field=False`` gives the values as stored.

``SHAPE_100K`` is the (rows, columns) of a Pilatus 100K frame as presented
(the file's 487 × 195 pixels rotated: 487 rows, 195 columns). The window's
sizes follow the frames it has read; this is what it assumes before any.
``PIXEL_MM`` is the Pilatus pixel, 0.172 mm square (every Pilatus model):
the one place the number is written; the modules that use it import it.
"""
import time

import numpy as np
from PIL import Image

from . import diskcache
from .cache import MemoryCache, file_key

CACHE = MemoryCache()
SHAPE_100K = (487, 195)          # (rows, columns) as presented; see the module docstring
FAST_READ_S = 0.004              # prefetch: a read faster than this (a local disk) is not worth threads; see prefetch
PIXEL_MM = 0.172                 # Pilatus pixel (mm); see the module docstring
# PILATUS3 flat field applied exactly by read_pilatus (#390; the default since 2026-12-03). The window sets it
# from the preference 'pilatus_ff_legacy'; scripts may set it, or pass exact_flat_field= to read_pilatus.
FLAT_FIELD_EXACT = True


def _read(path):
    with Image.open(path) as im:
        raw = np.asarray(im)
        text = im.tag_v2.get(270) if hasattr(im, 'tag_v2') else None
    try:                                  # the camserver header, kept so read_pilatus need not open it again
        from . import pilatus3
        pilatus3.remember_header(file_key(path), text)
    except OSError:
        pass
    frame = np.ascontiguousarray(np.rot90(raw, 3),
                                 dtype=np.float64 if raw.dtype.kind == 'f' else np.int64)
    frame.setflags(write=False)          # shared through the cache
    return frame


def read_pilatus(path, cache=True, exact_flat_field=None):
    """The frame in ``path`` as a read-only array (see module docstring).

    ``exact_flat_field`` (None: ``FLAT_FIELD_EXACT``): for a PILATUS3 frame whose camserver flat field is in
    ``lss_core/data/pilatus``, apply that flat field exactly, FF * round(stored / q) (``pilatus3.
    exact_flat_field``, #390): camserver's own rounding leaves it unapplied below 34-171 counts per pixel. Such
    frames are float64; every other frame is as stored, bit for bit. False gives the stored values.

    Copy it before changing it in place.
    """
    if not cache:
        frame = _read(path)
    else:
        # memory first, then the local disk cache (for network drives), then the file
        frame = CACHE.get_or_load(path, lambda p: diskcache.load(file_key(p), _read),
                                  lambda a: a.nbytes)
    if FLAT_FIELD_EXACT if exact_flat_field is None else exact_flat_field:
        from . import pilatus3
        out = pilatus3.exact_flat_field(frame, pilatus3.read_header(path))
        if out is not frame:
            out.setflags(write=False)
            return out
    return frame


def prefetch(paths, workers=None, progress=None):
    """Read the frames of ``paths`` concurrently into the memory cache, so that the serial code that follows
    finds them there (#398: on a network drive every file costs a round trip, and one after another they add
    up). The values are what ``read_pilatus`` returns, byte for byte: the same function reads each file.

    Frames already cached are skipped (and count as just used). It never reads more than the cache holds: the
    first uncached frame is read to learn the size of a frame, then at most the budget's worth of frames, in
    ``paths`` order, so that what it read is not evicted by what it read after; the rest are left for the
    caller's own reads. A file that cannot be read is left out here (the caller's read raises its own error).
    ``progress`` (a ``lss_core.progress.Progress``, or None) gets one step per frame to read. Returns the
    number of frames read.

    Threads pay off only when a read waits (a network drive, the first frames over the wire): when the first
    read, or the second, takes less than ``FAST_READ_S`` (a local disk, where the time is decoding, which
    threads do not speed up: measured 1.5 to 2 times slower with threads on the NX frames) the rest is left to
    the caller's own serial reads."""
    from .progress import ensure
    p = ensure(progress)
    seen, todo = set(), []
    for path in paths:
        path = str(path)
        if path not in seen:
            seen.add(path)
            todo.append(path)
    if CACHE.budget <= 0 or len(todo) < 2:
        p.start(0)
        p.finish()
        return 0
    uncached = [q for q in todo if not CACHE.has(q)]
    p.start(len(uncached), 'Reading images')
    read = 0
    try:
        read = _prefetch_uncached(p, todo, uncached, workers)
    finally:
        p.finish()
    return read


def _prefetch_uncached(p, todo, uncached, workers):
    from .progress import parallel_map
    # The first frames are read here, timed. A read faster than FAST_READ_S is a local disk: the caller reads the
    # rest one by one. The first read of a process also pays one-time costs (PIL's plugins: 3.3-3.9 ms against
    # 0.5-1 ms after, measured on 100K frames), so a slow first read is checked against a second before the files
    # are taken for slow ones (#398: a lone first read sent a local disk to the threads, 13 % slower).
    read, used, first = 0, 0, None
    for path in uncached[:2]:
        used += 1
        t0 = time.perf_counter()
        try:
            frame = read_pilatus(path)
        except Exception:
            continue                     # the caller's own read reports it
        took = time.perf_counter() - t0
        read += 1
        first = frame if first is None else first
        p.step()
        if took < FAST_READ_S:           # a local disk: threads only add their own cost (measured, #398)
            return read
    if first is None:
        return read
    room = max(used, int(CACHE.budget // max(1, first.nbytes)) - (len(todo) - len(uncached)))
    rest = uncached[used:room]
    if len(rest) < len(uncached) - used:
        p.update(total=used + len(rest))

    def one(path):
        try:
            read_pilatus(path)
        except Exception:
            pass                         # the caller's own read reports it
        return None
    parallel_map(one, rest, workers=workers, progress=p.stage(len(rest), text='Reading images'))
    return read + len(rest)


def read_many(paths, workers=None, progress=None):
    """``[read_pilatus(path) for path in paths]``, the files read concurrently first (``prefetch``); the
    frames are read-only arrays, in ``paths`` order."""
    prefetch(paths, workers=workers, progress=progress)
    return [read_pilatus(path) for path in paths]
