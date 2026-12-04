# Fit lines: the error from the sum's width, in its own column (#420)

- **Date, who:** 2026-12-04, main man (covering gidder, by the owner's word), doing #420.
- **Question to the owner, and the answer:** the width fitted on a series' sum is held for every spectrum, so
  each area's error is conditional on it. Its uncertainty is common to the series: it cancels in ratios and
  trends within the series and adds to a single number. Fold it into each error, or keep it apart? The owner,
  2026-12-04: **"Keep the error terms separate as this is more controlled."**
- **Finding:** weak series read high in a tail tied to σ_w, the sum's width error in units of the detector
  model's FWHM. On the 16 public blanks (3120 series, 2782 read the sum's line): mean relative error +0.1 % at
  σ_w < 0.05, +25 % at 0.10–0.15, +71 % at 0.20–0.30, +160–360 % at ≥ 0.30 (the table is on #420). A gate
  that sends σ_w > K to the fallback is not adoptable: 1.4 × lines then read −46 to −48 % (C102's trade-off).
- **Change:** `fluorescence.fit_line_series` returns `width_err`: per spectrum, half the change of its area when
  the series is refitted with the sum's shape held and the element's line at w + s and w − s (`width_errors`;
  s = σ_w capped at `WIDTH_ERR_CAP` = 0.25 × w). No area moves, and `area_err` is unchanged. `width_err` is None
  where the width was not fitted on the sum (the fallback, the detector's width, a fixed width in the options).
  `FluorescenceResult.save` writes it as `<name>_flu_width.txt` (x, I, dI, dI_width), before any merge. The
  window's column is GUI manager's (#420).
- **The cap:** with the plain ±σ_w step (the lower width clamped at 0.3 w), the series whose width is barely
  determined get errors that are too large. On the blanks' series with σ_w ≥ 0.15, RMS pull about the truth with
  width_err added, by σ_w bin, for the step as is / capped at 0.25 w / capped at 0.15 w / a local derivative:

  | σ_w | series | own error only | ±σ_w | cap 0.25 | cap 0.15 | derivative |
  |---|---|---|---|---|---|---|
  | 0.15–0.20 | 113 | 1.98 | 1.59 | 1.60 | 1.62 | 1.60 |
  | 0.20–0.30 | 97 | 1.60 | 1.05 | 1.05 | 1.11 | 1.06 |
  | 0.30–0.50 | 46 | 1.70 | 0.86 | 0.88 | 1.09 | 0.88 |
  | ≥ 0.50 | 29 | 1.78 | 0.57 (97 % within ±1σ) | 0.78 (88 %) | 1.08 (47 %) | 0.60 |

  0.25 keeps the errors on the safe side where σ_w is large and changes nothing below it. The 0.15–0.20 bin
  stays above 1: there, what is left is mostly each blank's own background under the line (known per line, not
  a width effect).
- **On C102's synthetic set** (Cu Kα, 60 series of 10 per cell, the core's `width_err`): pull SD with each
  area's own error / with width_err added in quadrature:

  | width | 150 | 300 | 600 | 1500 | 6000 counts |
  |---|---|---|---|---|---|
  | 1.0 × | 1.01 / 0.93 | 1.21 / 0.98 | 1.22 / 1.00 | 1.17 / 0.99 | 1.13 / 0.99 |
  | 1.4 × | 1.01 / 0.97 | 1.20 / 1.08 | 1.63 / 1.28 | 1.55 / 0.99 | 1.46 / 0.99 |

  68 % coverage 0.46–0.67 → 0.57–0.73. The errors grow by the median factor 1.13–1.51 where the line is strong
  (1.0 at 150 counts, where most series fall back). The blanks pooled: pull SD 1.96 → 1.74, the pull mean at line
  ratio 0.1 +0.46 → +0.15.
- **Not in it:** the centre's uncertainty (also common, smaller in the study); the other lines' widths in a
  group (only the element's line is moved); the Fit options' error scale (not applied to width_err).
- **Found on the way:** #446, a clear line's sum fit ending on a sub-channel spike in 1 % of series (both
  starts), which then falls back and reads about 46 % low. Not changed here.
- **How it is known:**
  - tests `tests/test_fluorescence_width_err.py`: the definition by hand, the cap, None where the width is not
    fitted, the export, and the 1.4 × known-truth check (pull SD 1.55 → 0.85–1.15);
  - runs on this PC, 2026-12-04: the blanks (the 16 public blanks of `xrf_blanks`, ten clean and six at the new
    energies, line ratios 0.1–3, strip, 10 series of 10 with the shootout's seeds `[SEED, 13, condition_index,
    rep]`) and the synthetic set (seeds `[420, counts, 10 × width, rep]`). The scripts were scratch; the
    synthetic check is the last test above at a smaller size.
- **Numbers that changed:** none in `_flu.txt` or the rows; a new file `_flu_width.txt` and a new key
  `width_err`. OUTPUT_DECISIONS row of 2026-12-04, COMPARISONS C109.
