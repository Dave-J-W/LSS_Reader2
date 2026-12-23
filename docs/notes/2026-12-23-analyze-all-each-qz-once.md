# Analyze All gave the first Qz no point and the selected Qz two

- **Date, who:** 2026-12-23, gui man (found while writing #839's tooltips; main man ruled it a bug that gives wrong
  output, to be fixed without a menu).
- **Answer:** the Reflectivity tab's Analyze All analysed the selected Qz, then the list from its second row on.
  Pressed with a Qz other than the first selected, its curve lacked the first (lowest-Qz) point and held the selected
  one twice: in the Reflectivity Data list, the exported `_ref.txt`/`_rrf.txt` and the workbook's saved curve. Since
  #880 it selects the list's first row first, so each Qz is analysed and accepted once, in order. The loop came with
  the original reader (in this repository since 2021).
- **What to redo:** such curves only. Ref Patch, Analyze and Accept one Qz at a time, and Analyze All pressed with
  the first Qz selected were never affected (the note on #839).
- **Pinned by:** `tests/test_gui_ref_analyze_all.py`; the row of 2026-12-23 in `docs/OUTPUT_DECISIONS.md`.
