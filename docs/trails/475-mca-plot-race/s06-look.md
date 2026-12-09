---
after: s05
date: 2026-12-09
who: gui man
question: What does "ugly" come from: the jagged lines, or the frame and the type?
baby step: The same 8 and 100 synthetic spectra drawn by A, E and C at the panel's real size, saved at native pixels, with a 4x crop around the top of a line (look.py).
data: synthetic
why synthetic: as s03; what is judged is how a line is stroked and the axes are lettered, not what the spectra hold
figures: figs/s06-look-100.png, figs/s06-look-8.png
found: At 100 spectra (lines only) A's lines step from pixel to pixel; E's are smooth, as C's are. At 8 spectra the markers and error bars dominate and the three crops look alike. What E does not fix: pyqtgraph draws no box round the axes, its tick labels are smaller than matplotlib's, the axis ends are left unlabelled, and C has the wider margins. So "ugly" is partly the stroke, which E fixes at no cost, and partly the type and the frame, which would need styling.
decision: ask owner
---
The owner's three choices: E plus styling (box, fonts, margins) to look like matplotlib; back to tuned matplotlib
(C), about 2x slower on log y, selection and zoom; or keep A.
