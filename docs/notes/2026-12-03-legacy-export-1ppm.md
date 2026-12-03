# The legacy export fixtures are checked to 0.18 ppm, not byte for byte (rule 3)

**Date:** 2026-12-03. **Who:** the owner, with main man. **How known:** the owner's decision (below), and the
tests run here (`tests/test_ref_export_golden.py`, `tests/test_api.py` with the slow cases,
`tests/test_legacy_golden.py`: 30 passed, one skipped for private data, on the owner's PC).

## The decision

The owner, asked about rule 3 ("the legacy export fixtures never change", from the xmodfit hand-off
`docs/handoff/19-lss-reader-covariance-contract.md` §2.5 and acceptance test 1, "legacy byte identity"):

- "I want to keep legacy mode reduction for now but... Numeric check is a good moderating improvement to the
  rule."
- "Let's use 1 ppm as a global threshold, with special increased allowances on a case by case basis.
  Anything below 1 ppm is acceptable, anything below 1 ppb is great."
- On a policy for single precision: "1 ppm check is enough for now, noting that better is preferred."

- Then, the same day: "Or can we tweak that to basically allow float32 results, provided there is no
  accumulated float32 error? So 0.18ppm becomes the threshold?" Yes: one rounding to float32 is off by at most
  2⁻²⁴ = 0.0596 ppm, so 0.18 ppm takes about three (0.179 ppm). The limit is 0.18 ppm.

This amends the hand-off's §2.5 and acceptance test 1. The hand-off itself stays unedited (it is a
specification), so this note is where the amendment is written.

## What the check is (`tests/legacy_golden.py`)

- **Before printing.** The files print five significant digits (`%.4e`, a step of 10 to 100 ppm), too coarse
  for 0.18 ppm. The test records the array each file is written from (`np.savetxt`) and compares it, element by
  element, with `tests/reference/legacy_export/full/<fixture>.txt`: the same reduction at full precision
  (`%.17g`). Relative difference ≤ 0.18 ppm passes; above 1 ppb it passes with a `LegacyDifference` warning
  (better is preferred); ≤ 1 ppb is silent.
- **The `full/` files** were written on 2026-12-03 only where the printed file still equalled its fixture byte
  for byte (`LSS_UPDATE_GOLDEN=full` refuses otherwise), and every run checks that each still prints to its
  fixture's lines exactly. So the reference is still the fixture written by the unmodified code.
- **The printed file** must equal its fixture, or differ only by one unit in the last digit of a field (a
  rounding flip caused by a change already within the limit).
- **Allowances:** `tests/reference/legacy_export/allowances.json`, keyed `<case>_<kind>`, each with its limit,
  reason, `OUTPUT_DECISIONS` row and date. Empty today.
- **Today:** every case, window and script, synthetic and the NX school, is within 1 ppb of its fixture.

## Single precision (float32), for whoever considers it

float32 resolves 1.19e-7 (119 ppb), so it can meet the limit but never 1 ppb. Measured here on a synthetic Pilatus
frame (about 5 × 10⁵ counts per pixel, one signal box): the ROI sum in float32 with NumPy's own `sum` is
0.01 ppm from float64, added pixel by pixel 0.35 ppm; 30 frames each divided by its monitor and averaged,
0.01 ppm. So under 0.18 ppm the pairwise sum passes and the one-by-one sum (accumulated error) fails, as
intended. A subtraction also counts as accumulation: the net signal is the box minus its background, so a
float32 rounding of the sums is magnified by sum/net (×10 where the background is nine tenths of the box,
0.6 ppm), and the background subtraction must stay in float64. Read only, not measured: least-squares solves (the joint patch, the edge fit, the covariance) lose
digits in proportion to the fit's condition number, and dividing by the Fresnel curve near Qc amplifies an
error in Qz, so float32 there would likely exceed the limit. The core uses no float32 today.

Still compared byte for byte: the xfntr `_flu.txt` fixture in the same folder (`tests/test_xfntr.py`), and
the packaged build's self-test (`LSS_Reader.py --self-test` against `nx_scans_6-9`, `tests/test_packaging.py`).
