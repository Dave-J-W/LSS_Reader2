# PILATUS3: camserver corrects the rate first, then multiplies by a flat field rounded to 1/1024

- **Date, who:** 2026-12-03, Detectors session (#393; measured 2026-12-02 on the owner's PC)
- **Answer:** stored = round(q · c), with c = round(T · inc_LUT(raw / T)) clamped at Count_cutoff − 1 and
  q = round(FF · 1024) / 1024; camserver's masked pixel is −2. The rate correction comes first, then the flat
  field, and the flat field is on a 1/1024 grid.
- **How it is known:**
  - Measured: all 8,560 clamped pixels read round(q · (Count_cutoff − 1)).
  - An integer-gap test on 14,920 readings gives 15 misses for this order and 160–176 for the others.
  - Source: the owner's Detectors workspace, `FINDINGS_camserver_pipeline_2026-12-02.md`.
  - Test `tests/test_pilatus3.py` checks the reader against this arithmetic on synthetic frames.
- **Numbers that changed:** none by this note. Its consequences are #390 (`2026-12-03-pilatus3-flat-field-exact.md`)
  and #388 (`2026-12-03-pilatus3-pixel-errors.md`).
