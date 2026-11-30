# Fitbench phase 5: experiment types, each with its own series and win condition. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1, 2 and 3 run in
> parallel, each in its own new files; task 4 runs after them; the controller does task 5.

**Goal:** score what each experiment type really needs, which the page today lists as "not judged yet".
- **Burn test / time series:** the trend, that is, the rate of change over the series.
- **Detection limit:** detection power at low counts, and whether the stated p-values are calibrated.
- **EXAFS in fluorescence:** an energy scan across an absorption edge, judged by the edge step and χ(k).
- **XFNTR:** honest errors per point, from a pull for each point of the curve.

Single spectra are already judged by bias and coverage after calibration on the noise-free twin, which stands in
for the standard. That stays as it is.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 5 (experiment types) and section 9
(phase 5).

## Global constraints

- plain language; "excitation scatter";
- no local, account or interpreter paths in any committed file;
- standard library only in `fitbench/`;
- **committed result files and the committed tools' default outputs never change.** Every new output is a new
  file written only when asked (a new flag or stage).
- every engine is run through `xrf_tune.run_method` with the method ids the grid already uses. The new series
  only change the spectra, never the fit;
- never read the truth in a fit; the scorers may, since that is what they are for;
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, the second review to the backlog, then the backlog fixed.

---

### Task 1: The time series (burn test): a line that changes over time

**Files:** create `tests/tools/xrf_trend.py` and `tests/test_xrf_trend.py`.

1. **The conditions:** a `TrendCond` makes a series of spectra in time order. The line's photons follow
   N(t) = N₀·exp(−t/τ), with stated N₀ and τ, over a stated number of points. The excitation scatter stays the
   same along the series.
   - **Synthetic bench:** the shootout's conditions `smooth`, `hard` and `counts_300`, with τ equal to the
     series length and to 3× it. Use the condition's own spectrum maker, with the line scaled per point. Read
     `xrf_shootout.XCond` and `SeriesCond` to see how a series is built.
   - **Real blanks:** each time point is a fresh thinning of the blank, with the line injected at N(t). Use
     `xrf_blanks.BlankCond`'s machinery.
2. **The scorer:** fit ln(estimate) against t by weighted least squares, with weights from each point's stated
   error. Points without a number, or with estimate ≤ 0, are left out and counted.
   - Report per condition and method:
     - n series, failed points;
     - the rate's relative bias (fitted 1/τ over true 1/τ, minus 1), and its SD over series;
     - the pull of the rate: (fitted − true) / the fit's stated SE. A pull SD near 1 means honest errors.
   - Also fit a straight line in t, a model-free check: the slope's sign and size must agree with the
     exponential's.
3. **The CLI:** `python tests/tools/xrf_trend.py --out OUT --bench synthetic|blanks --methods ... --replicates
   N --jobs J`. It writes `trend_scores.csv`, `conditions.csv` and `log.txt`.
   - It goes through `xrf_tune.run_method`, so every grid id works.
   - It follows the committed seed rules, with its own seed stream: a fixed offset, documented.
4. **Tests:**
   - a noise-free series gives the true rate;
   - the rate pull SD of `window` on an easy condition is near 1 over 50 series;
   - the outputs are deterministic;
   - no committed file changes.

### Task 2: The detection limit: detection power and calibrated p-values

**Files:** create `tests/tools/xrf_detect.py` and `tests/test_xrf_detect.py`.

1. **From each method's estimates and errors:**
   - **Under no line** (the blanks bench's bare blanks, and on the synthetic bench the excitation scatter with no
     line), take z = estimate / error.
   - **The stated p-value** is 1 − Φ(z), one-sided.
   - **Calibration:** the fraction of blank spectra with p < 0.05 and with p < 0.01, against 0.05 and 0.01.
     Report both, and the Kolmogorov–Smirnov distance of the p-values from uniform.
   - **Detection power** at line photons 10, 30, 100 and 300 on each blank (the weakest lines), two ways:
     - at the stated threshold (z > 1.645);
     - at the threshold the blanks give an actual 5 % false alarm (the empirical 95th percentile of z on that
       blank).
     - The second is the fair comparison when a method's p-values are not calibrated.
   - **Refusals and failures are non-detections** (spec section 5): never dropped.
2. **The CLI:** `python tests/tools/xrf_detect.py --out OUT --bench synthetic|blanks --methods ... --replicates
   N --jobs J`. It writes `detect_scores.csv` (one row per condition and method), `conditions.csv` and
   `log.txt`, through `xrf_tune.run_method`, with its own seed stream.
   - Read `xrf_blanks.py` for how blanks and lines are drawn, and reuse them.
3. **Tests:**
   - a method with honest Gaussian errors on pure noise gives calibrated p-values (a stub method returning
     N(0, 1) estimates with error 1);
   - detection power rises with photons;
   - a refusal counts as a non-detection;
   - determinism.

### Task 3: EXAFS in fluorescence: an energy scan across an absorption edge

**Files:** create `tests/tools/xrf_exafs.py` and `tests/test_xrf_exafs.py`.

1. **The truth:** a scan of incident energies E across the target's K edge, from 150 eV below to 600 eV above,
   about 80 points.
   - The line's photons follow N(E) = N₀·μ(E)/μ_above.
   - μ(E) = a pre-edge line, plus an arctangent edge step, plus χ(k): a sum of two damped sines in
     k = √(2m(E − E₀))/ħ, with stated amplitudes and distances. The result is plainly synthetic, stated as such.
   - The excitation scatter moves with E: its elastic and Compton lines sit at each point's beam energy. Use
     `mca_more`'s spectrum maker with the beam energy per point.
   - Targets: Cu K (8.98 keV edge) and Zn K (9.66 keV), at N₀ = 300, 1000 and 3000 photons above the edge.
2. **The scorer** applies the same normalisation to every method's estimates:
   - pre-edge and post-edge lines;
   - the edge step;
   - χ(E), converted to k, weighted by k².
   - Report:
     - the edge step's relative bias and SD over replicates;
     - the RMS of χ(k)·k² against the truth over k 3–10 Å⁻¹, against the RMS of a noise-free run;
     - the noise in χ(k) (its SD over replicates);
     - failed points.
3. **The CLI:** `python tests/tools/xrf_exafs.py --out OUT --methods ... --replicates N --jobs J`. It writes
   `exafs_scores.csv`, `conditions.csv` and `log.txt`, through `xrf_tune.run_method`, with its own seed stream.
   This is the synthetic bench only, since there are no real scans across an edge.
4. **Tests:**
   - the truth's μ(E) has the stated step;
   - a noise-free scan normalised by the scorer returns the true χ(k) within 1 %;
   - the excitation scatter's elastic peak sits at each point's beam energy;
   - determinism.

### Task 4: XFNTR pulls per point, and the paired page for the new types (after 1–3)

**Files:** `fitbench/paired.py`, `fitbench/experiments.py`, `fitbench/grid.py`, `fitbench/runs.py`,
`tests/test_fitbench_paired.py`, `tests/tools/xrf_tune.py` (a `types` stage only).

1. **XFNTR:** with `--robust`, `xrf_shootout.py` writes `series_robust.csv`, a new file. For each curve and
   method it holds the pull SD of the strong points after the free scale, and its robust version.
   `series_scores.csv` is unchanged. Paired then scores "honest errors per point".
2. **Paired reads `trend_scores.csv`, `detect_scores.csv` and `exafs_scores.csv`.**
   - The types' scores change in `fitbench/experiments.py`:
     - time series: rate bias, rate precision, rate pull SD and failures;
     - detection limit: false alarm at the stated 5 %, power at the empirical 5 % threshold, calibration;
     - EXAFS: edge-step bias, χ(k) RMS, χ noise and failures.
   - Each score gets its direction and a standard error, as for the others.
3. **Grid:** a stage `types` in `xrf_tune.py` runs the three new tools for the grid's bases and their
   one-factor changes. Larch fitting each spectrum alone and Sherpa's statistic changes run where they ran
   before, so Sherpa runs in its own environment.
   - Add the run entries.
   - Keep the replicate counts modest. EXAFS: 20 scans of 80 points.
4. **Tests** for each new score's direction and SE, and for the page rendering from fixtures.

### Task 5: Run, check, record (controller)

- [ ] Run the types grid on both benches, then the page and the note.
- [ ] Check-quick (the committed runs still reproduce).
- [ ] The reviews, the backlog, the PR.
