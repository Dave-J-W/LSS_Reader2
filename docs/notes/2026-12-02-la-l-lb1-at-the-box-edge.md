# La L read high on the 6.1 keV blanks: Lβ1 at the box's edge, then the sum's free width (#365)

- **Date, who:** 2026-12-02, main man (#365, found in #261's study).
- **How it is known:**
  - noise-free runs: the thinned blank's expectation plus the line's, with the blank alone subtracted;
  - the study `tests/tools/xrf_escape_limits.py`, rerun on the four 6.1 keV blanks (20 series of 10 per
    condition);
  - the test `test_la_l_reads_right_with_lb1_fitted_apart` (`tests/test_fluorescence_escape.py`).
- **Answer:**
  - **The cause.** The study's box is ±2 line widths around Lα. It ends 0.03 keV (E6.1-d) to 0.12 keV
    (E6.1-a) below Lβ1, at 5.04 keV and 0.58 of Lα, so up to 40 % of Lβ1 falls inside it.
    - One peak with its width free from the sum takes part of Lβ1. It takes more on the blank's steep
      background than on the flat twin that calibrates the truth.
    - The capture factor on the blank over the twin's, noise-free (k ratio), E6.1-d / c / a:
      - as it was: 1.18 / 1.23 / 1.06 (fitted FWHM 0.199 against the line's 0.183 on E6.1-d);
      - width fixed at the detector's: 1.15 / 1.01 / 1.00;
      - Lβ1 fitted as a second peak, box to 5.30 keV: 1.05 / 0.99 / 0.97 (width free; with the study's
        box, to 1 line width past Lβ1, the test measures 1.02 on E6.1-d at 3 × background);
      - both: 0.96 / 0.96 / 0.99.
    - Not the escape: the strip had it too. Lι (0.02 of the family, 0.9 line widths below the box) is too
      weak to matter.
  - **The study's fix** (`xrf_escape_limits.edge_lines`). A family line group lying within 1 line width
    beyond the box, and at least 0.3 of the main group, is fitted as a peak of its own, with the box widened
    to 1 line width past it. On these blanks that is only La L's Lβ1.
    - Ti Kβ (0.13 of Kα) read worse fitted apart (Ti K 'fit' up to 13σ on E6.1-d), so it is left to the
      background.
    - Cr Kβ is never taken: its widened box would reach the elastic.
  - **The study rerun**, La L, all four 6.1 keV blanks:

    | | strip (default) | 'auto' | 'fit' |
    |---|---|---|---|
    | mean / worst \|pull mean\|, before | 3.17 / 8.04 | 2.02 / 11.16 | 1.77 / 9.95 |
    | after | 1.21 / 5.03 | 1.43 / 3.07 | 1.70 / 4.74 |
    | median relative error at line ≥ background, before | +18.1 % | +11.5 % | +9.4 % |
    | after | +2.0 % | +7.2 % | +8.0 % |

    - Only the La L rows changed: Ti K and Cr K keep their options and seeds.
    - E6.1-d with the strip, after: pull mean 1.07 and 0.62 at 3 × background (+2.3 %); 2.13 and 2.40 at
      1 × (+6.9 %, and +23 % at 1000 box counts).
    - E6.1-c and E6.1-a are now within ±2 % at line ≥ background with the strip.
    - 'auto' and 'fit' gained less than the strip, and read slightly worse on E6.1-a (pull mean up to 2.3).
      The escape's free offset trades with the second peak.
- **Still open (#365):**
  - **E6.1-d at 1 × background**, noise-free: still 1.08 with Lβ1 fitted. That is the sum's free width on
    the steep background; noise makes it worse at 1000 counts.
  - The detector's width removes it (1.00–1.02), but the free width from the sum is the series' default by
    the owner's choice (#334): a real line can be wider than the model.
  - So it is the owner's call: keep the free width, or fall back to the detector's width when the sum's width
    is not significantly different from it.
  - The reader itself doesn't know a family's lines: a box that cuts Lβ1 reads the same in the window. The
    study's rule is a guide for choosing a box, not a reader default.
- **Numbers that changed:** none of the reader's. In the study, the La L rows of
  `docs/studies/xrf_escape_limits/` changed, and the figures in `2026-12-02-escape-fit-and-limits.md` are
  as they were before this fix.
