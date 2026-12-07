# The other image views on the panel: implementation plan 2 of 4 (#465)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every detector image the reader draws, other than the views the spec keeps in matplotlib, is drawn by
the shared pyqtgraph panel `views.image.ImagePanel`: the error window's frame, GISAXS, the GID burn frames, the
ROI close-ups, the Experiment layout's movie and the GID patched result's map. The patch-progress text becomes a
label. What then has no user is removed.

**Architecture:** Plan 1 made the panel and moved the Pilatus frames onto it. This plan adds what the other
views need to the panel (a centred message, marks, texts, curves, shaded spans, a draggable band, a smooth
resampling on screen, a panel without colour bar) and then moves one view per task. Each view gets **its own
panel**: the Pilatus tab's stack gains pages, so no view clears another. The 1-D plots beside an image (the ROI
profiles, the burn line cut, the GID profiles) stay matplotlib until Part B (plan 4), and follow the panel's zoom
through `view_changed`.

**Tech Stack:** Python 3, PyQt5 5.15, pyqtgraph 0.14 (`>=0.14,<0.15`), numpy, scipy (`ndimage.zoom` for the smooth
maps), matplotlib (the 1-D plots and the saved files), pytest offscreen.

**Spec:** `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md`, Part A step 3 (A3) and the
parts of A4 that this step leaves without users. The project skill `.claude/skills/pyqtgraph/SKILL.md` holds every
pyqtgraph fact used here. Read both, and `views/image.py`, before starting.

## Global Constraints

- **Privacy (binding on every subagent):** never open, list or read anything under `sample_data/` (except
  `sample_data/NX_school`, which is public), `Y:\`, a network drive, or a folder named `private`. Never write a
  local file path (anything like `C:\Users\...`) or a user/account name into any committed file, docstring,
  comment, test, MANUAL_NOTES entry or commit message: the repository is public. Refer to the interpreter as
  `git config lss.python`.
- **Rule 1:** never weaken a test. A rewritten assertion keeps its meaning: an assertion on a matplotlib artist
  becomes the same assertion on the panel's `state()` or items. Each task's report lists every assertion it
  rewrote, old against new.
- **Display only:** the legacy export fixtures, the reduction and every saved number stay unchanged. `lss_core/`
  imports no Qt; `lss_core/fitcore/` is vendored and not edited.
- **Not touched:** `TwoDDetector.py`, `lss_core/reflectivity.py`, `lss_core/burn.py`, `lss_core/gid.py`,
  `lss_core/pinhole.py`, the `_ref`/`_rrf` writers, `lss_core/export.py`, the CI workflows. `tests/conftest.py`
  and `tests/sweep.py` take small additions only.
- **gidder's areas:** `gidtab.py`'s numerics, the burn tab and the GID numerics are gidder's. This plan changes
  only how `gidtab.show_burn`, `gidWaitForJob` and `pilGIDPlot` draw. The controller tells gidder before each
  of those pushes.
- **pyqtgraph rules (skill):** import PyQt5 before pyqtgraph; `ImageItem(axisOrder='row-major')`; `setRect` after
  every `setImage`; levels given at every `setImage` (`autoLevels=False`); no `setLimits` with
  `setAspectLocked`; no `pg.mkQApp()`; `useOpenGL` stays False; `autoDownsample=False`.
- **GUI tests:** use the `window`, `loaded`, `recorder` and `qapp` fixtures; assert `recorder.exceptions == []`;
  write only under `tmp_path`. Never monkeypatch a global (such as `os.scandir`) with a spy that assumes its
  argument is a path.
- **Files are CRLF where they are CRLF now:** patch with the Edit tool or a Python script written with the Write
  tool, never a shell heredoc with backslash escapes.
- **Tests:** run only the files of what the task touches, `-n 4` on this PC (`"$(git config lss.python)" -m pytest
  tests/test_x.py -n 4`). Two GUI files fail on this PC before any of this work (`test_gui_status_progress.py`,
  `test_gui_reader_lock.py`) and `test_ngui.py::test_window_builds_with_every_placed_control` fails here on
  display scaling: don't chase them. CI is the check of record.
- **Commits:** stage files by name; never `git add -A`; never `--no-verify`. Each commit message ends with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Implementers commit; they never push.
- **The trail (rule 11), in the task that makes the change:** a user-visible control or behaviour gets its
  tooltip and a `docs/MANUAL_NOTES.md` line. No `OUTPUT_DECISIONS` row is due (display only), unless a task finds
  that a number would change: then it stops and reports.

## Rulings made while writing this plan

- **The 2D tab stays matplotlib.** It draws a user's x, y, z text file with `pcolormesh` on the file's own
  (possibly uneven) grid, offers matplotlib's interpolations, and has label and tick size boxes. The spec keeps
  `pcolormesh` on uneven grids in matplotlib (A3, "Stays matplotlib"); the table's "2D tab: its own panel" row
  conflicts with that rule, and the rule wins. Cost if wrong: one task later, on the same pattern as Task 3.
  `format_pil_coord`, `Zdata` and `extent` stay for it.
- **Saturated pixels on the close-up** are shown by the panel's saturation overlay (`display.saturation_rgba`, as
  on the frames since plan 1), not by matplotlib's square markers. Same pixels, the frames' look.
- **The Experiment layout's movie shows row 0 at the bottom**, as every other frame view does, and its boxes in
  `display.BOX_COLOURS` (signal white, backgrounds cyan) rather than orange. Cost if wrong: one flag.
- **Colour bars:** a panel shows one unless made with `colorbar=False`. The error window's frame and the burn
  frames had none and keep none.
- **Typed colour limits** for GISAXS and the GID map pass through `display.safe_limits`, as the frames' do: a
  limit the panel cannot draw (vmin ≥ vmax, or ≤ 0 on a log scale) becomes a drawable one instead of an
  exception.

---

### Task 1: What the other views need from the panel

**Files:**
- Modify: `views/image.py`, `views/image_save.py`
- Test: `tests/test_views_image.py` (add), `tests/test_views_image_save.py` if it exists (else add the save tests
  to `tests/test_views_image.py`)

**Interfaces (produced; later tasks use exactly these names):**

```python
ImagePanel(parent=None, colorbar=True)        # colorbar=False: no colour bar column at all
panel.clear(message='')                       # no frame shown on any tile; message centred, grey, word-wrapped;
                                              # state()['message'] == message; set_frame on a tile ends it
panel.set_marks(k, marks)                     # marks: [dict(x=, y=, symbol='x'|'s'|'o', colour='w', size=9)]
panel.set_texts(k, texts)                     # texts: [dict(x=, y=, text=, anchor=(0.5, 1.0), colour='w')]
                                              # drawn over a dark translucent box so they read on any colour
panel.set_curves(k, curves)                   # curves: [dict(x=array, y=array, colour='w', dashed=False)]
panel.set_shades(k, shades)                   # shades: [dict(lo=, hi=, orientation='vertical'|'horizontal',
                                              #               colour='#257de0', alpha=0.10)]  fixed, not movable
panel.set_band(band)                          # band: (lo, hi) in y units, or None (hidden). One horizontal
                                              # region on every tile, dragged by the user (its edges or body)
panel.band()                                  # (lo, hi) or None
panel.band_changed = pyqtSignal(float, float) # the user's drag has ended (sigRegionChangeFinished); never
                                              # emitted for set_band
panel.set_interpolation(screen='nearest', saved=None)
                                              # screen 'bicubic': the tiles are drawn from a resampled copy
                                              # (scipy.ndimage.zoom, order 3, of the drawn array, by the whole
                                              # factor that makes it at least 1024 px on its longer side, at most
                                              # 8); value_at, the cursor and state()['frames'][k]['data'] still
                                              # read the data given. saved: what state()['interpolation'] says
                                              # (None: as on screen)
```

`state()` gains, per frame: `marks`, `texts`, `curves`, `shades`; at the top: `message`, `band`, `colorbar`
(bool), and `interpolation` (the saved one). `views.image_save.figure_for(state)` draws every one of them with
matplotlib (marks as `ax.plot` markers, texts as `ax.text` with the same anchor, curves as lines, shades as
`axvspan`/`axhspan`, the band as an `axhspan` with white alpha 0.18 and two dashed white lines, the message as
centred grey text on an axes turned off), honours `interpolation`, and draws no colour bar when `colorbar` is
False.

- [ ] **Step 1: Write the failing tests** in `tests/test_views_image.py` (one test per behaviour; follow the file's
  existing fixtures and style):
  - `clear` shows the message and hides every tile's image; `state()['message']` holds it; a later `set_frame`
    on tile 0 clears the message.
  - `set_marks`, `set_texts`, `set_curves`, `set_shades`: the items are visible with the values given
    (`state()` round-trips them); an empty list hides them; calling twice with fewer entries hides the extra
    items (no item is leaked: count the scene's items before and after).
  - `set_band((0.1, 0.2))` puts one horizontal region on every tile at (0.1, 0.2) and emits nothing; moving
    the region's item as the user would (`region.setRegion((0.12, 0.25))` then
    `region.sigRegionChangeFinished.emit(region)`) emits `band_changed(0.12, 0.25)` once and moves the other
    tiles' regions too; `set_band(None)` hides them; `band()` reports what is shown.
  - `ImagePanel(colorbar=False)` has no `ColorBarItem` in its layout, before and after `set_tiles(2)`.
  - `set_interpolation('bicubic')` on a 10 x 20 frame: the image item's array is larger than 10 x 20
    (`image.image.shape`), `value_at` still returns the given pixel's value, and `state()['frames'][0]['data']`
    is the array given; `set_interpolation('nearest', 'bicubic')`: the item's array is the given shape and
    `state()['interpolation'] == 'bicubic'`.
  - `image_save.figure_for(state)` of a panel with one of each: the figure has the markers, texts, lines and
    spans (count artists by type), no colour bar when `colorbar=False`, the message text when cleared, and its
    `AxesImage.get_interpolation()` equals `state()['interpolation']`.
- [ ] **Step 2: Run them; they fail** for the missing names.
- [ ] **Step 3: Implement** in `views/image.py` and `views/image_save.py`. Items are made once per tile and
  updated in place, as the boxes are (`_Tile`). Use `pg.ScatterPlotItem` for marks, `pg.TextItem` for texts,
  `pg.PlotCurveItem` for curves, `pg.LinearRegionItem(movable=False)` for shades and
  `pg.LinearRegionItem(orientation='horizontal')` for the band; give each a `display.Z` stacking value (add
  keys to `display.Z` if needed: `shade` below the boxes, `band` above the frame, `curve`, `mark`, `text`
  above the boxes). The band's regions are kept in step by the panel (a move of one sets the others with
  their signals blocked). The message is one `pg.TextItem` per panel, centred on tile 0's view, or a `QLabel`
  over the graphics widget: whichever keeps it centred when the panel resizes; say which in the report.
  `set_tiles` keeps every per-panel setting (band, interpolation, colorbar).
- [ ] **Step 4: Run** `tests/test_views_image.py` and the save tests; all pass, and the existing
  `tests/test_gui_pilatus_view.py`, `tests/test_gui_roi_panel.py`, `tests/test_gui_display.py` still pass.
- [ ] **Step 5: Commit** `views/image.py`, `views/image_save.py`, `lss_core/display.py` (if `Z` grew) and the tests:
  "Image panel: message, marks, texts, curves, shades, a draggable band, smooth maps (#465 plan 2)".

### Task 2: The error window's frame on a one-tile panel

**Files:** Modify `errorwindow.py` (`__init__` ~164 where `frameWidget` is made, `draw_frame` 409–446, `refresh`
217–244 where it writes 'No frame: …'). Test: `tests/test_gui_error_window.py`.

- `self.frameWidget` becomes `ImagePanel(figs, colorbar=False)` (object name `errFramePlotWidget`, the same
  tooltip), in the same splitter place.
- `draw_frame`: `set_scale(True, vmin, vmax, 'viridis')` with vmin = max(5th percentile of the positive pixels,
  1e-12) (1e-6 when there are none) and vmax = the image's max (1.0 when not positive), as today;
  `set_frame(0, img, (-0.5, w - 0.5, -0.5, h - 0.5), title)` with today's title text; the three boxes through
  `set_overlays(0, boxes=[dict(rect=display.box_rect(...) or the same (c0 - 0.5, r0 - 0.5, c1 - c0, r1 - r0),
  role='signal' for the first, 'bg' for the others)])`; the "S = n", "L = n", "R = n" counts through
  `set_texts`, anchored at each box's top centre; labels 'column', 'row'; the view set to today's limits
  (`display.roi_region` + 3.5 rows of head room) with `set_view_range`. `self.frameWidget.canvas.ax` goes.
- `refresh`'s failure path: `self.frameWidget.clear('No frame: …')` with today's text.
- **Tests:** `test_nx_example` reads `page.frameWidget.state()`: the frame, three boxes, three texts whose
  strings start 'S = ', 'L = ', 'R = ', the title as today. `test_real_released_run_example` reads
  `state()['message']` and keeps its 'never a frame' assertion.
- [ ] Write the rewritten tests first, see them fail, implement, run `tests/test_gui_error_window.py`, commit
  `errorwindow.py` and the test: "Error window: its example frame on the image panel (#465 plan 2)".

### Task 3: GISAXS on its own panel, and the patch progress as a label

**Files:** Modify `mainwindow.py`: `pilBuildViewHost` (~6382), `pilFramesShown` (~5795), `pilFitAll` (~5850),
`pilSaveImage` (~5867), `pilMplShows` (~5861), `showPilGISAXS` (~7939–8028), `gidWaitForJob` (~8722–8745),
`pilFigureReset` (~5328). Tests: `tests/test_gui_pilatus_view.py`, `tests/test_gui_gid_background.py` (the wait
test only), and a new `tests/test_gui_gisaxs_view.py`.

- **Announce on #55 first** (the controller does): the methods above.
- The stack gains two pages: `pilGisaxsPanel` (an `ImagePanel`, `self.pilGisaxs`) and `pilWaitLabel` (a centred,
  word-wrapped `QLabel`, `self.ui.pilWaitLabel`). A new `pilShowPage(widget)` flushes the frames' panel's
  report (as `pilFigureReset` does) and turns the stack to `widget`; `pilFigureReset` stays for the GID map's
  matplotlib page until Task 7.
- `showPilGISAXS`: every number as today (the geometry, `griddata`, `pilXbin/pilYbin/pilDataBin/
  pilErrorDataBin`, `savePilGISAXS` and the GISAXS cuts read the same arrays). The drawing: `pilShowPage(
  self.ui.pilGisaxsPanel)`; `set_scale(log, *display.safe_limits(vmin, vmax, log), cmap, unit)` with the
  un-logged `pilDataBin` (the panel logs it) and the typed Min/Max; `set_frame(0, pilDataBin, extent, 'GISAXS')`;
  `set_labels('Qxy [Å⁻¹]', 'Qz [Å⁻¹]')` in the screen form (`display.screen_label` or plain text);
  `set_aspect(aspect)`; `set_interpolation(screen, saved)` from `mapInterpolation('map_display')` and
  `mapInterpolation('map_export')` (`'nearest'` / `'bicubic'`, None: as on screen); `fit_all()`.
  `self.Zdata`/`self.extent` are no longer set here.
- **The readout:** the GISAXS panel's `cursor` goes to the same `pilCursorLabel` (`pilCursorMoved`), with
  `xyzformat`.
- **Fit all / Home:** on the GISAXS page, the GISAXS panel's `fit_all()`.
- **Save image…:** on the GISAXS page, `views.image_save.save_image(self.pilGisaxs.state(), path)` through the
  same file dialog the frames use. `pilMplShows` now means the GID map's page only.
- **The patch progress:** `gidWaitForJob` shows the `pilWaitLabel` page and sets its text (today's message);
  no matplotlib. `self.gidWaitText` goes; the test reads `w.ui.pilWaitLabel.text()`.
- **Tests (new file):** on NX school (`test_gui_gid_background._select`'s pattern, one frame selected), GISAXS
  shows the GISAXS page, its `state()` frame is `pilDataBin` over `self.extent`-equivalent bounds
  (`[Qxy0, Qxy1, Qz0, Qz1]` computed as today), log scale as the Log Int box, the colour limits the typed
  ones; Fit all shows the whole map; Save image writes a file whose figure has one image; a cursor event reads
  `xyzformat` with the pixel's value. The refusal test (`test_a_refused_gisaxs_leaves_the_frames_the_view`)
  and the wheel-zoom test keep their meaning with the new page. `test_save_image_on_the_gid_map_page_is_the_
  toolbars_save` stays for the GID page.
- [ ] Tests first, implement, run `tests/test_gui_pilatus_view.py tests/test_gui_gid_background.py
  tests/test_gui_gisaxs_view.py tests/test_gui_map_preferences.py tests/test_gui_tool_availability.py`, commit:
  "GISAXS on its own image panel; the GID patch's progress as a label (#465 plan 2)".

### Task 4: The GID burn frames on a two-tile panel with a draggable band

**Files:** Modify `gidtab.py` (`__init__` ~67, `empty` 82–93, `show_burn` 95–144, `_dragged`); `mainwindow.py`
`showGidBurn` only if its call needs a new argument (it should not). Tests: `tests/test_gui_gid_burn_tabs.py`,
`tests/test_gui_tab_choice.py`.

- The tab gets a vertical splitter: on top `self.frames = ImagePanel(self, colorbar=False)` (object name
  `gidFramesPanel`), below it the existing `self.plot` (`MplWidget`, `gidPlotWidget`), which now holds only the
  line-cut axes.
- `show_burn`: the two frames as two tiles on one scale, `set_scale(log, vmin, vmax, cmap)` with today's
  percentiles (1.0 and 99.999 of the positive pixels on log, of all finite pixels on linear); each tile's
  title as today; `set_labels('', 'Qz (Å⁻¹)')`; the band `set_band(band)`; the reference window
  `set_shades(k, [dict(lo=, hi=, orientation='vertical', colour='#257de0', alpha=0.10)])` when given; `fit_all()`.
  The cut: one axes on `self.plot`, drawn by `burnview.draw_first_last` as today, its x limits the frames'
  Qxy extent; when the user zooms the frames (`frames.view_changed`), the cut's x limits follow
  (`set_xlim(*r[0])`, `draw_idle`), which is what `sharex` gave.
- The band: `frames.band_changed` → `_dragged(lo, hi)` (the SpanSelector and the axhspan/axhline go).
  `self.spans` and `self.axes` go: the cut is `self.cut` (its matplotlib axes) and the frames are the panel;
  rewrite every user of the old names.
- `empty(text)`: `self.frames.clear(text)` and the cut's figure cleared.
- **Tests:** rewrite every read of `tab.plot.canvas.fig.axes` image axes, `tab.axes`, `tab.spans` to the panel
  (`tab.frames.state()`: two frames, the band, the shades) and `tab.cut`. The band test drags the panel's band
  as Task 1's test does and keeps its assertion that the burn test then uses that band.
- [ ] Tests first, implement, run the two files, commit: "GID burn: the first and last frames on the image panel,
  the band dragged on it (#465 plan 2)". The controller tells gidder before the push.

### Task 5: The ROI close-ups' image on a one-tile panel

**Files:** Modify `roipanel.py`, `mainwindow.py` `initRoiPanels` (~6267–6348) and the Reflectivity tab's host,
`expgui/atlas.py` `_roi_side` (~175–216). Tests: `tests/test_gui_roi_panel.py`, `tests/test_gui_per_second.py`,
`tests/test_expgui_atlas.py`, `tests/test_display_panel.py` (the colour-constant check), `tests/test_removed_
controls.py` (if it reads `refADDataPlotWidget.canvas.fig.axes`).

- `RoiPanel` becomes `RoiPanel(panel, canvas, numbers, cues, cursor, logbox, wide=False)`: `panel` an
  `ImagePanel` (one tile) for the close-up, `canvas` a matplotlib canvas for the two profiles only (`axc`,
  `axr`). Everything `show` computes stays: `display.roi_limits` (log by default), `display.roi_region`,
  `roi_boxes` outlines (solid) and the boxes before the peak search (dashed), the profiles with their shaded
  boxes and dotted background level, the numbers and cues labels.
- On the panel: `set_scale(log, vmin, vmax, cmap, units)`; the whole frame `set_frame(0, image, (-0.5, cols - 0.5,
  -0.5, rows - 0.5), title)` (no slicing: the panel draws a whole frame in milliseconds); `set_aspect('equal')`;
  the view `set_view_range` to the region (with today's `_view_limits` logic for square pixels dropped: the
  aspect lock does it); `set_overlays(0, boxes=…solid and dashed…, saturated=display.saturation_rgba(soft,
  hard))`; the beam `set_marks(0, [dict(x=col, y=row, symbol='x', colour='w', size=9)])`; `clear(message)` for
  no close-up. The user can wheel-zoom and pan the close-up; the next frame of a movie keeps the zoom only while
  the region is the same (store the user's view from `view_changed` with the region it was made on).
- `art` keeps `axc`, `axr`, `lines`, `levels`, `spans`, `yscale`; the image keys go. The cursor: the panel's
  `cursor` gives 'col %d, row %d: %.4g' as today; `motion_notify_event` on the profiles' canvas keeps the
  profile readout.
- **Hosts:**
  - Pilatus tab: `pilRoiPanel` holds the `ImagePanel` (object name `pilRoiImage`) over the profiles' canvas
    (`pilRoiCanvas`, now profiles only) when stacked.
  - Reflectivity tab: `refADDataPlotWidget` (a promoted `Mpl2DWidget` in `mainwindow.ui`) is replaced at start-up
    by a host widget holding the `ImagePanel` (`refRoiImage`) left and the profiles' canvas right (`wide`), via
    `_replaceInLayout`; the labels row stays above. Its matplotlib toolbar goes: the panel zooms with the
    wheel, and a small 'Fit' button on the labels row (`refRoiFitPushButton`, with a tooltip) shows the region
    again (`panel.set_view_range(region)`). `self.ui.refADDataPlotWidget` then names the host.
  - Atlas: `_roi_side` makes an `ImagePanel` (`reflAtlasRoiImage`) over its profiles' canvas.
- **Tests:** every read of `pilRoi.art['im']` / `art['note']` / `art['old']` / image axes moves to
  `pilRoi.panel.state()` (the scale's log flag for `art['im'].norm`, the dashed boxes for `art['old']`,
  `state()['message']` for `art['note']`); `art['axc'].get_yscale()` stays. The cursor test sends the panel's
  `cursor` signal (or moves the mouse over its viewbox as `test_gui_pilatus_view.py` does) and keeps its
  expected text. `tests/test_display_panel.py`'s check that `display.BOX_COLOURS` match `roipanel.SIGNAL_COLOUR` /
  `BG_COLOUR` stays; `STROKE` stays in `roipanel` as long as `errorwindow` or a test imports it, else the check
  moves to `display.BOX_HALO`.
- [ ] Tests first, implement, run the files above plus `tests/test_gui_pilatus_view.py`, commit: "ROI close-ups:
  the frame on the image panel, the profiles beside it (#465 plan 2)". Announce the `mainwindow.py` methods on
  #55 first (the controller).

### Task 6: The Experiment layout's movie on the frames panel, frames per Monc from memory

**Files:** Modify `expgui/refl.py` `RawPage` (~892–1159: the frame card, `draw_frame` 1054–1116, `boxes`). Test:
`tests/test_expgui_refl.py`.

- The frame card's `Figure`/canvas/toolbar become an `ImagePanel` (`reflRawFramePanel`), same card tooltip.
- **Frames from memory, per Monc** (spec A3): a frame is read from disk once per series and kept
  (`self._frames: dict path -> (image, error)`, cleared when the series or SPEC file changes, at most 256
  frames kept, oldest dropped first). What is drawn is `image / f.monitor` (per Monc; the colour bar's unit
  'counts / Monc', or 'counts' when `f.monitor` is not positive), the boxes from the raw `image`/`error` as
  today (`self.boxes`).
- Drawing: `set_scale(log, *display.robust_limits([shown], log))` (log from `logCheck`), `set_frame(0, shown,
  (-0.5, cols - 0.5, -0.5, rows - 0.5), title)` with row 0 at the bottom (ruling), `set_overlays` with the
  boxes (signal white, backgrounds cyan: `role`), `set_labels('column (px)', 'row (px)')`. The view: the zoom
  check's ROI view (centre ± span as today, in the new orientation) on a new series or when the zoom box
  changes; otherwise the panel keeps the user's view (no reading of axes limits). `message_on(...)` becomes
  `panel.clear(...)`.
- **Tests:** `test_expgui_refl.py`'s frame assertions move to `raw.panel.state()`: a frame, boxes. Add: stepping
  the slider back and forth over the same frames opens each file once (count `TwoDDetector.openFile` calls with a
  spy on the detector object's method, not a global), and the drawn data equal `image / monitor`.
- [ ] Tests first, implement, run `tests/test_expgui_refl.py`, commit: "Experiment layout: the frames movie on the
  image panel, per Monc, read once (#465 plan 2)".

### Task 7: The GID patched result, rebuilt (waits for the owner's layout answer on #465)

**Do not start before the controller has the owner's answer** (spec A3: "The layout is shown to the owner before
it is built"). The controller writes the chosen layout into the ledger and into this task's dispatch.

**Files:** Modify `mainwindow.py` `pilGIDPlot` (~8900–9067), `gidShowMap` (~8828), `pilBuildViewHost`,
`pilFitAll`/`pilGenericFit`, `pilSaveImage`/`pilMplShows`, `updateFormFactor` (~8605). Tests:
`tests/test_gui_gid_background.py`, `tests/test_gid_redraw.py`, `tests/test_gui_map_preferences.py`,
`tests/test_gui_tool_availability.py`, `tests/test_gid_worksheet.py`.

What holds for every layout the owner may choose:
- The map on its own `ImagePanel` page (`pilGidPanel`, `self.pilGid`): the regridded data as today
  (`gidProducts`, `gidProductsKept`: no number changes; `test_a_redraw_does_not_regrid_the_map` keeps its
  meaning), `set_scale` from the Min/Max boxes through `display.safe_limits`, the colour map, aspect, the
  interpolations from the map preferences (`set_interpolation`), the form-factor curves through `set_curves`,
  the title (today's suptitle text) through `set_title`.
- The three profiles (integrated over Qxy against Qz, over Qz against Qxy, the four Qz-binned cuts) on one
  matplotlib canvas beside or below the map, as the owner chooses. They follow the map's zoom: the profile
  against Qz takes the map's y range, the two against Qxy its x range, on every `view_changed` and after every
  draw. `test_the_patched_map_fills_the_canvas_registered_and_clear`'s "registered" assertions become: after a
  zoom of the map, the profiles' limits equal the map's range on the shared axis; its "clear" assertions (no
  overlapping labels) apply to the profiles' canvas.
- **A live update keeps the user's zoom**: `gidShowMap` redraws in place (`set_frame` on the same panel, the
  profiles' data replaced), it does not rebuild. The colour limits still follow the new data as today
  (Min/Max set from the new map) unless the owner answers otherwise.
- Readout through the panel's cursor (the value of the map pixel, `xyzformat`); `format_pil_coord` stays for the
  2D tab only.
- Save image… writes the map and its profiles in one file: the panel's `figure_for(state)` axes plus the
  profiles redrawn beside them, or two files (`…_map.png`, `…_profiles.png`) if one figure cannot hold both
  cleanly: report which.
- `test_gui_map_preferences.py`'s spies on `print_figure` move to the panel's `state()['interpolation']` and
  the saved figure's `AxesImage.get_interpolation()`.
- [ ] Tests first, implement, run the files above, commit: "GID patched result: the map on the image panel, the
  profiles following its zoom, laid out as the owner chose (#465 plan 2)". The controller tells gidder before
  the push.

### Task 8: What has no user left, out; the trail

**Files:** `mainwindow.py`, `mainwindow.ui`, `mplwidget.py`, `mpl2dwidget.py`, `docs/MANUAL_NOTES.md`,
`docs/notes/2026-12-07-other-views-on-the-panel.md` (new, rule 5), the tests that named removed things.

- Once Tasks 2–7 are on `main`, remove what no code calls any more (grep before each removal, and list the
  greps in the report): the GID map's matplotlib page and `pilFigureReset`, `pilGenericFit`, `pilMplShows`;
  `mapImshow` and `mplwidget.mark_map` if the 2D tab does not use them; the `pilMplWidget` and
  `refADDataPlotWidget` promoted `Mpl2DWidget`s in `mainwindow.ui` replaced by plain `QWidget` placeholders, and
  `mpl2dwidget.py` with its line in the file list (~780) once nothing imports it; `roipanel.STROKE` and the
  matplotlib image code of `RoiPanel` if unused. `Zdata`, `extent`, `xyzformat`, `imageMin`, `imageMax` stay
  while the 2D tab or the frames use them.
- `ngui/inventory_text.py`: regenerate with `tests/tools/ngui_inventory.py` only if a test needs it (rule 11).
- The note: what moved, the rulings above, what was measured (each view's draw time before and after on NX
  school, offscreen, median of 20, same PC, same run), and what stays matplotlib.
- MANUAL_NOTES: one line per changed interaction (the burn band dragged on the frames, the close-ups' wheel
  zoom and Fit, the Experiment layout's movie per Monc, the GID map's zoom kept through a live update).
- [ ] Remove, run the GUI files touched by Tasks 2–7, commit: "Image views: the matplotlib image code they left,
  out; the trail (#465 plan 2)".
