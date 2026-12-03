# What has been done

A summary for the owner and for newcomers: what the reader can do now that
it could not when this fork began (2026-11-14), area by area, with where
the details are. Written 2026-11-22; update it when a stage or a large
feature is finished. The working lists are in `TODO.md`; the reasons and
the measurements are in `physics_notes.md` (dated), `OUTPUT_DECISIONS.md`
(every default that changes a number) and `COMPARISONS.md` (old against
new). "Measured" below means a test or a run gave the number; everything
else is how the code is built.

## In numbers (2026-11-22; tests recounted 2026-11-23)

| | |
|---|---|
| Commits on this fork | about 230 (2026-11-14 to 2026-11-22) |
| Tests | 796 quick (~2 min on 4 CPUs, parallel), 487 slow (real data, ~3.5 min), 193 crash-sweep (~20 min), 1 timing (2026-11-23; before that day 9 min 44 s, ~25 min and ~3 h in one process) |
| Crash inventory | 420 failing control/state combinations on 2026-11-14 → 0 since Stage 1 (2026-11-17) |
| GUI-free core (`lss_core/`) | 30 modules, about 9,300 lines; every reduction scriptable |
| Analysis tools (`tests/tools/`) | 35 (recounted 2026-11-23), each the source of a figure or a measured number; 34 are items of the reader's Tools menu (41 items, 88 documented variations; `docs/TOOLS.md`), one is a helper |
| Synthetic data (`tests/synthetic/`) | reflectivity with Kiessig fringes and the water–air interface, scans with known factors and planted faults, Pilatus frames, GID levels, burn profiles, XFNTR, growing files (`SYNTHETIC_DATA.md`) |
| Hand-offs | 8 written for other agents or the owner's data (`docs/handoff_out/`), 3 answered |

## By stage (`SCOPE.md`)

**Stage 0, safety net (2026-11-17).** A failing action is logged and
reported, never closes the program; a durable log per session and per
SPEC file; messages in a pane instead of blocking dialogs.

**Stage 1, repairs (2026-11-17).** The assessed defects that were plainly
broken fixed (defects 1–7 and 14 of `ASSESSMENT.md`: GID patching on
current SciPy, typos, dialogs that raised, the bad-pixel factor; defect 10,
the S1 slit sum, on 2026-11-19); every handler guarded before data are loaded;
crash inventory emptied; the Bruker CCD and 9-ID-C code removed (defunct).

**Stage 2, readers and reduction out of the window (2026-11-18).** SPEC
and MCA readers without `eval` (MCA 20 × faster); cached image reading and
a disk cache for network drives; reflectivity, cuts, fluorescence and GID
maps in `lss_core`, shared by the window and scripts, which reproduce the
window's files byte for byte; the Script pane shows the Python for what
the window did; packaged builds (recipe and self-test).

**Stage 3, state per SPEC file and live refresh (started 2026-11-19, much
of it built).** See "Series, saving and live updates" below.

**Stage 6, sub-projects.** GID patching and fitting built (below); beam
size: the half-cut fit exists, waiting for data; GUI reorganisation:
planning only (2026-11-22, D58: inventory of 403 controls, workflow map
checked against the window by the quick suite, screenshots, questions for
the owner, in `docs/gui/`); no GUI code changed for it yet.

## Normalisation, errors, absorbers

- Line and area cuts normalised by the monitor (they were raw); since
  2026-11-23 every view of the detector data too (image display, GISAXS,
  SpecPlot's normaliser by name), and "Sum All" sums counts and monitors
  and divides once, ΣN/ΣM (F91; C41).
- A budget error model beside the legacy one: the monitor's uncertainty
  applied once to each whole sum (the legacy errors understate it, ×1.4 to
  ×6.5, measured).
- Monitor gain from `#M Monc Gain`, values per incident photon (the
  xray_fluxor route), the Monc dark rate.
- Absorber factor from the beam energy (NIST aluminium table), calibrated
  foils from the owner's runs, the known ratio offered at a Ref Patch join
  when it beats the fit; an unreadable `#A` is unknown, not 63.

## GID (pinhole) patching

- Exact per-pixel angles (Mati Meron's IMG_COO_CONV ported); pinhole mode
  the default; Qz levels joined on a shared 2θ grid without interpolation;
  the patch's hidden numbers editable in a worksheet with a table of joins,
  updated live; within a level each scan is joined against everything
  joined so far, so a chain of scans whose ends do not overlap is patched
  (P41 fixed, 2026-11-22).
- The exact footprint window (P39), column responses fitted, along the
  beam, or physical (rays through pixel and S4 with a Gaussian beam), and
  joins "as collected" as an option; scan scales fitted with the response
  (P42).
- Single unpatched frames as ground truth for peak position and width;
  the S4–detector distance calibrated from them (NX 265.7 ± 1.1 mm against
  the header's 271, measured), after which patched peaks equal the single
  frames'.
- A technical addendum to the manual with eight diagrams
  (`manual/gid_patching.md`) and a method-survey hand-off for the final
  defaults on the owner's larger data (`handoff_out/06`).

## Fitting and burn tests

- One peak module (`lss_core.peaks`) for line cuts, GID profiles and MCA
  spectra: found automatically, Gaussian, Lorentzian or pseudo-Voigt on a
  polynomial background, misfits flagged; "Fit peaks" and "Fit options…"
  beside the cut plot; "Fit lines" for MCA series (the sum fixes position
  and width); SpecPlot recognises a peak, an edge (the half-cut beam) or a
  plateau (P9 fixed: 0.471, was 0.406); a flat scan (the background alone
  fits it) is not fitted, nor a sample-height scan with poor signal or
  narrower than 20 µm (owner, 2026-11-23; C37).
- The MCA line-fit gauntlet, the synthetic half of F90 (2026-11-23, C42):
  - a generator of MCA spectra with the beam's scatter under the lines
    (`tests/synthetic/mca.py`: Rayleigh, Compton with an O 1s wing, Si
    escapes, tails, shelves);
  - `tests/tools/mca_fit_gauntlet.py`, under Tools > Fluorescence (MCA).

  Measured on synthetic data:
  - the window sum never holds once scatter lies under the box;
  - "Fit lines" holds on a smooth background, but not against the
    elastic's Si escape, the O 1s Compton wing or low counts;
  - a Poisson per-spectrum step, a fixed detector width and escape
    stripping are proposed to Main; no default was changed.

  Real spectra and a blank decide it (`DATA_NEEDS.md` row 3).
- Study B, MCA line intensities (2026-11-24, C47, `docs/studies/mca_fit/summary.md`). The owner's study of F90's
  decisions, with figures B1–B7 from `tests/tools/mca_study.py`; water's Compton scatter is now modelled shell by
  shell. Measured on synthetic data:
  - data weights read weak lines low, and P1 fixes that;
  - the window sum fails under scatter;
  - Zn under a 10 keV beam needs a blank to decide;
  - at 12 keV, P1 alone passes.
- The synthetic MCA project's wrap-up (2026-11-24; the owner paused it to wait for real data):
  `docs/reports/mca_fit_demo.md`, a reader's guide to the generator's parts, the six estimators and
  what the stress test taught, with the beam-energy figure (`tests/tools/mca_fit_demo.py`: P1 within
  0.3 % at 12 keV where it fails at 10 keV) and the Tools menu's MCA items and variations; the hard case
  as MCA files for the reader (`synthetic_dataset.py --kind mca`).
- "Fit lines" two ways (2026-11-26, F110, the owner's decision, revised the same day): the reader's Poisson fit
  (Si escapes stripped, the width from the sum of the series) is the number plotted, merged and exported in
  `_flu.txt`; XeRay (`fluorescence.xeray_fit`, ported from the Lee group's tool in the XRF shootout) is reported
  beside it with its error (list, plot, workbook, `_flu_xeray.txt`). Refining the shootout is on the after-2.0 list.
- Burn tests as trends over time (`lss_core.trends`, `lss_core.burn`):
  constant, linear, exponential and double exponential compared by AICc;
  "stable" when a flat line fits as well as a line; the 95 % confident time
  to a 5 % change (coverage measured: 5.5 % misses for a nominal 5 %); per
  monitor count and on wall-clock time (P30 fixed); GID intensity,
  position and width each on its own panel with a percent axis. NX scans 14
  and 15 (measured): intensity stable in both; position drifts about 3 ×
  faster at about 4 × the flux; width +19 % in 15. Tests and extensions for
  another agent: `handoff_out/07`.
- The dose each point gives the sample (`lss_core.dose`, 2026-11-24, F98's
  core): photons by the owner's counts-to-photons route, or Monc counts with
  the absorbers taken out, per mm² of footprint when the beam size is given;
  burns fitted against dose (`exp.burn(axis='dose')`). NX 14 (measured):
  2.9e13 photons in 210 s through absorber 12.
- The dose as peak and average, with the peak split (F109's core,
  2026-11-25): a Gaussian beam's map over every point's footprint, its
  average over the smallest area that received 90 % of the dose, and the
  most exposed 10 % of that area against the rest (`exp.dose_summary`); the
  beam's width from S1 horizontal slit scans (`exp.beam_width`). NX 14
  (measured): peak 1.54e12, average 6.0e11 photons/mm² over 43 mm².
- Dropped points as a mask over raw points (`lss_core.masks`, 2026-11-24,
  F92's core): kept in the workbook, applied by `exp.reflectivity(mask=...)`;
  the patch dialog's typed drops turned into raw points, and every row of a
  patched curve traced to its point (`reflectivity.drop_points`).
- Diffuse-cut axes (`lss_core.cuts`, 2026-11-24, F97's core): β, β − α (α
  from Qz), Qz and exact Qxy for any cut, intensities unchanged; the range
  a Q cut can take on the detector, and a band about the beam (F59).
- The beam's height for the dose from the rising edge of the height scans
  (`exp.beam_height`, 2026-11-24; the local data agent's study of 1995
  private scans, #60): NX school 0.033 mm.
- One reader writes a SPEC file's workbook, a second opens it read-only
  (`lss_core.readerlock`, `Workbook(read_only=True)`, 2026-11-25, D1's core):
  an atomic lock beside the workbook, refreshed by its holder, taken over
  when stale.
- GID burn estimators with the shoulder split off (P44, 2026-11-27):
  `burn.measure_gid(..., estimator='separated')` and `'separated_held'`, for scripts.
  On synthetic burns they read every case to 0.13 pp on a Gaussian shoulder,
  where the stretched reading is off by up to 14 pp. On NX burn 15 the stretched reading reads
  −1.5 % "stable" and the separated reading −13.3 % "changing" (measured, known truth and
  public NX; `docs/studies/burn_shoulder/`, C70). The default is unchanged.
  Real burns: issue #155.

## Reflectivity patching and uncertainty (2026-11-22)

- A joint fit of both scans at each join (one smooth curve in ln(R/R_F),
  no interpolation) removes the stitching bias P1 and gives factors 20–30
  % more precise on synthetic data (measured); the known absorber ratio as
  a correlated prior where the monitor shows it applies; the stitched
  curve's full covariance (P4), as reusable code (`lss_core.uncertainty`).
  **The default patch since 2026-11-22**, after passing the synthetic
  gauntlet (C36, measured: designed conditions, 139 of 155 joins pass,
  legacy 1; random mixtures, 415 of 463, and 41 of the 48 failures are
  joins sampling fewer than 3 points per fringe, where every curve model
  fails); the legacy fit stays
  a preference and still reproduces the old files byte for byte. The
  comparison on the owner's larger data set is handed off
  (`handoff_out/08`).
- A fit demonstrator (`tests/demonstrator/`, report
  `reports/patch_demo.md`): synthetic replicates, their fits by every
  patching method and the burn line-cut fits, in a small window that steps
  through replicates.
- The covariance exported for model fits (the xmodfit sidecar,
  `lss_core.covariance_export`) and a reference fitter that uses it
  (`lss_core.gls`). Scripts can write it with any patch method
  (`save(covariance=...)`), and the window's Ref Patch has a "+ covariance"
  box (off). On synthetic film fits, pull SDs are 0.97–1.07 with the
  covariance and 1.7–4.2 with the legacy error column (measured,
  `reports/downstream_covariance.md`).
- Why the join errors are too small on real data (C61, 2026-11-25): hidden
  per-point scatter reproduces the survey's under-coverage, join-level
  inflations fail at fringed joins, honest per-point errors fix both
  (measured, synthetic with known truth; `docs/studies/guard_error/`). Its
  walkthrough (`walkthrough.md`, rule 13) follows one join from the two scans
  to the verdict, with a real NX school split whose miss came from a zig-zag
  that χ² cannot see.
- A bad-pixel pass on the reflectivity ROI (C62, F95 B3, 2026-11-25): on
  sparse frames hot pixels add up to 11 error bars per point; the ROI pass at
  factor 10 removes 90 % of them and touched no clean frame, while factors 3–4
  can take half a real sparse point (measured, synthetic with known truth; NX
  school unchanged at any factor; `docs/studies/roi_bad_pixels/`).
- The join's error budget with C63's measured excess (C64, 2026-11-25,
  corrected the same evening): the within-scan σ × 1.12 explains the real
  splits' under-coverage and fixes it (1.08 / 1.01); the between-scan part
  sits at the overlap (today 13 % catastrophic misses if C63's pairs sit
  there); 4σ clipping as built removes good points in rare cases and reports
  a confidently wrong factor, so it needs a guard (measured, synthetic with
  known truth; `docs/studies/excess_remedy/`). Waits for DATA_NEEDS 17.
- Qoff and the Qz resolution fitted together at the edge
  (`fresnel.fit_edge_resolution`, 2026-11-27, hand-off 09, issue #154): R_F
  with the subphase's absorption, smeared by σ_Q. On synthetic edges it reads
  Qoff to 1e-6 Å⁻¹ and σ_Q to 0.5 % with honest errors, where today's sharp
  proposal is off by up to 3.5e-4. NX scan 6 does not follow the model (σ_Q
  goes to 0, χ²/dof 102). A survey tool for real edges comes with it
  (measured, known truth and public NX; `docs/studies/qoff_resolution/`,
  C71). Propose is unchanged.

## Series, saving and live updates (2026-11-19 to 22)

- **Per-point times** for old files (Epoch steps) and new ones
  (Tstart/Tend); time as an x axis in SpecPlot.
- **Scan series**: the proposed `#U Series` lines are read; older files
  are guessed (reflectivity, GID, XFNTR, energy, burn); a Series list above
  the scan list; clicking a scan selects its whole series (on by default).
- **The workbook** (`<SPEC file>_reader.xlsx` in the output folder, 7
  sheets): every finished reduction saved automatically, Save buttons for a
  version with a note, results tied to their series with the call that
  remakes them, fits and burn trends in their own sheets, GID maps as
  grids Excel can colour.
- **Live updates**: a "Live" box watches the SPEC file, the Pilatus folder
  and the MCA files; every new SPEC line, image or spectrum is read without
  resetting the window (selection, tab, axes and frames kept); results
  whose series grew are remade in a background thread from their recipes
  (parsed, never executed), with the user's frame selection kept, saved as
  new versions and shown in the open plot; live mode stops at the end of a
  series written with series lines.
- **ORSO export** (2026-11-27, F25, #148): Reflectivity Export writes `<name>.ort` (ORSO v1.2 via orsopy) beside the text files, on by default, with the data source and the reduction steps in its header. Since 2026-11-29 (#168) it carries sQz, the Qz resolution fitted at each curve's own critical edge, or says in the header why not.
- **No default timescale that fits the noise; the user's model** (2026-11-29, the owner, #219): exponentials
  need at least 3 point spacings, fits at the bound are shown but not default, `choose` takes the user's
  model (`tests/test_trends_timescale.py`, C74).
- **GID burns read with the shoulder separated by default, the stretched reading beside it** (2026-11-28, the
  owner, #143): `burn.DEFAULT_ESTIMATOR`, `Experiment.burn(companion=True)`, the dialog and its texts
  (`tests/test_burn_default.py`).
- **A reflectivity point's error, split into its contributions** (2026-11-28, #213): counting in the signal and
  background boxes, the counting scale's excess, the monitor, the patch's scale factors; they add up exactly
  (`lss_core.error_budget`; `tests/test_error_budget_breakdown.py`). The core of the error-contributions window. Since 2026-11-29 the between-scan step error (#218, when on) is its own part, split off the patch part exactly. GID too (`error_budget.gid`, #245): counting and the Qz-level joins per bin, and the integrals with the join part added linearly.
- **PyMca beside the reader's line fit** (2026-11-29, the owner's option, off by default; #144, C78, C81):
  `lss_core.xrf_pymca`, the tuned shootout's SNIP 15 setting, in Fit lines and scripts (`tests/test_xrf_pymca.py`). Its fit is the series step by default (C83, C84), each spectrum alone beside it.
- **Absorbers, audited** (2026-11-29, the owner's question):
  - scripts take each scan's absorber factor from its energy, as the window does;
  - GID Patch gains a Normalise choice (per monitor, the default; absorbers out; per incident photon), with a
    warning when a per-monitor map mixes absorber settings (`docs/notes/2026-11-29-absorber-estimates-audit.md`).
- **Pilatus 1M scans are read** (2026-11-29, F17, #147): `#B5` gives the beam pixel and distance, and the frames come
  from `pilatus1m/` (`spec_routines`, `Experiment.image_folder`; `tests/test_pilatus_1m.py` on synthetic files from
  the owner's header skeletons). The window's own folder and the 1M's orientation are next.
- **Feldman and Cousins's unified confidence intervals as a library** (2026-12-01, `lss_core.confidence`): a
  Gaussian with a boundary (Table X: all 248 cells), a Poisson signal on a background (Tables I–IX: every lower
  end, 1645 of 1680 upper ends; Table XII), the flip-flop undercoverage, and the general Monte Carlo
  construction; for upper limits near zero (#261).
- **The Pilatus 1M's reflection is found frame by frame** (2026-12-01, #238, C90): `reflectivity.SpotTrack` searches
  from the beam pixel to where the spot would be if it went on as before, seeded by the frame before, in scripts
  and in the window's Ref Patch. It follows all three kinds seen on real frames (a still detector, a following
  stage with a lagging first frame, a pre-2019 run moving the other way), each spot within 1 px on synthetic
  frames (#338).
- **A GID scan designer** (2026-11-29, F32, #150): Det_Th positions that see every 2θ bin of a range a chosen
  number of times, from a template frame's pinhole geometry (`lss_core.gid_design`). It reproduces NX scan 11's own
  `ascan dth 14 18 40` from that scan's coverage (`tests/test_gid_design.py`).
- **Outliers in a stack of frames** (2026-11-29, F40, #150): a summed cut can leave out each pixel of a frame that
  Poisson cannot explain from the other frames (`lss_core.stack`, `exp.cut(..., summed=True, reject=True)`; an exact
  binomial test, false-alarm budget 1e-3 per stack; `tests/test_stack_outliers.py`). Core only; the window's Sum next.
- **Ref Patch join checks** (2026-11-29, #231 on #230's `lss_core.joinchecks`): each join's Note says when its
  step is the monitor's (P29), far off the foils, or its slope changes, with the why in the tooltip; one message
  at the end; a slope change is marked on the Reflectivity plot (`tests/test_gui_ref_join_checks.py`).
- **Fit lines: the Si escape fitted, and limits where no line is credible** (2026-12-02, #261): on the public 6.1 keV blanks the escape stands 8–36 eV below Reed's place at 1.3 × his fraction, and Ti K read 3σ low; `strip_escapes='auto'` fits it on the sum where it matters (Ti K within 0.4σ; 9.2 and 10 keV unchanged), and where Fit lines gives no number each spectrum gets a 95 % Feldman–Cousins interval (`fluorescence.fit_escape`, `line_limits`; C92; `tests/test_fluorescence_escape.py`).
- **Fit lines refuses a line that cannot be the element's** (2026-11-29, #259, found by fitbench): near the
  detection limit the sum's fit could lock onto noise and every spectrum read low with tiny errors; now no number,
  with the reason, when the sum's line is outside 0.5–2.5 × the detector's width or off the asked energy
  (`fluorescence.credible_line`; C85; `tests/test_fluorescence_credible.py`).
- **GID factor errors, all of them** (2026-11-29, #245 items 2, 3): the scan joins' errors reach the map, and each
  (level, scan) unit's scale carries the chain of joins it hangs on (one covariance from the joins' own fit errors);
  against known-truth replicates the whole map's σ went from 0.62 to 0.89 of the scatter (C86;
  `tests/test_gid_factor_errors.py`).
- **GID joins fitted at once, as an option** (2026-12-01, #263): `GIDParams(join_method='joint')` refits every (level,
  scan) unit's factor on the map's (2θ, β) cells by one likelihood; on known truth it removes the chain's
  +0.7–0.9 % scan-join bias and its errors match the scatter, and its χ² per 2θ bin shows that NX 11 + 12's levels
  drift along 2θ (C88; `tests/test_gid_joint_join.py`). The chain stays the default (the owner's call).
- **Budget errors with the counting part × 1.12 are the default** (2026-11-28, the owner, after DATA_NEEDS 17a):
  `errors.DEFAULT`, the Errors pane's Counting scale, recipes that always say their model, old recipes remade
  with legacy (`tests/test_error_default.py`).
- **Qz shifts from where the reflection lands** (2026-11-27, F42's relative route, #148, C72): each frame's
  reflected row against a sample-height scan's plateau row, read as a surface tilt
  (`lss_core.detector_qoff`; `tests/test_detector_qoff.py`). Reports only.
- **A burn's anomalous first frame is flagged** (2026-11-27, #188): more than 5 σ and 20 % from the next three
  frames, it is noted with the linear change with and without it and ringed on the plot, and kept
  (`lss_core.burn.first_frame_check`; `tests/test_burn_first_frame.py`).
- **Reopening a file restores its settings, and line cuts are remade live** (2026-11-27, #145):
  - opening a SPEC file applies the settings its workbook recorded at the last save, and one message lists
    what changed (the owner's choice);
  - live updates remake line cuts with their peak fits, MCA "Fit lines" results (`flu.fit_lines`), SpecPlot
    curves (`exp.curve`) and GID cuts (`gid.cut`);
  - recipes that use the absorber foils are accepted (`absorbers.calibrated`), so foil-attenuated cuts and
    reflectivities are remade rather than left stale.

## Testing and speed (2026-11-23)

- **The suites** (`TESTING.md`, "Parallel by default"): parallel by
  default (pytest-xdist, one worker per CPU as memory allows); quick suite
  9 min 44 s → ~2 min, real data ~25 → ~3.5 min, crash sweep ~3 h →
  ~20 min (each state shared by 8 tests). Every test's window used to stay
  in memory (~10 GB per quick run, now 3.4 GB over four workers);
  `tmp_path` and temporary folders are cleaned up (1.2 GB left per run
  before, nothing now). Agents run the suites with a plain command
  (`AGENTS.md`).
- **The program, where the tests showed it slow:** the motor-scan shape fit
  (9.5 s on every plot of a Gaussian scan → under 2 s, flat and weak scans
  not fitted at all); the pinhole footprint window in closed form (the
  distance calibration 30 → 6.6 s, columns identical; C38); MCA spectra
  with log y (100 spectra: 4.2 → 0.8 s) and `pcolor` maps (5–7 × faster;
  C39); the GID map in Q regridded once per map instead of on every
  redraw (redraws 1.0–1.4 → 0.3 s, G1); MCA files parsed once per file version instead of on every
  selection change (0.38 s → 8 ms per click for a 20-scan series); the
  disk cache no longer walks its folder for every new frame.
- Three real-data tests failing on `main` since 2026-11-22 found and
  bisected (TODO area I).

## Speed, percent complete and threads (2026-12-03, #398)

- **Percent complete and Cancel in the status bar** (`lss_core/progress.py`, `statusprogress.py`): reading
  SPEC, Pilatus and MCA files, Analyze All, burn tests, remakes, the background GID patch and Fit lines show a
  label, a percent bar (a busy bar when the total is unknown) and Cancel, which stops after the step under way
  and leaves the window as it was. Fit lines runs on a worker thread, so the window stays usable.
- **Threads where the time is a wait:** the selected frames are read concurrently before the loop that shows
  them, and scripted reductions take `workers=` (on a network drive the round trips overlap; a local disk is
  left alone, C95); the GID patch maps its Qz levels on threads. `LSS_READER_WORKERS` sets how many. The
  numbers never depend on it (invariant I47).
- **The same floats with less work:** the GID patch about twice as fast (C97); the double exponential's grid
  of rate pairs screened in one batched SVD (C96); MCA escape fractions once per energy axis; `import
  TwoDDetector` no longer loads matplotlib.pyplot (0.85 → 0.44 s).
- **Threads that did not pay, measured and left serial:** many small scipy fits (burn trends, XeRay: slower
  at 2 and 4 threads, one thread runs Python at a time) and TIFF decoding from a local disk (1.5–2 × slower).
- **A synthetic beamtime** of every common kind of measurement, small, medium or large, with a manifest of
  calls and their truth, cached for benchmarks (`SYNTHETIC_DATA.md` §1; GID pinhole levels on disk are new).
- **Found and fixed on the way, by CI and the crash sweep:**
  - The window's loops redraw the status bar without handling events, as before. Handling them had let the live
    and remake timers run inside a frame read.
  - The progress keeps a fixed place in the status bar, so showing it never lays the window out again.
  - An older Export Spectrum `KeyError` after a refused selection is fixed.
- **The loading windows stay** beside the status bar's progress (the owner, 2026-12-03:
  `notes/2026-12-03-loading-windows-kept.md`).
- The measurements, before and after: `notes/2026-12-03-speed-progress-threads.md`; to run them again,
  `tests/tools/bench_compare.py`. For scripts: `SCRIPTING.md`, "Progress, Cancel and threads".
- **The speed survey that followed (#406)**, of the reader and of `xrf-fitbench`, measured: where the time still
  goes, ranked, each with a fix that keeps the numbers where one exists. The scan-shape fit costs 3 s on a
  reflectivity scan; the σ_Q bootstrap is made again by each caller; sympy and lmfit cost 0.67 s at start; the
  Tools package's import tracer takes 27 s where a memo gives 2 s. In fitbench, the EXAFS generator takes
  45–50 s in every worker, and the PyXRF sum fit is repeated by three variants. Issues #410–#417 and
  xrf-fitbench #6–#8; `notes/2026-12-03-speed-survey.md`; `tests/tools/speed_survey.py`.
- **Worker processes started with the program (#424, #411; PR #426, `cfcb62f`):** `lss_core/procpool.py` starts a
  pool in the background when the window opens. Many small fits run on it, in item order, bit for bit as one by
  one (invariant I48):
  - the burn test's frames: a burn of 300 frames 3× faster on 3 workers;
  - the σ_Q bootstrap: kept per curve, and its replicates on the pool. On NX 6–9 the covariance takes
    0.91 → 0.42 s, the contract export 1.98 → 0.85 s.

  Preferences: "Fits on worker processes"; `LSS_READER_PROCESSES`. The packaged program's `--self-test` checks
  its workers. `notes/2026-12-03-worker-process-pool.md`, `notes/2026-12-03-edge-fit-memo-and-pool.md`.

## The Tools menu (2026-11-23, F84)

- Every demonstration and figure generator of the repository is an item of
  the reader's **Tools** menu and of the Tools window (`lss_toolbox/`,
  also `python -m lss_toolbox`): 41 items in seven menus (burn tests,
  reflectivity patching, GID and pinhole geometry, monitor and scans,
  synthetic data sets, the window and manual, made elsewhere).
- Nothing drifts: a run executes the script as it is in the repository, in
  its own process, into a run folder with a record of the command and the
  commit; each page's options are read from the script's own parser; the
  page `docs/TOOLS.md` is generated from the same catalogue; tests fail on
  an uncatalogued script, on a variation naming a missing option, on a
  committed figure no item claims.
- The documents' "change this and regenerate to see that" sentences are 88
  variations, each with its document line, one click from a run. Where a
  documented parameter was hard-coded it became an option (the foil fit's
  cuts; the demonstrator's settings, `patch_demo.py --set`).
- Committed products: possibly stale from git history (`--stale`);
  measured by rerunning and comparing pixel for pixel (`--audit`, in the
  window "Compare all"): `docs/reports/tools_audit.md`.
- A synthetic data set with known truth opens in the reader from the menu
  (`tests/tools/synthetic_dataset.py`: reflectivity with frames, XFNTR,
  burn; faults P29 and a foil 2 % off).
- Built and tested apart from the main window (owner's suggestion): the
  reader gains one call, `initToolsMenu`.
- Everything it put on the to-do list remedied the same day: stale
  products remade (two were an environment difference, which the audit now
  detects), C21/C24 given a generator, new figures (burns against dose, the
  GID join per column group, the GID movie on one 2θ axis), and a bias in
  the pinhole join factors found and fixed (P46).

## Records kept for others

`physics_notes.md` (every question with its answer, dated, and 26
invariants with their tests), `PHYSICS_ISSUES.md` (44 issues with sizes
and status), `OUTPUT_DECISIONS.md`, `COMPARISONS.md` (39 comparisons with
how to regenerate them), `MANUAL_NOTES.md` and `manual/controls.md` (every
control's tooltip), `SCRIPTING.md`, a review of the to-do lists
(`reviews/2026-11-21-todo-review.md`).

## Not done yet (the main items; all in `TODO.md`)

Three real-data tests fail since 2026-11-22 (the joint fit became the
default; bisected, TODO area I).

Final GID defaults from the larger data set; the export defaults now
that the covariance files exist (Stage 5, owner's decisions in TODO B2); the burn intensity estimator
(P44); detectors and new formats
(Stage 4: Pilatus 1M, HDF5); the GUI reorganisation (planned, waiting
on the owner's answers in `gui/questions.md`); answers from the
owner on the series format, the batch of physics questions, and more burn
data.
