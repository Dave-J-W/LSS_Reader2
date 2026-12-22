# Shouldn't the Qoff proposal use the resolution? Yes, together with the Fresnel curve

- **Date, who:** 2026-12-21, the perf session. Asked by the owner after the Qz-resolution answer
  (`2026-12-21-qz-resolution-provisional.md`): "So shouldn't the q offset calc use the resolution?"
- **Answer:** yes, but R/R_F has to use it too.
  - **The offset:** Propose's sharp-edge offset is about 1 × 10⁻⁴ Å⁻¹ too negative (the median of 350 real edges).
    It also jumps with where the edge falls between the points. The joint fit of Qoff and σ_Q gives the robust
    offset, which moves ≤ 3 × 10⁻⁵ under every edge model tried (`docs/studies/qoff_resolution_real/`,
    `docs/studies/focus_and_resolution/`).
  - **R/R_F:** the sharp offset partly makes up for the sharp R_F that R/R_F is divided by. The true offset with a
    sharp R_F makes the edge feature in R/R_F larger. Only the pair (the joint fit's Qoff, and R_F smeared by
    its σ_Q) makes R/R_F continuous at the edge.
  - **What stays:** the legacy `_rrf.txt` keeps the sharp R_F (rule 3), so the smeared R_F would be an option.
    The owner's choice, (a) both as options, (b) Propose only or (c) neither, is on #864, the issue to report
    and save σ_Q beside Qoff.
- **How it is known:** read from the studies above, and calculated. A water edge at 10 keV was smeared by
  σ_Q 3.8 × 10⁻⁴ with a true Qoff of −1.6 × 10⁻⁴, and sampled in steps of 0.001 from 0.013 at four positions
  of the points relative to the edge. The generator and the joint fit share one model.
  - Propose's offset came out −0.2 to −3.0 × 10⁻⁴.
  - The worst |R/R_F − 1| near the edge was 2.7–17.8 % today, 7.5–18.1 % with the true offset alone, and
    0.3–0.4 % (a level, not an edge feature) with the pair.
  - Real edges miss the one-Gaussian model (χ²/dof about 40), so the pair would not be that flat on them.
