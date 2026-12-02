# Fit lines: the Si escape fitted where it matters, and a 95 % limit where no line is credible (#261)

- **Date, who:** 2026-12-02, main man (#261, the owner's "robust MCA fitting candidate for 2.1").
- **Answer:**
  - **Why the 6.1 keV limits failed** (the first design's coverage was 0.69, see #261):
    - On the public 6.1 keV blanks, the Si escape of the elastic and Compton peaks is a bump as high as the
      continuum. It sits one line width below Ti Kα (4.51 keV) and two below La Lα.
    - It stands 8–36 eV lower than E − 1.740 keV and is 1.26–1.36 × Reed's fraction (fitted on each full
      blank).
    - Fit lines' strip (`strip_escape`: Reed's fraction at E + 1.740 keV) leaves a residual of ±2–7σ on the
      full blank, just where the line sits. Fitting its size alone doesn't remove it; fitting its offset as
      well flattens the residual (χ²/dof 2.2–5.8 → 0.73–1.24, the four blanks).
  - **New, in `lss_core.fluorescence`:**
    - `fit_escape`: on the series' sum, the line, the escape template (`escape_template`) and a cubic,
      fitted by Poisson likelihood over the box widened to hold the bump, for offsets −20 to +60 eV.
    - `fit_line_series(strip_escapes='auto')` (an option; the default stays `True`, the strip): it uses
      that fit only where the gate passes, giving each spectrum its escape as a free term
      (`peaks.fit_series(templates=)`). The gate:
      - Reed's escape at its peak in the box is ≥ 0.7 × the box's median count, the fitted line taken off.
        Measured: 0.80–1.46 under Ti K and La L at 6.1 keV, at most 0.62 at 9.2 and 10 keV;
      - and that peak is ≥ 0.75 FWHM from the line (Ni Kα sits 0.3 FWHM from the 9.2 keV escape).
      - The two thresholds were set on these ten blanks, the only public ones: elsewhere they are an
        assumption.
    - `'fit'` fits it always.
    - `line_limits` gives each spectrum's line area at the detector's width and the asked energy, with its
      95 % unified interval ([Feldman & Cousins 1998](https://doi.org/10.1103/PhysRevD.57.3873),
      `confidence.gaussian_intervals`). `fit_line_series` returns it as `limits` wherever it gives no number
      (refused, or no line in the sum). Scripts save it as `<name>_flu_limits.txt`, with the kind `limit`
      or `interval`.
- **How it is known:**
  - **The run:** `python tests/tools/xrf_escape_limits.py --out docs/studies/xrf_escape_limits --replicates 10`.
    It covers the ten public blanks, every line, 1000 and 3000 counts in the box, line/background 0, 0.1,
    0.3, 1 and 3, with 10 series of 10 spectra each.
  - **The truth:** the injected photons times each estimator's factor on the clean twin.
  - **Tests:** `tests/test_fluorescence_escape.py`.
  - The numbers below are copied from `docs/studies/xrf_escape_limits/summary.txt`.

  | 6.1 keV blanks | strip (default) | auto |
  |---|---|---|
  | Ti K: mean / worst \|pull mean\| of the fitted series | 3.22 / 6.76 | 0.41 / 2.51 |
  | Ti K: median relative error, line ≥ background | −8.1 % | +0.8 % |
  | Ti K: coverage of the 95 % limits on every series, ratio ≤ 0.3 (mean / worst condition) | 0.596 / 0.07 | 0.956 / 0.91 |
  | La L: mean / worst \|pull mean\| | 3.17 / 8.04 | 2.02 / 11.16 |
  | La L: median relative error, line ≥ background | +18.1 % | +11.5 % |
  | La L: coverage of the limits (mean / worst) | 0.598 / 0.14 | 0.925 / 0.71 |
  | Cr K (no escape under its box) | 1.33 / 2.82; coverage 0.849 / 0.52 | the same |
  | refused spectra, Ti K + La L (of 8000) | 2430 | 1450 |

  - **At 9.2 and 10 keV 'auto' never fits the escape,** so every number is the strip's:
    - mean \|pull mean\| 0.47–1.84;
    - the limits' coverage on refused spectra 0.876–0.935;
    - on every series 0.828–0.943.
  - **The worst cases:**
    - Ni K at 9.2 keV, its line on the escape: the limits cover 0.828 on average and 0.50 in the worst
      condition.
    - `'fit'` there is worse: coverage 0.656 / 0.17.
- **Known limits (open):**
  - **La L on the broadest 6.1 keV blank (E6.1-d)** reads high once the line is strong: +22 to +31 % with
    the strip, +38 to +44 % with the escape fitted, at line/background 1 to 3. The strip has it too, so it
    is not the escape alone; its own issue follows.
  - **Cr K at 6.1 keV** sits on the elastic's low tail: up to +2.8σ, unchanged.
  - **The limits are Gaussian-approximation intervals.** They assume the fit's error; on refused spectra
    they cover 0.83–0.96 per line with 'auto', not exactly 0.95.
- **Numbers that changed:** none by default. `limits` and `_flu_limits.txt` are new outputs, given only
  where there was no number (OUTPUT_DECISIONS row of 2026-12-02); 'auto' is an option (C92).
