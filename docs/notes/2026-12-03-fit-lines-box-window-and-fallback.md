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
  is given and one line is fitted (`n_peaks` 1). With no line given and another number of lines the window is
  left to `peaks.fit_all` (review of #407: a window as wide as the box made every line found one group).
  `peaks.fit_all`, used by many other fits, is unchanged.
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
  coverage 0.43 → 0.59; a weak line of 300 counts refused 37 → 4 of 40 (that line, not the 3000-count one).
- **Not better everywhere:** at 6.1 keV the 68 % coverage falls (0.38 → 0.32). The errors halve, so the strip's
  known escape bias under Ti K (#261: use 'auto') and the line-shape biases show more in the pulls. La L with
  'auto' reads +7.2 % at strong lines (was +5.4 %), and 6.1 keV with the strip refuses more (7220 → 7960).
  Nothing was tuned for this.
- **Numbers that changed** (rule 1): `OUTPUT_DECISIONS` row of 2026-12-03 "the series fit's window covers the box";
  `test_fit_speed` (1844.94 → 1849.17, truth 1851.20), `test_mca_xeray` (0.68 → 0.737), the interleaved run's
  (8.4, 8.9) keV box (`test_dynamics_interleaved`: "no line" (#217) → the line, r 0.988, scale +6.6 % against
  the ±0.8 keV box; the #217 guard itself is still tested). COMPARISONS C99.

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
  `fallback=False`, there is no number, as before. The review round (section 3) added: the sum's fit is read, a
  line asked for outside the box gives no number, and the fallback says that its error is conditional on the
  detector's width.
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

  These pulls are scored against the truth times the fallback's own factor, measured with the same fixed-shape
  fit on the clean (noise-free) twin (`xrf_escape_limits.factors`), and the blanks' synthetic lines have the
  detector model's width exactly. So they test the fallback's error given the width, not the width: its error
  is conditional on the detector's width (the width's own uncertainty is not in it), and a real line wider or
  narrower than the model moves the area by about the ratio of the widths without moving the error.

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
  returns ''); the recommender (`fit_line_series_recommended`) passes a method that falls back for the next
  (where every one falls back: section 3); the window's Fit lines message says the sum's line was not credible
  or absent and the spectra were fitted at the detector's width. Live remakes run `fit_lines` and get the same
  numbers.
- **Left as it was** (until the review round, section 3): the window's Export wrote `_flu_limits.txt` only for
  rows without a number, and nothing flagged the fallback's rows or files.
- **Numbers that changed:** `OUTPUT_DECISIONS` row of 2026-12-03 "Fit lines never refuses"; COMPARISONS C100.

## 3. The review round (#407)

- **A strong line off the asked energy.** Before, the fallback ran at the asked energy whatever the sum held:
  Cu Kα of 30000 counts at 8.15 keV asked at 8.05 (an offset of 0.55 FWHM, which the check refuses) read
  14342 ± 256 (pull −61), and its fixed-shape fit of the sum had χ²/dof 3128 that nothing read. Now
  `_fallback_fits` reads it: where the sum's χ²/dof is above `FALLBACK_MISFIT_CHI2` (10, `peaks.MISFIT_CHI2`),
  it runs at the line the sum's own fit found (the one the check refused), at the detector's width there, if
  that fit describes the sum and better; else at the asked energy with each spectrum's error times √(its
  χ²/dof) where above 1 (fit-statistics-pitfalls 4). `fallback` says which, and `fallback_kind` is 'asked',
  'centre' or 'scaled'. The review's case now reads 29836 ± 256 (truth 30000;
  `test_a_strong_line_off_the_asked_energy_is_read_at_the_sums_line`: 6 series, every pull within ±4).
  - **Why not a p-value:** on the public blanks the sum's fixed-shape fit at the asked energy, with no line or a
    weak one, has χ²/dof above 2 in 55 % of the 523 series that fall back (8 series per condition, ratios ≤ 0.3)
    and up to 21 (E6.1-d's Cr K box): real backgrounds the box's quadratic does not follow. A gate at p < 1e-3
    acted on 394 of them; in the full blank run it moved 180 spectra (18 series) at 9.2 keV, ratio 0, onto a
    bump of the background and scaled the errors of 1280 of the 1560 that fall back at 10 keV, ratio 0. At
    χ²/dof 10 it acts only at 6.1 keV.
  - **What it changes on the public blanks** (`xrf_escape_limits.py --window 0`, strip and 'auto'): 10 and
    9.2 keV, nothing (the fallback's pull mean −0.07 / +0.41, SD 1.00 / 0.98, 68 % coverage 0.644 / 0.633, as
    in C100). 6.1 keV: 800 of 7960 fallback spectra with the strip (10 'centre', 790 'scaled'), 600 of 5920 with
    'auto'; the pull mean (mean over conditions) +0.05 → +0.03 (strip), +0.48 → +0.44 ('auto'), 68 % coverage
    0.41 → 0.43, 0.61 → 0.63. Per condition: E6.1-d Cr K (every ratio ≤ 0.3) pull mean +1.56 → +0.93, SD
    0.97 → 0.59, coverage 0.27 → 0.54 (the errors now carry the background's misfit, so they over-cover the
    scatter); E6.1-b Ti K with the strip, ratio 0 (the escape, #261) −2.61 → −1.47, coverage 0.06 → 0.13.
  - **What it does not catch:** an offset line too weak to push the sum's χ²/dof past 10. On the synthetic
    curved background (200 counts per channel) with Cu Kα 0.1 keV off, 1000 counts per spectrum gives χ²/dof
    7.5–9.7 and the fallback at the asked energy reads low (pull mean −5.9 over 6 series); 3000 counts (χ²/dof
    57) and more are read at the sum's line (pull means +0.05, −1.02, −0.17, +0.11 at 3000, 6000, 10000, 30000
    counts; at 6000 one series of 6 was 'scaled'). The check's own words in `fallback` still say where the
    sum's line is.
  - **A line far wider than the detector's:** 300000 counts at 3 × the width: no line credible, the fixed shape
    misfits at the asked energy and at the sum's line, so the errors are scaled
    (`test_a_line_far_wider_than_the_detector_gets_its_errors_scaled`). A box of ±2 detector widths holds
    little of such a line: the number stays low, flagged.
- **The line asked for outside the box** (beyond one detector width from either edge): no fallback number, no
  limits (both read 0 ± 0 before), `refused` = "the line asked for (... keV) is outside the box ...". A zero or
  non-finite fallback error, and a box too small for the fallback's fit, give no number either, with the reason
  in `refused`; and wherever there is no number `refused` now says why ('no line in the sum (...)' where it was
  '').
- **The fallback says what it is:** its error is conditional on the detector's width (the width's own
  uncertainty is not in it; the published pulls are scored against the fallback's own noise-free factor, which
  removes the width's bias, section 2); 'noise not set: the width is assumed' where the detector noise was not
  set (`noise_set`, from the window's `mcaNoiseSet`, else a noise other than 0.12 keV); and where it sets aside
  the Fit options' shape, width or window (a Gaussian over the whole box).
- **The window and the files:** the fallback's rows are in the limits' colour, with a tooltip saying why and
  how and their 95 % interval (rule 9); Export writes `_flu_limits.txt` beside them; `self.command`, and so
  `_flu.txt`'s header and the workbook's label and settings, end in ', fallback: <why>'. The scripting path
  writes the same header (`FluorescenceResult.header`; `command` itself is unchanged). The Dynamics tab's
  notes, which its export writes as comments, already name the fallback. After a Merge the rows are new and no
  longer flagged one by one; the header still says it. The message no longer says the interval is "kept
  beside" the list (it is in the tooltip and in `_flu_limits.txt`).
- **The recommender** (`fit_line_series_recommended`): where every table method falls back, the reader's fit as
  set runs (the user's escape and width setting), with its own fallback where it falls back too, its errors as
  fitted; before, the first table method's fallback stood, described as "the width from the sum".
- **The window covers the box** only when a line is asked for or one line is fitted (section 1).
- **Tests:** `tests/test_fluorescence_credible.py` (the offset line, the wide line, outside the box, a zero
  error, a box too small, the words; `test_the_fallback_needs_an_energy_and_a_box` now asserts no number and a
  reason for no energy, no box and `fallback=False`; the progress test checks that a 'Fallback fits' stage is
  stepped once per spectrum; the slow box test lost its arm for the old window, which no longer runs),
  `tests/test_fluorescence_recommended.py`, `tests/test_fluorescence_escape.py` (the header),
  `tests/test_gui_workbook.py::test_fit_lines_flags_the_fallback`.

## 4. The detector's width as a prior on the sum's: tried, not adopted

- **The question** (the coordinator, from a real 10 keV series; no numbers from it here): with the box window a
  weak sum's width is poorly known (the line at 3–5 σ in the sum, its width ±14–20 %), and noisy-high widths
  (1.2–1.5 × the detector's) pass the check (0.5–2.5 ×) and read the areas 1.3–1.8 × high. Would the detector
  model's width as a prior help?
- **What was tried** (not committed): after the sum's fit, its FWHM f_s ± σ_s combined with the model's f_d ±
  σ_d (σ_d a fraction of f_d) by inverse-variance weights, then the series fitted again with that width held
  (the centre free on the sum), the check of the sum's line run first as before; σ_d 0.10, 0.15 or 0.30 × f_d
  (0.15 with the noise set and 0.30 without was the proposal). A strong sum (σ_s ≪ σ_d) keeps its own width.
- **The public blanks** (`xrf_escape_limits.py --window 0`, the strip, 20 series of 10 per condition, the
  series that read the sum's line; their synthetic lines have the model's width exactly, so the prior can only
  help here). Median relative error / pull mean / 68 % coverage, prior off → σ_d 0.15 → 0.30:

  | Beam, line ratio | spectra | median rel. error | pull mean | 68 % coverage |
  |---|---|---|---|---|
  | 10 keV, 0.1 | 930 | +18.8 % → −1.7 % → +11.6 % | +0.21 → +0.04 → +0.14 | 0.375 → 0.525 → 0.453 |
  | 10 keV, 0.3 | 1600 | −0.7 % → −1.7 % → −0.9 % | +0.02 → −0.05 → 0.00 | 0.537 → 0.565 → 0.550 |
  | 10 keV, 1 and 3 | 3200 | +0.3 / −0.4 % unchanged | unchanged | 0.587 / 0.597–0.600 |
  | 9.2 keV, 0.1 | 2650 | +66.8 % → +49.4 % → +59.2 % | +1.56 → +1.28 → +1.42 | 0.385 → 0.435 → 0.402 |
  | 9.2 keV, 0.3 | 3200 | +16.2 % → +14.6 % → +15.7 % | +1.26 → +1.18 → +1.23 | 0.485 → 0.497 → 0.493 |
  | 9.2 keV, 1 and 3 | 6400 | unchanged (+2.6 %, +0.2 %) | unchanged | 0.537–0.552 |
  | 6.1 keV, 0.1 | 2070 | +16.1 % unchanged | −0.50 → −0.24 → −0.38 | 0.249 → 0.329 → 0.258 |
  | 6.1 keV, 0.3 | 4230 | +10.5 % unchanged | −0.37 → −0.32 → −0.36 | 0.146 → 0.167 → 0.151 |
  | 6.1 keV, 1 and 3 | 9600 | unchanged | unchanged | unchanged |

  The pull SD (median) moved by at most 0.04 anywhere (1.03–1.20). The fallback's spectra are not touched.
- **Synthetic weak series** (the curved background of `tests/test_fluorescence_credible.py`, 200 counts per
  channel, Cu Kα at 8.05 keV, 60 series of 10, the noise set; the line 1.0 × and 1.4 × the model's width; the
  series that fall back left out). Median relative error (pull SD, 68 % coverage), prior off → σ_d 0.15 → 0.30:

  | Counts per spectrum | 1.0 × the model | 1.4 × the model |
  |---|---|---|
  | 150 | +7.8 % (1.15, 0.58) → +2.6 % (1.00, 0.67) → −0.7 % (1.02, 0.67) | −24 % → −16 % → −24 % (52 of 60 fall back) |
  | 300 | −2.7 % (1.23, 0.58) → −4.2 % (1.23, 0.64) → −3.0 % (1.13, 0.63) | −15 % (1.30, 0.59) → −33 % (1.01, 0.60) → −29 % (1.08, 0.61) |
  | 600 | −0.7 % (1.18, 0.61) → −0.9 % (1.06, 0.65) → −1.2 % (1.13, 0.63) | −0.4 % (1.57, 0.46) → −41 % (1.06, 0.31) → −33 % (1.21, 0.45) |
  | 1500 | +0.1 % (1.14, 0.63) → +0.2 % (1.11, 0.65) → +0.2 % (1.13, 0.63) | −0.5 % (1.43, 0.52) → −26 % (1.07, 0.25) → −11 % (1.24, 0.53) |
  | 6000 | −0.1 % (1.06, 0.65), unchanged | +0.3 % (1.30, 0.57) → −3.6 % (1.25, 0.53) → −0.8 % (1.29, 0.58) |

  (σ_d 0.10: like 0.15 at 1.0 ×, worse at 1.4 ×: −43 % at 600 counts, −34 % at 1500.)
- **Answer: not adopted.** Where the real width is the model's, the prior helps the weakest lines (10 keV at
  ratio 0.1: +18.8 % → −1.7 %; synthetic 150 counts +7.8 % → +2.6 %) and leaves the strong ones alone. But the
  real line widths on the public data run 0.76–1.65 × the model (C69), and at 1.4 × the prior pulls the width
  to the model's and reads lines of medium strength 25–41 % low (600–1500 counts per spectrum, σ_d 0.15), with
  pulls that look honest (SD about 1.06, coverage 0.25–0.31): the sum's width is not yet "≪ σ_d" there. A wider
  σ_d (0.30) halves that harm and keeps half the gain: still −33 % at 600 counts. It fails the rule set for it
  (help the weak lines without hurting the strong), so the code is left out. What would help instead: a width
  measured on the user's own strong line or the detector's own calibration (the noise set from data), so that
  the prior is centred on the real width; or fitting the width with its uncertainty carried into the areas.
- **How it is known:** runs, 2026-12-03, of `xrf_escape_limits.py --window 0 --modes strip,auto` with the
  prior's σ_d as an option (not committed) and of a scratch script of the synthetic series above; the numbers
  are those runs' summaries.
