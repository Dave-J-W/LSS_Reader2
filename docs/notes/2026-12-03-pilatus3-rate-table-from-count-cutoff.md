# PILATUS3: the header's Count_cutoff identifies the rate table and the autogain Vrf

- **Date, who:** 2026-12-03, Detectors session (#387, #393)
- **Answer:**
  - Count_cutoff = T · inc_LUT(1048575 / T), with the table interpolated bilinearly in Vrf and T/E between
    DECTRIS's files.
  - Solving for Vrf from one header gives the frame's table: −0.121 at T/E 0.45 for the 200K's 4.5 keV
    frames, the same at every exposure time (`pilatus3.identify_table`).
- **How it is known:**
  - Measured: the model reproduces the headers' cutoffs to +0.8 to +3.7 counts at 0.5–10 s.
  - Test `tests/test_pilatus3.py`, `tests/test_synthetic_camserver.py::test_header_cutoffs_are_camservers_and_identify_the_table`.
  - Not established: why the header shows one count more than the clamp (1,074,509 against 1,074,508 at
    10 s).
