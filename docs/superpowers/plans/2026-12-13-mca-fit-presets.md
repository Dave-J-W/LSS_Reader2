# MCA fit presets (#636, the GUI's half) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the MCA tab's "Fit options" becomes a preset panel. This is #636, the owner's spec of 2026-12-13, written
by gidder. The panel has:
- a drop-down of presets: six built-ins, then the user's own;
- every option of the preset below it, in three collapsible groups (`sum`, `line`, `background`);
- "Save preset…", "Rename…" and "Delete preset";
- a "(modified)" mark, and a question before unsaved changes are lost.

Every fit records the preset it used, in full. The compare view (#636 §4) comes after gidder's fitcore presets are
synced, in a later plan.

**Spec:** GitHub issue #636 (Dave-J-W/LSS_Reader2), "MCA fit options as presets". Its comments are binding too:
- gidder's 2026-12-13 20:49 comment, with the owner's answers to §6;
- gidder's 20:53 comment, fitcore's proposed names.

`gh issue view 636 -R Dave-J-W/LSS_Reader2 --comments` reads them.

**The owner's answers (§6, 2026-12-13):**
- A preset governs the sum fit too.
- User presets are saved per user, in the preferences.
- The compare view replaces Alternative fits (later plan).
- The release default is built-in `tail-scatter` (rung 3+4), falling back to rung 3 with words when the scan has no
  beam or edge energy.
- Presets carry a `detector` choice for rung 5's shipped rate-law tables.

**Architecture:**
- **`lss_core/mcapresets.py`** (new, no Qt) is the GUI side's model of a preset. It provides:
  - the schema, as gidder's names have it;
  - a stand-in for `fitcore.presets` (`BUILT_IN`, `COMPONENTS`, `DETECTORS`, `DEFAULT`, `TODAY`) until the sync;
  - `support(preset)`: what the reader's vendored fitcore can fit today, and why not for the rest;
  - the conversion to the options the window already uses: `FitOptions`, the `mca_line_options` preference, and
    the per-element fit's `ElementsOptions` extras;
  - the conversion back, from the existing preferences;
  - the user presets' store: save, rename and delete, with name checks;
  - "modified" detection.
- When `lss_core.fitcore.presets` exists after the sync, the module takes `BUILT_IN`, `COMPONENTS`, `DETECTORS`,
  `DEFAULT` and `TODAY` from it. Only `support()` and the conversions change then.
- **The panel writes what the rest of the program already reads.** Those are `self.mcaFitOptions` and the
  preferences `mca_fit` and `mca_line_options`. It adds the preference `mca_preset`, the preset on show (a full
  dict), and `mca_presets`, the user's presets. So Fit lines, the Experiment layout (which copies the preferences
  at file open), the workbook and the recipes keep working unchanged.
- **The per-element fit's own options get a path from the window** for the first time:
  - the background source `own`/`scale`/`held`;
  - the pulls on centre and FWHM;
  - the FWHM bounds.

  They pass through `fitlines.elements_options` → `mcaelements_fit._split_options` → `ElementsOptions`. With the
  default preset they equal fitcore's defaults, so today's numbers are unchanged; a test proves it.
- **Nothing is fitted or computed in the GUI** (#636). fitcore is not edited (`lss_core/fitcore/` is vendored;
  `tests/test_fitcore_pin.py`).

**Tech Stack:**
- Python 3, PyQt5, numpy.
- pytest with the repo's fixtures `window`, `loaded` and `recorder` (`tests/conftest.py`).

## Global Constraints

- Run Python as `"$(git config lss.python)"`. Run tests from the repo root as
  `"$(git config lss.python)" -m pytest tests/<file> -n 4 -q`. Run only the tests of what you changed (AGENTS.md
  rule 14).
- **Privacy:** never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is
  public), `Y:\`, `Z:\`, `T:\`, a network drive, or a folder named `private`.
- Never write a local file path (anything like `C:\Users\...`) or a user or account name into any committed file,
  docstring, comment, test, MANUAL_NOTES entry or commit message: the repository is public.
- Never weaken a test (AGENTS.md rule 1). A changed number is either a bug or a deliberate change. **This plan
  changes no output number with the default preset.**
- Don't edit `lss_core/fitcore/` (vendored from xrf-fitbench; `tests/test_fitcore_pin.py` fails on an edit).
- Tooltips carry the why (rule 9). Labels stay short.
- GUI tests: assert `recorder.exceptions == []`. Messages go through `MainWindow.notify`. Dialogs are faked by the
  `recorder` fixture:
  - `QInputDialog.getText` is patched at `tests/conftest.py:371`;
  - `QMessageBox.question` returns `recorder.question` (`tests/conftest.py:304`).
- Stage files by name; never `git add -A`. End commits with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Never dispatch subagents from an implementer.
- Keep the existing objectNames of the MCA dialog's widgets. Tests find them by name:
  - `cutFitShapeComboBox`, `cutFitBackgroundComboBox`, `cutFitNumberSpinBox`, `cutFitMaxSpinBox`,
    `cutFitProminenceSpinBox`, `cutFitWindowSpinBox`, `cutFitFwhmSpinBox`, `cutFitRangeLineEdit`,
    `cutFitCentresLineEdit`, `cutFitFixCheckBox`;
  - `mcaFitWidthComboBox`, `mcaFitNoiseSpinBox`, `mcaFitEscapeComboBox`;
  - `mcaFitResultLabel`, `cutFitNowPushButton`, `cutFitSavePushButton`.

  The GID "Fit peaks" dialog (`buildCutFitDialog('cut')`) is not changed.

## The schema (gidder's proposed names, #636 2026-12-13 20:53; the stand-in follows them)

```python
SCHEMA_VERSION = 1
TERMS = ('constant', 'slope', 'curvature', 'cubic')
preset = {
  'meta': {'name': str, 'kind': 'built-in' | 'user', 'version': 1, 'fitcore': str, 'note': str},
  'sum': {'shape': 'gaussian'|'lorentzian'|'pseudo-voigt', 'terms': [subset of TERMS],
          'half_width_kev': float,      # FitOptions.window (0: automatic)
          'fixed_fwhm_kev': float,      # FitOptions.fwhm (0: fitted); GUI-side addition, proposed to gidder
          'width': 'auto'|'detector'|'sum', 'noise_kev': float, 'escape': 'none'|'strip'|'auto'|'fit',
          'n_peaks': int, 'max_peaks': int, 'min_prominence': float, 'fix_centres': bool},
  'line': {'tail': {'on': bool, 'held': bool}, 'step': {'on': bool, 'held': bool},
           'pull_centre_ev': float, 'pull_fwhm_ev': float, 'fwhm_bounds_kev': [lo, hi]},
  'background': {'source': 'own'|'scale'|'held', 'terms': [subset of TERMS],
                 'scatter': {'on': bool, 'elastic': bool, 'compton': bool, 'rate_blur': bool,
                             'detector': str|None, 'law_file': str|None, 'other_lines': 'family'|'none'}},
}
```

These are not in the preset. They come from the scan, or are typed for this fit:
- the line's centres (`FitOptions.centres`) and the fit range (`FitOptions.x_range`, the Range field);
- `scale_errors`;
- the Poisson or data weights (preference `mca_fit_data_weights`);
- the recommender switch (`mca_fit_recommended`).

They stay in the panel, in a group "This fit" below the preset's groups.

**Today's options as built-in `gauss` (`TODAY`).** These are the window's present defaults:
- `sum.shape` 'gaussian', `sum.terms` ['constant','slope','curvature'] (the window's default
  `FitOptions(background='quadratic', n_peaks=1)`, `lss_core/fitlines.py:32`).
- `half_width_kev` 0, `fixed_fwhm_kev` 0, `n_peaks` 1, `max_peaks` 3, `min_prominence` 5.0, `fix_centres` False.
- `width` 'auto', `noise_kev` 0.12, `escape` 'strip' (preference defaults, `lss_core/preferences.py:100`).
- `line.tail.on` False, `line.step.on` False.
- `pull_centre_ev` 15, `pull_fwhm_ev` 15, `fwhm_bounds_kev` [0.03, 0.5] (`ElementsOptions` defaults).
- `background.source` 'own', `background.terms` ['constant','slope'] (`elements.py`'s own straight background).
- `background.scatter.on` False.

The legacy polynomial names map to term sets this way:

| legacy name | term set |
|---|---|
| 'none' | [] |
| 'constant' | [c] |
| 'linear' | [c, s] |
| 'quadratic' | [c, s, q] |
| 'cubic' | [c, s, q, k] |

Here c, s, q and k are constant, slope, curvature and cubic.

**The six built-ins** take the ids, labels and order of gidder's comment and #636 §2:

| id | label | what changes from `gauss` |
|---|---|---|
| `gauss` | "Gaussian, straight background (today's fit)" | nothing |
| `gauss-step` | "Gaussian + step" | `line.step` on, held |
| `tail` | "Tail (Hypermet)" | tail on and step on, both held |
| `gauss-scatter` | "Gaussian, scatter held" | `background.scatter` on, with elastic, compton and other_lines 'family' |
| `tail-scatter` | "Tail, scatter held (default at the release)" | `tail` + `gauss-scatter` |
| `tail-scatter-rate` | "Tail, scatter held with the rate blur" | `tail-scatter` + `rate_blur` on, `detector` None |

Their tooltips are the stand-in's short text, ending "(stand-in text until fitbench's presets are synced)".

**What the reader can fit today (`support`)** returns `{component path: None or the reason it can't}`:
- The whole `sum` section can be fitted when `sum.terms` is one of the five legacy sets above. Any other set
  ("slope with no constant", "curvature alone") gets `WAITS`.
- `line.tail` and `line.step` can't when on: `WAITS`.
- `pull_*` and `fwhm_bounds_kev` can.
- `background.source` can.
- `background.terms` can only when the set is ['constant','slope'], or when the source is 'scale' or 'held' (those
  take the sum's background; the terms are then unused and say so). Else `WAITS`.
- `background.scatter` and everything under it: `WAITS` when on.

`WAITS = "waits for fitbench's presets (gidder's sync)"`.

`fittable(preset)` is True when every value of `support()` is None.
- **A preset that can't be fitted can still be chosen, edited and saved**, but "Fit now" and "Fit lines" fit with
  `TODAY`'s components where it can't.
- **The fit says so** in its words and its command text: "preset 'X' needs <reasons>; fitted as today's fit".
- This keeps the owner's rule that a fit never refuses.
- **The initial preset** (no preference `mca_preset`) is `DEFAULT` when fittable, else the user's earlier options
  converted (see Task 1, `from_legacy`), which is `TODAY` unless the user had changed them.

---

### Task 1: `lss_core/mcapresets.py` — the schema, built-ins, support, conversions and user store

**Files:**
- Create: `lss_core/mcapresets.py`
- Test: `tests/test_mcapresets.py`

**Interfaces (produces):**
```python
SCHEMA_VERSION: int = 1
TERMS: tuple
LEGACY_TERMS: dict          # 'none'|'constant'|'linear'|'quadratic'|'cubic' -> tuple of terms
WAITS: str
def source() -> module | None           # lss_core.fitcore.presets if importable, else None
BUILT_IN: list[dict]                    # six presets, each a full preset dict, meta.kind 'built-in', meta.id set
BUILT_IN_TIPS: dict[id, str]
DEFAULT: str = 'tail-scatter'; TODAY: str = 'gauss'
DETECTORS: tuple = ()                   # from fitcore after the sync
COMPONENTS: list[dict]                  # name (dotted path e.g. 'line.tail'), label, group ('sum'|'line'|'background'),
                                        # tooltip, params (list of dotted paths it owns), needs (list of words), parent
def built_in(id_or_label) -> dict | None   # a deep copy
def validate(preset) -> (dict, list[str])  # fills missing keys from TODAY, coerces types, clamps; words name each fix
def support(preset) -> dict[str, str|None]
def fittable(preset) -> bool
def same(a, b) -> bool                  # equal ignoring meta
def from_legacy(mca_fit: dict|None, line_options: dict|None) -> dict   # prefs -> preset (meta.name 'gauss' if same as TODAY)
def to_legacy(preset) -> (peaks.FitOptions-fields dict, line_options dict, elements_extra dict, words list)
    # FitOptions fields: shape, background (legacy name of sum.terms, or TODAY's when not legacy), n_peaks, max_peaks,
    #   min_prominence, window=half_width_kev, fwhm=fixed_fwhm_kev, fix_centres  (centres/x_range NOT touched)
    # line_options: {'width','noise_kev','strip_escape': fitlines.ESCAPES[escape]}
    # elements_extra: {'background': source, 'prior_kev': (pull_centre_ev/1000, pull_fwhm_ev/1000),
    #                  'fwhm_bounds': tuple(fwhm_bounds_kev)}
    # words: what could not be fitted and was fitted as TODAY's (from support)
def user_names(store: dict) -> list[str]           # A-Z, case-insensitive
def save_user(store, name, preset) -> (store, str|None)    # refuse '' / a built-in id or label (case-insensitive) with words;
                                                         # overwriting an existing user name is allowed (the GUI confirms first)
def rename_user(store, old, new) -> (store, str|None)
def delete_user(store, name) -> store
def label(preset, modified: bool) -> str   # 'Tail (Hypermet) (modified)'
def summary(preset) -> str                 # one line for the command text: "preset 'tail-scatter'" or "preset 'Mine' (user)"
def to_json(preset) -> str; def from_json(text) -> dict    # compact, sorted keys; from_json validates
```

- [ ] **Step 1: Write the failing tests.** They go in `tests/test_mcapresets.py`, fast, with no Qt.
  1. `test_today_reproduces_the_window_defaults`. `to_legacy(built_in('gauss'))` gives the following, and its
     `elements_extra` equals `ElementsOptions()`'s `background`, `prior_kev` and `fwhm_bounds` exactly:
     - FitOptions fields equal to `fitlines.DEFAULT_OPTIONS`'s (shape, background, n_peaks, max_peaks,
       min_prominence, window, fwhm, fix_centres);
     - line options equal to `fitlines.line_options({})`'s width, noise_kev and strip_escape.
  2. `test_from_legacy_round_trips_today_and_a_changed_option`:
     - default prefs → `same(p, built_in('gauss'))`;
     - `mca_fit={'background':'cubic','n_peaks':2}` → `sum.terms` has 4 terms, `n_peaks` 2, and
       `to_legacy` gives background 'cubic' back.
  3. `test_every_legacy_background_maps_both_ways`: for each `LEGACY_TERMS` name.
  4. `test_support`:
     - `gauss` is fittable;
     - `tail` gives `WAITS` on 'line.tail' and 'line.step';
     - `gauss-scatter` gives `WAITS` on 'background.scatter';
     - `sum.terms=['slope']` gives `WAITS` on 'sum.terms';
     - `background.source='held'` with terms ['curvature'] is fittable (the terms are unused).
  5. `test_unfittable_preset_falls_back_to_today_with_words`: `to_legacy(built_in('tail'))` gives `gauss`'s
     options and words naming the tail and the step.
  6. `test_validate_fills_and_coerces`:
     - a preset missing 'line' gets `TODAY`'s;
     - `n_peaks='2'` becomes 2;
     - an unknown term is dropped with words;
     - `fwhm_bounds_kev` [0.5, 0.03] is sorted.
  7. `test_user_store`:
     - save 'Mine' and 'apple', and `user_names` gives ['apple','Mine'];
     - saving as 'gauss' or as 'Tail (Hypermet)' is refused with words;
     - rename to an existing name is refused;
     - delete removes the preset;
     - saving to an existing user name overwrites it.
  8. `test_json_round_trip_and_label`:
     - `from_json(to_json(p))` is the same as `p`;
     - `label(built_in('tail'), True)` ends ' (modified)'.
  9. `test_components_cover_every_switch`: every dotted path that `support()` can name appears in some component's
     `params` or `name`. Every component has a non-empty tooltip and a group in ('sum','line','background').
- [ ] **Step 2:** Run the tests and see them fail (module missing).
- [ ] **Step 3:** Implement `lss_core/mcapresets.py`.
  - Module docstring: what a preset is (#636), the stand-in until the sync, and what `support` means.
  - Import `peaks` from `lss_core.fitcore` and `fitlines` lazily inside `to_legacy` (`fitlines` imports
    `procjob`), or take `ESCAPES` and `DEFAULT_OPTIONS` values from `lss_core.fitlines` at call time.
  - `source()` tries `from lss_core.fitcore import presets`, returning None on ImportError. When it returns a
    module, `BUILT_IN`, `COMPONENTS`, `DETECTORS`, `DEFAULT` and `TODAY` are read from it at import.
    - Keep that `if` small, and write one comment: "after the sync, support() and to_legacy() give way to
      fitcore.presets.validate/to_options".
    - Don't build the post-sync path further than that.
- [ ] **Step 4:** Run the tests and see them pass.
- [ ] **Step 5:** Commit: "MCA fit presets: the preset model, built-ins and user store (#636)". Its body has one
  sentence on #636 (rule 18: the spec of the MCA fit options as presets).

### Task 2: the per-element fit's options get a path from the window, unchanged by default

**Files:**
- Modify: `lss_core/fitlines.py` (`Plan`, `plan()`, `elements_options()` ~570, `elements_item` ~623,
  `elements_command` ~617)
- Modify: `lss_core/mcaelements_fit.py` (`_PER_ELEMENT` line 45, `_split_options` 104, the `ElementsOptions(...)`
  call ~279)
- Modify: `expgui/fluo.py` (`reset_file` ~253; the `fluo_job` call of `fitlines.elements_options`)
- Test: `tests/test_fitlines.py` (add), `tests/test_mcaelements_fit.py` (add, or create if absent)

**Interfaces:**
- Consumes: `mcapresets.to_legacy(preset)[2]`, the elements extras: `{'background','prior_kev','fwhm_bounds'}`.
- Produces:
  - `fitlines.plan(..., elements_extra=None)` keeps it on `Plan.elements_extra` (dict, default `{}`);
  - `fitlines.elements_options(plan, dt)` adds `**plan.elements_extra` to the dict it returns;
  - `mcaelements_fit._PER_ELEMENT` gains 'background', 'prior_kev' and 'fwhm_bounds', and those reach
    `ElementsOptions(...)` (only keys present; absent keys leave fitcore's defaults).

- [ ] **Step 1: Failing tests.**
  1. `test_elements_extra_reaches_elements_options`: monkeypatch `lss_core.fitcore.elements.fit_elements` to
     capture its `options`. Call `mcaelements_fit.fit_elements` on a tiny synthetic two-element series (build it
     like the existing tests of `mcaelements_fit` do; read them first), with `sum_result` given and options
     carrying `background='scale'`, `prior_kev=(0.02,0.02)`, `fwhm_bounds=(0.04,0.4)`. The captured
     `ElementsOptions` has them.
  2. `test_default_extras_change_nothing`: the same fit run twice, (a) with no extras and (b) with
     `to_legacy(built_in('gauss'))[2]`, gives identical `ElementsFit` numbers (areas, errors, centres) to the
     bit (`np.array_equal`).
  3. `test_plan_keeps_elements_extra`: `fitlines.plan(...)` with `elements_extra` set puts it on the plan, and
     `elements_options` merges it.
  4. `test_expgui_fluo_reads_the_preset_preference`: `reset_file` with prefs holding `mca_preset` (a preset with
     `background.source='held'`) puts the extras in its settings. The job passes them on (unit-level: check the
     settings dict and the `elements_options` result; no window).
- [ ] **Step 2:** Run and see them fail.
- [ ] **Step 3:** Implement.
  - `elements_item`'s settings and `elements_command` name the extras only when they differ from fitcore's
    defaults ("background: scale, pulls 20/20 eV, FWHM 40–400 eV").
  - The default text is unchanged.
- [ ] **Step 4:** Run `tests/test_fitlines.py`, `tests/test_mcaelements_fit.py` (and any test file matching
  `mcaelements` or `expgui_fluo` that is not private) and see them pass.
- [ ] **Step 5:** Commit: "MCA per-element fit: background source, pulls and FWHM bounds from the window's preset
  (#636)".

### Task 3: the preset panel replaces the MCA Fit options dialog

**Files:**
- Create: `views/mcapresetpanel.py`. Its `McaPresetPanel(QWidget)` holds the panel's widgets and logic; it doesn't
  import mainwindow.
- Modify: `mainwindow.py`:
  - `setupCutFit` ~12772 (initial preset);
  - `buildCutFitDialog` ~13982 (for which='mca', build the panel instead; 'cut' unchanged);
  - `showMcaFitOptions` ~16706;
  - `mcaFitLines` ~15651 (passes `elements_extra`);
  - `mcaLineOptions` ~3493 (unchanged; reads the preference).
- Modify: `lss_core/preferences.py` (defaults `mca_preset: None`, `mca_presets: {}`)
- Test: `tests/test_gui_mca_presets.py` (new)

**Interfaces:**
- Consumes: Task 1's module; Task 2's `fitlines.plan(..., elements_extra=)`.
- Produces:
  - `MainWindow.mcaPreset`: the dict on show.
  - `MainWindow.mcaPresetBase`: the id or user name it came from, plus its kind.
  - `MainWindow.mcaPresetApply(preset)`: sets `mcaPreset` and writes `self.mcaFitOptions` (keeping the present
    `centres` and `x_range`), the preferences `mca_fit`, `mca_line_options` and `mca_preset`, then refreshes the
    panel. It never fits.
  - `MainWindow.mcaPresetExtra()`: the `elements_extra` for `fitlines.plan`.
  - The panel's objectNames, which tests use:

    | objectName | what it is |
    |---|---|
    | `mcaPresetComboBox` | the preset drop-down |
    | `mcaPresetSavePushButton` | "Save preset…" |
    | `mcaPresetRenamePushButton` | "Rename…" |
    | `mcaPresetDeletePushButton` | "Delete preset" |
    | `mcaPresetSumGroup`, `mcaPresetLineGroup`, `mcaPresetBackgroundGroup`, `mcaPresetThisFitGroup` | the four groups |
    | `mcaPreset_<dotted path with _ for .>` | one per component control, e.g. `mcaPreset_line_tail_on`, `mcaPreset_line_tail_held`, `mcaPreset_background_scatter_elastic` |
    | `mcaPresetDetectorComboBox` | the rate law's detector |

**Layout, top to bottom:**
1. **The preset drop-down.**
   - The six built-ins come first, by label, in `BUILT_IN` order.
   - Then a separator (`insertSeparator`), then the user presets A–Z.
   - The current one shows " (modified)" when `not same(mcaPreset, its base)`.
   - Each item's tooltip is the built-in's tip, or a user preset's note.
2. **The buttons:** "Save preset…", "Rename…" and "Delete preset", in one row. Rename and Delete are enabled only
   when the base is a user preset.
3. **Group "Sum fit (Fit lines)".** It holds the existing widgets, with the same objectNames:
   - shape;
   - the background, kept as the legacy combo `cutFitBackgroundComboBox`, plus term ticks for the four terms
     (`mcaPreset_sum_terms_constant`, …). Ticking a set that matches a legacy name sets the combo; any other set
     shows the combo's extra item "custom terms" and greys it;
   - number, max and prominence of peaks;
   - window (half width), fixed FWHM, fix centres;
   - line width, detector noise, Si escapes.
4. **Group "Line (per-element fits)".**
   - Tail and step: a tick each, with a held/free combo beside it ("held: fitted on the sums, then held at each
     point" / "free at each point").
   - Pull on centre (eV) and pull on FWHM (eV).
   - FWHM bounds, low and high (eV in the tab's units, kept keV).
5. **Group "Background (per-element fits)".**
   - Source: own / scale / held.
   - The four term ticks.
   - Scatter held, a tick. Indented under it: elastic, Compton, rate blur, and the detector combo with
     `DETECTORS` (empty now: "no rate law ships yet").
   - Other lines: family / none.
6. **Group "This fit"** (not part of the preset):
   - range and centres (`cutFitRangeLineEdit`, `cutFitCentresLineEdit`);
   - the result label, "Fit now" and "Save to workbook", as today.

The groups are collapsible: a `QToolButton` arrow header with the content widget, expanded at first. The `line`
and `background` groups are collapsed when the file has one element only (`not self.mcaElementsViewOn()`).

**Behaviour:**
- **Greyed components.** `support()` greys each component it names. The tooltip is `WAITS`, or the missing input
  (#636 §1: "the scatter without the points' beam energies", "the rate blur without a rate law file").
  - Greyed means disabled.
  - A component that is on in a chosen built-in but greyed shows ticked and disabled, so the user sees what the
    preset holds.
  - Above the groups, a one-line label `mcaPresetFallbackLabel` reads "Fitted as today's fit until fitbench's
    presets are synced", with `support()`'s reasons in its tooltip. It is shown only when `not fittable`.
- **Edits.** Every control change builds the preset from the controls, then calls `mcaPresetApply`, which writes
  the preferences. This matches today's apply-on-change.
- **Choosing another preset with unsaved changes** asks first, with `QMessageBox.question`: "Discard the changes
  to '<label>'?". No restores the previous combo index, with signals blocked.
- **Save preset…** opens `QInputDialog.getText` for the name, prefilled with the base user name, or '' for a
  built-in.
  - A refused name (a built-in's) → `notify` with the words, and nothing is saved.
  - An existing user name → `QMessageBox.question` "Replace the preset '<name>'?"; No saves nothing.
  - The saved preset becomes the base, with `meta.kind` 'user' and `meta.name` the name.
  - It is written to the preference `mca_presets`.
- **Rename…** works like Save, with its own checks.
- **Delete preset** asks first ("Delete the preset '<name>'?"). Then the base becomes `TODAY`, applied.
- **Units.** Energies show in the tab's units (`mcaTabScale()`, eV or channels) and are kept in keV, as the old
  dialog's `refresh`/`apply` did (keep `fitlines.ENERGIES` handling for range, centres, window and fwhm).
  `refreshFields` stays an attribute of the panel and refreshes every control, including width, noise and escape
  (the old dialog didn't refresh those).
- **Initial preset** (`setupCutFit`):
  - preference `mca_preset` → `validate`;
  - else `DEFAULT` if fittable;
  - else `from_legacy(prefs['mca_fit'], prefs['mca_line_options'])`.
  - Then `self.mcaFitOptions` is built from it as before, through `mcaFitOptionsFromSaved` for the `mca_fit`
    preference's centres and range.
- **The workbook restore** (`applySetting` for 'mca_fit') keeps working. Restoring a workbook's `mca_fit` makes
  `mcaPreset = from_legacy(...)`, with the base kept and "(modified)" if it differs.
- **Tooltips** on every control (rule 9). The component tooltips come from `COMPONENTS`. The drop-down's tooltip
  says what a preset is and that the line and range come from the scan.

- [ ] **Step 1: Failing tests** in `tests/test_gui_mca_presets.py`. They use the `loaded` fixture or NX school's
  public MCA file, as `tests/test_gui_workbook.py::test_mca_fit_lines_and_save` does; read it first.
  1. `test_the_panel_lists_built_ins_then_user_presets`:
     - six built-ins, a separator, then user presets A–Z (set `w.prefs['mca_presets']` before building);
     - each built-in item has a tooltip.
  2. `test_today_is_shown_and_fits_as_before`:
     - with default prefs the drop-down shows `gauss` (DEFAULT is not fittable before the sync);
     - `w.mcaFitOptions` equals what it was before this change (`fitlines.DEFAULT_OPTIONS` fields);
     - "Fit now" runs with no exception, and its command text is today's apart from the preset words.
  3. `test_choosing_a_built_in_fills_the_controls_and_greys_what_waits`:
     - choose `tail`: `mcaPreset_line_tail_on` is checked and disabled, its tooltip contains `WAITS`;
     - `mcaPresetFallbackLabel` is visible;
     - `w.mcaFitOptions.background` is still 'quadratic'.
  4. `test_an_edit_marks_modified_and_writes_the_preferences`:
     - change `cutFitNumberSpinBox` to 2: the combo's text ends ' (modified)';
     - `w.prefs['mca_fit']['n_peaks'] == 2`;
     - `w.prefs['mca_preset']['sum']['n_peaks'] == 2`.
  5. `test_choosing_another_preset_with_changes_asks_first`:
     - `recorder.question=None` (No): the combo goes back and the edit is kept;
     - with Yes, the new preset is applied.
  6. `test_save_rename_delete`. Patch `QInputDialog.getText` per test with monkeypatch to return
     ('Mine', True), then:
     - Save: 'Mine' is in the combo after the separator and in `w.prefs['mca_presets']`;
     - saving as 'gauss' is refused through `recorder.messages`;
     - Rename to 'Yours' works;
     - Delete with Yes removes it and shows `gauss`.
  7. `test_term_ticks_and_the_legacy_combo_agree`:
     - untick curvature: the combo reads 'linear';
     - untick constant: "custom terms", greyed, and the sum terms tick shows `WAITS` in its tooltip.
  8. `test_the_per_element_extras_reach_the_fit`: set `background.source` to 'scale' in the panel, then
     monkeypatch `procjob.fit_elements_job` or `fitlines.elements_options` to capture the options; run Fit lines
     on a multi-element file if the public data has one, else check `w.mcaPresetExtra()` and the `fitlines.plan`
     call's `elements_extra` through a monkeypatched `fitlines.plan`.
  9. `test_the_panel_is_docked_and_shows_eV`: `showMcaFitOptions` docks it ('mcafit'), and the window field shows
     eV (×1000) as `test_gui_mca_fit_units` expects.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement. Keep `mainwindow.py`'s part small: build the panel, give it callbacks
  (`apply`, `notify`, `scale`, `unit`, `fitNow`, `saveToWorkbook`, `multiElement`) and hold it as
  `self.mcaFitDialog`.
- [ ] **Step 4:** Run `tests/test_gui_mca_presets.py`, `tests/test_gui_mca_fit_units.py`,
  `tests/test_gui_workbook.py`, `tests/test_gui_docks.py`, `tests/test_gui_peak_fit.py`,
  `tests/test_gui_preferences.py`, `tests/test_gui_mca_fit_recommended.py` and `tests/test_fitlines_window.py`.
  All pass. **No existing assertion may be loosened.** A test that pinned the old dialog's exact layout may be
  updated to the panel only where the old widget no longer exists, and the report must say so.
- [ ] **Step 5:** Commit: "MCA Fit options: the preset panel, with save, rename and delete (#636)".

### Task 4: every fit records its preset, in full

**Files:**
- Modify: `lss_core/fitlines.py`:
  - `outcome` ~324: the command text gains `, preset 'X'` (from `mcapresets.summary`), plus the fallback words
    when the preset was not fittable;
  - `Outcome.lines_fit` gains 'preset' (the dict);
  - `recipe_line` ~440: a comment line before the call, `# preset: <to_json>`, which `live.parse` ignores (ast
    drops comments);
  - `fluorescence_recipe` ~492;
  - `elements_item` ~623: settings gain 'preset'.
- Modify: `mainwindow.py`:
  - `mcaFitLines` passes the preset to `fitlines.plan` (new keyword `preset=None`, kept on `Plan.preset`);
  - `saveToWorkbook` ~14275 adds `wb.set_settings('mca_preset', {'json': to_json(self.mcaPreset)})`;
  - `RESTORED_SECTIONS` ~14878 gains 'mca_preset';
  - `applySetting` restores it, then calls `mcaPresetApply`;
  - the `_flu.txt` export (~4177) writes a second header line `#preset: <to_json>` after the command line.
- Modify: `lss_core/fitcore` — NOT. `save_flu` writes the command; the window's writer adds the line. Check
  `fluorescence.save_flu`'s caller in `lss_core/experiment.py` (`FluorescenceResult.header()` ~410) and add the
  preset line there too, when `lines_fit` has one, so the scripted export matches the window.
- Modify: `expgui/fluo.py`: the job passes `preset=st['preset']` to `fitlines.plan`.
- Test: `tests/test_gui_mca_presets.py` (add), `tests/test_fitlines.py` (add), `tests/test_live_mca_lines.py`
  (add one)

- [ ] **Step 1: Failing tests.**
  1. `test_the_command_names_the_preset`: after Fit now with `gauss`, `w.command` contains "preset 'gauss'".
     After choosing `tail`, it contains the fallback words.
  2. `test_the_recipe_carries_the_preset_and_still_remakes`:
     - the saved recipe text contains '# preset: {';
     - `live.parse(recipe)` succeeds;
     - `live.remake` gives the same areas as the window's fit (reuse `test_live_mca_lines`' pattern).
  3. `test_a_result_remakes_after_its_preset_is_deleted`: save a user preset, fit, save to the workbook, delete the
     preset, then remake from the workbook's recipe: same numbers.
  4. `test_the_workbook_keeps_and_restores_the_preset`:
     - `read_settings(...)['mca_preset']['json']` parses to `w.mcaPreset`;
     - change the panel, then restore the workbook settings: the preset comes back.
  5. `test_flu_header_has_the_preset_line`: export `_flu.txt` to `tmp_path` (set `w.directory`). Its second line
     starts `#preset: {` and parses with `from_json`.
  6. `test_elements_item_settings_carry_the_preset`: unit-level on `fitlines.elements_item`.
- [ ] **Step 2:** Run and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the files above plus `tests/test_gui_export_save.py`, `tests/test_gui_export_names.py`,
  `tests/test_live_mca_lines.py`, `tests/test_xfntr.py` and `tests/test_mca_xeray.py`. All pass.
  - A golden or reference file that pins the `_flu.txt` header or command text exactly may need the new line.
  - If so, regenerate it only by its documented switch, and report which file and why. That's a deliberate
    change of output text, not of numbers.
- [ ] **Step 5:** Commit: "MCA fits record their preset: command, recipe, workbook, _flu.txt (#636)".

### Task 5: docs

**Files:** `docs/MANUAL_NOTES.md`, `docs/OUTPUT_DECISIONS.md`, `docs/notes/2026-12-13-mca-fit-presets.md` (new),
`docs/SCRIPTING.md` (if it documents `fit_lines` or the recipe).

- [ ] **MANUAL_NOTES:** one entry per control group:
  - the drop-down and its "(modified)" mark;
  - Save, Rename and Delete;
  - the greyed components and why;
  - the fallback label;
  - "This fit"'s fields.
- [ ] **OUTPUT_DECISIONS row:**
  - Numbers are unchanged with the default preset (tested by Task 2's identity test).
  - The `_flu.txt` gains a `#preset:` header line, and the command text gains the preset's name: a change of text,
    not of numbers.
  - The release default `tail-scatter` (the owner, 2026-12-13, #636) applies only once fitcore's presets are
    synced; until then the default shown is today's fit.
- [ ] **Note:** what a preset is in the reader, the stand-in until the sync, and the mapping of today's options.
  Say how it is known: tests.
- [ ] Commit: "MCA fit presets: manual notes, output decision, note (#636)".

### Task 6 (controller only): public and private checks, then push

- [ ] Slow: `-m slow -k "mca or flu or fluorescence"`, so the pull request can say `slow: N passed on <sha>`.
- [ ] Private, run by the controller only, on the owner's data:
  - `tests/test_private_mca_elements.py` and `tests/test_private_expgui_fluo.py`;
  - plus one manual check: the default preset's Fit lines on a real run gives the same areas as `origin/main`'s
    window. Run the same series before and after, and compare the areas to the bit.
  - The owner allowed reading c51 directly until 2027-02-20.
- [ ] The scan gate on HEAD and on the squash; `gh run list` first; push to `claude/gui`; pull request with
  auto-merge. Its body says `private: N passed on <sha>`.
