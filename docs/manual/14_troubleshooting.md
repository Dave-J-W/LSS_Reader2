# 14. Troubleshooting and known limits

[Contents](README.md) · previous: [Scripts and Tools](13_scripts_tools.md) · next: [Glossary](glossary.md)

First, look at the status bar: the latest warning or error stands there, with a red dot that flashes when a
new one arrives. **Messages ▴** beside it opens the Messages pane (also View → Messages), where the reader
says why it did not do something. The log beside the SPEC file (`<SPEC file>.reader.log`) has the details
([chapter 1](01_window.md#logs)).

## When something looks wrong

| What you see | Why, and what to do |
|---|---|
| A button is greyed out | The selected scans are of another kind. Its tooltip says what it needs ([chapter 1](01_window.md#the-tabs)) |
| A scan on SpecPlot has no fit line, and its title only the file and scan | Only alignment scans are fitted (sample-height scans, a series' alignment scans, scans of one motor such as a slit). Reflectivity, GID, XFNTR, energy and burn scans are not. A script can still fit any scan ([chapter 3](03_specplot.md#the-automatic-fit)) |
| A Q cut plots nothing | Its range lies off the detector. Choose the direction again to get the default band about the beam ([chapter 7](07_cuts.md#making-a-cut)) |
| The frames look black or white | The colour scale was typed for another selection. Press **Auto scale** |
| The frames are zoomed somewhere odd | The zoom is remembered. Press **Fit all** |
| A tab takes a moment when you first look at it | Plots on hidden tabs are drawn only when their tab is shown. Nothing is lost |
| A join's note says "no adequate fit" | No smooth curve describes the two scans' overlap. Look for an outlier in the overlap and Drop it, or use the known ratio ([chapter 5](05_reflectivity.md#how-a-join-is-fitted)) |
| A point is marked with a square or a cross on the reflectivity | The beam was more than 2 px off centre, or bad pixels were corrected in its box. Check that frame on the box close-up |
| Points are missing from a new Ref Patch | They were dropped in an earlier patch and are kept as a mask ("N masked" under the plot), or, on PILATUS3 frames, their boxes hold a saturated pixel (a message lists them). **Restore all** brings them back; Preferences → Reduction options → "Ref Patch: keep points with saturated pixels" keeps the second kind |
| Qoff changed by itself after a Ref Patch | Qoff is proposed by itself (the edge fit by default) when a result appears; the Messages pane gives the value. Choose **Manual** in the menu beside Propose to stop it. A Qoff you type is kept |
| The R/R_F plateau is not flat, or Qoff seems large | Set Qc from **Subphase** before proposing Qoff ([chapter 5](05_reflectivity.md#rr_f-qc-and-qoff)) |
| Settings changed when a file was opened | The file's workbook restored the settings it was last reduced with; the message lists them, old → new ([chapter 11](11_saving.md#reopening-a-file)) |
| GID Patch stops at a level | The level shares no β with the level below, or the frames are not a GID set. See [chapter 6](06_gid.md#levels-that-do-not-overlap) |
| Export GID refuses | Set Axes to Angles or Q first |
| Fit lines' rows are in another colour | The sum's line failed its check, so each spectrum was fitted at the detector's width (the fallback), or with Fallback off is the unchecked fit. The rows' tooltip says why. Set **Detector noise** for your detector ([chapter 8](08_fluorescence.md#when-the-sum-shows-no-credible-line)) |
| A row reads "< …" or "[…, …]" instead of a number | No number could be given (since Fit lines' move to the one engine, only where the input is missing); that is the spectrum's 95 % interval. Quote the upper end of a "<" |
| Fit lines warns about `#@CHANN` | The MCA file's channel header disagrees with its spectra; the energies may be shifted or stretched. Check the calibration on a known line |
| Fit lines says "no fit in the range" | The Range (in eV) holds no line. Widen it or move it over the line |
| Pressing Fit lines does nothing | A fit is still running: see the status bar, where Cancel stops it |
| Export Spectrum writes nothing | The spectra on show are from the selection before: the new one was refused because the chosen monitor is not in the MCA data. Choose another monitor |
| Live is ticked, and you did not tick it | Live is on by default when a file opens. Untick it once and the next files open without it |
| Nothing is saved, and a yellow light is on | Another reader has the workbook. **File → Ask for the workbook's write access** ([chapter 1](01_window.md#two-readers-on-one-file)). A reader that crashed loses the lock after 3 minutes |
| A saved result says it is out of date | Its scans have grown since. Redo it, or use Live mode, which remakes it |
| The absorber field keeps its value after selecting a scan | from E knows the aluminium foils' factor only at 10.52 keV and below (the copper foils at 30 keV have no known thickness); type the factor ([chapter 2](02_normalisation.md#absorbers)) |
| "Abs=?" in the frame list | The absorber setting of that scan cannot be read from the file |
| An axis will not go log | Nothing positive to show on it; the status bar says so |
| A burn's dose is "in photons", not per mm² | No beam height was found; type it ([chapter 9](09_burn_tests.md#dose)) |
| The window is too wide for the screen | Maximise it, and hide the bottom panes from the View menu |

If the reader meets an error it cannot handle, it logs it, says so in Messages, and carries on. Please send
the log with what you did.

## Speed and memory

- **Long tasks** show their progress in the status bar, with a **Cancel** button that stops them after the
  step under way (the frame, the spectrum, the level). The window is left as it was.
- **Worker processes.** When the program opens, it starts a few worker processes in the background for many
  small fits: the burn test's frames, and the σ_Q estimate behind a reflectivity's covariance and ORSO file.
  Long burns then run about 3 × faster on 4 CPUs; the numbers are the same, bit for bit. Each process holds
  about 60–100 MB. **Preferences → Reduction options → Fits on worker processes** turns them off. The
  environment variable `LSS_READER_PROCESSES` sets how many (the CPUs less one, at most 4, by default; 0
  starts none).
- **Threads.** Frames on a network drive are read on several threads, and the GID patch maps its Qz levels
  on threads. `LSS_READER_WORKERS` sets how many (the CPUs, at most 8, by default; 1 turns them off). The
  numbers never depend on the threads or the processes.
- **Maps** on screen are drawn pixel by pixel by default, which is faster. **Preferences → Plotting** chooses
  Smooth for the screen, and how maps look in saved figures (smooth by default). No number changes either way.
- **Switches for what starts by itself:** `LSS_READER_LIVE_AT_OPEN=0` never ticks Live when a file opens;
  `LSS_READER_GID_AUTO_BURN=0` never starts a GID burn's burn test by itself; `LSS_READER_DRAW_HIDDEN=1` draws
  every plot at once, as before, even on hidden tabs.

## Older reductions to redo

Results made with older versions of the reader may differ in these cases:

- **Images and cuts of frames taken through absorbers**, reduced before 17 November 2026. The original
  program used an absorber factor of 1.606 per unit for some actions and 1.42 for others in the same
  session, depending on what had been done first. Frames at absorber setting 0 are unaffected.
- **Data taken through absorbers at energies other than 10 keV** (for example 6.21, 7.51 or 9.9 keV),
  reduced before 18 November 2026, when the absorber factor began to follow the energy. Before, the
  10 keV factor was used unless you typed another.
- **Reflectivity error bars** made before 28 November 2026 used the legacy error model; the default since
  then (Budget) gives error bars about 8 % larger, with the same values
  ([chapter 2](02_normalisation.md#the-error-model)). Until 8 December 2026 the Budget default was the
  counting scale 1.12 alone (error bars about 11 % larger than legacy); it is now 1.08 with an excess
  fraction of 0.135 %, which makes the brightest points' error bars larger and the rest about the same.
- **Reflectivity error bars after a Ref Patch, made before 8 December 2026,** had no between-scan step error
  unless you ticked it, and the step errors of the stitched curve were the fit's own, about 10 % small.
  A recipe saved before remakes with the between-scan error off
  ([chapter 5](05_reflectivity.md#how-a-join-is-fitted)).
- **MCA energies** before 1 December 2026 were one channel higher, for files with a `#@CHANN` line.
- **Fit lines** results made before 3 December 2026: the series was fitted over about ±1.1 line widths
  instead of the whole Range, which read high with errors 2–3 × too large; weak spectra were refused instead
  of given the fallback.
- **PILATUS3 200K frames** (the NX school frames among them) read before 3 December 2026: the flat field was
  not applied exactly, and the errors were √(value). On NX 6–9 the change in R is −0.08 % median, −0.30 % at
  most.

Reflectivity patches are joined by a fitted factor at each overlap, so their shape is largely unaffected; the
absolute scale of single frames, cuts and fluorescence intensities is.

## What the reader does not do yet

- **Resolution.** R_F is not convolved with the Qz resolution, so a proposed Qoff partly reflects the
  rounded edge ([chapter 5](05_reflectivity.md#rr_f-qc-and-qoff)). The ORSO file's sQz leaves out the part of
  the resolution that grows with Qz.
- **Per second.** Results are per monitor count. Counts per second are shown on SpecPlot (**per s**) and in
  the box close-up, to judge saturation and absorbers.
- **Scripts** cannot yet subtract background frames or make GISAXS.
- **Detectors:** the reader reads the Pilatus 100K, the PILATUS3 200K, the Pilatus 1M (its frames from
  `pilatus1m/`), and the MCA files of the fluorescence detectors. The Bruker CCD is no longer supported.
- **Rates:** for PILATUS3 frames whose flat field the reader holds (today the 200K at a 4.5 keV threshold),
  it follows camserver's rate correction and marks saturated pixels from the frame's header. For other
  frames, whether the counts were corrected for rate is not known; the saturation marks are a guide
  ([chapter 4](04_frames.md#saturation)). Nothing on screen says which kind a frame is.
- **Fluorescence burns** cannot be analysed in the burn window; only Pilatus burns can.
- **Fit lines:** with **Method from the conditions** on (Fit setup › Statistics), the fit bench's best methods
  for a series are not in the reader. Results made with the Fit setup's Model "per-element" or "fit-lines", or
  whose main result is Combined, are not scripted and not remade by Live
  ([chapter 8](08_fluorescence.md#the-main-result-the-sum-or-combined)).
- **Fit setup:** the model line under the preset bar still reads "no fit yet" after a fit; the last result above
  the Fit lines button and the Messages pane say what was fitted. The rows Fit check partner and Merge window
  (Checks and output) are kept with the preset but not used yet: the Fit check's **partner ±** box and the Merge
  window set those values.
- **File → Export all** writes kinds other than reflectivity as their saved columns, not yet in the formats of
  their own Export buttons.
- **Unscaled GID seams:** a map joined without overlap has counting-only errors and an unchecked scale
  across the seam.

The physics behind each method, and the open questions, are recorded in `docs/physics_notes.md` and
`docs/PHYSICS_ISSUES.md`; why each default was chosen is in `docs/OUTPUT_DECISIONS.md`.
