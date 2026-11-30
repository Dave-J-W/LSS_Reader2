# The new contenders (template fit, Sherpa, Bayesian fit) against the five engines: fitbench phase 4

- **Date:** 2026-11-30
- **Topic:** fitbench phase 4 (PR #273). Three new engines were run on the same draws and terms as the reader,
  XeRay, PyMca, PyXRF and Larch.
- **How it is known:** measured.
  - The grid runs `grid_synthetic_3/4` and `grid_blanks_3/4` (20 series of 10, the committed seed) are under
    `docs/studies/fitbench/equal_terms/`.
  - The template fit and the Bayesian fit ran in the fitting environment. Sherpa ran in its own environment
    (`docs/notes/2026-11-30-sherpa-environment.md`).
  - The tables are in "All engines side by side" in `docs/studies/fitbench/equal_terms.md`. Each cell there is
    the median, across conditions, of how far a score is from ideal (lower is better).

## Finding

Read from the time-series table (each spectrum's estimate judged), synthetic spectra / real blanks. The medians
are |bias| as a fraction of the truth, and |pull SD − 1|.

| method | synthetic: \|bias\|, \|pull SD − 1\| | real blanks: \|bias\|, \|pull SD − 1\| |
|---|---|---|
| reader, its default (series step, width from the sum) | 0.087, 0.16 | 0.099, 0.12 |
| reader, width fixed at the stated resolution | 0.048, 0.068 | 0.056, 0.047 |
| Bayesian fit, width from the sum | 0.065, 0.14 | 0.107, 0.086 |
| **Bayesian fit, width fixed at the stated resolution** | **0.018, 0.035** | **0.059, 0.038** |
| template fit (one blank, the data's exposure) | 0.073, 0.28 | 0.101, 0.35 |
| template fit, a ten times longer blank | 0.010, 0.066 | (no number: no longer blank was measured) |
| template fit, the blank's noise added to the error | (as the template fit) | 0.101, 0.095 |
| Sherpa, Cash on a polynomial | 0.111, 0.082 | 0.144, 0.073 |
| Sherpa, W against the measured blank | 0.023, 0.070 | 0.116, 0.054 |

1. **A Bayesian fit with the width fixed at the detector's stated resolution is the best all-round method
   here.** It beats its own default in 24 / 1 synthetic conditions (helps / hinders) and 68 / 8 on the real
   blanks.
2. **The reader with a fixed width is close behind on the real blanks** (0.056, 0.047). Fixing the width is the
   reader's clearest single gain (phase 3).
3. **A measured blank as the excitation scatter's shape is only as good as the blank.**
   - On synthetic spectra a blank of the same exposure leaves the fit about 7 % off (high, in the trials). A ten times longer blank
     takes that to 1 % and its pulls to honest.
   - On the real blanks the partner blank's shape differs from the data's (worst at 6.1 keV). Adding the blank's
     own noise to the error makes the pulls honest (65 helps, 4 hinders) but not the bias.
4. **Sherpa's W statistic, with the blank as a measured background, is the best of Sherpa's settings.** It gives
   the smallest spread on the real blanks among the fits whose pulls are near honest (SD 0.067; PyXRF's is
   0.058, but its |pull SD − 1| is 0.32), and the best curve shape on XFNTR. On the 10 keV pair of
   blanks the partner's excitation scatter differs about 1.9× from the data's, which biases W there.
5. **On XFNTR curves** the reader's default, the Bayesian fit, the template fit and Sherpa's W all keep the
   worst point near 1–2 % of the truth. XeRay, PyMca, PyXRF and Larch are at 6–24 %.

## What follows

- **These are medians over conditions.** The page breaks each change down by condition level (signal, closeness
  to the excitation scatter, neighbours, detector), which is where a hybrid recommender (phase 6) looks.
- **The Bayesian fit takes about 0.03 s per spectrum in a series**, the reader about 0.001 s. That cost matters
  for the app's choice, not for the bench.
- **Not judged yet:** detection power, calibrated p-values, trends over time, and honest errors per XFNTR point.
  These come with phase 5 (experiment types).
