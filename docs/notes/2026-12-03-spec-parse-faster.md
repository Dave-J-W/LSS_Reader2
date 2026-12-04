# The SPEC reader 1.5–1.6× faster, every value the same bit for bit (#414, part 1)

- **Date, who:** 2026-12-03, perf session. The owner scheduled #414 for 5:35 pm. From the speed survey (#406).
- **Answer:**
  - **Rows:** a data row of plain numbers is read with one regular expression and `float()` (`row_numbers`), not
    two regular expressions per value (`spec_numbers`). Any other row goes the old way.
  - **Tables:** each scan's table is made once, and its columns are views of it, laid out as before (the same
    strides). Before, each column kept its own copy of the whole table.
  - **Read and measured, two traps:**
    - **Integer minus zero:** `spec_numbers` reads `-0` as the integer 0, so +0.0, where `float('-0')` is −0.0.
      The survey's prototype missed this. Such rows go the old way.
    - **Huge integers:** an integer too large for a float makes the whole table fail (`OverflowError`, every
      column None), where `float()` gives inf. Digit runs are capped at 300 in the pattern.
- **Measured** (this 4-CPU cloud container, best of 3), against `main` (`20205f7`):

  | File | `main` | Now |
  |---|---|---|
  | 500 scans | 0.239 s | 0.155 s |
  | 2,000 scans | 0.981 s | 0.628 s |
  | 5,000 scans | 2.560 s | 1.635 s |
  | NX school | 7 ms | 4 ms |

  - `Data` and `Par` were identical bit for bit, with dtypes, Python types and array strides. The files: NX, the
    12 SPEC files of the synthetic beamtime, the 500/2,000/5,000-scan files, and crafted files with minus
    zeros, huge integers, `nan`, `inf`, underscores and long digit runs.
- **How it is known:**
  - Run: the comparison script, `main`'s `spec_routines` against this one.
  - Tests: `tests/test_specread_rows.py`.
- **Left (#414 part 2):** one parse per window. The timeline, the burn path and each live remake still build
  their own `Experiment`, which parses the file again.
- **Numbers that changed:** none.
