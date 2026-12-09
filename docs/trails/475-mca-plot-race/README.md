# 475-mca-plot-race: the trail

<!-- Drawn by python -m lss_toolbox.trail from the cards in this folder: edit the cards, not this file. -->

![The trail as a flowchart](flowchart.png)

**Checks:** 0 failed, 2 to note.

- note s01: no figure
- note s04: no figure

## s01 · How does the MCA spectra plot shipped in #475 (pyqtgraph) do in the owner's own use?

*2026-12-09 · gui man · data: real · backfilled from #475 issuecomment-7461745851 (2026-12-06), the owner's message to gui man (2026-12-09)*

- **Smallest real check:** none recorded (the owner's testing install, on the owner's own data)
- **Found:** On 2026-12-06 the owner: "It doesn't look like pyqtgraph performance stomps matplotlib in this use case for MCA spectra"; #475's bench had raced the new panel against the old canvas with a marker on every channel and a full legend, not like for like. On 2026-12-09: "Pyqtgraph looks ugly".
- **Decision:** next — race the panel against a matplotlib with the panel's own rules, and look at both

Asked on 2026-12-06 whether to race a tuned matplotlib first, the owner chose "Keep pyqtgraph". The panel never
turns pyqtgraph's antialiasing on (views/spectra.py; pyqtgraph's default is off), so its lines are drawn in hard
pixel steps: one likely part of "ugly".

## s02 · Should a like-for-like race (pyqtgraph as shipped, pyqtgraph antialiased, a tuned matplotlib) decide the MCA plot?

*2026-12-09 · gui man · data: none · after s01*

- **Decision:** next — the race on #475's synthetic spectra, timings and pictures
- **Fork:** because s01; the owner: "Run the fair race. Pyqtgraph looks ugly" and "synthetic data will suffice for this" (2026-12-09)

The candidates, each in a fresh process: A the panel as shipped; B the same with `pg.setConfigOptions(antialias=True)`;
C matplotlib in the window's own Qt canvas (`mplwidget.MplCanvas`) with the panel's rules (up to 20 spectra
'o-' with a legend entry each; above, 1 px lines, no markers, the legend collapsed to first / ... N more / last);
D the canvas as before #475, for context. The script is `race.py` beside these cards.

## s03 · How fast are A (pyqtgraph as shipped), B (antialiased), C (matplotlib tuned) and D (as before #475), step by step?

*2026-12-09 · gui man · data: synthetic (why: the owner ruled it enough ("synthetic data will suffice for this", 2026-12-09); drawing time and line quality depend on the number of spectra and channels, not on what the spectra hold) · after s02*

- **Smallest real check:** Each candidate in a fresh process, 1 to 1000 synthetic spectra, 5 replicates in turn (D: 2 at 300 and 1000); time each step until painted.
- **Found:** `python race.py drive 5` (data/s03-race.csv, 94 runs, none failed). At 1000 spectra, A against C: first drawing 1.04 against 1.18 s, selection change 0.62 against 1.23 s, log y on 0.93 against 2.5 s, zoom 0.17 against 0.41 s; D 4.6-5.0 s. Up to 300 spectra C stays under 0.5 s except log y on (0.92 s at 300). B is unusable up to 20 spectra: log y on 176 s and zoom 85 s at 20 (9.2 s and 3.9 s at one spectrum); above 20 it is A plus 10-25 %.
- **Decision:** next — find what in B is slow before judging antialiasing

![s03-timings.png](figs/s03-timings.png)

"Repaint" is an expose with nothing changed: matplotlib blits its cached picture (2 ms), pyqtgraph draws its paths
again (3 to 90 ms).

## s04 · In B, is it the markers or the lines wider than 1 px that make antialiasing slow?

*2026-12-09 · gui man · data: synthetic (why: as s03) · after s03*

- **Smallest real check:** One spectrum, log y on then a zoom, with each part switched in turn (probe.py).
- **Found:** `python probe.py <variant>`: no antialiasing, 2 px lines 0.006 s; antialiased 1 px lines 0.010 s; antialiased 2 px lines 9.06 s; antialiased 2 px lines with markers 8.86 s (log y on). The 2 px antialiased stroke is the cost, not the markers: on log y the empty channels are spikes down to a floor 100 decades below, and Qt strokes each wide antialiased segment across all of it.
- **Decision:** next — race E, the panel antialiased with every line and marker edge 1 px wide

## s05 · Is E (antialiased, every line 1 px) as fast as A, and how does it stand against C (matplotlib tuned)?

*2026-12-09 · gui man · data: synthetic (why: as s03) · after s04*

- **Smallest real check:** Race 2, A, C and E only, same protocol as s03 (fresh process each, 1 to 1000 synthetic spectra, 5 replicates in turn).
- **Found:** `python race.py drive 5 data/s05-race.csv A,C,E`. E is A within noise up to 300 spectra (log y on at 300: 0.37 against 0.28 s) and 3-30 % slower at 1000 (log y on 1.23 against 0.94 s; first drawing 1.08 against 1.07 s). C is about 2x slower on every interactive step from 100 spectra up (log y on at 1000: 2.6 s; selection 1.25 s) but close on the first drawing (1.19 s at 1000), and its repaint is a 2 ms blit. One E run at 1000 spectra ended without a result; three reruns of that cell gave 1.06-1.07 s and no failure, so it is noted, not explained.
- **Decision:** next — look at the pictures side by side, since speed no longer separates E from A

![s05-timings.png](figs/s05-timings.png)

Medians in seconds, every step: `data/s05-race.csv`, `python figure.py data/s05-race.csv` draws the figure and the
table.

## s06 · What does "ugly" come from: the jagged lines, or the frame and the type?

*2026-12-09 · gui man · data: synthetic (why: as s03; what is judged is how a line is stroked and the axes are lettered, not what the spectra hold) · after s05*

- **Smallest real check:** The same 8 and 100 synthetic spectra drawn by A, E and C at the panel's real size, saved at native pixels, with a 4x crop around the top of a line (look.py).
- **Found:** At 100 spectra (lines only) A's lines step from pixel to pixel; E's are smooth, as C's are. At 8 spectra the markers and error bars dominate and the three crops look alike. What E does not fix: pyqtgraph draws no box round the axes, its tick labels are smaller than matplotlib's, the axis ends are left unlabelled, and C has the wider margins. So "ugly" is partly the stroke, which E fixes at no cost, and partly the type and the frame, which would need styling.
- **Decision:** ask owner

![s06-look-100.png](figs/s06-look-100.png)

![s06-look-8.png](figs/s06-look-8.png)

The owner's three choices: E plus styling (box, fonts, margins) to look like matplotlib; back to tuned matplotlib
(C), about 2x slower on log y, selection and zoom; or keep A.
