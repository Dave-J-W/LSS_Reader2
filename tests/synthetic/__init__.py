"""Synthetic data with known truth, for tests and method comparisons.

GUI-free generators; how to use each one, its parameters, sources and
limits are in docs/SYNTHETIC_DATA.md. The older writers (SPEC files,
Pilatus TIFFs, MCA files and the small data sets the GUI tests use) stay
in ``tests/synth.py``, whose outputs must not change.

- ``xrr``: reflectivity of layered liquid interfaces (Fresnel, Parratt,
  Névot–Croce, kinematic master formula, resolution), presets for bare
  water, a DPPC monolayer and a thick film.
- ``xrr_scans``: the measurement in reduced form: scans split as measured,
  absorbers, monitors, counting statistics, deliberate faults; rows like
  the reader's ``per_scan`` with the true factors beside them.
- ``xrr_images``: the same scans as a SPEC file and Pilatus frames whose
  ROI sums reproduce the reduced rows exactly.
- ``gid_levels``: a legacy GID set with three Qz levels (P36, P37).
- ``gid_pinhole`` (2026-12-03, #398): GID Det_Th scans at 1-19 Qz levels on disk (SPEC file in the NX school
  header layout and Pilatus frames) in pinhole geometry, drawn from a stated truth T(2θ, β) through the reader's own
  geometry; ``GIDTruth.binned_map`` is what a perfect patch returns.
- ``beamtime`` (2026-12-03, #398): a whole synthetic beamtime in one folder (several SPEC files sharing
  ``pilatus/``, ``vortex/``, ``pilatus1m/``), sized ``small``, ``medium`` or ``large``, with a manifest of the
  ``Experiment`` calls that reduce each data set; ``cached(size)`` builds it once for benchmarks.
- ``growing``: a SPEC file and its images written in steps (live mode).
- ``mca``: MCA spectra of fluorescence lines with the beam's Rayleigh and
  Compton scatter, the detector's tails, shelves and Si escape peaks, every
  part kept apart (F90).
"""
