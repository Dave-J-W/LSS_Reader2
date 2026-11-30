# The experiment types' own scores: the rate of a burn, the detection limit, EXAFS (fitbench phase 5)

- **Date:** 2026-11-30
- **Topic:** fitbench phase 5 (PR #274).
  - Each experiment type is now judged by what it needs: the rate over a time series; false alarms, detection
    power and calibrated p-values for the detection limit; the edge step and χ(k) for EXAFS.
  - Each type has its own series.
- **How it is known:** measured.
  - The eight types runs `types_synthetic*` and `types_blanks*` (parts 1–4, Sherpa's in its own environment) are
    under `docs/studies/fitbench/equal_terms/`. The tools are `tests/tools/xrf_trend.py`, `xrf_detect.py` and
    `xrf_exafs.py`, with the committed seed.
  - Trend: 20 series of 10 points. Detection: 20 replicates of 10 at 10, 30, 100 and 300 photons and with no
    line. EXAFS: 20 scans of 80 points. Both benches, except EXAFS, which is synthetic only.
  - The tables are "All engines side by side" in `docs/studies/fitbench/equal_terms.md`. Each cell is a median
    across conditions of the distance from ideal (lower is better).

## Finding

1. **The rate of a burn (time series), real blanks** (24 series conditions; |rate bias|, rate SD, |rate pull
   SD − 1|):
   - **template fit:** 0.016, 0.066, 0.10. This is the best, because the blank partner at the same beam energy
     carries the real excitation scatter's shape.
   - reader: 0.025, 0.081, 0.088.
   - Bayesian fit: 0.025, 0.079, 0.097.
   - Sherpa's W: 0.031, 0.064, 0.14.
   - XeRay, PyMca, PyXRF and Larch are worse on bias or pulls; Larch's |pull SD − 1| is the largest (0.39).
2. **The rate, synthetic spectra** (6 series conditions):
   - Sherpa's W against a measured blank is best: 0.011, 0.13, 0.049.
   - The reader, the Bayesian fit and Sherpa on a polynomial are close to each other: about 0.024, 0.155, 0.15.
   - A ten times longer blank gives the template fit 0.0055. It is not eligible for the recommender, since a
     user may not have such a blank.
3. **The detection limit, real blanks** (24 conditions; |false alarms − 0.05|, 1 − power at the empirical 5 %
   threshold, KS distance of the p-values):
   - **Sherpa's W against the measured blank** has the highest power (1 − power 0.445) at a false-alarm rate
     near the stated 5 % (distance 0.05).
   - **The template fit with the blank's noise in its error:** distance 0.07, 1 − power 0.48. Without that
     term its false alarms are far off (0.68).
   - **The reader's default:** false alarms near the stated 5 % (0.058), but low power (1 − power 0.87), and
     32 % of its fits fail. A refusal counts as a non-detection.
   - **The Bayesian fit's** false alarms and p-values are poor by construction: its posterior is bounded at 0.
     Its power is fair to it, and middling (0.62).
4. **EXAFS** (synthetic, 4–6 scan conditions):
   - **The edge step:** Sherpa (0.004), the reader (0.0065) and the Bayesian fit (0.014) keep it within about
     1 %.
   - XeRay fitting each point alone misses it by 33 %. With the series step it is within 4 %.
   - PyXRF gives no number below the edge, so its step is not scored.
   - **χ(k)'s RMS** against the truth is 1.6–2.0 (k² χ, Å⁻²) for every engine but two: XeRay alone at 3.0, and
     Larch at 127. Larch's excitation-scatter model fails as the Compton peak crosses Cu Kβ along the scan.
   - At these counts χ is dominated by noise in every method; the noise-free floors are on the page.
   - The template fit and Sherpa on a blank are not run here: there is no measured blank at each incident energy.

## What follows

- **The rule table** (phase 6) now takes these scores for the time series, the detection limit and EXAFS.
- **The owner's experiment-design questions** (#276) build on these runs:
  - when a Qz-sweep blank is needed;
  - EXAFS's usable k range with the moving excitation line;
  - XFNTR calibration and sensitivity.
- **Not judged yet:** honest errors per XFNTR point are judged only where a types run supplied the per-point
  pulls (the page says where).
