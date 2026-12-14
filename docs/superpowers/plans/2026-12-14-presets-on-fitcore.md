# MCA fit presets on fitcore.presets: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox
> (`- [ ]`) syntax.

**Goal:** The reader's MCA fits take their options from `lss_core.fitcore.presets.to_options` (#636's component C1
and C1b, synced into the reader by #649). Every part of a preset the reader left out ("fitted as today's") is then
fitted as asked:
- free shapes and a tail without a step;
- a single scatter part;
- 'other lines' none;
- any set of background terms;
- the rate blur, where a law is named.

The default preset still gives bit-for-bit the same numbers.

**Architecture:**
- `lss_core/mcapresets.py` stays the reader's facade: the user-preset store, the labels, `from_legacy`, `same`,
  `summary` and the window's names. Its schema, `validate` and the fit options come from `fitcore.presets`.
- `to_legacy` keeps its four-part return. The sum fit's fields now include `terms` (`peaks.FitOptions.terms`). The
  per-element part becomes `{'preset': <the validated preset>}`, and `mcaelements_fit.fit_elements` turns it into
  `ElementsOptions` with `presets.to_options`.
- The reader keeps its own gate on the held scatter (`mcaelements_fit.line_model`). The scatter is held only on a
  scan that crosses an edge whose line is in the window (AGENTS.md rule 16; the path without an edge is checked on
  synthetic scans only). So the reader passes `to_options` `beam_kev=None` where `line_model` says the scatter is not
  held, and `line_model`'s edge and family lines where it is.

**Spec:**
- #636's spec of the presets (gidder's; the owner's answers of 2026-12-13: "a preset governs the sum too", default
  rung 3 + 4);
- `docs/superpowers/specs/` has no file for #636: the issue's body and comments are the spec;
- the earlier plan, `docs/superpowers/plans/2026-12-13-mca-fit-presets.md`, records the stand-in.

## Global Constraints

- **Privacy:** never open, list or read anything under `sample_data/` (except `sample_data/NX_school`), `Y:\`, `Z:\`,
  `T:\`, a network drive, or a folder named `private`. Never run `tests/test_private_*` in a subagent.
- **The repository is public:** no local paths (like `C:\Users\...`) or account names in any committed file or
  commit message. The interpreter is `git config lss.python`.
- **Don't edit `lss_core/fitcore/`;** it is vendored (`tests/test_fitcore_pin.py`).
- **The default preset 'tail-scatter', and today's options carried by `from_legacy`, change no number.** The goldens
  in `tests/reference/fitlines_window/` must pass unregenerated. If one differs, stop and report which and why.
- **Never weaken a test.** An "as coded" assertion about a part that was left out and is now fitted changes
  deliberately; the report lists it with its before and after.
- **Rule 18:** every issue or pull request number named comes with a sentence.
- **Commits:** stage files by name. End each message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  No push, no branch switch, no stash, no reset. Don't dispatch subagents.
- **Tests:** `QT_QPA_PLATFORM=offscreen LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest <files> -q -n 4
  -p no:cacheprovider`; GUI tests assert `recorder.exceptions == []`.

## Read first

- `lss_core/fitcore/presets.py`: `validate`, `from_json`, `line_shape`, `to_options` (returns `PresetOptions(sum,
  elements, words)`), `describe`, `SCATTER_PARTS`, `ESCAPES`, `WIDTHS`.
- `lss_core/fitcore/peaks.py`: `FitOptions.terms` and `background_name(o)`.
- `lss_core/mcapresets.py`: the stand-in, with `support`, `fittable`, `to_legacy`, `from_legacy`, `summary`, and the
  `_src` binding near line 166.
- `lss_core/mcaelements_fit.py`: `_PER_ELEMENT`, `line_model`, `fit_elements`.
- `lss_core/fitlines.py`: `plan`, `elements_options`, `elements_extra_words`, `elements_command`, `elements_item`, and
  the command's "(left out: …)".
- `mainwindow.py`: `mcaPresetApply`, `mcaPresetSync`, `mcaPresetExtra`, `mcaUsedExtra`, `mcaFitOptionsDict`.
- `views/mcapresetpanel.py`: `refreshFields`, the greying from `support()`, the fallback label, and the custom-terms
  handling.
- `expgui/fluo.py`: about lines 255–270.

---

### Task 1: The core: facade, sum terms, per-element options from to_options

**Files:** `lss_core/mcapresets.py`, `lss_core/mcaelements_fit.py`, `lss_core/fitlines.py`; tests in
`tests/test_mcapresets.py`, `tests/test_mcaelements_fit.py`, `tests/test_fitlines.py`.

**Interfaces it produces:**
- `mcapresets.validate(p) -> (preset, words)`: `fitcore.presets.validate`, with the reader's wrapper kept only where
  the reader adds something. Compare the two: if fitcore's covers all the stand-in does (case-insensitive names,
  off-shape held normalisation, OverflowError), delegate wholly.
- `mcapresets.from_json(text)`: keeps the reader's contract (returns the preset, raises `ValueError` on text that is
  not a preset). It is built on fitcore's, which returns (preset, words) and never raises. "Not JSON" is detected
  from fitcore's words, or by `json.loads` first.
- `mcapresets.support(p) -> {component: (fittable, reason)}`. A part waits only where the reader can't give fitcore
  what it needs from the preset alone. Today that is the rate blur with no detector in `DETECTORS` and no
  `law_file`. Everything else is fittable. Scan-dependent limits (no beam energies, no edge crossed) are not preset
  waits: they come as the fit's notes. Keep the names `support`, `fittable` and `WAITS` for the panel.
- `mcapresets.to_legacy(p) -> (fit_fields, line_options, elements_extra, words)`:
  - `fit_fields` are `to_options(p).sum['options']`'s fields `shape, background, terms, n_peaks, max_peaks,
    min_prominence, window, fwhm, fix_centres`, with `terms` None for a whole polynomial order;
  - `line_options` is `{'width', 'noise_kev', 'strip_escape'}` as today;
  - `elements_extra` is `{'preset': validated p}`;
  - `words` is the preset-level waits from `support`.
- `mcaelements_fit._PER_ELEMENT` gains `'preset'`. When `extra` has a preset, `fit_elements` does six things:
  1. takes `shape, free = presets.line_shape(p['line'])`;
  2. sets `scatter = 'model' if p['background']['scatter']['on'] else 'none'`;
  3. runs the reader's `line_model(shape, scatter, beams, centre, window)` gate. `RUNG` gains `'gtail'` so its notes
     name the rung;
  4. calls `presets.to_options(p, fo, beam_kev=beam_kev if held else None, edge_kev=edge_kev, rates=…,
     scatter_lines=lines, dt_factors=…, shifts_kev=…)`, where `fo` is the line's FitOptions, as today;
  5. uses `.elements`, keeping the reader's `strip_escapes` mode as today;
  6. appends `to_options`' words to the notes.

  Without a preset, it fits as today. Keep `background`, `prior_kev`, `fwhm_bounds`, `shape` and `scatter` in
  `_PER_ELEMENT` for scripts that pass them.
- `fitlines.elements_extra_words(extra)` and `elements_command` name the preset's per-element options when they
  differ from fitcore's defaults, as today. With `{'preset': p}`, derive them from p (use `presets.describe(p)` or the
  same short words as before).
- `fitlines` command: ", preset '<name>'", then "(left out: …)" only from `support`'s waits.
- The sum fit: wherever the window builds its `FitOptions` from the preset's `fit_fields`, `terms` now reaches it.
  `fitlines.plan` passes `options` through unchanged. Check that `FitOptions(terms=…)` survives
  `mcaFitOptionsDict()` and the kept preference `mca_fit` (a JSON list comes back; fitcore takes a list or a tuple).

- [ ] **Step 1: Failing tests:**
  - (a) `to_legacy` of 'tail-scatter' and of `from_legacy(None, None)` gives `elements_extra == {'preset': …}`, and
    `fit_fields` with `terms` None.
  - (b) A preset with sum terms `['constant', 'curvature']` gives `fit_fields['terms'] == ('constant', 'curvature')`.
  - (c) In `fit_elements` on the synthetic seven-element scan (`tests/synthetic/elements_scan`), as
    `tests/test_mcaelements_fit.py` drives it:
    - a preset with the tail free reaches fitcore with `shape_free` set;
    - 'gtail', a tail without a step, reaches it as `shape='gtail'`;
    - a single scatter part reaches it as `scatter_parts=('elastic',)`.

    Capture the ElementsOptions with a monkeypatch of `elements.fit_elements`, as the file's tests already do.
  - (d) No beams: the scatter is not held, and the notes say so (as today).
  - (e) `support` makes only the rate blur wait, when no detector or law file is given.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the tests.** Run `tests/test_mcapresets.py`, `test_mcaelements_fit.py`, `test_fitlines.py`,
  `test_fitlines_window.py` (the goldens, unregenerated), `test_live_mca_lines.py` and `test_fitcore_pin.py`. All
  green.
- [ ] **Step 4: Commit:** "MCA presets on fitcore.presets: every part fitted as asked (#636)".

### Task 2: The window, the panel, the Experiment layout, docs

**Files:** `mainwindow.py`, `views/mcapresetpanel.py`, `views/mcapresettips.py`, `expgui/fluo.py`,
`tests/test_gui_mca_presets.py`, `tests/test_expgui_fluo.py`, `docs/MANUAL_NOTES.md`, `docs/OUTPUT_DECISIONS.md`,
`docs/notes/2026-12-14-presets-on-fitcore.md`.

- **The panel:**
  - the greying and the fallback label follow the new `support()`. Nothing is greyed for "waits for fitbench"
    except the rate blur without a law;
  - the "custom terms" background is fitted as typed: no "fitted as today's" words for it;
  - the tooltips (`views/mcapresettips.py`) drop "waits for fitbench's presets" where the part is fitted now. The
    rate blur's tooltip says no rate law ships yet, or names the law file.
- **`mainwindow.mcaPresetApply` / `mcaPresetSync`:**
  - `fit_fields` with `terms` reach `self.mcaFitOptions` (`dataclasses.replace`);
  - `mcaPresetSync`'s comparison includes `terms`;
  - `mcaPresetExtra` / `mcaUsedExtra` now return `{'preset': …}`.
- **`expgui/fluo.py`:** `extra = mcapresets.to_legacy(pre)[2]` is unchanged in form; check that the layout's
  per-element fit gets the preset.
- **Tests:**
  - choosing 'gauss-step' or a user preset with the tail free reaches the plan's `elements_extra['preset']`;
  - custom sum terms reach `mcaFitOptions.terms`;
  - the layout and the window record the same preset (keep the existing test).
- **Docs:**
  - `MANUAL_NOTES`: an entry "MCA presets: every part now fitted (2026-12-14, #636)".
  - `OUTPUT_DECISIONS`: one row, before → after, for a non-default preset with a part that was left out. Before:
    fitted as today's, with "(left out: …)". After: fitted as asked by fitcore.presets.to_options. The default is
    unchanged. Who decided: the owner (#636, "parts waiting for fitbench fitted once it lands") and gidder's C1/C1b.
  - The note says how it is known (tests; the controller's real-data run).
- [ ] **Step 1: Failing tests.** **Step 2: Implement.** **Step 3: Run** `test_gui_mca_presets.py`,
  `test_expgui_fluo.py`, `test_gui_mca_elements.py`, `test_gui_workbook.py`, `test_gui_mca_fit_units.py`,
  `test_preferences_kept.py` and Task 1's files. **Step 4: Commit.**

### Task 3 (controller only): real data, push

- **The private test:** add a test to `tests/test_private_mca_elements.py` (rule 16). On the private seven-element
  scans, every built-in preset (and one user-shaped preset with the tail free and a single scatter part) fits with
  finite areas and errors for every element, and never refuses. The default preset's areas equal origin/main's.
- **Runs:**
  - `-m slow -k "mca or flu or fluorescence"`;
  - the private tests (`LSS_BU_DIR`/`LSS_PRIVATE_DIR`; read-only). The time is about 25 minutes: run it between
    21:00 and 08:00, or ask first.
- **Push:** the scan gate on HEAD and the squash; `gh run list`; push `claude/gui`; the pull request with auto-merge,
  its body saying `slow: N passed on <sha>` and `private: N passed on <sha>`; report on #636.
