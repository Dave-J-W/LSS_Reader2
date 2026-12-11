# The Experiment layout's five other experiments, made functional (#399)

Date 2026-12-10. GUI manager. Status: approved by the owner on 2026-12-10, through menus.

## What the owner asked

- "Can you work on the ngui tabs that are incomplete?" The owner then chose the **Experiment layout** (`expgui/`):
  Reflectivity is functional (#399, 2026-12-03), and the five other experiments are mock pages.
- The experiments to make functional: **all five**. They are Alignment & beam, Fluorescence (XFNTR and EXAFS), GID,
  GIXOS & diffuse, and GISAXS.
- The design is approved as proposed, with: "Test on private data to cover more cases."
- **Order:** Alignment & beam, Fluorescence, GID, GIXOS, GISAXS. Each lands in a pull request of its own.
- **GIXOS (question G3):** no automatic routing; "you select the scans in the selector".
- **Alignment:** numbers only (FWHM, flatness, beam size), with no pass or fail verdict.

## The principle

Every number on these pages is computed by `lss_core`, by the same call that the main window and scripts make. The
pages compute no fit and no reduction. Code that today lives only in `mainwindow.py` is **moved** into `lss_core`
and called from both windows; it is never copied. The owner's standing rule applies: "If there are decisions that
come up where one choice is obviously better but more work, choose that one."

## Architecture

**`expgui/base.py` (new).** It holds what Reflectivity built, made generic:
- The thread helpers `Worker` and `wait_workers`.
- Scan text and output: `parse_scans`, `scans_text`, `series_label` and `default_out_dir`.
- The widgets `figure_card`, `message_on` and `left_column`.
- **`ExperimentModel(QObject)`:**
  - signals `seriesChanged`, `busy(str)`, `reduced` and `saved(str)`;
  - a `KINDS` class attribute, the series kinds that it takes;
  - `open(spec, out_dir, series)`, `select(scans, label)`, `frames()` and `settings_key`;
  - `reduce()`, which runs the subclass's `job()` in a `Worker` (a slot of the model, never a lambda; a change made
    while it runs reduces once more afterwards; a result of scans no longer on show is dropped);
  - `_reduced`, which saves automatically;
  - `save()`, which goes into the output folder's workbook with a recipe that `lss_core.live` can remake;
  - `workbook_path()`.
- **`SeriesBox(model, kinds, prefix)`.** The Input group:
  - the experiment's routed series;
  - a **scan selector**, a list of every scan in the file with its command and number of points, from which you
    select one or several;
  - the Scans field, where scans are typed by hand.

  Alignment and GIXOS rely on the selector (the owner: "you select the scans in the selector").
- **`ComparePage(model, kind, label, x_label, ratio)`.** The workbook's saved results of one kind, ticked to
  overlay, with a ratio to the first ticked: linear for cuts and curves, log–log for reflectivity as now.

`expgui/refl.py` imports these from `base.py` and keeps every objectName that its tests pin. Its reflectivity
code stays as it is.

**A registry in `expgui/window.py`.**
- `EXPERIMENT_MODULES` maps an experiment id to its module. Each module has a `Model` class and a `PAGES` dict from
  stage to page class.
- A stage that a module does not have stays a mock page, marked as such.
- The window makes one model per experiment.
- `open_spec` opens every model.
- `tree_clicked` and `result_saved` go through the registry, replacing the `'reflectivity'` branches.

**One module per experiment:** `expgui/align.py`, `fluo.py`, `gid.py`, `gixos.py` and `gisaxs.py`.

## The five experiments

The figures and groups planned for each page are those in `expgui/layout.py` `CELLS`. The core named here is
listed, with file and line, in the inventory in the session notes.

### 1. Alignment & beam
- **Raw data:** any scan picked in the selector, `Experiment.curve`, with X, Y, a monitor and the gain or photon
  options.
- **Reduce & fit:**
  - the scan-shape fit (`peaks.fit_scan`: a peak, an edge or a box, or "flat");
  - for a height scan, the height-scan options and the super-Gaussian half-cut beam size (`fit_super_gaussian`);
  - `Experiment.beam_height` and `beam_width`;
  - **g_l2, g_l3 and the absorber ratio,** moved from `MainWindow.calg_l2`, `calg_l3` and `calabsrat` into a new
    `lss_core/alignment.py`. The main window's dialogs then call it. Numbers only: no verdict.
- **Dynamics & burn:** the sample height over the session, with its resets, and Monc per second over the session
  (`timeline.build`, `column_track`).
- **Compare:** saved scan curves and peak fits overlaid.

### 2. Fluorescence (XFNTR and EXAFS)
- **Raw data:** the spectra in eV, log y, with line markers, the calibration, the detector elements, Monc and the
  live time (`Experiment.spectra`, `mcaelements`; drawn by `views/spectra.SpectraPanel`).
- **Reduce & fit:**
  - XFNTR: `Experiment.fluorescence` and Fit lines.
  - Fit lines' orchestration is moved out of `MainWindow.mcaFitLines` into `lss_core`, and so are the data of the
    Fit check (`mcaCheckState`). That orchestration is the experiment type, the recommender when it is on, and the
    elements fitted after the sum is drawn.
  - The page shows the Fit check, the per-element pages and the meta tabs (#570), I(Qz), Save and Export.
  - **EXAFS:** its first screen in the reader, `exafs.exafs`/`fitted` (I0, IF and mu against E), with Save and
    the Athena/Larch export.
- **Dynamics & burn:**
  - The line's intensity against time or dose (`dynamics.run`), with a burn verdict from `burn.analyse` on that
    series. The glue is new, in `lss_core`.
  - An MCA burn is routed to Fluorescence › Dynamics (a new kind `burn-fluo`), no longer to Reflectivity.
- **Compare:** saved XFNTR and EXAFS curves overlaid, with a linear ratio, and optionally normalised at Qc.

### 3. GID
- **Raw data:** the frames fixed in 2θ, the pinhole column groups (`pinhole.frame_columns`) and Monc.
- **Reduce & fit:**
  - `Experiment.gid` gives the map in Qxy × Qz, the Qxy cut and the Qz rod, with peak fits (`GIDResult.fit_cut`).
  - Each peak's d-spacing and coherence length. These come from a new core helper that `dynamics.PeakTrack` also
    uses, so there is one formula.
  - Save and Export.
- **Dynamics & burn:** `Experiment.burn` (GID) and `dynamics.run`: each peak's area, d and FWHM against time.
- **Compare:** saved cuts overlaid, with a linear ratio, and each peak's position against sample position.

### 4. GIXOS & diffuse
- **Input:** no routing. You select the scans in the selector.
- **Raw data:** the frame with the specular rod and the cut band, and Monc.
- **Reduce & fit:**
  - The cuts against β, β − α, Qz and Qxy (`Experiment.cut`).
  - The GIOXS reduction: frame grouping, the cut and the background subtraction. It is moved from
    `MainWindow.pilGioxsRun` into a new `Experiment.gioxs`.
  - Save and Export.
  - **Waits for a method,** said on the page: diffuse against Qz at a fixed offset, the Yoneda wings and the
    beam-stop mask (F104).
- **Dynamics & burn:** the band's intensity per frame against time (`trends.compare`).
- **Compare:** saved diffuse cuts overlaid.

### 5. GISAXS
- **Raw data:** the frame, raw counts or per Monc (the `gisaxs_raw_counts` preference).
- **Reduce & fit:**
  - The q map, moved from `MainWindow.showPilGISAXS` into a new `Experiment.gisaxs`.
  - A qy cut in a Qz band and a qz cut along the rod, both bands set by hand.
  - A new workbook item for GISAXS cuts and maps, and Export.
  - **Waits for a method:** the Yoneda-band finder and the DWBA correction (F104/#279).
- **Dynamics & burn:** a cut band's intensity and position per frame, against time.
- **Compare:** saved qy cuts overlaid.

## Saving and output

Each experiment saves automatically to the workbook in the output folder, never beside the data (rule 7). It saves
with a recipe from `lss_core.live.item_for`, so that the reader can remake the result, and each result is saved
once per settings. Export goes through the core's own `save` methods.

## Tests

- **Public:** each experiment gets a `tests/test_expgui_<exp>.py`, built like `test_expgui_refl.py`:
  - the page's result equals the core call;
  - it is saved once and exported;
  - every page works in both hierarchies;
  - a result that arrives after its window closed is dropped;
  - an empty file;
  - the output folder is never beside the data.

  The data are NX school (alignment and GID scans) or the synthetic generators: `synth`, the beamtime sets, and
  `tests/synthetic/gid_pinhole`. The GUI tests also run with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.
- **Every move into `lss_core`** gets a test that the main window's numbers are unchanged, before against after.
- **Private** (the owner: "Test on private data to cover more cases"; rule 16). Each experiment gets
  `tests/test_private_expgui_<exp>.py`, marked `private`.
  - It walks every SPEC file of the private sets (`tests/private_data.py`) that has that experiment's scans, and
    runs the model and every page on them.
  - It asserts: no exception; finite results where there are data; each page drawn; the result equal to the core
    call.
  - It names no file, scan or date: files are found at run time, and failures report counts and indices only.
  - The controller runs it on the owner's PC and says `private: N passed on <sha>` in the pull request.

## Coordination

- Before each move into `lss_core` (`experiment.py`, `series.py`, `display.py`, `burn.py`) or each change to
  `mainwindow.py`, a notice on #55 to main man and gidder.
- Nothing under `lss_core/fitcore/` is edited.
- No fit is computed in the GUI.

## Out of scope

- Reduce on arrival's pipeline (another session's work; the hook stays `reduce_series`).
- Any verdict or threshold the owner has not given.
- New physics: the Yoneda finder, DWBA, diffuse against Qz and the beam-stop mask. Their pages say they wait for a
  method.
- Replacing the main window's tabs (owner question 8c, still open).
