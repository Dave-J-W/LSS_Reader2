# Fit lines: the series fit's window covers the box, and a fallback in place of a refusal (#407)

- **Date, who:** 2026-12-03, gidder's report on #407 (found on a private real 10 keV Cu K run; no numbers from it
  here), implemented by a local-data session for main man.

## 1. The window covers the box

- **Answer:** with the width from the series' sum (the series default), `peaks.fit_all` set the fit's window to
  3 × `find_peaks`' first width estimate, the half-height width of a 5-point-smoothed excess above a running
  median. On the sum that estimate is well below the real FWHM, so the sum was fitted over about ±1.1 FWHM
  (±0.8 FWHM on the synthetic test) instead of the box Fit lines asks for (±2 line widths). The width came out
  wide, the areas high, the errors 2–3 × the box fit's, and weak lines were refused (the width at its limit or
  not credible). Now `fit_line_series` sets the window from the box (`options.x_range`) when
  `options.window` is 0: wide enough to reach both edges from the asked line, or the box's width when no line
  is given. `peaks.fit_all`, used by many other fits, is unchanged.
- **The single spectrum** (the detector's width, window 3 × FWHM) does not change inside a box of ±3 widths,
  Fit lines' ±2 included (`test_a_single_spectrum_keeps_its_window`). A box wider than 3 widths is now fitted
  whole: the fixed-width XFNTR test read 0.68 → 0.737 of the truth.
- **How it is known:** run `python tests/tools/xrf_escape_limits.py --window 0` (Fit lines' own window; the
  option is new) on the parent commit and on this one, the ten clean public blanks, 240 conditions × 20
  series of 10; tests in `tests/test_fluorescence_credible.py` (the window is the box to the last digit; a
  strong line on a curved background over 16 series).

  | Escape stripped (default) | 10 keV before → after | 9.2 keV | 6.1 keV |
  |---|---|---|---|
  | Pull SD, median over conditions | 2.09 → 1.07 | 1.61 → 1.06 | 1.57 → 1.08 |
  | 68 % coverage, median | 0.30 → 0.57 | 0.38 → 0.52 | 0.38 → 0.32 |
  | Median relative error, ratios ≥ 1 (max of abs) | +0.9 % (71 %) → −0.2 % (4.4 %) | +2.3 % (19 %) → +0.9 % (11 %) | +0.3 % (19 %) → +1.4 % (23 %) |
  | Refused spectra | 5130 → 2230 of 8000 | 6590 → 2710 of 16000 | 7220 → 7960 of 24000 |

  The after-values are those the #261 and #365 studies already measured: they passed a covering window
  (`window=50`). Synthetic Cu Kα of 3000 counts on a curved background, 40 series: pull SD 1.71 → 1.24, 68 %
  coverage 0.43 → 0.59; at 300 counts refused 37 → 4 of 40.
- **Not better everywhere:** at 6.1 keV the 68 % coverage falls (0.38 → 0.32). The errors halve, so the strip's
  known escape bias under Ti K (#261: use 'auto') and the line-shape biases show more in the pulls. La L with
  'auto' reads +7.2 % at strong lines (was +5.4 %), and 6.1 keV with the strip refuses more (7220 → 7960).
  Nothing was tuned for this.
- **Numbers that changed** (rule 1): `OUTPUT_DECISIONS` row of 2026-12-03 "the series fit's window covers the box";
  `test_fit_speed` (1844.94 → 1849.17, truth 1851.20), `test_mca_xeray` (0.68 → 0.737), the interleaved run's
  (8.4, 8.9) keV box (`test_dynamics_interleaved`: "no line" (#217) → the line, r 0.988, scale +6.6 % against
  the ±0.8 keV box; the #217 guard itself is still tested). COMPARISONS C98.
