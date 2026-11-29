# The reader's MCA line fit refuses a line that cannot be the element's (#259)

- **Date, who:** 2026-11-29, main man (found by fitbench phase 2b, #257; issue #259)
- **Finding:** near the detection limit, with the line at about 10 % of the background counts in its box, the
  fit of the series' sum can lock onto noise. It then finds a "line" 0.17–0.30 × as wide as the detector makes
  (or 7 × as wide), or one away from the energy asked for. Every spectrum inherits that shape, and the few
  series that survive read the area low with error bars far too small. On the public real blank E10-k with a
  synthetic Zn K line at ratio 0.1, these series had pull medians of −3.4 to −5.8.
- **Change:** `fluorescence.credible_line`, applied by `fit_line_series(credible=True)`, the default, so it
  covers the window's Fit lines, `FluorescenceResult.fit_lines` and live remakes. The reader's fit gives **no
  number** (NaN, the reason in the Messages pane) when the sum's line falls outside either limit:
  - its width must be 0.5–2.5 × the detector model's FWHM at the line (`detector_fwhm` at the "Detector
    noise" setting, 0.12 keV by default; real lines run to about 1.65 ×, C69);
  - its centre must be within 0.5 × that FWHM of the line asked for.

  The test uses the model and the asked energy, never a truth. XeRay is reported either way.
- **How it is known** (all runs of 40 replicates on the public real blanks with synthetic Zn K lines, seeds
  as `tests/tools/xrf_blanks.py`):
  - **E10-k, ratio 0.1:**
    - before: 13 series kept, median relative error −0.71, median pull −3.06, pull SD 3.24;
    - after: 9 refused, 4 kept, −0.12, −0.31, SD 1.12.
  - **E10-f, ratio 0.1:**
    - before: 16 kept, −0.39, −1.10, SD 1.59;
    - after: 12 refused, 4 kept, pull median +0.70, SD 1.10.
  - **Ratios 0.3, 1 and 3 on both blanks:** nothing refused in 240 series.
  - **The synthetic shootout (`xrf_shootout`, its committed seed):** 7 of 258 series were refused. Each one was a wrong line:
    - found 0.354 keV below the line asked for, or
    - 0.016–0.085 keV wide,

    with pull medians from −1.3 to −39.

  Tests: `tests/test_fluorescence_credible.py`.
  To rerun a condition, use the replicate loop of `_series` in that test over `range(40)` with condition names
  `'E10-k|Zn K|1000|<ratio>'` (or E10-f). Count the series where `fit_line_series(data, o,
  strip_escapes=False)['refused']` is set, then take the pulls (area − truth)/σ of the rest, with
  `credible=False` for the old behaviour.
- **The cost:** on the blanks with **no** line (ratio 0), the old fits read consistent with zero (area/σ median
  0.7–0.8, SD 1.0, no |z| > 5 in 400 spectra). The check now refuses 14 of 16 and 22 of 24 such series, so
  those give no number where the old fit gave a value consistent with zero. The message says "below the
  detection limit, or the line is absent". An upper limit in its place is not built.
- **Not changed:** the shootout's and fitbench's `p1` (`xrf_shootout.reader`) calls `peaks.fit_series`
  directly, so the committed studies keep the unchecked fit. To see the check there, apply
  `fluo.credible_line(ref, j, cond.line, cond.detector.noise)` after the sum's fit.
- **Numbers that changed** (rule 1): the `OUTPUT_DECISIONS` row of 2026-11-29 "Fit lines: no number when the
  sum's line is not credible"; COMPARISONS C85.
