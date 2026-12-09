---
after: s04
date: 2026-12-09
who: gui man
question: Is E (antialiased, every line 1 px) as fast as A, and how does it stand against C (matplotlib tuned)?
baby step: Race 2, A, C and E only, same protocol as s03 (fresh process each, 1 to 1000 synthetic spectra, 5 replicates in turn).
data: synthetic
why synthetic: as s03
figures: figs/s05-timings.png
found: `python race.py drive 5 data/s05-race.csv A,C,E`. E is A within noise up to 300 spectra (log y on at 300: 0.37 against 0.28 s) and 3-30 % slower at 1000 (log y on 1.23 against 0.94 s; first drawing 1.08 against 1.07 s). C is about 2x slower on every interactive step from 100 spectra up (log y on at 1000: 2.6 s; selection 1.25 s) but close on the first drawing (1.19 s at 1000), and its repaint is a 2 ms blit. One E run at 1000 spectra ended without a result; three reruns of that cell gave 1.06-1.07 s and no failure, so it is noted, not explained.
decision: next — look at the pictures side by side, since speed no longer separates E from A
---
Medians in seconds, every step: `data/s05-race.csv`, `python figure.py data/s05-race.csv` draws the figure and the
table.
