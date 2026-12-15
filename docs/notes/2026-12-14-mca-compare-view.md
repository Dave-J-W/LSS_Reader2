# The MCA tab's Compare presets view, built against compare's interface before the sync

- **Date, who:** 2026-12-14, gui man (the compare view of #636 §4, the spec of the MCA fit options as presets)
- **Answer:** the MCA tab's "Alternative fits" sub-tab became "Compare presets": the presets ticked in a list are
  fitted on Fit lines' spectra by fitbench's `fitcore.presets.compare` (gidder's, settled on 2026-12-14), with a
  reference preset, and nine pages D1–D9 draw compare's numbers. Element checks gains a preset selector, and the
  experiment layout's Fluorescence page the same tab (tasks 5 and 6 of
  `docs/superpowers/plans/2026-12-14-mca-compare-view.md`, after this one). Compare is given Fit lines' own inputs
  (the plan rebuilt by the same call, Fit lines' window, the elements' series, dead-time factors and the beams behind
  the reader's gate on the held scatter), so a preset compared gives the numbers Fit lines would give with it,
  before the pile-up correction. The pile-up factors (#421, the pile-up correction of the Xspress3X) are not given:
  they scale every preset alike. Element checks' selector does apply them to the preset it reads, as Fit lines
  applies them to its own, since it sets the preset against Fit lines' corrected rows. The old path
  (`fit_candidates_series`, which never shipped) was removed with its tests replaced.
- **What waits:** until gidder's sync the view is off and says so. compare does not split the held scatter into
  elastic and Compton yet (D1 draws it as one), gives no sizing window (D7 draws the fit window), and no rate law
  ships (D6 draws no curve).
- **A choice made here:** D9's export is a saved result of kind 'preset compare', label 'Compare', not a "Compare"
  sheet: the workbook keeps seven sheets (the owner's limit, pinned by tests/test_workbook.py and tests/test_masks.py).
- **How it is known:** tests with a test double of compare (`tests/test_mcacompare.py`,
  `tests/test_views_mcacompare.py`, `tests/test_gui_mca_compare.py`, and `tests/test_expgui_fluo_compare.py` with
  task 6); the real compare is reading only until the sync, when `tests/test_mcacompare_real.py` and the private
  `tests/test_private_mca_compare.py` (rule 16) run.
- **Numbers that changed:** none (diagnostics; Fit lines is untouched).
