"""Lossless compression of detector frames: Deflate inside the TIFF, written to a copy of a folder (#581).

The owner's choice (2026-12-11, ``docs/notes/2026-12-11-frame-compression.md``):
- a TIFF frame is stored as a TIFF compressed with Deflate (TIFF compression 8, the zlib format), under the same
  file name;
- the frames go to a **copy** of the folder, and the originals are never changed. Every other file is copied as
  it is (SPEC files and MCA spectra stay uncompressed), so the copy is a whole experiment folder that the reader
  opens like the original;
- the user deletes the originals to get the space back.

A Pilatus 100K frame shrinks to about 3 % of its size and a 1M frame to about 8.5 %. Reading takes as long as
before (100K) or about 1.4 times as long (1M). The reader, Pillow, ImageJ, fabio and pyFAI all open these files:
``sample_data/pilatus1m_released`` has always been stored this way.

Why a writer of our own: Pillow writes compressed TIFFs through libtiff, which ends each text tag at its first NUL.
That dropped the NUL padding after the camserver header (tag 270) on 23 of 307 local frames. ``compress_tiff``
copies every tag's bytes from the original instead, so only the layout changes: the strips, ``RowsPerStrip`` and
``Compression``.

Every compressed frame is checked before it replaces anything (``verify``):
- every copied tag must be byte for byte the original's;
- Pillow must decode the same pixels with the same dtype and the same header text;
- the reader's own ``images.read_pilatus`` must give the same values, flat field included.

A frame that fails the check is copied as it is and listed. So are frames that are already compressed, and files
the writer does not handle (more than one image, tiles, several samples per pixel, BigTIFF).

``copy_tree(src, dst)`` does a whole folder and keeps a manifest (``tiffpack_manifest.csv``) in ``dst``, so a copy
that was stopped carries on where it left off. From the command line::

    python -m lss_core.tiffpack SOURCE_FOLDER DESTINATION_FOLDER [--workers N]
"""
import csv
import filecmp
import os
import shutil
import struct
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

MANIFEST = 'tiffpack_manifest.csv'
FIELDS = ('path', 'action', 'bytes_in', 'bytes_out', 'src_mtime_ns', 'note')
DEFLATED = 'deflated'                # a frame compressed and checked
COPIED = 'copied'                    # any other file, compared byte for byte
KEPT = 'copied frame'                # a frame copied as it is; the note says why
LEVEL = 6                            # zlib level: 9 saves under 1 % more and takes about twice as long
STRIP_BYTES = 256 * 1024             # uncompressed bytes per strip (a 100K frame: 2 strips, a 1M frame: 16)

_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 16: 8, 17: 8, 18: 8}
# the layout tags the writer replaces; every other tag is copied byte for byte
_LAYOUT = {273, 278, 279, 259}
# tags whose values point at other structures in the file: copying their bytes would point into nothing
_POINTERS = {288, 289, 324, 325, 322, 323, 330, 34665, 34853, 40965, 513, 514}


class NotHandled(Exception):
    """The file is a TIFF this writer does not compress (it is copied as it is)."""


@dataclass
class _Entry:
    tag: int
    type: int
    count: int
    value: bytes          # the value's bytes, in the file's byte order


@dataclass
class _Tiff:
    endian: str           # '<' or '>'
    entries: dict         # tag -> _Entry
    pixels: bytes         # the image's uncompressed bytes, rows in order
    rows: int


def _parse(data):
    """The first image of a classic TIFF in ``data``: its tags and its pixel bytes (uncompressed files only)."""
    if data[:4] == b'II*\x00':
        e = '<'
    elif data[:4] == b'MM\x00*':
        e = '>'
    elif data[:2] in (b'II', b'MM'):
        raise NotHandled('BigTIFF')
    else:
        raise NotHandled('not a TIFF')
    (ifd,) = struct.unpack(e + 'I', data[4:8])
    (n,) = struct.unpack(e + 'H', data[ifd:ifd + 2])
    entries = {}
    for i in range(n):
        tag, typ, count, raw = struct.unpack(e + 'HHI4s', data[ifd + 2 + 12 * i: ifd + 14 + 12 * i])
        if typ not in _SIZES:
            raise NotHandled('tag %d has unknown type %d' % (tag, typ))
        size = _SIZES[typ] * count
        if size <= 4:
            value = raw[:size]
        else:
            (off,) = struct.unpack(e + 'I', raw)
            value = data[off:off + size]
            if len(value) != size:
                raise NotHandled('tag %d runs past the end of the file' % tag)
        entries[tag] = _Entry(tag, typ, count, value)
    (nxt,) = struct.unpack(e + 'I', data[ifd + 2 + 12 * n: ifd + 6 + 12 * n])
    if nxt:
        raise NotHandled('more than one image')
    pointers = sorted(_POINTERS & set(entries))
    if pointers:
        raise NotHandled('tag %d points at another structure' % pointers[0])

    def ints(tag, default=None):
        if tag not in entries:
            if default is None:
                raise NotHandled('no tag %d' % tag)
            return default
        en = entries[tag]
        code = {1: 'B', 3: 'H', 4: 'I', 16: 'Q'}.get(en.type)
        if code is None:
            raise NotHandled('tag %d has type %d' % (tag, en.type))
        return list(struct.unpack(e + code * en.count, en.value))

    if ints(259, [1]) != [1]:
        raise NotHandled('already compressed')
    if ints(277, [1]) != [1]:
        raise NotHandled('more than one sample per pixel')
    if ints(266, [1]) != [1]:
        raise NotHandled('fill order 2')
    width, rows = ints(256)[0], ints(257)[0]
    bits = ints(258, [1])
    if len(bits) != 1 or bits[0] not in (8, 16, 32, 64):
        raise NotHandled('%s bits per sample' % bits)
    offsets, counts = ints(273), ints(279)
    if len(offsets) != len(counts):
        raise NotHandled('strip offsets and counts differ in number')
    need = width * rows * bits[0] // 8
    pixels = b''.join(data[o:o + c] for o, c in zip(offsets, counts))
    if len(pixels) < need:
        raise NotHandled('the strips hold %d of the image\'s %d bytes' % (len(pixels), need))
    return _Tiff(e, entries, pixels[:need], rows)


def _write(t, level=LEVEL):
    """A classic TIFF with ``t``'s tags (bytes unchanged) and its pixels in Deflate strips."""
    e = t.endian
    row_bytes = len(t.pixels) // t.rows
    per_strip = max(1, min(t.rows, STRIP_BYTES // max(1, row_bytes)))
    strips = [zlib.compress(t.pixels[r * row_bytes:(r + per_strip) * row_bytes], level)
              for r in range(0, t.rows, per_strip)]
    entries = {k: v for k, v in t.entries.items() if k not in _LAYOUT}
    entries[259] = _Entry(259, 3, 1, struct.pack(e + 'H', 8))
    entries[278] = _Entry(278, 4, 1, struct.pack(e + 'I', per_strip))
    entries[273] = _Entry(273, 4, len(strips), b'\0' * 4 * len(strips))       # filled in below
    entries[279] = _Entry(279, 4, len(strips), struct.pack(e + 'I' * len(strips), *map(len, strips)))
    tags = sorted(entries)
    pos = 8 + 2 + 12 * len(tags) + 4
    where = {}
    for k in tags:                       # values longer than 4 bytes follow the directory, each at an even offset
        if len(entries[k].value) > 4:
            pos += pos & 1
            where[k] = pos
            pos += len(entries[k].value)
    starts = []
    for s in strips:
        pos += pos & 1
        starts.append(pos)
        pos += len(s)
    entries[273].value = struct.pack(e + 'I' * len(strips), *starts)
    if pos >= 2 ** 32:
        raise NotHandled('over 4 GB')
    out = bytearray(pos)
    out[0:8] = (b'II*\x00' if e == '<' else b'MM\x00*') + struct.pack(e + 'I', 8)
    out[8:10] = struct.pack(e + 'H', len(tags))
    for i, k in enumerate(tags):
        en = entries[k]
        field_ = struct.pack(e + 'I', where[k]) if k in where else en.value.ljust(4, b'\0')
        out[10 + 12 * i: 22 + 12 * i] = struct.pack(e + 'HHI', en.tag, en.type, en.count) + field_
        if k in where:
            out[where[k]:where[k] + len(en.value)] = en.value
    for p, s in zip(starts, strips):
        out[p:p + len(s)] = s
    return bytes(out)


def compress_tiff(data, level=LEVEL):
    """The bytes of ``data`` (a whole uncompressed TIFF file) as a Deflate TIFF with the same tags. Raises
    NotHandled for a file it does not compress."""
    return _write(_parse(data), level)


def _layout_free(data):
    t = _parse_any(data)
    return t.endian, {k: (v.type, v.count, v.value) for k, v in t.entries.items() if k not in _LAYOUT}


def _parse_any(data):
    """Tags of a TIFF whether or not it is compressed (the pixels are not read)."""
    e = '<' if data[:2] == b'II' else '>'
    (ifd,) = struct.unpack(e + 'I', data[4:8])
    (n,) = struct.unpack(e + 'H', data[ifd:ifd + 2])
    entries = {}
    for i in range(n):
        tag, typ, count, raw = struct.unpack(e + 'HHI4s', data[ifd + 2 + 12 * i: ifd + 14 + 12 * i])
        size = _SIZES.get(typ, 1) * count
        if size <= 4:
            value = raw[:size]
        else:
            (off,) = struct.unpack(e + 'I', raw)
            value = data[off:off + size]
        entries[tag] = _Entry(tag, typ, count, value)
    return _Tiff(e, entries, b'', 0)


def verify(original, compressed):
    """'' when the TIFF file ``compressed`` holds exactly the frame of the file ``original``, else the first
    difference found (see the module docstring for what is compared)."""
    import numpy as np
    from PIL import Image
    from . import images

    with open(original, 'rb') as f:
        a = f.read()
    with open(compressed, 'rb') as f:
        b = f.read()
    ea, ta = _layout_free(a)
    eb, tb = _layout_free(b)
    if ea != eb:
        return 'byte order changed'
    if set(ta) != set(tb):
        return 'tags differ: %s' % sorted(set(ta) ^ set(tb))
    for k in ta:
        if ta[k] != tb[k]:
            return 'tag %d differs' % k
    try:
        with Image.open(original) as ia, Image.open(compressed) as ib:
            pa, pb = np.asarray(ia), np.asarray(ib)
            if ia.mode != ib.mode or pa.dtype != pb.dtype or pa.shape != pb.shape or not np.array_equal(pa, pb):
                # Pillow 13 misreads big-endian 32-bit and signed 16-bit frames once compressed (#581); Pilatus
                # frames are little-endian. Such frames are kept as they are.
                return 'pixels differ (Pillow)'
            if ia.tag_v2.get(270) != ib.tag_v2.get(270):
                return 'header text differs (Pillow)'
        ra = images.read_pilatus(original, cache=False)
        rb = images.read_pilatus(compressed, cache=False)
    except Exception as exc:                      # a frame the reader cannot read is not compressed either
        return 'unreadable (%s: %s)' % (type(exc).__name__, exc)
    if ra.dtype != rb.dtype or ra.shape != rb.shape or not np.array_equal(ra, rb, equal_nan=ra.dtype.kind == 'f'):
        return 'values differ (images.read_pilatus)'
    return ''


def is_tiff_name(path):
    return os.path.splitext(path)[1].lower() in ('.tif', '.tiff')


def _same_bytes(a, b):
    return os.path.getsize(a) == os.path.getsize(b) and filecmp.cmp(a, b, shallow=False)


def pack_file(src, dst, level=LEVEL):
    """Copy the file ``src`` to ``dst``, a TIFF frame compressed and checked. Returns (action, note). ``dst`` is
    written as ``dst + '.part'`` and renamed only once it has passed its check, so a stopped copy leaves no
    half-written file under the real name."""
    part = dst + '.part'
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    try:
        if is_tiff_name(src):
            with open(src, 'rb') as f:
                data = f.read()
            try:
                out = compress_tiff(data, level)
            except NotHandled as exc:
                note = str(exc)
            except (struct.error, IndexError, ValueError) as exc:
                note = 'unreadable TIFF (%s)' % exc
            else:
                with open(part, 'wb') as f:
                    f.write(out)
                why = verify(src, part)
                if not why:
                    shutil.copystat(src, part)
                    os.replace(part, dst)
                    return DEFLATED, ''
                note = 'check failed: ' + why
            shutil.copyfile(src, part)
            if not _same_bytes(src, part):
                raise OSError('the copy of %s differs from it' % src)
            shutil.copystat(src, part)
            os.replace(part, dst)
            return KEPT, note
        shutil.copyfile(src, part)
        if not _same_bytes(src, part):
            raise OSError('the copy of %s differs from it' % src)
        shutil.copystat(src, part)
        os.replace(part, dst)
        return COPIED, ''
    finally:
        if os.path.exists(part):
            os.remove(part)


@dataclass
class Summary:
    files: int = 0
    deflated: int = 0
    copied: int = 0
    kept: int = 0               # frames copied as they are
    skipped: int = 0            # already done by an earlier run (the manifest)
    bytes_in: int = 0
    bytes_out: int = 0
    seconds: float = 0.0
    stopped: bool = False
    kept_notes: list = field(default_factory=list)      # (relative path, why) of the frames copied as they are

    def text(self):
        ratio = self.bytes_out / self.bytes_in if self.bytes_in else 1.0
        lines = ['%d files: %d frames compressed, %d frames copied as they are, %d other files copied, %d done '
                 'before' % (self.files, self.deflated, self.kept, self.copied, self.skipped),
                 '%.3f GB became %.3f GB (%.1f %%) in %.0f s' % (self.bytes_in / 1e9, self.bytes_out / 1e9,
                                                                 100 * ratio, self.seconds)]
        if self.stopped:
            lines.append('stopped before the end: run it again to carry on')
        for rel, why in self.kept_notes[:20]:
            lines.append('  copied as it is: %s (%s)' % (rel, why))
        if len(self.kept_notes) > 20:
            lines.append('  ... and %d more (see %s)' % (len(self.kept_notes) - 20, MANIFEST))
        return '\n'.join(lines)


def check_folders(src, dst):
    """'' when ``dst`` may receive a copy of ``src``, else why not."""
    s, d = os.path.realpath(src), os.path.realpath(dst)
    if not os.path.isdir(s):
        return 'the source %s is not a folder' % src
    if os.path.normcase(s) == os.path.normcase(d):
        return 'the destination is the source'
    common = os.path.normcase(os.path.commonpath([s, d]))
    if common == os.path.normcase(s):
        return 'the destination is inside the source'
    if common == os.path.normcase(d):
        return 'the source is inside the destination'
    return ''


def _read_manifest(path):
    done = {}
    if os.path.exists(path):
        with open(path, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                done[row['path']] = row
    return done


def copy_tree(src, dst, workers=None, level=LEVEL, progress=None, stop=None):
    """Copy the folder ``src`` to ``dst`` with every TIFF frame compressed and checked (module docstring).

    ``progress(done, total, summary)`` is called after each file; ``stop`` (a ``threading.Event``) stops the copy
    after the files under way. A file already in ``dst``'s manifest, with the source's size and time unchanged and
    its copy present, is not done again. A file in ``dst`` that the manifest does not record is used only if it
    is a correct copy (compressed frames are checked again); otherwise ValueError, and nothing is overwritten.
    Returns a Summary.
    """
    why = check_folders(src, dst)
    if why:
        raise ValueError(why)
    t0 = time.perf_counter()
    stop = stop or threading.Event()
    os.makedirs(dst, exist_ok=True)
    mpath = os.path.join(dst, MANIFEST)
    done = _read_manifest(mpath)
    todo, summary = [], Summary()
    for root, dirs, files in os.walk(src):
        dirs.sort()
        for name in sorted(files):
            if name.endswith('.part') or (root == src and name == MANIFEST):
                continue
            s = os.path.join(root, name)
            rel = os.path.relpath(s, src).replace(os.sep, '/')
            d = os.path.join(dst, *rel.split('/'))
            st = os.stat(s)
            row = done.get(rel)
            summary.files += 1
            if (row and int(row['bytes_in']) == st.st_size and int(row['src_mtime_ns']) == st.st_mtime_ns
                    and os.path.exists(d) and os.path.getsize(d) == int(row['bytes_out'])):
                summary.skipped += 1
                summary.bytes_in += st.st_size
                summary.bytes_out += int(row['bytes_out'])
                continue
            if os.path.exists(d):
                ok = verify(s, d) == '' if is_tiff_name(s) and not _same_bytes(s, d) else _same_bytes(s, d)
                if not ok:
                    raise ValueError('%s already exists in the destination and is not a copy of the source; '
                                     'nothing was overwritten' % rel)
            todo.append((s, d, rel, st))

    new = not os.path.exists(mpath)
    with open(mpath, 'a', newline='', encoding='utf-8') as mf:
        w = csv.DictWriter(mf, FIELDS)
        if new:
            w.writeheader()

        def one(item):
            s, d, rel, st = item
            if stop.is_set():
                return item, None, ''
            action, note = pack_file(s, d, level)
            return item, action, note

        count = summary.skipped
        with ThreadPoolExecutor(max_workers=workers or min(8, os.cpu_count() or 1)) as pool:
            for (s, d, rel, st), action, note in pool.map(one, todo):
                if action is None:
                    summary.stopped = True
                    continue
                out = os.path.getsize(d)
                w.writerow({'path': rel, 'action': action, 'bytes_in': st.st_size, 'bytes_out': out,
                            'src_mtime_ns': st.st_mtime_ns, 'note': note})
                mf.flush()
                summary.bytes_in += st.st_size
                summary.bytes_out += out
                if action == DEFLATED:
                    summary.deflated += 1
                elif action == KEPT:
                    summary.kept += 1
                    summary.kept_notes.append((rel, note))
                else:
                    summary.copied += 1
                count += 1
                if progress is not None:
                    progress(count, summary.files, summary)
    summary.seconds = time.perf_counter() - t0
    return summary


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog='python -m lss_core.tiffpack', description=__doc__.split('\n')[0])
    ap.add_argument('source', help='the folder to copy (left unchanged)')
    ap.add_argument('destination', help='where the copy goes (created if missing)')
    ap.add_argument('--workers', type=int, default=None, help='files at once (default: up to 8)')
    args = ap.parse_args(argv)
    last = [0.0]

    def progress(done, total, s):
        now = time.perf_counter()
        if now - last[0] > 2 or done == total:
            last[0] = now
            print('%d / %d files, %.2f GB -> %.2f GB' % (done, total, s.bytes_in / 1e9, s.bytes_out / 1e9),
                  flush=True)
    try:
        s = copy_tree(args.source, args.destination, args.workers, progress=progress)
    except ValueError as exc:
        print('refused:', exc, file=sys.stderr)
        return 2
    print(s.text())
    return 0


if __name__ == '__main__':
    sys.exit(main())
