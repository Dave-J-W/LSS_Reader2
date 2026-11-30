# The hybrid recommender on held-out data: where it helps and where it does not (fitbench phase 6)

- **Date:** 2026-11-30
- **Topic:** fitbench phase 6 (PR #275).
  - **The pieces:** a recogniser that reads a spectrum's conditions from the data alone
    (`lss_core/xrf_conditions.py`), a rule table built from the bench's tuning half (`fitbench/rules.py`,
    `docs/studies/fitbench/rules.md`), and a recommender that looks up the table and runs the chosen method.
  - **Two contestants:**
    - **the bench's recommender** (`tests/tools/xrf_recommend.py`), which may run any engine the bench has;
    - **the reader's option** (`lss_core.fluorescence.fit_line_series_recommended`, behind a preference that is
      off by default), which runs only the reader's own fits.
- **How it is known:** measured, on the held-out half only.
  - **Held-out data:** the synthetic conditions not used for the table (19 conditions and 4 XFNTR curves), and
    the real blanks E9.2-d and E6.1-d (40 conditions).
  - **Runs:** `heldout_synthetic` and `heldout_blanks`, with every engine's base and best variant beside them, on
    the same draws and the committed seed.
  - **The page:** `docs/studies/fitbench/recommender.md`.
  - **Leakage:** the table and the recogniser's thresholds saw only the tuning half.

## Finding

Ranks on the type's first score (median |bias|, or the XFNTR curve's worst point) among 16–17 rows, lower is
better:

| type, bench | the bench's recommender | the reader's option | the reader's default (p1p3) |
|---|---|---|---|
| time series, synthetic | **2nd** (0.010) | 6th (0.031) | 0.054 |
| single spectrum, synthetic | **1st** (0.016) | 4th (0.036) | 0.054 |
| XFNTR, synthetic | 7th (0.021) | 5th (0.016) | 0.016 |
| time series, real blanks | 6th (0.089) | 5th (0.085) | — |
| single spectrum, real blanks | **2nd** (0.073) | 3rd (0.092) | 0.152 |
| detection limit, real blanks | **last** (threshold 108 photons per 100 background counts) | not run | 49 |

1. **On single spectra the recommender is the best or near it on both benches.** The reader's option halves
   the reader's default bias on single spectra (0.152 → 0.092 on the real blanks). Its choices there are the
   reader's own fits, each spectrum alone, mostly with the width fixed at the detector's resolution (the log on the
   page counts them).
2. **On the time series and XFNTR curves it adds little over the best single method.**
   - A Bayesian fit with the width fixed is about as good everywhere: on the real blanks its |pull SD − 1| is 0.04.
   - On XFNTR the reader's option keeps the reader's own fit, which is already among the best on the curve's
     shape.
3. **On the detection limit the recommender is worst.**
   - The table chose a Larch method by the experiment types' detection scores (false alarms and power on
     their own runs).
   - The held-out run scores the detection limit by the grid's false signal instead (|mean| + 3 SD on bare
     blanks), where that method is the worst of all.
   - So the two halves score this type differently. The held-out half needs the types runs too before the
     result means anything. The finding stands that the choice is bad on the score measured here.
4. **Recognition:** see the page. The signal axis is wrong in 8–13 % of series near its thresholds. The detector
   axis is mostly unknown. Calibration reads most real blanks as "offset", a threshold set on synthetic spectra.

## What follows

- **The reader's default fit does not change** (spec section 10). The option stays experimental and off by
  default.
- **Backlog:**
  - held-out types runs, so the detection limit is scored like for like;
  - condition levels for the trend runs (their time-series cell is one cell with every axis unknown);
  - a check of the single-spectrum cell whose last reader fallback carries an error scale of 17.
