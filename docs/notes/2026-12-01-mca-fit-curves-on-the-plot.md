# Do the MCA tab's plots show the data and the fits where they are?

- **Date, who:** 2026-12-01, GUI manager (asked by the owner, testing the 2026-11-30 build: "the fitted function is
  plotted lower in energy than the fit result would suppose. Check that 1D plots are accurately displaying data and
  fits"; #349)
- **Answer:**
  - The data, the reader's fit and XeRay's fit share one energy axis, E = a + b·ch + c·ch² with the channel counted
    from 1 (`fluorescence.normalise_spectrum` and the plot alike). Every fit is computed on that axis, so the fit's
    centre is the data's.
  - **The drawing was wrong for XeRay.** Its curve was sampled at 300 points across XeRay's window, and XeRay's window
    is the Range field, 1:1000 by default. On a keV axis that is one point every 3.3 keV. A line about 0.2 keV wide was
    drawn as a few straight strokes, with its top off the fitted centre. The reader's curve was sampled across its own
    window (±3 FWHM, about 3 points per channel), so it was not affected.
  - Now every fit is drawn over its window, cut to the spectrum's energies, at 8 points per channel
    (`MainWindow.mcaFitAxis`).
  - A second drawing fault: with Offset ticked, each spectrum was drawn times its factor but its fit was not. Now the
    fit is drawn times its spectrum's factor.
  - Not a fault: on a sloping background, the top of the whole curve (line plus background) is a little below or
    above the line's centre: G'(x) = −b moves the maximum by about b·σ²/A. The line itself is centred where the fit says.
- **How it is known:** test `tests/test_gui_mca_plots.py`:
  - `test_fit_curves_sit_on_their_spectra_at_the_fitted_centre`: each curve equals its fit's model on the data's
    axis, the line's top is within one draw step of the fitted centre, and the curve meets the data at the line
    within 4σ;
  - `test_fit_curves_are_drawn_finely_whatever_the_range`: at Range 1:1000, the curve is finer than a quarter channel
    and its top is within a quarter channel of XeRay's centre;
  - `test_fit_curves_follow_the_offset_and_the_selection`.

  The synthetic XFNTR set was used (line at 6.40 keV): run, not the owner's data. Whether this is the shift the owner
  saw is not known: it is, if the Range was wide when Fit lines ran (the default 1:1000), and the shifted curve was
  the red dotted one (XeRay's).
- **Found while checking this** (#353, reading and synthetic tests):
  - A `#@CALIB` given in eV made Fit lines count a keV line width as eV. Then the reader's fit was refused on every
    spectrum, so the integrals' circles were all NaN (the lower pane's "reduced data disappear"), and XeRay's centre
    was held within ±0.2 eV, not keV. Since #353 the core reads an eV calibration in keV; the MCA tab shows eV for
    every file (`docs/notes/2026-12-01-mca-channel-origin-and-ev.md`).
  - A Range with no line in it made the fit raise; Fit lines now says "no fit in the range".
- **Numbers that changed:** the drawing fixes change no number. The calibration and unit changes: `OUTPUT_DECISIONS`,
  the rows of 2026-12-01.
