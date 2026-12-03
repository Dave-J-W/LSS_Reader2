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

## 2. Never refuse: the fallback

- **Answer** (owner, 2026-12-01: "Refusal is not an option for fitting"): where the check of the sum's line
  (#259) fails, or the sum shows no line, and a line energy and a box are given, `fit_line_series` now fits every
  spectrum with the shape fixed: a Gaussian of the detector's width (`detector_fwhm` at `noise_kev`) centred at
  the asked energy (other asked lines inside the box too), over the box, with the same escape handling
  (stripped, or the fitted escape as a free term), Poisson weights and background. The heights are linear
  (`peaks.fit_series(reference=)`, new: the shape given instead of fitted on the sum, whose own fit bounds the
  height at 0 and so cannot carry an absent line), so the areas keep their sign. The result says `fallback`
  (the check's words, or 'no line in the sum (...)'), `refused` stays '' (consumers read it as "no number"),
  `width_at` is the asked energy, and the 95 % limits (#261) are kept beside. Without an energy or a box, or with
  `fallback=False`, there is no number, as before.
- **It is the limit's own fit:** with the box's quadratic background the fallback's area and error are the
  #261 interval's `area` and `error` to 1e-9 σ (`test_the_fallback_is_the_limits_centre`). So its honesty is
  the limit's: measured on the public blanks (`xrf_escape_limits.py --window 0`, strip, the spectra that fall
  back):

  | | 10 keV | 9.2 keV | 6.1 keV (strip) | 6.1 keV ('auto') |
  |---|---|---|---|---|
  | Spectra refused before → after | 2230 → 0 | 2710 → 0 | 7960 → 0 | 5920 → 0 |
  | Fallback pull mean (mean over conditions) | −0.07 | +0.41 | +0.05 | +0.48 |
  | Fallback pull SD (median) | 1.00 | 0.98 | 0.98 | 0.96 |
  | Fallback 68 % coverage (mean) | 0.64 | 0.63 | 0.41 | 0.61 |

  Per line the pull means run from −2.44 (Ti K with the strip: the scatter's escape, #261; +0.02 with 'auto')
  to +0.93 (La L, strip; +0.50 with 'auto'), Cr K +0.84, Cu K and Ni K at 9.2 keV +0.4: what the blank's own
  background under the line does to a fixed-shape fit, which the limits always carried. At 10 keV it reads
  +0.12 (Cu K) and −0.10 (Zn K) overall; Zn K at 10 % of the background −0.26.
- **Synthetic known truth** (`tests/test_fluorescence_credible.py`): a line of 100 counts on a curved background
  (about 7 % of the box), 40 series: 31 fall back, pull mean −0.17, SD 0.98 (the mean a little low because the
  series that fall back are those whose sum looks weakest); no line at all: +0.01, SD 0.94, the areas of both
  signs.
- **Consumers:** `FluorescenceResult.fit_lines` fills the rows with the fallback and still saves
  `_flu_limits.txt`; the Dynamics tab keeps the numbers and notes the fallback (`dynamics.line_not_found`
  returns ''); the recommender (`fit_line_series_recommended`) passes a method that falls back for the next and,
  where every one falls back, keeps the first, without the table's error scale (calibrated on the method, not
  the fallback); the window's Fit lines message says the sum's line was not credible or absent and the spectra
  were fitted at the detector's width. Live remakes run `fit_lines` and get the same numbers.
- **Left as it was:** the window's Export writes `_flu_limits.txt` only for rows without a number
  (`mainwindow.mcaLimitOf`), so after a fallback it no longer writes the limits from the window (scripts still
  do); the list shows the fallback's number, not the interval. That part of `mainwindow.py` was not touched
  (another session works there).
- **Numbers that changed:** `OUTPUT_DECISIONS` row of 2026-12-03 "Fit lines never refuses"; COMPARISONS C99.
