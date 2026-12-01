# The normalisation controls: one Normalize box, a source list with Monc Photons, per s on its own, the badge's menu

- **Date, who:** 2026-11-30, GUI manager. The owner asked for it on the SpecPlot row
  "☑ N: [Monc] ☑ / gain ☐ / photon ☐ per s" ([#292](https://github.com/Dave-J-W/LSS_Reader2/issues/292)):
  > this should be the default normalization. Hide the monc gain option in the badge menu […]. The little badge
  > that says things like '/ Monc / gain' should be a clickable badge that makes the normalization options
  > clearer to understand and accessible from anywhere in GUI. […] one normalize yes/no checkbox, the source
  > dropdown (this is where to put the photons/s normalization, call it 'Monc Photons'), and then the 'per
  > second' checkbox, which should not change the normalize yes/no state.
- **What the controls did before** (measured, NX school scan 6, Y = Pilatus):
  - **N** (no text) and the **"N:" list** were the SpecPlot's own display: Y / column × gain factor. On by
    default with Monc: y[5] = 0.7723.
  - **"/ gain" and "/ photon"** were one setting for the whole window, mirrored on the SpecPlot and MCA tabs.
    They changed the spectra, SPEC plots, cuts, GID, frames at one Qz and background-subtracted frames, but not
    Ref Patch.
    - Ticking "/ photon" ticked "/ gain"; unticking "/ gain" unticked "/ photon".
    - The gain was off by default, and the badge read "/ Monc".
    - "/ photon" gave y[5] = 1.768e-08 per incident photon; with N off it did nothing to Pilatus.
  - **"per s" and N unticked each other.** Per s alone gave y[5] = 8.43e4 counts/s; with "/ photon", Monc
    showed as 4.77e12 photons/s.
  - **The badge** click only switched to the SpecPlot tab.
  - **The Y axis** never said what it was divided by.
- **The owner's answers to two questions (same day):**
  1. **Both ticked:** "Gray out 'Per second' and show it as checked when time is already being divided out."
     A monitor counts over the same time as the detector, so N/M has no counting time left in it.
     - Built: per s is greyed out and shown ticked while Normalize divides by a counter. "Counter" here means
       Seconds, Monc Photons, or a column from the first of Epoch and Seconds on, Epoch itself excepted.
     - The user's own setting comes back when Normalize is unticked.
     - Normalized by a position (H, K, L, a motor), per s applies: the rate over the position.
  2. **Monc Photons** is one window-wide setting, as "/ photon" was (the recommended choice). Picking it in the
     SpecPlot source, the MCA list or the badge menu sets it everywhere; picking Monc clears it, and the gain
     returns to its own setting.
- **What changed:**
  - **The SpecPlot row** is "☑ Normalize by [source ▾] ☐ per s". "Monc Photons" comes after Monc in the
    SpecPlot and MCA lists, and the Y axis says what it is divided by.
  - **The gain correction is on by default** and lives in the badge's menu. That menu opens where the badge
    is, on any tab. It holds the monitor (Monc / Monc Photons), the gain correction, and the SpecPlot's
    Normalize and per s, each with a tooltip.
  - **A file with no "#M Monc Gain" at all** gets no message (nothing to correct); the monitor badge's tooltip
    says so. A scan without a gain in a file that records gains still gets its warning.
- **How it is known:** run (the probe above, before and after); tests:
  - `tests/test_gui_badges.py` (the default "/ Monc / gain", the menu on the MCA tab);
  - `tests/test_gui_per_second.py` (greyed out and shown ticked, the choice kept, the rate over L);
  - `tests/test_monitor_gain.py` and `tests/test_per_photon.py` (the same factors through the menu and the
    lists).
- **Numbers that changed** (rule 1):
  - Values normalised by Monc change by S_ref/S. That is ×1 at 5 µA/V, so NX school is unchanged (all 15
    scans record 5 uA/V); ×25 at 200 nA/V; ×0.5 at 10 µA/V.
  - Files that record no gain are unchanged.
  - `OUTPUT_DECISIONS` has a dated row (2026-11-30) and an updated Monitor gain default.
- **Invariants:** none new. The gain factor at the reference gain is 1.0 exactly by its definition
  (`lss_core.monitor.gain_factor`, S_ref/S), and `test_gui_per_second` checks it on NX scan 6.
