# 864-qoff-resolution: step cards

<!-- Drawn by cardfile.py (lss_toolbox.trail in LSS_Reader2) from the cards in this folder: edit the cards, not this file. -->

![The cards as a flowchart](flowchart.png)

**Checks:** 0 failed, 3 to note.

- note s04: no figure
- note s07: no figure
- note s08: no figure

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

## s05 · Does the run's median (lss_core.qres_run: the Qres and Qoff joint fit on the first scan of every reflectivity series that crosses the edge, no bootstrap, the median of the widths read) give back the median of its edges' own widths?

*2026-12-22 · perf session · data: synthetic (why: a real edge's own width is not known; only edges of known widths show whether the median gives them back) · after s02*

- **Smallest real check:** 40 synthetic runs of 9 edges whose widths scatter ±15 % (log-normal) about 3.8e-4, the studies' within-run scatter, each sampled as the owner samples (steps of 0.001 from 0.013) with 0.3 % noise, through qres_run.run_resolution on a stand-in SPEC file.
- **Found:** 359 of 360 edges read a width; each edge's width read over its own has a median of 0.997. The run's median over the median of its edges' own widths is +0.8 % on average, SD 2.2 % over the 40 runs: a tenth of the ±15 % spread between a run's edges, which stays its honest uncertainty.
- **Decision:** adopt the run's median as built (lss_core.qres_run, the window's σQ label, the workbook's Settings section qres_run)

![s05a-run-median-known-truth.png](figs/s05a-run-median-known-truth.png)

Calculation only (make_figs.py s05). The fits are those the window makes for the curve on show, without the
bootstrap and outside the memo (`fresnel.fit_edge_resolution(..., bootstrap=0, memo=False)`), with the same
decision (`fresnel.qres_qoff_refusal`). The stand-in file's edges are reduced by nothing: they are the edges
themselves, so this checks the median and the fits, not the reduction (s07 runs the reduction on real files).

## s06 · An edge whose fit reads no width is left out of the run's median. Do the joint fit's refusals (QRES_QOFF_REFUSED_BY) catch an edge that has no width, or one too narrow to read?

*2026-12-22 · perf session · data: synthetic (why: no real edge is known to be sharp or of a known small width; only such edges show what the refusals miss) · after s05*

- **Smallest real check:** The joint fit on 60 synthetic edges each with σ_Q 0 (sharp), 0.5e-4, 1e-4 and 2e-4, the owner's sampling, 0.3 % noise; count those not refused and the widths they read.
- **Found:** Only about half the sharp edges are refused (31 of 60, all with σ_Q at its bound; 26 also ill-conditioned). The other 29 read a width: median 4.4e-5, but one 3.6e-4, a typical real width. At 0.5e-4, 51 of 60 are read (median 6.1e-5, three near 3.4e-4). At 1e-4 and 2e-4 every edge is read, but the widths split in two groups, one near the truth and one near 2.5e-4 (a second minimum). The flag 'sigma_q at its bound' fires only below 1e-6, a hundred times under the studies' floor of 1e-4, below which a width cannot be told from 0.
- **Decision:** ask the owner whether a width read below the studies' floor (1e-4) should count as no width, and whether the fit should look for its second minimum; the run's median is kept as it is meanwhile (real edges are about 4e-4 wide, s07)

![s06a-sharp-edges-read.png](figs/s06a-sharp-edges-read.png)

Calculation only (make_figs.py s06). This bears on the curve's own σ_Q and on the Qoff set by the joint fit as much
as on the run's median: a run of truly sharp edges would give a median it should not, and one narrow edge can read
2.5 times its width. The beamline's real edges are about 4e-4 wide (the studies; s07), where the fit is right to
about 2 % (s05), so neither shows on them. Raised on #864 as a TO-CONSIDER for the owner.

## s07 · On the owner's runs, does the run's median come out in the beamline's range with the studies' spread between a run's edges, as the window works it out?

*2026-12-22 · perf session · data: real · after s05, s06*

- **Smallest real check:** Run tests/test_private_qoff_joint.py::test_the_run_median_on_the_owners_runs on the PC runner (rule 16) at ccce13c: Experiment.qres_run on 24 of the owner's runs (SPEC files with 4 edges or more), spread evenly over them.
- **Found:** 130 of 282 files hold 4 edges or more; the 24 tried were worked out without raising. Of their 760 edges, 222 read a width, 217 read none (refused), 320 have no frames on the PC and 1 could not be fitted. 9 runs read 4 widths or more, all at 10 keV. Their medians: 4.53e-4 at the median (quartiles 4.27 to 4.85e-4), an angle spread of 45 urad (42 to 48), the studies' range for eight of them, from 3.6 to 5.7e-4. But one run's median is 5.0e-5, below the studies' floor of 1e-4, where a width cannot be told from 0: the case card s06 warned of, on real data. The spread between a run's edges, (Q3 - Q1)/median, is 0.12 at the median (quartiles 0.09 to 0.52). The test failed on that run (each run's median above 1.5e-4).
- **Decision:** adopt a floor for the run's median: a width read below 1e-4 (qres_run.FLOOR, the studies' floor) is counted as below the floor and left out, like a refused one. Only the run's median changes; the curve's own σ_Q and the Qoff set by the joint fit keep the fit's own refusals until the owner answers the TO-CONSIDER on #864. Rerun on the PC runner with the floor (s08).

private: 1 passed, 1 failed on ccce13c (the PC runner, run 50974580431 of LSS_Reader2-private's real-data workflow:
test_qoff_and_the_resolution_on_the_owners_edges passed, test_the_run_median_on_the_owners_runs failed on the one
run). Derived numbers only, from the test's own summary: no file, scan or date (docs/PRIVACY.md). No figure: the
runner returns numbers only.

The test is not loosened (rule 1): the median it caught is below the width the method can read, so the median is
what changes. Why that run's edges read so narrow (a better-collimated beam, another subphase whose Qc is not
water's, or edges sampled too coarsely to show their width) cannot be told from here; a local agent can look.

## s08 · With the floor (a width read below 1e-4 left out of the run's median), are the owner's runs' medians all in the beamline's range, with the studies' spread between a run's edges?

*2026-12-22 · perf session · data: real · after s07*

- **Smallest real check:** The same private test on the PC runner at 73cf765 (the floor in), the same 24 runs.
- **Found:** 760 edges as before: 214 read a width, 217 read none, 8 read below the floor, 320 have no frames on the PC, 1 could not be fitted. The run s07 found at 5.0e-5 now has fewer than 4 widths, so no median. The 8 runs with 4 widths or more, all at 10 keV: medians 3.64 to 5.70e-4, 4.58e-4 at the median (quartiles 4.45 to 4.91e-4), an angle spread of 45 urad (44 to 48), against the studies' run medians of 2.8 to 5.4e-4 and their 37 urad. The spread between a run's edges, (Q3 - Q1)/median, is 0.11 at the median (quartiles 0.09 to 0.39): the studies' about ±15 %. The per-edge test gives the same numbers as at 10df4b3 (card s04).
- **Decision:** adopt 73cf7657 (the floor) with the run's median

private: 2 passed on 73cf765 (the PC runner, run 50976196335 of LSS_Reader2-private's real-data workflow). Derived
numbers only, from the tests' own summaries: no file, scan or date (docs/PRIVACY.md). No figure: the runner returns
numbers only.

The medians sit a little above the studies' (4.58 against 3.8 × 10⁻⁴ at the median) because this set holds every run,
older and released ones included, where the studies kept the 0.04 mm edges of the main runs; card s04 found the same
over single edges (4.44 × 10⁻⁴).
