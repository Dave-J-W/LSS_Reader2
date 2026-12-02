# Experiment layout G2/G3/G5/G6, the foil prior on by default, the workbook stores everything, bad-pixel factor 10

- **Date, who:** 2026-12-02, questor. Asked of the owner for #368 (G2, G3, G5, G6) and #142 (the open B2 and B3 items).
- **Answer (owner):**
  - **G2:** "Alignment & beam" is **its own column** (a sixth experiment type), as drawn.
  - **G3:** GIXOS and diffuse scans are recognised by the **series tag first, then the geometry**; a manual
    "Route to…" override stays, as the plan proposes.
  - **G5:** EXAFS goes **under Fluorescence**, as drawn.
  - **G6:** further Reduce & fit layouts wanted: **Reflectivity join check, GID peak check, Fluorescence Kβ/Kα**.
    The owner will describe their contents later.
  - **Foil prior (#142 B2):** the correlated foil prior in the joint patch fit becomes **the default** (the owner's
    "not yet" of 2026-11-23/25 is lifted, after reading the real-data numbers: it moves the factor by more than 1σ at
    2.4 % of 1827 joins and lowers the last scan's level uncertainty from 1.96 % to 1.72 %,
    `docs/studies/ref_patch_real/summary.md` §6). It stays refused across a slit change.
  - **Workbook (#142 B2, F66):** for a reflectivity it stores **everything**: the curve and errors, the factors and
    their full covariance, the joint-fit model per join, and the recipe, so every export (legacy too) is made from it.
  - **B3 (#142), "factor of 10":** identified as the Reflectivity tab's **"Bad Pixel Correction fac"** (Q-UI-B3, C62's
    candidate 10). The owner: **off by default; when it is used, use the recommended factor (10).**
  - **Legacy patch Σ, file names of corrected outputs, error model default:** not asked; the legacy-mode ruling
    (`2026-12-02-legacy-mode-purpose.md`) says a clearly better output is the default and legacy an option.
- **How it is known:** the owner's answers; the B3 identification was read in `docs/OUTPUT_DECISIONS.md` and
  `docs/physics_notes.md` (not run).
- **Numbers that changed** (rule 1): none yet. Making the foil prior the default changes patched curves where the prior
  applies; it needs an `OUTPUT_DECISIONS` row when it lands.
