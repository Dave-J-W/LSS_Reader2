---
after: s05, s06
date: 2026-12-22
who: perf session
question: On the owner's runs, does the run's median come out in the beamline's range with the studies' spread between a run's edges, as the window works it out?
baby step: Run tests/test_private_qoff_joint.py::test_the_run_median_on_the_owners_runs on the PC runner (rule 16) at ccce13c: Experiment.qres_run on 24 of the owner's runs (SPEC files with 4 edges or more), spread evenly over them.
data: real
figures:
found: 130 of 282 files hold 4 edges or more; the 24 tried were worked out without raising. Of their 760 edges, 222 read a width, 217 read none (refused), 320 have no frames on the PC and 1 could not be fitted. 9 runs read 4 widths or more, all at 10 keV. Their medians: 4.53e-4 at the median (quartiles 4.27 to 4.85e-4), an angle spread of 45 urad (42 to 48), the studies' range for eight of them, from 3.6 to 5.7e-4. But one run's median is 5.0e-5, below the studies' floor of 1e-4, where a width cannot be told from 0: the case card s06 warned of, on real data. The spread between a run's edges, (Q3 - Q1)/median, is 0.12 at the median (quartiles 0.09 to 0.52). The test failed on that run (each run's median above 1.5e-4).
decision: adopt a floor for the run's median: a width read below 1e-4 (qres_run.FLOOR, the studies' floor) is counted as below the floor and left out, like a refused one. Only the run's median changes; the curve's own σ_Q and the Qoff set by the joint fit keep the fit's own refusals until the owner answers the TO-CONSIDER on #864. Rerun on the PC runner with the floor (s08).
fork: no
---
private: 1 passed, 1 failed on ccce13c (the PC runner, run 50974580431 of LSS_Reader2-private's real-data workflow:
test_qoff_and_the_resolution_on_the_owners_edges passed, test_the_run_median_on_the_owners_runs failed on the one
run). Derived numbers only, from the test's own summary: no file, scan or date (docs/PRIVACY.md). No figure: the
runner returns numbers only.

The test is not loosened (rule 1): the median it caught is below the width the method can read, so the median is
what changes. Why that run's edges read so narrow (a better-collimated beam, another subphase whose Qc is not
water's, or edges sampled too coarsely to show their width) cannot be told from here; a local agent can look.
