---
after: s02
date: 2026-12-22
who: perf session
owner: "Add per-run median" (2026-12-22, answering question 3 of #864: per scan, per series or per run)
question: Does the run's median (lss_core.qres_run: the Qres and Qoff joint fit on the first scan of every reflectivity series that crosses the edge, no bootstrap, the median of the widths read) give back the median of its edges' own widths?
baby step: 40 synthetic runs of 9 edges whose widths scatter ±15 % (log-normal) about 3.8e-4, the studies' within-run scatter, each sampled as the owner samples (steps of 0.001 from 0.013) with 0.3 % noise, through qres_run.run_resolution on a stand-in SPEC file.
data: synthetic
why synthetic: a real edge's own width is not known; only edges of known widths show whether the median gives them back
figures: figs/s05a-run-median-known-truth.png
found: 359 of 360 edges read a width; each edge's width read over its own has a median of 0.997. The run's median over the median of its edges' own widths is +0.8 % on average, SD 2.2 % over the 40 runs: a tenth of the ±15 % spread between a run's edges, which stays its honest uncertainty.
decision: adopt the run's median as built (lss_core.qres_run, the window's σQ label, the workbook's Settings section qres_run)
fork: no
---
Calculation only (make_figs.py s05). The fits are those the window makes for the curve on show, without the
bootstrap and outside the memo (`fresnel.fit_edge_resolution(..., bootstrap=0, memo=False)`), with the same
decision (`fresnel.qres_qoff_refusal`). The stand-in file's edges are reduced by nothing: they are the edges
themselves, so this checks the median and the fits, not the reduction (s07 runs the reduction on real files).
