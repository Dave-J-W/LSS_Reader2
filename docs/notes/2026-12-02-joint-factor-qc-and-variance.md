# The joint factor fit: water's Qc and the whole-variance Poisson scaling don't bias it; a dark point fixed (#376)

- **Date, who:** 2026-12-02, main man (#376, from the XModFit audit).
- **How it is known:**
  - runs on the synthetic scans (`tests/synthetic/xrr_scans.measure`, counting and monitor errors). The pull is
    (ln factor − ln truth)/error of `patching.joint_factor`, with each join fitted as `reflectivity.join_factor`
    fits it;
  - the tests `test_the_joint_factor_needs_neither_the_subphases_qc_nor_a_split_variance` and
    `test_a_dark_point_gets_one_counts_error_and_the_sidecar_is_written` (`tests/test_covariance_export.py`).
- **Answer:**
  1. **The Fresnel baseline is water's** (Qc 0.0217, Qoff 0) whatever the reduction's. On a subphase with
     Qc 0.032 (Si-like), the first join (Qz 0.035–0.04, just above its edge) has the following mean pull over
     60 draws (its SE 0.13):

     | plan | water's Qc | the right Qc |
     |---|---|---|
     | `standard_plan(4)` | +0.07 (SD 1.01) | +0.04 (SD 1.11) |
     | `nx_like_plan` | +0.20 (SD 0.98) | +0.26 (SD 0.93) |

     - The guard picks a higher order with water's Qc (often 7 instead of 4), and that absorbs the difference.
     - **Not changed:** passing the reduction's Qc through would change the default patch for nothing
       measurable. It would also have to follow a Qc set after the patch.
  2. **The Poisson variance scales the whole variance with the model** (σ²μ/y), the background and monitor
     parts too. With background raised until it is 40 % and 66 % of the last join's box (`Beamline(background=)`
     × 100 and × 300), that join's pull over 200 draws is +0.00 ± 0.08 (SD 1.08) and −0.02 ± 0.07 (SD 1.00). At
     the default background it is −0.03 ± 0.07 (SD 1.02).
     - **Not changed:** no bias and an honest error, so splitting the variance (`error_parts`) would buy nothing
       measurable here.
  3. **A dark point** (every box empty) has σ 0, and `covariance_export.check` then refused the whole sidecar
     ("sigma_meas not finite and > 0"). The 'stitched' path gave NaN.
     - **Fixed:** its σ_meas is one count's error, σ_S²/(S/M) of the scan's points with counts (1/M for Poisson
       counts, with the error model's scale). That holds in every path (legacy, joint, corrected, stitched),
       and the provenance names the scan (`dark_points_one_count`).
     - The patch and its error column are unchanged.
- **Numbers that changed:** only sidecars that were refused before (a dark point), now written
  (`docs/OUTPUT_DECISIONS.md`, 2026-12-02).
