# Peak threshold: a first look (2026-01-10)

- **Question:** how many sigma above the background should a peak be to count as found?
- **What was run:** 5000 simulated spectra with and without a weak peak (tests/tools/threshold_sim.py at a1b2c3d).
- **Found:** at 3.5 sigma the false-alarm rate is 0.2 % and the detection rate 81 % for a 5-sigma peak; at 3.0 sigma, 1.4 % and 90 %.
- **How it is known:** a run on simulated spectra only.
