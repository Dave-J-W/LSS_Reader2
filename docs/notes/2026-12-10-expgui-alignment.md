# The experiment layout: a shared base, a registry, and Alignment & beam functional

- **Date, who:** 2026-12-10, GUI manager (asked by the owner while doing #399: "every experiment of the layout
  functional, Alignment first"; "numbers only (FWHM, flatness, beam size), with no pass or fail verdict"; "Test on
  private data to cover more cases")
- **Answer:** part 1 of the plan is built.
  - **The base and the registry.** `expgui/base.py` holds what every experiment shares: the model's life cycle
    (open, select, reduce in a thread, drop a result of another file), the Input group with its series combo and
    scan selector, saving once into the workbook in the output folder, the reduce-on-show hook (`ensure`), the
    Compare page (`ComparePage`: the saved results of one kind, ticked, with a linear or log–log ratio over curves
    of the first ticked curve's columns only), and the figure and message helpers.
    `expgui/window.py` builds each experiment's pages from `EXPERIMENT_MODULES` (id to module, with `Model` and
    `PAGES`); an experiment without an entry, or a module that fails to load, stays a mock page, and the window
    title and the CLI text name the functional ones from the registry.
  - **The Alignment pages** (`expgui/align.py`, over `lss_core/alignment.py`): Raw data overlays any scans; Reduce
    & fit has the fits table, the sample-height scan's half-cut size, the beam's height and width, the data with
    each fit and its residuals, and g_l2, g_l3 and the absorber ratio (the Calculations menu's dialogs, with
    their lines); Dynamics makes the session's sample height with every "set sh 0" and Monc per second in a
    thread; Compare overlays the saved 'scan' curves with a linear ratio and their fitted centres. Every number is
    an `lss_core` call (`Experiment.curve(..., fit=True)`, `peaks.fit_super_gaussian`, `Experiment.beam_height`);
    nothing is fitted in `expgui/`. The Series list holds the routed series, then each of the file's own
    alignment scans; the selector picks any other.
  - **The absorber-ratio fix.** The dialog's fixed start stalled at source rates below about 1e8 and returned a
    wrong ratio without a warning; a second fit from a data-seeded start is kept when it is better, and a result
    that did not converge says so. Row "Absorber ratio: a second fit from a data-seeded start" in
    `docs/OUTPUT_DECISIONS.md` (2026-12-10).
  - **Reflectivity's recipes are exact.** A saved recipe now names every keyword that changes its result (the
    error model, `between_scans`, `foil_prior`, `output`, `step_error`, `saturated`) at the value used. Before,
    a recipe saved with the defaults was remade with the legacy error column and without the between-scan steps,
    so the remade errors were off (by 0.655 relative in the case measured). Only recipes saved from now on change;
    older ones keep their text and `lss_core.live` reads them as before.
  - **The between-scan box and the Errors text.** The box starts ticked, the joint patch's default since #520
    (`patching.DEFAULT_BETWEEN_SCANS`), and always passes its value, so unticked is `between_scans=False`.
    Before, unticked passed nothing and the reduction took the default (on) while the box showed off. The Errors
    combo's default entry, its tooltip and the provenance line name `errors.DEFAULT` (counting x 1.08 + X 0.135 %
    today) instead of a stale literal.
- **How it is known:**
  - tests `tests/test_expgui_align.py` (the model equals the script; g_l2 end to end on three incidences; the
    absorber ratio equals the core's fit; every page builds and draws in both hierarchies; Save keeps its
    recipe), `tests/test_expgui_refl.py` (recipes remade to 1e-12 relative, the between-scan box, the Errors
    text), `tests/test_alignment.py` (the absorber start);
  - `tests/test_private_expgui_align.py`, on the owner's private SPEC files: up to 3 alignment or height scans per
    file equal `Experiment.curve(..., fit=True)` (x, y, err, the fit's kind and centre, 1e-12 relative); where a
    file has height scans at two or more incidences, the model's g_l2 equals `alignment.fit_g_l2`; every page is
    drawn. It prints counts and indices only. **private: to be run by the controller** (not run by its author;
    `LSS_PRIVATE_EXPGUI_MAX_FILES` and `LSS_PRIVATE_EXPGUI_SEED` cap and sample the files).
- **Numbers that changed** (rule 1), each with its row in `docs/OUTPUT_DECISIONS.md` (2026-12-10):
  - the absorber ratio where the fixed start stalled;
  - a remade Reflectivity recipe: its error column was the legacy one (0.655 relative in dR on the dataset
    fixture), now the saved one; the saved data are unchanged;
  - Reflectivity with the between-scan box unticked: no step terms in its errors now, where before they stayed
    in. At the box's default the reduction is unchanged.
- **What is left:** parts 2 to 5 of the plan: Fluorescence, GID, GIXOS & diffuse and GISAXS are still mock pages,
  each to be built on the base and registered the way Alignment is; Reduce on arrival for real files is not built.
