# Correlated error within a reflectivity scan (#380, ask 2; C107)

main man, 2026-12-03. #380 asked whether part of C63's within-scan excess (the stated σ about 12 % too small,
`docs/studies/excess_scatter/`) is an error shared by neighbouring points, a drift that neither `sigma_meas`
nor the stitch term models. Ask 1 of #380 (re-measure s after a flat-field fix) is moot: the flat field and
the rate correction move s by about 1 % (#380's comments of 2026-12-02 and 2026-12-03).

**Regenerate:**

    python tests/tools/within_scan_correlation.py --out docs/studies/within_scan_correlation --trials 10 --series 300

This takes about 40 s with 6 workers. The real numbers (`real_numbers.json`, figure C2) come from the
private `sample_data/private/xr/scripts/scatter_correlation.py <this folder> 200`, which reads C63's cache of
the 384 series. It imports the estimators of the public tool, so the real numbers come from the code checked
here. It writes pooled numbers only: no file, scan, date or per-run value.

## The answer

**A within-scan test cannot measure an error correlated between neighbouring points.** This holds for
C63's 6-point differences, for their lag pattern, and for any wider window.
- **C63's s counts only the independent part of the excess.** The 6-point weights cancel a smooth curve,
  and with it most of an error that is shared by neighbours. On known truth, where every case has C63's total
  excess (0.254 of the stated σ²), the mean z² of the 6-point differences reads:

  | known truth (water and DPPC) | mean z² (C63's s²) |
  |---|---|
  | all the excess independent | 1.289 |
  | half the excess correlated, ρ 0.5 | 1.202 |
  | all of it correlated, ρ 0.5 | 1.128 |
  | all of it correlated, ρ 0.8 | 1.058 |

  The 1.289 is above 1.254 because DPPC's own shape leaks a little into the differences. So if part of the
  real excess is shared by neighbours, the real scatter within a scan is larger than C63's 1.12 says. **C63's
  s is a lower bound on the within-scan scatter, not its value.**
- **The lag pattern cannot reveal it.** Two windows ℓ points apart share 6 − ℓ points, so independent errors
  already correlate them, by an amount the weights give exactly. Divided by its own prediction, the observed
  pattern is 0.94–0.97 at lags 1–3 in every water and DPPC case, independent or correlated, drift or outliers
  (figure C1 a; C2 left). A shared error changes the level (lag 0), not the pattern.
- **Wider windows let the curve in.** The same difference over every k-th point (k = 2, 3) passes slower
  changes. But on water and DPPC the curve's own shape rises with k as fast as a correlated error does: mean z²
  relative to k = 1 is 1.27 and 1.87 for an independent excess, and 1.34 and 1.98 for a fully correlated one
  (ρ 0.5). The 100 Å film reads 17 and 109 (figure C1 c).

**The real data** (18 runs, 2,245 scans, 25,333 windows, a median 12 s between points, interquartile
9–25 s; 68 % intervals from 200 bootstrap resamples of runs):
- **The lag pattern departs from independent errors in the direction of a curve's shape, not of a correlated
  error.** Observed over predicted, at lags 1–4: 0.926 ± 0.014, 0.817 ± 0.036, 0.863 ± 0.047 and
  1.10 ± 0.29. Every water and DPPC case reads 0.94–0.97 at lag 2; the film reads 0.35. Some of the real
  curves have structure (films, multilayers) that leaks through the 6-point weights. INFERRED: the departure
  is not measured to come from that, but no correlated case of the known truth produces it.
- **Spaced windows:** 1.28 [1.17, 1.39] at k = 2 and 1.97 [1.79, 2.21] at k = 3 relative to k = 1. This lies
  among the known truth's cases, independent and correlated alike, and so cannot tell them apart.

**So for #380:**
1. Nothing within a scan says whether part of the excess is a correlated error. The test proposed in #380
   (the autocorrelation of residuals about a smooth fit) is one more filter of this kind. A smooth fit absorbs
   the slow part of an error together with the curve, and a curve with fringes leaves a correlated residual of
   its own.
2. **Keep the 1.12 in `sigma_meas` as today** (#380, ask 3). It is the independent part, the only part a
   within-scan statistic measures.
3. **A shared error is measurable only from repeats.** Two back-to-back scans of the same Qz grid would do it:
   their difference cancels the curve exactly, so the correlation of the difference between neighbouring points
   measures the shared error directly. C63's cache holds no such pair (no two scans of one series share 80 % of
   their Qz). `DATA_NEEDS` row 34 asks for them.
4. Between scans, the drift is already in the error budget, as the between-scan step term (C99, C103). What
   stays unmodelled is a drift *within* a scan, which changes a curve's shape between joins. Row 34 would
   measure its size.

## The known-truth check

C63's grids (five scans and a repeat of the fourth), water and DPPC at random, 20,000 counts at each scan's
first point, Poisson counts. Each case has C63's total excess, 0.254 of the stated σ², made either
independent (the counts scatter s = 1.12 times √c) or partly correlated. The correlated part is an AR(1) of
correlation ρ in measurement order, with an amplitude proportional to each point's counting error, as C63's
scale is. Also: a 2 % sine drift across each scan, 0.3 % outliers, and a 100 Å film. Each of 10 estimates
pools 300 series, about 28,000 windows, as many as the real data. Figure C1, `known_truth.csv`,
`known_truth_lags.csv`, `numbers.json`.

![C1](C1_known_truth.png)

![C2](C2_real.png)

## What this does not measure

- A correlated error of a fixed share of R (a beam or surface fluctuation of so many per cent) rather than one
  proportional to σ: the 6-point weights cancel it in the same way, and C63's X (0.14 % of R) bounds only its
  independent part.
- Correlations over more than a few points (ρ near 1): they are cancelled even more completely.
- How each run differs: the numbers are pooled.
