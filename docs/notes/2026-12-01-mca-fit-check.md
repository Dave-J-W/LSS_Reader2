# The MCA tab's Fit check: what its checks read on known truth

- **Date, who:** 2026-12-01, GUI manager (#354; the owner, to main man: "shaded fit windows, k_beta/K_alpha ratio
  plot, a place to put a single fit for close inspection with residuals, and the requisite xfntr result"; to GUI
  manager: "the legacy fit dialog showed every fit as it came in and i expect to see the same in the sub-tab")
- **Answer:** the sub-tab is built as main man's design asked; `docs/MANUAL_NOTES.md` describes it. On synthetic
  truth:
  - **The side-band sum** (`fluorescence.window_net`) agrees with the reader's fit and XeRay within 3 % on a line
    alone. It reads 12 % low when the partner line sits in a side band (Fe Kβ is 0.66 keV above Kα). That is what
    the check is for, but it is not then a third measurement.
  - **The partner's fit.** With its width free in a window of ±0.3 keV (±2.5 σ), the width traded against the
    background and read Kβ/Kα = 0.18 for 0.12. Its width is now held at the line's fitted width, scaled to the
    partner's energy by the detector model (`detector_fwhm`). It then reads about 0.136: +4 % from the model's wider
    Kβ (the synthetic Kβ has the line's width), and +0.005 from the line's own tail in the window, which is also
    what it reads with no Kβ at all. This synthetic line is 1.65 × the detector's width, so its tail is larger than a
    real line's.
  - **The table's ratio** (PyMca5, `Elements.Element[sym]`: KM + KN over KL rates) is emission only: Zn 0.137,
    Fe 0.134. A measured ratio also carries the detector's efficiency and the absorption on the way out.
- **How it is known:** test `tests/test_gui_mca_fit_check.py` (run); PyMca5's table read (run).
- **Numbers that changed:** none (a display; Fit lines' results are unchanged).
