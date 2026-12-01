# MCA channels from the file's first channel; the MCA tab in eV

- **Date, who:** 2026-12-01, GUI manager, asking the owner (#353)
- **Questions and answers:**
  - *Should the reader count channels from the file's first channel?*
    - SPEC writes `#@CHANN n first last reduction`, and the calibration counts from that first channel (0 in the
      files seen). The reader counted from 1, so every MCA energy was one channel high.
    - **Owner: "Yes, it sounds like you found a problem to fix."**
    - Done: `mcaread` reads `Par['FirstChannel']` and `fluorescence.first_channel` uses it. A file without
      `#@CHANN` counts from 1, as before.
    - The MCA scatter study's elastic line sat 4–51 eV high with the files' calibrations
      (`docs/studies/mca_scatter/summary.md` §6). That is the sign of this offset, though it is larger than one
      channel.
    - Not measured here: the size of the effect on a real line of known energy. A fit of the elastic with the
      detector's width and a Doppler-broadened Compton profile beside it would measure it. A fit of two Gaussians
      cannot: the Compton line is not a Gaussian.
  - *In what unit should the Range be typed?*
    - **Owner: "We prefer to type in a range in eV in reader."**
    - Asked whether that meant eV for every file or each file's own unit, the owner chose **eV for every file**, so the
      one kept Range means the same on every file.
    - The MCA tab draws every spectrum in eV: a keV calibration × 1000, or channels when "Calib=" is unticked and
      the calibration is 0, 1, 0.
    - The Range, the legacy Fit dialog's range and its results are in eV, and so are `_mca.txt` and the workbook
      spectra.
    - The core, the scripts and the window's recipes stay in keV (`MainWindow.mcaKeV`). So a window export and its
      script still match byte for byte.
- **How it is known:** tests `tests/test_mca_first_channel.py`, `tests/test_gui_mca_plots.py`; the window = script
  tests of `_flu.txt` (`test_fluorescence_absorber.py`, `test_gui_absfac_energy.py`).
- **Numbers that changed:** `OUTPUT_DECISIONS`, the rows of 2026-12-01 (the first channel, the tab in eV).
