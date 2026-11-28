# Why steady joins miss: weak signal adds error above Qz 0.25; the moving spot marks a change, not an angle error

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "With no slit
  move and steady monitor, I can think of two reasons why error is higher in joins … 1 is signal to
  background and weak counting on the tail end of the first scan in the join. 2 is some kind of systematic
  error on the second scan from moving the sample back up and changing the angle of the incident beam."
- **Answer** (825 steady real joins, 14 later beamtimes):
  - **Cause 1, weak signal:**
    - not possible below Qz 0.25, where every join has S/B ≥ 10;
    - real above 0.25: with S/B < 1 the median step error is 9.9 %, against 3.2–3.7 %, and the extra error
      needed falls from 9.1 % to 4.8 % as S/B rises;
    - a floor of about 5 % stays at S/B ≥ 3, so weak signal is part of the cause, not all of it;
    - no consistent sign;
    - both scans are equally weak there.
  - **Cause 2, the later scan shifted:**
    - **the reflected spot does move between the scans:** a median of 0.010 px (0.05–0.25) and 0.041 px
      (≥ 0.25) in row, measured with the reader's `reflection_row`, and more in column;
    - **joins whose spot moved more miss more:** 6 → 11 → 23 % at 0.05–0.25 a minute or more apart; the step
      error also grows with the row shift above 0.25 (Spearman 0.35);
    - **the angle change is too small to cause it:** through R ∝ Qz⁻⁴ it predicts 0.12–0.13 % against
      measured 0.66 % and 4.7 %, with no sign agreement;
    - **so something that moves the spot changes the intensity far more than its Qz effect.** That fits the
      sample being moved, or the beam landing elsewhere on a curved surface. The spot shift grows with the
      minutes between scans.
- **Consequence:** the between-scan step error (`between_scans=True`) stays the tool. Two refinements would be
  possible, neither built: a per-join error from the measured spot shift, and a larger term at S/B < 1 above
  0.25.
- **How it is known:** a run on 29 private files (`sample_data/private/xr/scripts/split17d*.py`). Study:
  `docs/studies/excess_remedy_real/causes/summary.md`.
- **Also learnt:**
  - On a spot of σ 0.35 px, `reflection_row`'s point-sampled Gaussian is off by up to ±0.02 px depending on
    where the spot sits within a pixel (synthetic check). A pixel-integrated Gaussian would remove that; not
    changed.
  - XeRay has no spot locator: it is XRF only, and the Lee group's `leelab-matlab` reflectivity code works on
    reduced curves.
- **Numbers that changed:** none.
