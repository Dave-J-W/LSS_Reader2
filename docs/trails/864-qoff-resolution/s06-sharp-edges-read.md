---
after: s05
date: 2026-12-22
who: perf session
question: An edge whose fit reads no width is left out of the run's median. Do the joint fit's refusals (QRES_QOFF_REFUSED_BY) catch an edge that has no width, or one too narrow to read?
baby step: The joint fit on 60 synthetic edges each with σ_Q 0 (sharp), 0.5e-4, 1e-4 and 2e-4, the owner's sampling, 0.3 % noise; count those not refused and the widths they read.
data: synthetic
why synthetic: no real edge is known to be sharp or of a known small width; only such edges show what the refusals miss
figures: figs/s06a-sharp-edges-read.png
found: Only about half the sharp edges are refused (31 of 60, all with σ_Q at its bound; 26 also ill-conditioned). The other 29 read a width: median 4.4e-5, but one 3.6e-4, a typical real width. At 0.5e-4, 51 of 60 are read (median 6.1e-5, three near 3.4e-4). At 1e-4 and 2e-4 every edge is read, but the widths split in two groups, one near the truth and one near 2.5e-4 (a second minimum). The flag 'sigma_q at its bound' fires only below 1e-6, a hundred times under the studies' floor of 1e-4, below which a width cannot be told from 0.
decision: ask the owner whether a width read below the studies' floor (1e-4) should count as no width, and whether the fit should look for its second minimum; the run's median is kept as it is meanwhile (real edges are about 4e-4 wide, s07)
fork: no
---
Calculation only (make_figs.py s06). This bears on the curve's own σ_Q and on the Qoff set by the joint fit as much
as on the run's median: a run of truly sharp edges would give a median it should not, and one narrow edge can read
2.5 times its width. The beamline's real edges are about 4e-4 wide (the studies; s07), where the fit is right to
about 2 % (s05), so neither shows on them. Raised on #864 as a TO-CONSIDER for the owner.
