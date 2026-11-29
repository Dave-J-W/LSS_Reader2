# The error contributions of real reflectivity runs (#213, #241)

The Reflectivity tab of Help > Error contributions splits each point's error with
`lss_core.error_budget.reflectivity`. Here the same split is run on four released real series from before 2019
(A–D, the C63 series), which are public under the owner's ruling and anonymous.

![G1](G1_real_error_contributions.png)

- **The parts add exactly.** Their quadrature sum matches `sigma_meas` and `sigma_total` to ≤ 3e-16 (relative),
  under the defaults and with `between_scans` on.
- **As on NX:**
  - the within-scan excess is 20 % of the counting variance;
  - the monitor is 0.04 % of R;
  - the background boxes count only at high Qz.
- **The patch's scale factors carry more than on NX.** Above Qz 0.1 they hold 23–89 % of the variance (median
  56 %). The more joins a series has, the more they hold (A: 6 joins, 80–89 %).
- **The file's error column** (the patch's folded column) is 1.0–1.9 × the measurement error.
- **With the between-scan step error on** (`reflectivity(between_scans=True)`, 17c, off by default), it is the
  largest part above Qz 0.25: 62 % (A) and 36 % (B). Series A's σ/R there goes from 1.0 % to 3.2 % (median).
  - Series C and D are unchanged. Their joins were all under 1 min apart, and none starts above Qz 0.25.

**Files:**
- `breakdown_A.csv`: series A point by point (Qz, R, the three errors, every part, and the between-scan part
  and total with the option on). This is enough to draw the window's Figure 1 on a real run.
- `shares.csv`: the median shares by series and Qz band.

**How to make it:**
- The figure: `python tests/tools/error_contributions_real.py`.
- The CSVs come from the owner's PC's private generator
  (`sample_data/private/old/scripts/error_budget_released.py`). They hold no file name, scan number or date.

**Note:** `docs/notes/2026-11-29-error-contributions-gid-tab.md`, which also specifies the GID tab.
