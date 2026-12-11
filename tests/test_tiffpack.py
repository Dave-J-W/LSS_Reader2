"""lss_core.tiffpack: Deflate inside the TIFF, exact, written to a copy of a folder (#581)."""
import csv
import glob
import os
import shutil
import struct
import threading
import zlib

import numpy as np
import pytest
from PIL import Image

from lss_core import images, tiffpack

HEADER = (b'# Pixel_size 172e-6 m x 172e-6 m\r\n# Silicon sensor, thickness 0.000320 m\r\n'
          b'# Exposure_time 1.0000000 s\r\n\x00\x00\x00')          # camserver pads its header with NULs
NX = sorted(glob.glob(os.path.join('sample_data', 'NX_school', '2026sep', 'pilatus', '*.tif')))
RELEASED = sorted(glob.glob(os.path.join('sample_data', 'pilatus1m_released', '*.tif')))


def tiff_bytes(arr, endian='<', rows_per_strip=50, extra=()):
    """An uncompressed classic TIFF of the 2-d array ``arr`` (written by hand, so both byte orders and several
    strips can be tested), with the camserver-like header (tag 270, ASCII with its NUL padding) and ``extra``
    tags (tag, type, count, value bytes in ``endian``)."""
    e = endian
    rows, width = arr.shape
    kind = {'u': 1, 'i': 2, 'f': 3}[arr.dtype.kind]
    pix = arr.astype(arr.dtype.newbyteorder(e)).tobytes()
    rb = width * arr.dtype.itemsize
    strips = [pix[r * rb:(r + rows_per_strip) * rb] for r in range(0, rows, rows_per_strip)]
    n = len(strips)
    hdr = HEADER + b'\x00'
    entries = [(256, 4, 1, struct.pack(e + 'I', width)), (257, 4, 1, struct.pack(e + 'I', rows)),
               (258, 3, 1, struct.pack(e + 'H', 8 * arr.dtype.itemsize)), (259, 3, 1, struct.pack(e + 'H', 1)),
               (262, 3, 1, struct.pack(e + 'H', 1)), (270, 2, len(hdr), hdr),
               (273, 4, n, b''), (277, 3, 1, struct.pack(e + 'H', 1)),
               (278, 4, 1, struct.pack(e + 'I', rows_per_strip)),
               (279, 4, n, struct.pack(e + 'I' * n, *map(len, strips))),
               (339, 3, 1, struct.pack(e + 'H', kind))] + list(extra)
    entries.sort()
    pos = 8 + 2 + 12 * len(entries) + 4
    blobs, where = [], {}
    for tag, typ, count, val in entries:
        if tag == 273:
            val = b'\0' * 4 * n
        if len(val) > 4:
            pos += pos & 1
            where[tag] = pos
            pos += len(val)
    starts = []
    for s in strips:
        pos += pos & 1
        starts.append(pos)
        pos += len(s)
    out = bytearray(pos)
    out[0:8] = (b'II*\x00' if e == '<' else b'MM\x00*') + struct.pack(e + 'I', 8)
    out[8:10] = struct.pack(e + 'H', len(entries))
    for i, (tag, typ, count, val) in enumerate(entries):
        if tag == 273:
            val = struct.pack(e + 'I' * n, *starts)
        f = struct.pack(e + 'I', where[tag]) if tag in where else val.ljust(4, b'\0')
        out[10 + 12 * i:22 + 12 * i] = struct.pack(e + 'HHI', tag, typ, count) + f
        if tag in where:
            out[where[tag]:where[tag] + len(val)] = val
    for p, s in zip(starts, strips):
        out[p:p + len(s)] = s
    return bytes(out)


def frame(dtype, seed=0):
    rng = np.random.default_rng(seed)
    a = rng.poisson(0.05, size=(195, 487)).astype(dtype)      # mostly zeros, like a reflectivity frame
    a[90:100, 200:220] = rng.poisson(5000, size=(10, 20))
    if np.dtype(dtype).kind == 'i':
        a[0, :5] = [-1, -2, -1, -2, -1]                       # Pilatus marks dead and gap pixels negative
    return a


def write(path, data):
    with open(path, 'wb') as f:
        f.write(data)
    return str(path)


def inflate(data):
    """(byte order, tags, pixel bytes) of a Deflate TIFF, decoded without Pillow."""
    t = tiffpack._parse_any(data)
    e = t.endian
    offs = struct.unpack(e + 'I' * t.entries[273].count, t.entries[273].value)
    cnts = struct.unpack(e + 'I' * t.entries[279].count, t.entries[279].value)
    pix = b''.join(zlib.decompress(data[o:o + c]) for o, c in zip(offs, cnts))
    return e, {k: (v.type, v.count, v.value) for k, v in t.entries.items() if k not in tiffpack._LAYOUT}, pix


# Pillow 13 misreads some frames once compressed (big-endian 32-bit, signed 16-bit) and cannot open float64 at
# all: verify() says so and such frames are copied as they are. A later Pillow may read them, so either outcome
# passes for these; the frames Pilatus writes (little-endian int32, float32) must compress.
MUST_COMPRESS = {('<', 'int32'), ('<', 'float32'), ('<', 'uint16'), ('<', 'uint8'), ('>', 'uint16'), ('>', 'uint8')}


@pytest.mark.parametrize('endian', ['<', '>'])
@pytest.mark.parametrize('dtype', [np.int32, np.float32, np.uint16, np.int16, np.uint8, np.float64])
def test_a_frame_comes_back_exactly_with_every_tag_byte_for_byte(tmp_path, endian, dtype):
    extra = [(65000, 12, 1, struct.pack(endian + 'd', 1.25)), (65010, 2, 6, b'EPICS\x00')]
    a = frame(dtype)
    raw = tiff_bytes(a, endian, 50, extra)
    src = write(tmp_path / 'a.tif', raw)
    out = tiffpack.compress_tiff(raw)
    assert len(out) < 0.2 * len(raw)
    # the writer, checked without Pillow: same byte order, every tag's bytes, the pixel bytes
    e, tags, pix = inflate(out)
    assert e == endian and pix == a.astype(a.dtype.newbyteorder(endian)).tobytes()
    assert tags == inflate_tags_of(raw)
    assert tags[270][2].endswith(b'\x00\x00\x00\x00')         # the header's NUL padding is kept
    dst = write(tmp_path / 'b.tif', out)
    why = tiffpack.verify(src, dst)
    if why and (endian, np.dtype(dtype).name) not in MUST_COMPRESS:
        assert tiffpack.pack_file(src, str(tmp_path / 'c.tif')) == (tiffpack.KEPT, 'check failed: ' + why)
        assert open(tmp_path / 'c.tif', 'rb').read() == raw
        return
    assert why == ''
    with Image.open(dst) as im:
        assert im.tag_v2[259] == 8                            # Deflate
        assert np.array_equal(np.asarray(im), a)
    assert tiffpack.pack_file(src, str(tmp_path / 'c.tif')) == (tiffpack.DEFLATED, '')


def inflate_tags_of(raw):
    t = tiffpack._parse_any(raw)
    return {k: (v.type, v.count, v.value) for k, v in t.entries.items() if k not in tiffpack._LAYOUT}


def test_the_header_padding_that_pillow_drops_is_kept(tmp_path):
    """Why the writer is our own: Pillow's Deflate writer (libtiff) cuts tag 270 at its first NUL."""
    src = write(tmp_path / 'a.tif', tiff_bytes(frame(np.int32)))
    with Image.open(src) as im:
        assert im.tag_v2[270].endswith('\x00\x00\x00')
        im.save(tmp_path / 'pillow.tif', compression='tiff_deflate', tiffinfo={270: im.tag_v2[270]})
    with Image.open(tmp_path / 'pillow.tif') as im:
        assert not im.tag_v2[270].endswith('\x00')
    assert tiffpack.verify(src, str(tmp_path / 'pillow.tif')) != ''
    dst = write(tmp_path / 'ours.tif', tiffpack.compress_tiff(open(src, 'rb').read()))
    assert tiffpack.verify(src, dst) == ''


@pytest.mark.skipif(not NX, reason='NX school frames not present')
def test_public_frames_compress_exactly_and_the_reader_reads_them_the_same(tmp_path):
    for p in NX[::60]:
        dst = write(tmp_path / os.path.basename(p), tiffpack.compress_tiff(open(p, 'rb').read()))
        assert tiffpack.verify(p, dst) == ''
        assert np.array_equal(images.read_pilatus(p, cache=False), images.read_pilatus(dst, cache=False))
        assert os.path.getsize(dst) < 0.1 * os.path.getsize(p)


@pytest.mark.skipif(not RELEASED, reason='released 1M frames not present')
def test_an_already_compressed_frame_is_not_handled():
    with pytest.raises(tiffpack.NotHandled, match='already compressed'):
        tiffpack.compress_tiff(open(RELEASED[0], 'rb').read())


def test_files_the_writer_does_not_handle_say_why():
    two = bytearray(tiff_bytes(frame(np.uint16)))
    with pytest.raises(tiffpack.NotHandled, match='not a TIFF'):
        tiffpack.compress_tiff(b'hello world')
    # a second image: point the next-directory offset at the first one
    (n,) = struct.unpack('<H', two[8:10])
    two[10 + 12 * n:14 + 12 * n] = struct.pack('<I', 8)
    with pytest.raises(tiffpack.NotHandled, match='more than one image'):
        tiffpack.compress_tiff(bytes(two))
    rgb = tiff_bytes(frame(np.uint8), extra=[(330, 4, 1, struct.pack('<I', 8))])
    with pytest.raises(tiffpack.NotHandled, match='points at another structure'):
        tiffpack.compress_tiff(rgb)


def make_tree(root):
    os.makedirs(root / 'pilatus' / 'sub')
    write(root / 'run', b'#F run\n#S 1 ascan\n')                  # a SPEC file: copied as it is
    os.makedirs(root / 'vortex')
    write(root / 'vortex' / 'run_1_mca', b'#@MCA %16C\n@A 1 2 3\n')
    for i in range(3):
        write(root / 'pilatus' / ('run_SCAN-1_%04d.tif' % i), tiff_bytes(frame(np.int32, i)))
    write(root / 'pilatus' / 'sub' / 'x.TIF', tiff_bytes(frame(np.float32)))
    write(root / 'pilatus' / 'broken.tif', b'II*\x00' + b'\xff' * 20)  # unreadable: copied as it is
    if RELEASED:
        shutil.copy2(RELEASED[0], root / 'pilatus' / 'released.tif')


def manifest(dst):
    with open(dst / tiffpack.MANIFEST, newline='', encoding='utf-8') as f:
        return {r['path']: r for r in csv.DictReader(f)}


def test_copy_tree_compresses_frames_copies_the_rest_and_keeps_the_originals(tmp_path):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    make_tree(src)
    before = {p: open(p, 'rb').read() for p in glob.glob(str(src / '**' / '*'), recursive=True) if os.path.isfile(p)}
    seen = []
    s = tiffpack.copy_tree(str(src), str(dst), workers=2, progress=lambda d, t, _: seen.append((d, t)))
    assert {p: open(p, 'rb').read() for p in before} == before            # the source is untouched
    m = manifest(dst)
    assert m['pilatus/run_SCAN-1_0000.tif']['action'] == tiffpack.DEFLATED
    assert m['pilatus/sub/x.TIF']['action'] == tiffpack.DEFLATED
    assert m['run']['action'] == m['vortex/run_1_mca']['action'] == tiffpack.COPIED
    assert m['pilatus/broken.tif']['action'] == tiffpack.KEPT and 'unreadable' in m['pilatus/broken.tif']['note']
    if RELEASED:
        assert m['pilatus/released.tif']['note'] == 'already compressed'
    assert open(dst / 'run', 'rb').read() == before[str(src / 'run')]
    for i in range(3):
        name = 'run_SCAN-1_%04d.tif' % i
        assert tiffpack.verify(str(src / 'pilatus' / name), str(dst / 'pilatus' / name)) == ''
        assert os.path.getmtime(dst / 'pilatus' / name) == pytest.approx(os.path.getmtime(src / 'pilatus' / name))
    assert s.deflated == 4 and s.copied == 2 and s.kept == 1 + bool(RELEASED) and s.files == len(m)
    assert s.bytes_out < s.bytes_in and seen[-1] == (s.files, s.files)
    assert not glob.glob(str(dst / '**' / '*.part'), recursive=True)
    assert 'copied as it is: pilatus/broken.tif' in s.text()


def test_a_second_run_does_only_what_changed(tmp_path):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    make_tree(src)
    first = tiffpack.copy_tree(str(src), str(dst), workers=1)
    write(src / 'pilatus' / 'run_SCAN-1_0003.tif', tiff_bytes(frame(np.int32, 9)))   # a new frame
    again = tiffpack.copy_tree(str(src), str(dst), workers=1)
    assert again.skipped == first.files and again.deflated == 1
    assert again.bytes_in == first.bytes_in + os.path.getsize(src / 'pilatus' / 'run_SCAN-1_0003.tif')


def test_a_correct_copy_the_manifest_does_not_record_is_taken_and_a_wrong_one_refused(tmp_path):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    make_tree(src)
    tiffpack.copy_tree(str(src), str(dst), workers=1)
    os.remove(dst / tiffpack.MANIFEST)          # as if stopped between the rename and the manifest line
    s = tiffpack.copy_tree(str(src), str(dst), workers=1)
    assert s.skipped == 0 and s.deflated == 4
    os.remove(dst / tiffpack.MANIFEST)
    write(dst / 'run', b'something else')
    with pytest.raises(ValueError, match='not a copy of the source'):
        tiffpack.copy_tree(str(src), str(dst), workers=1)
    assert open(dst / 'run', 'rb').read() == b'something else'          # nothing overwritten


@pytest.mark.parametrize('rel', ['.', 'inside', '..'])
def test_nested_folders_are_refused(tmp_path, rel):
    src = tmp_path / 'src'
    make_tree(src)
    dst = os.path.normpath(str(src / rel))
    if rel == '..':
        assert tiffpack.check_folders(str(src), dst) == 'the source is inside the destination'
    with pytest.raises(ValueError):
        tiffpack.copy_tree(str(src), dst)


def test_a_frame_that_fails_its_check_is_copied_as_it_is(tmp_path, monkeypatch):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    make_tree(src)
    monkeypatch.setattr(tiffpack, 'verify', lambda a, b: 'pixels differ (Pillow)')
    s = tiffpack.copy_tree(str(src), str(dst), workers=1)
    assert s.deflated == 0
    name = 'pilatus/run_SCAN-1_0000.tif'
    assert manifest(dst)[name]['note'] == 'check failed: pixels differ (Pillow)'
    assert open(dst / name, 'rb').read() == open(src / name, 'rb').read()


def test_stop_leaves_no_half_files_and_the_next_run_finishes(tmp_path):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    make_tree(src)
    stop = threading.Event()
    stop.set()
    s = tiffpack.copy_tree(str(src), str(dst), workers=1, stop=stop)
    assert s.stopped and 'run it again' in s.text()
    s = tiffpack.copy_tree(str(src), str(dst), workers=1)
    assert not s.stopped and s.skipped == 0 and s.deflated == 4


def test_the_command_line(tmp_path, capsys):
    src = tmp_path / 'src'
    make_tree(src)
    assert tiffpack.main([str(src), str(tmp_path / 'dst')]) == 0
    assert 'frames compressed' in capsys.readouterr().out
    assert tiffpack.main([str(src), str(src / 'x')]) == 2
    assert 'inside the source' in capsys.readouterr().err


def _private_frames():
    import private_data
    found = []
    for sub in ('pilatus', 'pilatus1m'):
        files = sorted(glob.glob(private_data.bu('*', sub, '*.tif')))
        found += files[::max(1, len(files) // 20)]          # a spread of each set
    return found


@pytest.mark.private
def test_the_private_frames_compress_exactly(tmp_path):
    """Rule 16 in spirit: the private 100K and 1M frames, each compressed and checked (the local run on 14 030
    older frames, #581: every one exact, 4.1 % and 11.2 % of their size)."""
    frames = _private_frames()
    if not frames:
        pytest.skip('private frames not present')
    kept = []
    for i, p in enumerate(frames):
        action, note = tiffpack.pack_file(p, str(tmp_path / ('%d.tif' % i)))
        if action != tiffpack.DEFLATED and note != 'already compressed':
            kept.append((i, note))
    assert kept == []
