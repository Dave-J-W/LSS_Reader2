# Joins scored without the foils: 38 % of steady same-absorber joins miss, and the foils are not an independent truth

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "What is so
  calibrated about the absorber foils? Their ratios are known to perhaps some certainty (what is the
  certainty?). In the figures show me patches without absorber changes first, then make your weaker absorber
  argument in another figure."
- **How certain the foils are** (`docs/handoff_out/03-answer/ABSORBER_RATIOS.md`, `lss_core.absorbers`):
  - **Where they come from:** six thicknesses fitted to the steps at shared Qz of the owner's own joins (409
    clean joins of one year, 10 keV).
  - **Each foil:** ±0.1–0.5 µm from the fit, ±0.5–1.3 µm run to run (1 µm of Al = 0.71 %).
  - **A step:** stated about 0.6–1.2 %, and × 3.2 above Qz 0.25. Predicting runs left out gives ±0.6 % (68 %)
    and ±1.6 % (95 %) below 0.25, ±3.0 % above it.
  - **"Calibrated" therefore means fitted on the same kind of joins** they were then used to score. That
    test is not independent.
- **Same absorber first** (truth exactly 1, no foil; `docs/studies/excess_remedy_real/joins/`, C0 and C1):
  - **The misses:** 66 % miss across a slit change, and 38 % when steady (153 joins, nearly all above Qz 0.25).
  - **The extra step error needed:** 5.8 % above 0.25, and 0.84 % at 0.05–0.25 (29 joins, 3 runs).
  - **`between_scans=True` on them:** beyond 3 errors 38 → 7.8 %, inside ±1 27 → 67 %, with the table
    refitted without each run.
- **The foil joins are the weaker test** (C0b, C2):
  - **The misses:** 3.9 % of steady foil joins miss, but most of them sit below 0.25, where joins are honest.
  - **Like for like the extra error is the same:** 5.6 % against 5.8 % above 0.25, and 0.82 against 0.84 % at
    0.05–0.25. So the foils are not the cause of the misses.
  - **Why fewer foil joins miss above 0.25:** the foils' stated error is scaled × 3.2 there.
- **Explainer:** `tests/tools/join_miss_explainer.py`. It is now built on a released same-absorber join from
  before 2019 (`released_join.csv`, the owner's 2026-11-25 release), with the NX school join only in the foil
  figure.
- **How it is known:** a run on private files (`sample_data/private/xr/scripts/split17c_publish.py`,
  `TRUTH=same` or `foils`); the explainer on public data.
- **Numbers that changed:** none.
