# The last `claude/local-data-*` pull requests: what the review found beyond privacy

- **Date, who:** 2026-12-02, main man (on the owner's PC), merging #358, #359, #360, #362, #363, #367, #371
  and #324 (#293 went in with #324). Each had a privacy review and a science review by a separate reviewer
  reading public material only; privacy was clean on all eight.
- **The owner's answers, asked directly (menus, 2026-12-02):** #371's six blanks are released ("Yes,
  released"), and so are the injection targets in its `blanks.csv` ("Fine, publish"); #363's energy-scan
  ranges may be published ("Fine, publish"); the calibrated foils stay extended down to 2 keV ("Down to 2 keV
  as approved"), with the caveat below recorded.

## Fixed on `main` right after the merges

- **#363 `lss_core.exafs`:** a point with no monitor stopped the whole export (ZeroDivisionError); it is now
  left out and said in the notes. A point with no counts in the window had mu_err 0; its counting error is
  now one count's. A block without `#Energy` raised TypeError; now a ValueError names the scan and point.
  `save` of several unmerged scans wrote one file whose energy restarts; it now asks for `merge()`. Test
  `tests/test_exafs.py::test_edge_cases_found_by_the_review`.
- **#360 F53:** the new `Detectors` key broke the slow test
  `test_lss_core.py::test_spec_reader_identical_to_eval_version` (a 9-character key starting with `Detector`
  met the full-motor-name rule); the test now takes it out as it does the other new keys. A
  `getandsave_mca` scan now lists 'Vortex' in `Detectors` too.
- **Wording:** `2026-12-01-qc-vs-sld-calculators.md` had the 20 keV β gap the wrong way round (the reader's
  is 54 % higher; periodictable's 35 % lower). `2026-12-01-qoff-absolute-route-private-sh-scans.md` mixed
  the per-file (1–12 %) and per-day (4–24 %) distance deficits, and ± 0.01–0.04 mrad is ± 0.8–4 × 10⁻⁴ Å⁻¹
  in Qz, not 1–3. Both corrected in place, marked "corrected in review".

## Caveats, not fixed (read before building on these)

- **#363, the foils below 7.11 keV.** The evidence for extending the calibrated foils (7.1–7.8 keV scans)
  can't tell extra Al from about 1 % Fe in the foils: above the Fe K edge both absorb roughly as E⁻³. Below
  7.112 keV they split; at 6.21 keV, setting 12, the factor would be about ×3 too high if the excess is Fe.
  The owner kept the extension. A check that would settle it with the data on the PC: about 1 % Fe puts a
  step of about e^(0.055·n) in the scatter at 7.112 keV (about 1.5× at n = 8). Second confound: Fe Kβ
  (7.06 keV) falls in the scatter window for E from 7.11 to 7.51 keV.
- **#363, smaller:** `merge` makes one row of a fixed-energy scan's points without a warning; the default
  settings (monitor gain on, budget errors), the 7-element `channels` sum and `absfac=` have no test; the
  scatter slope quoted in the module docstring (1.16 ± 0.04) differs from the 2026-12-02 note's 1.08 ± 0.01
  (nominal) and 1.00 ± 0.02 (calibrated).
- **#371:** the blanks don't test #364's escape gate yet: `tests/tools/xrf_blanks.py` knows only the 10,
  9.2 and 6.1 keV targets. At 18–20 keV the escape is not measured (the fit sits at its 20 × Reed bound and
  the template reads 6–16 σ below zero, against a misfit of χ²/dof 6.5–89), so these blanks can only check
  that the gate stays off there. E7.24-a is not like E7.24-b (doubtful real time, a broader elastic, another
  fitted angle): don't pool them.
- **#367:** the between-day change of δ may partly be the d–δ correlation (per-day d swings 417–529 mm); a
  joint fit with d per file and δ per day would show it. The 3×MAD clip removes 10–20 % of scans.
- **#362:** the |ΔR|/σ column and the headline "under 1.8 σ" are not printed by the committed
  `reductus_compare.py`, so they can't be regenerated as they stand. The headline holds with the reader's
  fitted factors; with nominal foils joins 7–8 and 8–9 are 1.5–2.2 % off. "R agrees to 2·10⁻¹⁶" holds by
  construction (the input is N = R·M): a plumbing check, not an independent agreement.
- **#359:** "at matched slits the slit transmission and the spectrum cancel point by point" overstates it:
  Mantid's Stitch1D still puts angles on one scale join by join unless each has its own transmission run.
- **#324:** "best pairing" (Bayes/Bayes) is a preference: its RMSE is 3 % below p1p3/p1p3's, inside the
  200-replicate noise. p1p2p3's xfntr_hard bias (−0.74 ± 0.19 against a Γ SD of 2.8) is not of PyMca's
  size (+30 to +51). DATA_NEEDS row 27 should say which copy of `xrf_blank_need.py` to run (xrf-fitbench is
  the master). No reader default changed (#357 stays on hold).

- **How it is known:** the reviewers' reruns of each PR's own tools and tests on public data, the owner's
  menu answers above, and, for the fixes, the tests named.
- **Numbers that changed:** none in the reader's reductions. EXAFS: mu_err at points with no line counts
  (was 0, now one count's); points with no monitor are left out (before: the export failed).
