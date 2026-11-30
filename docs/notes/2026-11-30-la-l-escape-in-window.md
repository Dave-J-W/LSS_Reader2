# La L at a 6.1 keV beam: the scatter line's Si escape sits in the line's window, and only an unstripped fit fails (#269)

- **Date, who:** 2026-11-30, main man (#269, found by fitbench phase 2d).
- **Finding:** the pull SD of about 10 (baseline `line_shapes_line`, condition `E6.1-d|La L|1000|0.3`) belongs
  to the reader's fits that do **not** strip the Si escape peaks (`p1`, `fit_data`).
  - The cause: the 6.1 keV scatter line is large, and its Si escape lands at 6.1 − 1.74 = 4.36 keV. That is
    0.29 keV, about 1.8 detector FWHM, below La Lα (4.65 keV), inside the line's box (4.29–5.01 keV).
  - The free single-line fit of the series' sum then takes the escape, or a blend of the two. Every spectrum
    inherits that shape, so their errors are far too small: err_ratio 0.075 in the baseline.
- **The app's Fit lines does not share it.** It has stripped escapes by default since 2026-11-26 (F110 revised;
  fitbench's `p1p3`).

  | Fit (30 replicates, this session) | Sum's line: centre, FWHM (the detector's 0.183 keV) | Pull mean, SD | Credible check refuses |
  |---|---|---|---|
  | Real line shape, not stripped | 4.583 ± 0.232 keV, 0.119 ± 0.038 | −7.2, 2.7 | 17 of 30 series |
  | Real line shape, stripped (the app) | 4.636 ± 0.005 keV, 0.214 ± 0.023 | −1.2, 1.55 | 0 |
  | Gaussian line, not stripped | 4.729 ± 0.246 keV, 0.115 ± 0.042 | −7.4, 4.5 | 15 |
  | Gaussian line, stripped | 4.648 ± 0.003 keV, 0.209 ± 0.013 | −0.6, 1.3 | 0 |

  - In the baseline's 500 series, `p1p3` (stripped) has a pull SD of 1.23 and `p1p2p3` 1.07, against 10.7 for
    `p1`.
  - The credibility check of #260 (`+credible`) catches about half of the unstripped failures, by their narrow
    or shifted lines. It cannot rescue the rest: a blend can look credible.
- **How it is known:** measured, by rerunning the condition's committed draws (`tests/tools/xrf_blanks.py`
  design, seed index as the tool) with `peaks.fit_series`, with and without `fluorescence.strip_escape`. The
  baseline's rows are in `docs/studies/fitbench/baselines/line_shapes_line/scores.csv`.
- **What follows:**
  - The default needs nothing.
  - A user who turns "strip escapes" off, at a beam whose scatter escape falls near the line, gets this failure.
    The MCA Fit options tooltip could say so, which is the GUI manager's call.
  - Fitbench's `p1` is not the app's fit: the app's is `p1p3`, and `p1p3+credible` since 2026-11-29.
- **Numbers that changed:** none.
