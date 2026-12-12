# Every 1D plot through the toolkit, a line-weight preference (#465 plan 4, batch 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the line weight becomes one global preference (heavier by default), legends return to the old font size,
markerless error curves stay markerless, and every remaining matplotlib 1D plot draws through `views/plot.py`.

**Architecture:** batch 1 (`docs/superpowers/plans/2026-12-09-data-plot-toolkit.md`) made `views/plot.py` and moved
the Scans tab, the Ref Patch dialogs and the Reflectivity tab onto it. This batch first gives the toolkit roles (data
line, error bar, fit/model line, emphasis line, reference line) whose widths all follow one weight, set from a
preference; then each remaining plot calls the toolkit for its curves, keeping what it shows and, where its colours
mean something (quantity, model, contribution, time, a role), keeping those colours.

**Tech Stack:** Python 3, matplotlib, PyQt5; pytest.

**Spec:** `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md` Part B. The owner, 2026-12-09,
after prototype sheets of every plot (each as now beside the atlas's style, lines 60 % heavier): "Do them all. But
increase line width further (make this a global preference) and increase the font size of all the legends to match
the old. Where markers were not drawn (just error), match that style." The inventory of the plots (file:line of each
drawing function, its tests): `local-studies/465-plan4-look/INVENTORY.md`, outside the clone; the controller pastes
what a task needs.

## Global Constraints

- All of batch 1's Global Constraints hold (public repository: no local paths or account names in anything committed;
  never read `sample_data/` except `sample_data/NX_school`, `Y:\`, network drives or folders named `private`; tests
  never write into `sample_data/`; drawing only, no computed or saved number changes; never weaken a test; stage by
  name; the Co-Authored-By line; `mainwindow.py` dense style; run pytest offscreen and with
  `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`).
- **Roles and widths** (all scale with the weight `W`, the preference `plot_line_weight`, default 2.0; the prototypes
  were 1.6): data line `LINE_LW = 0.6*W`; error bar `ERROR_LW = 0.8*W`, alpha 0.75, no caps, the log clip; fit or model
  line `FIT_LW = 1.0*W`; emphasis line (a total or sum a plot drew thicker than its other lines) `EMPHASIS_LW = 2.2*W` (the atlas's emphasis);
  reference line (axvline/axhline, thresholds, separators, change times) `REF_LW = 0.9*W`; the atlas's curve
  `CURVE_LW = 0.5*W`; marker edge `MARKER_MEW = 0.4*W`; marker size `MARKER_MS = 3.4` (not scaled).
- **Legends:** the toolkit's `legend()` sets no font size, so the legend has matplotlib's default (`legend.fontsize`,
  'medium', the axes' font as Plot options and `match_plot_fonts` set it), as every window legend had before; no frame.
- **Markers:** a curve drawn before without markers (`fmt='-'`, `'b-'`, a line with error bars, steps) stays without
  markers: `points(..., markers=False)`. A curve with markers takes the toolkit's 'o' 3.4 filled, unless its marker
  meant something (a shape per method, hollow for a partner fit): then its shape and fill stay, at the toolkit's size
  and edge width.
- **Colours:** curves told apart only by order take `colour(k)`; colours that mean quantity, model, contribution,
  time, peak, method or role are kept as they are.

---

### Task 5: the weight preference, the old legend size, markerless curves

**Files:**
- Create: `lss_core/plotstyle.py` (the style's pure-matplotlib part: the weight, the widths by role, marker size and
  edge, error alpha, log clip, the colours `SCAN_COLOURS`/`DATASET_COLOURS`/`GREY`, `set_weight`/`weight`, and
  `weight_from_prefs(prefs=None)` reading `plot_line_weight` through `lss_core.preferences.load()`; no Qt, no
  `views` import). Main man, 2026-12-09: `lss_core` must not import `views` (scripts import the core, and `views`
  may pull Qt); `lss_core/burn.py` will use this module in Task 8.
- Modify: `views/plot.py` (imports the constants and `set_weight`/`weight` from `lss_core.plotstyle`, re-exporting
  them so `V.LINE_LW` etc. keep working; read through the module at call time, never copied at import),
  `tests/test_views_plot.py`; new `tests/test_plotstyle.py` (imports `lss_core.plotstyle` in a subprocess and checks
  that neither `PyQt5` nor `views` is in `sys.modules` afterwards)
- Modify: `lss_core/preferences.py` (`DEFAULTS`), `prefsdialog.py` (a Row in the 'Plotting' group and an AFTER_SAVE
  effect), `mainwindow.py` (apply the preference at start-up)
- Modify: `docs/MANUAL_NOTES.md` (the batch-1 entry: one sentence on the preference), `docs/notes/2026-12-09-data-plot-style.md` (the owner's second answer)
- Test: `tests/test_gui_plot_weight_pref.py` (new)

**Interfaces:**
- Produces: `views.plot.set_weight(w)`, `weight() -> float`, the constants `EMPHASIS_LW`, `REF_LW`, the keyword
  `points(..., markers=True)`, `ref_line(ax, *, x=None, y=None, colour_='k', ls=':', **kw)`; `legend()` without a size.

- [ ] **Step 1: Tests first.** In `tests/test_views_plot.py`: the weights test becomes a test of the relations at the
  default (`V.weight() == 2.0`; each constant equals its factor times the weight) and of `set_weight(2.5)` changing
  every constant (restore with `set_weight(2.0)` in a `finally`); `points(..., markers=False, joined=True)` draws a line
  with no marker and still its error bars; `ref_line` draws an axvline or axhline `REF_LW` wide; `legend()`'s texts
  have `matplotlib.rcParams['legend.fontsize']` resolved size (compare with `ax.legend()`'s own), not 6.5. New
  `tests/test_gui_plot_weight_pref.py`: the Preferences dialog has a "Line weight" combo in Plotting whose choices are
  1.6, 2.0 (default), 2.5 and 3.0; choosing 2.5 makes `views.plot.weight() == 2.5`, keeps it in `window.prefs`, and
  redraws the Scans tab with the new width (a container's line width equals `0.6*2.5`); a new window starts with the
  saved weight. See `tests/test_gui_preferences.py` and `tests/test_gui_map_preferences.py` for how the dialog is
  driven. Run; see them fail.
- [ ] **Step 2: The toolkit.** Make the widths module globals recomputed by `set_weight(w)` (clamped to 0.5..5); the
  default `WEIGHT = 2.0`. `points()` gains `markers=True`: with `markers=False` the format is `'-'` if joined else
  `'none'`-marker line (error bars only). `legend()` passes no `fontsize`. `ref_line()` as above. Everything reads the
  module globals at call time (never copy a width at import), and `atlasplot.py` reads `V.<NAME>` at call time
  (check: a `from views.plot import LINE_LW` would freeze it).
- [ ] **Step 3: The preference.** `DEFAULTS['plot_line_weight'] = '2.0'` (strings, as other combos). A Row
  `Row('plot_line_weight','combo','Plotting','Line weight',name='prefPlotLineWeightComboBox',items=(('Thin (1.6)','1.6'),
  ('Medium (2.0, default)','2.0'),('Heavy (2.5)','2.5'),('Heavier (3.0)','3.0')),tip=...)`; the tip (rule 9) says it
  scales every data, error, fit and reference line of the 1D plots and saved figures of them, that the MCA spectra
  panel and the images keep their own widths, and that Plot options' per-curve widths still win. AFTER_SAVE:
  `V.set_weight(float(value))`, then redraw every 1D plot that has data (find how a Plot options change redraws all
  tabs, `redrawPlotTab`/`registerPlotCanvases`, and do the same for each tab with a canvas; plots in dialogs pick it
  up at their next draw). At start-up (where the window reads its prefs) call `V.set_weight`.
- [ ] **Step 4:** In `updateRefPlotData` (Task 4) the lb/rb lines pass `marker=''` with `joined=True`, which makes
  matplotlib warn; make them `markers=False`. Batch 1's tests that compared with a literal width or `LEGEND_PT` compare with the toolkit's
  constants (they used names, so they should pass unchanged; fix any that do not and say so). Remove `LEGEND_PT` if
  nothing uses it.
- [ ] **Step 5: Run** `tests/test_views_plot.py tests/test_gui_plot_weight_pref.py tests/test_gui_preferences.py
  tests/test_gui_map_preferences.py tests/test_gui_reduction_options.py tests/test_reopen_settings.py
  tests/test_gui_spec_plot_style.py tests/test_gui_ref_patch_style.py tests/test_gui_ref_plot_style.py
  tests/test_atlasplot.py tests/test_gui_plot_options.py`. Regenerate nothing else (rule 11: the GUI inventory entry
  for a new control IS needed now: add the combo to `docs/gui/inventory/*.yaml` and RETIRE it or place it in
  `ngui/layout.py`, then run `tests/tools/ngui_inventory.py`, as `tests/test_gui_map.py` and `tests/test_ngui*.py`
  require; run those tests).
- [ ] **Step 6: Commit**: "Line weight as a preference (default 2.0), legends at their old size, markerless error curves (#465 plan 4)".

### Task 6: Cuts, Plot tab, MCA integrated and Fit check, GIOXS, Compare

**Files:** `mainwindow.py` (Cuts: `updateCutData` curves, `updatePilGIDCutData`, `updateCutPlotData`'s legend,
`fitCuts`' lines; Plot tab: `updatePlotPlot`, `graPlotPlot`; MCA: `updateMcaIntPlot`; GIOXS: `pilGioxsRun`),
`mcacheck.py`, `comparetab.py`; tests `tests/test_gui_plot_style_tabs.py` (new).

- [ ] **Step 1: Test first** (one test per plot, each on `synth` data or NX school copied to tmp_path): its data
  curves are toolkit containers (colour by order, `LINE_LW`, `ERROR_LW`), markerless where they were (Cuts per-frame
  curves `fmt='-'`, the GID cut `'b-'`, Plot tab's `'-'` style), the method shapes of the MCA integrated pane kept
  ('o' reader, 's' hollow XeRay, '^' hollow PyMca), fit lines `FIT_LW` with their colours, reference lines (`axvline`
  per peak) `REF_LW`, the legend through `V.legend` where there was one. Run; see them fail.
- [ ] **Step 2: Change the calls**, plot by plot, each keeping its data path, labels, scales, offsets, fonts and
  limits. Where the Cuts title forces fontsize 16 or the Plot tab sets its own font sizes, leave them (not part of
  this change). The Compare tab's ratio panel draws each ratio in its curve's colour.
- [ ] **Step 3: Run** the new test and each plot's guards: `test_gui_cut_axis.py test_gui_peak_fit.py
  test_gui_pilatus_monitor_labels.py test_gui_cuts.py test_residuals.py test_gui_peakfit_residuals.py
  test_gui_mca_plots.py test_gui_mca_fit_check.py test_mca_checks.py test_gui_gioxs.py test_gui_compare.py
  test_gui_plot_options.py test_plot_customization.py`. Commit: "Cuts, Plot tab, MCA integrated, GIOXS and Compare drawn through views.plot (#465 plan 4)".

### Task 7: Dynamics, the Error window, the GID profiles, the GID tab's burn cuts, the ROI profiles

**Files:** `dynamicstab.py` (`draw_cuts`, `draw_panels`, `_eb`), `errorwindow.py` (`draw_parts` of both pages, the
between-scans and join-miss pages' curves), `views/gid_result.py` (`draw_qz_profile`, `draw_qxy_profile`,
`draw_cuts`), `burnview.py` `draw_first_last`, `roipanel.py` `_profiles`; tests `tests/test_gui_plot_style_views.py` (new).

- [ ] **Step 1: Test first:** colours kept where they mean time (dynamics cuts, viridis), peak/method (dynamics
  panels), contribution (error window, `errorwindow.STYLE`), first/last (burn cuts); widths by role (the error
  window's total line `EMPHASIS_LW`; its parts `FIT_LW` as model lines; the dynamics panels' fast error bars
  `mplwidget.errorbars` keep their one-line structure and take `LINE_LW`/`ERROR_LW`: give `mplwidget.errorbars`
  width arguments rather than replacing it, since `tests/test_plot_speed.py` and the spectra save use it); the GID
  profiles markerless with error bars (`markers=False`), the four binned cuts in `colour(k)`, the red dashed
  separators `ref_line`; the ROI profiles' black steps `LINE_LW`, markerless. `tests/test_gui_dynamics.py` indexes
  lines by position: keep the artist count and order. Run; see them fail.
- [ ] **Step 2: Change the calls**, keeping layouts, twin and secondary axes, hover tooltips, legends' places.
- [ ] **Step 3: Run** the new test and `test_gui_dynamics.py test_dynamics*.py test_gui_error_window.py
  test_error_budget*.py test_views_gid_result.py test_gid_redraw.py test_gui_gid_background.py test_gui_gid_burn_tabs.py
  test_gui_roi_panel.py test_plot_speed.py test_views_spectra_save.py`. Commit: "Dynamics, Error window, GID profiles, burn cuts and ROI profiles through views.plot (#465 plan 4)".

### Task 8: the burn plots

**Files:** `mainwindow.py` (`pilRefBurn`, `pilGidBurn`, `burnVerdictPlot`), `burncompare.py` (`draw`), `burnview.py`
(`draw_frame_fit`, `LiveTrends`), and `lss_core/burn.py` (`plot`, `draw_summary`, `_residual_panel`; drawing calls only, main
man agreed 2026-12-09); tests
`tests/test_gui_plot_style_burn.py` (new).

- [ ] **Step 1: Test first:** colours by quantity (`lss_core.burn.COLOURS`) and by model (`burncompare.MODEL_COLOURS`)
  kept; data points toolkit-sized; model lines `FIT_LW` with their dashes; the change time and thresholds `ref_line`;
  the legacy fits `'r--'` `FIT_LW`; `tests/test_gui_burn_trends.py`'s line counts kept. Run; see them fail.
- [ ] **Step 2: Change the calls.** Main man agreed (2026-12-09) to `lss_core/burn.py`'s drawing calls only: line
  widths, markers, bars, legend; no number, no signature, nothing in the fit or its tables. It takes its widths from
  `lss_core.plotstyle` (never `views`). `tests/tools/burn_figures.py`'s committed PNGs will differ from what it now
  draws; don't regenerate them on this PC: the release's "figures on the runner" workflow remakes them (say so in
  the report; the controller says so in the PR).
- [ ] **Step 3: Run** `test_gui_burn_trends.py test_gui_burn_summary_style.py test_gui_gid_burn_tabs.py test_burn_compare.py
  test_gui_burn_dose.py test_plot_fonts.py test_residuals.py test_burn*.py` and the new test. Commit: "Burn plots through views.plot (#465 plan 4)".

### Task 9: the calibration dialogs and the atlas's join dialog; docs

**Files:** `mainwindow.py` (`calabsrat`, `g_l2plot`, `g_l3plot`: their two identical drawings become one method),
`expgui/atlas.py` (`JoinDialog.draw`), `docs/MANUAL_NOTES.md`, `docs/notes/2026-12-09-data-plot-style.md`; tests
`tests/test_gui_plot_style_calib.py` (new).

- [ ] **Step 1: Test first:** red points (toolkit-sized, 'o') and the blue fit `FIT_LW`, as roles; g_l2 and g_l3 draw
  through one method; the join dialog's kept points in their scans' colours, left-out red x and the joint fit
  `FIT_LW`. Run; see them fail.
- [ ] **Step 2: Change the calls**; `tests/test_gui_absorber_ratio.py` reads `ax.lines[:2]` (points then curve): keep
  that order. The printouts' off-by-one stays (the owner's ruling).
- [ ] **Step 3: Docs:** the note gains a section "Every plot (batch 2)" listing the plots, the roles and the
  preference; MANUAL_NOTES' entry is extended (What: all 1D plots; Caveats: colours that mean something are kept; the
  MCA spectra panel and images keep their own look).
- [ ] **Step 4: Run** the new test and `test_gui_absorber_ratio.py test_known_defects.py test_expgui_atlas.py`.
  Commit: "Calibration dialogs and the atlas join dialog through views.plot; the plot-style note for every plot (#465 plan 4)".
