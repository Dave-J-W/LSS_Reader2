# The calibrated S4-detector distance's stated error is honest; ten sets made it look 1.5× too small

- **Date, who:** 2026-12-07, gidder (#490, opened from the #483 study's review).
- **Finding:** the #483 study read a distance pull SD of 1.49 with the header 5 mm short under NX 11's beam,
  on 10 synthetic sets. On 30 sets it reads 1.01. Those 30 include the first 10, which reproduce to the last
  digit. The first 10 read 1.49 and the next 20 read 0.69. An SD from 10 sets has a standard error of about 0.24.
  - **Under NX 11's beam,** the pull SD is 0.94–1.01 for the three headers, with 63–77 % of sets within 1σ.
  - **Under uniform light,** it is 0.67–1.14. The header-266 cell errs large.
  - **Nothing missing from the error:**
    - The generator's own light, which needs no estimate, scatters more than the light the reader fits.
    - Refitting the light until the distance stops moving reads the same.
    - Placing the peak window at the truth's rod reads the same.
- **What it changes:** no code. The study now runs 30 sets per condition. A new slow test guards the coverage
  on 12 sets. A peak's σ in the patch still leaves out the distance's error (`error_budget.GID_NOT_IN_SIGMA`):
  #498.
- **How it is known:**
  - run `python tests/tools/gid_defaults_483.py` (`conditions.csv`, `distance_pull_sd`);
  - run `python tests/tools/gid_calibration_490.py` (`calibration_490_summary.csv`);
  - test `tests/test_gid_defaults_483.py::test_the_calibrations_error_covers_its_scatter_with_a_wrong_header_and_a_narrow_beam`.
- **Numbers that changed:** none of the reader's. The study's numbers moved with the 30 sets
  (`docs/studies/gid_defaults_483/summary.md`).
