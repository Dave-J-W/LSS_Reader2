---
after: s01, s02
date: 2026-12-21
who: perf session
question: On the owner's own edges, does the Qres and Qoff joint fit set Qoff without raising, read a width where it can, agree with the earlier studies, and does R_F with resolution smooth R/R_F there?
baby step: Run tests/test_private_qoff_joint.py on the PC runner (rule 16): up to 150 edges spread over every private SPEC file, the first scan of each reflectivity series that crosses the edge, each fitted both ways.
data: real
figures:
found: 282 files, 150 edges tried, 80 reduced (the other 70 raised a ValueError in `Experiment.reflectivity`, before any fit; that run counted types only, so the test now names each refusal's kind by a fixed phrase). No fit raised; Qoff set on 79 of 80. The joint fit read a width on 43 (54 %); the rest went to the sharp fit, flagged sigma_q at its bound (36) or ill-conditioned (31). sigma_Q median 4.44e-4 (quartiles 3.32e-4 to 6.36e-4) at 10 keV, an angle spread of 44 urad (33 to 63; the studies 37). The joint Qoff lies above the sharp one by +1.38e-4 at the median (quartiles +0.86e-4 to +2.62e-4; the studies +0.94e-4). R/R_F with the smeared R_F was smoother through the edge on 43 of 43.
decision: adopt 10df4b35
fork: no
---
private: 1 passed on 10df4b3 (the PC runner, run 50875676470 of LSS_Reader2-private's real-data workflow). The
numbers are the test's own summary: derived, with no file, scan or date (docs/PRIVACY.md). No figure: the runner
returns numbers only.

The width is read on fewer edges than the studies' 86 %: this set holds every private file, older and released runs
included, where the studies kept the 0.04 mm edges of the main runs. The first run of the test (50873999023, at
4ce131b) stopped on 29 exceptions it could not place; this one counts the reader's refusals apart from the fits.
