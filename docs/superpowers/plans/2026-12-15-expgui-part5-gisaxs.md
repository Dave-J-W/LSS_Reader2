# Experiment layout, part 5: GISAXS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** make the experiment layout's GISAXS experiment functional (#399; the owner, 2026-12-10: all five
experiments functional, in the order Alignment, Fluorescence, GID, GIXOS, GISAXS). The owner, 2026-12-14, by menu:
GISAXS comes after 2.1.8; it may be planned and built locally, and reaches `main` only after the v2.1.8 tag.
It has these parts:
- **The q map moves out of `MainWindow.showPilGISAXS` into a new `lss_core/gisaxs.py`.**
  - `Experiment.gisaxs` reads the frames from disk and calls it.
  - The window keeps its panel and calls it too. A before/after golden proves the window's numbers unchanged.
  - The window's Export GISAXS (`savePilGISAXS`, `_gisaxs.txt`) writes through the core's `gisaxs.save`.
- **The cuts of the map:** the window's Line/Area Cuts on the GISAXS view (band sums of the regridded map) move into
  `gisaxs.cut`, unchanged first. Then two defects found while reading are fixed, one commit each (Ruling 2).
- **`expgui/gisaxs.py`:**
  - **Raw data:** the frame, raw counts or per Monc (the `gisaxs_raw_counts` preference), log colour, the direct
    beam marked, and Monc and absorber per frame.
  - **Reduce & fit:** the q map; a qy cut in a Qz band and a qz cut in a Qxy band, both bands set by hand (typed, or
    dragged on the map); Save and Export; a card naming what waits for a method: the Yoneda-band finder, the DWBA
    refraction correction and the beam-stop mask (F104, #279).
  - **Dynamics:** a cut band's intensity and position per frame against time, with `trends.compare`.
  - **Compare:** saved qy and qz cuts overlaid, with a linear ratio to the first ticked.
- **A private test on real data,** run by the controller (rule 16).

**Architecture:** parts 1–4 set the pattern, and this part follows it.
- Every number on a page is an `lss_core` call made in a worker thread (`expgui.base.Worker`).
- The model's job makes the map and both cuts at once (`gisaxs_job`). The Raw data and Dynamics pages run their own
  jobs.
- Results are saved once per series and settings into the workbook in the output folder. Each has a recipe that
  `lss_core.live.remake` runs again.
- Nothing is computed in `expgui/`. Nothing is copied out of `mainwindow.py`: it is moved, and the window then calls
  the core.

**Tech Stack:**
- Python 3, PyQt5, numpy and scipy (`scipy.spatial.Delaunay`, `scipy.sparse`).
- matplotlib, via `expgui.base.figure_card`.
- pytest with xdist.
- The synthetic beamtime of the `loaded` fixture (its frames are what `tests/test_gui_gisaxs_view.py` shows) and
  `tests/synth.py` for frames at a small Det_Th with a rod and a band.

**Spec:** `docs/superpowers/specs/2026-12-10-expgui-five-experiments-design.md`, section 5 (GISAXS), with its
Principle, Architecture, Saving, Tests and Coordination sections. The real data set the private test uses is
described, by class only, in `docs/studies/gisaxs_gioxs_inventory/summary.md`: GISAXS-1, one beamtime, single
exposures (2 frames per scan) at α below the critical angle and Det_Th under 1°, wide S4 and S5, no background
taken. Parts 1–4's plans and final reviews show the patterns to follow and the mistakes not to repeat:
- an OUTPUT_DECISIONS row for every new or changed output number;
- a page's own worker follows the series;
- `savedOf` for a page's own saves;
- exceptions counted before `sweep.dispose`;
- the private test judging an error by where it was raised;
- the Stop layer guarded by `PROGRESS`;
- the save key including the file;
- `job_kwargs()` read in the GUI thread;
- the "Making …" status cleared on `job_busy` / `result_made` (#639).

## Global Constraints

- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is public), `Y:\`, a
  network drive, or a folder named `private`.
- Never write a local file path (a drive letter and a home folder) or a user/account name into any committed file,
  docstring, comment, test, MANUAL_NOTES entry or commit message — the repository is public. Refer to the
  interpreter as `git config lss.python`.
- **What may not be done:**
  - Qt in `lss_core`.
  - Edits under `lss_core/fitcore/`.
  - A fit or reduction computed in `expgui/`.
  - Weakening a test.
  - Copying code out of `mainwindow.py`: it is moved.
  - Changing the legacy export fixtures.
- Tests write only under `tmp_path`. One exception: Task 1's golden file, written once by hand with
  `LSS_UPDATE_GISAXS_GOLDEN=1` before the move.
- The owner's rule: where one choice is obviously better but more work, choose it.
- **No verdict, threshold or default the owner has not given.**
  - The map's defaults are the window's: per Monc, ΣN/ΣM when summed, the raw mean with `gisaxs_raw_counts`; the
    geometry from the SPEC header unless typed; the pinhole box ticked (Ruling 1).
  - The Dynamics trend is `trends.compare` with its own defaults; the position is the band's centroid (Ruling 5),
    with no threshold.
  - The pages and the note say what they are.
- **Rule 16:** Task 8's private test is the controller's merge gate ("private: N passed on <sha>"). Implementers
  never run it.
- **Behaviour that stays as it is:** `expgui/refl.py`, `align.py`, `fluo.py`, `gid.py` and `gixos.py`, with their
  pinned objectNames. These tests keep passing unchanged: `tests/test_expgui_refl.py`, `test_expgui_atlas.py`,
  `test_ngui_experiments.py` (except where GISAXS was a mock, Task 6), `test_expgui_align.py`, `test_expgui_fluo.py`,
  `test_expgui_gid.py`, `test_expgui_gixos.py`, `test_expgui_base.py`, `test_expgui_window.py` and
  `test_gui_gisaxs_view.py`.
- **Notices first:** before Tasks 1 and 2 touch `mainwindow.py` and `lss_core/experiment.py`, the controller posts a
  notice on #55.
- **Nothing reaches `main` before the v2.1.8 tag** (the owner, 2026-12-14).
- GUI tests also pass with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.

## Rulings made in planning

1. **The map's geometry stays the window's,** so that the page and the window give one number.
   - Vertical (β): the header's sample-detector distance and DBPos row, with
     β = arctan(−(y_c − row)·pix/D) + arcsin(2 sin α − sin α_true).
   - Horizontal (2θ): Det_Th plus arctan(−(x_c − col)·pix/D_h), where D_h is the S4–S5 pinhole distance when the
     pinhole box is ticked (the window's default) **at every Det_Th**, and the header distance otherwise. `cut`
     takes the pinhole distance only above Det_Th 1°. The two differ for GISAXS, whose Det_Th is under 1°.
   - The core takes `pinhole=True` with the window's meaning, and the page offers the box with that tooltip. A
     follow-up issue asks the owner which distance a GISAXS map at Det_Th under 1° should use, with the sizes on
     the synthetic set.
2. **The cuts are the window's GISAXS-view cuts, moved, then corrected in two separate commits.**
   - First moved as they are (`gisaxs.cut`, the golden of Task 1 covers it).
   - **Defect A, the band's last row or column left out:** the window sums `[ini:fin]`, where `fin` is the last bin
     inside the band, so that bin is dropped. Fixed to include both ends, as `Experiment.cut` does since #605.
   - **Defect B, the cut's error wrong:** the window adds the regridded σ of the cells in quadrature, as if the
     cells were independent. Neighbouring cells interpolate the same pixels, so they are correlated. Fixed with
     the exact error. (Found when it was built: the old σ is too small for the qz cut but too large for the qy cut,
     where interpolating σ linearly along a pixel row overestimates it; the plan first said "too small".) `gisaxs.qmap` keeps the linear interpolation as a sparse weight matrix W (cells × pixels,
     from the Delaunay barycentric coordinates); W·d equals `griddata(..., 'linear', fill_value=1e-10)` to 1e-12.
     A band's sum is (Σ_band W)·d, and its variance is Σ_p (Σ_band W_cp)² σ_p², exact for independent pixels.
   - The window's GISAXS-view cut calls `gisaxs.cut` too, so both windows change together. Each fix has its
     before and after values in an OUTPUT_DECISIONS row.
   - The map's own σ per cell stays the window's (σ regridded linearly). The note says so; changing it is not in
     this part.
3. **Summing and background are the core's existing routes.**
   - Per Monc: each frame normalised as `cut` normalises it (`_frame_normalised`), then ΣN/ΣM over the selected
     frames (`cuts.sum_frames`) when there are several, as `gisaxsData` does.
   - With `raw_counts=True` (the `gisaxs_raw_counts` preference): the raw counts, their mean when summed.
   - `background=` as `cut`'s: {scan: [points]}, `gid_background`'s image, each normalised frame minus
     `background_factor` × B. GISAXS-1 has no background, so the Input box offers the field, as GIXOS does, and an
     empty one means none.
   - "Reject outliers" is not offered on the page; `reject=False`, as `cut`'s default.
4. **Bands are set by hand, typed or dragged.**
   - The qy cut's band is a Qz range, dragged vertically on the map; the qz cut's is a Qxy range, dragged
     horizontally. Same SpanSelector settings as GID and GIXOS: `interactive=True, drag_from_anywhere=False,
     button=1`, the redraw deferred with `QTimer.singleShot(0, ...)`, and only a left double-click clears.
   - With no band, no cut is made, and the card says how to set one. There is no Yoneda finder (it waits for a
     method).
5. **Dynamics: the band's sum and its centroid per frame.**
   - Per frame, the map of that frame alone and the chosen cut's band summed (intensity), with the exact error of
     Ruling 2.
   - The position is the intensity-weighted centroid of the cut along its axis, over the cut's range, with its
     error propagated from the cut's points (cut points are not independent after regridding: the covariance comes
     from W, as in Ruling 2). No fit and no threshold.
   - Times from `Experiment._track_times` (the GIXOS track's: 'clock' or 'exposure').
   - `trends.compare` on the intensity, with its defaults.
   - The new core call is `Experiment.gisaxs_track`, with a recipe that `live` remakes.
6. **Workbook items and recipes.**
   - Kind `gisaxs map` for the map (live method `gisaxs`), kind `gisaxs cut` for each cut (live method
     `gisaxs_cut`), and `gisaxs_track` (kind `other`, as `diffuse_track`).
   - `timeline.RESULT_KINDS` maps `gisaxs` to the new kinds instead of `other`.
   - Export: the map through `gisaxs.save` (the window's `_gisaxs.txt`, `%.4e` four columns), the cuts through
     `cuts.save`, into the output folder.
7. **The geometry used is shown, not judged.** A provenance line under the map gives the distance, DBPos, the
   pinhole distance if used, α and the energy. The study found GISAXS-1's DBPos about five columns off; the page
   offers the window's typed geometry (distance and DBPos) and says nothing about which is right.

## File structure

| File | What changes |
|---|---|
| `lss_core/gisaxs.py` (new) | `Geometry`, `qmap`, the `GISAXSMap` type (with the weight matrix), `cut`, `save`, `script`, `items` |
| `lss_core/experiment.py` | Adds `Experiment.gisaxs`, `Experiment.gisaxs_cut` and `Experiment.gisaxs_track` |
| `lss_core/live.py` | `'gisaxs'`, `'gisaxs_cut'` and `'gisaxs_track'` in `METHODS`, `KINDS` and `ERRORS_METHODS` |
| `lss_core/timeline.py` | `RESULT_KINDS['gisaxs']` |
| `mainwindow.py` | `showPilGISAXS` calls `gisaxs.qmap`; the GISAXS-view cut calls `gisaxs.cut`; `savePilGISAXS` calls `gisaxs.save` |
| `expgui/gisaxs.py` (new) | The model, the Raw data, Reduce & fit, Dynamics and Compare pages, and `PAGES` |
| `expgui/window.py` | `'gisaxs'` in `EXPERIMENT_MODULES` |
| `tests/test_gisaxs_core.py` (new) | The core: geometry, qmap against griddata, cut, the two fixes, save, script, items, and the window's golden |
| `tests/reference/gisaxs_golden.npz` (new) | The window's map, cut and export before the move |
| `tests/test_expgui_gisaxs.py` (new) | The pages |
| `tests/test_private_expgui_gisaxs.py` (new) | Real data, controller only |
| Docs | `docs/notes/2026-12-15-expgui-gisaxs.md`, `docs/OUTPUT_DECISIONS.md`, `docs/COMPARISONS.md` (the next free C number), `docs/MANUAL_NOTES.md`, `docs/gui/experiment_layout.md`, `docs/SCRIPTING.md` (GISAXS no longer "not yet available from scripts") |

## Pre-flight conflict table

| Pair or task | Shared | Finding |
|---|---|---|
| T1 → T2 | `gisaxs.cut`, `GISAXSMap.W` | T2 changes `cut`'s numbers on purpose; T1's golden keeps the old cut under a separate key, which T2 updates in each fix's commit with its OUTPUT_DECISIONS row, never silently |
| T1 → T3, T4 | `Experiment.gisaxs`, `GISAXSMap` | T4 consumes T1's signatures exactly, so they are listed in T1's Produces |
| T2 → T5 | the exact band error | T5's track uses T2's `cut` per frame, not a second error formula |
| T3 ↔ base | `SeriesBox(background=True)` | Already built in part 4; no change to base expected |
| T6 ↔ window | the registry | Follows parts 3 and 4 |
| T1 itself | the golden written before the move | The test is written first, run once with the update flag against the old code, then the move is made |

---

### Task 1: The q map into `lss_core.gisaxs`; `Experiment.gisaxs`; the window calls it

**Files:**
- Create: `lss_core/gisaxs.py`, `tests/test_gisaxs_core.py`, `tests/reference/gisaxs_golden.npz` (written once with
  `LSS_UPDATE_GISAXS_GOLDEN=1` before the move)
- Modify: `lss_core/experiment.py`, `lss_core/live.py`, `lss_core/timeline.py`, `mainwindow.py` (`showPilGISAXS`,
  the GISAXS branch of the Line/Area cut, `savePilGISAXS`)

**Interfaces:**
- Produces:
  - `gisaxs.Geometry(distance, xcenter, ycenter, h_distance, alpha, truealpha, dth, wavelength, pix_size, ncols,
    nrows)`, a frozen dataclass; `h_distance` is the distance for the horizontal angle (Ruling 1).
  - `gisaxs.qmap(data, error, geometry) -> GISAXSMap`: the window's arithmetic, moved (the Qxy/Qz meshes from the
    pixel angles, the folded-|Qxy| guard on the number of Qxy bins, `griddata` linear with `fill_value=1e-10`).
  - `GISAXSMap`: `.qxy` and `.qz` (2-D meshes), `.data`, `.error`, `.extent`, `.W` (scipy.sparse CSR, cells ×
    pixels, Ruling 2), `.geometry`, `.labels`, `.recipe`.
  - `gisaxs.cut(m, direction, range, exact=False) -> (N, 3)`: 'H' (a qy cut, the band in Qz) or 'V' (a qz cut, the
    band in Qxy); with `exact=False` the window's sums, as they are (Task 2 changes this).
  - `gisaxs.save(path_prefix, m) -> str`: `_gisaxs.txt` in the window's format.
  - `gisaxs.script(spec, scans, **settings) -> str` and `gisaxs.items(m, recipe) -> list[dict]` (kind `gisaxs map`).
  - `Experiment.gisaxs(scans, points=None, raw_counts=False, distance=None, db_pos=None, pinhole=True,
    errors=None, absfac=None, monitor_gain=True, per_photon=False, background=None, background_factor=1.0,
    ignore_negative=False, progress=None) -> GISAXSMap`.

- [ ] **Step 1:** Write `test_window_gisaxs_golden`.
  - It opens the `loaded` synthetic beamtime, shows GISAXS as `tests/test_gui_gisaxs_view.py` does, for one frame and
    for Sum All over three frames, with the pinhole box ticked and unticked, and with typed geometry.
  - It records `pilDataBin`, `pilErrorDataBin`, `pilXbin`, `pilYbin`, an H and a V cut on the GISAXS view, and the
    exported `_gisaxs.txt` text.
  - It compares them with the golden to 1e-12 relative (the export text exactly).
- [ ] **Step 2:** Run it once with `LSS_UPDATE_GISAXS_GOLDEN=1` on the code before the move to write the golden.
  Then run it without the flag: PASS.
- [ ] **Step 3:** Write the core tests:
  - `qmap` equal to the window's arithmetic on random frames, both pinhole settings, the beam left of, at and right
    of the centre (the folded-|Qxy| guard);
  - `W @ data.ravel()` equal to `griddata` to 1e-12, inside and outside the hull;
  - `cut(exact=False)` equal to the window's;
  - `save` writing the window's format;
  - `script` remade by `live.remake` to the same arrays;
  - `Experiment.gisaxs` on the synthetic set equal to the window's golden (one frame and summed; `raw_counts`);
  - `background=` subtracting as `cut` does, an empty one meaning none;
  - `progress` able to stop it between frames.
- [ ] **Step 4:** Move the code. `showPilGISAXS` keeps its widget reading, warnings and drawing and calls
  `gisaxs.qmap`; the GISAXS-view cut calls `gisaxs.cut(exact=False)`; `savePilGISAXS` calls `gisaxs.save`.
- [ ] **Step 5:** Run `pytest tests/test_gisaxs_core.py tests/test_gui_gisaxs_view.py tests/test_gui_export_names.py
  tests/test_gui_pilatus_view.py tests/test_gui_gid_background.py`: PASS. Commit.

### Task 2: The two cut fixes (one commit each) and `Experiment.gisaxs_cut`

**Files:** Modify `lss_core/gisaxs.py`, `lss_core/experiment.py`, `lss_core/live.py`, `mainwindow.py` (the
GISAXS-view cut), `tests/test_gisaxs_core.py`, `tests/reference/gisaxs_golden.npz` (the cut key only),
`docs/OUTPUT_DECISIONS.md`.

**Interfaces:**
- Produces:
  - `gisaxs.cut(m, direction, range) -> (N, 3)`: both band ends included; σ exact from `W`.
  - `gisaxs.cut_covariance(m, direction, range) -> (N, N)`: the cut points' covariance, for Task 5's centroid.
  - `Experiment.gisaxs_cut(scans, direction, range, **map_kw) -> GISAXSCut` with `.data` (N, 3), `.map_recipe`,
    `.recipe`, `.save(name)` (through `cuts.save`), and items of kind `gisaxs cut`.

- [ ] **Commit A, the band's last bin:** a test with a band whose ends fall exactly on bins shows both included,
  as `Experiment.cut` (#605); the window's GISAXS-view cut changes with it. OUTPUT_DECISIONS row with the before
  and after values on the synthetic set. The golden's cut key is rewritten in this commit, said in its message.
- [ ] **Commit B, the exact error:** tests: a Monte Carlo of Poisson frames regridded and cut (≥ 2000 draws) whose
  spread matches the exact σ within its own sampling error, and the old quadrature σ off from it in the direction found for each cut; the variance
  formula against a dense-matrix computation on a small frame. The window's GISAXS-view cut changes with it.
  OUTPUT_DECISIONS row with the before and after σ.
- [ ] **Commit C, `Experiment.gisaxs_cut`** and its live recipe, with round-trip and save tests.
- [ ] Run `pytest tests/test_gisaxs_core.py tests/test_gui_gisaxs_view.py` after each commit: PASS.

### Task 3: `expgui/gisaxs.py` — the model, Input with Background, and Raw data

**Files:** Create `expgui/gisaxs.py` and `tests/test_expgui_gisaxs.py`. Modify `expgui/window.py` (the registry).

**Interfaces:**
- Consumes `Experiment.gisaxs` and `Experiment.gisaxs_cut`.
- Produces:
  - `GISAXSModel(base.ExperimentModel)`:
    - `KINDS = ('gisaxs',)`, the series kind `lss_core.series` gives a GISAXS series;
    - the settings `raw_counts` (from the preference), `pinhole`, `distance`, `db_pos`, `qy_band` (a Qz range),
      `qz_band` (a Qxy range) and `background`;
    - `job_kwargs()` read in the GUI thread;
    - `gisaxs_job(exp, scans, st, progress=None)`, which returns `GISAXSOut(map, qy_cut, qz_cut, key)`; a cut is
      None while its band is unset.
  - `RawPage`: the selected frame, or the sum, as `Experiment.gisaxs` takes it (raw or per Monc), log colour, the
    direct beam marked, and Monc and absorber per frame.
- [ ] **Step 1:** Write the tests, built like `test_expgui_gixos.py`'s:
  - the model reduces the selected scans and its result equals the core calls;
  - the Background field is filled from the selector and an empty one means no subtraction;
  - `raw_counts` follows the preference;
  - a result arriving after the window closed is dropped;
  - an empty file;
  - both hierarchies.
- [ ] **Step 2:** Implement it. Run `pytest tests/test_expgui_gisaxs.py tests/test_expgui_base.py
  tests/test_expgui_window.py`. Commit.

### Task 4: Reduce & fit — the map, the two cuts, Save and Export, the waiting card

**Files:** Modify `expgui/gisaxs.py` and `tests/test_expgui_gisaxs.py`.

**Interfaces:**
- `ReducePage` has:
  - the Map card: the q map, log colour, the two bands drawn and dragged (Ruling 4), and the provenance line
    (Ruling 7);
  - the qy cut card and the qz cut card, each with its band typed in a field beside it;
  - the Geometry group: "Use SPEC values" (ticked), distance and DBPos when unticked, and the pinhole box with
    Ruling 1's tooltip;
  - Save, which writes the items of kinds `gisaxs map` and `gisaxs cut`, once per settings and file;
  - Export: `gisaxs.save` and `cuts.save`, into the output folder;
  - a message card listing what waits for a method: the Yoneda-band finder, the DWBA refraction correction and the
    beam-stop mask (F104, #279). The why goes in its tooltip (rule 9).
- [ ] **Step 1:** Write the tests:
  - each card equals its core call;
  - a dragged band and a typed band give the same cut;
  - a double-click clears a band, and its cut card says how to set one;
  - saved once per settings and file;
  - exported into the output folder, never beside the data;
  - a settings change while a job runs reduces once more afterwards;
  - Stop.
- [ ] **Step 2:** Implement it, then run `pytest tests/test_expgui_gisaxs.py`. Commit.

### Task 5: Dynamics — the band's intensity and position per frame against time

**Files:** Modify `lss_core/experiment.py` (`gisaxs_track`), `lss_core/gisaxs.py` (`Track`), `lss_core/live.py`,
`expgui/gisaxs.py` and the tests.

**Interfaces:**
- `Experiment.gisaxs_track(scans, direction, range, time='clock', **map_kw) -> gisaxs.Track` with `t`, `y`,
  `sigma`, `position`, `position_sigma`, `labels`, `frames`, `compare`, `notes` and `recipe`.
  - Per frame: the map of that frame alone; `y` the band's sum over the cut (Ruling 2's exact error); `position`
    the intensity-weighted centroid along the cut's axis, its σ from `cut_covariance` (Ruling 5).
  - The times come from `_track_times`.
  - `compare` is `trends.compare(t, y, sigma)` with its defaults.
- The page is `DynamicsPage(base.DynamicsBase)`: intensity and position against time, and saves once.
- [ ] **Step 1:** Write the tests:
  - the track equals a per-frame `gisaxs_cut` summed by hand;
  - the centroid and its σ against a direct computation, and the σ against a Monte Carlo;
  - `trends.compare` gets those numbers;
  - the recipe round-trips;
  - the page draws, saves once, and follows the series.
- [ ] **Step 2:** Implement it, then run the tests. Commit.

### Task 6: Compare, and the registry

**Files:** Modify `expgui/gisaxs.py`, `expgui/window.py` and the tests.

- `ComparePage(base.ComparePage)` for kind `gisaxs cut`: overlaid (qy cuts and qz cuts on separate axes), with a
  linear ratio to the first ticked.
- `EXPERIMENT_MODULES['gisaxs'] = gisaxs`. The mock pages go away, and `tests/test_ngui_experiments.py` changes only
  where GISAXS was a mock, each change said in the commit.
- [ ] Write the tests, implement, and run `pytest tests/test_expgui_*.py tests/test_ngui_experiments.py`. Commit.

### Task 7: Docs

The trail (rule 11):
- the note `docs/notes/2026-12-15-expgui-gisaxs.md`, saying how each thing is known, with the map's per-cell σ
  left as it is (Ruling 2) and the pinhole question (Ruling 1);
- `OUTPUT_DECISIONS` rows: the map's defaults moved unchanged, the Dynamics track and its centroid (the two cut
  fixes already have theirs, from Task 2);
- a `COMPARISONS` row: the window's GISAXS map against `Experiment.gisaxs`, and the old cut σ against the exact;
- `MANUAL_NOTES`: the dragged bands, the Geometry group and the waiting card;
- `docs/gui/experiment_layout.md`: GISAXS functional;
- `docs/SCRIPTING.md`: GISAXS from scripts.

Commit. The follow-up issue of Ruling 1 is opened by the controller.

### Task 8 (controller only): the private test

- [ ] **Step 1:** Create `tests/test_private_expgui_gisaxs.py`, marked `private`.
  - It finds the GISAXS-1 class at run time from the headers alone: Pilatus scans at a fixed geometry with α below
    0.15°, Det_Th under 1°, and S4 and S5 wider than 0.2 mm (GIXOS-1's collimating slits are 0.12 mm).
  - It runs the model and every page on a sample of the series (`LSS_PRIVATE_EXPGUI_MAX_FILES`,
    `LSS_PRIVATE_EXPGUI_SEED`).
  - **It asserts:**
    - no page exception;
    - finite results where there are data;
    - the page equal to `Experiment.gisaxs`, `gisaxs_cut` and `gisaxs_track` to 1e-10;
    - for one to three series, `Experiment.gisaxs` equal to the main window's `showPilGISAXS` on the same frames;
    - the floor: at least one series compared.
  - Failures report counts and indices only, never a file name, scan number or date. No frame or map is written
    anywhere but `tmp_path`.
- [ ] **Step 2:** The controller runs it on the owner's PC and records "private: N passed on <sha>" for the PR.
