# BornAgain for GISAXS and GIOXS: borrow the formulas, use it outside the reader, don't bundle it

- **Date, who:** 2026-12-01, questor. Asked of the owner for #279 (F104), after the GUI manager's evaluation
  (`docs/notes/2026-12-01-bornagain-evaluation.md`).
- **Answer:** the owner agreed with the recommendation: **borrow the formulas into the reader** (the
  refraction-corrected qz, and qy/qz cuts with masks), **use BornAgain outside the reader** for simulating and
  fitting models from the exported cuts and maps, and **do not bundle it** in the packaged builds.
- **Why (the evaluation's measurements, not rerun here):** BornAgain 25.0.0 is GPL-3.0 while the reader is MIT; VTK is
  a hard requirement (wheels of 80 to 140 MB, 564 MB installed); PyPI has no macOS wheel in any release since 22.0.1,
  and the reader builds for macOS. On a synthetic 100K frame the reader's q mapping (`lss_core.cuts`) agrees with
  BornAgain within a pixel (Yoneda Qz 0.02392 against 0.02412 Å⁻¹; form-factor zero at Qxy 0.07670 against 0.07663 Å⁻¹).
  The reader lacks only the refraction-corrected qz.
- **How it is known:** the owner's answer; the numbers are the GUI manager's evaluation's.
- **Numbers that changed:** none now. A refraction-corrected qz in the reader would be a new output (an
  OUTPUT_DECISIONS row when built).
