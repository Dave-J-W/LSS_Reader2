# MCA fit options as presets: what a preset is in the reader

- **Date, who:** 2026-12-13, gui man.
  - #636 is the owner's spec of the MCA fit options as presets. gidder wrote it; the owner answered its open questions
    the same day.
  - #632 is the ladder of line models: rung 1, a Gaussian; rung 3 + 4, the tail shape with the scatter peak held.
  - #640 made rung 3 + 4 the per-element default.
- **Answer:** a preset is every choice the MCA fit takes, except what comes from the scan. It is a JSON-able dict in
  four sections:
  - `sum`: Fit lines' options;
  - `line`: the per-element fit's tail and step, pulls and FWHM bounds;
  - `background`: the per-element fit's source, terms and scatter held;
  - `meta`.

  The names follow gidder's proposal for `fitcore.presets` (#636, 2026-12-13). Until fitbench's presets are synced,
  `lss_core.mcapresets` is the reader's stand-in. It holds:
  - the six built-ins;
  - `support()`, what the reader can fit today;
  - `to_legacy()`, which turns a preset into the options the program already used: `FitOptions`, the preference
    `mca_line_options`, and the per-element extras (background, pulls, bounds, shape, scatter).

  The panel writes those options, so Fit lines, the Experiment layout, the workbook and the recipes work as before.
  - The line model maps to #640's keys:
    - tail and step on and held → shape 'tail';
    - step alone → 'gstep';
    - neither → 'gauss';
    - the scatter with elastic, Compton and other lines 'family' → scatter 'model'.
  - Every other part is left out of the fit, with words:
    - the rate blur;
    - a tail without a step;
    - a free shape;
    - a single scatter part;
    - other lines 'none'.
  - The background terms map to the polynomial names: none, constant, linear (constant + slope), quadratic, cubic.
- **How it is known:** tests.
  - `tests/test_mcapresets.py`: the model.
  - `tests/test_mcaelements_fit.py::test_default_extras_change_nothing`: the default preset's per-element fit is
    bit-identical to the fit with no preset.
  - `tests/test_gui_mca_presets.py`: the panel, including typing decimals.
  - `tests/test_fitlines_window.py`: the recorded command and recipe.
- **Open:**
  - When `fitcore.presets` arrives, `mcapresets.source()` takes its built-ins and components, and `support()` and
    `to_legacy()` give way to `fitcore.presets.validate` / `to_options`.
  - Comparing presets on a scan (#636 §4) comes after fitbench's `compare` is synced.
- **Final review, two rulings:**
  - The detector noise is the detector's, not the method's. Applying a preset (choosing, choosing again, deleting,
    back to saved, a workbook restore) never changes the window's noise or its `noise_set` flag, and `same()` ignores
    `sum.noise_kev`. Saving a preset still records the noise. Known by tests: `test_mcapresets.py::
    test_same_ignores_the_detector_noise`, `test_gui_mca_presets.py::test_a_chosen_preset_never_changes_the_detector_noise`.
  - Opening a file whose workbook holds a preset sets the window's attributes only and writes no preference (as
    `mca_fit` did before presets); the same preset reached two ways gives no change notice. Known by test:
    `test_gui_mca_presets.py::test_a_workbook_restore_writes_no_preference_and_no_notice_for_the_same_preset`.
