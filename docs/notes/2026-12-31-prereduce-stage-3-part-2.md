# 2026-12-31: pre-reduction stage 3, part 2 (#935): the bad-pixel pass on every path; pixel errors where used

Part 2 of stage 3 of the pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)), after
part 1's one division per frame (`docs/notes/2026-12-31-prereduce-stage-3.md`). Two items of #935: the bad-pixel pass
on every Pilatus path (the owner approved it on 2026-12-31, the walkthrough's section 6, item 5), and camserver's
pixel errors made only for the pixels a reduction uses.

## 1. The bad-pixel pass on every Pilatus path
- **Found (read, then tested):** GIXOS, GISAXS and the GID Raw view already take the pass from the PreReduction:
  `_gioxs_frames`, `gisaxs_frame`, `gid_view_image` and `gid_frames` read their frames with
  `openFile(bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)`.
  - The walkthrough's "they lack it" was true on 2026-12-27; stage 1 (#933) gave these paths the object.
  - The Pilatus tab passes the object where the old keywords cannot say it (#941).
- **The one path without it:** `Experiment.mean_frame`, the mean frame a burn in GID geometry and Dynamics find their
  signal rows in (`burn.signal_rows`). It read the frames as stored. It now applies the pass where the object asks,
  as `openFile` does. Its OUTPUT_DECISIONS row says so.
- **No number moves at the default** (0 iterations): each path's default call equals a pass of 0 given, bit for bit
  (tested).
- **With a pass on, measured on NX:** the rows found with 1 and 2 iterations are the same as before for scans 11, 14
  and 15.
- **Tests:** `tests/test_bad_pixel_paths.py` puts one hot pixel (1e6 counts) on a frame of the synthetic GIXOS set.
  - A pass of 1 replaces it by its neighbours' mean in: a GISAXS frame and its map; the GID Raw view (its own default,
    the absorbers in, and the badge's); GIOXS's Raw frame and profiles; the mean frame; and the cut, as the reference.
  - At the default every path keeps it.

## 2. Pixel errors only where used: stopped, why, and what was measured
**Measured (this session, NX's PILATUS3 frames, 100K):**
- Reading a frame (`TwoDDetector.openFile`) costs 10.7 ms cold and 1.6 ms warm.
- Camserver's arithmetic over the whole frame (`pilatus3.pixel_uncertainty`) is 7.7 ms of the cold cost. The
  machine was loaded; 4.4 ms on #935's earlier measure.
- Warm, the per-file error cache (`pilatus3.frame_errors`) serves it, and what is left is about 0.1 ms.
- The cost is all in the arithmetic itself: about 20 whole-frame numpy operations, nothing repeated.

**A prototype (in the session's scratch folder, not in the repository):**
- Camserver's errors for a region only, `pixel_uncertainty`'s arithmetic on the region's pixels and flat field,
  equal `TwoDDetector.errorData` there bit for bit: 81 NX frames × 3 regions. The arithmetic works pixel by pixel.
- Patched into `openFile` for measurement only, cold on NX scan 11 (41 frames), results bit for bit:

  | Call | Every pixel (ms) | The band only (ms) |
  |---|---|---|
  | GIOXS | 359 / 364 | 121 / 129 |
  | A cut of each frame | 391 / 370 | 126 / 138 |

**Why it stopped short of the code:**
- **`TwoDDetector.openFile` always makes the whole frame's errors.** The core reads every frame through it. Skipping
  them means one of:
  - changing `TwoDDetector`: bug fixes only, #795;
  - overriding its private `_camserverErrors` from the core;
  - copying `openFile`'s read into the core.
- **A second copy of the rule.** The rule that combines camserver's σ with √N lives in
  `TwoDDetector._camserverErrors`: masked, saturated and bad-pixel-replaced pixels keep √N, and there is #462's
  saturation-only fallback. A region version needs a second copy, pinned to the first by a test. That is the kind
  of copy this refactor removes.
- **Each reduction must name its region exactly.**
  - The GIOXS band is known. A cut's band needs a helper that mirrors `cuts.frame_cut`'s pixel ranges, the Q cuts'
    from the geometry.
  - A region that misses what a reduction reads gives √N there silently. The prototype's first GIOXS run, with a
    guessed band, showed it.
- **Reflectivity cannot gain without changing `TwoDDetector`.** That is #935's measured case, 0.43 s of 2.2 s cold
  on NX 6–9. Its `peakLocate` divides the whole error frame by the monitor, `badPix_corr` edits it in place, and
  `countScale` falls back to the whole frame.
- **GISAXS, the Raw views and frames summed use every pixel anyway.**
- **The gain is cold only:** the first reading of each file.

**The options, for the owner or the coordinator:**
- **(a) An opt-in in `TwoDDetector`.** A region set only by the core, with the rule in one `pilatus3` function that
  `_camserverErrors` and the core both call. The old GUI's behaviour is unchanged, but this is a change there beyond
  a bug fix. This is the clean form.
- **(b) The core alone,** with a test-pinned copy of the rule: the cut of each frame and GIOXS, cold ×3 on NX.
- **(c) Leave it:** warm reads already skip the arithmetic.
