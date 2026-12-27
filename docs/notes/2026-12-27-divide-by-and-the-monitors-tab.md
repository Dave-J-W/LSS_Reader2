# 2026-12-27: what every experiment divides by, and the norm badge's dialog (#921, #918, part 1)

## The owner's words, 2026-12-26
- "Yes, everything follows monitors tab. But allow users to not use monc at all."
- "Add a monp option, simplify the 'everything divides by it' sentence and show me the dialog."
- "Monp gain should also have gain correction but it almost never changes. Monp error can be the same 0.04 percent."
- "If you can't find it then leave a note in dialog as greyed out for monp gain."
- "1. I'm still not sure how absorber correction works across the whole reader. Add some details about that to the
  monitor panel. 2. Alignment scans often use monc as a detector. Show me the 'row'. 3. Remember between sessions and
  sure, use that color tag."
- "Yes, build it with those proposals. But gid tick on by default." The proposals: Alignment keeps its own monitor
  row; "Nothing" changes only the divisor (each experiment's absorbers as before); the GID tick (asked off, set on).

## What was built
- **Core, `lss_core/divisor.py`:** `divide_by` on `reflectivity`, `gid` (with `gid_frames`, `gid_background`),
  `cut`, `gioxs`, `gioxs_frame`, `gisaxs`, `gisaxs_frame`, `gisaxs_cut`, `gisaxs_track` and `fluorescence`.
  - It takes `None`/'Monc' (as before, to the bit), 'Monp', 'time' or 'none'.
  - The frame records' `monitor` holds the divisor (`Experiment.frames`), and `_scan_gain` gives that divisor's gain.
  - `divisor.error_model` drops the monitor's error part for the counting time and nothing, and refuses them with the
    legacy error model.
  - Reflectivity's and Fluorescence's monitor rules keep their witness over Monc.
  - Fluorescence takes Monp from the scan's own column (the MCA files record only Monc, Monb, Mond) and the count time
    from each spectrum's real time. Its "nothing" keeps real/live and the absorbers; its old `monitor=None` path did
    not.
  - `exp.curve` never divides a column by itself, and takes a Seconds column as exact.
  - `GIDParams.gain` (default False) multiplies each GID frame by its divisor's gain.
  - `spec_routines` reads `#M Monp Gain` should a file record it.
- **Recipes:** `divide_by` is written only when not Monc (`divisor.script_kw`), so every recipe of the default reads
  as before. The GISAXS, GIOXS, cut and Fluorescence recipe writers take it; GID's goes through `more`.
- **Layout, `expgui/divide.py`:**
  - One value (`by`, `gain`, `gain_monp`, `gid_absorbers`), kept in the preferences as `exp_normalisation` (declared
    in `OPTIONAL`, or the loader would drop it) and pushed into every experiment's settings, as the monitor model is.
  - Reflectivity, GID, GIXOS, GISAXS and Fluorescence (not EXAFS) pass it. GID's map key names it.
  - Alignment's row is set from it and can still be changed there; "/ gain" is live for Monc or Monp, "/ photon" for
    Monc only.
- **Dialog, `expgui/normdialog.py`:** "Monitors and detectors", its Monitors tab as the last mockup. It is made hidden
  with the window (the parity test finds its widgets) and opened by the norm badge.
  - The norm badge names the choice and turns orange off its page's default.
  - On GID it adds "· absorbers out" or "· absorbers in"; on Reflectivity it names no gain, which the patch takes out
    with each scan's level.
  - The owner, 2026-12-27: "The normalization badge is the most important and does not have an arbitrary 24 limit",
    so its words have no length limit (every other badge keeps 24 characters). A first build had put GID's absorbers in
    a badge of their own to fit.
- **Records:** the parity table's `normalisation` gap is hosted (4 rows). Addendum entries `exp.norm.*`, the
  `OUTPUT_DECISIONS` row of 2026-12-27, invariant I56, SCRIPTING and MANUAL_NOTES.

## Measured (public NX file, 2026-12-27)
- **Reflectivity, scans 6-9:** with `divide_by` Monc the result is identical to the default, to the bit. R divided by
  Monp, the counting time or nothing, over R divided by Monc, is 1.00 below Qc and falls to 0.42 at the run's top
  (median 0.62).
  - Monc falls with Qz along each scan while Monp stays flat (`docs/physics_notes.md`), and the patch joins only scan
    to scan.
  - So Monc stays the right default for reflectivity, and the Addendum says so under Divide by.
- **GID, scan 11** (#A 12, 10 keV): "absorbers out" multiplies every cell by 99.72, which is 1/T(12) of the calibrated
  foils. The gain at NX's 5 µA/V is ×1 (identical).
- **Fluorescence (synthetic set):** dividing by the counting time gives the Monc result × Monc/real time; dividing by
  nothing gives it × Monc (tested to 1e-12).
- **Tests:** the 268 existing tests of the reductions touched pass; `test_divide_by.py` (12) and
  `test_expgui_divide.py` (6) pass.

## Corrected on the way
The note of 2026-12-26 (`2026-12-26-normalisation-and-the-pilatus-flat-field.md`) said that GID maps take the Monc
gain. They did not: `GIDParams.normalise` 'monitor' scales a frame by 1, and `monitor_gain` reached only the
background's scale. With the Monitors tab's gain the layout's GID maps now take it (`GIDParams.gain`). The old GUI and
scripts that don't set it keep "per Monc count".

## Not in this part
- The Pilatus tab: "As measured", which makes the layout follow `pilatus_ff_legacy`; full counters; this run.
- The SDD/Vortex tab: pile-up and τ per detector; #890's question 3 is still with the owner.
- Dynamics (burns, the GISAXS and diffuse tracks), the Raw data views, the dose and EXAFS keep Monc (EXAFS's μ = I_f/I_0 needs a monitor).
