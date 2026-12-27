# 2026-12-27: the global normalisation, no exceptions, and the absorbers badge (#921, #918, round 2)

Round 1 (PR #923, the Monitors tab and `divide_by` on the reductions) is in
`docs/notes/2026-12-27-divide-by-and-the-monitors-tab.md`.

## The owner's words, 2026-12-27
> "Good. Though I'm concerned about all the special cases. This is the global normalization, let's make it global. No
> exceptions. It's honestly kind of simple, there's really only three kinds of data: monitors, pilatus, vortex. These
> distinctions of 'dynamics and EXAFS' are artificial when it comes to monitor normalization. So make everything
> consistent. it would be nice if the monitors badge had a dropdown menu to select between the 'divide by' options,
> since doing that quickly is part of the workflow. Let's break out the absorbers into their own badge and dialog, and
> clicking on the badge (or a checkbox in the badge) turns on dividing all data by the absorbers estimated
> transmission, thereby turning the signal levels into relative efficiencies. The absorbers dialog needs a tab with
> information on the absorber thicknesses themselves."

## Decisions taken in building it (each can be turned around)
1. **The absorbers switch is on by default.** That keeps what GIXOS, GISAXS, Fluorescence, the cuts and (since #923)
   the layout's GID maps already did. What moves at the default is listed below. Off is one click on the badge.
2. **The dose stays a count of photons from Monc's calibration.** It already counts the photons through the
   absorbers (N_i = … / A_i, `lss_core.dose`). It divides nothing, so it is not a normalisation.
3. **The beam's width keeps the counts as recorded.** It is fitted on the S1 slit scans, and a monitor downstream of
   S1 would divide out the very profile being measured (`Experiment.beam_width`'s docstring). The beam's height (a
   sample scan, the monitor upstream of the sample) follows the divisor on Alignment's page. The dose's own beam size
   stays on Monc, as the dose does.
4. **The absorbers are never taken out of a monitor or a clock:** Monc and Monp sit upstream of them; Seconds and
   Epoch are times. `Experiment.curve` corrects a column only when it is not `Mon*`, Seconds, Epoch or time, and is
   not x.
5. **Alignment follows the global choice:** its Monitor box and its "/ gain" and "/ photon" ticks are gone. A line in
   its Columns box names what y is divided by.
6. **The core keyword is `absorbers_out`** on `reflectivity` and `curve`, which keep the absorbers in by default. The
   reductions that take them out by default keep `absfac` (1 keeps them in). EXAFS's `absorbers` ('point' or
   'scan') was taken already.
7. **The Monitors tab's Restore defaults leaves the absorbers switch as it is.** That switch is the absorbers badge's.

## What was built
- **Core: every path takes the divisor.**
  - `divide_by`, and the absorbers' `absfac` or `absorbers_out`, go on:
    - `Experiment.burn` (with `monitor_gain` and `per_photon`);
    - `burn_fluorescence`;
    - `dynamics.run` and its recipe;
    - `exafs.exafs` and `exafs.fitted`;
    - `diffuse_track`;
    - `gid_views` and `gid_view_image(absorbers_out=)`;
    - `timeline.build` (the sample-height fits).
  - `dose.height_scan_data(monitor=None)` gives the counts.
  - EXAFS's I0 is the divisor: Monp from the scan's own column, the spectrum's real time, or 1. It also takes
    `per_photon` at each point's own energy (`flux.photon_factor`). Its beam checks and the monitor rule's witness
    still read Monc.
- **Core: the absorbers out of Reflectivity** (`reflectivity(absorbers_out=True)`).
  - Each scan's rows and parts are multiplied by 1/T(n) at its #A.
  - The foil prior's steps move into the rows' new units: step × a(n_j)/a(n_j+1), which is 1 for the calibrated
    foils.
  - Typed join factors are the scale between the rows joined, so with the absorbers out they are in the corrected
    units the Patching page shows (its "known" choice offers 1.0 for the foils). The layout converts the typed
    factors when the absorbers switch flips (`expgui.refl.factors_for_absorbers`), or drops them with a warning
    where it cannot.
  - Found by the layout's tests: a first version also converted typed factors in the core. The Patching page's
    foils choice was then applied ×43.28 at NX join S# 6 → 7. That conversion is gone.
  - A typed `norm_factor` is not converted: `reflectivity.finish` applies it after R is normalised to 1 below Qc.
  - `join_checks` shift their truth by ln(a(n_a)/a(n_b)) for such a result.
- **Core: where the absorbers' factor is not known** (absorbers in above 15 keV, where the foils are not known):
  - Reflectivity keeps that scan's absorbers in and says so in a note; R is the same either way (I57).
  - A curve keeps its column and says so in the column's name; GID's Raw view keeps its frame as collected.
  - The reductions that take the absorbers out by default refuse there, as they always have ("give absfac="). With
    the absorbers badge off they now go through (absfac 1).
  - A scan with no #A has no factor (`absorber_setting`, the owner 2026-11-19).
- **Layout.**
  - The norm badge drops down the five choices, the gain of the monitor chosen, and Monitors and detectors….
  - The absorbers badge is a checkbox with a "…" button to the new Absorbers dialog
    (`expgui/absorbersdialog.py`).
  - The Absorbers dialog has a Correction tab and a Foils tab. Foils gives the six calibrated thicknesses, their
    errors and where they come from, and a T(n) calculator at the open file's energy.
  - View › Monitors and detectors… and View › Absorbers… open the dialogs even with the badges off.
  - Every page and tool passes both settings: the reductions, Dynamics (GID runs and burns, the GIXOS diffuse track,
    the GISAXS track, the Fluorescence burn), EXAFS, the Raw data views of GID and GIXOS (GISAXS's already followed
    the map's keywords), Reflectivity's burn, and Alignment's curves, beam height and timeline.
  - A first build's preference `gid_absorbers` is read as `absorbers`.

## What was measured (rule 6)
All on the public NX file or synthetic data, in this session:
- **I57, Reflectivity with the absorbers out** (NX scans 6–9 at #A 41, 31, 24, 18, 10 keV; sandwich step error):
  - R and σ agree to 1.6e-15 and 1.1e-14 (relative).
  - The rows are ×6319149, 146005, 9571 and 994, which is 1/T(n) of the calibrated foils.
  - The patched curve before normalisation is ×6319149 (the first scan's factor).
  - A typed norm factor of 2 halves R as before.
  - The join checks' step errors are unchanged.
  - With the default bootstrap step error, R moves by up to 2e-4 and σ by up to 13.5 %. The bootstrap's seed is
    made from the scaled rows (`patching._data_seed`), so it draws other numbers: noise, not a change of method.
- **NX scan 5** (an alignment a2scan at #A 52): the Pilatus curve over Monc is ×4.233e8 = 1/T(52). Its fitted
  centre (−2.20365) and FWHM (0.08200) agree to 1e-10.
- **A GID Raw view** of NX scan 11 (#A 12): ×99.72 = 1/T(12) on every pixel, to 2e-16.
- **A burn test** on NX scan 15's first 8 frames (moments estimator): over nothing it is the one over Monc ×
  Monc/gain, frame by frame (1e-9). Over Monc it is the same to the bit.
- **The timeline's height fits:** over nothing the fitted y is Pilatus as recorded; over Monc, Pilatus/Monc × mean
  Monc, as before.
- **EXAFS on the synthetic edge scan of `test_exafs.py`:**
  - Over nothing, mu × I0 of the Monc run; over the count time, that over the real time.
  - Per incident photon, mu × f(E) point by point. Across 6.06–6.68 keV, f(E) changes by ×1.25, so per photon
    changes the curve's shape, not only its scale.
  - Monp is refused: that scan has Monb, not Monp.

## What was only read
- That Monc sits upstream of the absorbers: the owner confirmed it on 2026-11-24 (`lss_core/dose.py`'s docstring).
  That Monp does too: from round 1's dialog text, which the owner saw in the mockups.
- That S1 lies upstream of Monc, so a monitor would divide out a slit scan's profile: from `beam_width`'s docstring.

## What moves at the layout's defaults (the OUTPUT_DECISIONS row)
- **Reflectivity:** its per-scan rows and patched level are ×1/T(n). R, σ and R/R_F do not move (I57). Its
  recipe names `absorbers_out=True`.
- **The Patching page's join factors** read in those units, the foils' residual. NX join 2 (S# 7 → 8): "factor (this
  join)" goes 0.0645 → 0.9832 and "scale on S# 8" goes 0.00148139 → 0.978058. The step against the foils, −1.7 %
  (z −1.5), does not move. The old numbers are the new ones × T(31)/T(24) and × T(41)/T(24).
- **Alignment:** a detector's curve at #A > 0 is ×1/T(n) (NX scan 5: ×4.2e8), and so is its fit table's peak
  height. Its fits' centre and width do not move. Its recipe names `absorbers_out=True`. A monitor or clock curve does not move.
- **GID's Raw data view** at #A > 0 is ×1/T(n). Reflectivity's burn levels are ×1/T(n) (its trends are relative,
  so they do not move).
- **Not moved at the defaults:**
  - GIXOS, GISAXS, Fluorescence, the cuts, Dynamics' cuts, EXAFS and the GID maps took the absorbers out already.
  - The timeline's fits and the dose are on Monc as before.
  - Away from Monc, EXAFS, Dynamics, the Raw views and the timeline now follow the divisor; before, they kept Monc.

## Question and answer (the owner's preference: record questions, especially on invariants)
- **Q (implied by "make everything consistent"):** does dividing every scan's rows by its absorbers' transmission
  change the reflectivity?
- **A:** No. The patch measures each join from the overlap and normalises R to 1 below Qc, and the foils' prior moves
  with the rows. So R and its errors are invariant (I57, to 1e-14 on NX with the sandwich step error); only the
  per-scan rows carry the factor. T(n) = exp(−μ Σ t_k) over the foils in (Beer–Lambert), with μ aluminium's
  attenuation from NIST SRD 126 (Hubbell and Seltzer, [doi:10.18434/T4D01F](https://doi.org/10.18434/T4D01F)).

## Still open
- #921's parts 2 and 3: the Pilatus and SDD/Vortex tabs of Monitors and detectors.
