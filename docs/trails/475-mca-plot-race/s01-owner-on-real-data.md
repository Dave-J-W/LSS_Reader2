---
date: 2026-12-09
who: gui man
question: How does the MCA spectra plot shipped in #475 (pyqtgraph) do in the owner's own use?
baby step: none recorded (the owner's testing install, on the owner's own data)
data: real
found: On 2026-12-06 the owner: "It doesn't look like pyqtgraph performance stomps matplotlib in this use case for MCA spectra"; #475's bench had raced the new panel against the old canvas with a marker on every channel and a full legend, not like for like. On 2026-12-09: "Pyqtgraph looks ugly".
decision: next — race the panel against a matplotlib with the panel's own rules, and look at both
source: #475 issuecomment-7461745851 (2026-12-06), the owner's message to gui man (2026-12-09)
---
Asked on 2026-12-06 whether to race a tuned matplotlib first, the owner chose "Keep pyqtgraph". The panel never
turns pyqtgraph's antialiasing on (views/spectra.py; pyqtgraph's default is off), so its lines are drawn in hard
pixel steps: one likely part of "ugly".
