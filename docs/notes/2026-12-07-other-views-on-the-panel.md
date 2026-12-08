# The other image views on the pyqtgraph panel: what moved, what was ruled, how fast, what stays matplotlib

- **Date, who:** 2026-12-07, GUI manager session (#465, plan 2: `docs/superpowers/plans/2026-12-07-other-views-on-the-panel.md`)
- **Answer:**
  Each statement is tagged: *(measured)* by a run or a test, *(read)* in the code, *(not measured)* a judgement.
  1. **What moved** *(read; each by its task's tests)* onto `views.image.ImagePanel` (plan 1 had moved the Pilatus frames): the error window's
     example frame, GISAXS (its own page of the Pilatus view), the GID tab's first and last burn frames (the band
     of Qz dragged on them), the ROI close-ups (Pilatus tab, Reflectivity tab, the Experiment layout's atlas), the
     Experiment layout's frames movie, and the GID patched result's map (its own page, layout A as the owner chose,
     the three profiles registered to it in pixels and limits, `views/gid_result.py`). The GID patch's progress is
     a label. Then what had no user left went: the Pilatus tab's matplotlib page and toolbar (`pilFigureReset`,
     `pilGenericFit`, `pilMplShows`, the toolbar's Home and Save), `mapImshow`, `mplwidget.mark_map`, the
     `_lss_map` swap in `MplCanvas.print_figure` and its loop in `applyMapPreferences`, and `mpl2dwidget.py`.
     `pilMplWidget` and `refADDataPlotWidget` are plain `QWidget` placeholders in `mainwindow.ui`, their names kept
     (the start-up page; the close-up's host). `roipanel.STROKE` stays (the error window's annotations use it).
  2. **Rulings** *(read: the plan and the owner's answer)* (the plan's, and the owner's answer of 2026-12-07 16:14): the 2D tab stays matplotlib; saturated
     close-up pixels are tinted as on the frames; the Experiment layout's movie shows row 0 at the bottom with the
     boxes in `display.BOX_COLOURS`; a panel has a colour bar unless made without (the error window's frame and
     the burn frames have none); typed limits go through `display.safe_limits`; the GID result is layout A; a
     live update keeps the zoom when the extent is the same, and its colour limits follow the new map as before;
     a refused GID patch keeps the last good map (screen, Save image… and Export GID agree).
  3. **Draw times, before and after** *(measured, `tests/tools/bench_image_views.py`)*: one step of each view (its
     own redraw entry point, then the events and a `grab()` of the view's widget, which paints it now); median of
     20 after 2 warm-up steps, offscreen, the window resized to 1600 x 1000 (offscreen gives its minimum width), on
     one PC. "Before" is BASE b970f725, every row in one run on 2026-12-07. "After" is eae269fb plus this note's
     first commit (048cb32f), in a second run the same day, except the two GID result rows: those were run again on
     2026-12-08 on 588e7a63 plus the review fixes of this note (Task 7's fix rounds included). The other views
     changed little after 048cb32f (the close-up's halo, the colour bar's room, the movie's memory key); in the
     2026-12-08 run they came out within 15 % of the table's "after" (error window 6.8 ms, ROI 30.6 ms, burn
     85.4 ms, movie 19.5 ms, GISAXS 3.80 s and 3.83 s).

     | view, step | data | before (b970f725) | after | after measured on |
     |---|---|---|---|---|
     | error window frame, `draw_frame` | NX 6-9, the example frame | 41.7 ms | 7.3 ms | 048cb32f |
     | GISAXS, Show GISAXS | NX scan 11, frame 0 | 3980 ms | 4074 ms | 048cb32f |
     | GISAXS, colour map changed | the same | 3974 ms | 3922 ms | 048cb32f |
     | ROI close-up (Pilatus tab), `RoiPanel.show` alternating two frames | NX scan 6 | 50.7 ms | 35.2 ms | 048cb32f |
     | GID patched result, `pilGIDPlot` | NX 11 + 12, map in Q | 285.9 ms | 25.3 ms | 588e7a63 + fixes |
     | GID patched result, colour map changed | the same | 261.5 ms | 26.7 ms | 588e7a63 + fixes |
     | GID burn frames, `show_burn` (frames, band, line cut) | synthetic GID burn (`synth.make_gid_burn_dataset`, seed 5): NX school has none | 208.5 ms | 86.7 ms | 048cb32f |
     | Experiment layout movie, a step between frames 1 and 2 | NX, the first series | 95.3 ms | 19.5 ms | 048cb32f |

     GISAXS's step is mostly its regridding to Q (`griddata`) *(inferred, not measured apart: the step is about
     3.9 s before and after while the GID map's draw is under 0.3 s; the regridding was not timed on its own)*, so
     its drawing is lost in the spread (3.6-4.9 s) *(measured)*. The GID map's "after" redraws the map only, since the
     profiles' data did not change (review M3 of Task 7) *(read)*; before, the whole matplotlib figure was drawn
     *(read)*. The movie's "before" read the frame from disk at every step and drew its page (2043 x 1028 grabbed);
     "after" takes it from memory and paints the panel (1655 x 603 grabbed) *(read; the sizes measured)*: the two
     rows grab different widgets. The ROI close-up's step still draws its two matplotlib profiles *(read)*.
  4. **Stays matplotlib** *(read)*: the 2D tab (a user's x, y, z file on its own, possibly uneven grid, `pcolormesh`), the
     GID map's three profiles, the close-ups' profiles, the GID burn's line cut, every 1D plot, and every saved
     figure (`views/image_save.py`, `views/gid_result.py` draw the files with matplotlib from the panel's state).
  5. **Left as it is:** the Experiment layout's frame memory drops the oldest frame first (at most 256 frames or
     400 MB), so a series longer than that, played round, reads every frame again each time (FIFO thrash) *(read)*.
     Not changed: such series are rare *(not measured: a judgement)*, and a step from disk is what every step was
     before *(read)*.
- **How it is known:** run (`tests/tools/bench_image_views.py`, offscreen, with `git config lss.python`; BASE timed
  from a temporary worktree, removed afterwards: `--repo` names it); the tests of each task (`tests/test_views_image.py`,
  `tests/test_views_gid_result.py`, `tests/test_gui_gid_background.py`, `tests/test_gui_roi_panel.py`,
  `tests/test_gui_gisaxs_view.py`, `tests/test_expgui_refl.py`, `tests/test_gui_error_window.py`,
  `tests/test_gui_gid_burn_tabs.py`, `tests/test_gui_pilatus_view.py`); the reports and reviews of plan 2.
- **Numbers that changed** (rule 1, if any): no number of a successful action changes. Display only: the
  reduction, the exports and the saved numbers are unchanged. One state is put back: after a refused legacy GID
  patch the absorber factor is the one before the press (it had kept the patch's), and the frames normalised
  after it read that factor (`pilFrameNormalised`, `pilNormaliser`) *(read; the restore by a test,
  `tests/test_gui_gid_background.py`)*.
