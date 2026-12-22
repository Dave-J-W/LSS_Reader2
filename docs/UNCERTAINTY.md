# The uncertainty account: every error term of every reduction flow

The owner, 2026-12-08: "A fair accounting of all the uncertainty calculations in all of the experiment reduction
flows is useful, and good to keep updated. It could allow us to forgo some studies until later, and focus on the
most important issues." (`docs/notes/2026-12-08-uncertainty-account.md`, #513)

**How to read it.** One table per flow. A row is one source of uncertainty: how the reader computes it, whether it
is in the error bar, its size where it has been measured (with the source), what checks it, and its status:

- **exact**: propagated as the arithmetic requires, checked by a test or an invariant (I-numbers:
  `docs/physics_notes.md`);
- **calibrated**: an empirical model measured on real data, with its range;
- **approximate**: a stated approximation of known size;
- **gap**: missing or wrong, with its issue or P-number (`docs/PHYSICS_ISSUES.md`);
- **unmeasured**: its size is not known;
- **shift**: a systematic shift or blur of the x axis, reported beside the error bars, not in them.

**How it stays current.** A commit that changes an error term changes its row here (AGENTS.md rule 11). Every size
is quoted from the study, issue or P-number cited. Nothing here was measured anew: this first version is reading
only (2026-12-08). The program shows the first two flows with live example numbers in Help > Error contributions
(`errorwindow.py`: `ROWS`, `GID_ROWS`; the split itself is `lss_core/error_budget.py`).

**Method.** First-order propagation of variances and covariances, JCGM 100:2008 (the GUM) §5.2
(<https://www.bipm.org/en/doi/10.59161/JCGM100-2008E>), as `lss_core/errors.py` and
`docs/reports/error_propagation.md` set out. Scale-factor covariances follow D'Agostini, Nucl. Instrum. Meth. A 346
(1994) 306 (<https://doi.org/10.1016/0168-9002(94)90719-6>), `lss_core/uncertainty.py`. Intervals bounded at zero
follow Feldman and Cousins, Phys. Rev. D 57 (1998) 3873 (<https://doi.org/10.1103/PhysRevD.57.3873>).

## 1. Shared by every flow that counts photons

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| Counting, PILATUS3 pixel | Poisson on the counts the counter saw: FF·g·√n on the rate-corrected counts, not √stored (#388, P49) | yes | √N; √stored was low by ×1.04 at 1e5 cps, ×1.33 at 1e6 (P49) | I3, I4 | exact; the dispersion form awaits DATA_NEEDS 33 |
| Counting, MCA channel | √N × real/live / M (`lss_core/fitcore/fluorescence.py`) | yes | √N | I22, I32 | exact |
| Monitor `Monc` | budget model (the default): one amplitude per frame, value · u_M with u_M = 0.04 %, Gaussian (owner, 2026-11-17; `lss_core/errors.py`). Legacy: I²/M³ per pixel (P2, P3) | yes, once per frame | 0.04 % per frame: below a point's counting error up to about 6 × 10⁶ counts | I15, I16 | calibrated (the SR570 + V2F electronics; Student t and counting forms are options) |
| Monitor dark offset | not subtracted | no | 0.03–0.12 % of typical monitor counts (P21) | — | gap (P21, open) |
| Monitor gain (SR570 sensitivity) | an option (F52), off by default; patches measure the scale instead | no | the gain changes up to 50× within a file (P26) | — | approximate: matters only across a gain change that no patch spans |
| Absorbers | no error of their own (owner, 2026-11-17): a patch measures the scale between scans; the calibrated foils are its prior | through the patch | nominal factors off by 13–24 % per step where frames are combined on them (P28) | I17 | calibrated in a patch; approximate elsewhere (P28) |
| Dead time, MCA | × real/live per spectrum | no | — | — | approximate: the live-time clock taken as exact |
| Pile-up, MCA | an option of Fit lines, on by default for the seven-element Xspress3X's files since the owner's answer of 2026-12-14 (#421): each element's line × e^(τ r), τ 0.85 ± 0.12 µs measured on the seven-element Xspress3X (#631; the error is the spread of τ between scans and beamtimes, the owner's answer on #421 of 2026-12-16, ± 0.10 before), only for that detector's files unless a τ is typed (`lss_core/pileup.py`, `correction`, `PILEUP_DEFAULT`). Off: not corrected | no: the factor's error r F σ_τ is the same for every point at once (from one τ), so it is kept apart, in `_flu_pileup.txt`, as the width's (#420) | the loss itself: 8 % at 0.1 Mcps per element, 23 % at 0.3, about half at 0.8 (#631, s60, s61, s66). The factor's error, relative (r σ_τ): 1.2 % at 0.1 Mcps, 3.6 % at 0.3, 9.6 % at 0.8 (1, 3 and 8 % with ± 0.10) | `tests/test_pileup_correction.py` (synthetic, a known loss); `tests/test_private_pileup_correction.py` (real: the scatter's step at the edge left −0.11 ± 0.09 µs on 10 scans, private card s67) | on by default for the seven-element Xspress3X's files (the owner, #421, 2026-12-14); other detectors uncorrected until a busy scan of each is measured (a typed τ allowed): gap there |
| Pile-up, MCA: each busy scan's own τ (the per-scan check) | a readout beside the correction, never applied: τ from how the elements' ln(line area) part as their rates differ, each share held within blocks of 3 busy points (#421, s68), the rates' counting noise taken out (#727), and on the seven-element Xspress3X with point times the footprint's drift around the ring fitted with it (#728; `lss_core.pileup.scan_tau`) | its own error, shown with it: the larger of the fit's (the sandwich max(χ²/dof, 1)·M_c⁻¹ M M_c⁻¹; in one dimension the slope's) and the blocks' jackknife; compared with the correction's 0.85 ± 0.12 µs, flagged beyond 2 of their errors combined | 0.03 to 0.17 µs on #631's ten real busy scans with the drift term, 1.0 to 3.9 times the check's without it (scan 0, with few busy points, 0.71 µs) | synthetic known truth: pulls' SD 1.07 to 1.09 with the term and 1.05 without (100 seeds; `tests/test_pileup_scan_tau_drift.py`), 0.94 to 1.06 before #728 (`tests/test_pileup_scan_tau.py`); known truth on the real scans' structure: 0.86 to 0.97 (private card s80) | calibrated: honest on known truth; a drift whose rate changes within the scan is taken out only in part (+1.6 pulls at most on the scan that drifts 54 %/h); two real scans fit with χ²/dof 7 and 12, cause open |
| PILATUS3 rate correction | camserver's table; its own error is the covariance sidecar's optional term `rate_correction` | sidecar only | 0.03 % per pixel at 1e4 cps, 0.33 % at 1e5, 1.2 % at 4e5 (P51) | — | approximate (P51) |
| PILATUS3 saturation | a reflectivity point whose box holds a full counter is left out, a lower bound (#388) | — | 8,560 of 8,560 clamped pixels caught (P50) | — | exact for reflectivity; gap for GID and burns, which do not flag them yet (P50) |
| PILATUS3 flat field | camserver's, applied exactly (#390) | no | quantised to 1/1024 (P48) | — | exact |

## 2. Reflectivity: the Ref Patch, joint fit (the default)

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| Counting, signal and background boxes | σ² = N_S/M² + (N_L + N_R)/4M² | yes | — | I4; `tests/test_error_budget_breakdown.py` | exact |
| Within-scan excess | counting × s, plus X · net in quadrature; s = 1.08, X = 0.135 % (the median of 17 beamtimes) since 2026-12-08 (#457) | yes | pull SD 0.98–0.99 up to 1e5 counts a point, 0.93 at 1e5–1e6, 0.80 above, on beamtimes not fitted (`lss_core/errors.py`) | `tests/test_error_budget.py` | calibrated; X varies from 0 to 0.47 % between beamtimes, measured at Qz ≥ 0.04 Å⁻¹ only (#457, open) |
| Monitor | §1 | yes | 0.04 % per frame | I15 | calibrated |
| Patch scale factors | the joint fit's covariance Σ, carried as y · √(WΣWᵀ)ᵢᵢ and in the sidecar | in the covariance, not in each σ | the sandwich step error was about 10 % low on the NX-like plan (#374) | I10, I27, I28, I29 | exact as a covariance. Since 2026-12-08 a parametric bootstrap of the whole guard by default in scripts (#374, C132); the window's two-stage display is next |
| Between-scan steps (17c) | X per join, by whether the sample moved and the slope changed (#375) | yes, by default since 2026-12-08 (#520) | 0.80–12 % per join where it applies (`errorwindow.ROWS`) | `tests/test_between_scans.py` | calibrated; on by default (#520) |
| Window against export | the Ref Patch window steps through the averaged chain; the export refits scan to scan | — | usually far below 1σ apart, at most 0.84σ on synthetic plans (#440) | — | gap (#440) |
| An earlier step reweights the next overlap | the merged curve's error column holds the factors' errors | — | R moves by up to 2.5 × 10⁻⁵ relative (#422) | `tests/test_between_scans.py` | gap (#422), small |
| Legacy stitch | cubic spline in linear intensity | legacy export only | factor 1.2–1.3 % low (P1) | `tests/test_stitching.py` (xfail) | gap, kept: the legacy files never change (rule 3) |
| ROI box | 2 pixels smaller per dimension than typed | a constant factor | 99.4 % of a σ = 2 px beam collected (P12) | — | approximate (P12, open) |
| Bad pixels | replaced above factor × the neighbours' median, an option | an option | on synthetic sparse frames up to 11 error bars a point (DATA_NEEDS 16) | — | unmeasured on real data |
| Qz offset | Qz − Qoff, Qoff set by itself by the Qres and Qoff joint fit since #864 (`fresnel.propose_qoff(method='qres_qoff')`; the sharp edge fit where no width is read); its error the bootstrap's over the counting errors, never widened by the misfit (#864), χ²/dof said beside it; the sidecar's error the larger of that and the spread between series | shift | counting error 3–6 × 10⁻⁶ Å⁻¹ on NX school; 7.8 × 10⁻⁵ between the series of one run, the honest error (`docs/studies/qoff_resolution_real`) | `tests/test_qoff_joint.py` | shift |
| Qz resolution | σ_Q fitted with Qoff at the edge (#864): shown beside the Qoff box, the sidecar's `sqz`, the `.ort`'s sQz; its error the bootstrap's over the counting errors, never widened by the misfit (#864); optionally divided out of R/R_F ('R_F with resolution', off by default) | shift (a blur) | ΔQ FWHM 8.9 × 10⁻⁴ Å⁻¹ at 10 keV (DATA_NEEDS 13); ± 15 % between the scans of a run, about 30 % from the edge's assumed shape (`docs/studies/qoff_resolution_real`); over the owner's files, every run, σ_Q 4.4 × 10⁻⁴ at the median, quartiles 3.3–6.4 × 10⁻⁴ (card s04 of `docs/trails/864-qoff-resolution`); the run's median (2026-12-22, `lss_core.qres_run`): its quartiles over the run's edges are its honest uncertainty, and it lies within 2.2 % (SD) of the median of its edges' own widths on synthetic runs (card s05); over the owner's runs the medians lie between 3.6 and 5.7 × 10⁻⁴ and a run's quartiles span 0.11 of its median at the median (card s08) | `docs/studies/qz_resolution`; `tests/test_qoff_joint.py` | shift; approximate (one Gaussian, real edges χ²/dof about 40) |

## 3. GID: the pinhole patch (the default)

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| Counting per (2θ, β) bin | σ = √ΣN / ΣW × the mean monitor; √(ΣN + 1)/ΣW where ΣN is under 3.5 (#448, C123) | yes | — | I51; `tests/test_error_budget_gid.py` | exact |
| Background frame | the raw counts minus the scaled background, N − kB, with variance N + k²σ_B² (#466, C117) | yes | the map's pulls spread 1.0007 with it, 1.42 without (`tests/test_gid_background_frame.py`) | `tests/test_gid_background_frame.py` | exact |
| Qz-level joins | σ_level/I = √(hᵀCh), common to a level, so added linearly in integrals and cuts (#245) | yes | — | `tests/test_error_budget_gid.py` | exact as coded |
| Scan joins along 2θ | the likelihood ratio estimator, chained within a level | yes | bias within ±0.1 % down to 0.026 counts a pixel (P46) | `tests/test_pinhole.py` | exact |
| Monitor | not in the pinhole path | no | 0.04 % per frame | — | approximate: negligible against the counting |
| S4–detector distance | calibrated per set by default (#483); its error carried into cut centres (#498) | shift of 2θ | the header's 271 mm was 2–4 % long (P43) | `tests/test_gid_defaults_483.py` | shift; an independent measurement is #508 |
| Footprint, polarisation, column response | exact corrections in W | no | — | `tests/test_gid_area.py` (P5) | exact |
| Within-scan excess | none for GID | no | the burn pulls (SD 1.00–1.25) hint at one (`errorwindow.GID_ROWS`) | — | unmeasured |
| Repeat drift | a level measured twice | no | 4.7 % between repeats (`docs/studies/gid_method_survey`) | — | unmeasured as an error term |
| Stray light | not subtracted | no | 10–14 % of an off-specular frame near the horizon, a bound (P40, `docs/studies/gid_stray_light`) | — | gap |
| Saturated pixels | not flagged (P50) | — | — | — | gap |

## 4. GIOXS profiles, cuts and the GISAXS view

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| GIOXS 1-D: profile minus background, then averaged | σ² = Σ_g σ_g²/n² + Σ_k (Σ_g W_gk/n)² σ_bg,k², exact through the interpolation (#448, C122) | yes | coverage 68 % in every case (2,000 draws) | `tests/test_gioxs_errors.py` | exact |
| GIOXS profile: the monitor term | added (#607, the owner's b2 of 2026-12-20): each point's σ² gains its frames' 0.04 % monitor amplitude (section 1), the background's profile its own; averaged points average the amplitude as the values (it moves a frame's points together) | yes | +0.8 % at 10⁵ counts in a point, +40 % at 6 × 10⁶ | `tests/test_gioxs_core.py` (the golden, rewritten; the term's tests) | exact within a point; the correlation between points of one frame is not carried into later fits |
| Diffuse band's intensity against time (the layout's GIXOS & diffuse › Dynamics, `Experiment.diffuse_track`) | per frame, the background-subtracted cut summed over the band; σ exact: counting parts of the points in quadrature, each key's monitor amplitude summed linearly over the points first, then the keys in quadrature; the background's part is the same in every frame (`shared`), and the trend test is given σ_frame = √(σ² − shared²) | yes, the whole σ in the error bars; σ_frame in the trend test | the points added in quadrature alone are 0.87 × the exact σ on the synthetic set (about 2 × 10⁶ counts per band per frame); the background is half of σ with one background frame | `tests/test_diffuse_track.py`: 100 Poisson replicates, pulls' SD 0.93–1.07 (seeds 1–7: 0.976–1.032) | exact; with `ignore_negative` the shared part is the background's before the clamp, an approximation |
| Line and area cuts | frames divided by the monitor and multiplied by the absorber factor before cutting (P23), sums in quadrature | yes | — | `tests/test_gui_cuts.py` | exact within a frame; pixel limits off by one (P10, P11) |
| GISAXS view | the specular column | — | one column, about 0.02° in 2θ (P35) | — | gap (P35, open) |
| GISAXS cut (the view's Line/Area cuts, `lss_core.gisaxs.cut`, #399 part 5) | σ² = Σ_p a_p² σ_p², a_p the band's summed weights of the regridding W; exact for the counting part (replaces the cells' σ added in quadrature) | yes | against the old value, on the golden cuts of the synthetic set: the median point ×0.79–0.81 for a qy cut (H) and ×1.35–1.61 for a qz cut (V); single points at the map's edges, where cells border the fill, range wider (V up to ×1.8) | `tests/test_gisaxs_core.py`: the dense-matrix formula and a Monte Carlo of 3,000 Poisson frames | exact for the counting part; no monitor term reaches the map |
| GISAXS band's intensity and position against time (the layout's GISAXS › Dynamics, `Experiment.gisaxs_track`, #399 part 5) | intensity: the cut's points summed, σ² = 1ᵀC1 from the cut's covariance (Σ_p (Σ_i A_ip)² σ_p²); position: the intensity-weighted centroid, σ² = gᵀCg, g_i = (x_i − x̄)/ΣI (delta method, full covariance); the background's part of the intensity's variance (f² σ_B² through the same weights, per frame, since each frame's map regrids B with its own geometry) is common to the frames where they share one geometry, only partly where they differ, and the trend test is given the rest (σ_frame = √(σ² − shared²), which leaves out the uncommon remainder too: a slight understatement); no pixel under the band: sum, σ and position NaN | yes, the whole σ in the error bars; σ_frame in the trend test; the position's σ is whole | synthetic set, four frames of scan 2 (no background): the exact σ of the summed band is 1.61–1.67 × the cut's points added in quadrature for a qy cut (H; the points share pixels) and 1.00 × for a qz cut (V); the centroid's σ is 0.47–0.87 % of its value (V 0.47–0.53 %, H 0.75–0.87 %) | `tests/test_gisaxs_core.py`: the dense formula and a Monte Carlo of 3,000 Poisson frames (the spread of the sum and of the centroid within 4 sampling errors) | exact for the counting part, as the cut; the centroid is a ratio, the delta method holds where ΣI is large against its error; NaN where ΣI ≤ 0 |

## 5. MCA spectra, Fit lines and XFNTR

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| Normalised spectrum | legacy σ = √(N + N²/M)/M × real/live; budget √(τ²N/M² + y²u_M²), the monitor once on a window's sum | yes | — | I22, I32 | exact |
| Absorber factor | absfac**n of the scan (F50), nominal | no | the nominal factors are off by 13–24 % per step (P28) | I17 | approximate (P28) |
| The reader's line fit | Poisson likelihood; the line's position and width fitted on the series' sum and held for every spectrum; the optional scale of the sum fit's centre and width errors by sqrt(chi2/dof) was removed (#739 step 6, 2026-12-18, the owner: not legitimate statistics); the inflations by the misfit that remain by default (the fallback's, the width's, the escape's) are #799's | yes (dI) | pull SD 1.08 on real blanks (C66); bias −1.3 % with real line shapes (C69) | `tests/test_fluorescence_width_err.py` | calibrated |
| The width's error, common to a series | its own column, dI_width (#420) | a column beside dI | — | `tests/test_fluorescence_width_err.py` | exact as coded |
| The elements fitted one by one (`fit_elements`, #570; the window's per-element fits too, `lss_core.mcaelements_fit`, each element's error over its own channel width) | each element's line by Poisson likelihood, its centre and width free at every point, the error from the Fisher information with the soft pull's (15 eV), where the model reaches its floor (1e-9) the information of the channels above it only and the line height's error at least the profile likelihood's half-width (#705: such fits stated errors near 1e-9, or up to 9 times too small, on one real scan; #789: measured from the refit at the fitted height where that refit lands above the fit, and as far as it was followed where no bracket can be found, so it never refuses); with data weights (#739 step 6) least squares on each spectrum's sigma column instead, the error from the covariance (no floor, no profile); the elements' errors added in quadrature; with `background='held'`, the sum's background error carried through each element, correlated, into the combined (`bg_err`) | yes (dI) | real scans: the sum of the elements equals the sum's free fit (median +0.05 of an error, C135); held without its error, the combined error was 2–6 % small (s41) | `tests/test_fluorescence_elements.py`, `tests/test_mcaelements_fit.py`, `tests/test_real_fit_elements.py` (private) | unmeasured: coverage on real blanks not measured yet |
| The scatter peak and the tail shape held (the per-element default since 2026-12-13, rung 3 + 4 of #632's ladder; `lss_core.mcaelements_fit.line_model`) | the scatter's shape fitted on the points below the edge, sized at each point away from the line by Poisson NNLS and held fixed in the line's window; the tail and step fitted on the series' sums and held at each point | no: neither the scatter's sizing nor the held shape is in dI | real scans: dI x1.015 and x1.004 of rung 1's at the median (C140); fitbench's study on real scans (fitcore.scatter's caveats): the held scatter's share of the line's window moved by up to 0.11 % of its counts (95 %) without the family's own lines, and by medians of +0.001 to +0.07 % with the count rate | `tests/test_mcaelements_fit.py`, `tests/test_real_fit_elements.py` (private) | unmeasured: coverage with the held terms not measured |
| Upper limits | Feldman–Cousins 95 % intervals where no line is credible (#261, #364) | a limit | coverage 0.60 → 0.96 on the public 6.1 keV blanks (#364) | I46 | exact |
| Si escape | fitted on the sum where it matters (`strip_escapes='auto'`) | yes | Ti K mean \|pull\| 3.22 → 0.41 at 6.1 keV (#364) | `tests/test_fluorescence_escape.py` | calibrated |
| The Si escape's size on an energy scan across an edge (#548 part 2) | one factor on Reed's fraction per scan, fitted on the points below the edge and held; the strip at that factor | no: the factor's own error is not carried into dI | the factor's error, 0.01 and 0.05 on the owner's two scans, scaled from the change Reed's → the scan's own: under 0.1 of each element's error, and up to 0.2 and 0.5 of the sum's rows' error at the scan's top, where the escape reaches the line's side band | `tests/test_fluorescence_escape_scale.py` (the factor's error honest, pulls' SD 0.7–1.35); `tests/test_private_escape_scale.py` | approximate: left out, small |
| Energy calibration | not in the fit's error | no | errors 16–17 % low, coverage 0.25 off calibration (#487) | — | gap (#487, parked) |
| Strong La L lines on the broad 6.1 keV blank | — | — | +22 to +44 % high (#365) | — | gap (#365) |
| Channel-width pattern | checked and reported (#458) | no | — | — | a warning only |
| MCA Merge (XFNTR) | Σ(y²/σ²)/Σ(y/σ²) (P7) | yes | equals the pooled counts for Poisson points (I22) | I22 | exact for Poisson points |
| XFNTR normalised at Qc (Fluorescence › Compare, `compare.normalise_at`, #399) | I/I(Qc), the value at Qc interpolated linearly between the points around it; dI becomes \|I/I(Qc)\|·√((dI/I)² + (dI₀/I₀)²), dI₀ interpolated like I₀; the same dI₀ is counted at every point, also at Qc itself where the errors are fully correlated; with no dI₀ to interpolate (no point with a finite error on each side of Qc) every dI is NaN, and the page says so | yes | at the point at Qc: √2·dI/I instead of 0; elsewhere the correlation is ignored too (errors err toward too large, owner's preference) | `tests/test_fluo_core.py` (known truth) | exact as coded; conservative, coverage not measured |

## 6. EXAFS output

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| μ = IF / I0 | IF's counting error carried through; the monitor's own term in each point; several points of an energy summed first (`lss_core/exafs.py`) | yes | — | `tests/test_exafs.py` | exact as coded |
| Absorber factor along the scan | the calibrated foils at each point's energy (#363) | no | one foil's factor goes from 5.23 to 3.49 across 6.06–6.68 keV | `tests/test_exafs.py` | approximate: no error of its own |
| Dead time | × real/live; the 7-element Xspress3 corrects its own | no | — | — | approximate (§1) |

## 7. Burn tests

| Term | How it is computed | In the error bar | Size | Checked by | Status |
|---|---|---|---|---|---|
| Reflectivity burn | each frame's counting errors (`lss_core/burn.py`) | yes | — | `tests/test_burn_default.py` | exact |
| GID burn | the frames' errors as relative weights, their scale from the scatter about the most general model (owner, 2026-11-21) | yes, scatter-scaled | pull SD 1.00–1.25 | `tests/test_burn_faint.py` | approximate by design |
| Trend model | constant, linear, exponential or double exponential, chosen by AICc (`lss_core/trends.py`) | no | — | — | unmeasured as an error |
| The stretched GID estimator | a broadening peak on a shoulder reads as an intensity gain (P44) | — | — | — | gap (P44, #143) |

## 8. Where a study pays, and where it can wait

This reading ranks the terms that are **not** in the error bars by their documented size. It is the account's
judgment (2026-12-08), for the owner to overrule.

**Worth a study first** (large, or unmeasured on real data):

1. **GID stray light** (up to 10–14 % of a frame near the horizon, a bound) and **GID repeat drift** (4.7 % between
   repeats). Both are larger than any counting error of a GID integral, and neither is in an error bar.
2. **Reflectivity between-scan steps** (0.80–12 % per join where the sample moved): calibrated; on by default since
   2026-12-08 (the owner's decision on #520).
3. **Nominal absorber factors outside a patch** (13–24 % per step, P28): wherever frames are combined on the nominal
   factor (cuts, background images, fluorescence) instead of a measured scale.
4. **Fit lines' energy calibration** (errors 16–17 % low, #487, parked) and the strong La L lines (#365).
5. **The excess between beamtimes** (X from 0 to 0.47 %, #457): one constant is a compromise.

**Correctness, not size:** #440 (the patch window shows factors that are not the exported ones) and the saturated
pixels that GID and burns do not flag (P50).

**Small; studies can wait:** the monitor's 0.04 % per frame; the monitor dark offset (≤ 0.12 %, P21); the ROI box
(0.6 %, P12); #422 (2.5 × 10⁻⁵); the PILATUS3 rate correction below 1e5 cps (≤ 0.33 %, P51).

## Not yet in this account

The alignment fits in SpecPlot, the Qoff and Qc estimators' own errors, the dose and timeline arithmetic, and the
GID legacy patch (P31–P37). Each gets its rows when someone next changes its error.
