---
after: s01
date: 2026-12-21
who: perf session
question: How much did the misfit factors widen the edge fits' errors on real data, and what is left without them?
baby step: Fit NX school scan 6 and the patch of scans 6-9 with the code before #864 (ef329b11) and after, and compare the Qoff errors.
data: real
figures: figs/s03a-errors.png
found: The joint fit's Qoff error falls by sqrt(chi2/dof): 2.93e-5 to 2.92e-6 (chi2/dof 100) and 3.10e-5 to 4.09e-6 (chi2/dof 58). The sharp fit's falls from 1.04e-5 to 3.54e-6 and from 8.94e-6 to 5.38e-6. Every one is below the 7.8e-5 spread between the series of a run, which the sidecar keeps as Qoff's error, so the sidecar's number does not move.
decision: adopt 4ce131ba
fork: no
---
The owner, 2026-12-18 ("I don't believe the sqrt(chi-squared/dof) is legit statistics") and 2026-12-21 ("don't
scale by any bogus factors"). The misfit is now said beside the error: chi2/dof in the note and the Messages line,
and the EdgeFit's flags. #799 (the parked audit of misfit inflations) lists these two.

Figure s03a: the Qoff errors before and after, on a log scale, with the spread between series.
