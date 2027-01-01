# Fluorescence's and EXAFS's own formulas in the derivation (2027-01-01, #960 item 5)

## The request

#960 item 5: "One experiment at a time, each with a test tying its formula to its numbers." After the first wave (Line
cuts, GIXOS and the diffuse track, GISAXS, Reflectivity; `docs/notes/2027-01-01-experiment-formulas.md`), this
wave writes the two experiments of the Vortex spectra: EXAFS, then Fluorescence (XFNTR). The owner's words for #960:
"auto-generated latex and other provenance metadata that fully explain the mathematical operations performed on the
data". No number in any data file changes: the formulas are written down, and no reduction changes.

## How it is built

- **Registered as the first wave's are**, keyed (experiment, step) in `lss_core.derivation.MATH`, functions of a
  `Context`; `DONE` lists the experiments written.
- **`Context.monitor_rule`** (new) carries the monitor rule as the reduction took it (`Provenance.monitor_rule`,
  File › Export…'s record). The Monitor rule steps read it first, then the recipe's call (Fluorescence's
  `monitor_doubt`; EXAFS's `monitor_doubt`, `monc_level`, `drift_cut` and `witness_sigma`), then the defaults.
- **The recipe's calls** `exafs` and `fluorescence` are read by name, with Experiment's defaults and, for EXAFS, those
  of `lss_core.exafs.exafs`, which `Experiment.exafs` hands its keywords to (`tests/test_derivation.py` checks them
  against the signatures; an "as coded" test, extended for this).
- **`exafs.fitted`'s record** (reduction 'Experiment.exafs, fitted') now goes to EXAFS (`EXPERIMENT_OF`). Before,
  its derivation had no EXAFS step and ran the whole Vortex chain (Divisor, Normalise, Window sum, Slow points out),
  which EXAFS's own loop does not take in that form.
- **Sources** (`Math.refs`): Rousseeuw and Leroy's *Robust Regression and Outlier Detection* for the Theil-Sen line
  and the 1.4826 × MAD scale the monitor rule uses; Cash (ApJ 228, 939, 1979) for the Poisson likelihood of the line
  fits; Reed and Ware (J. Phys. E 5, 582, 1972) for the Si escape fraction Fit lines strips. Each is already cited
  in the code (`monitordoubt`'s 1.4826, `peaks._poisson_step`, `fluorescence.si_escape_fraction`).

## EXAFS (`Experiment.exafs`: `lss_core.exafs.exafs`, `exafs.fitted`)

The Vortex chain stops after 'Read the spectra'; EXAFS's own per-point loop does the rest.

- **Beam off or slow:** a point is left out where its block's monitor M ≤ 0, or M / t_real < 2000 s⁻¹
  (`min_monitor_cps`; 0 with the SDD/Vortex tab's slow points kept). The file's monitor is read whatever is divided
  by. A point whose real time is not known is never slow.
- **Absorbers at the point:** A_p = 1 / T(n_s, E_p) at the point's own #Energy (the default 'point'); 1 / T(n_s,
  E_s) at the scan's #W with `absorbers='scan'`; a^n for a factor given; 1 with the absorbers kept in or n = 0.
- **μ at the point:** IF = N ρ A_p, N the raw counts in the window (clipped to the spectrum), ρ real/live (always
  applied); I0 = M / g_s (Monc over its gain), M / φ_p (per photon at the point's energy), Monp / g, t_real or 1;
  μ = IF / I0; σ_μ = √(max(N, 1) (ρ A)² + (IF u)²) / I0, u = u_M (budget), 1/√D (legacy), 0 over the real time or
  nothing; N alone with an empty window's error zero. Fitted (`exafs.fitted`): μ = â A_p / A_s (× φ / g per photon),
  â Fit lines' area on the scan's spectra normalised as Fluorescence's, σ the fit's times the same factors; a point
  with no count in the window 0 with σ = ρ A / I0.
- **Monitor rule:** `monitordoubt`'s tests at the level (default 1), as EXAFS's judge feeds them: x the beam energy;
  r = M / t_real, w the elastic (the raw counts within E_p ± 0.15 keV, times ρ A over M / g_s), Monp's rate and
  Monc/Monp from the SPEC columns where the scan has Monp; d_k(v) = ln v_k less the Theil-Sen line through 5
  neighbours each side; σ_w = max(1.4826 MAD, 0.005) over every point, σ_q likewise (0.002). Level 1: [d(r) ≤ −0.05
  and |d(w)| > 4 σ_w], [|d(q)| ≥ max(0.03, 4 σ_q) and the detector confirms, V = +1], or the detector empty. Level 2
  leaves out a ratio step unless the detector vetoes it, and adds the beam, glitch and spike tests, a drift over 10 % (the witness off the Theil-Sen line of its side of the
  edge; the edge region, −20 to +50 eV, judged by the step only) and the ratio's drift unless vetoed; level 3 every
  Monc drop and the strict cuts. The derivation writes the clauses of the level recorded, with its thresholds.
- **Scans merged:** the rows sorted by energy, each joining the group whose first energy it is within 0.1 eV of;
  I0 and IF summed, μ = Σ IF / Σ I0, E = Σ I0 E / Σ I0, σ_μ = √Σ (I0 σ_μ)² / Σ I0. Applied where the rows hold several
  scans (File › Export… merges them; `save` refuses several unmerged).
- **Athena/Larch file:** the rows printed `%.3f %.6g %.6g %.6g %.4g`, after '#' header lines and the column line.

**Checked on synthetic energy scans (measured):** two scans of 36 points across 6.06-6.68 keV (`_escan` in the test
file: a line, the elastic, Poisson counts, absorber 1, Monc and Monp columns; scan 1's Monc 12 % low at two points
and slow at one, scan 2's block with no monitor at one).

- **μ at the point (I80).** At level 0, every row's I0, IF, μ and σ_μ are the formulas of the raw counts, the real
  over live time, 1 / T(1, E_p), the block's Monc and the scan's gain (2.5 here), to 1e-12 (measured: exact). The
  two points left out are the slow one and the one with no monitor.
- **The rule (I81).** The deviations and scatters recomputed from the points' own numbers equal the rule's to 1e-12
  (measured: to rounding). Exactly the two points where Monc read low are left out (by the step); the kept rows are
  level 0's without them.
- **The merge and the file (I82).** Each merged row is the closed form, to 1e-12 (measured: to rounding); the file
  holds the rows to their printed digits.

**Where the code differs from its words (read; the default level measured):**

- **The default level is 1, not 2.** `lss_core.exafs`' docstring ("2 the step and a drift over 10 %, the default")
  and `exafs.exafs`' ("2 and drifts, the default") say level 2. The code's default is the settings' level,
  `monitordoubt.LEVEL` = 1 (the owner's choice of 2026-12-15; `exafs.MONC_LEVEL`'s comment says so). Measured: a
  call without `monc_level` cuts at level 1 and says "level 1, steps" in its notes.
- **The rule is more than the chain's words.** The chain says "the elastic witness, a step at a Monc drop, a drift
  on each side of the edge". Since #601 EXAFS's judge also takes Monc/Monp (the ratio step, confirmed by the
  witness, at level 1; its drift and the beam at 2 and 3), the glitches across scans, the spike and the empty
  detector. The words are short, not wrong.
- **The merge groups by the group's first energy.** `ExafsResult.merge` says "rows of different scans within
  `tol_ev` added". The code joins a row to the group whose first (lowest) energy it is within 0.1 eV of, so rows
  each within 0.1 eV of the next but spanning more are split; a scan's own points merge too (the notes say so). The
  energy is the I0-weighted mean, which it does not say. Its "mu's error from the summed counts and monitors" is
  each row's μ error carried, √Σ (I0 σ_μ)² / Σ I0: each row's monitor term adds in quadrature, not once on the sum.
- **`exafs.fitted`'s record went to no experiment** (above); fixed in the derivation only.

## Fluorescence (XFNTR) (`Experiment.fluorescence`, `FluorescenceResult.fit_lines`, `.fit_elements`, `.merge`)

The whole Vortex chain comes first (the spectra normalised, the window sums); then the experiment's own steps.

- **Monitor rule:** only where `monitor_doubt` is given (the recipe's keyword, or the rule's record). The tests of
  EXAFS's step, with Fluorescence's inputs: `monitordoubt.scan_doubt` per scan of 3 points or more, x the scan's
  axis (an escan's energy, an hklscan's moving index, an ascan's first motor, else the point), r = Monc / Seconds
  and Monp's rate and Monc/Monp from the SPEC columns, the witness the normalised spectrum summed over the beam
  energy ± 0.15 keV; points whose Monc counted below 2000/s are off (left out at level 1 and up, judging nothing);
  σ_w over the points outside R (runs of 30 % or more off their line); a scan's witness drift is not judged, the
  single-spectrum scans' is (as one series, cut at hardware changes). At level 1 or more the rule's off test replaces
  the chain's Slow points out.
- **Fit lines:** the spectra stripped of their Si escape (Reed and Ware's fraction at E + 1.740 keV, times the
  scan's escape scale), or left, or the escape's template fitted; the line's centre and FWHM from the series' sum by
  weighted least squares (Y = Σ y', Σ² = Σ σ'²) and held at every point; each point's heights and background by the
  Poisson likelihood (the score Σ A (y' − μ)/(k max(μ, k/10)) = 0, iterated least squares; k the spectrum's count
  scale), or by least squares on σ' with `poisson=False`; I = h U(w)/Δ, σ_I from (Aᵀ S⁻² A)⁻¹. The branches are in
  words: the check of the sum's line and the fallback at the detector's width (where that misfits the sum, each
  point's error × √(χ²/ν) where above 1: the 'scaled' fallback), the error scale, the pile-up factor, the preset's
  one engine.
- **Per-element fits:** each element's line at each point minimises the Cash statistic of its stripped counts in
  its own count scale (k times the Xspress3's dead-time factor) plus the 15 eV pulls on the centre and FWHM toward
  the sum's fit there; the model the rung's (a Gaussian; with the default rung 3 its tail and step held at their fits
  on the element's own series sum; the scatter held where the scan crosses an edge) on a straight background; the
  covariance the Fisher information plus the pull's; the row the elements' areas added over the channel width, σ in
  quadrature with the held background's part. Applied to the rows where the recipe makes the elements
  (`elements=True`, through the one engine); else the rows are the sum's, and the formula is that of the layout's
  companion files.
- **Repeats merged:** `merge_rows`' pairwise arithmetic, written in closed form (I85).

**Checked on synthetic data (measured):** the energy scan above for the rule; the 7-element scan of
`synthetic.elements_scan` (12 points, Poisson counts) for the rest.

- **The rule (I81).** The deviations equal the rule's (measured: equal to 3.5e-18); exactly the two low-Monc points
  and the slow one are left out, and the rows kept are the others'.
- **Fit lines (I83).** The held shape is the weighted least-squares optimum of the stripped sum (the Gauss-Newton
  step from it 3.4e-10 of the errors), its errors the covariance's (1.6e-15); at each point the Poisson score is zero
  (the step left 1.4e-10 of the errors), the height's error is the covariance's at the fitted model (3e-15), and the
  rows are the areas over the channel width (exact). The strip was written from Reed and Ware's formula, not the
  code's.
- **Per-element fits (I84).** At each of the 84 fits the Fisher-scoring step on the penalised Cash statistic is at
  most 3.8e-4 of the errors (least_squares stops there), the area error is the formula's (8e-13), and the rows are
  the areas added (exact), under the default rung 3 too.
- **The merge (I85).** Fit lines' rows merged in pairs: the closed form to 2e-16, the jitter up to 13 % of σ².

**Where the code differs from its words (read; measured where said):**

- **Fit lines' sum is least squares, not Poisson.** `fit_line_series` says "The reader's fit: Poisson likelihood ...,
  the line's position and width fitted on the sum of the series". Only each point's heights and background are
  Poisson: the sum's shape is weighted least squares on Σ = √Σ σ'² (`peaks.fit`, curve_fit). Measured: the held
  shape is that optimum to 3.4e-10 of its errors.
- **The Poisson condition holds where the model is above a tenth of a count.** `peaks._poisson_step` says that "at
  convergence Σ (y/μ − 1) ∂μ/∂a = 0, the Poisson condition". The code's variance is k max(μ, k/10), so where the
  model is below a tenth of a count the weight is held there, and the condition is not the likelihood's in those
  channels. The derivation writes the code's condition.
- **Stripped counts go below zero, and the Cash statistic takes them so.** The strip takes f y(E + 1.740) off every
  channel, so channels with no counts of their own go below zero (measured: a median 11 of 101 channels in each
  element's window of the 7-element scan). Fit lines fits them as they are. The per-element fits' "Cash statistic"
  (the module's words) takes n⁺ = max(n, 0) in its logarithm, so such a channel costs 2(μ − n). A gradient written
  with n, as the words read, misses the optimum by about 0.01 of an error (measured: 1.3e-2, against 3.8e-4 with n⁺).
- **The level table leaves out the off test.** `monitordoubt`'s table says level 1 leaves out "empty; step; a ratio
  step the detector confirms". `Doubt.out` also leaves out the off points (Monc below 2000/s) at level 1 and up, which
  the scan and series judges mark; the text under `scan_doubt` says so, the table does not.
- **"By central differences" is one-sided at the ends.** `merge_rows` takes d ln I/dQz by `numpy.gradient`: central
  in the curve's interior, one-sided at its two ends. A weight y/σ² is negative for a negative value (a fitted
  area below zero), and such a row is still "usable" (read; not met on these data).
