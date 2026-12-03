# The legacy export fixtures are checked to 1 ppm, not byte for byte (rule 3)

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

This amends the hand-off's §2.5 and acceptance test 1. The hand-off itself stays unedited (it is a
specification), so this note is where the amendment is written.

## What the check is (`tests/legacy_golden.py`)

- **Before printing.** The files print five significant digits (`%.4e`, a step of 10 to 100 ppm), too coarse
  for 1 ppm. The test records the array each file is written from (`np.savetxt`) and compares it, element by
  element, with `tests/reference/legacy_export/full/<fixture>.txt`: the same reduction at full precision
  (`%.17g`). Relative difference ≤ 1 ppm passes; above 1 ppb it passes with a `LegacyDifference` warning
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

float32 resolves 1.19e-7 (119 ppb), so it can meet 1 ppm but never 1 ppb. Measured here on a synthetic Pilatus
frame (about 5 × 10⁵ counts per pixel, one signal box): the ROI sum in float32 with NumPy's own `sum` is
0.01 ppm from float64, added pixel by pixel 0.35 ppm; 30 frames each divided by its monitor and averaged,
0.01 ppm. Read only, not measured: least-squares solves (the joint patch, the edge fit, the covariance) lose
digits in proportion to the fit's condition number, and dividing by the Fresnel curve near Qc amplifies an
error in Qz, so float32 there would likely exceed 1 ppm. The core uses no float32 today.

Still compared byte for byte: the xfntr `_flu.txt` fixture in the same folder (`tests/test_xfntr.py`), and
the packaged build's self-test (`LSS_Reader.py --self-test` against `nx_scans_6-9`, `tests/test_packaging.py`).
