# Six real scatter blanks at 7.24, 18.3, 20 and 20.25 keV are public (released 2026-12-01)

- **Date, who:** 2026-12-02, the local-data session on the owner's PC, on main man's request.
- **Release:** the owner, 2026-12-01: "Spectra with no fluorescence can be in the repo". By menu, all six went into
  both repositories, the two at 7.24 keV with their small trace lines included. The calibration offsets, the
  `#@CTIME` field name and the number of spectra summed are cleared too. Nothing else about their source is public.
- **What was added:** `tests/reference/mca_scatter_new_energies/`. It holds the six spectra (readout B; four clean,
  E7.24-a a trace, E7.24-b a line), their manifest `blanks.csv`, `scatter_fits.csv` and `quantities.csv`, and a
  `README.md`. The files are byte-identical to the new-energy-blanks set of xrf-fitbench.
- **Where, and why there:** a sibling folder, not `tests/reference/mca_scatter/`. Tools and tests iterate over that
  folder: `test_the_committed_blanks_are_exactly_the_owner_approved_ones` lists it, and the fitbench runner hashes
  it (`BLANK_DATA`) recursively. The toolbox catalogue also names it as an input. So a file there, even in a
  subfolder, would change those pins and cache keys. Here nothing reads the six unless it names the folder.
- **Caveat:** the scatter fits are poor at 18–20 keV (χ²/dof 6.5–89; the fit's flag fails on E20-b and E20.25-a).
  The folder's README has the numbers.
- **How it is known:** test `tests/test_mca_scatter_new_energies.py`. It checks that the files load with
  `mca_scatter.read_fixture` and `xrf_blanks.load_blank`, that ids are unique, and that headers hold no path, name
  or source date. It also checks the files against the tables: counts, gain, times, the elastic top to 0.1 eV.
- **Numbers that changed:** none (no `OUTPUT_DECISIONS` row).
