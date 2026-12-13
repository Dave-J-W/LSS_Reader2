# The experiment layout: GIXOS & diffuse functional, the GIOXS reduction in lss_core

- **Date, who:** 2026-12-12, GUI manager (issue #399, the Experiment layout in full: every experiment functional,
  in the order Alignment, Fluorescence, GID, GIXOS, GISAXS; this is part 4, GIXOS & diffuse)
- **Answer:** part 4 is built: GIXOS & diffuse's four pages work on a real file, over `lss_core`.
  - **The GIOXS reduction moved into the core** (`lss_core.gioxs`, `Experiment.gioxs`). The main window's
    `pilGioxsRun` now calls it, with its window unchanged: a golden of the window's profiles was written before the
    move and still passes to 1e-12.
  - **`Experiment.cut(background=…, background_factor=…, ignore_negative=…)`**: each normalised frame minus the
    factor times the background image, equal to the window's Line/Area Cuts with a background (variance e² +
    factor² σ_B², the budget model's monitor terms of B with the sign −factor).
  - **`Experiment.gioxs_frame`**: the mean frame that Raw data shows, with the direct beam, the default band and
    each frame's Qz and Monc; its band sum is the GIOXS profile of one group, bit for bit.
  - **`Experiment.diffuse_track`**: the band's intensity frame by frame against time, with its trend test. Its error
    is exact: the cut's points are independent in counting, but in the budget model each frame's monitor amplitude
    moves every point of that frame, and the background's amplitudes move every point of every frame; so the
    amplitudes are summed linearly over the points, then in quadrature. The trend test is given the part of σ that
    differs from frame to frame (σ_frame, the background's common part left out).
  - **The pages** (`expgui/gixos.py`): Raw data (mean frame, direct beam, band dragged on it, double-click clears);
    Reduce & fit (profiles against Qz, the summed diffuse cut against an axis, Save, Export, and a notice naming
    the three things that wait for a method: diffuse against Qz at a fixed offset, the Yoneda wings, the beam-stop
    mask); Dynamics (the track, Clock or Exposure time, the trend verdict); Compare (saved profiles or saved
    diffuse cuts, a linear ratio to the first ticked).
  - **The defaults** (`docs/OUTPUT_DECISIONS.md`): all selected frames in one group, 1 point averaged, the band the
    direct beam's column ± 4, no background unless one is named, the cut's axis β − α, the cut saved as kind 'line
    cut'. The Input box always shows the list of every scan for GIXOS (main man, relaying the owner, 2026-12-12).
- **How it is known:**
  - test: `tests/test_gioxs_core.py` (the window's golden written before the move, the core against it; the
    band, empty background, progress, recipe remade by `live`, the mean frame), `tests/test_cut_background.py` (the
    core's cut equals the window's, both error models, four directions, factors 1, 0.7 and 3), `tests/test_diffuse_track.py`
    (the track against a brute-force reference, and against 100 Poisson replicates of a known truth: the pulls' SD
    0.93–1.07, the points added in quadrature alone give pulls 1.15 × too wide, their error 0.87 × the exact one; the quick `_smoke` version), `tests/test_expgui_gixos.py` (each
    page equals the core, saved once, exported, both hierarchies, a closed window, the drag and the double-click).
  - reading only: the window's GIOXS dialog still holds its own warnings and drawing; Compare's listing of every
    'line cut' (the workbook cannot tell which page saved one).
  - private: (filled in by the controller)
- **Found:** issue #605 (a bug report on the Line/Area Cuts): `cuts.frame_cut` adds one to an ROI that `plotHint`
  and `plotVint` already treat as inclusive, so a cut of columns a–b sums a to b + 1 (rows likewise) in the main
  window, in `Experiment.cut` and so in the layout's diffuse cut and track. Known by test (on the synthetic set the
  cut matched columns 43–52 where the band was 43–51) and by reading. It is not fixed in part 4, because it changes
  the window's numbers; it gets its own fix right after, and the layout's tooltips say what is summed meanwhile.
- **Open** (rule 6):
  - The budget error model's monitor term is left out of the GIOXS profile's errors, as the window always did (about
    0.04 % of a frame's sum on the synthetic set; known by reading and by the track test, which carries it). Kept
    as coded for window parity; to ask the owner whether to add it (`docs/UNCERTAINTY.md`).
  - Whether the GIOXS profile should take the pinhole Qz axis, as GID does, instead of the window's axis from the
    header distance (known by reading; kept as coded).
  - `compare` on the track is given σ_frame, not σ, a trade-off to confirm (`docs/OUTPUT_DECISIONS.md`).
  - Reduce & fit takes no single background points (whole scans only), and no keep of the normalised frames between
    band drags (a drag reads the frames again, quick on the synthetic set; real sets are timed by the private test).
