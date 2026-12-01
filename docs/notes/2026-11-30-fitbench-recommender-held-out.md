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

The held-out runs were remade after the table's last rebuild (the trend levels and the pull bound), and the held-out
half now has its own types runs, so each type is scored by the scores the table was built on. Ranks on the type's
first score among 15–17 rows, lower is better:

| type, bench (score) | the bench's recommender | the reader's option | the reader's default (p1p3) |
|---|---|---|---|
| time series, synthetic (each spectrum's |bias|) | **2nd** (0.010) | 6th (0.031) | 0.054 |
| time series, synthetic (|rate bias|, 2 series conditions) | **2nd** (0.015) | 15th (0.32) | — |
| time series, real blanks (each spectrum's |bias|) | 6th (0.089) | 5th (0.085) | — |
| time series, real blanks (|rate bias|, 10 series conditions) | **3rd** (0.022) | 7th (0.024) | — |
| single spectrum, synthetic (|bias|) | **1st** (0.016) | 4th (0.036) | 0.054 |
| single spectrum, real blanks (|bias|) | **2nd** (0.073) | 3rd (0.092) | 0.152 |
| XFNTR, synthetic (|worst point|) | 7th (0.021) | 5th (0.016) | 0.016 |
| detection limit, synthetic (|false alarms − 0.05|, 2 conditions) | **2nd** | not run | — |
| detection limit, real blanks (|false alarms − 0.05|, 10 conditions) | **2nd** | not run | — |
| detection limit, real blanks (the grid's false signal, which the table does not use) | last (96.7) | not run | 49 |

1. **On single spectra the recommender is the best or near it on both benches.** The reader's option halves the
   reader's default bias on single spectra (0.152 → 0.092 on the real blanks). Its choices there are the
   reader's own fits, each spectrum alone, mostly with the width fixed at the detector's resolution (the log on
   the page counts them).
2. **On the rate of a time series it is near the top** on both benches. The reader's option is close on the
   real blanks (7th, 0.024 against 0.022), but poor on the two synthetic held-out series (0.32), where only the
   reader's own fits are available.
3. **On the detection limit, scored as the table was built, it is second on both benches.**
   - The earlier "last" came from scoring the held-out half by the grid's false signal, a measure the table does
     not use.
   - On that measure its choice is still the worst, so the two detection measures disagree about which method
     is best. The page shows both.
4. **On XFNTR curves it adds little:** the reader's own fit is already among the best on the curve's shape.
5. **Recognition:** see the page. The signal axis is wrong in 8–13 % of series near its thresholds. The detector
   axis is mostly unknown. Calibration reads most real blanks as "offset", a threshold set on synthetic spectra.
6. **Small samples:** several held-out cells rest on 2 conditions (the synthetic rate and detection rows), so
   their ranks are weak evidence.

## What follows

- **The reader's default fit does not change** (spec section 10). The option stays experimental and off by
  default.
- **The held-out backlog is done:** the types runs on the held-out half, levels for the trend and detect
  conditions, and a bound on the reader's fallback pull SD (`docs/notes/2026-11-30-fitbench-error-scale-17.md`).
- **Still open:** the two detection measures disagree; which one an experiment should trust is a question for
  the experiment-design work (#276).
