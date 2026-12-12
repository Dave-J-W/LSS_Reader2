# The experiment layout: GID functional, the peak table and the recipes in lss_core

- **Date, who:** 2026-12-12, GUI manager (#399 part 3; the owner, 2026-12-10: every experiment of the layout
  functional, in the order Alignment, Fluorescence, GID, GIXOS, GISAXS)
- **Answer:** part 3 of the plan is built: GID's four pages work on a real file, over `lss_core`.
  - **Where each number comes from.** The chain, all in the core, the pages only draw it:
    - frames, then `Experiment.gid` (the map, `GIDResult`), then `GIDResult.products('Q')` (the Qxy and Qz meshes);
    - `cut('Q H', band)` (the Qxy cut over a Qz band), then `fit_cut` with the window's Fit options (the same
      `peaks.FitOptions` the main window's "Fit peaks" holds), then `cut_distance_errors` (the error of the
      distance from the pinhole geometry), then `gidpeaks.peak_rows` (the table: centre, FWHM, area, d from the
      total sigma, the coherence length);
    - the rod, `cut('Q V', band)`, at the strongest peak (centre ± FWHM/2) or over the whole map when no peak was
      fitted;
    - Raw data: `Experiment.gid_views` (the frames fixed in 2θ, the usable pinhole columns, Monc) and
      `gid_view_image`;
    - Dynamics: `Experiment.dynamics` (the peaks followed against time, the dose in photons) and
      `Experiment.burn` (the existing burn test, its verdict only);
    - Compare: the saved cuts overlaid and `compare.peak_positions` (a peak's position against sample position;
      pixel cuts stay on their own columns, only Qxy cuts' peaks are plotted).
  - **The two band defaults the owner confirmed on 2026-12-12:** the Qz band of the Qxy cut is the whole map, and
    the rod's Qxy band is the strongest peak's centre ± FWHM/2. Both can be typed; the cut zone can also be dragged
    on the map, and a band that holds no row is said so and not fitted.
  - **What stays in the main window** (known by reading the code only): background frames, a typed direct beam, bad
    pixels, frame subsets. The window's `updatePilGIDCutData` still holds its own copy of the cut arithmetic
    (#598).
  - **Moved into `lss_core`**, each pinned by files written by the main window before the move
    (`tests/test_gid_script_window.py`, `tests/reference/gid_script_window/`: recipes and cut items to rel 1e-9,
    words exact): `gidpeaks` (bands, peak rows, d and coherence from one helper that `PeakTrack` also uses, bit for
    bit), `gid.script`, `cut_script`, `cut_item`, `Experiment.dynamics` with its recipe, `burn.script`,
    `Experiment.gid_views`, `compare.peak_positions`.
  - **Saved once** per settings with a recipe `live` remakes (the map, the cut with its fits, the rod, the run, the
    burn test); Export writes the window's three Save GID files, both cuts and the peak table.
- **How it is known:** test: `tests/test_expgui_gid.py` (synthetic pinhole set and NX school: the page equals the
  core, saved once, exported, both hierarchies, a closed window, an empty file, an output folder), the golden tests
  above. The private test `tests/test_private_expgui_gid.py` is the merge gate on real data (rule 16): per file it
  compares the page's map and peak table with the core to rtol 1e-6 and its cut and rod to 1e-10, remakes the cut
  from its recipe, compares the main window's GID Patch map where its settings are the page's, compares Dynamics'
  run and burn test with `Experiment.dynamics` and `Experiment.burn`, reads Raw data's frames and draws every page. An error the page
  kept is judged by where it was raised (under `lss_core/` the core fails too; elsewhere in this repository, or a
  TypeError, AttributeError or NameError anywhere, is a failure), a public test pins that judging. Counts only are
  printed.
  Private run (one group's beamtimes on the owner's share, 2026-12-12): 5 files with a GID series or burn, 3
  tested; 7 series compared with the core: 2 maps (5 peaks, 2 recipes remade, both maps equal to the main window's
  GID Patch), 5 burns; errors by origin: the core 10 refusals (GIDError 2, ValueError 8), the page 0; 0 failures.
- **Found:** the private run showed that the core's GID frames failed on a header with no pinhole distance (a
  Pilatus 1M scan). It now takes the sample distance, as the main window does (OUTPUT_DECISIONS, F17).
  - It also showed that a centre or FWHM panel of Dynamics reaching 0 or below made its d or coherence axis raise on
    drawing (#599, also by panning); the axes now take finite transforms (`gidpeaks.secondary_d`,
    `secondary_coherence`; test: `tests/test_gui_dynamics.py`).
- **Open** (known by reading only, rule 6): a dose axis for Dynamics other than photons; the window's copy of the
  cut arithmetic (`updatePilGIDCutData`) to be replaced by the core's (#598); the main window's Dynamics save writes
  no recipe, while the page's does (#600); GIXOS & diffuse and GISAXS are still mock.
