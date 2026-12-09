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
  - **Not changed yet:** prototypes of the other plots went to the owner; those plots are still as they were.
- **The owner's words (2026-12-09), after prototypes of the Scans tab, Ref Patch and the Reflectivity tab redrawn in
  the atlas's style, each beside the plot as it was:** first "Figures first"; then "I like your prototypes. Just
  increase the line weight 60%. Work on the three you showed me and send prototypes for others. Proceed
  systematically so we can gain maintainability from this refactor".
- **The owner's second answer (2026-12-09):** the line weight is to be a global preference, not a fixed factor; legends
  go back to their old text size; curves that have no markers stay markerless. File > Preferences > Plotting > Line
  weight: 1.6, 2.0 (default), 2.5, 3.0 (`lss_core/plotstyle.py`, `set_weight`).
- **How it is known:** tests `tests/test_views_plot.py`, `tests/test_gui_spec_plot_style.py` (the Scans tab),
  `tests/test_gui_ref_patch_style.py`, `tests/test_gui_ref_plot_style.py`; the legacy export fixtures
  (`tests/test_ref_export_golden.py`, `tests/test_legacy_golden.py`) unchanged. The look was chosen on prototype
  figures of NX school scans 6-9, kept locally; the prototypes were figures only.
- **Numbers that changed:** none.
