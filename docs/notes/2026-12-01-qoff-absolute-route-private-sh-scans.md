# F42's absolute route on private height scans at several angles (#148)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #148 (the absolute route waited for "sh scans at
  two or more angles on one sample", #174). At the owner's request. Derived numbers only: no spot rows, frames,
  run names or scan numbers.
- **What exists:** height scans (`a2scan sh … oh …`, 200K frames) at several incidence angles are common in one
  group's fluorescence runs: four run files, 133–426 height scans each, at 1.6–8 mrad. Other runs take them at
  one or two angles only (1.58 and 1.77 mrad, a lever of 1.13), which is too short to separate the distance
  from the offset.
- **What was measured:** in every frame, the direct beam's and the reflection's row centroids in a 17-column band
  about the beam pixel, as on NX (`docs/notes/2026-11-27-qoff-from-detector-position.md`). Then, per scan, the
  median separation over the frames where both spots are clear. Then, per file and per day, a straight-line
  fit, separation = 2 (α + δ) d / p, for the effective distance d and the angle offset δ. Scans above 4.3 mrad
  and residuals beyond 3 × MAD are left out (10–20 % of the scans); see "Caveats".
- **Answer:**
  - **Both spots show on the plateau frames, and their separation grows linearly with α**, as on NX. Residuals are
    0.07–0.2 px (MAD) in the clean files.
  - **The effective distance is 486–545 mm per file** (± 3–4 mm), and 417–529 mm per day (the blocks whose fit holds). The header's
    `S2D_Dist` is 551 mm. So the spot-forming point sits 1–12 % short of the sample–detector distance per file, 4–24 % per day (corrected in review: the two fits were mixed), in line
    with NX's 518 mm needed for its edge-fit Qoff. Using 551 mm in the absolute route would bias δ.
  - **The angle offset δ is −0.10 to +0.08 mrad per file.** Within one day it is pinned to ± 0.01–0.04 mrad in
    the best blocks. That is ± 0.8–4 × 10⁻⁴ Å⁻¹ in Qz (corrected in review: was 1–3) at 8–10 keV (4π/λ = 8.1–10.1 Å⁻¹), the size the edge fits
    need.
  - **Between days δ changes by up to 0.1–0.4 mrad**, more than its errors (χ²/dof 1–10). It is not one
    number per beamtime. A realignment, a new sample or a tilted surface each move it. The relative route
    (C72) reads within one alignment.
- **What would make it routine:**
  - height scans at three or more angles, spread at least 2×, within one alignment on one sample;
  - d fitted from them together with δ, not taken from the header;
  - a robust two-spot fit per frame (the centroids here are a first pass).
- **Caveats:**
  - Above about 4.3 mrad the direct beam nears the frame's edge, and some blocks give nonsense (a negative d).
    Those scans were left out.
  - Scans with the sample out or with a mis-identified spot remain among the outliers clipped.
  - d and δ are strongly correlated: in a block, a smaller d comes with a larger δ.
- **How it is known:** a run on the owner's PC (private scripts `sample_data/private/qoff_abs/separations.py`
  and `probe.py`; 1294 height scans of seven files measured, four used).
- **Numbers that changed:** none.
