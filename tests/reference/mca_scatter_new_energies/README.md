# Real excitation-scatter blanks at new beam energies

Six real MCA spectra of excitation scatter with no sample fluorescence of their own, at beam energies the 13
blanks of `../mca_scatter/` (6.1, 9.2 and 10 keV) lack: 7.243, 18.3, 20 and 20.2505 keV. They are a set of their
own: no tool that iterates over `../mca_scatter/` reads them, so no committed result changes. A tool that wants
them names this folder (e.g. `tests/tools/xrf_blanks.load_blank`).

**Released** by the owner on 2026-12-01: "Spectra with no fluorescence can be in the repo". All six are released,
the two at 7.24 keV with their small trace lines of elements included. Nothing else about their source is public.

| Blank | Beam (keV) | Kind | Real time (s) | Live time (s) | Counts | Tier |
|---|---|---|---|---|---|---|
| E7.24-a | 7.243 | a single count | 2 (the preset; doubtful) | not recorded | 1.18e7 | trace (Mn), not clean |
| E7.24-b | 7.243 | a single count | 10 | 9.47319 | 8.74e6 | line (K, Cr, Mn), not clean |
| E18.3-a | 18.3 | sum over a scan (16 spectra) | 240 | 238.1016 | 2.73e7 | clean |
| E20-a | 20 | sum over a scan (2 spectra) | 20 | 19.71491 | 4.14e6 | clean |
| E20-b | 20 | sum over a scan (2 spectra) | 300 | 295.594 | 6.39e7 | clean |
| E20.25-a | 20.2505 | a single count | 30 (the preset) | not recorded | 3.91e6 | clean |

- **Readout:** all six are readout `B` (one element of a seven-element detector). Counts are raw counts per channel.
- **Times:** the sums of each file's `#@CTIME` fields. On E7.24-a and E20.25-a the file gives the preset as both
  the real and the live time, so their live time is left as not recorded.
- **Energy column:** calibrated so that the scatter model's elastic line (its centroid, tails included) sits at the
  beam energy. The top of the measured elastic peak then sits 9–16 eV below it (`elastic_top_offset_eV`). The
  calibration offsets are in `quantities.csv`.
- **Tier:** *clean* when the scatter fit sees no element line at 5 sigma (Ar K from air allowed). *trace* when every
  line seen is below 1e-3 of the elastic. *line* when one reaches 1e-3. Trace and line blanks are not clean.

The format is that of `../mca_scatter/`: `#` header lines (`beam_keV`, `readout`, `kind`, `gain_keV_per_channel`,
`real_time_s`, `live_time_s`, `energy`), then `energy_keV,counts`. Beside the spectra:

- `blanks.csv`: the manifest (beam, readout, the lines to inject on each, tune or held-out half, clean).
- `scatter_fits.csv`: the scatter and detector model fitted to each blank (`tests/tools/mca_scatter.ScatterModel`),
  in the columns of `docs/studies/mca_scatter/scatter_fits.csv` plus `kind` and `tier`.
- `quantities.csv`: long-form quantities with their method, `n_spectra` and evidence (measured, read, not recorded).

**The scatter fits are poor at 18–20 keV** (Pearson χ²/dof 6.5–89: 27 on E18.3-a, 6.5 on E20-a, 89 on E20-b, 14 on
E20.25-a). The model leaves real structure in the residual, and the fit's own flag fails on E20-b and E20.25-a. The
residual under Y K on E18.3-a is −11 %, and under Br K on E20.25-a +8 %. So a detector response taken from these
fits is less well measured than on the 6.1–10 keV blanks. The details, figures and a run on these blanks are in the
new-energy-blanks study of xrf-fitbench.

The files are byte-identical to that study's set. `tests/test_mca_scatter_new_energies.py` checks them.
