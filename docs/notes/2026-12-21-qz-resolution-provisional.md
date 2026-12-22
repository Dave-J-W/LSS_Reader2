# What is the Qz resolution, and does Propose fit it?

- **Date, who:** 2026-12-21, the perf session. Asked by the owner: "report and save the fitted q resolution from a
  reflectivity curve, which I believe is already achieved when the propose q offset button is pressed. I want to
  know what that resolution is soon."
- **Answer:**
  - **The provisional number:** σ_Q ≈ 3.8 × 10⁻⁴ Å⁻¹ (FWHM 8.9 × 10⁻⁴ Å⁻¹, about 37 µrad rms of incidence angle)
    at 10 keV. It is the median of 378 private edge scans (`docs/studies/qz_resolution/`), and the joint fit
    agrees (`docs/studies/qoff_resolution_real/`).
    - The runs' medians span 2.8–5.4 × 10⁻⁴; within a run the edges scatter about ±15 %.
    - The edge's assumed shape moves it about 30 %.
    - The later beamtimes alone give 3.85 × 10⁻⁴ (`docs/studies/focus_and_resolution/`).
  - **Propose does not fit it:** the button assumes a sharp edge. The joint fit, `fresnel.fit_edge_resolution`,
    runs when a reflectivity is saved or exported. It writes σ_Q to the `.ort` file's sQz column, the covariance
    sidecar's `sqz` key and the workbook's `cov_parameters` cell. The main window shows it nowhere.
  - **Sound as an effective width to about ±30 %.** The fit finds the truth on synthetic edges, but real edges
    miss its model (χ²/dof about 40). The beam's angles are a core and a tail, not one Gaussian, and the width
    rests on the two points on either side of the edge.
  - **The rest:** #864, the feature's issue, holds what to build, the newest data's number (for a local agent)
    and the owner's questions.
- **How it is known:** reading only (the studies above, and the code at ef329b11), with one run.
  `fresnel.fit_edge_resolution` on NX school scan 6 puts σ_Q at its bound (0), flagged ill-conditioned, with
  χ²/dof 100, as the studies found. The public file cannot give the number.
- **References** (the links resolve; their contents were not opened in this session):
  - R_F with absorption: J. Als-Nielsen and D. McMorrow, *Elements of Modern X-ray Physics*, 2nd ed. (Wiley,
    2011), ch. 3, [doi:10.1002/9781119998365](https://doi.org/10.1002/9781119998365).
  - Reflectivity and its resolution: J. Daillant and A. Gibaud (eds.), *X-ray and Neutron Reflectivity:
    Principles and Applications* (Springer, 2009),
    [doi:10.1007/978-3-540-88588-7](https://doi.org/10.1007/978-3-540-88588-7).
