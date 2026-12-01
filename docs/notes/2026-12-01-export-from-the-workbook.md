# Export as a step on the workbook: every export path today, and what the workbook now holds for them

- **Date, who:** 2026-12-01, GUI manager, for #286. The owner, 2026-11-30: "do all exporting as a processing
  step on the main config/save file". Asked of the owner the same day: Export uses "what's on the screen (save it
  to the workbook first) or the latest result".
- **Answer:** `lss_core.export` writes a file from a saved Saved row and the export options. It records each
  export as a Saved row of kind `export`. The reflectivity Export of the window now goes through it: save
  first, then export that row.
- **Every export path in the window (step 1 of #286), and where it stands:**

  | Export | Files | From the workbook? | What the saved row lacks |
  |---|---|---|---|
  | Reflectivity (`saveRefData`) | `_ref.txt`, `_rrf.txt`, `.ort` | **yes, since this change** | nothing: Qc, Qoff and the `.ort` header are now saved with R |
  | Reflectivity "+ covariance" | `_ref.cov.json`, `_rrf.cov.json` | the window replays the patch in memory, as before; `lss_core.export` replays the recipe on the SPEC file | the patch's input (frames), so the SPEC file is needed |
  | Fluorescence (`saveMcaData`) | `_flu.txt`, `_flu_xeray.txt`, `_flu_pymca.txt` | as `txt` only (the saved columns) | the `#command` header line, XeRay's and PyMca's columns |
  | Line cuts (`saveCutData`, `cuts.save`) | one file per cut | as `txt` | the file naming per frame |
  | GID (`saveGIDData`, `gid.save`) | the map and its cuts | a GID cut as `txt`; a map not yet | the map's text layout (the map itself is on the Maps sheet) |
  | Burn test (`exportBurn`) | `_burn.txt`, `_burn_trends.txt` | the per-frame values as `txt` | the trends table's text layout (the Trends sheet holds it) |
  | GISAXS, Dynamics, cut fits, the Plot tab's peak fits and gradient, `temp_ref.txt` | their own | no | (window only) |

  The other kinds' window Export buttons still write their own formats; bringing each onto the workbook path is
  further work on #286 and #287.
- **Precision:** openpyxl keeps about 16 significant digits. A value read back from a saved workbook can differ
  from the reduction's by one unit in the last place: 3.6e-16 relative was measured on the synthetic patch. The
  `%.4e` text files are the same bytes unless a value sits within that of a rounding tie. The covariance
  replay is therefore compared at 1e-14 relative (`export.WORKBOOK_RTOL`), not exactly.
- **How it is known:** tests:
  - `tests/test_ref_export_golden.py`: the 13 legacy fixtures, through the window's Export, now via the
    workbook;
  - `tests/test_export.py`: the script's bytes from a reopened workbook, the record, results saved before this
    change, other kinds, the covariance replay, and the window's path.

  The ulp difference was measured by a run in the session.
- **Numbers that changed:** none. The `.ort` header's `call` line now shows the saved recipe
  (`ref.save('result')`), no longer the export's own name.
