# Fit lines failed on every spectrum of a real scan: the Fit options' centre went to the keV fit as eV

- **Date, who:** 2026-12-08, gidder. The owner, on the testing build: "Reader's fit fails on all points? I only see
  XeRay's results. Is this the best we can do right now?" (the Range 5000:5500 eV, nothing else changed from
  the default), then "Fix it completely".
- **What was found:** opening the SPEC file restored its workbook's Fit options (#145): a fixed centre of 8070 and
  a linear background. The Messages pane said so. 8070 was Cu Kα typed in eV, but the Fit options passed the typed
  number straight to the fit, which works in keV. Since the MCA tab went to eV (2026-12-01; only its Range field
  was converted), it was a line at 8070 keV. The series fit then refused every spectrum ("the line asked for
  (8070 keV) is outside the box"), and only XeRay, which fits the Range alone, gave numbers. With the centre
  cleared, the reader's fit gave all 150 spectra of that energy scan a number.
- **What changed** (`mainwindow.py`; `docs/OUTPUT_DECISIONS.md`, 2026-12-08; `docs/MANUAL_NOTES.md`):
  - The dialog shows and reads Centres, the energy range, Fixed FWHM and Window in the tab's units (eV, or channels
    with the calibration off), with the unit in the labels. The options stay in keV and are saved with `x_units`
    'keV'. The dialog refreshes when shown and after a workbook restore; before, it kept the values it was built
    with.
  - Options saved without `x_units` hold the number as typed. A value no line can have in keV is read as eV: a
    centre or range bound of 100 or more, a Fixed FWHM of 2 or more, a Window of 5 or more. A restore says so in
    the Messages pane, and its list of changes gives these energies in eV.
  - A line the Fit options name outside the range is left out of that fit, which finds the line in the range
    itself (the owner's "a fit never refuses"). The Messages pane names it in eV and says how to clear it; the
    options keep it.
- **How it is known:** reproduced headless on the real scan (private), with the build's code and the Range
  5000:5500 eV: 0 of 150 reader numbers with the restored centre, 150 of 150 without it. With this change and the
  same centre (8.07 keV, fixed): 150 of 150, and the Messages pane names the centre in eV. Tests in
  `tests/test_gui_mca_fit_units.py` (synthetic XFNTR spectra, a line at 6.40 keV) cover the dialog's units, a
  workbook centre saved in eV, the preferences read, and a line named outside the range.
- **Not changed:** fitcore's own refusal of a line asked for outside the box (scripts calling `fit_line_series`
  with such a centre still get no number; that is xrf-fitbench's). The channel axis: the fields then show
  channels, and an energy set on the energy axis is read as a channel number there, as the Range field is.
