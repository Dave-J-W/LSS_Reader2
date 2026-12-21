# 864-qoff-resolution: step cards

<!-- Drawn by cardfile.py (lss_toolbox.trail in LSS_Reader2) from the cards in this folder: edit the cards, not this file. -->

![The cards as a flowchart](flowchart.png)

**Checks:** 0 failed, 1 to note.

- note s04: no figure

## s01 · Does the Qres and Qoff joint fit read a width on the public real edge, and what should set Qoff where it cannot?

*2026-12-21 · perf session · data: real*

- **Smallest real check:** Fit NX school scan 6, alone and in the patch of scans 6-9, with the Qres and Qoff joint fit and with the sharp edge fit, and look at the residuals.
- **Found:** No width is read: sigma_Q sits at its bound (5e-8), the fit is flagged ill-conditioned, chi2/dof 100 (58 for the patch). The last point below the edge lies 18 sigma low and the residuals curve above it, as both earlier studies found. Its Qoff, -2.72e-4, is the sharp fit's -2.63e-4 within 1e-5, so falling back to the sharp fit there loses nothing and keeps NX's numbers.
- **Decision:** adopt 4ce131ba

![s01a-nx-edge.png](figs/s01a-nx-edge.png)

The fallback rule: where `fit_edge_resolution` is flagged by one of `QRES_QOFF_REFUSED_BY` (sigma_q at its bound,
too few points on a side of the edge, ill-conditioned: the same flags under which the .ort writes no sQz), Qoff
comes from the sharp edge fit and Messages says why (`fresnel._propose_qres_qoff`). The studies of the owner's
edges (`docs/studies/qoff_resolution_real`) found such flags on about 14 % of the 0.04 mm edges.

Figure s01a: s01a1 the edge with both models; s01a2 the joint fit's residuals in units of each point's error.
Made by `make_figs.py` beside this card.

## s02 · On an edge smeared by a known resolution, does the Qres and Qoff joint fit find the true Qoff wherever the points fall, and which R_F makes R/R_F continuous?

*2026-12-21 · perf session · data: synthetic (why: only a known offset and width show what the sampling position does; no real edge has a known truth.) · after s01*

- **Smallest real check:** Smear a water edge at 10 keV by sigma_Q 3.8e-4 with Qoff -1.6e-4, add 0.3 % noise, sample it in steps of 0.001 at four positions, set Qoff each way, and divide by each R_F.
- **Found:** The joint fit gives -1.61 to -1.62e-4 (sigma_Q 3.76-3.79e-4) at every position; the sharp fit -0.20 to -2.61e-4. The worst |R/R_F - 1| near the edge is 2.6-17.5 % today, 7.3-18.1 % with the true Qoff and the sharp R_F, and 0.3 % (a level, not an edge feature) with the true Qoff and R_F smeared by sigma_Q. So the sharp Qoff partly hides the sharp R_F's misfit; only the pair is continuous. Exactly noiseless edges are flagged ill-conditioned at two positions (zero residual) and fall back; with noise they never are.
- **Decision:** adopt 4ce131ba

![s02a-sampling.png](figs/s02a-sampling.png)

Adopted: the Qres and Qoff joint fit sets Qoff by itself (the default way), and "R_F with resolution" divides
R/R_F by R_F smeared by the fitted sigma_Q, as an option off by default (the owner, 2026-12-21: "Make fresnel
normalization with resolution an option, off by default").

Figure s02a: s02a1 Qoff by sampling position for both ways, and the truth; s02a2 R/R_F at the edge for the three
pairings, the points 0.00025 along.

## s03 · How much did the misfit factors widen the edge fits' errors on real data, and what is left without them?

*2026-12-21 · perf session · data: real · after s01*

- **Smallest real check:** Fit NX school scan 6 and the patch of scans 6-9 with the code before #864 (ef329b11) and after, and compare the Qoff errors.
- **Found:** The joint fit's Qoff error falls by sqrt(chi2/dof): 2.93e-5 to 2.92e-6 (chi2/dof 100) and 3.10e-5 to 4.09e-6 (chi2/dof 58). The sharp fit's falls from 1.04e-5 to 3.54e-6 and from 8.94e-6 to 5.38e-6. Every one is below the 7.8e-5 spread between the series of a run, which the sidecar keeps as Qoff's error, so the sidecar's number does not move.
- **Decision:** adopt 4ce131ba

![s03a-errors.png](figs/s03a-errors.png)

The owner, 2026-12-18 ("I don't believe the sqrt(chi-squared/dof) is legit statistics") and 2026-12-21 ("don't
scale by any bogus factors"). The misfit is now said beside the error: chi2/dof in the note and the Messages line,
and the EdgeFit's flags. #799 (the parked audit of misfit inflations) lists these two.

Figure s03a: the Qoff errors before and after, on a log scale, with the spread between series.

## s04 · On the owner's own edges, does the Qres and Qoff joint fit set Qoff without raising, read a width where it can, agree with the earlier studies, and does R_F with resolution smooth R/R_F there?

*2026-12-21 · perf session · data: real · after s01, s02*

- **Smallest real check:** Run tests/test_private_qoff_joint.py on the PC runner (rule 16): up to 150 edges spread over every private SPEC file, the first scan of each reflectivity series that crosses the edge, each fitted both ways.
- **Found:** 282 files, 150 edges tried, 80 reduced. The other 70 have no frames on the PC: their SPEC files are there, their detector images are not (`Experiment.reflectivity`'s 'no frame found' refusal, before any fit; named at 40c4428, where the test labels each refusal by a fixed phrase). No fit raised; Qoff set on 79 of 80. The joint fit read a width on 43 (54 %); the other 37 went to the sharp fit: on 36 sigma_Q fell to its bound (31 of them also ill-conditioned), and one joint fit was not made. sigma_Q median 4.44e-4 (quartiles 3.32e-4 to 6.36e-4) at 10 keV, an angle spread of 44 urad (33 to 63; the studies 37). The joint Qoff lies above the sharp one by +1.38e-4 at the median (quartiles +0.86e-4 to +2.62e-4; the studies +0.94e-4). R/R_F with the smeared R_F was smoother through the edge on 43 of 43.
- **Decision:** adopt 10df4b35

private: 1 passed on 10df4b3 (the PC runner, run 50875676470 of LSS_Reader2-private's real-data workflow) and on
40c4428 (run 50878076812, the same numbers, with the refusals named). The
numbers are the test's own summary: derived, with no file, scan or date (docs/PRIVACY.md). No figure: the runner
returns numbers only.

The width is read on fewer edges than the studies' 86 %: this set holds every private file, older and released runs
included, where the studies kept the 0.04 mm edges of the main runs. The first run of the test (50873999023, at
4ce131b) stopped on 29 exceptions it could not place; this one counts the reader's refusals apart from the fits.
