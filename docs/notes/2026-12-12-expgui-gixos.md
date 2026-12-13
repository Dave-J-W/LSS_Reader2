# The experiment layout: GIXOS & diffuse functional, the GIOXS reduction in lss_core

- **Date, who:** 2026-12-12, GUI manager (issue #399, the Experiment layout in full: every experiment functional,
  in the order Alignment, Fluorescence, GID, GIXOS, GISAXS; this is part 4, GIXOS & diffuse)
- **Answer:** part 4 is built: GIXOS & diffuse's four pages work on a real file, over `lss_core`.
  - **The GIOXS reduction moved into the core** (`lss_core.gioxs`, `Experiment.gioxs`). The main window's
    `pilGioxsRun` now calls it, with its window unchanged: a golden of the window's profiles was written before the
    move and still passes to 1e-12.
  - **One deliberate change, from the final review: the background is taken on the sample's rows.** In the core and
    so in the window alike, the background's profile is summed over the same columns and given the sample frames'
    Qz axis (their incidence, true incidence, distance, wavelength and direct beam), so it is subtracted pixel row
    by pixel row, as the diffuse cut on the same page subtracts its background image pixel by pixel. Before, the
    window put the background on the axis of its own recorded incidence and interpolated it onto the sample's Qz. A
    background taken with the sample lowered often records α ≈ 0, and on its own axis it then sat about 2α_true away
    in exit angle (about 11 rows at 551 mm for α_true ≈ 0.1°). On the synthetic set: unchanged at the same
    geometry (the golden); a background recording α = 0 sat 10.2 rows off and the subtracted profile moves by a
    median 0.84 σ (max 4.1 σ), keeping all 487 rows instead of 476 (`docs/OUTPUT_DECISIONS.md`, before and after).
    Known by test and by a run of the old rule beside the new on the synthetic set.
  - **`Experiment.cut(background=…, background_factor=…, ignore_negative=…)`**: each normalised frame minus the
    factor times the background image, equal to the window's Line/Area Cuts with a background (variance e² +
    factor² σ_B², the budget model's monitor terms of B with the sign −factor). The subtraction is one function,
    `lss_core.normalise.subtract_background`, which the window calls too.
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
    band, empty background, progress, recipe remade by `live`, also off the defaults, the mean frame; a background
    recording α = 0 subtracted on the sample's rows, and the window equal to the core with a background at another
    incidence), `tests/test_cut_background.py` (the
    core's cut equals the window's, both error models, four directions, factors 1, 0.7 and 3), `tests/test_diffuse_track.py`
    (the track against a brute-force reference, and against 100 Poisson replicates of a known truth: the pulls' SD
    0.93–1.07, the points added in quadrature alone give pulls 1.15 × too wide, their error 0.87 × the exact one; the quick `_smoke` version), `tests/test_expgui_gixos.py` (each
    page equals the core, saved once, exported, both hierarchies, a closed window, the drag and the double-click).
  - reading only: the window's GIOXS dialog still holds its own warnings and drawing; Compare's listing of every
    'line cut' (the workbook cannot tell which page saved one).
  - private (`tests/test_private_expgui_gixos.py`, run on the owner's PC on the tree of this part's final commit,
    after the final fix round): 1 passed. Two of the owner's files hold an off-specular set (sample frames and a
    background taken with the sample lowered, at one detector geometry); every sample scan of both, 35 series, was
    reduced on the page and equalled `Experiment.gioxs` and `Experiment.cut`; 3 recipes were remade by `live`, 12
    Dynamics tracks drawn, 2 series equalled the main window's GIOXS dialog; no exception, no failure; a band drag
    took 2.2 s median (the frames are read again from the network share).
- **Found:** issue #605 (a bug report on the Line/Area Cuts): `cuts.frame_cut` adds one to an ROI that `plotHint`
  and `plotVint` already treat as inclusive, so a cut of columns a–b sums a to b + 1 (rows likewise) in the main
  window, in `Experiment.cut` and so in the layout's diffuse cut and track. Known by test (on the synthetic set the
  cut matched columns 43–52 where the band was 43–51) and by reading. It is not fixed in part 4, because it changes
  the window's numbers; it gets its own fix right after, and the layout's tooltips say what is summed meanwhile.
- **Open** (rule 6):
  - The background on the sample's rows is the controller's ruling on the final review's finding; the owner is asked
    to confirm it (the alternative: the background's own incidence, interpolated, as the window did). On the owner's
    files every background records α = 0; above the horizon the change is a median 0.25 σ (5 % of points beyond
    1 σ), the large ones (up to 18 σ) at and below it, where the background's edge now meets the sample's
    (`docs/OUTPUT_DECISIONS.md`; measured on the owner's PC, derived numbers only).
  - The budget error model's monitor term is left out of the GIOXS profile's errors, as the window always did (about
    0.04 % of a frame's sum on the synthetic set; known by reading and by the track test, which carries it). Kept
    as coded for window parity; to ask the owner whether to add it (`docs/UNCERTAINTY.md`).
  - Whether the GIOXS profile should take the pinhole Qz axis, as GID does, instead of the window's axis from the
    header distance (known by reading; kept as coded).
  - `compare` on the track is given σ_frame, not σ, a trade-off to confirm (`docs/OUTPUT_DECISIONS.md`).
  - Reduce & fit takes no single background points (whole scans only), and no keep of the normalised frames between
    band drags (a drag reads the frames again, quick on the synthetic set; real sets are timed by the private test).
