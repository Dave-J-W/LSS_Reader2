# The experiment layout: GISAXS functional, the q map and its cuts in the core

- **Date, who:** 2026-12-15, GUI manager (issue #399, the experiment layout in full: every experiment functional, in
  the order Alignment, Fluorescence, GID, GIXOS, GISAXS; this is part 5, GISAXS, built locally and reaching `main`
  only after the v2.1.8 tag (the release of the reader that holds the previous parts), as the owner decided on 2026-12-14
  by a menu)
- **Answer:** part 5 is built: GISAXS's four pages work over `lss_core`, so far on synthetic data only (the synthetic
  beamtime of the test suite); the private test on real GISAXS files (rule 16) has not been run yet.
  - **The q map moved unchanged.** The main window's "Show GISAXS" arithmetic (`MainWindow.showPilGISAXS`) now lives
    in `lss_core.gisaxs` (`qmap`), with the frames read by `Experiment.gisaxs` (and `Experiment.gisaxs_frame`, the
    frame before it is regridded, which a page that only shows the frame calls). The window calls the same
    functions. A golden of the window's map, the exported `_gisaxs.txt` and its cuts, written before the move on the
    synthetic beamtime, still passes, and `Experiment.gisaxs` is checked against the same golden in the same way:
    Qxy and Qz to 1e-12 in every cell; the data and error to 1e-12 in every cell but at most 0.5 % of them, which a
    flipped triangulation diagonal may change on another platform (none may differ on Windows, where the golden was
    made, and none does); the export by its numbers at the precision it prints, and on Windows by its text exactly.
    The map's defaults are the window's: per Monc, ΣN/ΣM when frames are summed, the raw mean with the
    preference `gisaxs_raw_counts`, the geometry from the SPEC header unless typed, the pinhole box ticked.
  - **The map's own error per cell is left as it is** (ruling 2 of this part's plan, the plan's own decision that the map's σ stays the window's). The map still carries the pixels' σ
    regridded linearly, as the window has always drawn and exported it. Changing it is not part of this part; the
    exact error is given where it matters, for a band's sum (next point).
  - **Two defects of the window's GISAXS-view cuts were found while reading, and fixed in two commits.**
    - *The band's last bin was left out.* The window summed up to, but not including, the last bin at or below the
      upper limit; the cut now sums every bin in the band, as `Experiment.cut` does since #605 (the report that a
      reflectivity-frame cut summed one row or column more than the range typed, fixed 2026-12-13). On the synthetic
      set a qy cut's total moves 0.8193 → 0.8249 and a qz cut's 0.8321 → 0.8464.
    - *The cut's σ treated neighbouring cells as independent.* They interpolate the same pixels, so the old
      quadrature sum was wrong, and in a direction that depends on the cut: **too small for a qz cut** (summed across
      Qxy, where the map's cells are finer than the pixels and share them) and **too large for a qy cut** (summed
      down Qz, whose grid rows match the pixel rows, so each cell averages the noise of two neighbouring pixels of
      its row). The plan first said "too small" for both; the direction was found when the exact error was built. The
      exact σ comes from the regridding's weight matrix W (cells × pixels): a band's variance is Σ_p a_p² σ_p², a_p
      the band's summed weights. On the synthetic set the exact σ is about 0.79–0.81 × the old for the
      median point of a qy cut (the old was too large) and about 1.35–1.61 × the old for a qz cut (the old was too
      small; one frame: ×1.41). Single points at the map's edges range wider (qz up to ×1.8).
  - **Dynamics** (`Experiment.gisaxs_track`): per frame the map of that frame alone and its cut over a band set by
    hand; the intensity is the cut's points summed with the exact σ, and the position is the intensity-weighted
    centroid along the cut's axis, with its σ from the delta method on the cut's full covariance. The position has no
    fit and no threshold, and is NaN where the band's sum is not above 0, with a note naming the frames. The trend
    test is `trends.compare` with its defaults.
  - **Raw counts with a background are refused.** A background is subtracted per Monc, so the core, and the page,
    refuse `raw_counts=True` with a background and say how to clear it (clear the Background, or untick the
    preference). Nothing is subtracted from raw counts silently.
  - **A band with no pixel under it gives NaN.** When every weight of a band is 0, its sum is only the 1e-10 fill and
    its error exactly 0; the track now gives NaN for the sum, the error and the centroid, and a note names the
    frames, never a 0 error to `trends.compare`. There is no threshold.
  - **The track's background part is only partly common where the geometries differ.** One background is subtracted
    from every frame; where the frames share a geometry its error moves every frame's sum together, so the trend
    test is given σ without it. Where the frames' headers differ, each frame's map regrids the background with its
    own geometry, so the part is only partly common; the test is given σ with all of `shared` removed, a slight
    understatement of the frame-to-frame error. The error bars drawn are whole.
  - **#676 (the window's "use SPEC values" direct-beam column).** In the window's GISAXS code a line takes the beam's
    column as NCOLS − DBPos[1]; it fails on a list and the failure is swallowed, so the window has always used the
    other expression it also holds, NCOLS − 1 − DBPos[1], which is also `Experiment.cut`'s. The core follows what the
    window uses (NCOLS − 1 − DBPos), so the page and the window agree. The dead line in the window is left, and is
    issue #676.
  - **What waits for a method** (a card on Reduce & fit says so; the why is in its tooltip): the Yoneda-band finder,
    the DWBA refraction correction (the distorted-wave Born approximation, which would correct the angles for
    refraction at the surface) and the beam-stop mask (F104, the owner's GISAXS feature request; #279, the
    issue evaluating BornAgain, a scattering-simulation program, for GISAXS). Bands are typed or dragged, never chosen for the user.
  - **The pages** (`expgui/gisaxs.py`): Raw data (the frame, raw counts or per Monc, log colour, the direct beam,
    Monc and absorber per frame, the Geometry group), Reduce & fit (the map, a qy cut in a Qz band and a qz cut in a
    Qxy band, Save as kinds `gisaxs map` and `gisaxs cut`, Export of `_gisaxs.txt` and each cut; the map is saved as
    its recipe and a summary, with no grid, after the final review measured a whole grid taking seconds per save in
    the window's thread: Export writes the cells and the recipe remakes them), Dynamics (the
    track, Clock or Exposure time, the trend verdict) and Compare (saved qy and qz cuts overlaid by direction with a
    linear ratio to the first ticked of that direction). The recipes of all three results are remade by
    `lss_core.live`. Nothing is computed in `expgui/`.
- **How it is known:**
  - test: `tests/test_gisaxs_core.py` (`test_window_gisaxs_golden`, written before the move;
    `test_experiment_gisaxs_is_the_windows_golden`; `test_cut_includes_both_ends_of_the_band`;
    `test_the_cut_error_is_the_dense_variance_formula`;
    `test_the_cut_error_matches_a_monte_carlo_of_poisson_frames` (3000 Poisson frames, every point's spread within 4
    sampling errors of the exact σ, which the old value is outside of);
    `test_the_track_is_the_cut_of_each_frame_summed_by_hand`;
    `test_the_centroid_and_its_sigma_match_a_monte_carlo_of_poisson_frames`;
    `test_a_band_with_no_pixel_under_it_has_no_sum_no_error_and_no_position`; the recipes remade by `live`),
    `tests/test_expgui_gisaxs.py` (each page equals the core, a dragged and a typed band give one cut, saved once,
    exported into the output folder, raw counts with a background refused, both hierarchies, a closed window).
    All on the synthetic beamtime of the test suite.
  - run: the ratios above were measured on the synthetic set by the tests' own numbers (the OUTPUT_DECISIONS
    rows give the before and after values); the golden compares the window and the core with the window before the move (1e-12, with the cell allowance
    above, none used on Windows). The track's
    numbers are in the `docs/UNCERTAINTY.md` row for it: the exact σ of the summed band is 1.61–1.67 × the points
    added in quadrature for a qy cut and 1.00 × for a qz cut, and the centroid's σ is 0.47–0.87 % of its value.
  - reading only: that the window's NCOLS − DBPos[1] line is dead and always raises (#676); that the pinhole box's
    effect on real GISAXS maps is as the tooltip says (see Open); that the mock-page code left behind in
    `expgui/figures.py` and `expgui/window.py` (the mock figures and the label, reachable now only when a module
    fails to load) is no longer needed by any experiment (#681).
  - private: not yet. The private test on real GISAXS data (`tests/test_private_expgui_gisaxs.py`, rule 16) is run by
    the controller on the owner's PC; its result ("private: N passed on <sha>") belongs to the pull request, not to
    this note.
- **Numbers that changed** (rule 1): the two cut fixes only, in the main window's GISAXS view and in the layout
  alike. Before → after on the synthetic set: the qy cut's total 0.8193 → 0.8249, the qz cut's 0.8321 → 0.8464 (band
  ends included); the qy cut's σ mean 2.474e-4 → 2.002e-4 and the qz cut's σ 1.600e-4 → 2.248e-4 (the exact error).
  The map, its per-cell σ and `_gisaxs.txt` are unchanged. The rows are in `docs/OUTPUT_DECISIONS.md` (2026-12-15:
  "include both ends of the band" and "cut error is exact"); the Dynamics track and its centroid are new output with
  a row of their own, as are the map's defaults moved unchanged.
- **Open** (rule 6):
  - **Ruling 1, the pinhole distance at small Det_Th.** The page and the core take the pinhole box with the window's
    meaning: ticked, the horizontal angle uses the S4–S5 pinhole distance **at every Det_Th**, whereas
    `Experiment.cut` takes it only above Det_Th 1°. GISAXS's Det_Th is under 1°, so the two rules differ there. The
    page keeps the window's default (ticked) so that one map gives one number; which distance a GISAXS map at Det_Th
    under 1° should use is the owner's to say. It is asked as #682, the question to the owner: below Det_Th 1°, should a GISAXS map's Qxy use the pinhole distance or the sample–detector distance?, waiting on the owner, with
    the sizes on the synthetic set; the tooltip of the box says the owner has not yet chosen.
  - **#681, mock-page code left behind.** With GISAXS functional, every stage of all five experiments has a real
    page. The mock figures (`expgui/figures.py`) and parts of the mock-page paths in `expgui/window.py` remain and
    are not removed here; #681 is the issue that removes the code no experiment uses now.
  - **GISAXS-1 has no background** (the class named by `docs/studies/gisaxs_gioxs_inventory/summary.md`: single
    exposures at α below the critical angle, Det_Th under 1°, wide S4 and S5), so the Background field was tested on
    synthetic frames only, and the study (reading headers only) saw the brightest column about five columns from where the header's DBPos and
    distance predict it, and could not say whether the header's DBPos or its distance is wrong; the page offers typed
    geometry and does not say which is right.
