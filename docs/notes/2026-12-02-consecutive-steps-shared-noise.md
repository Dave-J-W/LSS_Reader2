# Consecutive fitted steps share no counting noise, except where a scan reaches back (#373, second part)

- **Date, who:** 2026-12-02, main man (#373, from the XModFit audit).
- **Question:** do two consecutive joins share counting noise, so that Σ misses an off-diagonal term? Join m uses
  scan m's points (as scan b), and join m + 1 uses them again (as scan a).
- **How it is known:** runs on the synthetic scans (`tests/synthetic/xrr_scans.measure`, a 25 Å film, counting
  and monitor errors, `REAL_MONITOR`), four plans (`standard_plan(4)`, its staggered grid, `nx_like_plan`,
  `reaching_back_plan`). Not committed as a tool; to regenerate, see the end.
  - **Prediction:** for `patching.chain` (the stitched path), from each join's sensitivity of δ to each point
    (`JoinFit.sensitivity`): Cov(δ_m, δ_m+1) = Σ_i h_b,i(m) h_a,i(m+1) (σ_i/y_i)², over scan m's points.
  - **Measurement:** over 300 draws, the empirical covariance of the levels φ (ln factor to the first scan,
    minus the truth) against the model Σ, for the averaged chain (`covariance_export.tracked_chain`, the window's
    patch until #379) and the stitched chain (`patching.chain`).
- **Answer:**
  1. **Prediction: about zero.** Join m's window lies at scan m's low-Qz end, and join m + 1's at its high-Qz
     end, and the two don't share points. The term is 0 on three plans and −0.01 (as a correlation) on the
     reaching-back plan. Over 200 draws the step correlations were mixed in sign, at most 0.15 and within about
     2σ over 8 pairs: consistent with zero.
  2. **Measurement: Σ's correlations are right.** The levels' correlations match the model's within 0.03 on
     every plan and path:

     | plan | path | var emp/model, scans 2, 3, 4 | corr emp (model) |
     |---|---|---|---|
     | standard | averaged | 0.96, 0.98, 0.95 | +0.69 +0.53 +0.79 (+0.67 +0.52 +0.78) |
     | standard | stitched | 0.96, 0.99, 0.96 | the same |
     | staggered | averaged | 0.99, 1.01, 1.08 | +0.77 +0.56 +0.76 (+0.75 +0.56 +0.75) |
     | staggered | stitched | 0.99, 1.03, 1.10 | +0.76 +0.55 +0.76 (the same) |
     | NX-like | averaged | 1.16, 1.20, 1.14 | +0.68 +0.65 +0.93 (+0.71 +0.65 +0.93) |
     | NX-like | stitched | 1.16, 1.20, 1.20 | +0.67 +0.63 +0.92 (+0.70 +0.65 +0.92) |
     | reaching back | averaged | 1.16, **1.50** | +0.98 (+0.96) |
     | reaching back | stitched | 1.16, 1.16 | +0.99 (+0.99) |

  3. **The one gap is the averaged chain where a scan reaches back.** There scan 3's overlap lies inside the
     averaged overlap of scans 1 and 2, so join 2 reuses points whose noise also set join 1. Its level's variance
     is 1.50 times the model's, against 1.16 on the stitched path.
     - The 1.16–1.20 on the NX-like and reaching-back plans, on both paths, is the joint fit's own step error
       being low. That is #374's, not a shared term.
  - **Not changed:** the stitched export becomes the default (#379, owner 2026-12-02), and it has no such term.
    The gap stays in the averaged chain, which becomes an option, and only in the reaching-back geometry (a scan
    shorter than the overlaps on either side of it).
- **Numbers that changed:** none.
- **To regenerate:** for each plan and seeds 2000–2299, `ce.tracked_chain(r.per_scan, r.order)` (φ from
  `ln j.fac`, model `Sigma[1:, 1:]`) and `patching.chain` on `patching.Scan`s of `r.per_scan` (φ `res.phi[1:]`,
  model `res.Sigma[1:, 1:]`), each against `ln r.true_join_factors()`; compare `np.cov` of φ with the mean model.
