# MCA Fit setup sub-tab — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the MCA tab's Fit options panel with a "Fit setup" sub-tab and a Data strip, built from the presets'
`OPTIONS` table, with live spectra previews and a wide-range Background plot, as the owner approved on 2026-12-17.

**Architecture:**
- The fit code's preset table (`lss_core/fitcore/presets.py`, `OPTIONS`) is the single list of every choice. Each row
  knows its part, tier, which fit it acts on, and whether it can be pinned or taken from the file.
- The views build their controls from that table (`views/fitsetup*.py`, `views/mcadatastrip.py`) and never import
  `mainwindow`.
- Previews refit points in the worker processes (`lss_core.procpool`) through one module-level function, with a
  generation counter so that only the latest settings are drawn.

**Tech Stack:** Python 3, PyQt5, matplotlib (Qt5Agg), numpy/scipy, pytest + pytest-xdist, the reader's
`recorder`/`window` fixtures.

**Spec:** `docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md`. Read it first; this plan argues from it.

## Global Constraints

- One PR per task from the lane's own branch (`claude/local-data` for gidder, `claude/gui` for gui man), merged by
  itself once CI's `quick` is green (AGENTS.md "Where to commit").
- A PR that changes `lss_core/fitcore/` or adds an `OUTPUT_DECISIONS`/`COMPARISONS`/`UNCERTAINTY` row carries
  `card: sNN` or `card: none — <why>` (AGENTS.md rule 17, CI job `card`).
- Every added preset row changes every golden window text's `# preset:` line once. Run
  `pytest tests/test_fitlines_window.py tests/test_gid_script_window.py -n 4` before pushing such a PR, and say in the
  body that the golden change is deliberate.
- Tooltips: one short sentence via `views.addendumtip.tip(widget, short, key)`. The Addendum gets **one entry per
  part**, listing that part's controls (AGENTS.md rule 9; spec "Behaviour").
- GUI tests use the `recorder` fixture and assert `recorder.exceptions == []`. Run GUI tests with
  `LSS_TEST_SCREEN=portrait` once per task.
- No `processEvents()` inside a loop on the window's thread. Long work goes to `runInBackground` or
  `procpool.ordered_map` (AGENTS.md "Long work and threads").
- Results must not depend on the number of workers (invariant I48).
- 2.1.8 presets and recipes need not be read (owner, 2026-12-17).
- Before any change to `mainwindow.py`, announce it on #738 (AGENTS.md "Sessions and coordination").
- Stage files by name; run the scan gate before each push (AGENTS.md "Privacy").

---

## File structure

| File | Responsibility | Task |
|---|---|---|
| `lss_core/fitcore/presets.py` (modify) | `Option` gains `tab`, `tier`, `acts_on`, `filed`, `status`; new rows for every "row"-cost control | 1 |
| `lss_core/fitcore/pinned.py` (create) | from file / pinned values: `Pinned`, `resolve(row, value, file_facts)`, `misfit(row, value, file_facts)` | 2 |
| `lss_core/fitlines.py` (modify) | pass the new rows to `fit_line_series` and into recipe keywords (`FIT_LINES_KEYS`) | 1 |
| `lss_core/live.py` (modify) | remake from every recipe keyword, not the preset label | 1 |
| `lss_core/mcapresets.py` (modify) | `changed_rows(base, current)`, `changed_line(base, current)`, `model_line(resolved, notes)` | 4 |
| `views/mcadatastrip.py` (create) | the Data strip widget (element ticks, normalisation, calibration, MCA monitor rule, absorbers shown) | 3 |
| `views/fitsetupcontrols.py` (create) | one control factory per `Option.kind`, with greyed state and reason | 4 |
| `views/fitsetup.py` (create) | the Fit setup sub-tab: preset bar, model line, parts with Advanced folds, Fit lines button | 4, 5 |
| `lss_core/fitpreview.py` (create) | default points, `refit_point` (module level, picklable), `Generations`, the sum cache | 6 |
| `views/fitpreviews.py` (create) | the 1/2/4 preview panels, jog, ghost, components, debounce; the Background plot | 7, 9 |
| `lss_core/fitcore/background_pieces.py` (create) | every background piece of a fit evaluated over a wide range | 8 |
| `mainwindow.py` (modify, small) | insert the sub-tab and strip, index-free `mcaCheckShown`, write-through wiring, remove moved controls | 5 |
| `prefsdialog.py` (modify) | remove the moved preferences | 5 |
| tests (create) | `tests/test_presets_rows.py`, `tests/test_pinned.py`, `tests/test_mca_datastrip.py`, `tests/test_fitsetup_tab.py`, `tests/test_fitsetup_moves.py`, `tests/test_fitpreview_core.py`, `tests/test_fitpreview_views.py`, `tests/test_background_pieces.py` | each task |

---

### Task 1 (gidder, A1b): a row for every "row"-cost control, with part, tier and fit

**Files:**
- Modify: `lss_core/fitcore/presets.py:283-347` (PARTS, Option, _ROWS, OPTIONS), `presets.py:597` (`to_options`)
- Modify: `lss_core/fitlines.py:47` (`FIT_LINES_KEYS`), `fitlines.py:338` (`plan`), `fitlines.py:766` (`fluorescence_recipe`)
- Modify: `lss_core/live.py:286-290`
- Test: `tests/test_presets_rows.py`

**Interfaces:**
- Produces:
  - `presets.TABS: dict[str, str]`: the spec's parts in order: `'preset', 'target', 'family', 'window', 'inputs',
    'peaks', 'line', 'width', 'escape', 'scatter', 'background', 'corrections', 'statistics', 'checks', 'strip'`
    (`strip` is the Data strip).
  - `presets.Option` fields:
    - the existing `path kind default allowed part label`;
    - `tab` (key of TABS);
    - `tier` ('main' | 'advanced');
    - `acts_on` ('sum' | 'elements' | 'both' | 'check');
    - `filed` (bool: the row may be "from file" or pinned);
    - `status` (None, or a reason string when the row exists but can't act yet, e.g. 'engine: #739').
  - `presets.rows(tab=None, tier=None) -> tuple[Option, ...]`.

New rows (path, kind, tab, tier, acts_on, filed). Defaults are today's values from the surveys:

```
fit.code              choice ('reader',)                 preset   main     both      False
beside.pymca          choice ('off','series','each')     preset   main     sum       False
beside.pymca_snip_kev number (0.0, None) 0.15            preset   advanced sum       False
beside.pymca_lines    choice ('main','all')              preset   advanced sum       False
fit.legacy_dialog     flag  False                        preset   main     sum       False
family.mode           choice ('none','edge')             family   main     sum       False   # 'window' added by A2
window.mode           choice ('fixed',)                  window   main     both      True    # line± modes added by A2
window.range_kev      bounds None                        window   main     both      True
window.same_as_range  flag  True                         window   main     both      False
peaks.centres_kev     name  None                         peaks    main     both      True
width.from_run        flag  True                         width    advanced sum       False
line.free_share       flag  False                        line     advanced elements  False
line.free_length      flag  False                        line     advanced elements  False
line.free_step        flag  False                        line     advanced elements  False
line.pull_share       number (0.0, 1.0) 0.5              line     advanced elements  False
statistics.weights    choice ('poisson','data')          statistics main    sum      False
statistics.recommend  flag  False                        statistics main    sum      False
statistics.fallback   flag  True                         statistics advanced sum     False
statistics.limits     flag  True                         statistics advanced sum     False
statistics.scale_errors flag False                       statistics advanced both    False
corrections.pileup    choice ('auto','on','off')         corrections main  both      False
corrections.tau_us    number (0.0, 10.0) 0.0             corrections main  both      False
corrections.sigma_tau_us number (0.0, None) 0.12         corrections main  both      False
escape.scale          choice ('scan','reed-ware')        escape   main     sum       False
checks.elements       flag  True                         checks   main     elements  False
checks.partner_ev     number (50.0, 2000.0) 300.0        checks   main     check     False
checks.merge_fraction number (0.0, 1.0) 0.1              checks   main     check     False
strip.elements        name  None                         strip    main     both      True    # e.g. '1,2,3' or None = all
strip.normalise       choice ('Monc','Monc Photons','Monb','Mond','None') strip main both False
strip.calibration     name  None                         strip    main     both      True
strip.monitor_rule    integer (0, 2) 1                   strip    main     both      False
```

Existing rows get `tab`/`tier`/`acts_on`:
- `sum.*` → `acts_on='sum'`, with tabs: shape→line, terms→background, half_width_kev→window, fixed_fwhm_kev/width/noise_kev→width, escape→escape, n_peaks/max_peaks/min_prominence/fix_centres→peaks;
- `line.*` → `acts_on='elements'`, tab line;
- `background.*` → elements, tabs background/scatter (scatter.* → scatter);
- `fit.model` → preset, Advanced, shown read-only. It is not a choice for the user: the owner ruled one engine on
  2026-12-17 (#739: "every option should combine with every other, one engine"), and the row goes when that engine
  lands. `fit.main` → checks.

Tiers follow the spec's table.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_presets_rows.py
import pytest
from lss_core.fitcore import presets as P

def test_every_row_has_a_known_tab_tier_and_fit():
    for o in P.OPTIONS:
        assert o.tab in P.TABS, o.path
        assert o.tier in ('main', 'advanced'), o.path
        assert o.acts_on in ('sum', 'elements', 'both', 'check'), o.path

def test_rows_cover_the_spec_parts_that_have_row_cost_controls():
    have = {o.tab for o in P.OPTIONS}
    for tab in ('preset', 'family', 'window', 'peaks', 'line', 'width', 'escape', 'scatter',
                'background', 'corrections', 'statistics', 'checks', 'strip'):
        assert tab in have, tab

@pytest.mark.parametrize('row', [o for o in P.OPTIONS if o.acts_on != 'check' and o.tab != 'strip'],
                         ids=lambda o: o.path)
def test_a_non_default_value_reaches_the_fit(row):
    """Each fit row changes what to_options gives, so no control is decorative."""
    base = P.built_in('gauss')
    other = P.built_in('gauss')
    value = P.example_other_value(row)          # a valid value different from the default
    P.set_path(other, row.path, value)
    a, b = P.to_options(base), P.to_options(other)
    assert (a.sum, a.elements, a.fit) != (b.sum, b.elements, b.fit), row.path

def test_rows_filter():
    assert all(o.tab == 'line' for o in P.rows(tab='line'))
    assert all(o.tier == 'advanced' for o in P.rows(tier='advanced'))
```

And a remake test, in the same file:

```python
def test_a_remake_reproduces_every_non_default_control(tmp_path):
    from lss_core import fitlines, live
    preset = P.built_in('gauss')
    for o in P.OPTIONS:
        if o.acts_on in ('sum', 'both') and o.tab != 'strip':
            P.set_path(preset, o.path, P.example_other_value(o))
    kw = fitlines.preset_keywords(preset)        # what the window puts in the recipe
    again = live.keywords_from_recipe(fitlines.fluorescence_recipe([1], kw))
    assert again == kw
```

- [ ] **Step 2: Run them to verify they fail**

Run: `python -m pytest tests/test_presets_rows.py -n0 -q`
Expected: FAIL. `Option` has no field `tab`, and `example_other_value`, `set_path`, `rows`, `preset_keywords` and
`keywords_from_recipe` are not defined.

- [ ] **Step 3: Implement**

In `presets.py`:
- Extend `Option`:

```python
Option = namedtuple('Option', 'path kind default allowed part label tab tier acts_on filed status')
TABS = {'preset': 'Preset', 'target': 'Target', 'family': 'Family lines', 'window': 'Window',
        'inputs': 'Inputs', 'peaks': 'Peaks and centres', 'line': 'Line', 'width': 'Width',
        'escape': 'Escape', 'scatter': 'Scatter', 'background': 'Background',
        'corrections': 'Corrections', 'statistics': 'Statistics', 'checks': 'Checks and output',
        'strip': 'Data strip'}
```

- Make `_ROWS` 10-tuples: `(path, kind, allowed, part, label, tab, tier, acts_on, filed, status)`.
- Add the new rows, with their defaults in `_today()`.
- `rows()` filters `OPTIONS`.
- `set_path(preset, path, value)` walks and assigns.
- `example_other_value(row)` returns:
  - for a choice: the first allowed value that isn't the default;
  - for a number: the default + 1 clamped into `allowed`, or default × 2;
  - for a flag: `not default`;
  - for bounds: `(lo*1.5, hi*0.8)`;
  - for terms: a different subset;
  - for a name: `'1'`.

In `to_options`:
- map each new fit row onto `FitOptions` / the `fit_line_series` keywords:
  - `width.from_run` → `width_from_run`;
  - `statistics.fallback` → `fallback`;
  - `statistics.limits` → `limits_when_refused`;
  - `statistics.scale_errors` → `FitOptions.scale_errors`;
  - `statistics.weights` → `poisson`;
  - `family.mode=='edge'` → `family=<guessed family>`, its words saying "family guessed";
  - `window.*` → `x_range`;
  - `peaks.centres_kev` → `centres`;
- map onto `ElementsOptions`:
  - `line.free_*` → `shape_free` tuple;
  - `line.pull_share` → `pull_share`.
- `PresetOptions` gains `extra` (a dict of the `fit_line_series` keywords not in `FitOptions`).

In `fitlines.py`:
- add `'family', 'fallback', 'limits_when_refused', 'width_from_run'` to `FIT_LINES_KEYS`;
- `preset_keywords(preset)` returns the recipe keywords from `to_options`;
- `plan()` passes them.

In `live.py`:
- `keywords_from_recipe(recipe)` returns every keyword in `FIT_LINES_KEYS`;
- the remake uses it instead of the preset label.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_presets_rows.py tests/test_fitcore*.py tests/test_live*.py -n 4 -q`
Expected: PASS

- [ ] **Step 5: Golden window texts**

Run: `python -m pytest tests/test_fitlines_window.py tests/test_gid_script_window.py -n 4 -q`
Expected: only the `# preset:` lines differ. Regenerate them as each test's docstring says, and check by diff that
nothing else moved.

- [ ] **Step 6: Commit and PR**

```bash
git add lss_core/fitcore/presets.py lss_core/fitlines.py lss_core/live.py tests/test_presets_rows.py tests/<golden files>
git commit -m "Presets: a row for every Fit setup control, with tab, tier and fit (#738 A1b)"
```

PR body: `Closes` nothing (B1 closes #738); `card: none — exposes settings at today's values`; "golden `# preset:`
lines change, deliberately".

---

### Task 2 (gidder, A1c): from file or pinned

**Files:**
- Create: `lss_core/fitcore/pinned.py`
- Modify: `lss_core/fitcore/presets.py` (`validate`, `to_options` take `file_facts`)
- Test: `tests/test_pinned.py`

**Interfaces:**
- Consumes: `Option.filed` from Task 1.
- Produces:
  - a stored value for a filed row is `{'mode': 'file'}` or `{'mode': 'pinned', 'value': v}`;
  - `pinned.FileFacts`, a namedtuple: `families` (tuple of family names the line table has), `elements_present`
    (tuple of ints), `calibration` (con, lin, qua) and `detector_id` (str), `spectrum_kev` (lo, hi), `suggested`
    (dict path → value);
  - `pinned.resolve(row, stored, facts) -> value` (the suggested value for 'file', the pinned value otherwise);
  - `pinned.misfit(row, stored, facts) -> str | None`: a reason when a pinned value doesn't fit the file.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_pinned.py
from lss_core.fitcore import pinned
from lss_core.fitcore.presets import OPTIONS

ROW = {o.path: o for o in OPTIONS}
FACTS = pinned.FileFacts(families=('Cu K', 'Nd L'), elements_present=(1, 2, 3, 4, 5, 6, 7),
                         calibration=(0.0, 10.0, 0.0), detector_id='xsp3-7',
                         spectrum_kev=(0.0, 20.0), suggested={'strip.elements': None,
                         'strip.calibration': (0.0, 10.0, 0.0), 'window.range_kev': (7.6, 8.4)})

def test_file_mode_takes_the_suggestion():
    assert pinned.resolve(ROW['window.range_kev'], {'mode': 'file'}, FACTS) == (7.6, 8.4)

def test_pinned_mode_takes_the_value():
    assert pinned.resolve(ROW['window.range_kev'], {'mode': 'pinned', 'value': (5.0, 5.6)}, FACTS) == (5.0, 5.6)

def test_pinned_element_absent_from_this_detector_is_a_misfit():
    why = pinned.misfit(ROW['strip.elements'], {'mode': 'pinned', 'value': '4,9'}, FACTS)
    assert why and '9' in why

def test_pinned_range_outside_the_spectrum_is_a_misfit():
    assert pinned.misfit(ROW['window.range_kev'], {'mode': 'pinned', 'value': (25.0, 26.0)}, FACTS)

def test_pinned_calibration_of_another_detector_is_a_misfit():
    other = FACTS._replace(detector_id='vortex-1')
    stored = {'mode': 'pinned', 'value': (0.0, 10.0, 0.0), 'detector_id': 'xsp3-7'}
    assert pinned.misfit(ROW['strip.calibration'], stored, other)

def test_built_ins_keep_every_filed_row_on_file():
    from lss_core.fitcore.presets import BUILT_IN, OPTIONS, _leaf
    for p in BUILT_IN:
        for o in OPTIONS:
            if o.filed:
                assert _leaf(p, o.path) == {'mode': 'file'}, (p['meta']['id'], o.path)
```

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_pinned.py -n0 -q`. Expected: FAIL
  (no module `pinned`).
- [ ] **Step 3: Implement** `pinned.py`, as the interfaces say:
  - a pinned calibration stores the `detector_id` it was pinned on;
  - `misfit` compares elements against `elements_present`, a range against `spectrum_kev`, and a calibration's
    `detector_id`.
  - In `presets.py`, built-ins hold `{'mode': 'file'}` for filed rows. `validate` accepts both forms, and
    `to_options(..., file_facts=None)` resolves filed rows (with no facts, 'file' rows are left to the window, as
    today).
- [ ] **Step 4: Run** `python -m pytest tests/test_pinned.py tests/test_presets_rows.py -n 4 -q`. Expected: PASS.
- [ ] **Step 5: Commit and PR** (`card: none — the preset format, no number changes`).

---

### Task 3 (gui man, B1a): the Data strip

**Files:**
- Create: `views/mcadatastrip.py`
- Modify: `mainwindow.py` (announce on #738 first):
  - build the strip above `mcaSubTabs`;
  - remove `mcaElementBoxes`'s row, the `mcaNormComboBox` and the `mcaCalib*` fields from the MCA tab's top area, or
    re-parent them into the strip;
  - add `mcaDataStrip`.
- Modify: `lss_core/preferences.py`: add `monitor_doubt_mca` (default: the value of `monitor_doubt`; the MCA part of
  #764).
- Test: `tests/test_mca_datastrip.py`

**Interfaces:**
- Consumes: Task 1 rows `strip.*`; Task 2 `{'mode': ...}` values.
- Produces:
  - `McaDataStrip(QWidget)` with:
    - signal `changed()`;
    - `values() -> dict` (keys: `elements`, `normalise`, `calibration`, `monitor_rule`, each a stored value);
    - `set_values(d)`;
    - `set_file_facts(facts)`;
    - `absorbers_text(str)`;
  - the main window's `mcaDataValues()` (what Sum All, the Spectra plot and Fit lines read).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_mca_datastrip.py
import pytest
pytestmark = pytest.mark.gui

def test_strip_round_trips_values(qapp, recorder):
    from views.mcadatastrip import McaDataStrip
    s = McaDataStrip()
    v = {'elements': {'mode': 'pinned', 'value': '1,2,3'}, 'normalise': 'Monb',
         'calibration': {'mode': 'file'}, 'monitor_rule': 2}
    s.set_values(v)
    assert s.values() == v
    assert recorder.exceptions == []

def test_strip_drives_sum_all_and_the_spectra_plot(loaded_mca, recorder):
    w = loaded_mca                                  # fixture: window with an MCA scan open (public NX data)
    w.mcaDataStrip.set_values(dict(w.mcaDataStrip.values(), normalise='None'))
    w.mcaSumAll()
    assert w.mcaDataValues()['normalise'] == 'None'
    assert w.lastSumAllNormalisation() == 'None'
    assert recorder.exceptions == []

def test_mca_monitor_rule_does_not_change_reflectivity(loaded_mca, recorder, prefs):
    w = loaded_mca
    before = prefs.get('monitor_doubt')
    w.mcaDataStrip.set_values(dict(w.mcaDataStrip.values(), monitor_rule=2))
    assert prefs.get('monitor_doubt') == before and prefs.get('monitor_doubt_mca') == 2
    assert recorder.exceptions == []
```

(If `loaded_mca` doesn't exist, add it to `tests/conftest.py` beside `loaded`: open the NX school SPEC file, select
its first MCA scan, `window.directory = str(tmp_path)`. Announce the conftest change on #738.)

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_mca_datastrip.py -n0 -q`.
  Expected: FAIL (no module `views.mcadatastrip`).
- [ ] **Step 3: Implement** the strip:
  - element ticks 1–7 with All and Centre, and a "from file / pinned" combo;
  - normalisation combo (Monc, Monc Photons, Monb, Mond, None), keeping the existing `syncMonitorSources` coupling;
  - calibration, three fields with "from file / pinned" and per-element calibration in its Advanced;
  - MCA monitor rule;
  - an absorbers label linking to Preferences.

  Wire `mcaDataValues()` into `updateMcaPlotData`, `mcaSumAll` and `fitlines.plan` callers. Tooltips via
  `addendumtip.tip`, with one Addendum entry "Data strip".
- [ ] **Step 4: Run** `python -m pytest tests/test_mca_datastrip.py tests/test_mca*.py -n 4 -q`. Expected: PASS.
  Then `LSS_TEST_SCREEN=portrait python -m pytest tests/test_mca_datastrip.py -n0 -q`. Expected: PASS.
- [ ] **Step 5: Commit and PR** (Addendum entry, a MANUAL_NOTES line; `card: none — GUI move, no number changes`).

---

### Task 4 (gui man, B1b): the Fit setup tab built from OPTIONS

**Files:**
- Create: `views/fitsetupcontrols.py`, `views/fitsetup.py`
- Modify: `lss_core/mcapresets.py` (add `changed_rows`, `changed_line`, `model_line`)
- Test: `tests/test_fitsetup_tab.py`

**Interfaces:**
- Consumes:
  - Task 1: `presets.TABS`, `presets.rows()`, `Option` fields;
  - Task 2: stored filed values, `pinned.misfit`.
- Produces:
  - `fitsetupcontrols.control_for(option, parent) -> Control`, where `Control` has `value()`, `set_value(v)`,
    `set_greyed(reason: str | None)` and a signal `edited`;
  - `FitSetupTab(QWidget)` with:
    - signals `presetChanged()` and `settingsChanged()`;
    - `preset() -> dict` (every row);
    - `set_preset(p)`;
    - `set_resolved(preset_options, notes)` (fills the model line);
    - `set_file_facts(facts)`;
    - `show_all_advanced(bool)`;
    - `fitLinesButton`;
  - `mcapresets.changed_rows(base, current) -> list[str]`: paths that differ, with filed rows compared by mode;
  - `mcapresets.changed_line(base_label, rows) -> str`, e.g. `"from Tail, scatter held · changed: step off"`
    (at most 3 items, then `"and N more"`);
  - `mcapresets.model_line(resolved, notes) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitsetup_tab.py
import pytest
from lss_core import mcapresets as M
from lss_core.fitcore import presets as P

def test_changed_rows_ignores_file_values_and_compares_modes():
    base = P.built_in('tail-scatter')
    cur = P.built_in('tail-scatter')
    assert M.changed_rows(base, cur) == []
    P.set_path(cur, 'window.range_kev', {'mode': 'pinned', 'value': (5.0, 5.6)})
    assert M.changed_rows(base, cur) == ['window.range_kev']

def test_changed_line_lists_three_then_counts():
    rows = ['line.step.on', 'width.from_run', 'statistics.fallback', 'checks.partner_ev', 'escape.mode']
    text = M.changed_line('Tail, scatter held', rows)
    assert text.startswith('from Tail, scatter held · changed: ') and text.endswith('and 2 more')

def test_editing_back_returns_to_the_preset_name(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    t.set_preset(P.built_in('tail-scatter'))
    t.control('line.step.on').set_value(False)
    assert t.presetName() == 'Custom'
    t.control('line.step.on').set_value(True)
    assert t.presetName() == P.LABELS['tail-scatter']
    assert recorder.exceptions == []

@pytest.mark.parametrize('pid', [p['meta']['id'] for p in P.BUILT_IN])
def test_every_built_in_round_trips_through_the_tab(qapp, recorder, pid):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    t.set_preset(P.built_in(pid))
    assert M.changed_rows(P.built_in(pid), t.preset()) == []
    assert recorder.exceptions == []

def test_every_tab_part_and_advanced_fold_exists(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    for tab in P.TABS:
        if tab != 'strip':
            assert t.part(tab) is not None, tab
    t.show_all_advanced(True)
    assert all(f.isExpanded() for f in t.advancedFolds())
    assert recorder.exceptions == []

def test_status_rows_are_greyed_with_their_reason(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    for o in P.OPTIONS:
        if o.status:
            c = t.control(o.path)
            assert not c.isEnabled() and o.status in c.toolTip()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_fitsetup_tab.py -n0 -q`.
  Expected: FAIL (missing functions and modules).
- [ ] **Step 3: Implement.**
  - `fitsetupcontrols.py`: one factory per kind:
    - choice → `QComboBox`;
    - number/integer → `QDoubleSpinBox`/`QSpinBox`, bounded by `allowed`, emitting `edited` on `editingFinished`
      and on arrow steps;
    - flag → `QCheckBox`;
    - bounds → two spin boxes;
    - terms → four ticks;
    - name → `QLineEdit`.

    A filed row gets a "from file / pinned" combo in front. `set_greyed(reason)` disables and sets the tooltip to
    the reason.
  - `fitsetup.py`:
    - the preset bar: the combo of built-ins and user presets, Save as, Rename, Delete (reusing
      `mcapresets.save_user`/`rename_user`/`delete_user`);
    - the model line `QLabel` (word-wrapped);
    - one `_Collapsible` per `TABS` entry except `strip`, with main rows, then an Advanced `_Collapsible` holding the
      advanced rows (reuse `views/mcapresetpanel._Collapsible`, moved to `views/collapsible.py`);
    - a "show all Advanced" tick;
    - a part's label shows "sum fit only" or "elements only" for rows with that `acts_on`;
    - any edit recomputes `changed_rows`, and the combo shows Custom or the preset name.
  - Two parts aren't built from preset rows:
    - **Target** shows the family the fit guesses today (from `pinned.FileFacts.suggested` / `guess_family`) as
      "guessed: Nd L". Its selector is greyed "engine: Target (A2)".
    - **Inputs** shows the file's beam, edge, dead-time factors (display: always applied) and live time, and "count
      rates: none in file". The overrides and Load rates… are greyed "engine (A2)".
    - Corrections shows dead time as display only.
  - `mcapresets.py`: the three functions as the interfaces say. `model_line` reads the resolved `PresetOptions`
    plus `words` (Task 1), never the controls.
- [ ] **Step 4: Run** `python -m pytest tests/test_fitsetup_tab.py -n 4 -q` and the portrait run. Expected: PASS.
- [ ] **Step 5: Commit and PR** (one Addendum entry per part, MANUAL_NOTES lines; `card: none — GUI, no number
  changes`). The tab is not yet in the window.

---

### Task 5 (gui man, B1c): into the window, with the moves

**Files:**
- Modify: `mainwindow.py`:
  - insert "Fit setup" after Spectra;
  - make `mcaCheckShown` (15325) look pages up by widget, not index;
  - replace the Fit options dialog/panel with the tab;
  - write-through on `settingsChanged`;
  - `mca_elements` no longer hides sub-tabs (2636, 2686-2689, 2848-2890): those sub-tabs say "per-element fits are
    off".
- Modify: `prefsdialog.py`: remove data weights, the recommender, per-element fits, elements to sum, PyMca beside,
  each spectrum alone, and the legacy dialog. Update its NOT_IN_DIALOG test.
- Modify: `ngui/layout.py:539-549, 920` if it names moved widgets.
- Delete: `views/mcapresetpanel.py` once nothing imports it.
- Test: `tests/test_fitsetup_moves.py`

**Interfaces:**
- Consumes: Tasks 3 and 4.
- Produces: `MainWindow.mcaFitSetup` (the tab); write-through to the keys `mca_preset`, `mca_fit`,
  `mca_line_options`, `mca_elements`, `mca_fit_data_weights`, `mca_fit_recommended`, `mca_pymca_beside`,
  `mca_pymca_each`, `mca_fit_legacy`, `mca_channels`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitsetup_moves.py
import pytest
pytestmark = pytest.mark.gui

def test_fit_check_finds_its_pages_with_fit_setup_inserted(loaded_mca, recorder):
    w = loaded_mca
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0].widget)
    assert w.mcaCheckShown() is w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    assert w.mcaCheckShown() is None
    assert recorder.exceptions == []

def test_tab_writes_through_to_the_shared_keys(loaded_mca, recorder, prefs):
    w = loaded_mca
    w.mcaFitSetup.control('statistics.recommend').set_value(True)
    assert prefs.get('mca_fit_recommended') is True
    assert recorder.exceptions == []

def test_experiment_layout_gets_the_tabs_values(loaded_mca, recorder, prefs):
    from expgui import fluo
    w = loaded_mca
    w.mcaFitSetup.control('statistics.weights').set_value('data')
    assert fluo.current_fit_settings(prefs)['poisson'] is False
    assert recorder.exceptions == []

def test_element_subtabs_stay_when_per_element_fits_are_off(loaded_mca, recorder):
    w = loaded_mca
    n = w.mcaSubTabs.count()
    w.mcaFitSetup.control('checks.elements').set_value(False)
    assert w.mcaSubTabs.count() == n
    assert recorder.exceptions == []

def test_preferences_dialog_no_longer_shows_moved_settings(qapp, recorder):
    import prefsdialog
    names = prefsdialog.setting_names()
    for k in ('mca_fit_data_weights', 'mca_fit_recommended', 'mca_elements', 'mca_channels',
              'mca_pymca_beside', 'mca_pymca_each', 'mca_fit_legacy'):
        assert k not in names
    assert 'monitor_doubt' in names
```

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_fitsetup_moves.py -n0 -q`.
- [ ] **Step 3: Implement**, as the files list says. `expgui/fluo.py` gains `current_fit_settings(prefs)`, wrapping
  its existing reads at 358-372, so the test has one entry point.
- [ ] **Step 4: Run**:
  - `python -m pytest tests/test_fitsetup_moves.py tests/test_mca*.py tests/test_prefs*.py tests/test_expgui*fluo* -n 4 -q`;
  - the golden window tests;
  - `LSS_TEST_SCREEN=portrait` once.

  Expected: PASS. Then run the crash sweep in the background (`-m sweep`, about 9 min), as `merge-to-main` says, and
  record its exit code.
- [ ] **Step 5: Commit and PR**, closing #738's B1 part (say so on #738); `card: none — GUI move, no number changes`.

---

### Task 6 (gui man, B2a): the preview core

**Files:**
- Create: `lss_core/fitpreview.py`
- Test: `tests/test_fitpreview_core.py`

**Interfaces:**
- Consumes: `presets.to_options` (Task 1/2), `fitlines.plan`/`run`, `lss_core.procpool.ordered_map`.
- Produces:
  - `default_points(kind: str, n_points: int, hottest: int, edge_index: int | None, panels: int) -> list[tuple[str, int]]`,
    a list of (role, index), where kind ∈ {'energy-edge', 'energy', 'xfntr', 'time', 'limit', 'single'};
  - `sum_key(preset, data_id) -> str`: a hash of the rows that the series' sum depends on (`width.*`, `sum.noise_kev`,
    `background.source`, `background.scatter.*`, `strip.elements`, `strip.normalise`, `strip.calibration`);
  - `refit_point(task: tuple) -> dict`, module level and picklable. `task = (generation, point_index, spectrum,
    x_kev, options_kwargs, held)`. It returns `{'generation', 'point', 'model', 'components', 'chi2_dof', 'area',
    'd_area', 'words'}`;
  - `Generations`: `next() -> int`, `current`, `is_current(g) -> bool`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitpreview_core.py
import numpy as np
from lss_core import fitpreview as F

def test_default_points_energy_scan_crossing_an_edge():
    pts = F.default_points('energy-edge', n_points=40, hottest=23, edge_index=8, panels=4)
    assert [r for r, _ in pts] == ['weakest', 'above edge', 'hottest', 'last']
    assert dict(pts)['last'] == 39 and dict(pts)['hottest'] == 23 and dict(pts)['above edge'] == 9

def test_default_points_drop_to_the_spectra_available():
    assert len(F.default_points('single', n_points=1, hottest=0, edge_index=None, panels=4)) == 1
    assert len(F.default_points('energy', n_points=3, hottest=1, edge_index=None, panels=4)) == 3

def test_generations_supersede():
    g = F.Generations()
    a = g.next(); b = g.next()
    assert not g.is_current(a) and g.is_current(b)

def test_sum_key_changes_only_with_sum_level_rows():
    from lss_core.fitcore import presets as P
    p = P.built_in('tail-scatter'); q = P.built_in('tail-scatter')
    P.set_path(q, 'line.step.on', False)
    assert F.sum_key(p, 'd') == F.sum_key(q, 'd')
    P.set_path(q, 'sum.noise_kev', 0.2)
    assert F.sum_key(p, 'd') != F.sum_key(q, 'd')

def test_preview_equals_fit_lines_at_the_same_point():
    """Invariant (spec, Previews): the preview at point k equals Fit lines at k under the same settings."""
    from synthetic import mca                      # tests/synthetic, public known-truth spectra
    series = mca.energy_scan(n=12, seed=7)
    from lss_core import fitlines
    from lss_core.fitcore import presets as P
    preset = P.built_in('gauss')
    full = fitlines.fit_series_for_test(series, preset)        # Fit lines' rows for the whole series
    k = 6
    one = F.refit_point((1, k, series.spectra[k], series.x_kev, fitlines.preset_keywords(preset),
                         full.held))
    assert np.isclose(one['area'], full.areas[k], rtol=1e-9)

def test_result_does_not_depend_on_the_pool():
    from lss_core import procpool
    tasks = F.example_tasks(n=4)                   # helper building 4 refit tasks on synthetic data
    a = procpool.ordered_map(F.refit_point, tasks, pool=False)
    b = procpool.ordered_map(F.refit_point, tasks, pool=True)
    assert [r['area'] for r in a] == [r['area'] for r in b]
```

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_fitpreview_core.py -n0 -q`.
- [ ] **Step 3: Implement** the functions:
  - `refit_point` calls the same fit as Fit lines for one spectrum with `held` (the series' held shapes and width),
    so the invariant holds;
  - `fitlines.fit_series_for_test` is a thin public wrapper over `plan` + `run` that returns `areas` and `held`;
  - `example_tasks` lives in `fitpreview` behind a leading underscore if preferred, named in the test.
- [ ] **Step 4: Run** `python -m pytest tests/test_fitpreview_core.py tests/test_procpool.py -n 4 -q`.
  Expected: PASS.
- [ ] **Step 5: Measure the budget.**
  - Time `refit_point` on the NX data and a synthetic seven-element scan with each built-in preset.
  - Write the medians into the Addendum's "Fit setup › Previews" entry, and into the PR body.
- [ ] **Step 6: Commit and PR** (`card: none — preview plumbing, no number changes`).

---

### Task 7 (gui man, B2b): the preview panels, and the Fit check's 1/2/4

**Files:**
- Create: `views/fitpreviews.py`
- Modify: `views/fitsetup.py` (host the previews on the right; portrait below), `mainwindow.py` (the Fit check's
  1/2/4 switch, pause while Fit lines runs)
- Test: `tests/test_fitpreview_views.py`

**Interfaces:**
- Consumes: Task 6 (`default_points`, `refit_point`, `Generations`, `sum_key`), Task 4 (`settingsChanged`).
- Produces:
  - `FitPreviews(QWidget)` with:
    - `set_series(series, kind)`;
    - `set_settings(preset)` (debounced: 300 ms after the last spin box or tick change; at once on
      `editingFinished`);
    - `pause(bool)`;
    - `panels() -> int`;
    - `set_panels(n)`;
    - `jog(step, which=None)`;
    - `ghost(bool)`;
    - signal `refitted(int generation)`;
  - `McaCheckPanels` for the Fit check: the same grid, drawing the series fit.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitpreview_views.py
import pytest
pytestmark = pytest.mark.gui

def test_a_change_during_a_refit_draws_only_the_latest(qapp, recorder, synthetic_series, monkeypatch):
    from views.fitpreviews import FitPreviews
    v = FitPreviews(); v.set_series(*synthetic_series)
    drawn = []
    v.refitted.connect(drawn.append)
    v.set_settings(v.example_settings(step=False)); v.set_settings(v.example_settings(step=True))
    v.wait_idle(timeout=60)
    assert drawn and drawn[-1] == v.generations.current and len(set(drawn)) == 1
    assert recorder.exceptions == []

def test_typed_field_refits_once(qapp, recorder, synthetic_series):
    from views.fitpreviews import FitPreviews
    v = FitPreviews(); v.set_series(*synthetic_series)
    n0 = v.refit_count
    for ch in '0.25':
        v.typing('sum.noise_kev', ch)
    v.editing_finished('sum.noise_kev'); v.wait_idle(timeout=60)
    assert v.refit_count - n0 == v.panels()
    assert recorder.exceptions == []

def test_jog_all_moves_every_panel(qapp, recorder, synthetic_series):
    from views.fitpreviews import FitPreviews
    v = FitPreviews(); v.set_series(*synthetic_series); v.set_panels(4)
    before = v.points(); v.jog(+1)
    assert v.points() == [min(p + 1, v.n_points - 1) for p in before]
    assert recorder.exceptions == []

def test_ghost_toggles(qapp, recorder, synthetic_series):
    from views.fitpreviews import FitPreviews
    v = FitPreviews(); v.set_series(*synthetic_series); v.ghost(False)
    assert not any(p.ghost_line.get_visible() for p in v.panel_widgets())
    assert recorder.exceptions == []

def test_previews_pause_while_fit_lines_runs(loaded_mca, recorder):
    w = loaded_mca
    w.mcaFitLines(); assert w.mcaFitSetup.previews.paused
    w.waitForTask(); assert not w.mcaFitSetup.previews.paused
    assert recorder.exceptions == []
```

(`synthetic_series` fixture: a 12-point synthetic energy scan from `tests/synthetic`, returned as
`(series, 'energy-edge')`. `example_settings`, `typing`, `editing_finished`, `wait_idle`, `refit_count`, `points`,
`panel_widgets` and `n_points` are test hooks on `FitPreviews`. `wait_idle` waits for the pool, handling events, like
`waitForTask`.)

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_fitpreview_views.py -n0 -q`.
- [ ] **Step 3: Implement.**
  - The grid of 1/2/4 matplotlib canvases. Each panel has a title (role · point · energy or Qz, clickable to pick),
    ◀ ▶, and a state label ("refitting…", "refitting the series' sum…").
  - Data points, the model, components (core, tail, step, background, held scatter, escape, family lines) and the
    ghost (dashed, the previous model).
  - Toggles for ghost, components, stacked and log; "jog all" ◀◀ ◀ ▶ ▶▶ (±1, ±n/10).
  - Refits go through `procpool.ordered_map` in `runInBackground`, tagged with the generation. A stale generation's
    result is dropped. A sum-level change (`sum_key` differs) refits the series' sum first, cached by `sum_key`.
  - In `mainwindow.py`, Fit lines calls `previews.pause(True)` at its start and `pause(False)` in its finish
    handler, then replaces the ghosts with its results. The Fit check gets a 1/2/4 switch drawing the series fit at
    the same default points.
- [ ] **Step 4: Run** `python -m pytest tests/test_fitpreview_views.py tests/test_fitsetup*.py -n 4 -q`, the portrait
  run, then the sweep in the background. Expected: PASS.
- [ ] **Step 5: Commit and PR** (Addendum "Fit setup › Previews" with the measured budget; `card: none — GUI`).

---

### Task 8 (gidder, B3a): background pieces over a wide range

**Files:**
- Create: `lss_core/fitcore/background_pieces.py`
- Test: `tests/test_background_pieces.py`

**Interfaces:**
- Consumes: the results of `fluorescence.fit_line_series` (the sum fit) and `elements.fit_elements` (per point and
  element); `scatter` model shapes.
- Produces: `pieces(fit, point, element=None, lo_kev=None, hi_kev=None) -> dict`, with keys:
  - `x_kev`;
  - `window` (lo, hi);
  - `scatter_windows` (shape, sizing), or None;
  - `items`: a list of `{'name', 'y', 'defined': (lo, hi), 'fitted_inside_window': bool}`, for each of
    'polynomial', 'elastic', 'compton', 'family:<line>', 'escape';
  - `total`;
  - `words` (e.g. "scatter not held on this scan").

  The default range is `[min(line − 1.0, E0 − 2.4), E0 + 0.8]` keV. Each item's `y` is NaN outside `defined`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_background_pieces.py
import numpy as np
from lss_core.fitcore import background_pieces as B

def test_default_range_reaches_the_scatter_shape_window(fitted_synthetic):
    fit, line_kev, e0 = fitted_synthetic          # per-element fit with scatter held, synthetic, known truth
    out = B.pieces(fit, point=5)
    assert out['x_kev'][0] <= min(line_kev - 1.0, e0 - 2.4) + 1e-9
    assert out['x_kev'][-1] >= e0 + 0.8 - 1e-9

def test_each_piece_is_nan_outside_its_defined_range(fitted_synthetic):
    fit, _, _ = fitted_synthetic
    out = B.pieces(fit, point=5)
    for it in out['items']:
        lo, hi = it['defined']
        outside = (out['x_kev'] < lo) | (out['x_kev'] > hi)
        assert np.all(np.isnan(it['y'][outside])), it['name']

def test_inside_the_window_the_pieces_sum_to_the_fits_background(fitted_synthetic):
    fit, _, _ = fitted_synthetic
    out = B.pieces(fit, point=5)
    lo, hi = out['window']
    inside = (out['x_kev'] >= lo) & (out['x_kev'] <= hi)
    total = np.nansum([it['y'] for it in out['items']], axis=0)
    assert np.allclose(total[inside], fit.background_at(5, out['x_kev'][inside]), rtol=1e-6)

def test_scatter_not_held_says_so(fitted_fixed_beam):
    out = B.pieces(fitted_fixed_beam, point=0)
    assert out['scatter_windows'] is None and 'not held' in out['words']
```

(Fixtures from `tests/synthetic`: `fitted_synthetic` (an energy scan crossing an edge, 'tail-scatter') and
`fitted_fixed_beam` (fixed beam, 'gauss'). `fit.background_at` is added to the result classes if absent.)

- [ ] **Step 2: Run to verify they fail.** Run: `python -m pytest tests/test_background_pieces.py -n0 -q`.
- [ ] **Step 3: Implement.**
  - Evaluate the fitted polynomial, the held elastic and Compton (separately, from their fitted sizes), the family
    lines and the escape (as a component, added back) on the wide grid.
  - Each piece is NaN outside its defined range.
  - The sum fit and the per-element fit are both supported.
- [ ] **Step 4: Run** `python -m pytest tests/test_background_pieces.py tests/test_fitcore*.py -n 4 -q`.
  Expected: PASS.
- [ ] **Step 5: Card and PR.** Write a card with one real scan's pieces over the wide range (private trail; rule 17),
  `card: sNN`. Use `private: N passed on <sha>` if a private test is added.

---

### Task 9 (gui man, B3b): the Background plot

**Files:**
- Modify: `views/fitpreviews.py` (a Background button beside 1/2/4; a wide canvas below the panels)
- Test: add to `tests/test_fitpreview_views.py`

**Interfaces:**
- Consumes: Task 8 `pieces()`; the hottest point's refit from Task 7 (shared, not a fifth fit).

- [ ] **Step 1: Write the failing test**

```python
def test_background_plot_toggles_and_draws_each_piece(qapp, recorder, synthetic_series):
    from views.fitpreviews import FitPreviews
    v = FitPreviews(); v.set_series(*synthetic_series); v.wait_idle(timeout=60)
    v.show_background(True)
    names = v.background_line_names()
    assert {'data', 'polynomial', 'total'} <= set(names)
    lo, hi = v.background_ylim(); d = v.background_data_range()
    assert lo >= d[0] * 0.5 and hi <= d[1] * 2.0           # y clipped to the data
    v.show_background(False); assert not v.background_canvas.isVisible()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run to verify it fails.**
- [ ] **Step 3: Implement.**
  - The data; each piece (solid inside the window, dashed outside with the label "not fitted here"); the total; the
    window shaded; the scatter's shape and sizing windows marked.
  - Labels for lines that aren't modelled; y clipped to the data.
  - The scan's words when the scatter isn't held.
- [ ] **Step 4: Run** the view tests and the portrait run. Expected: PASS.
- [ ] **Step 5: Commit and PR** (Addendum "Fit setup › Background plot"; `card: none — GUI`).

---

## Follow-on plans (gidder, A2…; each gets its own short plan, card and PR when started)

These light up greyed controls. Each changes fit numbers or adds fit code, so each needs a card (rule 17), and a
real-data test where numbers move (rule 16). Their acceptance tests are fixed here:

| Engine row | Acceptance test |
|---|---|
| Target: one choice for the noise mask, the scatter gate, the Fit check partner and `family=` | with Target set, `guess_family`, `edge_crossed` and the partner are not called (spy); on a synthetic Co Kα / Er Lα tie, the fit uses the chosen family; the model line says "asked" and "fitted" alike |
| Family lines in the window, with table ratios (`family.mode='window'`) | synthetic Kα + Kβ with known ratio: the area of Kα is unbiased (pull mean within ±0.1) and the ratio held equals the table's |
| Advanced windows and thresholds as parameters | at today's defaults, every golden fit equals main to the bit; a changed value reaches the fit (`test_a_non_default_value_reaches_the_fit` gains the rows) |
| Beam and edge overrides | an overridden beam changes the scatter's position in the fit, and the recipe records it |
| Per-element live time | a synthetic element with half the live time gives twice the rate, and the per-element series uses #@CTIME |
| Count rates input (Load rates…) | with rates loaded, the rate blur fits instead of waiting, and `WAITS` no longer lists it |
| #739's one engine (shape, width, escape, scatter, terms for every fit; main result) | every preset fits the sum, each element, a one-element file and a single spectrum; every option combines with every other (owner, 2026-12-17: "one engine"), e.g. pseudo-Voigt with the tail and the held scatter; `fit-lines` (rung 0) stays bit-identical to today; Combined as the main result has its `OUTPUT_DECISIONS` row and its real-data test |
| #766, align the elements before summing (Data strip) | card first (the sum's area and width with and without, against Combined, by rate band); off by default leaves every golden fit bit-identical; on a synthetic seven-element point with known offsets, the aligned sum's width equals one element's; a private real-data test (rule 16) |

## Order and dependencies

```
Task 1 (A1b) ──► Task 2 (A1c) ──► Task 3 (strip) ──► Task 4 (tab) ──► Task 5 (into the window)
                                                                     │
Task 6 (preview core) ◄── Task 1 ───────────────────────────────────┘──► Task 7 (panels)
Task 8 (pieces, gidder) ──────────────────────────────────────────────► Task 9 (Background plot)
A2… (gidder) any time after Task 1; each lights up its rows
```

gidder: Tasks 1, 2 and 8, then A2…. gui man: Tasks 3–7, then 9. Task 6 may start once Task 1 has merged.
