# A scan with both a Pilatus and a Vortex, in the Sources layer (F53, #147); and how fast a 1M frame is (F19)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #147, at the owner's request.
- **F53, what the real files show** (read on the owner's PC; header line order and file names only):
  - two usable scans hold both detectors: horizontal sample-position scans, with a frame per point and a
    per-point MCA file;
  - in both, `#B0` and `#B1` (the frames) come before `#V` (the spectra);
  - so the parser's "the later line wins" made them Vortex scans, and `Experiment.frames` refused them as
    "not a Pilatus scan".
- **F53, what changed:**
  - `spec_routines` records every detector the header names, in header order, as `Par[n]['Detectors']`;
  - `Scan.detectors` gives them, `('Pilatus', 'Vortex')` for such a scan;
  - `Experiment.frames` takes any scan whose detectors include the Pilatus;
  - `Experiment.spectra` already read any scan's MCA file.

  `Scan.detector` and `Par[n]['Detector']` are unchanged (the last one), so the window does what it did. The
  window's two tabs (F53's GUI part) are GUI manager's.
- **F53, how it is known:** test `tests/test_pilatus_and_vortex.py`, on a synthetic file with the real line
  order (`synthetic.interleaved.scan_text` writes `#B0`, `#B1`, then `#V`).
- **F19, measured on the three public 1M frames** (`sample_data/pilatus1m_released/`; owner's PC):
  - reading a frame (`images._read`) costs 9 ms, against 6 ms for a plain PIL read, after the first;
  - a 1M reflectivity point costs 22 ms once the frame is cached (`Experiment.reflectivity` on the synthetic
    1M run, `synthetic.pilatus1m`), and 30 ms from the disk.
  - **Where the time goes:** 70 % is `TwoDDetector.peakLocate`, which divides the whole 1043 × 981 frame by
    the monitor and takes its error before cutting out a ±15 px window. Doing that on the window would make
    a point a few ms. It is not done here: the arrays it leaves behind are used by `sumROI`.
  - `TwoDDetector.openFile` takes the square root of the frame, gap pixels (−1, −2) included, which gives NaN
    errors at the gaps and a RuntimeWarning. The gaps are masked later; the warning is noise.
- **Numbers that changed:** none.
