# 2026-12-31: pre-reduction stage 3, the line cuts, GIXOS and GISAXS divide once (#935)

Stage 3 of the pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)), after stage 2's
factors in one place (`docs/notes/2026-12-31-prereduce-stage-2.md`). The owner, 2026-12-27: "File the relaxed
version": bit for bit is relaxed for this refactor only, to 1e-12 relative, recorded once in OUTPUT_DECISIONS. The
owner, 2026-12-31: "Let's implement everything you've just said to me, in a methodical fashion."

## What changed
- **One division per frame, or per sum of frames, in the budget error model (the default).** Each frame has one
  normalisation number n = M / (A(n) × gain) (`normalise.counts_per_unit` of `prereduce.frame_factors`). A reduction
  divides the counts it uses by it once (`normalise.divide_counts`). Before, every pixel of every frame was
  normalised first (`normalise_frame`, the old GUI's `sumFiles` step by step).
  - **A cut of one frame** (`Experiment._cut_counts`): the cut of the raw counts, divided by n. The frame's monitor
    terms are taken on the raw counts and divided the same way: `cuts.frame_cut` is linear in the counts, their σ and
    the amplitudes.
    - With a background, the cut of factor × B at the frame's geometry is subtracted. Its variance and its monitor
      amplitudes (at −1) are added. That is what subtracting B from the frame first gives, by linearity.
  - **Frames summed** (the cut's Sum All, several GISAXS frames): Σ N / Σ n and √Σσ² / Σ n (`cuts.CountSum`), the
    owner's F91 written as it reads.
    - The background comes off the sum, with B's counting part at Σn² / (Σn)², as `sum_frames` weighted it.
    - The frames' monitor terms are on their raw counts at u_M / Σ n.
    - With reject, the pixels `stack.find` leaves out leave both sums (`CountSum.of`).
  - **GIOXS** keeps its mean of each group, an estimator of its own. Only the band's columns are read on, divided
    and averaged, since a profile sums nothing else. The crop is `band_sum`'s own slice, so the same pixels are
    summed. `gioxs.reduce` is unchanged.
  - **GIOXS's Raw view** (`gioxs_frame`) divides whole frames once.
  - **One GISAXS frame** is divided once.
- **Kept as they were, bit for bit:**
  - the legacy error model: its I²/M³ term is per pixel, not a rounding;
  - the legacy mean (`sum_mode='mean'`);
  - a background clipped by ignore negative: the clip is per pixel and per frame, so it needs each normalised frame;
  - GISAXS's raw counts;
  - the Background frames' image (`_background_image`, `TwoDDetector.sumFiles`, made once per call);
  - Reflectivity, GID, and the old GUI's `TwoDDetector` (bug fixes only, #795).
- `lss_core/chains.py`: the Pilatus chain's "Normalise the frame" step names `normalise.divide_counts`. Sum All and
  GISAXS's sum name `CountSum.result`. A traced cut goes through every step (`tests/test_chains.py`). `docs/chains.md`
  is brought up to date before a release (rule 11).

## Measured: speed (this session, one process, this machine)
- **The machine:** 4 cores. BLAS on 1 thread, the disk cache off.
- **Cold:** the frame, header and pixel-error caches cleared before the call. The OS page cache stays warm, so cold
  means decoding the TIFFs, not reading the disk.
- **Warm:** the median of 5 calls.
- Each case was run in one process after a priming pass, so imports and the flat-field tables are not timed.
- Old and new were run alternately, twice. Other sessions' tests ran meanwhile (load 2 to 15), so read about ±10 %.
- The harness is `bench_stage3.py` in this session's scratch folder: `Experiment` calls only, no test.

| Call | Cold, old (ms) | Cold, new (ms) | Warm, old (ms) | Warm, new (ms) | Warm speed-up |
|---|---|---|---|---|---|
| NX 6 cut summed ('Pix V' 90–100; 19 frames, 100K) | 217 / 212 | 188 / 181 | 60 / 60 | 37 / 37 | ×1.6 |
| NX 6 cut per frame | 209 / 235 | 171 / 176 | 55 / 56 | 32 / 36 | ×1.6 |
| NX 6 GIOXS | 186 / 205 | 173 / 181 | 52 / 58 | 30 / 33 | ×1.7 |
| NX 6 GISAXS frame (summed) | 193 / 226 | 170 / 183 | 55 / 58 | 33 / 36 | ×1.7 |
| NX 6 GISAXS map | 1009 / 991 | 964 / 978 | 862 / 867 | 884 / 813 | ×1.0 |
| NX 11 cut summed (41 frames) | 457 / 483 | 474 / 434 | 121 / 122 | 86 / 85 | ×1.4 |
| NX 11 cut per frame | 456 / 486 | 387 / 393 | 114 / 117 | 73 / 75 | ×1.6 |
| NX 11 GIOXS | 476 / 471 | 375 / 400 | 118 / 120 | 71 / 64 | ×1.8 |
| NX 11 GISAXS frame | 472 / 518 | 408 / 374 | 119 / 116 | 76 / 79 | ×1.5 |
| NX 11 GISAXS map | 1491 / 1476 | 1396 / 1428 | 1097 / 1081 | 1059 / 1046 | ×1.0 |
| 1M scan 3 cut summed (12 synthetic 1M frames) | 388 / 422 | 264 / 307 | 272 / 266 | 150 / 146 | ×1.8 |
| 1M scan 3 cut per frame | 365 / 322 | 181 / 242 | 215 / 214 | 85 / 82 | ×2.6 |
| 1M scan 3 GIOXS | 359 / 353 | 151 / 186 | 262 / 283 | 78 / 79 | ×3.5 |
| 1M scan 3 GISAXS frame | 374 / 423 | 196 / 302 | 259 / 261 | 119 / 116 | ×2.2 |
| 1M scan 1 GISAXS map (6 frames) | 9082 / 8922 | 8798 / 8753 | 8931 / 8737 | 8593 / 8758 | ×1.0 |

- **The 1M frames** are `tests/synthetic/pilatus1m.make_run`'s; NX has no 1M frames.
- **Per 1M frame, warm:**

  | Call | Old (ms) | New (ms) |
  |---|---|---|
  | A cut of one frame | 18 | 7 |
  | Frames summed | 22 | 12 |
  | GIOXS | 22 | 6.5 |
  | A GISAXS frame | 22 | 10 |

- **What is left (cProfile, warm 1M cuts):** reading the frame in `TwoDDetector.openFile`, about 7 ms. That is the
  copy, √N over every pixel, the tiers, and the bad-pixel pass's mean even at 0 iterations. Summing adds about 3.7 ms
  (`CountSum.add`). The normalisation is gone from the profile. "Pixel errors only where used" (#935's second part)
  would take the next share.
- **The GISAXS map** does not move: its regridding (Delaunay and griddata) is the time.
- **Memory** (peak RSS above the cached frames, 12 synthetic 1M frames, old → new):

  | Call | Old (MB) | New (MB) | Why |
  |---|---|---|---|
  | A cut of each frame | 187 | 9 | no normalised frame is kept |
  | GIOXS | 195 | 9 | the band's columns only |
  | A GISAXS frame | 203 | 20 | one running sum |
  | Frames summed | 202 | 108 | each frame's raw counts stay for its monitor terms, 8 MB a frame, where the old code kept 16 MB a frame |

## Measured: equivalence (this session)
- **The comparison:** the same 1924 calls run by the old code (this branch before the change, in a scratch copy) and
  the new code, on the same files. Every array was compared. 152 calls raised in both, with the same message, all
  on the 1M variant: its #A 3 at 31 keV has no known foil factor (137 calls, every normalisation that takes the
  absorbers out from the energy), and it has no Monp column (15). There, only the absorbers kept in and a typed factor
  were compared.
- **The data:**
  - **Public NX:** scans 6, 6–9, 11, 15 and 3; a copy whose Monc gain is set to 2 µA/V (a factor of 2.5, since NX
    records the reference gain); backgrounds from other scans.
  - **Synthetic:** the GIXOS set of `tests/test_gioxs_core.py`. A beamtime's reflectivity frames written as
    camserver would (exact flat field and pixel errors, #A 41 and 31) and its GID set. The 1M run with Monc varied
    from point to point and #A 3 on one scan.
- **The normalisations:** Monc, no gain, absorbers in, per photon, Monp, the counting time, none, 50 µm Al, the
  stored flat field, a bad-pixel pass and a typed factor.
- **The calls:** cuts summed and per frame in four directions and the diffuse axes, with and without a background,
  reject, GIOXS with and without a background and grouping, GIOXS's Raw frame, GISAXS frames (summed, one, with a
  background), the diffuse track, GISAXS maps and the GISAXS track.
- **Largest relative difference, without a background:**

  | Call | Values | Errors |
  |---|---|---|
  | Cuts | 1.9e-15 | 1.5e-15 |
  | Monitor amplitudes | 1.5e-15 | – |
  | GIOXS | 5.1e-16 | 6.3e-16 |
  | GIOXS's Raw frame | 1.8e-15 | 1.2e-15 |
  | GISAXS frames | 1.3e-15 | 1.7e-15 |
  | One GISAXS frame | 4.3e-16 | 4.4e-16 |
  | GISAXS maps | 5.8e-16 | 6.4e-16 |
  | Reject | 6.7e-16 | 6.9e-16 |

  Errors with a background: up to 2.7e-15.
- **With a background,** a value that cancels is compared against the terms subtracted (|sample| + |factor × B|),
  since its rounding is theirs:
  - at most 3.2e-15 for the cuts, 5.2e-16 for GIOXS and 5.1e-15 for GISAXS frames;
  - for the diffuse track's σ_frame² = σ² − shared², 9.2e-16 of σ².
  - Measured element by element instead, the relative difference reaches 40, but only where the subtraction cancels
    to near 0: 0 before, 1e-19 to 1e-13 after.
- **Bit for bit, as designed:** the legacy model's cuts, GIOXS and GISAXS frames; the legacy mean; the clipped
  background; the raw counts.

## Tests
- **Changed:** `tests/test_cut_script.py`. It compared the old window's exported cut files with its script's byte for
  byte, two code paths. A value of 2.20065 printed 2.2007 from one and 2.2006 from the other. It now holds:
  - the window's arrays and the script's at rtol 1e-12, citing #935;
  - the files the same line for line, but for a last digit one unit apart, as at a rounding boundary.
- **New:** `tests/test_prereduce_counts.py` holds each counts-form result to the per-pixel arithmetic, built by hand
  from the functions the legacy paths keep, at 1e-12:
  - cuts of each frame, frames summed (with a gain of 2.5 too), backgrounds, reject;
  - GIOXS and GISAXS frames;
  - `CountSum` against `sum_frames`;
  - the per-pixel paths bit for bit.
- **The test files run:** the brief's list (`test_api`, `test_cut*`, `test_gioxs*`, `test_gisaxs*`,
  `test_diffuse_track`, `test_prereduce*`, `test_chains`, `test_live*`), and 33 more files of the cut, GIOXS, GISAXS,
  burns, Dynamics, stack and error-budget paths. All pass.
- **No other test needed a change:** the window comparisons of GIOXS, the cut with a background and GISAXS were
  already at 1e-12. The goldens and the legacy export fixtures (0.18 ppm, `test_api`) pass.

## Read, not measured
- The old GUI's own paths (`mainwindow.py`, `TwoDDetector`) are untouched and do not call the changed methods.
- Reflectivity and GID do not go through them.

## For later
- **The summed cut's monitor terms keep each frame's raw counts** (8 MB per 1M frame). They could keep each frame's
  cut of its counts at the first frame's geometry instead, for constant memory.
- **Reading is now most of the time** (#935's "pixel errors only where used", and stage 5's region sums kept between
  calls).
