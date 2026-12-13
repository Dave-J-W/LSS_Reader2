# Experiment layout, part 4: GIXOS & diffuse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** make the experiment layout's GIXOS & diffuse experiment functional (#399; the owner, 2026-12-10: all
five experiments functional, in the order Alignment, Fluorescence, GID, GIXOS, GISAXS). It has four parts:
- **Input:** no routing. You select the scans in the selector (the owner, question G3), and the every-scan list is
  always shown, whatever View > Every scan in Input says (the owner, 2026-12-12, on #595). The background scans are
  chosen in the same selector.
- **The GIOXS reduction moves out of `MainWindow.pilGioxsRun` into `lss_core`.**
  - It covers the frames grouped, each group's Qz profile in the column band around the direct beam, the
    background profile, and the subtraction and average (`lss_core.gioxs`, #448).
  - `Experiment.gioxs` reads the frames from disk and calls it.
  - The window keeps its dialog and calls it too. A before/after test proves the window's numbers unchanged.
- **The background in `Experiment.cut`:** the window's Line/Area Cuts subtract a background image when one is
  selected (`frame − fac × B`), and the core's `cut` cannot yet. A `background=` argument is added, proved equal
  to the window.
- **`expgui/gixos.py`:**
  - **Raw data:** the frame, with the column band drawn and dragged, the direct-beam column marked, and Monc and
    absorber per frame.
  - **Reduce & fit:** the GIOXS profiles, the diffuse cuts against β, β − α, Qz or Qxy with the background
    subtracted, Save and Export, and a notice that the diffuse against Qz at a fixed offset, the Yoneda wings and
    the beam-stop mask wait for a method (F104).
  - **Dynamics:** the band's intensity per frame against time, with `trends.compare`.
  - **Compare:** saved GIOXS profiles and diffuse cuts overlaid, with a linear ratio.
- **A private test on real data,** run by the controller (rule 16).

**Architecture:** parts 1–3 set the pattern, and this part follows it.
- Every number on a page is an `lss_core` call made in a worker thread (`expgui.base.Worker`).
- The model's job makes the GIOXS profiles and the cut at once (`gixos_job`). The Raw data and Dynamics pages run
  their own jobs.
- Results are saved once per series and settings into the workbook in the output folder. Each has a recipe that
  `lss_core.live.remake` runs again.
- Nothing is computed in `expgui/`. Nothing is copied out of `mainwindow.py`: it is moved, and the window then
  calls the core.

**Tech Stack:**
- Python 3, PyQt5, numpy and scipy.
- matplotlib, via `expgui.base.figure_card`.
- pytest with xdist.
- `tests/synthetic/gid_pinhole.py`, used for frames at a small Det_Th with a lowered-sample background, and
  `tests/synth.py`.

**Spec:** `docs/superpowers/specs/2026-12-10-expgui-five-experiments-design.md`, section 4 (GIXOS & diffuse), with
its Principle, Architecture, Saving, Tests and Coordination sections. The real data set the private test uses is
described, by class only, in `docs/studies/gisaxs_gioxs_inventory/summary.md`: GIXOS-1, 36 sample scans plus 7
taken with the sample lowered as background, α 0.10°, Det_Th 0.3°, S4 and S5 0.12 mm. Parts 1–3's plans and final
reviews show the patterns to follow and the mistakes not to repeat:
- an OUTPUT_DECISIONS row for every new or changed output number;
- a page's own worker follows the series;
- `savedOf` for a page's own saves;
- exceptions counted before `sweep.dispose`;
- the private test judging an error by where it was raised;
- the Stop layer guarded by `PROGRESS`;
- the save key including the file;
- `job_kwargs()` read in the GUI thread.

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
  `LSS_UPDATE_GIOXS_GOLDEN=1` before the move.
- The owner's rule: where one choice is obviously better but more work, choose it.
- **No verdict, threshold or default the owner has not given.**
  - The GIOXS defaults are the window's dialog's: all the selected frames in one group, 1 point averaged, and the
    band 4 columns either side of the direct beam's column.
  - The Dynamics trend is `trends.compare` with its own defaults.
  - The page and the note say what they are.
- **Rule 16:** Task 8's private test is the controller's merge gate ("private: N passed on <sha>"). Implementers
  never run it.
- **Behaviour that stays as it is:** `expgui/refl.py`, `align.py`, `fluo.py` and `gid.py`, with their pinned
  objectNames. These tests keep passing unchanged: `tests/test_expgui_refl.py`, `test_expgui_atlas.py`,
  `test_ngui_experiments.py`, `test_expgui_align.py`, `test_expgui_fluo.py`, `test_expgui_gid.py`,
  `test_expgui_base.py` and `test_expgui_window.py`.
- **Notices first:** before Tasks 1 and 2 touch `mainwindow.py` and `lss_core/experiment.py`, the controller posts a
  notice on #55.
- GUI tests also pass with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.

## Rulings made in planning

1. **The background is chosen in the selector.** The Input box has the every-scan list, always shown here, and two
   fields:
   - **Scans**, filled by "Use selected";
   - **Background**, filled by "Use selected as background".

   The window takes its background from a second list, but the expgui has only one, and the owner's answer was
   "you select the scans in the selector". An empty Background means no subtraction. The page says so, and the
   saved recipe records `background=None`.
2. **The GIOXS Qz axis stays the window's** (`TwoDDetector.plotHint`'s Q axis, from the header distance), so that
   the page and the window give one number.
   - The pinhole β of `pinhole.pixel_angles` is the right axis for a collimated off-specular set (the inventory).
     It is already offered by the diffuse cuts (`Experiment.cut`'s `axes='beta'` and `'Qz'`, which take the
     pinhole distance above Det_Th 1°).
   - The GIOXS card is not given a second axis. A follow-up issue asks the owner whether GIOXS should take the
     pinhole axis.
3. **The column band is dragged on the frame,** as GID's cut zone is (the owner asked for that on GID, 2026-12-12,
   and the same reason holds here).
   - It uses the same SpanSelector settings as GID: `interactive=True, drag_from_anywhere=False, button=1`. The
     redraw is deferred with `QTimer.singleShot(0, ...)`, and only a left double-click clears.
   - The band is clamped by `gidpeaks.clamp_band`.
   - The band is in pixel columns, and the GIOXS profile and the cuts both use it.
4. **Dynamics:** the band's background-subtracted intensity per frame against time (`Experiment.point_times`),
   with `trends.compare`, as the spec says.
   - `Experiment.burn` is not reused: below Det_Th 2° it measures the reflected beam in a Ref Patch slit, not an
     off-specular band.
   - The new core function is `Experiment.diffuse_track`, with a recipe that `live` remakes.
5. **Workbook items:**
   - kind `gioxs` for a GIOXS profile, one row set per group;
   - kind `cut` (the existing cut item) for a diffuse cut.

   The window's GIOXS Export writes its `_frame<a>-<b>_gio.txt` files through the new `gioxs.save`, so both windows
   export one format.

## File structure

| File | What changes |
|---|---|
| `lss_core/gioxs.py` | Adds `groups`, `profile`, `reduce`, the `GIOXSResult` type, `save`, `script` and `items`. The subtraction and average of #448 stay as they are |
| `lss_core/experiment.py` | Adds `Experiment.gioxs`, `Experiment.diffuse_track` and `background=` on `Experiment.cut` |
| `lss_core/live.py` | `'gioxs'` and `'diffuse_track'` in `METHODS`, with the remake and stale rules |
| `mainwindow.py` | `pilGioxsRun` calls `gioxs.reduce`, and `pilGioxsSave` calls `gioxs.save` |
| `expgui/gixos.py` (new) | The model, the Raw data, Reduce & fit, Dynamics and Compare pages, and `PAGES` |
| `expgui/window.py` | `'gixos'` in `EXPERIMENT_MODULES`; the selector always shown for GIXOS |
| `expgui/base.py` | `SeriesBox(..., background=True)`: the Background field and "Use selected as background"; `selector='always'` |
| `tests/test_gioxs_core.py` (new) | The core: groups, profile, reduce, save, script, items, and the window's before/after golden |
| `tests/test_cut_background.py` (new) | `Experiment.cut(background=)` against the window's Line/Area Cuts with a background |
| `tests/test_expgui_gixos.py` (new) | The pages |
| `tests/test_private_expgui_gixos.py` (new) | Real data, controller only |
| Docs | `docs/notes/2026-12-12-expgui-gixos.md`, `docs/OUTPUT_DECISIONS.md`, `docs/COMPARISONS.md` (the next free C number), `docs/MANUAL_NOTES.md`, `docs/gui/experiment_layout.md` |

## Pre-flight conflict table

| Pair or task | Shared | Finding |
|---|---|---|
| T1 → T3, T4 | `gioxs.reduce`, `GIOXSResult`, `Experiment.gioxs` | T4 consumes T1's signatures exactly, so they are listed in T1's Produces |
| T2 → T4, T5 | `Experiment.cut(background=)` | T5's track is built on T2's per-frame cut with a background, not a second subtraction |
| T3 ↔ base | `SeriesBox` | The new arguments default off, so the other experiments are unchanged |
| T6 ↔ window | the registry | Follows part 3's pattern |
| T1 itself | the golden written before the move | The test is written first, run once with the update flag against the old code, then the move is made |

---

### Task 1: The GIOXS reduction into `lss_core.gioxs`; `Experiment.gioxs`; the window calls it

**Files:**
- Modify: `lss_core/gioxs.py`, `lss_core/experiment.py`, `lss_core/live.py`, `mainwindow.py:7287-7378`
- Create: `tests/test_gioxs_core.py`, `tests/reference/gioxs_golden.npz` (written once with
  `LSS_UPDATE_GIOXS_GOLDEN=1` before the move)

**Interfaces:**
- Produces:
  - `gioxs.groups(n, aveframe) -> list[slice]`: the window's grouping, full groups and then the remainder.
  - `gioxs.profile(det, data, error, band, cen, wavelength, distance, alpha, truealpha, terms=None) -> (N, 3)`:
    `plotHint`'s Q profile, moved. `TwoDDetector.plotHint` keeps its signature and calls it.
  - `gioxs.reduce(frames, errors, geometry, bg, bg_error, bg_geometry, band, aveframe=None, avepoint=1, labels=None)
    -> GIOXSResult`.
  - `GIOXSResult`:
    - `.profiles`: a list of `(label, ndarray (N, 3))`;
    - `.background`: an (M, 3) array or None;
    - `.names`: the window's `_frame<a>-<b>_gio.txt`;
    - `.band`, `.aveframe`, `.avepoint`.
  - `gioxs.save(path_prefix, result) -> list[str]`.
  - `gioxs.script(spec, scans, background, band, aveframe, avepoint, errors) -> str`, the recipe.
  - `gioxs.items(result, recipe) -> list[dict]`, the workbook items of kind `gioxs`.
  - `Experiment.gioxs(scans, background=None, band=None, aveframe=None, avepoint=1, errors=None, absfac=None,
    monitor_gain=True, per_photon=False, db_pos=None, points=None, progress=None) -> GIOXSResult`.
    - It reads each frame, normalises it as `cut` does, and takes the background image from `gid_background`.
    - `band` None means the direct beam's column ± 4, from DBPos, as the window does.

- [ ] **Step 1:** Write `test_window_gioxs_golden`.
  - It builds a synthetic small-Det_Th set with a lowered-sample background scan and opens it in the window
    (`window` fixture, `recorder`).
  - It selects the frames and the background, runs `gioxsDisplay`, and records `gioxsdata`, `gioxsbgdata` and
    `gioxsname` for `aveframe` in {all, 2, 3} and `avepoint` in {1, 3}.
  - It compares them with the golden to 1e-12 relative.
- [ ] **Step 2:** Run it once with `LSS_UPDATE_GIOXS_GOLDEN=1` on the code before the move to write the golden. Then
  run it without the flag: PASS.
- [ ] **Step 3:** Write the core tests:
  - `groups` with the remainder;
  - `profile` equal to `plotHint`'s on random data, in both error models;
  - `reduce` equal to the window loop's arithmetic;
  - `save` writing the window's format (`%.4f\t%.4e\t%.4e`) and names;
  - `script` remade by `live.remake` to the same arrays;
  - `Experiment.gioxs` on the synthetic set equal to the window's golden (the frames normalised by the same
    `normalise_frame` / `sumFiles` route);
  - `band=None` taking DBPos ± 4;
  - an empty background meaning no subtraction;
  - `progress` able to stop it between frames.
- [ ] **Step 4:** Move the code.
  - Move `pilGioxsRun`'s grouping and profile loop into `gioxs.reduce`.
  - `pilGioxsRun` keeps its dialog reading, warnings and drawing, and calls `gioxs.reduce` with its in-memory
    frames.
  - `pilGioxsSave` calls `gioxs.save`.
  - `plotHint` calls `gioxs.profile`.
- [ ] **Step 5:** Run `pytest tests/test_gioxs_core.py tests/test_gioxs.py` and the existing GIOXS window tests
  (`grep -l gioxs tests/`): PASS. Commit.

### Task 2: `Experiment.cut(background=)`, equal to the window's Line/Area Cuts with a background

**Files:** Modify `lss_core/experiment.py` (`cut`) and `lss_core/live.py` (the recipe's `background` keyword). Create
`tests/test_cut_background.py`.

**Interfaces:**
- Produces: `Experiment.cut(..., background=None, background_factor=1.0, ignore_negative=False)`.
  - `background` is {scan: [points]}. The image is `gid_background(background, errors, absfac, monitor_gain,
    per_photon)`.
  - Each normalised frame becomes `d − background_factor × B`, with σ² + factor² σ_B² (and the budget's monitor
    terms extended by −factor, as the window does at `mainwindow.py:5276-5288`).
  - With `ignore_negative`, negatives are set to 0, as the window's `bgIgnoreNegCheckBox` does.
- [ ] **Step 1:** Write the tests.
  - The window, with a background selected and `bgFacLineEdit` at 1 and at 0.7, makes Line/Area cuts in both
    directions, summed and per frame. `Experiment.cut(background=…)` gives the same arrays to 1e-12.
  - With no background, the result is unchanged (the existing cut tests pass).
  - The recipe round-trips through `live`.
- [ ] **Step 2:** Implement it, then run `pytest tests/test_cut_background.py tests/test_cuts*.py`. Commit.

### Task 3: `expgui/gixos.py` — the model, Input with Background, and Raw data

**Files:** Create `expgui/gixos.py` and `tests/test_expgui_gixos.py`. Modify `expgui/base.py` (`SeriesBox`) and
`expgui/window.py` (the registry).

**Interfaces:**
- Consumes `Experiment.gioxs` and `Experiment.cut(background=)`.
- Produces:
  - `GIXOSModel(base.ExperimentModel)`:
    - `KINDS = ()` (no routing);
    - the settings `band`, `aveframe`, `avepoint`, `direction`, `cut_range`, `axes` and `background`;
    - `job_kwargs()` read in the GUI thread;
    - `gixos_job(exp, scans, st, progress=None)`, which returns `GIXOSOut(gioxs, cut, key)`.
  - `RawPage`: the mean frame of the selected scans (an `Experiment` call, not computed in the page), log colour,
    the direct-beam column marked, the band as a SpanSelector (Ruling 3), and Monc and absorber per frame.
- [ ] **Step 1:** Write the tests, built like `test_expgui_gid.py`'s:
  - the model reduces the selected scans and its result equals the core calls;
  - the Background field is filled from the selector and an empty one means no subtraction;
  - the selector is always shown for GIXOS, whatever the preference;
  - the band dragged on the frame changes the model's band and refits;
  - a double-click clears it;
  - a result arriving after the window closed is dropped;
  - an empty file;
  - both hierarchies.
- [ ] **Step 2:** Implement it. In `SeriesBox`, the new arguments `background=False` and
  `selector=True|False|'always'` leave the other experiments unchanged. Run
  `pytest tests/test_expgui_gixos.py tests/test_expgui_base.py tests/test_expgui_window.py`. Commit.

### Task 4: Reduce & fit — the GIOXS profiles, the diffuse cuts, Save and Export, the waiting notice

**Files:** Modify `expgui/gixos.py` and `tests/test_expgui_gixos.py`.

**Interfaces:**
- `ReducePage` has:
  - the GIOXS card: profiles on log y against Qz, with the background drawn;
  - the Cuts card: `Experiment.cut(..., summed=True, background=…)` in the column band (vertical: β, β − α or Qz)
    or a row band (horizontal: Qxy);
  - the settings: Average frames, Average points, Direction, Axis and Range;
  - Save, which writes the workbook items of kinds `gioxs` and `cut`, once per settings;
  - Export: `gioxs.save` and `cuts.save`, into the output folder;
  - a message card listing what waits for a method: diffuse against Qz at a fixed offset, the Yoneda wings and the
    beam-stop mask (F104). The why goes in its tooltip (rule 9).
- [ ] **Step 1:** Write the tests:
  - each card equals its core call;
  - saved once per settings and file;
  - exported into the output folder, never beside the data;
  - a settings change while a job runs reduces once more afterwards;
  - Stop.
- [ ] **Step 2:** Implement it, then run `pytest tests/test_expgui_gixos.py`. Commit.

### Task 5: Dynamics — the band's intensity per frame against time

**Files:** Modify `lss_core/experiment.py` (`diffuse_track`), `lss_core/live.py`, `expgui/gixos.py` and the tests.

**Interfaces:**
- `Experiment.diffuse_track(scans, band, background=None, direction='Pix V', time='clock', errors=None, …)` returns
  a `Track` with `t`, `y`, `sigma`, `labels`, `compare` and `recipe`.
  - Per frame, it takes the cut of T2 with the background, summed over the band.
  - The times come from `point_times`.
  - `compare` is `trends.compare` with its defaults.
- The page is `DynamicsPage(base.DynamicsBase)`, and saves once.
- [ ] **Step 1:** Write the tests:
  - the track equals a per-frame `cut` summed by hand;
  - `trends.compare` gets those numbers;
  - the recipe round-trips;
  - the page draws, saves once, and follows the series.
- [ ] **Step 2:** Implement it, then run the tests. Commit.

### Task 6: Compare, and the registry

**Files:** Modify `expgui/gixos.py`, `expgui/window.py` and the tests.

- `ComparePage(base.ComparePage)` for kinds `gioxs` and `cut`: overlaid, with a linear ratio to the first ticked.
- `EXPERIMENT_MODULES['gixos'] = gixos`. The mock pages go away, and `tests/test_ngui_experiments.py` changes only
  where GIXOS was a mock, each change said in the commit.
- [ ] Write the tests, implement, and run `pytest tests/test_expgui_*.py tests/test_ngui_experiments.py`. Commit.

### Task 7: Docs

The trail (rule 11):
- the note `docs/notes/2026-12-12-expgui-gixos.md`, saying how each thing is known;
- `OUTPUT_DECISIONS` rows: the GIOXS defaults, `cut`'s background, the Dynamics track, and the Qz axis kept
  (Ruling 2);
- a `COMPARISONS` row: the window's GIOXS against `Experiment.gioxs`;
- `MANUAL_NOTES`: Input's Background and the dragged band;
- `docs/gui/experiment_layout.md`: GIXOS functional.

Commit.

### Task 8 (controller only): the private test

- [ ] **Step 1:** Create `tests/test_private_expgui_gixos.py`, marked `private`.
  - It finds the GIXOS-1 class at run time from the headers alone. That means Pilatus scans at a fixed geometry
    with α below 0.15°, Det_Th under 1°, and S4 and S5 under 0.2 mm. The background scans are those of the same
    geometry with the sample height at least 1 mm below the median of the group.
  - It runs the model and every page on a sample of the files (`LSS_PRIVATE_EXPGUI_MAX_FILES`,
    `LSS_PRIVATE_EXPGUI_SEED`).
  - **It asserts:**
    - no page exception;
    - finite results where there are data;
    - the page equal to `Experiment.gioxs`, `cut` and `diffuse_track` to 1e-10;
    - for one to three series, `Experiment.gioxs` equal to the main window's `pilGioxsRun` on the same frames;
    - the floor: at least one series compared.
  - Failures report counts and indices only, never a file name, scan number or date.
- [ ] **Step 2:** The controller runs it on the owner's PC and records "private: N passed on <sha>" for the PR.
