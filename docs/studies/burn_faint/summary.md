# A burn's faint frame: is the stretched reading honest? (#448, 2026-12-06)

**In short.** On a frame with a faint peak, the burn's `stretched` and `separated` readings read a peak where
there was none, and their error bars held the truth in as few as 27 % of frames (aim 68 %). The fit now weights a
frame of few counts by its fitted model, and where the peak is below 3 standard errors it holds the stretch and
shift (w = 1, δ = 0) and lets the amplitude take either sign. A true 0 now reads within a count of 0, and the
errors hold the truth in 57–73 % of frames. A bright frame, NX school's burns among them, is fitted exactly as
before.

## How the numbers are made

Each synthetic frame has 40 points: a Gaussian peak with a FWHM of 6 points, on a flat background. The reference
shape is the true unstretched peak, so the fit's only freedom is that of the reading itself. The counts are
Poisson. The frame is then normalised by a monitor factor (×3.7e-6), so that the fit works at the scale of a real
frame. Its errors are √counts × the same factor, and a zero is given the largest error, as `_measure_frame` does.
The truth is the peak's counts. For each case, 1000 frames are read two ways:

- **before**: `burn._stretch_fit` alone. The weights come from the observed counts; the stretch w, the shift δ and
  A ≥ 0 are all fitted;
- **after**: `burn._frame_fit`, what the reader does now:
  1. `_counts_scale` finds the frame's k, with s² = k·y (the counts' scale), wherever the errors follow counts;
  2. on a frame with fewer than `FEW_COUNTS` = 100 counts in some point, the fit starts from the linear fit's
     solution and is repeated three times, each time weighted by the fitted model (σ² = k·model, at least half a
     count);
  3. where A / σ_A < `HOLD_Z` = 3, w = 1 and δ = 0 are held and A is free in sign: a linear least-squares fit,
     unbiased, with an exact error. Such a frame has no position or FWHM (NaN), and its detail says `held`.

The intensity is A·w·area, with its error from the covariance, as before. Slide 1 shows the mean reading over the
1000 frames divided by the truth (at a true 0, the counts read). Slide 2 shows how often I ± σ holds the truth.
The top row of each slide has peaks of the reference's own width; the bottom row has a real stretch (w = 1.4) and
shift (δ = 1 point) that the reading has to follow.

![What it reads](slide1_what_it_reads.png)

![Is the error honest](slide2_is_the_error_honest.png)

## What changed, case by case (`coverage.csv`)

| background (counts a point) | true peak (counts) | before: reads | after: reads | before: covers | after: covers |
|---|---|---|---|---|---|
| 10 | 0 | +11.9 | −0.3 | 42 % | 69 % |
| 100 | 0 | +31.9 | −0.8 | 53 % | 68 % |
| 10 | 10 | 1.69 × | 0.92 × | 69 % | 69 % |
| 100 | 10 | 3.16 × | 0.90 × | 71 % | 68 % |
| 1 | 30 | 0.70 × | 1.01 × | 40 % | 62 % |
| 10 | 30 | 1.10 × | 1.02 × | 43 % | 64 % |
| 100 | 100 | 1.01 × | 1.09 × | 47 % | 64 % |
| any | 1000 | 0.98–1.005 × | 1.000 × | 62–70 % | 69–71 % |

Two different faults are behind the "before" columns. With 1 count a point of background, the weights from the
observed counts pull the fit down (Neyman's χ²: a point that happens to be low gets a small error and too much
weight), so the reading comes out at 0.6–0.9 × the truth. With 10–100 counts a point, the free w and δ let a peak
of nothing take whatever stretch and shift fit the noise best, with A ≥ 0, so the reading comes out at +12 to +32
counts.

## What it can't do

- **A faint peak that really stretched** reads low. Below 3σ the stretch can't be measured, and holding w = 1
  misses the area the stretch added: 0.7–0.85 × for a w = 1.4 peak of 10–100 counts on 10–100 counts a point (the
  bottom rows of slide 1). Its coverage there is 46–50 %. A burn shows this as an intensity that falls a little
  faster as the peak fades, never as a peak that isn't there.
- **Just above the switch** (A / σ_A near 3), choosing the free fit because it came out bright leaves a selection
  bias of a few per cent: 1.09 × at 100 counts on 100 a point.
- **Errors that don't follow counts** (another error model, a frame with the background subtracted) keep the
  errors given, and so the old weights. The hold still applies.
- Synthetic frames only. NX school's burns have 1,200 counts a point and more, and come out unchanged to the bit
  (`tests/test_burn_*`). No faint private burn has been read with the fix yet.

## 200 frames per case is a quick look

`python tests/tools/burn_faint_study.py --repeats 200` (about a minute and a half) shows the pattern. A case's
coverage then moves by ±3 %, and a reading at a true peak of 3 counts moves by ±0.5 ×.

## Regenerate

    python tests/tools/burn_faint_study.py              # 1000 frames per case, about 8 minutes

Tests: `tests/test_burn_faint.py`. Ledger: `docs/COMPARISONS.md` C120; decision: `docs/OUTPUT_DECISIONS.md`
(2026-12-06).
