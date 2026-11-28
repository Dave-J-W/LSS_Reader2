# What makes up a reflectivity point's error on NX: the patch's scale factors often dominate

- **Date, who:** 2026-11-28, main man (#213, the core of the error-contributions window).
- **Answer:** on NX school scans 6–9 under the default (budget errors, counting part × 1.12), the shares of each
  point's total variance are:

  | Qz (Å⁻¹) | counting, signal | background | excess (× 1.12) | monitor | patch factors |
  |---|---|---|---|---|---|
  | 0.020 | 0.72 | 0.00 | 0.18 | 0.09 | 0.00 (the reference scan) |
  | 0.050 | 0.27 | 0.00 | 0.07 | 0.00 | 0.66 |
  | 0.100 | 0.53 | 0.00 | 0.14 | 0.01 | 0.33 |
  | 0.200 | 0.09 | 0.00 | 0.02 | 0.00 | 0.88 |
  | 0.400 | 0.47 | 0.03 | 0.13 | 0.00 | 0.37 |

  - **The patch's scale factors dominate wherever several joins stack up.** The counting error per point is
    0.1–1 %; the uncertainty of the chained factors, about 0.5–0.9 % of R, is common to all points of a scan.
  - **The excess** is exactly (1.12² − 1)/1.12² ≈ 20 % of the counting variance.
  - **The monitor** is 0.04 % of R on single frames: a few % of the variance at the plateau, nothing elsewhere.
  - **The background boxes** matter only at high Qz, where the signal is small.
  - **The file's error column** (the patch's folded column) is a median 1.17 × the measurement error.
- **How it is known:** run (`lss_core.error_budget.reflectivity`) and test (`tests/test_error_budget_breakdown.py`:
  the parts add to the reported errors exactly).
- **Numbers that changed:** none (a report of the existing errors).
