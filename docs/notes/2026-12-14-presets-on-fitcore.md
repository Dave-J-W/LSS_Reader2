# MCA presets on fitcore.presets: every part fitted as asked

- **Date, who:** 2026-12-14, gui man.
  - #636 is the task that puts the MCA fit's options into presets. Its spec is gidder's, with the owner's answers
    of 2026-12-13 (a preset governs the sum fit too; the default is rung 3 + 4). Its 2026-12-13 note
    (`2026-12-13-mca-fit-presets.md`) records the reader's stand-in, which left some parts out.
  - #649 is gidder's pull request that synced fitbench's presets (`lss_core.fitcore.presets`, components C1 and C1b
    of #636) into the reader.
- **Answer:** the reader's MCA fits now take their options from `fitcore.presets.to_options`.
  - `lss_core.mcapresets` stays the reader's facade (the user presets, the labels, `from_legacy`, `same`,
    `summary`); its schema and `validate` are fitcore's.
  - The sum fit gets the preset's background terms as they are (`peaks.FitOptions.terms`; None for a whole
    polynomial order, so the default fits bit for bit as before).
  - The per-element fit gets the preset whole (`{'preset': p}`), and `mcaelements_fit.preset_options` builds its
    `ElementsOptions` with `to_options`, behind the reader's own gate on the held scatter (`line_model`, rule 16).
  - So a free tail or step, a tail without a step, a single scatter part, other lines 'none' and any set of terms
    are fitted as ticked.
  - The rate blur is not fitted from the window or the Experiment layout, whatever law the preset names: no input
    count rates reach the per-element fit from them yet, and no rate law ships (`fitcore.presets.DETECTORS` is
    empty). `mcapresets.support` makes it wait, and the scatter is held without it. A script that passes the rates
    and a law reaches fitcore's rate blur.
  - The command and the per-element record name each per-element part that differs from the preset's built-in
    (`mcapresets.edits`), so an edited built-in does not read as the built-in.
  - The window's sync (`mcaPresetSync`) compares the sum's terms too, so terms set elsewhere (a script, a restored
    workbook) are taken and never put back to the preset's old ones.
- **How it is known:**
  - tests: `tests/test_mcapresets.py`, `tests/test_mcaelements_fit.py` (the default preset's options equal the
    ones built before, field by field), `tests/test_fitlines_window.py` (the goldens pass unregenerated),
    `tests/test_gui_mca_presets.py` (the panel, the fit job's preset, the sync), `tests/test_expgui_fluo.py` (the
    Experiment layout's per-element fit gets the preset);
  - real data (rule 16): `tests/test_private_mca_elements.py::test_every_preset_fits_the_real_scans_and_the_default_is_bit_for_bit`,
    run on the owner's PC on the private seven-element scans (derived results only): every built-in preset, and one
    with the tail free and only the elastic scatter held, fits all seven elements at three real points with finite
    areas and errors and never refuses; the default preset's areas equal, bit for bit, those of the options the
    reader gave before presets. The private per-element tests: 10 passed.
- **Numbers that changed:** only for a non-default preset with a part that was left out; the
  `docs/OUTPUT_DECISIONS.md` row of 2026-12-14 ("MCA presets: every part fitted as asked").
