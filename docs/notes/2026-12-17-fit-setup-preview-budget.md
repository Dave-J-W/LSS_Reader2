# A Fit setup preview's refit of one point takes under 2 ms; the worker processes don't speed it up (#738)

- **Date, who:** 2026-12-17, GUI manager. Measured while doing #738's Task 6 (B2a): the preview core,
  `lss_core/fitpreview.py`, for the MCA tab's new Fit setup sub-tab. The spec (`docs/superpowers/specs/
  2026-12-17-mca-fit-setup-design.md`, "Previews") asks for the per-refit budget to be measured, not promised.
- **Answer:**
  - A preview refits its point with the series' held shapes (`refit_point`): Fit lines' reader fit, one point. That
    took a median of 0.6 to 0.7 ms a point, and 1.6 ms at most, on spectra of 512 and 2,048 channels.
  - Fitting the series again (`fit_line_series`, every point, XeRay included) took a median of 0.05 s for 9 points,
    0.14 s for 40 and 0.53 s for 200. A preview needs it only when a row the sum depends on changes
    (`fitpreview.SUM_ROWS`). For the reader's fit that is nearly every row: every `sum.*` row, the window, the
    statistics, the Data strip.
  - Four refits took a median of 2.5 ms on a warm pool of 2 worker processes and 2.8 ms on the calling thread. Each
    task pickles to about 49 kB, which costs about as much as the fit itself. For the reader's fit, the pool buys
    nothing. Task 7 (the panels) may refit the shown points in the window's thread, and keep the worker or a
    background thread for the series' fit.
  - Not measured: the per-element fit. It has no fit of one point alone yet (its held scatter is built across the
    series), so its previews wait for one from the fit code.
- **How it is known:** a run on the owner's PC (Python 3.12.4, numpy 2.5.5), from a script kept outside the
  repository. The data were public synthetic data only: the suite's synthetic XFNTR set (`tests/synth.py`,
  `make_xfntr_dataset`, 9 points) and a Cu Kα line at 1.5 times the detector's width on a flat background of 200
  counts a channel, 40 and 200 points (the spectra of `tests/test_fitpreview_core.py`, widened to 2,048 channels).
  The public NX data have no MCA spectra. The timings are medians of three runs (one for 200 points).
- **Numbers that changed:** none (no fit, default or output changed).
