---
after: s01
date: 2026-12-21
who: perf session
question: On an edge smeared by a known resolution, does the Qres and Qoff joint fit find the true Qoff wherever the points fall, and which R_F makes R/R_F continuous?
baby step: Smear a water edge at 10 keV by sigma_Q 3.8e-4 with Qoff -1.6e-4, add 0.3 % noise, sample it in steps of 0.001 at four positions, set Qoff each way, and divide by each R_F.
data: synthetic
why synthetic: only a known offset and width show what the sampling position does; no real edge has a known truth.
figures: figs/s02a-sampling.png
found: The joint fit gives -1.61 to -1.62e-4 (sigma_Q 3.76-3.79e-4) at every position; the sharp fit -0.20 to -2.61e-4. The worst |R/R_F - 1| near the edge is 2.6-17.5 % today, 7.3-18.1 % with the true Qoff and the sharp R_F, and 0.3 % (a level, not an edge feature) with the true Qoff and R_F smeared by sigma_Q. So the sharp Qoff partly hides the sharp R_F's misfit; only the pair is continuous. Exactly noiseless edges are flagged ill-conditioned at two positions (zero residual) and fall back; with noise they never are.
decision: adopt 4ce131ba
fork: no
---
Adopted: the Qres and Qoff joint fit sets Qoff by itself (the default way), and "R_F with resolution" divides
R/R_F by R_F smeared by the fitted sigma_Q, as an option off by default (the owner, 2026-12-21: "Make fresnel
normalization with resolution an option, off by default").

Figure s02a: s02a1 Qoff by sampling position for both ways, and the truth; s02a2 R/R_F at the edge for the three
pairings, the points 0.00025 along.
