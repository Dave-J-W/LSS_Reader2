# The Scans, Ref Patch and Reflectivity plots take the reflectivity atlas's style, through one toolkit

- **Date, who:** 2026-12-09, gui man (asked by the owner; #465 plan 4)
- **Answer:** the Scans tab, the Ref Patch dialogs (the join, the identical-scans window, the joint fit's residual
  dots) and the Reflectivity tab draw their points, error bars, fits and legend through `views/plot.py`, in the
  reflectivity atlas's style with the lines 60 % heavier. A change of look is now one change there.
  - **Style numbers:** `WEIGHT = 1.6`; filled circles `MARKER_MS = 3.4`, `MARKER_MEW = 0.4 * WEIGHT`; the thin line
    joining a scan's points `LINE_LW = 0.6 * WEIGHT`; error bars `ERROR_LW = 0.8 * WEIGHT`, `ERROR_ALPHA = 0.75`,
    no caps; on a log axis a bar's lower end that would reach zero stops at `y * LOG_CLIP`, `LOG_CLIP = 1e-3`; fit
    and model lines `FIT_LW = 1.0 * WEIGHT`; legend `LEGEND_PT = 6.5` points, no frame; the atlas's eight scan
    colours (`SCAN_COLOURS`).
  - **Colours by scan:** a scan has the colour of its position in the patch order, the same in the Ref Patch
    window and in the Reflectivity tab. The Ref Patch dialogs draw both branches (first join, later joins) with one
    function; the joint fit's residual dots take the two scans' colours. On the Reflectivity tab a point two scans
    share is drawn half in each colour; a result with no scans known (single detector, Analyze, loaded from a
    workbook) is one curve '#0' in colour 0; a loaded `_ref.txt` takes the colour after the result's scans.
  - **Nothing computed changed:** `normRefData`, `RrfData`, `refData` and the exported files are as before.
- **The owner's words (2026-12-09), after prototypes of the Scans tab, Ref Patch and the Reflectivity tab redrawn in
  the atlas's style, each beside the plot as it was:** first "Figures first"; then "I like your prototypes. Just
  increase the line weight 60%. Work on the three you showed me and send prototypes for others. Proceed
  systematically so we can gain maintainability from this refactor".
- **The owner's second answer (2026-12-09):** the line weight is to be a global preference, not a fixed factor; legends
  go back to their old text size; curves that have no markers stay markerless. File > Preferences > Plotting > Line
  weight: 1.6, 2.0 (default), 2.5, 3.0 (`lss_core/plotstyle.py`, `set_weight`).
- **Every plot (batch 2):** the owner then said "Do them all. But increase line width further (make this a global
  preference) and increase the font size of all the legends to match the old. Where markers were not drawn (just
  error), match that style." So every 1D matplotlib plot now draws through `views/plot.py`:
  - **Plots:** Scans tab, Ref Patch, Reflectivity tab (batch 1); Cuts, Plot tab, MCA integrated and Fit check,
    GIOXS, Compare; Dynamics, Error window, GID profiles (the four binned cuts in colour by order), the burn first
    and last cuts, ROI profiles; the burn plots, including the Trends figure of `lss_core/burn.py` (drawing keywords
    only, through `lss_core/plotstyle.py`); the absorber-ratio, g_l2 and g_l3 dialogs (g_l2 and g_l3 share one
    method, `_gl_plot`) and the atlas's Join dialog.
  - **Roles, at the default weight W = 2.0:** data line `LINE_LW = 0.6 W`; error bar `ERROR_LW = 0.8 W`; fit or
    model line `FIT_LW = 1.0 W`; emphasis line (a total or sum drawn thicker than its other lines) `EMPHASIS_LW =
    2.2 W`; reference line (a limit, a separator, a change time) `REF_LW = 0.9 W`; the atlas's curve `CURVE_LW =
    0.5 W`; marker edge `MARKER_MEW = 0.4 W`. The marker size `MARKER_MS = 3.4` does not scale.
  - **Markers:** a curve that had no markers (just a line, or a line with error bars, or steps) still has none
    (`points(..., markers=False)`). Markers that meant something (a shape per method, hollow for a partner fit) keep
    their shape and fill at the toolkit's size. Thin glyphs (x, +, hollow squares) keep their old sizes.
  - **Colours:** curves told apart only by their order take the atlas's eight colours. Colours that mean a quantity,
    a model, a contribution, a time, a peak, a method or a role are kept.
  - **Calibration dialogs and Join dialog:** red points and the blue fit line as before, the points at the
    toolkit's size and the fit `FIT_LW`; in the Join dialog the kept points have their scans' colours, the left-out
    points are red crosses and the joint fit is `FIT_LW` wide. The printouts of g_l2 and g_l3 are unchanged.
  - **Kept on purpose:** the MCA spectra panel (pyqtgraph) and the images keep their own look; some static Error
    window report figures (bar charts, the matrix) are as they were.
  - **Legends:** no font size is set; they have matplotlib's default size, as before, and follow Plot options.
  - **Figures:** the committed burn figures made by `tests/tools/burn_figures.py` differ now; the release's
    figures-on-runner workflow remakes them.
- **How it is known:** tests `tests/test_views_plot.py`, `tests/test_gui_spec_plot_style.py` (the Scans tab),
  `tests/test_gui_ref_patch_style.py`, `tests/test_gui_ref_plot_style.py`, `tests/test_gui_plot_style_*.py` (batch 2); the legacy export fixtures
  (`tests/test_ref_export_golden.py`, `tests/test_legacy_golden.py`) unchanged. The look was chosen on prototype
  figures of NX school scans 6-9, kept locally; the prototypes were figures only.
- **Numbers that changed:** none.
