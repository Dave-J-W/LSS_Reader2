# PILATUS3: a full counter reads below Count_cutoff wherever the flat field is under 1

- **Date, who:** 2026-12-03, Detectors session (#389, #388, #393)
- **Answer:**
  - A full counter is stored as round(q · (Count_cutoff − 1)). Where FF < 1 that is below Count_cutoff, so a
    fixed threshold misses it.
  - The reader tests c = round(value / FF) ≥ Count_cutoff − 2 instead (`pilatus3.saturated`,
    `pixel_uncertainty`).
  - Such a pixel's value is a lower bound. The cue marks it (#389), and a reflectivity point whose box holds
    one is left out by default (#388).
- **How it is known:**
  - Measured: 8,560 of 8,560 clamped pixels caught.
  - Tests `tests/test_pilatus3.py`, `tests/test_synthetic_camserver.py::test_a_full_counter_is_flagged_and_cued`.
