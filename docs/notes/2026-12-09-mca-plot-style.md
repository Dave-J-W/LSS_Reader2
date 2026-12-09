# The MCA spectra plot stays pyqtgraph, styled to look like matplotlib

- **Date, who:** 2026-12-09, gui man (asked by the owner on #475 and #552)
- **Answer:** the plot stays pyqtgraph (#475) and is drawn to look like the matplotlib plots. Lines and markers are
  antialiased, the text is in matplotlib's font (DejaVu Sans), and the ticks follow matplotlib's AutoLocator.
  A log axis is labelled 10ⁿ. The axes are boxed, the end ticks labelled, and the margin is tight. The spectra's
  lines are 2 px up to 100 spectra and 1 px above (`views/spectra.py`, MANUAL_NOTES "The MCA spectra plot looks
  like matplotlib").
- **How the decision was made:** the owner on 2026-12-09: "Run the fair race. Pyqtgraph looks ugly", on synthetic
  spectra.
  - **The race.** The plot as shipped was raced against antialiased pyqtgraph and against matplotlib with the
    panel's own rules (no markers above 20 spectra, a short legend). Each run was a fresh process at 1 to 1000
    spectra of 2048 channels, 3022 × 600 px, on Windows Qt, with 5 replicates.
  - **The look.** The candidates were also drawn side by side.
  - **The owner's three answers:** "E plus styling" (antialiased, 1 px lines, styled like matplotlib), then, on
    seeing 1 px lines, "please increase them by ~2x". Offered 2 px up to 20 spectra or up to 100, "Go to 100".
  - **Where the scripts are.** They and their figures were throwaway and are kept out of the repository (owner:
    "you don't need a toolbox entry for graphics benchmarking").
- **How it is known:** runs on the owner's PC (medians of 5, seconds, 1000 spectra; shipped / styled / matplotlib):
  - first drawing 1.03 / 1.09 / 1.19;
  - selection change 0.62 / 0.64 / 1.23;
  - log y on 0.94 / 1.25 / 2.56;
  - zoom 0.16 / 0.20 / 0.41.

  With 1 px lines above 20 spectra, the styled plot was within 0.04 s of the shipped one on every step up to 100
  spectra. With 2 px lines up to 100 (the owner's third answer; medians of 3 runs on the portrait monitor), 100
  spectra take 0.24 s to draw first, 0.15 s to repaint, 0.18 s for a selection change, 0.24 s for log y on and 0.09 s
  for a zoom. 101 spectra, at 1 px, take 0.13, 0.013, 0.07, 0.13 and 0.02 s. What set the rules:
  - **Wide antialiased lines are the cost.** With 2 px antialiased lines drawn as one path, a repaint took 0.56 s at
    20 spectra and 24 s at 1000. Drawn as separate segments, it took 0.043 s and 1.3 s; at 1 px, 0.010 s and
    0.11 s. Hence 2 px, as segments, only up to 100 spectra (first proposed up to 20).
  - **The log floor.** An antialiased 2 px line down to a log axis's floor (a zero channel) took 9 s for one
    spectrum, so those segments are drawn unsmoothed.
  - **What costs nothing.** The font, the ticks and the margins cost nothing measurable.
  - **Tests:** `tests/test_views_spectra.py::test_it_looks_like_the_matplotlib_canvas`, `test_log_axis_labels_*`,
    `test_a_wide_line_down_to_a_log_floor_*`.
- **Not explained:** 2 of about 25 antialiased runs at 1000 spectra ended without output or an error message;
  9 reruns ended normally.
- **Numbers that changed:** none (drawing only).
