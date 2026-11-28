# Why steady joins miss: weak signal adds error above Qz 0.25; the angle is ruled out; the moving spot is a weak marker

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "With no slit
  move and steady monitor, I can think of two reasons why error is higher in joins … 1 is signal to
  background and weak counting on the tail end of the first scan in the join. 2 is some kind of systematic
  error on the second scan from moving the sample back up and changing the angle of the incident beam."
- **Answer.** The clean test comes first (the same absorber on both scans, truth exactly 1: 153 steady joins,
  10 later beamtimes); the foil joins are the weaker test (672).
  - **Cause 1, weak signal:**
    - impossible below Qz 0.25, where every join has S/B ≥ 10;
    - real above it: on the clean test the extra error needed falls from 8.6 % (S/B < 1) to 4.8 % (≥ 3), and
      the background share follows the step error (Spearman 0.42);
    - a floor of about 5 % stays where the signal is strong;
    - the foil joins agree.
  - **Cause 2, the later scan shifted:**
    - **the angle part is ruled out on both tests:** the reflected row shift (the reader's
      `reflection_row`) predicts 0.05–0.14 % through R ∝ Qz⁻⁴ against 4.5–4.7 % measured, with no sign
      agreement;
    - **the spot does move between scans,** but on the clean test above 0.25 the shift does not pick out
      the joins that miss;
    - **the link is clear only on the foil joins at 0.05–0.25** (misses 4 → 6 → 14 % as the row shift grows,
      a minute or more apart; column Spearman 0.38), where the shifts grow with time.
- **Consequence:**
  - the between-scan step error (`between_scans=True`) stays the tool;
  - a larger term at S/B < 1 above 0.25 would be possible (not built).
- **How it is known:** a run on 29 private files (`sample_data/private/xr/scripts/split17d*.py`, `TRUTH=same`
  or `foils`). Study: `docs/studies/excess_remedy_real/causes/summary.md` (D1, D2).
- **Also learnt:**
  - On a spot of σ 0.35 px, `reflection_row`'s point-sampled Gaussian is off by up to ±0.02 px depending on
    where the spot sits within a pixel (synthetic check). A pixel-integrated Gaussian would remove that; not
    changed.
  - XeRay has no spot locator.
- **Numbers that changed:** none.
