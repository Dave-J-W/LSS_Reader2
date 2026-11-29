# The ORSO file's sQz: the Qz resolution fitted at each curve's own critical edge

- **Date, who:** 2026-11-29, main man (the owner's choice of 2026-11-28, "From each curve's edge fit", #168).
- **Answer:**
  - Export's `.ort` now carries sQz, one σ_Q per curve on every row: Qoff and σ_Q fitted together at the
    critical edge (`fresnel.fit_edge_resolution`, 0.6 Qc to 0.030 Å⁻¹; `orso.edge_sqz`,
    `write_ort(sqz='edge')`). Qc comes from the Reflectivity tab; β from the subphase with that Qc, else water.
  - **Constant in Qz:** it measures the angular divergence, δQ = (4π/λ) cos α δα, and cos α > 0.997 up to Qz 0.7 Å⁻¹ at 10 keV, on a
    liquid-surface curve. The wavelength spread's part, Qz δλ/λ, grows with Qz and is **not** included. With
    Si(111)'s δλ/λ ≈ 1.3 × 10⁻⁴ (FWHM; the literature value in `docs/studies/qz_resolution/summary.md`) it is
    0.7 × 1.3 × 10⁻⁴ / 2.355 ≈ 4 × 10⁻⁵ (σ) at Qz 0.7, a tenth of the beamline's σ_Q 3.8 × 10⁻⁴: added in
    quadrature it would raise sQz by under 1 % (computed, not measured).
  - **Left out where the fit is flagged** (σ_Q at its bound, under 3 points below or 4 above the edge,
    ill-conditioned) or not made; the header says why. A large χ²/dof alone does not refuse it (the owner's
    rule names the flags); the header gives χ²/dof and σ_Q's bootstrap error, so a reader can judge. On the
    owner's real edges the median χ²/dof is 40 and σ_Q is fragile (`2026-11-27-qoff-resolution-real-edges.md`).
- **How it is known:** test `tests/test_orso_export.py`; run (2026-11-29):
  - a noiseless synthetic water edge smeared by σ_Q 3.8 × 10⁻⁴: sQz 3.784 × 10⁻⁴ (+0.4 %); three noisy ones
    3.780, 3.724, 3.804 × 10⁻⁴, each ± 5–6 × 10⁻⁶; at NX's sampling 3.87 ± 0.10 × 10⁻⁴;
  - NX school scans 6–9: σ_Q 5 × 10⁻⁸ at its bound, ill-conditioned, χ²/dof 82, so no sQz column. The
    refusal is the data's, not the sampling's: a synthetic edge sampled like NX is read.
- **Numbers that changed:** a new number in the `.ort` (sQz); `_ref.txt`, `_rrf.txt` and R, sR unchanged.
  `OUTPUT_DECISIONS` row of 2026-11-29 (ORSO sQz).
