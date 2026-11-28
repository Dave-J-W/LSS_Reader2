# σ × 1.12 on C56's real split tests (DATA_NEEDS 17a, and 17b): summary

*Reflection guy (data session on the owner's PC), 2026-11-28, asked by the owner: "Yes, go ahead, that will
likely be the default; give it a trial by fire". Measured on private files; only pooled, derived numbers are
here. The figure and the numbers are made by the private generator
(`sample_data/private/xr/scripts/split17a.py`, `split17a_all.py`, `split17a_publish.py`). No default is changed.*

**Answer.**
- **Within a scan, the built option makes the join errors honest.** The option is
  `errors={'mode': 'budget', 'counting_scale': 1.12}`. On 893 real splits from 14 later beamtimes:
  - the robust pull SD goes from 1.09 [1.02, 1.16] to **0.98 [0.91, 1.07]**;
  - the share inside ±1 error goes from 65 % to **69 %** (68 % is honest);
  - the share inside ±2 errors goes from 92 % to **95 %** (95 % is honest).
  - The cost is errors 12 % larger.
- **The calibration factor the data ask for is 1.09 [1.02, 1.14].** This is the scale on today's error that
  gives 68 % coverage; for ±2 it is 1.11. So 1.12 sits inside the interval, not at a value tuned to it.
- **Clipping adds nothing.** σ × 1.12 with 4σ clipping gives the same coverage (69 %, 95 %) and slightly more
  pulls beyond 3.
- **Scaling the counting part and scaling all of σ give the same answer** (0.98 against 0.98). So the
  monitor part of the error is not where the excess sits, and the built option needs no change.
- **C56 is reproduced.** Today's plain pull SD here is 1.24 (all periods 1.25), against C56's 1.24 [1.09, 1.40]
  on 1091 splits.

**Where it is not perfect (the trial by fire).**
- **By Qz, one factor is a compromise** (later beamtimes, robust pull SD from today to the option):
  - Qz < 0.05: 1.07 → 1.04 (105 splits, only 3 runs);
  - 0.05–0.25: 1.15 → 1.04;
  - ≥ 0.25: 1.02 → 0.93 [0.84, 1.01]. Above 0.25 the core was already honest, so 1.12 makes it about 7 %
    too large there. The plain SD there stays 1.29, because 1.2 % of the splits lie beyond 3 errors under
    every arm. Those are tails that no scale fixes.
- **Runs differ.** Among the 14 later runs with at least 12 splits, the factor each would want ranges from
  0.8 to 1.3 (`numbers.json`, `k_cal.per_run`). One factor is right on average, not for every run.
- **The vibration months** (3 runs, 201 splits) give 1.16 → 1.08, with an interval of [0.84, 1.58] from only
  3 runs. They look like the later beamtimes within a scan, but they cannot pin anything.
- **What the splits cannot test.** A split takes both halves from the same scan, so they test only the
  within-scan part. It is also an independent method on the same series in which C63 measured the 1.12
  (C63 used 6-point differences; here it is join pulls), not new data.

**17b: real joins against the calibrated foils (1148 joins, later beamtimes).** These test the between-scan
part, and the 1.12 changes nothing here:
- **Qz < 0.05:** the robust SD is 0.45 under every arm. The foils' own error dominates there, so this test
  cannot see a 12 % change.
- **0.05–0.25:** the robust SD is 1.13, but 17 % of the joins lie beyond 3 errors (plain SD 11) under every
  arm. This is the between-scan threat C64 predicted. A wrong foil value would look the same; telling the two
  apart is DATA_NEEDS 17c: done, `joins/summary.md`. The misses are mostly joins across a slit change, where
  the foils are not the truth; the foil values themselves are right.
- **≥ 0.25:** robust SD 1.9 [0.9, 6.2], with 28 % of the joins beyond 3 errors (139 joins, 7 runs).

**For the default (the owner's word, MQ-3):**
- **Within a scan:** σ × 1.12 on the counting part passes. It is honest on average, and within ±10 % in every
  Qz class with more than 3 runs.
- **Between scans:** it does nothing about the join misses against the foils. That needs 17c, not a larger
  scale. Raising the factor until the foil misses are covered would make the within-scan errors several
  times too large.

| file | what |
|---|---|
| `S1_real_splits.png` | A: pull distribution, today and the option; B: robust pull SD by period and Qz; C: coverage ±1, ±2; D: the foil joins |
| `stats.csv` | every test × group × arm: n, runs, SD, robust SD with its interval, coverage, beyond 3, catastrophic share, error ratio |
| `numbers.json` | the same, and the calibration factor (`k_cal`) |

**Definitions.**
- **Split:** each real scan of at least 20 points is cut into two halves that overlap over 8 points. The
  overlap points go alternately to each half, and the second half is multiplied by 0.8, so the true factor is
  1.25.
- **Pull:** (fitted ln factor − ln 1.25) / its stated error.
- **Robust SD:** 1.4826 × MAD.
- **Catastrophic:** a miss beyond 5 × that split's error under today's budget (0.1 % for every arm).
- **Intervals:** 2000 bootstrap resamples of whole runs.
- **Periods:** named only. The vibration months are kept apart (owner, 2026-11-27).
- **Regenerate:** run the three private scripts on the owner's PC (7 min for the 29 files, 1 min to publish).
