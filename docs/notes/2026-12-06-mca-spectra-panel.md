# The MCA spectra on a pyqtgraph panel: drawn as matplotlib drew them, and quick with many spectra

- **Date, who:** 2026-12-06, GUI manager session (found while doing #475)
- **Answer:** the MCA spectra plot (`views/spectra.py`) draws what the matplotlib canvas drew and stays quick with
  hundreds of spectra. Four results:
  1. **Parity.** Colours (matplotlib's cycle, spectrum k in C(k % 10)), line and marker sizes (1.5 pt, 6 pt at
     100 dpi) and the first view (matplotlib's `autoscale(tight=True)`, for linear, log y and log x + y, with the
     range lines and fits) equal matplotlib's, compared against matplotlib itself in the tests.
  2. **Log zeros.** pyqtgraph's log mode drops values <= 0, so an isolated channel between zeros vanished. The panel
     draws them 100 decades below the smallest positive value (matplotlib clipped them to 1e-1000) and stops zooming
     out one decade above that floor. With a 20-decade floor a spike's sides slanted and only 0.79 of its column
     showed; with 100 the whole column shows down to views of 1e-3 decades, the narrowest allowed. (Dry run.)
  3. **The detail threshold, 20 spectra.** With markers and 2 px lines, 20 spectra build in 0.17 s, repaint in
     0.06 s and zoom in 0.04 s; 50 take 0.40, 0.16 and 0.10 s. A 2 px line repaints about ten times slower than a
     1 px one. Above 20 the panel draws 1 px lines without markers and collapses the legend to the first and the
     last labelled spectra and "... N more" for the labelled ones between. (Dry run.)
  4. **Speed.** Two separate runs, not to be set side by side:
     - the bench (`docs/timings.md`, section "The MCA spectra panel (#475)"; one run on the GUI manager's PC,
       offscreen, other sessions loading it; rerun after the final review with a fresh panel for each count, so
       that every item is built): 1000 spectra of 2048 channels build and paint in 2.81 s against 13.86 s for
       matplotlib's replot; 100 spectra in 0.30 s against 1.30 s. The machine was busier than at the first run
       (2.34 against 11.34 s, 0.20 against 1.07 s, the 1000 built on 100 items left over): the ratios are the same.
       The 300-spectra guard in the suite times the first build on a fresh panel: 0.45 and 0.49 s in two runs
       (repeats, which reuse the items, 0.24 to 0.34 s);
     - the plan's dry run (offscreen, this PC, synthetic spectra): 300 spectra in about 0.2 s, 1000 in about 1.1 s;
     - #475's own figure, 9.6 s for matplotlib to replot 1000, was main man's measurement on another run.

     **These ratios are not like for like** (pointed out by the owner, 2026-12-06). The matplotlib rows are the old
     canvas as it was: an 'o' marker on every channel and a legend entry per spectrum. The panel's rows above 20
     spectra are 1 px lines without markers and a three-row legend. Much of the gap is those compromises, not the
     library: #475's own probe measured matplotlib with lines only redrawing 1000 spectra in 1.1 s instead of 5.1 s,
     and its 300-entry legend alone made a redraw take 2.6 s. No tuned matplotlib (markers off above N, one
     LineCollection, a short legend) was raced against the panel. The owner kept pyqtgraph for this plot
     ("Keep pyqtgraph", 2026-12-06); the matplotlib tuning ideas are on #465 for the plots that stay matplotlib.
- **After review, two fixes:** a view set while the panel is hidden (Plot options from another tab, or line markers
  set while hidden) is the view shown on return, not Home; Save image... behaves as the Pilatus tab's (a failure is
  a warning, a name without an extension gets the filter's, with nothing drawn it says so).
- **After the final review:**
  - while a drawing waits behind another tab, the view the panel reports is the one that drawing will show, so new
    values drawn there (the monitor badge, the error model) come back at their Home even after Copy to all tabs;
  - after a large selection the items beyond twice the new count (at least 40 spectra's) are hidden at once and
    released when idle. Measured, one run: 3 spectra after 1000 drawn in 0.23 s, then 20 idle steps of at most
    42 ms, and a zoom step 7.1 ms against 7.0 ms on a fresh panel (10.5 against 3.7 ms in the review's run before).
- **Open, for the owner:** three trade-offs are posted on #475 (issuecomment-7458290677): one item per spectrum
  against one per colour; whether the saved file also drops markers and collapses the legend above 20 spectra; the
  range lines' full height. The plan's defaults are in force until the owner answers.
- **Follow-up, out of scope:** the same legend-place mislabel ("lower right" twice, no "lower left") is still in
  `spLegendLocComboBox`, `refLegendLocComboBox` and `cutLegendLocComboBox`; only the MCA combo is fixed.
- **How it is known:** tests `tests/test_views_spectra.py` (parity, floor, legend, markers, residual strip, Plot
  options, navigation, deferral, hidden-panel view, the 300-spectra guard) and `tests/test_views_spectra_save.py`;
  `pytest -m bench -n0 tests/test_bench_mca_spectra.py` for the timings table (measured); the plan's dry run
  (2026-12-06, offscreen, synthetic spectra, the CPU shared with other sessions) for the log-floor, threshold and
  the 0.2 s / 1.1 s numbers (measured, one run each); the owner's trade-offs are not yet answered (reading only).
- **Numbers that changed** (rule 1, if any): none. Output files and reduced numbers are untouched; only the screen
  drawing changed.
