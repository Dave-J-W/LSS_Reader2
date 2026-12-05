# Shared image and plot widgets, and the window's busiest code: design (#465)

## The owner's request and answers (2026-12-05)

- "If needed, do some refactoring for the image display code to make it easier to maintain and more separate
  from the rest of the GUI. Do that in conjunction with implementation of pyqtgraph and set it to default."
- "It's likely that a few other modules present themselves as candidates for refactoring outside mainwindow."
  "I also meant processes besides in scope at the moment. Might be more efficient to do a tranche of
  refactoring." "Things that get changed a lot, or are otherwise complicated come to mind."
- "A shared image widget sounds like a good bet. Same probably goes for the usual data plot (the prototype
  reflectivity plot might be a good starting point, since it's maximal in scope). The timeline probably has to
  standalone."
- Menu answers:
  - data plots stay **matplotlib**;
  - the old matplotlib image code is **removed**, not kept as a preference;
  - image zoom is **wheel + drag pan + Home / Fit all**;
  - Part A is approved as below;
  - Part B covers **all the 1D plots**;
  - Part C covers **all four moves**;
  - the calibration printouts' off-by-one is **left as is** (an issue only).

## Why: what the surveys found (read, 2026-12-05)

- **The window never got its own stage.** `docs/SCOPE.md` stage 2 (2026-11-18) moved the readers and the
  reduction into `lss_core`, which grew from 0 to about 22,000 lines. The window layer was never split.
  `mainwindow.py` went from 5,418 lines (2026-11-04) to 11,971 (v2.0.0) to 16,243 today: one `MainWindow` class,
  555 attributes set on `self`, 221 widgets.
- **The image display is about 2,000–2,300 lines of `mainwindow.py`,** plus `mplwidget.py`'s frame code and
  `roipanel.py`. Four views share one figure and clear it in turn: the Pilatus frames, the GID map, GISAXS and
  the patch-progress text. The image draw reads Reflectivity-tab fields, runs `reflectivity.frame_row` on every
  redraw, and sets the geometry (`xcenter`, `distance`, ...) that cuts and the GID patch then read. Shared cursor
  and colour state (`Zdata`, `extent`, `xyzformat`, `imageMin`, `imageMax`) is written by four views.
- **The same image rules are written 4–6 times:** colour limits, log scale, pixels ≤ 0, extents, ROI outlines.
  The copies are in `mainwindow.py`, `roipanel.py`, `gidtab.py`, `errorwindow.py`, `expgui/refl.py` (a second
  frame movie) and `tests/tools/gid_movie.py`. `docs/gui/image_display.md` W1 asked for one shared widget on
  2026-11-22; it was not built.
- **Churn and complexity** (commits since 2026-11-15, counted per method from `git log -p` hunks; branch points
  counted by parsing the code):
  - the busiest methods are the ones every feature adds to: `MainWindow.__init__` (47 commits), `init_signals`
    (347 lines, 22), `buildPreferences` (436 lines, 15);
  - the most tangled, by commits × branch points: `pilSelectedScanChanged` (132 lines, 42 branches, 18
    commits) and `pilDrawFrames`. The other lanes' hotspots (the SPEC parser, `mcaFitLines`,
    `Experiment.reflectivity`, `pilRefPatchData`, the pinhole joins) stay with their lanes (section 6).
- **Measured for pyqtgraph** (`.claude/skills/pyqtgraph`, offscreen on the owner's PC, synthetic frames): a
  movie step takes 3.0–3.6 ms on a 3015 × 688 widget, against 97 ms for the reader's blitted matplotlib step.
  Colours match matplotlib's `imshow` exactly with matplotlib's colour table.

## Part A: one image widget (pyqtgraph)

### A1. Modules

- **`views/`, a new package** for the shared widgets. It sits at the top level beside `roipanel.py` and
  imports Qt, pyqtgraph and `lss_core`, never `mainwindow`. It is named `views` because `ImageView` is already
  taken twice (pyqtgraph's own class, and `lss_toolbox.window.ImageView`).
- **`views/image.py`, `ImagePanel(QWidget)`:** a `pg.GraphicsLayoutWidget` holding 1–6 tiles (each a
  `PlotItem` + `ImageItem`) and one `ColorBarItem`. Everything follows the skill's rules: row-major, `setRect`
  after the first image and on shape changes, levels fixed on every frame, no `setLimits` with the aspect
  lock, no `mkQApp`.
- **`lss_core/display.py`,** already the GUI-free home of limits, kinds, ROI boxes and saturation, gains the
  parts that are pure numpy:
  - `colour_frame(data, scale) -> (array to draw, levels)`: log10 with bad pixels (≤ 0, NaN, ±inf) set below
    the lowest level, as matplotlib's `set_bad`;
  - `extent_for(geometry, axes) -> (x0, x1, y0, y1)`;
  - `pixel_at(extent, shape, x, y) -> (row, col)`, used by the cursor readout.

  These replace the copies in `mainwindow.py`, `roipanel.py`, `gidtab.py`, `errorwindow.py` and
  `expgui/refl.py`.
- **`views/image_save.py`:** `save_image(panel_state, path, dpi)` draws the panel's current data into a file
  with matplotlib, offscreen: the same colour map, levels, extent, titles and boxes. The map-export
  interpolation preference (`map_export_interpolation`) stays. This replaces the toolbar's Save for images.

### A2. The panel's interface

The panel's interface is the only way the window talks to an image:

| Call | Does |
|---|---|
| `set_tiles(n)` | 1–6 tiles, laid out as today (`display.sample` picks which frames) |
| `set_frame(k, data, extent, title=None)` | one tile's data; a movie step is one call |
| `set_scale(log, vmin, vmax, cmap, unit)` | one scale for every tile; the colour bar shows the unit |
| `set_overlays(k, boxes=(), lines=(), saturated=None)` | ROI outlines, the detector-arm line, the saturation cue |
| `view_range()` / `set_view_range(r)` / `home()` / `fit_all()` | sticky zoom across frames and settings |
| signal `cursor(k, x, y, value)` | the readout; the window formats it |
| signal `view_changed(r)` | the window remembers the zoom (`pilDisplay`) |
| signal `region_changed(lo, hi)` | the drag band (GID burn frames) |
| `state()` | what `save_image` and the tests need: per tile data, extent, levels, boxes, titles |

Interaction: wheel zoom, drag pan, right-drag box zoom; the Home and Fit all buttons stay. No toolbar
zoom/pan modes.

### A3. The views that move onto it

Each view gets **its own panel**. Today's `pilMplWidget` becomes a `QStackedWidget` of the frames, the GID map
and GISAXS, so no view clears another's figure.

| View | Today | On the panel |
|---|---|---|
| Pilatus frames: movie, tiles, sum | `pilDrawFrames`, `pilUpdateImages`, `pilMovie*` | frames panel; the movie timer stays in the window, a step is `set_frame` |
| GID patched result: map + 3 profiles | `pilGIDPlot` | **rebuilt, not copied** (owner: "make sure the gid patched result is remade, though not identically"): a map panel with the profiles as a Part B plot beside it, laid out afresh. A live update still replaces the map on screen with its remake. The layout is shown to the owner before it is built |
| GISAXS | `showPilGISAXS` | its own panel |
| 2D tab | `update2dPlotPlot` | its own panel |
| ROI close-ups (Pilatus tab, Reflectivity tab, atlas) | `roipanel.RoiPanel` | `RoiPanel` keeps its profiles and numbers; its image is a one-tile panel |
| GID burn frames | `gidtab.show_burn` | two tiles + `region_changed` (the band, today's `SpanSelector`) |
| Error window frame | `errorwindow.draw_frame` | a one-tile panel |
| Experiment-layout movie | `expgui/refl.RawPage` | the frames panel; frames come per Monc, not re-read from disk each step |
| The patch-progress text | text on the frames' figure | a label over the stack |

**Stays matplotlib:** the error window's GID error maps and the dynamics time map (`pcolormesh` on uneven
grids, not detector images), the expgui mock-ups (`expgui/figures.py`), and `tests/tools/gid_movie.py` (it
writes GIFs).

### A4. What leaves the window, and what is removed

- **Leaves `mainwindow.py` for `views/` and `lss_core/display.py`:** the drawing and scale code of the frames,
  the GID map, GISAXS and the 2D tab. The window keeps the controllers: what to show, from the selection, the
  boxes and the preferences.
- **ROI boxes:** the window computes them once per selection and settings change, and hands them over with
  `set_overlays`. The image draw no longer reads Reflectivity-tab fields or runs `frame_row` itself.
- **Geometry:** `pilGeometry` / `pilExtents` become one function returning a geometry record, used by the image
  panel, cuts, GIOXS and the GID patch. Its values are the ones set today; no number changes (rule 1).
  - The survey suspects (not checked) that a cut depends on the Axes of the last image draw. If a test shows
    that, it is reported as a defect on its own issue, and not changed in this tranche.
- **Removed:**
  - `mplwidget.FrameImage`, `frame_image`, `frame_colours` and `mark_map`;
  - the frame blitting in `MplCanvas`, if nothing else uses it;
  - `pilColourCache`, `pilPrecolour*`, `PIL_COLOUR_BUDGET` and `pilFrameArtists`: the #415 work of
    2026-12-05, not needed at 3 ms per step;
  - the shared `Zdata` / `extent` / `xyzformat` / `imageMin` / `imageMax`;
  - the toolbar wiring for zoom modes (`pilLimitsChanged` on toolbar.mode);
  - `mpl2dwidget.py` once its two users have moved.

### A5. Numbers and behaviour that must not change

- Display only. The legacy export fixtures, the reduction and every saved number are untouched.
- The colour limits (`display.robust_limits` with the beam mask), the default colour map (viridis), nearest
  drawing, the 6-tile limit, the sampling, the sticky zoom and the kept display preferences behave as today.
  Their tests carry over (A6).
- Intended visible changes:
  - the image looks and moves as pyqtgraph does;
  - the toolbar loses Zoom/Pan modes;
  - "Save image…" replaces the toolbar's Save for images.

### A6. Tests

- **New:** `tests/test_views_image.py`, offscreen:
  - colours against matplotlib's own rendering of the same array;
  - the extent and pixel mapping;
  - bad pixels, fixed levels across steps, shape changes;
  - cursor readout equal to `data[row, col]` of the tile under the cursor (the old defect B1, tiles);
  - `save_image` against a matplotlib `imshow` of the same state.
- **Rewritten against the panel:** about 15 test files read matplotlib objects today: `test_gui_movie`,
  `test_gui_display`, `test_gui_pilatus_scale`, `test_saturation_cue`, `test_gui_roi_panel`,
  `test_gui_draw_hidden`, `test_gui_map_preferences`, `test_gui_gid_background`, `test_gid_redraw`,
  `test_gui_pilatus_monitor_labels`, `test_monc_normalised`, `test_gui_workflows`, `test_gui_sum_reject`,
  `test_gisaxs_display`, `test_gui_2dplot` and others.
  - They read the panel's `state()`, `view_range()` and grabbed pixels instead.
  - **Each old assertion keeps its meaning.** The plan lists every old assertion next to its new one (rule 1).
  - Assertions about removed machinery (blitting, the colour cache) are replaced by what they protected: a
    step changes only the frame, and its colours equal a full draw's.
- **Kept as they are:** `test_display.py`, `test_roi_boxes.py`, `test_roi_cues.py` (GUI-free).

## Part B: one data-plot widget (matplotlib), from the atlas plot

### B1. Modules

- **`views/plot.py`:**
  - `DataPlot(QWidget)` wraps today's `MplCanvas`, with its plot options, hidden-tab deferral and toolbar;
  - the drawing toolkit generalised from `atlasplot.py`:
    - `curves(ax, series, style)`: points or lines, coloured by scan (`SCAN_COLOURS`); a point two scans share
      is drawn half in each colour;
    - `errors(ax, q, y, sigma, how)`: the error displays (1σ or 2σ bars, ±σ bands, violins, budget parts);
    - `markers` and `index_labels` (from `mplwidget`), and the legend rules;
    - `Picks`, mapping a clicked artist to its point;
    - `tracks(axes, rows)`, small panels under a curve.
- **`atlasplot.py`** keeps only the atlas's own layers (joins, inset, ratio panel) and draws through the
  toolkit.
- **`mplwidget.py`** keeps `MplCanvas` and plot options (`apply_plot_options`, curve rules) until B is done, then
  holds only what `views/plot.py` imports.

### B2. The plots that move (all the 1D plots)

The table is in order of use and churn. Each plot keeps what it shows; its drawing goes through the toolkit.
Where two plots style the same thing differently, the plan names the difference and takes the atlas's style.

| Plot | Where |
|---|---|
| The atlas | `expgui/atlas.py`, `atlasplot.py` |
| Reflectivity tab | `refRefDataPlotwidget`, `updateRefPlotData` |
| Ref Patch dialogs | `refpatch.ui`, `refpatchsamescan.ui`, `pilRefPatchPlot` |
| Scans and sample height | `specPlotMplWidget`, `updateSpecPlotData` |
| MCA and integrated MCA | `mcaPlotMplWidget`, `mcaIntPlotMplWidget` |
| Cuts | `cutPlotMplWidget` |
| GID map profiles | beside the map panel (A3) |
| GIOXS | `pdgioxs.ui` |
| Burn | `pdburn.ui`, `burnview.py`, `burncompare.py`, the burn trend pages (`mainwindow` 7235, 7643) |
| Compare | `comparetab.py` |
| Dynamics cuts | `dynamicstab.py` (its time map stays as is, A3) |
| Error window plots | `errorwindow.py` (the parts, the budget figures) |
| Plot tab | `PlotMplWidget` |
| Calibration dialogs | `absratioDialog.ui`, `g_l2Dialog.ui`, `g_l3Dialog.ui` |

**Not moved:** the timeline (`timelineview.py`, its own QGraphicsScene, stays standalone, as the owner said),
and the expgui mock-ups.

### B3. Numbers and tests

- Plots only: what is plotted is computed as today. Nothing in B changes a saved number.
- Each plot's tests carry over (`test_gui_ref_*`, `test_gui_mca_*`, `test_gui_cuts`, `test_gui_burn_*`,
  `test_gui_plot_options`, ...).
- **New:** `tests/test_views_plot.py` for the toolkit: error displays, colours by scan, picks.
- The plot-options tests (`test_gui_plot_options`) guard that the options dialog still reaches every plot.

## Part C: the window's busiest code

1. **Dead code out first** (about 400 lines):
   - what goes:
     - the `pilGIDData` method (dead, and shadowed by the attribute of the same name);
     - the `specPeakFit` family and `polynomial`;
     - `imagehjoin` / `imagevjoin` and `questionDialog`;
     - the 227 commented-out `self.connect(...SIGNAL` lines;
   - the fix: `saveGIDData`'s check `getattr(self, 'pilGIDData', None) is None` finds the bound method today and
     is never true before a map exists. A test shows it before the fix.
2. **Preferences as a table:**
   - `buildPreferences` (436 lines) and `setPreference` become `prefsdialog.py`, built from one table (key,
     label, kind, group, tooltip) kept beside `lss_core/preferences.DEFAULTS`. A new option becomes one row.
   - Fixes four options that `save()` drops at restart because they are not in `DEFAULTS`: `timeline_dose`,
     `timeline_env`, `burn_estimator_2026_11_28` and `gid_background_patch`.
   - Guards: `test_gui_preferences`, `test_gui_reduction_options`, `test_gui_map_preferences`,
     `test_reopen_settings`, and a new test that every key written is kept.
3. **Tab wiring:** each tab moved by A or B takes its own signal connections, from `init_signals` into its
   controller's `connect()`.
4. **Frame selection:** `pilSelectedScanChanged` (read the frames, draw, switch tab, all in one) is split into
   `pilReadSelection` (reading, as today), `pilShowSelection` (the panels) and the tab switch.
   - Lines 4920–4960 were changed for #466 (gidder): agree with gidder before moving them, and move them without
     changing them.

## Coordination and limits (main man, 2026-12-05)

- **Not touched:**
  - `TwoDDetector.py`, `lss_core/reflectivity.py` and `lss_core/burn.py` (main man is working there: #463,
    #464, #448);
  - the export and core path behind the legacy fixtures (`_ref`/`_rrf` writers, `Experiment.reflectivity`,
    `lss_core/export.py`). Callers may move; these functions stay where they are;
  - CI workflows.
- **`tests/conftest.py` and `tests/sweep.py`:** small additions only. Restructuring needs main man's word.
- **Packaging (#468, main man):** pyqtgraph moves into `requirements.txt` with A's first window commit. Main man
  pins it in `packaging/requirements-build.txt` and runs the Windows and macOS check builds.
- **Pushing:** each step is posted on #55 before it starts, with the `mainwindow.py` line ranges it moves. Pushes
  take turns with main man and gidder (gh run list first, DM the SHA).

## Order

1. C1, the dead code (small; shrinks every later diff).
2. A, in four steps, each its own commits with CI green:
   - the panel, `lss_core.display` additions and `save_image`, with their tests;
   - frames, the movie and tiles on the panel, and pyqtgraph in `requirements.txt`;
   - the other views of A3;
   - removal of the old code (A4), with the rewritten tests.
3. C2, preferences.
4. B, the toolkit, then the plots in B2's order.
5. C3 and C4, as each tab moves.

## Left to the other lanes (offered as issues, not in this tranche)

- **gidder:**
  - the MCA/XRF fitting window (`mcaFitLines`, `fluorescenceScript`, onto `FluorescenceResult`) and the burn
    tab's numerics;
  - **a recipe for GID maps made with a background frame** (#469; the owner's "Both", 2026-12-05). Today
    `gidScript` returns only a comment for them (`mainwindow` 9171), so live updates and reopening mark them out
    of date instead of remaking them. Since #466 the core takes a background frame. A remake made the #466 way
    won't equal a map saved before it.
- **main man:**
  - the reflectivity patch path in the window (`pilRefPatchData`, `updateRefPlotData`) onto `lss_core`
    (legacy numbers);
  - bringing `TwoDDetector`, `spec_routines` and `mca_routines` into `lss_core`;
  - the four Fresnel copies (their last bits matter to the 0.18 ppm check).
- **Defects to file as issues** (from the survey, not run):
  - the calibration printouts' scan numbers look off by one (`str(i+1)`, `scannum+1`). The owner said to leave
    them as is;
  - defect 13 is still at `mainwindow` 15510;
  - two stray `print()` calls in the legacy burn.

## Risks

- **About 15 image test files are rewritten.** Rule 1 (never weaken a test) is met by the old-against-new
  table in the plan, which a reviewer can read.
- **The offscreen platform has no fonts:** text in the panels is checked through `tickStrings` and `state()`,
  not pixels.
- **Several lanes edit `mainwindow.py` every day:** small commits, announced line ranges, pushes in turn.
- **The GID map and GISAXS take their scale from the Pilatus tab's fields.** This tranche keeps that and passes
  the values in explicitly; whether they should have their own scale is a later question for the owner.
