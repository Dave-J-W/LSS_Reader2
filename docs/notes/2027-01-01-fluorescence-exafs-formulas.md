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
  and the 1.4826 × MAD scale the monitor rule uses.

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
