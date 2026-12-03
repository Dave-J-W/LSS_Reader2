# Where real joins miss (DATA_NEEDS 17c): summary

*Reflection guy (data session on the owner's PC), 2026-11-28. The owner asked to "keep digging in your lane of
17 a b c", then: "What is a 'join that misses'? Explain with a figure", and "In the figures show me patches without
absorber changes first, then make your weaker absorber argument in another figure."*

- **Data:** real joins at 10 keV from the later beamtimes, fitted with today's joint fit (guard p 0.7).
- **Two kinds of truth**, kept apart:
  - **the same absorber on both scans** (279 joins): the true factor is exactly 1. This is the clean test, and it
    comes first.
  - **across an absorber change** (1154 joins): the truth is the step the calibrated foils predict. This is
    the weaker test (below).
- **Privacy:** pooled numbers only. The generator is private (`sample_data/private/xr/scripts/split17c.py`,
  `split17c_all.py`, `split17c_publish.py`; `TRUTH=same` or `TRUTH=foils`). No default is changed.

## What "a join that misses" means (C0)

`C0_what_is_a_miss.png`, made from public data by `tests/tools/join_miss_explainer.py`.
- **A join** puts the next scan on the curve's scale. The joint fit finds the factor that lines up the two
  scans' overlap points, and it states an error for that factor (C0, panel A: a released join from before
  2019, `released_join.csv`).
- **With the same absorber on both scans nothing should change the scale,** so the true factor is 1.
- **The step error and the pull:** d = ln(fitted factor), and the pull z = d / σ_fit.
- **Hit or miss:** with honest errors, |z| < 1 for 68 % of joins and |z| > 3 for only 0.27 %. A join misses
  when |z| > 3.
- **The example:**
  - the released join scores z = +0.8, a hit (B);
  - the same join with the later scan made 5 % brighter, as a change between the two scans would make it,
    scores z = −4.4, a miss (C).
- **On the owner's data:** 38 % of the 153 steady same-absorber joins miss (D).

## The clean test: the same absorber on both scans (C1)

`C1_same_absorber_joins.png`: 279 joins, 10 beamtimes.
- **Across a slit change, 66 % miss.** All 125 of those joins also broke the monitor-ratio test. The beam
  itself changed, and the join measures that step, as it should; truth 1 is not the truth there.
- **When steady (no slit moved, Monc/Monp within 3 %), 38 % miss** [20, 64 % by runs] (153 joins):

  | steady, same absorber | joins (runs) | miss | stated join error | extra step error needed: 68 % / 95 % level |
  |---|---|---|---|---|
  | Qz 0.05–0.25, ≥ 1 min apart | 29 (3) | 48 % | 0.27 % | 0.84 % [0.47, 3.1] / 8.7 % |
  | Qz ≥ 0.25 (all ≥ 2 min apart) | 124 (9) | 35 % | 1.8 % | 5.8 % [3.4, 8.6] / 12 % |

- **No same-absorber join falls below Qz 0.05, or under a minute apart.** Those classes can only be scored
  against the foils.
- **The between-scan option on these joins** (`between_scans=True`, table refitted without each run; numbers
  in `numbers_same.json`, `option_check`):
  - inside ±1: 27 → 67 %;
  - inside ±2: 47 → 87 %;
  - beyond 3: 38 → 7.8 % (above 0.25: 35 → 5.6 %).
- **The first point after the scan boundary is not off** (panel C).

## The weaker test: across an absorber change, against the foils (C0b, C2)

**How certain are the foils?** `C0b_scored_against_the_foils.png`, panel C.
- **Where the numbers come from:** six foil thicknesses fitted to the steps at shared Qz of the owner's own
  joins (409 clean joins of one year at 10 keV; `docs/handoff_out/03-answer/ABSORBER_RATIOS.md`,
  `lss_core.absorbers`).
- **Each foil** is known to 0.1–0.5 µm from the fit, and its run-to-run spread is 0.5–1.3 µm. One µm of Al is
  0.71 % in transmission, so that is 0.4–0.9 %.
- **A step between two settings** is stated as the run-to-run spreads of the foils that differ, ⊕ 0.5 % for
  the scatter of one step: about 0.6–1.2 %. Above Qz 0.25 that is × 3.2.
- **Tested by predicting runs left out:** ±0.6 % (68 %) and ±1.6 % (95 %) below Qz 0.25, and ±3.0 % (68 %)
  above it.
- **So "calibrated" means fitted on the same kind of joins they now score.** That is not an independent
  test, and the × 3.2 above 0.25 was set from the same scatter this study measures.

**Results** (`C2_foil_joins.png`, 1154 joins, 14 beamtimes):
- **Across a slit change, 28 % miss; when steady, 3.9 %.**
- **That looks much better than the same-absorber test (38 %), but the comparison is not like for like:**
  - most steady foil joins sit below Qz 0.25, where joins are honest;
  - above it, the foils' error is scaled × 3.2.
- **Like for like** (C0b, panel D), the extra step error needed is the same with or without an absorber
  change: 0.82 against 0.84 % (0.05–0.25, a minute or more apart), and 5.6 against 5.8 % (above 0.25).
  - So the foils are not the cause.
  - Fewer foil joins miss above 0.25 (18 % against 35 %) only because the foils' error absorbs part of the
    step.
- **The foil values themselves are right:** leave-one-run-out corrections do not reduce the misses (3.9 →
  4.9 %). One run's steady foil joins sit +14 % off (5 joins).
- **Only the foil joins cover low Qz and short gaps:**
  - honest below Qz 0.05 (0.3 % miss, 293 joins);
  - honest at 0.05–0.25 under a minute apart (1.2 %, 169 joins).
- **The between-scan option on the foil joins:** beyond 3 errors, 3.9 → 2.2 %; above 0.25, 18 → 2.3 %.

## Where the table of `between_scans=True` comes from

`patching.BETWEEN_SCANS_17C` was fitted on all 825 steady joins, both kinds together:
- none below 0.05;
- 0.8 % at 0.05–0.25 from a minute apart;
- 5.6 % above 0.25.

The clean test alone gives the same values (0.84 % and 5.8 %), so the table stands. Its 0.05–0.25 entry rests
mostly on foil joins (166 against 29 same-absorber joins, 3 runs).

## Did the sample move between the scans? (#375, 2026-12-03)

*Main man.* The people who ran the later beamtimes moved the sample sideways between scans, so that the beam
met a fresh spot. The scans' `#P` headers record it. A join counts as **moved** when Sample_X or Tilt changed by
more than 1e-3 (mm, degrees) between its two scans (`joinchecks.sample_moves`). Sample_H does not count: the
diffractometer moves it with the angle at every join. The same 825 steady joins, split:

| Qz of the later scan | sample | joins | runs | miss % (95 %) | X 68 % (95 %) | X 95 % | median σ | median minutes |
|---|---|---|---|---|---|---|---|---|
| < 0.05 | not moved | 293 | 13 | 0.3 (0–1.3) | 0 | 0 | 0.28 % | 0.6 |
| 0.05–0.25, < 1 min | not moved | 169 | 11 | 1.2 (0–3.1) | 0 | 0 | 0.22 % | 0.75 |
| 0.05–0.25, ≥ 1 min | **moved** | 113 | 7 | **24 (14–34)** | **0.94 % (0.43–1.52)** | 7.8 % | 0.31 % | 1.7 |
| 0.05–0.25, ≥ 1 min | not moved | 82 | 7 | 2.4 (0–5.4) | 0.48 % (0–1.21) | 0.68 % | 0.26 % | 1.6 |
| ≥ 0.25 | **moved** | 160 | 10 | **32 (19–58)** | **6.9 % (4.2–9.1)** | 12 % | 1.8 % | 3.2 |
| ≥ 0.25 | not moved | 8 | 1 | 0 of 8 | – | – | – | – |

- **The misses are where the sample moved.** 273 of the 825 joins moved (12 of 14 runs; Sample_X only, median
  2 mm; Tilt never). Every one is at Qz ≥ 0.05 a minute or more apart: the move takes time. Below that, nothing
  moved and nothing misses.
- **Not a matter of minutes:** at 0.05–0.25, a minute or more apart, the moved and the unmoved joins are as far
  apart in time (median 1.7 and 1.6 min) and as precise (0.31 % and 0.26 %). Yet 24 % of the moved joins miss,
  against 2.4 % of the unmoved. Within the 12 runs that have both, the shares are the same (24 % and 2.7 %).
- **The tails are the moved joins':** their 95 % step is 8 × their 68 % step at 0.05–0.25 (7.8 % against 0.94 %).
  The unmoved joins' 95 % step is 0.68 %, the tail of a Gaussian.
- **Above 0.25 almost every join moved** (160 of 168). The 8 unmoved, from one run, all hit. So above 0.25, the
  split cannot tell a spot change from the high-Qz conditions.
- **What it means:** the between-scan step is mostly a **spot-to-spot** step. The beam meets a fresh spot whose
  level differs, and the foils' ratio, made for one spot, misses it. The overlap fit measures that level change,
  so the patched curve has the later spot's level. What is uncertain is which spot's level the curve stands for.
  Until 2026-12-03 the table of `between_scans=True` (0.8 % and 5.6 %) applied it at every join of its Qz and
  minutes, moved or not. **Since then it depends on the move** (owner, #375; `patching.BETWEEN_SCANS_SPLIT`):
  moved, 0.94 % at 0.05–0.25 and 6.9 % above 0.25; not moved, none below 0.25 and 5.6 % above, since only 8
  unmoved joins exist there. A file whose headers do not give Sample_X or Tilt counts as moved. **Later the same
  day the moved joins were split by the slope check** (`../slopes/summary.md`, C103): moved with a changed slope
  3.3 % and 12 %, moved otherwise 0.80 % and 5.6 %.
- **Figure and numbers:** `C3_sample_moved.png`, `step_term_moved.csv`, `numbers_moved.json`. The generator is private
  (`split17c_moved.py`, `split17c_moved_all.py`, `split17c_moved_publish.py`).

## Not known
- **What changes between scans above 0.25:** the sample, the beam on it, or the background under the ROI.
  The weak-signal part is in `../causes/`. Almost all those joins moved the sample (#375, above).
- **Whether time or Qz drives it above 0.25:** every join there is 2 or more minutes apart.
- **Whether unmoved joins above 0.25 need a step:** only 8 such joins, all in one run.

| file | what |
|---|---|
| `C0_what_is_a_miss.png` | the definition, on a released same-absorber join, and the pulls of the steady same-absorber joins |
| `C0b_scored_against_the_foils.png` | the weaker test: a public NX join scored against the foils, how certain the foils are, and like for like against the same-absorber joins |
| `C1_same_absorber_joins.png` | the clean test: which same-absorber joins miss, the extra error needed, misses by overlap position |
| `C2_foil_joins.png` | the same panels for the joins across an absorber change |
| `released_join.csv` | the released join's two scans (Qz, R, σ), released for figures (owner, 2026-11-25) |
| `pull_hist.csv` | pooled pull counts: steady same absorber, steady foils, steady all, slit or monitor changed |
| `C3_sample_moved.png`, `step_term_moved.csv`, `numbers_moved.json` | the steady joins split by whether the sample moved (#375) |
| `coverage_moved.csv` | the share of steady joins inside 1 and 2 error bars as the extra step error X grows, by Qz class, moved or not (pooled; drawn in Help, Error contributions, "Between scans") |
| `covariance_example.csv` | a synthetic four-scan patch's Σ in two parts, stitch and between_scan (`tests/tools/between_scans_example.py`) |
| `*_same.*`, `*_foils.*` | covariates, step terms, positions and numbers for each kind of truth; unsuffixed: all joins together (and `option_check`) |

**Definitions.**
- **Steady:** no S0–S4 slit blade moved between the two scans' headers, Monc/Monp across the join within 3 %,
  and the same monitor gain.
- **Minutes:** from the median time of the earlier scan's overlap points to that of the later scan's.
- **Extra step error X:** the value for which |d| < k √(σ² + σ_truth² + X²) for 68.3 % (k = 1) or 95.4 % (k = 2)
  of the joins.
- **Intervals:** 2000 resamples of whole runs (X: 500).
