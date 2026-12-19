# Where opening a SPEC file freezes the window, and the first fix

- **Date, who:** 2026-12-19, the GUI lane (#828).
- **How it was measured (step 0):** `views/heartbeat.py`, off unless `LSS_GUI_HEARTBEAT` is set, with sections
  around the steps of `openSpecFile` (`Open: ...`), `readSpecFile` (`Read: ...`), `updateSeries` and `dataCounts`
  (`Series: ...`, one around each MCA file's count). The run opened one real SPEC file with fluorescence scans, the
  first time (no counts cached yet).
- **What it showed:** nearly all of the opening's freeze was spent in `dataCounts`, inside
  `MainWindow.countSpectra`. That counts each fluorescence scan's spectra by reading its whole MCA file line by line
  in Python, in text mode, only to count the `#S` lines (or the distinct `Point:` words on them, for a
  multi-element file). Later openings take the count from the cache, keyed by the file's size.
- **The fix (#828):** `lss_core.mcafiles.count_spectra`, which `countSpectra` now calls. It reads the file's bytes
  once and finds the `#S` lines with the literal regex `#S[^\n\r]*`, kept where it starts the file or follows `\n`
  or `\r` (text mode's three newlines). Only those lines are decoded, as `open(path, errors='replace')` decoded
  them, and the old rule is applied to them unchanged. A lookbehind for the line start was tried first; it was
  slower than the old code, because the regex engine's fast search needs a literal start. A file of 64 MiB or more
  (`MMAP_FROM`) is searched through a read-only memory map, and a smaller one is read whole. That way no mapped view
  is held on a file SPEC may still be rewriting, since Windows will not shorten a file while a view of it is mapped.
- **Held to the bit:** the count is the old one. `tests/test_mca_count_spectra.py` keeps the old function as the
  reference and compares the two on the edge cases of #828: a `#S` not at a line's start, the whitespace and number
  formats around `Point:`, a partial or cut last line, an empty file, undecodable bytes, `\r\n`, a lone `\r` and
  mixed newlines, and multi-element files. It also compares them on random files, on every MCA file the synthetic
  generators write and on the public NX school files, both read and memory-mapped. The byte search is only used
  where the locale's encoding makes it exact: UTF-8, ASCII, latin-1 and the single-byte table codecs such as
  cp1252 (`mcafiles.bytewise`). Any other encoding (UTF-16, utf-8-sig, the East Asian multi-byte codecs) is still
  read line by line, so its count is the old one too.
- **Speed:** on every MCA file of the scan of step 0, the new count was the same as the old one and several times
  faster. On a synthetic MCA file of 2,000 spectra (13 MB, warm in the disk cache), the old count took 0.041 s and
  the new one 0.008 s, read or mapped.
