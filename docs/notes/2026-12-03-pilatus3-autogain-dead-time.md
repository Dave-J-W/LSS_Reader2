# PILATUS3 200K: under autogain the dead time falls from 377 ns at 3.62 keV to 219 ns at 4.5 keV

- **Date, who:** 2026-12-03, Detectors session (#393)
- **Answer:**
  - Vrf: −0.069, −0.085, −0.093 and −0.121 at thresholds of 3.62, 3.90, 4.02 and 4.50 keV (T/E 0.50, 0.50,
    0.50, 0.45).
  - Low-rate dead time: 377, 296, 255 and 219 ns. Loss at 1×10⁵ cps: 3.8, 3.0, 2.6 and 2.2 %.
  - Extrapolated (INFERRED): about 130 ns at 5.0 keV, about 65 ns at 6.0 keV.
  - A higher threshold costs counts to charge sharing. The 4.5 keV choice was made on artefact grounds.
- **How it is known:**
  - Measured: Vrf from the headers' Count_cutoff.
  - Derived: the dead time from DECTRIS's tables, by `tests/tools/pilatus3_figures.py` (figure B and
    `numbers.json` of `docs/studies/pilatus3_detector/`).
