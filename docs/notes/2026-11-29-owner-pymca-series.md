# The PyMca option fits with the series step by default (the owner's answer)

- **Date, who:** 2026-11-29. The owner answered main man after the like-for-like shootout (#251, C83).
- **Asked:** with the series step (the sum fixes the shapes, each spectrum gets its amplitudes), PyMca SNIP 15 is
  the most accurate on real scatter: 30 of 96 unseen conditions against 25 alone, pull SD 0.88–1.10, half the
  reader's false signal, and 7 of 16 at 10 keV. But it is worse on XFNTR curves (worst point 27 % against 9 %
  alone), and on a sparse sum its SNIP strip runs low (+13 % at 100 photons). How should the option fit?
- **Answer:** "Offer both, series step as the option's default".
- **Built:**
  - `xrf_pymca` mode `'series'` (the default) and `'each'`; `fit_lines(pymca_mode=)`.
  - The preference "PyMca beside: each spectrum alone", off by default.
  - The option itself stays off by default, and the reader's fit stays the main value.
- **How it is known:** the owner's words. Test `tests/test_xrf_pymca.py`: the series port gives the study's
  `xrf_tune.pymca_series` areas exactly (C84).
