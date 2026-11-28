# σ × 1.12 passes the real split tests (DATA_NEEDS 17a) and does nothing for the foil misses (17b)

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "Yes, go
  ahead, that will likely be the default; give it a trial by fire".
- **Answer:**
  - **Within a scan, the built option makes the join errors honest.** On 893 real splits from 14 later
    beamtimes, `errors={'mode': 'budget', 'counting_scale': 1.12}` brings:
    - the robust pull SD from 1.09 [1.02, 1.16] to 0.98 [0.91, 1.07];
    - coverage within ±1 from 65 to 69 %, and within ±2 from 92 to 95 %.
    - The errors are 12 % larger.
  - **The factor the data ask for is 1.09 [1.02, 1.14]**, so 1.12 is inside it.
  - **Scaling all of σ gives the same result.** Clipping adds nothing.
  - **C56 is reproduced:** today's plain pull SD is 1.24.
  - **The limits:**
    - by Qz, ≥ 0.25 ends at 0.93 (the core was already honest there), with 1.2 % of splits beyond 3 errors
      under every arm;
    - the run-to-run factor ranges from 0.8 to 1.3;
    - the vibration months (3 runs) cannot pin anything.
  - **17b: the 1.12 does nothing for the joins against the calibrated foils.** At Qz 0.05–0.25, 17 % of 714
    later joins lie beyond 3 errors under every arm. Whether these are between-scan misses or foil values is
    17c.
- **How it is known:** a run on 29 private files. The splits are C56's (`tests/tools/ref_patch_survey.py`
  `split_rows`), and the arms are C64's `excess_remedy_study.estimate` plus the core option in the
  reduction. Private scripts are in `sample_data/private/xr/scripts/split17a*.py`. Study:
  `docs/studies/excess_remedy_real/summary.md`.
- **Numbers that changed:** none. The default is the owner's word (MQ-3).
