---
after: s03
date: 2026-12-09
who: gui man
question: In B, is it the markers or the lines wider than 1 px that make antialiasing slow?
baby step: One spectrum, log y on then a zoom, with each part switched in turn (probe.py).
data: synthetic
why synthetic: as s03
found: `python probe.py <variant>`: no antialiasing, 2 px lines 0.006 s; antialiased 1 px lines 0.010 s; antialiased 2 px lines 9.06 s; antialiased 2 px lines with markers 8.86 s (log y on). The 2 px antialiased stroke is the cost, not the markers: on log y the empty channels are spikes down to a floor 100 decades below, and Qt strokes each wide antialiased segment across all of it.
decision: next — race E, the panel antialiased with every line and marker edge 1 px wide
---
