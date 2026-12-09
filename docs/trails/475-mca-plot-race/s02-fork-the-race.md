---
after: s01
date: 2026-12-09
who: gui man
question: Should a like-for-like race (pyqtgraph as shipped, pyqtgraph antialiased, a tuned matplotlib) decide the MCA plot?
data: none
fork: yes
because: s01
owner: "Run the fair race. Pyqtgraph looks ugly" and "synthetic data will suffice for this" (2026-12-09)
decision: next — the race on #475's synthetic spectra, timings and pictures
---
The candidates, each in a fresh process: A the panel as shipped; B the same with `pg.setConfigOptions(antialias=True)`;
C matplotlib in the window's own Qt canvas (`mplwidget.MplCanvas`) with the panel's rules (up to 20 spectra
'o-' with a legend entry each; above, 1 px lines, no markers, the legend collapsed to first / ... N more / last);
D the canvas as before #475, for context. The script is `race.py` beside these cards.
