# Lossless compression of detector frames: Deflate inside the TIFF, written to a copy (#581)

- **Date, who:** 2026-12-11, main man (asked by the owner: "can we add native capability for lossless
  compression on the data files? TIFF files and maybe the MCA spectra?")
- **Answer (the owner's choices from a menu, with the numbers below):**
  - TIFF frames: Deflate inside the `.tif`, under the same file name.
  - MCA spectra and SPEC files: left alone.
  - How: a script and a Tools menu action that write a compressed **copy** of a folder. The originals are
    never changed, and the user deletes them to get the space back.

  `lss_core/tiffpack.py` does it (`python -m lss_core.tiffpack SRC DST`, `docs/SCRIPTING.md`).
- **How it is known:** a run of a scratch script on frames and spectra sampled from the local private folders
  (307 frames, 381 MCA files; up to 4 frames and 6 spectra per folder), and `tests/test_tiffpack.py`.

  | kind | Deflate in the TIFF | gzip of the file | xz of the file | read time, before → Deflate |
  |---|---|---|---|---|
  | Pilatus 100K frame (~380 kB) | 2.7–2.9 % | 2.3–2.7 % | 1.8–1.9 % | 1.0 → 1.0–1.2 ms |
  | Pilatus 1M frame (~4.1 MB) | 8.5 % | 8.7 % | 5.8 % | 4.2 → 5.8 ms |
  | MCA spectrum (text, ~80 kB) | — | 22 % | 18 % (bz2 16 %) | gzip 0.6 ms to unzip |

  - A TIFF predictor (horizontal differencing) made the frames larger.
  - Pillow's libtiff on this PC has no zstd.
  - Gzip or xz of the whole file is a little smaller, but no other program then opens the frame.
  - The reader already opened Deflate TIFFs: the public `sample_data/pilatus1m_released` frames are stored that
    way.
- **Two things found on the way:**
  - Pillow's own Deflate writer (libtiff) ends a text tag at its first NUL. That dropped the NUL padding after
    the camserver header (tag 270) on 23 of 307 frames; the pixels were exact. `tiffpack` therefore writes the
    file itself and copies every tag byte for byte.
  - Pillow 13 misreads big-endian 32-bit and signed 16-bit frames once they are compressed. `tiffpack.verify`
    catches it, and such a frame is copied uncompressed. Every Pilatus frame seen here is little-endian.
- **Numbers that changed:** none. Compression is lossless, and every frame is checked against the reader's own
  `images.read_pilatus` before its copy is kept.
