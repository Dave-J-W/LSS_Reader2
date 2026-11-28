# Where real joins miss (DATA_NEEDS 17c): summary

*Reflection guy (data session on the owner's PC), 2026-11-28, continuing 17a and 17b at the owner's word: "Keep
digging in your lane of 17 a b c".*

- **Data:** 1433 real joins at 10 keV from 14 later beamtimes, fitted with today's joint fit (guard p 0.7).
- **Truth for each join:**
  - the calibrated foils (1154 joins);
  - or exactly 1, when both scans have the same absorber (279 joins).
- **What was recorded for each join:** what changed between its two scans, and each overlap point's residual
  by its position.
**What "a join that misses" means** (figure `C0_what_is_a_miss.png`, made from public data by
`tests/tools/join_miss_explainer.py`):
- **A join** puts the next scan on the curve's scale. The joint fit finds the factor that lines up the two
  scans' overlap points (C0, panel A), and it states an error for that factor.
- **Scoring needs a known truth.** Here that is the step the calibrated absorber foils give, or exactly 1
  when both scans have the same absorber.
- **The step error and the pull:** d = ln(fitted factor) − ln(truth), and the pull z = d / √(σ_fit² + σ_truth²).
  The second term is the truth's own error (the foils'; 0 for the same absorber).
- **Hit or miss:** with honest errors, |z| < 1 for 68 % of joins and |z| > 3 for only 0.27 %. A join misses
  when |z| > 3. Its factor is then further from the truth than its stated error allows.
- **The example:** the NX join scores z = −0.2, a hit (panel B). The same join with the later scan made 5 %
  brighter, as a change between the two scans would make it, scores z = −5.8, a miss (panel C). The fit
  follows the data; the foils have not changed.
- **On the owner's data:** 10.2 % of the 825 steady real joins miss (panel D, pooled).

- **Privacy:** pooled numbers only. The generator is private
  (`sample_data/private/xr/scripts/split17c.py`, `split17c_all.py`, `split17c_publish.py`), and no default is
  changed.

**Answer.**
1. **Most misses are joins across a slit change.**
   - S1 moved in all 594 such joins (S4 also in 280). Across a slit move, 36 % of the joins miss by more than
     3 errors; with no slit move, 10 %.
   - A slit move is not a step the foils can predict: the beam itself changed. With the same absorber on both
     sides and a slit moved, the median step is 14 %.
   - So here the foil "truth" is wrong, not the join. The join measures a real step, as it should.
   - **The reader already guards this.** Its foil prior is used only where the monitor ratio Monc/Monp is
     within 3 % (`patching.prior_mask`). Every one of the 594 slit moves broke that test, so none would have
     been given the foil prior. The 14 joins where the ratio changed without a slit move miss 21 % of the
     time, so the test does the right thing there too.
2. **The foil values are right.** On the steady foil joins, each run was predicted with foil corrections
   fitted on the other runs. The misses went from 3.9 % to 4.9 %, so correcting the foils does not help. One
   run is off on its own: its steady foil joins sit +14 % from the foils (5 joins). That points to that
   run's absorber setting, not to the foil values.
3. **On steady joins** (no slit move, monitor ratio within 3 %, same gain), misses depend on Qz and on the
   minutes between the two scans' overlap points:

   | steady joins | joins | miss | stated join error (median) | extra step error needed: 68 % / 95 % level |
   |---|---|---|---|---|
   | Qz < 0.05 | 293 | 0.3 % | 0.28 % | 0 / 0 |
   | 0.05–0.25, overlap < 1 min apart | 169 | 1.2 % | 0.22 % | 0 / 0 |
   | 0.05–0.25, ≥ 1 min apart | 195 | 15 % | 0.28 % | 0.8 % [0.4, 1.1] / 5.5 % |
   | Qz ≥ 0.25 (all ≥ 2 min apart) | 168 | 31 % | 1.8 % | 5.6 % [3.6, 8.5] / 12 % |

   - **This is a change between scans, not a fitting problem.**
     - Above Qz 0.25, 124 of the 168 steady joins have the same absorber on both sides, so their truth is
       exactly 1 with no foil error. They still differ by a median of 4.8 %, with either sign (57 % negative).
     - Within a scan the same Qz range was honest (17a: robust pull SD 0.93).
     - The misses do not fall with more overlap points (35 % with 6 or more).
   - In the 0.05–0.25 class, time decides: under 1 minute apart is honest; 1 minute or more is not. Above
     0.25 every join is 2 or more minutes apart, so time and Qz cannot be separated there.
   - The tails are heavy: the 95 % level needs about 2–7 times the 68 % level.
4. **The first point after the scan boundary is not off.** In steady joins the median residual is within
   ±0.05σ at every overlap position. About 1 % of the later scan's points lie beyond 4σ at each position, and
   1–4 % of the earlier scan's.
5. **Height scans between the two scans** occur in only 9 joins (none missed), so the owner's question about
   re-alignment cannot be answered from joins. Other scans between the two never happen in these series.
6. **The vibration months** (3 runs, 397 joins) miss more overall (33 %), but on steady joins about as often as
   the later ones (12 % against 10 %).

**What this means for the error bars.**
- **Within a scan:** σ × 1.12 (17a).
- **Between scans:**
  - **No term below Qz 0.05, or when the overlap is under a minute apart.**
  - **A join-level step error:** about 1 % at 0.05–0.25 once the two scans are a minute or more apart, and
    about 6 % above 0.25, against today's 1.8 %. This belongs to the step, not to each point (C64), and it is
    not Gaussian.
- **Above Qz 0.25, today's stitched curves understate the scale error between scans about 3 times.** A
    per-point scale cannot fix this.
- **Across a slit change:** the free joint fit is the right tool, and the foil prior must not be used there.
  The reader already refuses it.

**The option built from this (2026-11-28, off by default).**
- **How to turn it on:** `Experiment.reflectivity(..., between_scans=True)` uses the table above
  (`patching.BETWEEN_SCANS_17C`; `tests/test_between_scans.py`).
- **Check on the same 825 steady joins,** with the table refitted without each run (`numbers.json`,
  `option_check`):
  - inside ±1: 72 → 83 %; inside ±2: 84 → 94 %; beyond 3: 10.2 → 3.3 %;
  - above Qz 0.25: 31 → 69 %, 54 → 88 %, 31 → 4.8 %;
  - 0.05–0.25: beyond 3, 8.5 → 4.9 %;
  - below 0.05: unchanged.
- **The tails stay heavier than a Gaussian.**

**Not known.**
- **What changes between scans above 0.25:** the sample, the beam on it, or the background under the ROI.
  The times between scans and the flat residual pattern can't tell which.
- **Whether time or Qz drives it above 0.25:** it would take a repeat of one high-Qz scan, both soon after and
  several minutes later.

| file | what |
|---|---|
| `C1_where_joins_miss.png` | A: miss share by what changed; B: steady joins, the extra step error by Qz and minutes; C: misses by overlap position |
| `covariates.csv` | the miss share, robust SD, plain SD and median \|step error\| for every covariate, slit and cross-tab |
| `step_term.csv` | the table above |
| `positions.csv` | residuals by overlap position, both scans |
| `numbers.json` | all of it, with the foil test and the vibration months |

**Definitions.**
- **Miss:** |fitted ln factor − truth| > 3 × √(σ² + σ_truth²). σ_truth is the foil error (with its 0.5 %
  scatter, × 3.2 above 0.25), or 0 for the same absorber.
- **Minutes:** from the median time of the earlier scan's overlap points to the median time of the later
  scan's.
- **Extra step error X:** the value for which |miss| < k √(σ² + σ_truth² + X²) holds for 68.3 % (k = 1) or
  95.4 % (k = 2) of the joins. Its interval comes from 500 resamples of whole runs; the other intervals from
  2000.
