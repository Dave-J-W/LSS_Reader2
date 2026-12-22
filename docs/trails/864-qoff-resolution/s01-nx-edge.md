---
after:
date: 2026-12-21
who: perf session
question: Does the Qres and Qoff joint fit read a width on the public real edge, and what should set Qoff where it cannot?
baby step: Fit NX school scan 6, alone and in the patch of scans 6-9, with the Qres and Qoff joint fit and with the sharp edge fit, and look at the residuals.
data: real
figures: figs/s01a-nx-edge.png
found: No width is read: sigma_Q sits at its bound (5e-8), the fit is flagged ill-conditioned, chi2/dof 100 (58 for the patch). The last point below the edge lies 18 sigma low and the residuals curve above it, as both earlier studies found. Its Qoff, -2.72e-4, is the sharp fit's -2.63e-4 within 1e-5, so falling back to the sharp fit there loses nothing and keeps NX's numbers.
decision: adopt 4ce131ba
fork: no
---
The fallback rule: where `fit_edge_resolution` is flagged by one of `QRES_QOFF_REFUSED_BY` (sigma_q at its bound,
too few points on a side of the edge, ill-conditioned: the same flags under which the .ort writes no sQz), Qoff
comes from the sharp edge fit and Messages says why (`fresnel._propose_qres_qoff`). The studies of the owner's
edges (`docs/studies/qoff_resolution_real`) found such flags on about 14 % of the 0.04 mm edges.

Figure s01a: s01a1 the edge with both models; s01a2 the joint fit's residuals in units of each point's error.
Made by `make_figs.py` beside this card.
