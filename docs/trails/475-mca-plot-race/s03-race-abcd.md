---
after: s02
date: 2026-12-09
who: gui man
question: How fast are A (pyqtgraph as shipped), B (antialiased), C (matplotlib tuned) and D (as before #475), step by step?
baby step: Each candidate in a fresh process, 1 to 1000 synthetic spectra, 5 replicates in turn (D: 2 at 300 and 1000); time each step until painted.
data: synthetic
why synthetic: the owner ruled it enough ("synthetic data will suffice for this", 2026-12-09); drawing time and line quality depend on the number of spectra and channels, not on what the spectra hold
figures: figs/s03-timings.png
found: `python race.py drive 5` (data/s03-race.csv, 94 runs, none failed). At 1000 spectra, A against C: first drawing 1.04 against 1.18 s, selection change 0.62 against 1.23 s, log y on 0.93 against 2.5 s, zoom 0.17 against 0.41 s; D 4.6-5.0 s. Up to 300 spectra C stays under 0.5 s except log y on (0.92 s at 300). B is unusable up to 20 spectra: log y on 176 s and zoom 85 s at 20 (9.2 s and 3.9 s at one spectrum); above 20 it is A plus 10-25 %.
decision: next — find what in B is slow before judging antialiasing
---
"Repaint" is an expose with nothing changed: matplotlib blits its cached picture (2 ms), pyqtgraph draws its paths
again (3 to 90 ms).
