# The #636 compare view (Compare presets) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the MCA tab's "Alternative fits" sub-tab (#577, the meta tabs of #570) becomes "Compare presets": the user
picks presets and a reference, presses "Compare" (a process job with Stop), and nine pages D1–D9 draw the comparison
that fitbench's `fitcore.presets.compare` makes; Element checks gets a preset selector; the experiment layout's
Fluorescence page gets the same tab in place of its own Alternative fits tab.

**Architecture:** a GUI-free adapter, `lss_core/mcacompare.py`, builds compare's inputs from the same plan, series,
beams and dead-time factors that Fit lines' per-element fits get, runs compare as a module-level `procjob` job, keeps
the result (`CompareData`, in memory, keyed to the spectra on show) and turns it into the pages' series, the D8/D9 rows
and D9's workbook item. The pages are `mcacheck.Layout`s in a new `views/mcacompare.py`, shown on one sub-tab with a
page picker (`MainWindow.makeMcaCheckPage(..., pages=...)`, as #577 did). Until gidder's sync brings `compare` into
`lss_core/fitcore/presets.py`, everything is built and tested against a test double (`tests/fake_compare.py`), and
the view is off and says it waits.

**Tech Stack:** PyQt5, matplotlib (the MCA sub-tabs' canvases), numpy, scipy.stats (one quantile, in the core); pytest
with the `window`, `qapp` and `recorder` fixtures; openpyxl through `lss_core.workbook`.

**Spec:** GitHub issue #636 (the spec of the MCA fit options as presets), sections 4 to 7 (read all of it with
`gh issue view 636 -R Dave-J-W/LSS_Reader2 --json body --jq .body`); gidder's settled API of `compare`, copied below
("The compare API"); #577's plan `docs/superpowers/plans/2026-12-10-mca-meta-tabs.md` and its spec
`docs/superpowers/specs/2026-12-10-mca-meta-tabs-design.md` for the pattern this replaces.

## Global Constraints

- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, public), `Y:\`, `Z:\`, `T:\`,
  a network drive, a folder named `private`, or the data of `tests/test_private_*` files. (Reading the *source* of
  `tests/test_private_*.py` for its patterns is fine.) Tests use synthetic data written under `tmp_path`
  (`tests/synthetic/mca_elements.py`, `tests/test_gui_mca_elements.py`'s `_spec`).
- Never write a local file path (anything like `C:\Users\...`) or a user or account name into any committed file,
  docstring, comment, test, MANUAL_NOTES entry or commit message: the repository is public. Refer to the interpreter
  as `git config lss.python`.
- Never put a chemical element's name or a line energy beside a real run in committed text. Detector "element 1–7"
  is fine.
- Never edit files under `lss_core/fitcore/` (vendored from xrf-fitbench; `tests/test_fitcore_pin.py` fails on an
  edit). Monkeypatching `lss_core.fitcore.presets.compare` at test time is fine.
- No fit and no statistic of the fit is computed in the GUI (`views/`, `mainwindow.py`, `expgui/`): every number is
  compare's, read through `lss_core/mcacompare.py`. No Qt import in `lss_core/`.
- Never weaken a test (AGENTS.md rule 1). Tests write only under `tmp_path`. GUI tests use the `recorder` fixture and
  assert `recorder.exceptions == []`.
- Labels stay short; the why, the provenance and the caveats go in tooltips (rule 9). Every new control gets a
  tooltip and a `docs/MANUAL_NOTES.md` line (rule 11). Every number named in text gets a sentence (rule 18).
- One colour per preset across all pages (`CompareData.colour`, `lss_core.plotstyle.PRESET_COLOURS`); every legend
  names the presets; every axis that is a difference names its reference preset, never "the same".
- Commits stage files by name, never `git add -A` or `git add .`; messages end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push, stash, reset or switch branches.
- Run tests with `"$(git config lss.python)" -m pytest tests/test_<area>.py -n 4 -q`; GUI tests also with
  `LSS_TEST_SCREEN=portrait` set. Known environment failures on the owner's PC (not yours): test_ngui's window width;
  under the windows platform test_gui_preferences' three columns and
  test_gui_mca_line_markers::test_lines_marked_for_an_element.
- Before the large edit of `mainwindow.py` (Task 4), say so on #636 (AGENTS.md, "Sessions and coordination").

## The compare API (gidder's, settled 2026-12-14; in xrf-fitbench, not synced into the reader yet)

```python
fitcore.presets.compare(presets, spectra, total=None, *, elements=None, line_options=None, beam_kev=None,
                        edge_kev=None, rates=None, dt_factors=None, scatter_lines=None, reference=None,
                        progress=None) -> Comparison
```

- `presets`: dicts, or built-in ids or labels. `spectra`: the sum's series as Fit lines takes it. `total`:
  fit_elements' sum where it differs (None: spectra).
- `elements`: per element its series (None or []: the sum fitted as one element, so a one-channel scan compares too).
  With None, several elements' dt_factors are averaged and rates dropped, with words.
- The scan keywords go to `presets.to_options` as before.
- `reference`: a preset name (None: the first preset that gave a fit). A failed or unknown reference is replaced;
  `.words` says so.
- Only the per-element fit (`fit_elements`) runs. Two presets differing only in the sum fit's width or noise compare
  equal; `Comparison.words` says so. Presets holding the scatter with the same sum section share its shape fit.
- `progress`: one stage per preset. Cancel keeps the finished presets; the rest are rows with `failed='stopped'`;
  `Comparison.stopped` True. A Stop before the first preset lists every preset as stopped.
- A preset that raises becomes a failed row (`'ValueError: ...'`); the others still run. A raise in the statistics
  gives a failed row too.

`Comparison`:

- `rows`: list of `Row` in the given order. Row fields: `name`, `preset` (validated), `words`, `failed` (`''` when
  ok), `seconds`, `fit` (fitcore's `ElementsFit` or None). Per-point arrays (NaN where no number): `areas`, `errors`
  (the combined), `chi2_dof` (elements' Pearson chi2 added over their dof), `centres`, `centre_errs`, `fwhms`,
  `fwhm_errs` (the sum's fit). `Row.elements`: per element a dict of `areas`, `errors`, `chi2_dof`, `dof`, `centres`,
  `centre_errs`, `fwhms`, `fwhm_errs`. `Comparison.row(name)`.
- `results` {name: ElementsFit}; `timing` {name: seconds}; `reference`; `words`; `stopped`.
- `points[name] = {'total': stats, 'elements': [stats per element], 'at_bound': [names per point], 'words': [...],
  'deviance': ...}`. stats: dict of per-point arrays: `chi2, dof, n_params, chi2_dof, n, r1 (lag-1), runs_z, area,
  area_err, centre, centre_err, fwhm, fwhm_err, tail, tail_kev, step, bg_at_centre, elastic, compton, shift_kev,
  fitdev` (NaN where none). `'words'` come from `fit.flags` / `fit.point_flags`.
- `curves(name, point, element=None)` -> dict of arrays: `x, data, sigma` (as fitted, escape stripped where that
  preset stripped), `model, background, held` (elastic + Compton together), `core, tail, step, pearson`.
  `background + core + tail + step + held == model`. `pearson` is the fit's own Pearson residual
  (data − model)/√(k·model) on every channel (squares add to chi2_dof · dof): plot it on D1 as the residual.
  `curve(row_or_name, point, element=None)` -> (x, model, background). Both None where there is no fit.
- `delta(name)` -> (Δ Pearson chi2 against the reference, Δ fitted parameters) per point, elements added (D4). All NaN
  where the preset was fitted to other channels than the reference (another window or escape strip).
- `pairs`: list of `Pair(a, b, extra, F, p, median_p)`, only where `presets.nested(a, b)`.
  F = ((χ²a − χ²b)/Δk)/(χ²b/dof_b), p from F(Δk, dof_b). D4's 95 % line: `compare.LINE_P = 0.05`.
- `recommended`, `reason`, `qaic` {name: value} (ranked presets only), `unranked` {name: why}. Ranks only presets fitted
  to the same counts as the reference, by QAIC on the deviance: dev/c + 2k (k counts held shapes once per element; c the
  smallest χ²/dof, at least 1). A preset with fewer parameters within 2 of the lowest wins. Advice for D9, not applied.
- `scatter_source(name, element=None)` -> `{'source': words, 'shape': ScatterShape, 'fitted_by'}` or None (D7).
- `ElementsFit` gains `dof`, `fitted`, `scale` dicts: `{'total': [...], 'each': [[...]]}`. Additive; no number changes.

Not yet in the API: the elastic/Compton split of the held curve (both sizes are in the points' `elastic`/`compton`);
per-point partial results of a preset stopped mid-fit.

## Decisions (made before this plan; carry them out as given)

1. The view is built now against the API and **disabled until the sync**: while `lss_core.fitcore.presets` has no
   callable `compare` (detected with `getattr`), every page says `WAITS_TEXT` on the canvas and the why
   (`mcacompare.WAITS`) in the tooltip, and "Compare" is off, exactly as the Alternative fits waited.
2. Tests use a **test double** (`tests/fake_compare.py`), monkeypatched in as `lss_core.fitcore.presets.compare`. Task 7
   ("after the sync") replaces it with the real compare in an integration test and adds a private real-data test
   (rule 16) for the owner's PC.
3. Controls (spec §4): a multi-select list of presets, by default **the one in use plus built-ins 1, 3 and 5**; in
   `fitcore.presets.BUILT_IN`'s order these are `gauss` ("Gaussian, straight background (rung 1)"), `tail` ("Tail
   (Hypermet)") and `tail-scatter` ("Tail, scatter held (default at the release)"), which is also the window's start
   preset (`mcapresets.start_id()`), so with an unedited default the list starts with three ticked. A reference preset
   combo (default: the one in use). "Compare" / "Stop comparing". The page picker and the point spin box stay.
4. Compare is given what Fit lines' per-element fits get: the plan (`fitlines.plan`, rebuilt by the same call Fit lines
   makes, its window set to Fit lines' `mcaSumScript`), `mcaElementsPlan`, `mcaElementsSeries`,
   `fitlines.elements_dt_factors`, `fitlines.elements_beams`, behind the reader's gate on the held scatter
   (`mcaelements_fit.line_model`), so that a preset compared gives the numbers Fit lines would give with it.
5. The result is kept in memory only (as `AlternativesData` was), keyed with `mcaElementsKeyOf`; another selection makes
   the pages say `AGAIN`, the why in the tooltip.
6. **D9's export, adjusted (flag to the owner):** the brief said "a 'Compare' sheet". The workbook is pinned at seven
   sheets by the owner's rule ("keep the number of sheets ... below 8", `lss_core/workbook.py`'s docstring) and by
   `tests/test_workbook.py` (`4 <= len(book.sheetnames) < 8`) and `tests/test_masks.py` (`== 7`); an eighth sheet
   would break both, and rule 1 forbids weakening them. So "To workbook" saves D9's table as **one saved result of
   kind `'preset compare'`, label `'Compare'`**: one Data row per preset (the six summary numbers), the presets in
   full, the reference and compare's advice in the Saved row's settings. Filter Saved/Data by kind or label to see it.
   If the owner wants a real sheet, that is a separate decision (it changes the workbook's layout for everyone).
7. One colour per preset on every page; legends name the presets; difference axes name their reference.
8. Short labels, the why in tooltips; MANUAL_NOTES lines; one `docs/COMPARISONS.md` row; **no** OUTPUT_DECISIONS row
   (no output number changes: the view is diagnostics, and Fit lines is untouched).
9. Honest gaps: D1 draws the held scatter as one curve (compare does not split elastic and Compton yet); D6 draws no
   rate law's curve (none ships; mcapresets.WAITS); D7's sizing window is not in compare's result, so D7 draws the fit
   window's data, the held curve and the model at the point picked, and says so in its tooltip.
10. The old "Fit alternatives" path (`fit_candidates_series`, which never shipped) is removed in Task 4, its tests
    replaced (a table in Task 4 maps each removed test to its replacement), not weakened.

## File structure

| File | What it holds | Task |
|---|---|---|
| `tests/fake_compare.py` (new) | the test double of `compare` and helpers to install it and make a `CompareData` | 1 |
| `lss_core/mcacompare.py` (new) | the adapter: availability, choices, inputs, the job, `CompareData`, series, D8/D9 rows, the workbook item, `elements_data_of`, `done_text` | 1 |
| `lss_core/plotstyle.py` | `PRESET_COLOURS` (eight); `SHAPE_COLOURS` removed in Task 4 | 1, 4 |
| `lss_core/workbook.py` | `'preset compare'` in `KINDS` | 1 |
| `tests/test_mcacompare.py` (new) | the adapter's tests | 1 |
| `views/mcacompare.py` (new) | pages D1–D5 (Task 2), D6–D9, `COMPARE` and the tooltips (Task 3) | 2, 3 |
| `tests/test_views_mcacompare.py` (new) | the pages, drawn on a bare matplotlib Figure | 2, 3 |
| `mainwindow.py` | the sub-tab, its controls and job; the old path removed; `mcaLinesPlan`; Element checks' preset selector | 4, 5 |
| `views/mcameta.py`, `lss_core/mcameta.py`, `lss_core/procjob.py`, `statusprogress.py` | the Alternative fits removed | 4 |
| `tests/test_gui_mca_compare.py` (new), `tests/test_gui_mca_meta.py`, `tests/test_mcameta.py` | GUI tests; the old tests removed | 4, 5 |
| `expgui/fluo.py`, `tests/test_expgui_fluo_compare.py` (new), `tests/test_expgui_fluo.py` | the layout's tab and selector | 6 |
| `docs/MANUAL_NOTES.md`, `docs/COMPARISONS.md`, `docs/notes/2026-12-14-mca-compare-view.md` (new) | the trail | 4, 5, 6 |
| `tests/test_mcacompare_real.py`, `tests/test_private_mca_compare.py` (new) | after the sync | 7 |

---

### Task 1: the core adapter and the test double

**Files:**
- Create: `tests/fake_compare.py`, `lss_core/mcacompare.py`, `tests/test_mcacompare.py`
- Modify: `lss_core/plotstyle.py:23` (add `PRESET_COLOURS` after `SHAPE_COLOURS`), `lss_core/workbook.py:97` (`KINDS`)

**Interfaces:**
- Consumes: `lss_core.mcapresets` (`BUILT_IN`, `BUILT_IN_TIPS`, `label(preset, modified)`, `same(a, b)`,
  `edits(preset)`, `user_names(store)`, `validate`, `built_in(id)`, `to_json`); `lss_core.mcaelements_fit`
  (`line_model(shape, scatter, beams, centre, window)` -> `(shape, held, beam_kev, edge_kev, scatter_lines, notes)`,
  `centre_of(fo)`, `dt_factors_of(dt, elements, spectra, P)`, `_step(d)`, `from_fitcore(fc, elements, steps,
  sum_result)`); `lss_core.mcaelements_store` (`_arr(v, P)`, `build(fit, frame, q, energy)`);
  `lss_core.fitlines.Plan` (fields `data`, `options`, ...).
- Produces (later tasks rely on these exact names):
  - `mcacompare.WAITS`, `DEFAULT_IDS = ('gauss', 'tail', 'tail-scatter')`, `MAX_PRESETS` (8), `LINE_P` (0.05),
    `KIND = 'preset compare'`, `LABEL = 'Compare'`, `import_error`.
  - `compare_function() -> callable or None`, `available() -> bool`.
  - `Choice(name, preset, tip)`; `named(preset, name) -> dict`; `choices(in_use, store=None) -> (list[Choice],
    in_use_name)`; `default_picks(choices, in_use_name) -> list[str]` (in the list's order).
  - `CompareInputs` (fields below); `inputs(presets, plan, spectra, dt=None, beams=None, reference=None)`.
  - `compare_job(progress, inp)` (module-level, for `procjob`).
  - `CompareData` with `.P`, `.colour(name)`, `.row(name)`, `.rname(name)`, `.ok(name)`, `.drawn()`,
    `.failed_names()`, `.scatter_names()`; `build(cmp, inp, frame, x, rates=None, seconds=nan, stopped=False,
    line_p=None)`.
  - Series: `stat(cd, name, key, element=None)`, `row_series(cd, name, field)`, `along(cd, name)` (keys `area`, `err`,
    `vs_ref_pct`, `vs_ref_sigma`, `median_pct`, `chi2_dof`), `point_lists(cd, name, key)`, `bound_mask(cd, name)`,
    `curves(cd, name, i, element=None)`, `tops(cd, name)`, `delta(cd, name)`, `nested_pairs(cd)`,
    `lr_line(cd, name)`, `source(cd, name)`.
  - Rows: `HEALTH_KEYS`, `HEALTH_HEADS`, `health_rows(cd)`; `SUMMARY_KEYS`, `SUMMARY_HEADS`, `summary_rows(cd)`;
    `workbook_item(cd, scans)`; `elements_data_of(cd, name, q, energy)`; `done_text(cd)`.
  - `plotstyle.PRESET_COLOURS` (eight colours, none black).
  - In `tests/fake_compare.py`: `fake_compare(...)`, `install(monkeypatch, **kw)`, `remove(monkeypatch)`,
    `real_fit(preset, spectra, elements, line_options)`, `synthetic_plan(P=4)`, `compare_data(monkeypatch, ...)`.

- [ ] **Step 1: Add the preset colours and the workbook kind**

In `lss_core/plotstyle.py`, after the `SHAPE_COLOURS` lines (23–25), add:

```python
PRESET_COLOURS = ('#4477aa', '#cc3311', '#228833', '#aa3377', '#ee7733', '#66ccee', '#009988', '#ee3377')
#   the MCA tab's Compare presets (#636 §4): preset i of a comparison is PRESET_COLOURS[i], the same on every page; Paul
#   Tol's bright and vibrant sets, none black (the data are) and none light enough to fade as a thin line on white; the
#   first five are the Alternative fits' shape colours it replaced; eight, so at most eight presets are compared at once
```

In `lss_core/workbook.py`, in `KINDS` (line 97), add `'preset compare'` before `'note'`, and add to the comment block
under it:

```python
#                                         'preset compare': the MCA tab's Compare presets' summary table (D9), one Data
#                                         row per preset (lss_core.mcacompare.workbook_item, #636 §4)
```

- [ ] **Step 2: Write the test double `tests/fake_compare.py`**

```python
"""A test double of fitbench's ``lss_core.fitcore.presets.compare`` (#636 §4, the MCA tab's Compare presets; gidder's
settled API of 2026-12-14), used until gidder's sync brings the real one into ``lss_core/fitcore/presets.py``.
Nothing under ``lss_core/fitcore/`` is edited: ``install(monkeypatch)`` sets ``presets.compare`` for one test and
``remove(monkeypatch)`` takes it away (the view then waits).

Its numbers are synthetic and simple, made from the spectra it is given, so that the pages have something to draw and
the tests can check them by hand: preset k's area at point i is the counts in Fit lines' window times the channel width
times (1 + 0.01 k); its chi2/dof 1 + 0.1 k + 0.01 i; its lag-1 correlation 0.05 k and runs z 0.2 k; 5 + k fitted
parameters. A preset with the tail on has its tail at its bound at point 0; preset 1 is pulled at point 1; preset 2 has
no area error at point 2. Every class is module-level, so that the result pickles as the real one must."""
import collections
import dataclasses
import functools
import time

import numpy as np

from lss_core import fitlines
from lss_core import progress as progressmod
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as fp

Pair = collections.namedtuple('Pair', 'a b extra F p median_p')
LINE_P = 0.05
STAT_KEYS = ('chi2', 'dof', 'n_params', 'chi2_dof', 'n', 'r1', 'runs_z', 'area', 'area_err', 'centre', 'centre_err',
             'fwhm', 'fwhm_err', 'tail', 'tail_kev', 'step', 'bg_at_centre', 'elastic', 'compton', 'shift_kev',
             'fitdev')
ROW_KEYS = ('areas', 'errors', 'chi2_dof', 'centres', 'centre_errs', 'fwhms', 'fwhm_errs')


@dataclasses.dataclass
class FakeShape:
    """A stand-in for fitcore's ScatterShape: the below-edge source's energies, its counts and its shape fit."""
    x: np.ndarray
    data: np.ndarray
    model: np.ndarray


@dataclasses.dataclass
class FakeRow:
    name: str
    preset: dict
    words: list
    failed: str
    seconds: float
    fit: object
    areas: np.ndarray
    errors: np.ndarray
    chi2_dof: np.ndarray
    centres: np.ndarray
    centre_errs: np.ndarray
    fwhms: np.ndarray
    fwhm_errs: np.ndarray
    elements: list


@dataclasses.dataclass
class FakeComparison:
    rows: list
    points: dict
    reference: str
    words: list
    stopped: bool
    pairs: list
    recommended: str
    reason: str
    qaic: dict
    unranked: dict
    store: dict            # (name, point) -> the curves' arrays
    sources: dict          # name -> scatter_source's dict, or None

    @property
    def results(self):
        return {r.name: r.fit for r in self.rows}

    @property
    def timing(self):
        return {r.name: r.seconds for r in self.rows}

    def row(self, name):
        return next(r for r in self.rows if r.name == name)

    def curves(self, name, point, element=None):
        c = self.store.get((name, int(point)))
        return None if c is None else {k: np.array(v, copy=True) for k, v in c.items()}

    def curve(self, row_or_name, point, element=None):
        c = self.curves(getattr(row_or_name, 'name', row_or_name), point, element)
        return None if c is None else (c['x'], c['model'], c['background'])

    def delta(self, name):
        a, r = self.points.get(name), self.points.get(self.reference)
        if a is None or r is None:
            P = len(self.rows[0].areas) if self.rows else 0
            return np.full(P, np.nan), np.full(P, np.nan)
        return (a['total']['chi2'] - r['total']['chi2'], a['total']['n_params'] - r['total']['n_params'])

    def scatter_source(self, name, element=None):
        return self.sources.get(name)


def _name(p, k):
    if isinstance(p, dict):
        return str((p.get('meta') or {}).get('name') or 'preset %d' % (k + 1))
    b = fp.built_in(p)
    return b['meta']['name'] if b else str(p)


def _preset(p):
    return fp.validate(p if isinstance(p, dict) else (fp.built_in(p) or {}))[0]


def _empty_row(name, pre, failed, P, E):
    nan = np.full(P, np.nan)
    return FakeRow(name, pre, [], failed, 0.0, None, *(nan.copy() for _ in ROW_KEYS),
                   elements=[{k: nan.copy() for k in ROW_KEYS + ('dof',)} for _ in range(E)])


def fake_compare(presets, spectra, total=None, *, elements=None, line_options=None, beam_kev=None, edge_kev=None,
                 rates=None, dt_factors=None, scatter_lines=None, reference=None, progress=None, gate=None,
                 fit_factory=None, fail=(), calls=None):
    """The double. ``gate``: dict(reached, go) of threading Events: after the first preset it sets ``reached`` and waits
    for ``go`` (a Stop pressed exactly then; 30 s guard). ``fit_factory(preset, spectra, elements, line_options)``
    makes Row.fit (default None). ``fail``: names whose row fails ('ValueError: a test failure'). ``calls``: a list the
    double appends its arguments to (as a dict)."""
    if calls is not None:
        calls.append(dict(presets=presets, spectra=spectra, total=total, elements=elements, line_options=line_options,
                          beam_kev=beam_kev, edge_kev=edge_kev, rates=rates, dt_factors=dt_factors,
                          scatter_lines=scatter_lines, reference=reference))
    prog = progressmod.ensure(progress)
    names = [_name(q, k) for k, q in enumerate(presets)]
    valid = [_preset(q) for q in presets]
    P = len(spectra)
    E = len(elements) if elements else 1
    x = np.asarray(spectra[0], float)[:, 0]
    xr = getattr(line_options, 'x_range', None)
    lo, hi = (min(xr), max(xr)) if xr else (float(x.min()), float(x.max()))
    inw = (x >= lo) & (x <= hi)
    step = float(np.median(np.diff(x)))
    prog.start(len(presets), 'Comparing presets')
    rows, points, store, sources = [], {}, {}, {}
    stopped = False
    for k, (name, pre) in enumerate(zip(names, valid)):
        if not stopped:
            try:
                prog.check()
            except progressmod.Cancelled:
                stopped = True
        if stopped:
            rows.append(_empty_row(name, pre, 'stopped', P, E))
            continue
        if name in fail:
            rows.append(_empty_row(name, pre, 'ValueError: a test failure', P, E))
            continue
        t0 = time.perf_counter()
        tail_on, step_on = pre['line']['tail']['on'], pre['line']['step']['on']
        held = pre['background']['scatter']['on']
        f = 1.0 + 0.01 * k
        st = {key: np.full(P, np.nan) for key in STAT_KEYS}
        words, bound = [], []
        n = int(inw.sum())
        for i, d in enumerate(spectra):
            d = np.asarray(d, float)
            xi, y = d[inw, 0], d[inw, 1]
            bg = float(np.median(np.concatenate([y[:3], y[-3:]])))
            core = np.maximum(y - bg, 0.0) / f
            tail = 0.05 * core if tail_on else np.zeros_like(core)
            stp = np.full_like(core, 0.01 * bg) if step_on else np.zeros_like(core)
            hc = np.full_like(core, 0.02 * bg) if held else np.zeros_like(core)
            back = np.full_like(core, bg) - stp - hc
            model = back + core + tail + stp + hc
            store[(name, i)] = dict(x=xi, data=y, sigma=np.sqrt(np.maximum(y, 1.0)), model=model, background=back,
                                    held=hc, core=core, tail=tail, step=stp,
                                    pearson=(y - model) / np.sqrt(np.maximum(model, 1.0)))
            npar = 5 + k
            c = 1.0 + 0.1 * k + 0.01 * i
            st['n'][i], st['n_params'][i], st['dof'][i] = n, npar, n - npar
            st['chi2_dof'][i], st['chi2'][i] = c, c * (n - npar)
            st['r1'][i], st['runs_z'][i] = 0.05 * k, 0.2 * k
            st['area'][i] = float(y.sum() * step * f)
            st['area_err'][i] = np.nan if (k == 2 and i == 2) else float(np.sqrt(y.sum()) * step)
            st['centre'][i], st['centre_err'][i] = float(xi[np.argmax(y)]), 0.001
            st['fwhm'][i], st['fwhm_err'][i] = 0.15 + 0.001 * k, 0.002
            st['bg_at_centre'][i] = bg
            if tail_on:
                st['tail'][i], st['tail_kev'][i] = 0.1 + 0.05 * k, 0.05
            if step_on:
                st['step'][i] = 0.002
            if held:
                st['elastic'][i], st['compton'][i] = 10.0 + i, 20.0 + i
                st['shift_kev'][i], st['fitdev'][i] = 0.001 * i, 1.1
            bound.append(['tail'] if (tail_on and i == 0) else [])
            words.append(['fake words %s %d' % (name, i + 1)] + (['pulled: centre'] if (k == 1 and i == 1) else []))
        points[name] = dict(total=st, elements=[{kk: v.copy() for kk, v in st.items()} for _ in range(E)],
                            at_bound=bound, words=words, deviance=st['chi2'].copy())
        el = dict(areas=st['area'] / E, errors=st['area_err'] / np.sqrt(E), chi2_dof=st['chi2_dof'].copy(),
                  dof=st['dof'].copy(), centres=st['centre'].copy(), centre_errs=st['centre_err'].copy(),
                  fwhms=st['fwhm'].copy(), fwhm_errs=st['fwhm_err'].copy())
        fit = fit_factory(pre, spectra, elements, line_options) if fit_factory is not None else None
        rows.append(FakeRow(name, pre, ['fake row words'], '', time.perf_counter() - t0, fit, st['area'].copy(),
                            st['area_err'].copy(), st['chi2_dof'].copy(), st['centre'].copy(),
                            st['centre_err'].copy(), st['fwhm'].copy(), st['fwhm_err'].copy(),
                            [dict(el) for _ in range(E)]))
        if held:
            sx = np.linspace(lo, hi, 50)
            sd = 100.0 + 10.0 * np.exp(-0.5 * ((sx - hi) / 0.1) ** 2)
            first = next(nm for nm, q in zip(names, valid) if q['background']['scatter']['on'])
            sources[name] = dict(source='the below-edge sum of 2 points (test double)',
                                 shape=FakeShape(sx, sd, sd * 0.99), fitted_by=first)
        else:
            sources[name] = None
        try:
            prog.update(done=k + 1, total=len(presets))
        except progressmod.Cancelled:
            pass                          # the next check says so
        if gate is not None and k == 0:
            gate['reached'].set()
            assert gate['go'].wait(30), 'the test never pressed Stop'
    ok = [r.name for r in rows if not r.failed]
    ref = reference if reference in ok else (ok[0] if ok else (names[0] if names else ''))
    said = ['fake comparison'] + (['the reference %r was replaced by %r' % (reference, ref)]
                                  if reference is not None and reference != ref else [])
    pairs = []
    for a, pa in zip(names, valid):
        for b, pb in zip(names, valid):
            if a != b and a in ok and b in ok and fp.nested(pa, pb):
                pairs.append(Pair(a, b, int(points[b]['total']['n_params'][0] - points[a]['total']['n_params'][0]),
                                  1.5, 0.2, 0.3))
    return FakeComparison(rows=rows, points=points, reference=ref, words=said, stopped=stopped, pairs=pairs,
                          recommended=ref, reason='the test double recommends the reference',
                          qaic={nm: 100.0 + k for k, nm in enumerate(names) if nm in ok},
                          unranked={r.name: r.failed for r in rows if r.failed}, store=store, sources=sources)


fake_compare.LINE_P = LINE_P


def install(monkeypatch, **kw):
    """Put the double (with ``kw``: gate, fit_factory, fail, calls) in place of ``presets.compare``; returns it."""
    fn = functools.partial(fake_compare, **kw) if kw else fake_compare
    if kw:
        fn.LINE_P = LINE_P
    monkeypatch.setattr(fp, 'compare', fn, raising=False)
    return fn


def remove(monkeypatch):
    """No ``presets.compare`` (as before gidder's sync, whatever is there now)."""
    monkeypatch.delattr(fp, 'compare', raising=False)


def real_fit(preset, spectra, elements, line_options):
    """A fit_factory that makes Row.fit a real fitcore ElementsFit (rung 1, no scatter), for Element checks' preset
    selector: the elements' series as compare is given them, the sum ``spectra``."""
    from lss_core.fitcore import elements as fe
    eo = fe.ElementsOptions(line_options=line_options, shape='gauss', scatter='none')
    return fe.fit_elements(list(elements), list(spectra), eo)


def synthetic_plan(P=4):
    """(a fitlines.Plan of P synthetic spectra, a line at 5 keV over a flat 25, the window 4.6-5.4 keV; {element:
    [its half of each spectrum]} for elements 1 and 2)."""
    x = np.linspace(4.0, 6.0, 200)
    data = []
    for i in range(P):
        y = np.round(1000.0 * (i + 1) * np.exp(-0.5 * ((x - 5.0) / 0.06) ** 2) + 25.0)
        data.append(np.column_stack([x, y, np.sqrt(np.maximum(y, 1.0))]))
    plan = fitlines.Plan(data=data, options=peaks.FitOptions(x_range=(4.6, 5.4)), fit={},
                         line_opts={'noise_kev': None}, noise_set=False, beam_kev=None, beam_from='',
                         recommended=False)
    halves = {e: [np.column_stack([d[:, 0], d[:, 1] / 2.0, d[:, 2] / np.sqrt(2.0)]) for d in data] for e in (1, 2)}
    return plan, halves


def compare_data(monkeypatch, ids=('gauss', 'tail', 'tail-scatter'), presets=None, P=4, rates=True, reference=None,
                 **kw):
    """A CompareData made by the double on ``synthetic_plan(P)``: built-ins ``ids`` by their labels, or ``presets``
    ([(name, dict)]); the summed rate 0.05-0.2 Mcps (``rates``) or None."""
    from lss_core import mcacompare, mcapresets
    install(monkeypatch, **kw)
    plan, spectra = synthetic_plan(P)
    if presets is None:
        presets = [(mcapresets.label(mcapresets.built_in(i), False), mcapresets.built_in(i)) for i in ids]
    named = [mcacompare.named(p, n) for n, p in presets]
    inp = mcacompare.inputs(named, plan, spectra, {e: [1.0] * P for e in spectra}, None,
                            reference or named[0]['meta']['name'])
    cmp = mcacompare.compare_job(progressmod.Progress('test'), inp)
    frame = np.arange(1.0, P + 1)
    x = dict(frame=frame, q=0.01 + 0.005 * np.arange(P), energy=np.full(P, 10.0))
    return mcacompare.build(cmp, inp, frame, x, rates=np.linspace(0.05, 0.2, P) if rates else None, seconds=1.5,
                            line_p=LINE_P)
```

- [ ] **Step 3: Write the failing tests `tests/test_mcacompare.py`**

```python
"""#636 §4, the MCA tab's Compare presets, task 1: the GUI-free adapter (lss_core.mcacompare) on a test double of
fitbench's presets.compare (tests/fake_compare.py; the real one comes with gidder's sync). No fit is made here."""
import pickle
import threading
import types

import numpy as np
import pytest
from scipy import stats

import fake_compare as FC
from lss_core import mcacompare as MC
from lss_core import mcapresets
from lss_core import plotstyle
from lss_core import procjob
from lss_core import progress as pg
from lss_core import workbook as workbookmod

LABEL = {i: mcapresets.label(mcapresets.built_in(i), False) for i in ('gauss', 'gauss-step', 'tail', 'gauss-scatter',
                                                                     'tail-scatter', 'tail-scatter-rate')}


def test_off_without_compare_and_on_with_it(monkeypatch):
    FC.remove(monkeypatch)
    assert MC.available() is False and MC.compare_function() is None
    plan, sp = FC.synthetic_plan(2)
    inp = MC.inputs([MC.named(mcapresets.built_in('gauss'), 'g')], plan, sp)
    with pytest.raises(ImportError, match='gidder'):
        MC.compare_job(pg.Progress('t'), inp)
    fn = FC.install(monkeypatch)
    assert MC.available() is True and MC.compare_function() is fn
    assert MC.WAITS == "waits for fitbench's presets.compare (xrf-fitbench, gidder's sync)"


def test_a_presets_module_that_fails_to_import_is_off_and_says_why(monkeypatch):
    real = MC.importlib.import_module

    def broken(name, *a, **k):
        if name == MC.PRESETS_MODULE:
            raise RuntimeError('a broken sync')
        return real(name, *a, **k)
    monkeypatch.setattr(MC.importlib, 'import_module', broken)
    assert MC.available() is False and 'a broken sync' in MC.import_error
    monkeypatch.setattr(MC.importlib, 'import_module', real)
    FC.install(monkeypatch)
    assert MC.available() is True and MC.import_error is None


def test_the_default_ids_are_built_ins_1_3_and_5():
    assert MC.DEFAULT_IDS == tuple(mcapresets.BUILT_IN[k]['meta']['id'] for k in (0, 2, 4))
    assert MC.DEFAULT_IDS == ('gauss', 'tail', 'tail-scatter')
    assert MC.MAX_PRESETS == len(plotstyle.PRESET_COLOURS) == 8
    assert len(set(plotstyle.PRESET_COLOURS)) == 8 and not {'k', '#000000'} & set(plotstyle.PRESET_COLOURS)


def test_choices_for_an_unedited_built_in_in_use():
    store, _ = mcapresets.save_user({}, 'mine', mcapresets.built_in('tail'))
    cs, used = MC.choices(mcapresets.built_in('tail-scatter'), store)
    assert [c.name for c in cs] == [LABEL[i] for i in LABEL] + ['mine']
    assert used == LABEL['tail-scatter']
    assert all(c.preset['meta']['name'] == c.name for c in cs)
    assert cs[0].tip == mcapresets.BUILT_IN_TIPS['gauss'] and cs[-1].tip
    assert MC.default_picks(cs, used) == [LABEL['gauss'], LABEL['tail'], LABEL['tail-scatter']]   # the list's order


def test_an_edited_preset_in_use_is_an_item_of_its_own_first():
    p = mcapresets.built_in('tail-scatter')
    p['background']['terms'] = ['constant']
    cs, used = MC.choices(p, {})
    assert used == cs[0].name and used.startswith('In use: ') and '(modified)' in used
    assert mcapresets.same(cs[0].preset, p) and 'terms: constant' in cs[0].tip
    assert MC.default_picks(cs, used) == [used, LABEL['gauss'], LABEL['tail'], LABEL['tail-scatter']]
    cs2, used2 = MC.choices(p, {'%s' % used: p})          # a user preset of that very name: names stay unique
    assert len({c.name for c in cs2}) == len(cs2)


def test_a_saved_user_preset_in_use_is_its_own_item():
    mine = mcapresets.built_in('gauss')
    mine['line']['pull_centre_ev'] = 5.0
    store, _ = mcapresets.save_user({}, 'mine', mine)
    cs, used = MC.choices(store['mine'], store)
    assert used == 'mine' and not cs[0].name.startswith('In use')


def _inputs(monkeypatch, beams=None, P=3):
    plan, sp = FC.synthetic_plan(P)
    ps = [MC.named(mcapresets.built_in(i), LABEL[i]) for i in MC.DEFAULT_IDS]
    return plan, sp, MC.inputs(ps, plan, sp, {1: [1.0, 1.01, 1.02][:P], 2: [1.0] * P}, beams)


def test_inputs_are_fit_lines_per_element_inputs(monkeypatch):
    plan, sp, inp = _inputs(monkeypatch)
    assert [p['meta']['name'] for p in inp.presets] == [LABEL[i] for i in MC.DEFAULT_IDS]
    assert inp.spectra is not plan.data and all(np.array_equal(a, b) for a, b in zip(inp.spectra, plan.data))
    assert inp.numbers == (1, 2) and len(inp.elements) == 2
    assert all(np.array_equal(inp.elements[k][i], sp[e][i]) for k, e in enumerate((1, 2)) for i in range(3))
    assert inp.line_options is plan.options
    assert inp.dt_factors.shape == (2, 3) and inp.dt_factors[0, 2] == pytest.approx(1.02)
    assert inp.reference == LABEL['gauss']                       # no reference given: the first
    assert inp.beam_kev is None and inp.edge_kev is None and inp.scatter_lines is None
    assert any('no beam energy for every point' in n for n in inp.notes)
    pickle.loads(pickle.dumps(inp))


def test_the_gate_on_the_held_scatter_passes_its_beams_edge_and_lines(monkeypatch):
    seen = []

    def gate(shape, scatter, beams, centre, window):
        seen.append((shape, scatter, list(beams), centre, window))
        return shape, 'model', np.asarray(beams, float), 4.9, [(4.9, [(5.0, 1.0)])], []
    monkeypatch.setattr(MC.mcaelements_fit, 'line_model', gate)
    _plan, _sp, inp = _inputs(monkeypatch, beams=[4.8, 5.0, 5.2])
    assert seen == [('tail', 'model', [4.8, 5.0, 5.2], 5.0, (4.6, 5.4))]
    assert np.allclose(inp.beam_kev, [4.8, 5.0, 5.2]) and inp.edge_kev == 4.9
    assert inp.scatter_lines == [(4.9, [(5.0, 1.0)])]


def test_no_element_series_compares_the_sum_as_one_element(monkeypatch):
    plan, _sp = FC.synthetic_plan(2)
    inp = MC.inputs([MC.named(mcapresets.built_in('gauss'), 'g')], plan, {}, None)
    assert inp.elements is None and inp.numbers == () and inp.dt_factors is None


def test_the_job_calls_compare_and_its_result_pickles(monkeypatch):
    calls = []
    FC.install(monkeypatch, calls=calls)
    _plan, _sp, inp = _inputs(monkeypatch)
    cmp = MC.compare_job(pg.Progress('t'), inp)
    assert len(calls) == 1
    c = calls[0]
    assert c['presets'] is inp.presets and c['spectra'] is inp.spectra and c['total'] is None
    assert c['elements'] is inp.elements and c['line_options'] is inp.line_options and c['rates'] is None
    assert c['dt_factors'] is inp.dt_factors and c['reference'] == inp.reference
    assert [r.name for r in cmp.rows] == [p['meta']['name'] for p in inp.presets]
    back = pickle.loads(pickle.dumps(cmp))
    assert np.array_equal(back.rows[1].areas, cmp.rows[1].areas)


def test_a_stop_keeps_the_presets_finished(monkeypatch):
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    _plan, _sp, inp = _inputs(monkeypatch)
    t = procjob.start(MC.compare_job, (inp,), label='cmp', soft_stop_s=procjob.SOFT_STOP_S)
    try:
        assert gate['reached'].wait(30)
        t.cancel()
    finally:
        gate['go'].set()
    cmp = t.get(30)
    assert t.error is None and cmp.stopped
    assert [r.failed for r in cmp.rows] == ['', 'stopped', 'stopped']


def test_build_keeps_the_rows_names_reference_and_steps(monkeypatch):
    cd = FC.compare_data(monkeypatch, reference=LABEL['tail'])
    assert cd.names == tuple(LABEL[i] for i in MC.DEFAULT_IDS) and cd.row_names == cd.names
    assert cd.reference == LABEL['tail'] and cd.P == 4 and cd.numbers == (1, 2)
    assert [cd.colour(n) for n in cd.names] == list(plotstyle.PRESET_COLOURS[:3])
    assert cd.drawn() == list(cd.names) and cd.failed_names() == []
    assert cd.scatter_names() == [LABEL['tail-scatter']]
    assert np.allclose(cd.steps[1], cd.steps[2]) and np.isfinite(cd.sum_step)
    assert cd.seconds == 1.5 and not cd.stopped and cd.line_p == 0.05
    assert np.allclose(cd.rates, np.linspace(0.05, 0.2, 4))


def test_build_refuses_rows_not_one_per_preset(monkeypatch):
    FC.install(monkeypatch)
    _plan, _sp, inp = _inputs(monkeypatch)
    cmp = MC.compare_job(pg.Progress('t'), inp)
    cmp.rows = cmp.rows[:2]
    with pytest.raises(ValueError, match='2 rows for 3 presets'):
        MC.build(cmp, inp, [1, 2, 3], {})


def test_along_by_hand(monkeypatch):
    cd = FC.compare_data(monkeypatch)          # reference: the first, gauss; areas (1 + 0.01 k) times the same
    g, t = MC.along(cd, cd.names[0]), MC.along(cd, cd.names[1])
    assert np.allclose(g['vs_ref_pct'], 0.0) and np.allclose(t['vs_ref_pct'], 1.0)
    assert np.allclose(t['vs_ref_sigma'], (t['area'] - g['area']) / g['err'])
    a = t['area']
    assert np.allclose(t['median_pct'], 100.0 * (a / np.median(a) - 1.0))
    assert np.allclose(t['chi2_dof'], 1.1 + 0.01 * np.arange(4))


def test_stats_lists_bounds_and_curves(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    g, t, ts = cd.names
    assert np.isnan(MC.stat(cd, g, 'tail')).all() and np.allclose(MC.stat(cd, t, 'tail'), 0.15)
    assert np.allclose(MC.stat(cd, ts, 'elastic'), 10.0 + np.arange(4))
    assert MC.point_lists(cd, t, 'at_bound') == [['tail'], [], [], []]
    assert MC.bound_mask(cd, g).tolist() == [False] * 4 and MC.bound_mask(cd, t).tolist() == [True, False, False, False]
    assert MC.point_lists(cd, t, 'words')[1] == ['fake words %s 2' % t, 'pulled: centre']
    c = MC.curves(cd, ts, 2)
    assert np.allclose(c['background'] + c['core'] + c['tail'] + c['step'] + c['held'], c['model'])
    top = MC.tops(cd, g)
    assert np.allclose(top, [np.nanmax(MC.curves(cd, g, i)['model']) for i in range(4)])
    d, k = MC.delta(cd, t)
    assert np.allclose(k, 1.0) and np.isfinite(d).all()


def test_the_likelihood_ratio_line_only_on_nested_pairs(monkeypatch):
    free = mcapresets.built_in('gauss')
    free['line']['tail'] = {'on': True, 'held': False}
    cd = FC.compare_data(monkeypatch, presets=[('G', mcapresets.built_in('gauss')), ('Tail free', free),
                                               ('T', mcapresets.built_in('tail'))])
    assert [(a, b) for a, b, _p in MC.nested_pairs(cd)] == [('G', 'Tail free')]
    y, pair = MC.lr_line(cd, 'Tail free')        # the reference G is nested in it: Δχ² below 0 is the extra's gain
    assert y == pytest.approx(-stats.chi2.ppf(0.95, 1)) and pair.median_p == 0.3
    assert MC.lr_line(cd, 'T') is None and MC.lr_line(cd, 'G') is None


def test_the_scatter_source(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    s = MC.source(cd, cd.names[2])
    assert s['words'].startswith('the below-edge sum') and s['fitted_by'] == cd.names[2]
    assert np.allclose(s['resid'], (s['data'] - s['model']) / np.sqrt(s['model']))
    assert MC.source(cd, cd.names[0]) is None


def test_health_and_summary_rows(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    g, t, ts = cd.names
    h = {r['preset']: r for r in MC.health_rows(cd)}
    assert h[t]['at_bound'] == 1 and h[t]['pulled'] == 1 and h[g]['at_bound'] == 0
    assert h[ts]['no_error'] == 1 and h[g]['no_error'] == 0 and h[g]['failed'] == ''
    assert [k for k in MC.HEALTH_KEYS] == ['at_bound', 'not_converged', 'no_error', 'pulled', 'seconds']
    s = {r['preset']: r for r in MC.summary_rows(cd)}
    assert s[g]['area_vs_ref_pct'] == pytest.approx(0.0) and s[t]['area_vs_ref_pct'] == pytest.approx(1.0)
    assert s[t]['chi2_dof'] == pytest.approx(np.median(1.1 + 0.01 * np.arange(4)))
    assert s[t]['abs_r1'] == pytest.approx(0.05) and s[ts]['runs_z'] == pytest.approx(0.4)
    assert s[g]['reference'] and s[g]['recommended'] and not s[t]['recommended']
    assert s[t]['qaic'] == pytest.approx(101.0)
    assert MC.SUMMARY_KEYS == ('area_vs_ref_pct', 'chi2_dof', 'abs_r1', 'runs_z', 'at_bound', 'seconds')


def test_a_failed_preset_is_kept_as_a_row_and_not_drawn(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(LABEL['tail'],))
    assert cd.failed_names() == [LABEL['tail']] and LABEL['tail'] not in cd.drawn()
    assert MC.curves(cd, LABEL['tail'], 0) is None
    s = {r['preset']: r for r in MC.summary_rows(cd)}
    assert s[LABEL['tail']]['failed'] == 'ValueError: a test failure' and np.isnan(s[LABEL['tail']]['chi2_dof'])


def test_the_workbook_item_round_trips_and_the_workbook_keeps_seven_sheets(monkeypatch, tmp_path):
    cd = FC.compare_data(monkeypatch)
    item = MC.workbook_item(cd, [12, 11])
    assert item['label'] == 'Compare' and item['columns'] == list(MC.SUMMARY_KEYS) and item['scans'] == [11, 12]
    assert MC.KIND == 'preset compare' and MC.KIND in workbookmod.KINDS
    wb = workbookmod.Workbook(str(tmp_path / 'x_reader.xlsx'))
    rid = wb.add_result(MC.KIND, **item)
    wb.save()
    back = workbookmod.Workbook(str(tmp_path / 'x_reader.xlsx'))
    assert back.wb.sheetnames == list(workbookmod.SHEETS)
    data = np.asarray(back.data(rid), float)
    assert data.shape[0] == 3
    import json
    st = json.loads(back.results(kind=MC.KIND)[0]['settings'])
    assert st['presets'] == list(cd.names) and st['reference'] == cd.reference
    assert st['recommended'] == cd.reference and len(st['preset_json']) == 3
    assert mcapresets.same(mcapresets.from_json(st['preset_json'][1]), mcapresets.built_in('tail'))


def test_elements_data_of_a_preset_with_a_fit(monkeypatch):
    cd = FC.compare_data(monkeypatch, P=3, fit_factory=FC.real_fit)
    d = MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy'])
    assert d is not None and d.elements == (1, 2) and np.allclose(d.frame, [1, 2, 3])
    for e in (1, 2):                 # the line stands at every point: an area over the channel width, finite
        assert np.isfinite(d.each[e]['I']).all() and (d.each[e]['I'] > 0).all()
    from lss_core import mcameta
    meta = mcameta.element_checks(d)
    assert np.isfinite(meta['fwhm_ev'][1]).all()


def test_elements_data_of_none_without_a_fit(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    assert MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy']) is None


def test_done_text(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    text = MC.done_text(cd)
    assert text.startswith('Compare: 3 of 3 presets fitted') and 'reference %s' % cd.reference in text
    assert "Fit lines' results are unchanged" in text
    cd.stopped = True
    assert '(stopped)' in MC.done_text(cd)
```

- [ ] **Step 4: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_mcacompare.py -n 4 -q`
Expected: errors, `ModuleNotFoundError: No module named 'lss_core.mcacompare'`.

- [ ] **Step 5: Write `lss_core/mcacompare.py`**

```python
"""The MCA tab's "Compare presets" (#636 §4, the spec of the MCA fit options as presets): the presets the user picks,
fitted on the spectra Fit lines fitted by fitbench's ``fitcore.presets.compare`` (gidder's), for the pages D1 to D9
(views/mcacompare.py). GUI-free. No fit and no statistic of a fit is made here: every number is compare's, and the
pages' series are read from its Comparison (the one quantile here is the likelihood-ratio line's reference value).

- ``available()``: whether ``lss_core.fitcore.presets`` has ``compare`` yet; it comes with gidder's sync, and until
  then the view says ``WAITS``.
- ``choices(in_use, store)``: the presets offered, ``default_picks`` (the one in use plus built-ins 1, 3 and 5,
  ``DEFAULT_IDS``) and the name of the one in use.
- ``inputs(...)``: what compare is given, from Fit lines' plan and the per-element series exactly as Fit lines' own
  per-element fits are given them (``fitlines.elements_options``; the reader's gate on the held scatter,
  ``mcaelements_fit.line_model``), so that a preset compared gives the numbers Fit lines would give with it.
- ``compare_job(progress, inp)``: the module-level job for ``procjob`` (a process of its own; Stop keeps the presets
  finished: the Comparison comes back with ``stopped`` True).
- ``build(...)``: the kept record, ``CompareData`` (in memory only), keyed by the window to the spectra on show.
- The pages' series (``stat``, ``along``, ``tops``, ``delta``, ``lr_line``, ``source``), the D8 and D9 rows
  (``health_rows``, ``summary_rows``), D9's workbook item (``workbook_item``: a saved result of kind 'preset compare',
  since the workbook keeps seven sheets), one preset's ElementsData for Element checks (``elements_data_of``) and the
  message after a comparison (``done_text``).
"""
import copy
import dataclasses
import importlib
import math

import numpy as np

from . import mcaelements_fit, mcaelements_store, mcapresets, plotstyle
from .mcaelements_store import _arr

PRESETS_MODULE = 'lss_core.fitcore.presets'
WAITS = "waits for fitbench's presets.compare (xrf-fitbench, gidder's sync)"
DEFAULT_IDS = ('gauss', 'tail', 'tail-scatter')     # built-ins 1, 3 and 5 of fitcore.presets.BUILT_IN (spec §4)
MAX_PRESETS = len(plotstyle.PRESET_COLOURS)         # one colour each
LINE_P = 0.05                                       # D4's line where compare gives no LINE_P
KIND = 'preset compare'                             # D9's workbook result
LABEL = 'Compare'

import_error = None   #: why the last import of the presets module failed otherwise than ImportError, else None


def compare_function():
    """fitbench's ``compare`` (``lss_core.fitcore.presets.compare``), or None while it is not there. A module that
    raises anything but ImportError is taken as not there, so the window stays up and says ``WAITS``; the error is
    kept in ``import_error``, which says what the last attempt gave (None after a success or a plain ImportError)."""
    global import_error
    try:
        m = importlib.import_module(PRESETS_MODULE)
    except ImportError:
        import_error = None
        return None
    except Exception as e:                       # a broken sync: off, and say why
        import_error = '%s: %s' % (type(e).__name__, e)
        return None
    import_error = None
    fn = getattr(m, 'compare', None)
    return fn if callable(fn) else None


def available():
    return compare_function() is not None


# ---- the presets offered --------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Choice:
    name: str        #: unique: the list's text, the legends' and compare's preset name
    preset: dict     #: validated, ``meta['name']`` set to ``name``
    tip: str         #: the list item's tooltip: fitcore's tip of a built-in, the edits of the others


def named(preset, name):
    """A validated deep copy of ``preset`` whose ``meta['name']`` is ``name`` (the name compare reports it by)."""
    q = copy.deepcopy(mcapresets.validate(preset)[0])
    q['meta']['name'] = name
    return q


def _unique(name, taken):
    out, k = name, 2
    while out in taken:
        out, k = '%s (%d)' % (name, k), k + 1
    return out


def choices(in_use, store=None):
    """(the presets offered, the in-use one's name): the built-ins by their labels in BUILT_IN's order, then the user's
    presets in ``store`` by name (``mcapresets.user_names``). The preset in use (``in_use``) is the item it equals
    (``mcapresets.same``: meta and the detector noise aside); where it equals none (edited, not saved) it is an item of
    its own, first, 'In use: <label> (modified)'."""
    store = {k: v for k, v in (store or {}).items() if isinstance(v, dict)}
    out = []
    for b in mcapresets.BUILT_IN:
        label = mcapresets.label(b, False)
        out.append(Choice(label, named(b, label), mcapresets.BUILT_IN_TIPS.get(b['meta']['id'], '')))
    for n in mcapresets.user_names(store):
        if n in {c.name for c in out}:
            continue
        ed = mcapresets.edits(store[n])
        out.append(Choice(n, named(store[n], n), 'Your preset' + (': ' + '; '.join(ed) if ed else
                                                                  ', with its built-in\'s per-element fit')))
    used = next((c.name for c in out if mcapresets.same(c.preset, in_use)), None)
    if used is None:
        name = _unique('In use: ' + mcapresets.label(in_use, True), {c.name for c in out})
        ed = mcapresets.edits(in_use)
        out.insert(0, Choice(name, named(in_use, name), 'The preset in use now, edited in the Fit options and not '
                             'saved' + (': ' + '; '.join(ed) if ed else '')))
        used = name
    return out, used


def default_picks(choices_, in_use_name):
    """The presets ticked at first (spec §4): the one in use and built-ins 1, 3 and 5 (``DEFAULT_IDS``), once each, in
    the list's order."""
    want = {in_use_name} | {mcapresets.label(mcapresets.built_in(i), False) for i in DEFAULT_IDS}
    return [c.name for c in choices_ if c.name in want]


# ---- what compare is given ------------------------------------------------------------------------------------------

@dataclasses.dataclass
class CompareInputs:
    presets: list            #: validated dicts, ``meta['name']`` the display name, in the order picked
    spectra: list            #: the sum's series, (N, 3) keV/y/sigma per point (Fit lines' ``plan.data``)
    elements: object         #: per element (``numbers``' order) its series per point (None where absent), or None
    numbers: tuple           #: the detector element numbers of ``elements``
    line_options: object     #: Fit lines' FitOptions (``plan.options``: the window, the centres)
    beam_kev: object         #: (P,) keV where the gate holds the scatter, else None
    edge_kev: object
    scatter_lines: object
    dt_factors: object       #: (E, P) (``mcaelements_fit.dt_factors_of``), or None
    reference: str
    notes: list              #: the gate's notes (why the scatter is not held), said with the result


def inputs(presets, plan, spectra, dt=None, beams=None, reference=None):
    """What ``compare`` is given for ``presets`` (``Choice.preset`` dicts, in the order picked) on Fit lines' ``plan``
    (``fitlines.Plan`` of the spectra on show) and the per-element ``spectra`` ({element: [series per point, None where
    absent]}: the window's ``mcaElementsSeries`` or the layout's ``fitlines.elements_inputs``), with ``dt``
    (``fitlines.elements_dt_factors``) and ``beams`` (``fitlines.elements_beams`` or ``pars_beams``), as Fit lines'
    per-element fits get them (``fitlines.elements_options``). The held scatter passes the reader's gate
    (``mcaelements_fit.line_model``, rule 16: held only where the scan crosses an edge whose main line is in the
    window); where the gate holds none, compare is given no beam energies, so no preset holds it, as in Fit lines
    (``mcaelements_fit.preset_options``). No rates are given: Fit lines gives none yet (``mcapresets.WAITS``).
    ``spectra`` empty or None: the sum alone, compared as one element. ``reference``: a preset's name, else the
    first."""
    fo = plan.options
    P = len(plan.data)
    els = sorted(spectra or {})
    lists = [(list(spectra[e]) + [None] * P)[:P] for e in els] if els else None
    _shape, held, beam_kev, edge_kev, lines, notes = mcaelements_fit.line_model(
        'tail', 'model', beams, mcaelements_fit.centre_of(fo), getattr(fo, 'x_range', None))
    if held == 'none':
        beam_kev = edge_kev = lines = None
    dtf = mcaelements_fit.dt_factors_of(dt, els, dict(zip(els, lists)), P) if (els and dt is not None) else None
    names = [p['meta']['name'] for p in presets]
    return CompareInputs(presets=[copy.deepcopy(p) for p in presets],
                         spectra=[np.asarray(d, float).copy() for d in plan.data], elements=lists, numbers=tuple(els),
                         line_options=fo, beam_kev=None if beam_kev is None else np.asarray(beam_kev, float),
                         edge_kev=edge_kev, scatter_lines=lines, dt_factors=dtf,
                         reference=reference if reference in names else (names[0] if names else None),
                         notes=list(notes))


def compare_job(progress, inp):
    """fitbench's ``fitcore.presets.compare`` on ``inp`` (CompareInputs): the job of "Compare" (procjob). Its
    ``progress`` has one stage per preset; a cancel is compare's to catch (it keeps the presets finished, the rest
    failed 'stopped', ``stopped`` True), so a soft stop (procjob's ``soft_stop_s``) brings back what was done. Raises
    ImportError before gidder's sync (the window does not offer it then: ``available``)."""
    fn = compare_function()
    if fn is None:
        raise ImportError(WAITS)
    return fn(inp.presets, inp.spectra, None, elements=inp.elements, line_options=inp.line_options,
              beam_kev=inp.beam_kev, edge_kev=inp.edge_kev, rates=None, dt_factors=inp.dt_factors,
              scatter_lines=inp.scatter_lines, reference=inp.reference, progress=progress)


# ---- the kept record ------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class CompareData:
    """What the Compare presets pages draw: compare's Comparison of the points Fit lines fitted, with the names it was
    given (compare's rows are in that order) and what the pages and Element checks need beside it. Nothing in it is a
    fit made here."""
    comparison: object
    presets: list               #: the presets compared, in order (validated, named)
    names: tuple                #: their display names
    row_names: tuple            #: compare's Row.name of each (the names its methods take)
    reference: str              #: the display name of the reference compare used
    frame: np.ndarray
    x: dict                     #: frame, q, energy (P,) each
    numbers: tuple              #: the detector elements compared ( (): the sum alone)
    steps: dict                 #: element -> (P,) its channel width (keV), for elements_data_of
    sum_step: float
    rates: object               #: (P,) the summed rate (Mcps) or None: D6's x
    line_p: float = LINE_P
    notes: list = dataclasses.field(default_factory=list)
    seconds: float = float('nan')
    key: object = None          #: set by the window (mcaElementsKeyOf)
    stopped: bool = False

    @property
    def P(self):
        return len(self.frame)

    def colour(self, name):
        return plotstyle.PRESET_COLOURS[self.names.index(name) % len(plotstyle.PRESET_COLOURS)]

    def row(self, name):
        return self.comparison.rows[self.names.index(name)]

    def rname(self, name):
        return self.row_names[self.names.index(name)]

    def ok(self, name):
        return not str(getattr(self.row(name), 'failed', '') or '')

    def drawn(self):
        """The presets with a fit, in order."""
        return [n for n in self.names if self.ok(n)]

    def failed_names(self):
        return [n for n in self.names if not self.ok(n)]

    def scatter_names(self):
        """The presets drawn that hold the scatter (their ``background.scatter.on``)."""
        return [n for n, p in zip(self.names, self.presets) if self.ok(n) and p['background']['scatter']['on']]


def build(cmp, inp, frame, x, rates=None, seconds=float('nan'), stopped=False, line_p=None):
    """A CompareData of compare's result ``cmp`` for ``inp`` (CompareInputs) on the points ``frame`` with their x axes
    ``x``. ``rates``: the summed rate per point (Mcps) or None; ``stopped``: Stop was pressed (or compare says so).
    Rows not one per preset, or spectra not one per frame, raise ValueError (the window passed other spectra)."""
    rows = list(getattr(cmp, 'rows', None) or [])
    names = tuple(p['meta']['name'] for p in inp.presets)
    if len(rows) != len(names):
        raise ValueError('%d rows for %d presets' % (len(rows), len(names)))
    frame = np.asarray(frame, float).reshape(-1)
    P = len(frame)
    if len(inp.spectra) != P:
        raise ValueError('%d spectra for %d frames' % (len(inp.spectra), P))
    row_names = tuple(str(r.name) for r in rows)
    ref = getattr(cmp, 'reference', None)
    reference = names[row_names.index(ref)] if ref in row_names else (inp.reference or names[0])
    steps = {e: np.array([mcaelements_fit._step(d) for d in lst]) for e, lst in zip(inp.numbers, inp.elements or [])}
    return CompareData(comparison=cmp, presets=[copy.deepcopy(p) for p in inp.presets], names=names,
                       row_names=row_names, reference=reference, frame=frame, x=dict(x or {}),
                       numbers=tuple(inp.numbers), steps=steps,
                       sum_step=mcaelements_fit._step(inp.spectra[0]) if inp.spectra else float('nan'),
                       rates=None if rates is None else _arr(rates, P), line_p=float(line_p or LINE_P),
                       notes=list(inp.notes), seconds=float(seconds),
                       stopped=bool(stopped or getattr(cmp, 'stopped', False)))


# ---- the pages' series ----------------------------------------------------------------------------------------------

def _points(cd, name):
    return (getattr(cd.comparison, 'points', None) or {}).get(cd.rname(name)) or {}


def stat(cd, name, key, element=None):
    """compare's per-point statistic ``key`` of preset ``name``, of the sum (``element`` None) or of element index
    ``element``: (P,) float, NaN where there is none."""
    pts = _points(cd, name)
    if element is None:
        g = pts.get('total')
    else:
        el = list(pts.get('elements') or [])
        g = el[element] if 0 <= element < len(el) else None
    return _arr((g or {}).get(key), cd.P)


def row_series(cd, name, field):
    """compare's Row array ``field`` ('areas', 'errors', 'chi2_dof', ...) of ``name``, (P,) NaN where none."""
    return _arr(getattr(cd.row(name), field, None), cd.P)


def along(cd, name):
    """D2's series of ``name`` (P,): ``area`` and ``err`` (compare's combined); ``vs_ref_pct`` = 100 (a / a_ref − 1);
    ``vs_ref_sigma`` = (a − a_ref) / err_ref, in the reference's errors; ``median_pct`` = 100 (a / median(a) − 1), its
    area over its own median along the scan; ``chi2_dof``. NaN where a number is missing or a division fails."""
    with np.errstate(all='ignore'):
        a, e = row_series(cd, name, 'areas'), row_series(cd, name, 'errors')
        ra, re = row_series(cd, cd.reference, 'areas'), row_series(cd, cd.reference, 'errors')
        ok = np.isfinite(a)
        med = float(np.median(a[ok])) if ok.any() else np.nan
        out = dict(area=a, err=e, vs_ref_pct=100.0 * (a / ra - 1.0), vs_ref_sigma=(a - ra) / re,
                   median_pct=100.0 * (a / med - 1.0), chi2_dof=row_series(cd, name, 'chi2_dof'))
    for v in out.values():
        v[~np.isfinite(v)] = np.nan
    return out


def point_lists(cd, name, key):
    """compare's per-point lists ``key`` ('words' or 'at_bound') of ``name``: P lists of str."""
    v = list(_points(cd, name).get(key) or [])[:cd.P]
    out = [[str(w) for w in (x or [])] for x in v]
    return out + [[] for _ in range(cd.P - len(out))]


def bound_mask(cd, name):
    """True per point where a parameter of ``name``'s fit sits at a bound (a non-empty ``at_bound``)."""
    return np.array([bool(b) for b in point_lists(cd, name, 'at_bound')], bool)


def curves(cd, name, i, element=None):
    """compare's curves of ``name`` at point ``i`` (x, data, sigma, model, background, held, core, tail, step,
    pearson), or None where there is no fit."""
    if not cd.ok(name):
        return None
    try:
        return cd.comparison.curves(cd.rname(name), int(i), element)
    except (IndexError, KeyError, ValueError):
        return None


def tops(cd, name):
    """The top of ``name``'s model at each point (counts): D5's x. NaN where there is no fit."""
    out = np.full(cd.P, np.nan)
    for i in range(cd.P):
        c = curves(cd, name, i)
        m = None if c is None else c.get('model')
        if m is not None and np.isfinite(np.asarray(m, float)).any():
            out[i] = float(np.nanmax(np.asarray(m, float)))
    return out


def delta(cd, name):
    """(Δχ², Δ fitted parameters) of ``name`` against the reference per point (compare's ``delta``), NaN where none."""
    try:
        d, k = cd.comparison.delta(cd.rname(name))
    except (KeyError, ValueError, TypeError, AttributeError):
        return np.full(cd.P, np.nan), np.full(cd.P, np.nan)
    return _arr(d, cd.P), _arr(k, cd.P)


def nested_pairs(cd):
    """[(a, b, Pair)] of compare's nested pairs (``a``'s model is ``b``'s with parameters fixed), display names."""
    by = dict(zip(cd.row_names, cd.names))
    return [(by[p.a], by[p.b], p) for p in getattr(cd.comparison, 'pairs', None) or [] if p.a in by and p.b in by]


def lr_line(cd, name):
    """(y, Pair) of D4's likelihood-ratio line for ``name`` against the reference, or None where the two are not a
    nested pair. y is the χ² quantile at 1 − ``line_p`` with the pair's extra parameters, on the side the Δχ² of
    ``name`` − reference falls when the extra is warranted: below 0 where the reference is nested in ``name``, above
    where ``name`` is nested in the reference."""
    from scipy import stats
    for a, b, p in nested_pairs(cd):
        k = int(abs(getattr(p, 'extra', 0) or 0))
        if k <= 0:
            continue
        q = float(stats.chi2.ppf(1.0 - cd.line_p, k))
        if (a, b) == (cd.reference, name):
            return -q, p
        if (a, b) == (name, cd.reference):
            return q, p
    return None


def source(cd, name):
    """D7's below-edge source of ``name`` (compare's ``scatter_source``): dict(x, data, model, resid, words,
    fitted_by), the arrays None where compare's ScatterShape does not carry them (its field names ``x``, ``data``,
    ``model`` are to be confirmed at the sync); ``resid`` = (data − model)/√model. None for a preset without the
    scatter."""
    try:
        s = cd.comparison.scatter_source(cd.rname(name))
    except (KeyError, ValueError, AttributeError):
        s = None
    if not s:
        return None
    sh = s.get('shape')
    x, d, m = (getattr(sh, k, None) for k in ('x', 'data', 'model'))
    resid = None
    if x is not None and d is not None and m is not None:
        d, m = np.asarray(d, float), np.asarray(m, float)
        with np.errstate(all='ignore'):
            resid = (d - m) / np.sqrt(np.maximum(m, 1e-12))
    return dict(x=None if x is None else np.asarray(x, float), data=d, model=m, resid=resid,
                words=str(s.get('source') or ''), fitted_by=dict(zip(cd.row_names, cd.names)).get(s.get('fitted_by'),
                                                                                                  s.get('fitted_by')))


# ---- D8 and D9 ------------------------------------------------------------------------------------------------------

HEALTH_KEYS = ('at_bound', 'not_converged', 'no_error', 'pulled', 'seconds')
HEALTH_HEADS = ('points at a bound', 'not converged', 'no area error', 'pulled', 'time (s)')


def _median(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return float(np.median(v)) if v.size else float('nan')


def _seconds(r):
    s = getattr(r, 'seconds', None)
    try:
        return float(s)
    except (TypeError, ValueError):
        return float('nan')


def health_rows(cd):
    """D8, one dict per preset in order: ``preset``; the points with a parameter at a bound, not converged (fitbench's
    words say 'not converged'), with an area but no area error, pulled (words beginning 'pulled'); ``seconds``;
    ``failed`` (compare's, '' when ok)."""
    out = []
    for n in cd.names:
        r = cd.row(n)
        words = point_lists(cd, n, 'words')
        a, e = stat(cd, n, 'area'), stat(cd, n, 'area_err')
        out.append(dict(preset=n, at_bound=int(bound_mask(cd, n).sum()),
                        not_converged=sum(any('not converged' in w for w in ws) for ws in words),
                        no_error=int(np.sum(np.isfinite(a) & ~np.isfinite(e))),
                        pulled=sum(any(w.startswith('pulled') for w in ws) for ws in words),
                        seconds=_seconds(r), failed=str(getattr(r, 'failed', '') or '')))
    return out


SUMMARY_KEYS = ('area_vs_ref_pct', 'chi2_dof', 'abs_r1', 'runs_z', 'at_bound', 'seconds')   # the workbook's columns
SUMMARY_HEADS = ('median area − reference (%)', 'median χ²/dof', 'median |lag-1|', 'median runs z',
                 'points at a bound', 'time (s)')


def summary_rows(cd):
    """D9, one dict per preset in order: the six ``SUMMARY_KEYS`` (medians over the points: the area against the
    reference's in %, χ²/dof, |lag-1| and the runs z of the sum's fit; the points at a bound; the seconds), and
    ``qaic`` (compare's, NaN where not ranked), ``recommended``, ``reference``, ``failed``, ``unranked`` (why not
    ranked, '' when ranked)."""
    cmp = cd.comparison
    qaic = getattr(cmp, 'qaic', None) or {}
    unranked = getattr(cmp, 'unranked', None) or {}
    rec = getattr(cmp, 'recommended', None)
    out = []
    for n in cd.names:
        rn = cd.rname(n)
        al = along(cd, n)
        out.append(dict(preset=n, area_vs_ref_pct=_median(al['vs_ref_pct']), chi2_dof=_median(al['chi2_dof']),
                        abs_r1=_median(np.abs(stat(cd, n, 'r1'))), runs_z=_median(stat(cd, n, 'runs_z')),
                        at_bound=int(bound_mask(cd, n).sum()), seconds=_seconds(cd.row(n)),
                        qaic=float(qaic.get(rn, float('nan'))), recommended=rn == rec, reference=n == cd.reference,
                        failed=str(getattr(cd.row(n), 'failed', '') or ''), unranked=str(unranked.get(rn, '') or '')))
    return out


def workbook_item(cd, scans):
    """D9's table as one workbook result (kind ``KIND``, label ``LABEL``), for ``Workbook.add_result(KIND, **item)``:
    a Data row per preset in ``names``' order holding the six ``SUMMARY_KEYS``; the Saved row's settings name the
    presets in that order (the Data rows' 'point' is the index), give each in full (``preset_json``), the reference,
    compare's advice (``recommended``, ``reason``), its words, the failed presets and whether it was stopped. The
    workbook keeps seven sheets (the owner's rule, fewer than eight; tests/test_workbook.py), so the table is a saved
    result, not a sheet of its own."""
    rows = summary_rows(cd)
    cmp = cd.comparison
    by = dict(zip(cd.row_names, cd.names))
    data = np.array([[r[k] for k in SUMMARY_KEYS] for r in rows], float)
    settings = dict(presets=list(cd.names), preset_json=[mcapresets.to_json(p) for p in cd.presets],
                    reference=cd.reference, recommended=by.get(getattr(cmp, 'recommended', None), ''),
                    reason=str(getattr(cmp, 'reason', '') or ''),
                    words=[str(w) for w in (getattr(cmp, 'words', None) or [])],
                    failed={r['preset']: r['failed'] for r in rows if r['failed']}, stopped=bool(cd.stopped),
                    method='lss_core.fitcore.presets.compare')
    return dict(scans=sorted(int(s) for s in scans), data=data, columns=list(SUMMARY_KEYS), label=LABEL,
                settings=settings)


# ---- Element checks of one preset -----------------------------------------------------------------------------------

def elements_data_of(cd, name, q, energy):
    """The ElementsData (mcaelements_store) of preset ``name``'s per-element fit (compare's Row.fit, fitcore's
    ElementsFit), converted by the reader's rules as Fit lines converts its own (``mcaelements_fit.from_fitcore``,
    ``mcaelements_store.build``): for Element checks' preset selector. None where the preset has no fit (failed or
    stopped) or the sum alone was compared."""
    fc = getattr(cd.row(name), 'fit', None)
    if fc is None or not cd.numbers:
        return None
    fit = mcaelements_fit.from_fitcore(fc, cd.numbers, cd.steps, {'step': cd.sum_step})
    return mcaelements_store.build(fit, list(cd.frame), q, energy)


def done_text(cd):
    """What the window says when a comparison lands."""
    ok = len(cd.drawn())
    secs = '' if not math.isfinite(cd.seconds) else ' in %.1f s' % cd.seconds
    words = [str(w) for w in (getattr(cd.comparison, 'words', None) or [])] + list(cd.notes)
    return ('Compare: %d of %d presets fitted%s, reference %s%s (lss_core.fitcore.presets.compare%s). Diagnostics only: '
            "Fit lines' results are unchanged, and only \"To workbook\" saves the summary table."
            % (ok, len(cd.names), ' (stopped)' if cd.stopped else '', cd.reference, secs,
               ': ' + '; '.join(words) if words else ''))
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `"$(git config lss.python)" -m pytest tests/test_mcacompare.py tests/test_workbook.py tests/test_masks.py -n 4 -q`
Expected: all pass. If `real_fit` raises because `ElementsOptions` takes other names, read
`lss_core/fitcore/elements.py`'s `ElementsOptions` (around line 220) and use the field names it has; do not edit it.

- [ ] **Step 7: Commit**

```bash
git add lss_core/mcacompare.py lss_core/plotstyle.py lss_core/workbook.py tests/fake_compare.py tests/test_mcacompare.py
git commit -m "Compare presets, task 1: the GUI-free adapter of fitbench's compare and its test double (#636)

lss_core.mcacompare builds compare's inputs as Fit lines' per-element fits get them, runs it as a procjob job,
keeps the result and gives the pages' series; tests/fake_compare.py stands in for compare until gidder's sync.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: pages D1 to D5

**Files:**
- Create: `views/mcacompare.py`, `tests/test_views_mcacompare.py`

**Interfaces:**
- Consumes: Task 1's `mcacompare` names; `mcacheck.Layout(name, build, draw, tip, pick_tip='', controls=True)`,
  `mcacheck._empty(ax, text)`; `views.plot.ref_line(ax, x=None, y=None, colour_=..., ls=...)`;
  `lss_core.plotstyle` (`LINE_LW`, `FIT_LW`, `MARKER_MS`, `MARKER_MEW`).
- Produces: `WAITS_TEXT`, `NONE_YET`, `AGAIN`, `NO_FIT`, `NO_PARAM`, `MAX_PANELS`, `message(st)`, `gaps(cd)`,
  `point_words(axes, st, ev, tol_px=6.0)`, `one_point_numbers(cd, name, i)`, and Layouts `ONE_POINT` ('D1 One
  point'), `ALONG` ('D2 Along the scan'), `PARAMS` ('D3 Parameters along the scan'), `WARRANTED` ('D4 Is the extra
  component warranted?'), `VS_COUNTS` ('D5 Misfit against counts'). Axes keys: D1 `spec`, `r0`…`r7`, `key`; D2 `area`,
  `vs_ref_pct`, `vs_ref_sigma`, `median_pct`, `chi2`, `key`; D3 one per `PARAM_LABELS` key and `key`; D4 `dchi2`,
  `dk`, `key`; D5 `chi2`, `r1`, `key`. Hover registry: each axes' `_lss_cmp_points` list of (name, x, y).
- State `st` (module docstring): `cmp`, `waits`, `why`, `why_tip`, `picked`, `spectra`, `xkey`, `xlabel`.

- [ ] **Step 1: Write the failing tests `tests/test_views_mcacompare.py`**

```python
"""#636 §4, task 2: the Compare presets pages D1 to D5 (views.mcacompare), drawn on a bare matplotlib Figure from a
CompareData the test double made (tests/fake_compare.py). No fit is made to draw them."""
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from matplotlib.figure import Figure
from scipy import stats

import fake_compare as FC
from lss_core import mcacompare as MC
from lss_core import mcapresets
from views import mcacompare as CV

PAGES = (CV.ONE_POINT, CV.ALONG, CV.PARAMS, CV.WARRANTED, CV.VS_COUNTS)


def _draw(layout, st):
    fig = Figure(figsize=(8, 11))
    axes = layout.build(fig)
    layout.draw(axes, st)
    return fig, axes


def _st(cd, **kw):
    st = dict(cmp=cd, waits=False, why='', why_tip='', picked=0, spectra=list(range(cd.P)), xkey='frame',
              xlabel='Frame')
    st.update(kw)
    return st


def _texts(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def _labelled(fig):
    return [l for ax in fig.axes for l in ax.lines if not l.get_label().startswith('_')]


def _line(ax, label):
    found = [l for l in ax.lines if l.get_label() == label]
    assert len(found) == 1, (label, [l.get_label() for l in ax.lines])
    return found[0]


@pytest.fixture
def cd(monkeypatch):
    return FC.compare_data(monkeypatch)


@pytest.mark.parametrize('layout', PAGES, ids=lambda l: l.name)
def test_each_page_waits_says_none_yet_or_again(layout):
    for st, text in ((dict(waits=True), CV.WAITS_TEXT), (dict(waits=False, cmp=None, why=''), CV.NONE_YET),
                     (dict(waits=False, cmp=None, why='other spectra'), CV.AGAIN), (None, CV.WAITS_TEXT)):
        fig, _axes = _draw(layout, st)
        assert text in _texts(fig) and not _labelled(fig)
    assert len(CV.WAITS_TEXT.split()) <= 5 and MC.WAITS not in CV.WAITS_TEXT


def test_the_titles_name_the_reference_and_the_gaps(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(mcapresets.label(mcapresets.built_in('tail'), False),))
    fig, _ = _draw(CV.ALONG, _st(cd))
    title = ' '.join(fig._suptitle.get_text().split())
    assert 'reference: %s' % cd.reference in title and 'failed: %s' % cd.names[1] in title
    cd.comparison.rows[2].failed = 'stopped'
    assert CV.gaps(cd) == 'stopped: 1 of 3 presets not fitted; failed: %s' % cd.names[1]


def test_d1_draws_every_model_the_references_parts_and_one_residual_panel_each(cd):
    fig, axes = _draw(CV.ONE_POINT, _st(cd, picked=2))
    spec = axes['spec']
    for n in cd.names:
        l = _line(spec, n)
        assert l.get_color() == cd.colour(n)
        assert np.allclose(l.get_ydata(), MC.curves(cd, n, 2)['model'])
    ref = cd.reference
    labels = [l.get_label() for l in spec.lines]
    assert '%s: core' % ref in labels and '%s: background' % ref in labels
    assert 'the data (as fitted)' in labels
    for k, n in enumerate(cd.names):
        r = axes['r%d' % k]
        assert r.get_visible() and r.get_title(loc='left').startswith(n + ': χ²/dof')
        assert np.allclose(r.lines[-1].get_ydata(), MC.curves(cd, n, 2)['pearson'])
        assert 'against %s' % ref in r.get_title(loc='left')
    assert not axes['r%d' % len(cd.names)].get_visible()
    assert 'D1 One point: spectrum 3 of 4' in fig._suptitle.get_text()


def test_d1_says_the_held_scatter_is_one_curve(cd):
    fig, axes = _draw(CV.ONE_POINT, _st(cd))
    assert 'elastic and Compton' in CV.ONE_POINT.tip and 'not split' in CV.ONE_POINT.tip
    cd2 = cd
    cd2.reference = cd.names[2]              # tail-scatter holds the scatter: its part is drawn as one
    fig, axes = _draw(CV.ONE_POINT, _st(cd2))
    assert '%s: held scatter (elastic + Compton)' % cd2.names[2] in [l.get_label() for l in axes['spec'].lines]


def test_one_point_numbers_by_hand(cd):
    text = CV.one_point_numbers(cd, cd.names[1], 0)
    assert text.startswith('χ²/dof 1.1 (1 ± ') and 'lag-1 0.05' in text and 'runs z 0.2 (0 ± 1)' in text
    assert 'area +1.00 % against %s' % cd.reference in text


def test_d2_draws_the_four_series_and_names_the_reference(cd):
    fig, axes = _draw(CV.ALONG, _st(cd))
    for n in cd.names:
        al = MC.along(cd, n)
        for key in ('vs_ref_pct', 'vs_ref_sigma', 'median_pct'):
            l = _line(axes[key], n)
            assert np.allclose(l.get_ydata(), al[key], equal_nan=True) and l.get_color() == cd.colour(n)
        assert np.allclose(_line(axes['chi2'], n).get_ydata(), al['chi2_dof'])
    assert np.allclose(_line(axes['vs_ref_pct'], cd.reference).get_ydata(), 0.0)
    for key in ('vs_ref_pct', 'vs_ref_sigma'):
        assert cd.reference in axes[key].get_ylabel()
    assert len(axes['vs_ref_sigma'].patches) == 2                      # the ±1 and ±2 bands
    opened = [l for l in axes['area'].lines if l.get_label() == '_nolegend_' and l.get_markerfacecolor() == 'none']
    assert len(opened) == 1 and opened[0].get_color() == cd.colour(cd.names[1])     # tail at its bound at point 0


def test_d3_draws_a_parameter_only_for_the_presets_that_have_it(cd):
    fig, axes = _draw(CV.PARAMS, _st(cd))
    assert [l.get_label() for l in axes['tail'].lines if not l.get_label().startswith('_')] == list(cd.names[1:])
    assert [l.get_label() for l in axes['elastic'].lines if not l.get_label().startswith('_')] == [cd.names[2]]
    assert np.allclose(_line(axes['centre'], cd.names[0]).get_ydata(), MC.stat(cd, cd.names[0], 'centre'))


def test_d3_says_no_preset_has_a_parameter(monkeypatch):
    cd = FC.compare_data(monkeypatch, ids=('gauss',))
    fig, axes = _draw(CV.PARAMS, _st(cd))
    assert CV.NO_PARAM in [t.get_text() for t in axes['tail'].texts]


def test_d4_draws_the_likelihood_ratio_line_only_for_a_nested_pair(monkeypatch):
    free = mcapresets.built_in('gauss')
    free['line']['tail'] = {'on': True, 'held': False}
    cd = FC.compare_data(monkeypatch, presets=[('G', mcapresets.built_in('gauss')), ('Tail free', free),
                                               ('T', mcapresets.built_in('tail'))])
    fig, axes = _draw(CV.WARRANTED, _st(cd))
    lines = [l for l in axes['dchi2'].lines if l.get_gid() == 'lr line']
    assert len(lines) == 1 and lines[0].get_color() == cd.colour('Tail free')
    assert np.allclose(lines[0].get_ydata(), -stats.chi2.ppf(0.95, 1))
    d, k = MC.delta(cd, 'T')
    assert np.allclose(_line(axes['dchi2'], 'T').get_ydata(), d) and np.allclose(_line(axes['dk'], 'T').get_ydata(), k)
    assert 'G' not in [l.get_label() for l in axes['dchi2'].lines]         # the reference against itself: not drawn
    assert 'against G' in axes['dchi2'].get_ylabel() and 'adds no fitted parameter' in CV.WARRANTED.tip


def test_d5_draws_against_the_lines_top_log_x(cd):
    fig, axes = _draw(CV.VS_COUNTS, _st(cd))
    for n in cd.names:
        assert np.allclose(_line(axes['chi2'], n).get_xdata(), MC.tops(cd, n))
        assert np.allclose(_line(axes['r1'], n).get_ydata(), MC.stat(cd, n, 'r1'))
    assert axes['chi2'].get_xscale() == 'log' and len(axes['chi2'].patches) == 1


def test_hover_gives_compares_words_and_bounds(cd):
    fig, axes = _draw(CV.ALONG, _st(cd))
    fig.canvas.draw()
    ax = axes['vs_ref_pct']
    name, xs, ys = ax._lss_cmp_points[1]
    assert name == cd.names[1]
    px, py = ax.transData.transform((xs[0], ys[0]))
    ev = MouseEvent('motion_notify_event', fig.canvas, px, py)
    text = CV.point_words(axes, _st(cd), ev)
    assert text == '%s, point 1 (frame 1): fake words %s 1; at its bound: tail' % (cd.names[1], cd.names[1])
    far = MouseEvent('motion_notify_event', fig.canvas, px + 200, py + 200)
    assert CV.point_words(axes, _st(cd), far) == ''
```

- [ ] **Step 2: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_views_mcacompare.py -n 4 -q`
Expected: errors, `ModuleNotFoundError: No module named 'views.mcacompare'`.

- [ ] **Step 3: Write `views/mcacompare.py` (D1–D5 and the shared helpers)**

```python
"""The MCA tab's "Compare presets" sub-tab (#636 §4, the spec of the MCA fit options as presets; it replaced #577's
Alternative fits): nine pages, D1 to D9, picked in the sub-tab's page picker and drawn from the kept comparison
(lss_core.mcacompare.CompareData) that fitbench's ``fitcore.presets.compare`` made (gidder's). No fit and no statistic
is made here: every number is compare's, read through lss_core.mcacompare.

Each page is a ``mcacheck.Layout`` (``build(fig)`` -> axes, ``draw(axes, st, part=None)``); the state ``st`` is the
window's ``mcaCompareState`` (or the experiment layout's):

- ``cmp``: the CompareData when it is of the spectra on show, else None; ``why`` and ``why_tip``: why a kept one is
  not drawn ('' when it is, or when none is kept);
- ``waits``: True while ``lss_core.fitcore.presets`` has no ``compare`` (the pages say ``WAITS_TEXT``; the tooltips
  say ``lss_core.mcacompare.WAITS``);
- ``picked``: the point of the spin box (D1, D7), ``spectra`` the points it counts; ``xkey``, ``xlabel``: the MCA tab's
  x axis, as ``views.mcameta.x_axis`` gives it.

One colour per preset (``CompareData.colour``, ``lss_core.plotstyle.PRESET_COLOURS``), the same on every page; every
legend names the presets, and every axis that is a difference names its reference preset.
"""
import numpy as np

import mcacheck
from lss_core import mcacompare as MC
from lss_core import plotstyle as S
from views import plot as V

WAITS_TEXT = "waits for fitbench's compare"   #: on the canvas (rule 9); the why (MC.WAITS) is in the tooltips
NONE_YET = 'press "Compare" after Fit lines'
AGAIN = 'compare again for these spectra'     #: a comparison kept of other spectra; the why in the tooltip
NO_FIT = 'no preset gave a fit'
NO_PARAM = 'no preset compared has this parameter'
MAX_PANELS = MC.MAX_PRESETS                   #: D1's residual panels, one per preset


def message(st):
    """The words a page shows, centred, instead of its traces; '' when it draws them."""
    if not st or st.get('waits'):
        return WAITS_TEXT
    if st.get('cmp') is None:
        return AGAIN if st.get('why') else NONE_YET
    if not st['cmp'].drawn():
        return NO_FIT
    return ''


def gaps(cd):
    """What is missing from a comparison, in a few words: the presets a Stop left unfitted, those that failed."""
    stopped = [n for n in cd.names if str(getattr(cd.row(n), 'failed', '') or '') == 'stopped']
    failed = [n for n in cd.failed_names() if n not in stopped]
    out = []
    if stopped:
        out.append('stopped: %d of %d presets not fitted' % (len(stopped), len(cd.names)))
    if failed:
        out.append('failed: ' + ', '.join(failed))
    return '; '.join(out)


def _title(fig, st, name, drawn):
    """The page's name and its reference; on a second line, what is missing (``gaps``)."""
    text = ''
    if drawn:
        cd = st['cmp']
        text = '%s · reference: %s' % (name, cd.reference)
        g = gaps(cd)
        if g:
            text += '\n' + g
    fig.suptitle(text, fontsize='small', wrap=True)


def _small(ax):
    ax.tick_params(labelsize='x-small')


def _x(st):
    cd = st['cmp']
    return np.asarray(cd.x.get(st.get('xkey') or 'frame', cd.frame), float)


def _reset(axes):
    """Every axes cleared, with no hover points left from the last drawing."""
    for ax in axes.values():
        ax.clear()
        ax._lss_cmp_points = []


def _register(ax, name, x, y):
    """Preset ``name``'s points as drawn on ``ax`` (point i at x[i], y[i]), for ``point_words``."""
    ax._lss_cmp_points = getattr(ax, '_lss_cmp_points', []) + [(name, np.asarray(x, float), np.asarray(y, float))]


def _key(axes, sources):
    """One legend of everything labelled on ``sources``' axes, once each, in the strip 'key' under the panels."""
    handles, labels = [], []
    for ax in sources:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    if handles:
        axes['key'].legend(handles, labels, loc='center', ncol=min(len(labels), 3), frameon=False,
                           fontsize='x-small')


def _trace(ax, x, y, open_, colour, label, joined=True):
    """A preset's trace: thin lines and filled markers, open (``mfc='none'``) where ``open_`` is True (a parameter at
    its bound)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.asarray(open_, bool) if open_ is not None and len(open_) == len(y) else np.zeros(len(y), bool)
    ax.plot(x, y, '-o' if joined else 'o', color=colour, lw=S.LINE_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc=colour,
            mec=colour, markevery=list(~m), label=label)
    if m.any():
        ax.plot(x[m], y[m], 'o', ls='none', color=colour, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none', mec=colour,
                label='_nolegend_')


def _strip(fig, gs):
    k = fig.add_subplot(gs)
    k.axis('off')
    k._lss_inset = True                  # Plot options leave it as drawn
    return k


def _fmt(v, f='%.3g'):
    return f % v if v is not None and np.isfinite(v) else 'n/a'


def point_words(axes, st, ev, tol_px=6.0):
    """The hover text at mouse event ``ev`` on a page of ``HOVER``: '<preset>, point k (frame f): <compare's words>;
    at its bound: <names>' for the point drawn nearest ``ev`` within ``tol_px`` pixels; '' far from every point or with
    nothing drawn."""
    if not st or st.get('cmp') is None or ev is None or ev.inaxes is None:
        return ''
    ax = ev.inaxes
    if not any(a is ax for a in axes.values()):
        return ''
    cd = st['cmp']
    best = None
    for name, x, y in getattr(ax, '_lss_cmp_points', []):
        ok = np.isfinite(x) & np.isfinite(y)
        if not ok.any():
            continue
        with np.errstate(all='ignore'):
            pts = ax.transData.transform(np.column_stack([np.where(ok, x, 0.0), np.where(ok, y, 0.0)]))
        dist = np.where(ok & np.isfinite(pts).all(axis=1), np.hypot(pts[:, 0] - ev.x, pts[:, 1] - ev.y), np.inf)
        i = int(np.argmin(dist))
        if dist[i] <= tol_px and (best is None or dist[i] < best[0]):
            best = (dist[i], name, i)
    if best is None:
        return ''
    _, name, i = best
    words = MC.point_lists(cd, name, 'words')[i]
    bound = MC.point_lists(cd, name, 'at_bound')[i]
    said = '; '.join(words) if words else "no words from compare"
    if bound:
        said += '; at its bound: ' + ', '.join(bound)
    return '%s, point %d (frame %g): %s' % (name, i + 1, cd.frame[i], said)


# ---- D1 One point ---------------------------------------------------------------------------------------------------

COMPONENTS = (('core', 'core', ':'), ('tail', 'tail', '--'), ('step', 'step', '-.'),
              ('background', 'background', (0, (1, 1))), ('held', 'held scatter (elastic + Compton)', (0, (3, 1, 1, 1))))


def one_point_numbers(cd, name, i):
    """The residual panel's title of preset ``name`` at point ``i``, two lines: χ²/dof with its noise band 1 ± √(2/dof),
    the lag-1 correlation (0 ± 1/√n), the runs z (0 ± 1); the area against the reference's (%) and its stated error (%
    of the area). All compare's."""
    def g(key):
        return MC.stat(cd, name, key)[i]
    c, dof, r1, n, z = g('chi2_dof'), g('dof'), g('r1'), g('n'), g('runs_z')
    al = MC.along(cd, name)
    with np.errstate(all='ignore'):
        err = 100.0 * al['err'][i] / abs(al['area'][i])
        band = np.sqrt(2.0 / dof) if dof > 0 else np.nan
        nb = 1.0 / np.sqrt(n) if n > 0 else np.nan
    return ('χ²/dof %s (1 ± %s) · lag-1 %s (0 ± %s) · runs z %s (0 ± 1)\narea %s %% against %s, stated error %s %%'
            % (_fmt(c), _fmt(band, '%.2g'), _fmt(r1, '%.2g'), _fmt(nb, '%.2g'), _fmt(z, '%.2g'),
               _fmt(al['vs_ref_pct'][i], '%+.2f'), cd.reference, _fmt(err, '%.2g')))


def build_one_point(fig):
    """The spectrum, 'spec'; under it one residual panel per preset, 'r0' to 'r7', sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(MAX_PANELS + 2, 1, height_ratios=[2.4] + [1] * MAX_PANELS + [0.4])
    spec = fig.add_subplot(gs[0])
    out = dict(spec=spec)
    for k in range(MAX_PANELS):
        out['r%d' % k] = fig.add_subplot(gs[1 + k], sharex=spec)
    out['key'] = _strip(fig, gs[-1])
    return out


def draw_one_point(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['spec'].figure
    text = message(st)
    for k in range(MAX_PANELS):
        axes['r%d' % k].set_visible(not text)
    if text:
        _title(fig, st or {}, 'D1 One point', False)
        mcacheck._empty(axes['spec'], text)
        return
    cd = st['cmp']
    i = min(max(int(st.get('picked') or 0), 0), cd.P - 1)
    _title(fig, st, 'D1 One point: spectrum %d of %d (frame %g)' % (i + 1, cd.P, cd.frame[i]), True)
    ax = axes['spec']
    got = {n: MC.curves(cd, n, i) for n in cd.names}
    base = got.get(cd.reference) or next((c for c in got.values() if c is not None), None)
    if base is None:
        mcacheck._empty(ax, 'no preset has a fit at point %d' % (i + 1))
    else:
        ax.plot(base['x'], base['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none',
                label='the data (as fitted)')
    for n in cd.names:
        c = got[n]
        if c is not None:
            ax.plot(c['x'], c['model'], '-', color=cd.colour(n), lw=S.FIT_LW, label=n)
    ref = got.get(cd.reference)
    if ref is not None:
        for key, label, ls in COMPONENTS:
            y = np.asarray(ref.get(key) if ref.get(key) is not None else [], float)
            if y.size and np.isfinite(y).any() and np.nanmax(np.abs(y)) > 0:
                ax.plot(ref['x'], y, ls=ls, color=cd.colour(cd.reference), lw=S.LINE_LW,
                        label='%s: %s' % (cd.reference, label))
    if base is not None and (np.asarray(base['data'], float) > 0).any():
        ax.set_yscale('log', nonpositive='mask')
    ax.set_ylabel('counts', fontsize='x-small')
    ax.tick_params(labelbottom=False)
    _small(ax)
    shown = cd.names[:MAX_PANELS]
    for k in range(MAX_PANELS):
        r = axes['r%d' % k]
        r.set_visible(k < len(shown))
        if k >= len(shown):
            continue
        n = shown[k]
        c = got[n]
        if c is not None:
            r.axhspan(-1.0, 1.0, color='0.88', lw=0, zorder=0)
            V.ref_line(r, y=0.0, colour_='0.4', ls='-')
            r.plot(c['x'], c['pearson'], '-', color=cd.colour(n), lw=S.LINE_LW, drawstyle='steps-mid')
            said = one_point_numbers(cd, n, i)
        else:
            said = str(getattr(cd.row(n), 'failed', '') or '') or 'no fit at this point'
        r.set_title('%s: %s' % (n, said), fontsize='xx-small', loc='left')
        r.set_ylabel('(d−m)/σ', fontsize='xx-small')
        _small(r)
        last = k == len(shown) - 1
        r.tick_params(labelbottom=last)
        if last:
            r.set_xlabel('Energy (keV)', fontsize='x-small')
    _key(axes, [ax])


# ---- D2 Along the scan ------------------------------------------------------------------------------------------------

ALONG_PANELS = ('area', 'vs_ref_pct', 'vs_ref_sigma', 'median_pct', 'chi2')


def build_along(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(6, 1, height_ratios=[1] * 5 + [0.4])
    first = fig.add_subplot(gs[0])
    out = dict(area=first)
    for k, name in enumerate(ALONG_PANELS[1:], 1):
        out[name] = fig.add_subplot(gs[k], sharex=first)
    out['key'] = _strip(fig, gs[5])
    return out


def draw_along(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['area'].figure
    text = message(st)
    _title(fig, st or {}, 'D2 Along the scan', not text)
    if text:
        mcacheck._empty(axes['vs_ref_pct'], text)
        return
    cd = st['cmp']
    x = _x(st)
    ref = cd.reference
    axes['vs_ref_sigma'].axhspan(-2.0, 2.0, color='0.93', lw=0, zorder=0)
    axes['vs_ref_sigma'].axhspan(-1.0, 1.0, color='0.84', lw=0, zorder=0)
    for name in ('vs_ref_pct', 'vs_ref_sigma', 'median_pct'):
        V.ref_line(axes[name], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    chi = []
    for n in cd.drawn():
        al = MC.along(cd, n)
        c = cd.colour(n)
        b = MC.bound_mask(cd, n)
        axes['area'].errorbar(x, al['area'], yerr=al['err'], fmt='none', ecolor=c, elinewidth=S.LINE_LW,
                              label='_nolegend_')
        for key in ALONG_PANELS:
            y = al['chi2_dof'] if key == 'chi2' else al[key]
            _trace(axes[key], x, y, b, c, n)
            _register(axes[key], n, x, y)
        chi.append(al['chi2_dof'])
    vals = np.concatenate(chi) if chi else np.array([])
    if (np.isfinite(vals) & (vals > 0)).any():
        axes['chi2'].set_yscale('log', nonpositive='mask')
    labels = dict(area="area (compare's combined)", vs_ref_pct='area against %s (%%)' % ref,
                  vs_ref_sigma='(area − %s) / its error' % ref, median_pct='area / its median − 1 (%)',
                  chi2='χ²/dof')
    for key in ALONG_PANELS:
        axes[key].set_ylabel(labels[key], fontsize='xx-small')
        axes[key].tick_params(labelbottom=key == 'chi2')
        _small(axes[key])
    axes['chi2'].set_xlabel(st['xlabel'], fontsize='x-small')
    _key(axes, [axes['area']])


# ---- D3 Parameters along the scan ---------------------------------------------------------------------------------------

PARAM_LABELS = dict(centre='centre (keV)', fwhm='FWHM (keV)', tail="tail's share", tail_kev='tail length (keV)',
                    step='step', bg_at_centre="background at the line's centre", elastic='elastic size',
                    compton='Compton size', shift_kev='scatter shift (keV)')


def build_params(fig):
    """One panel per compare parameter (``PARAM_LABELS``), three by three, sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 3, height_ratios=[1, 1, 1, 0.4])
    out, first = {}, None
    for j, key in enumerate(PARAM_LABELS):
        ax = fig.add_subplot(gs[j // 3, j % 3], sharex=first)
        first = first or ax
        out[key] = ax
    out['key'] = _strip(fig, gs[3, :])
    return out


def draw_params(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['centre'].figure
    text = message(st)
    _title(fig, st or {}, 'D3 Parameters along the scan', not text)
    if text:
        mcacheck._empty(axes['tail'], text)
        return
    cd = st['cmp']
    x = _x(st)
    for key, label in PARAM_LABELS.items():
        ax = axes[key]
        drawn = False
        for n in cd.drawn():
            y = MC.stat(cd, n, key)
            if not np.isfinite(y).any():
                continue
            _trace(ax, x, y, MC.bound_mask(cd, n), cd.colour(n), n)
            _register(ax, n, x, y)
            drawn = True
        if not drawn:
            mcacheck._empty(ax, NO_PARAM)
        ax.set_ylabel(label, fontsize='xx-small')
        ax.set_xlabel(st['xlabel'], fontsize='xx-small')
        _small(ax)
    _key(axes, [axes[k] for k in PARAM_LABELS])


# ---- D4 Is the extra component warranted? -----------------------------------------------------------------------------

def build_warranted(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 1, height_ratios=[2, 1, 0.4])
    d = fig.add_subplot(gs[0])
    return dict(dchi2=d, dk=fig.add_subplot(gs[1], sharex=d), key=_strip(fig, gs[2]))


def draw_warranted(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['dchi2'].figure
    text = message(st)
    _title(fig, st or {}, 'D4 Is the extra component warranted?', not text)
    if text:
        mcacheck._empty(axes['dchi2'], text)
        return
    cd = st['cmp']
    x = _x(st)
    ref = cd.reference
    V.ref_line(axes['dchi2'], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['dk'], y=0.0, colour_='0.5', ls='-')
    others = [n for n in cd.drawn() if n != ref]
    if not others:
        mcacheck._empty(axes['dchi2'], 'only the reference gave a fit')
    for n in others:
        c = cd.colour(n)
        d, k = MC.delta(cd, n)
        _trace(axes['dchi2'], x, d, None, c, n)
        axes['dk'].plot(x, k, '-', color=c, lw=S.LINE_LW, drawstyle='steps-mid', label=n)
        line = MC.lr_line(cd, n)
        if line is not None:
            y, pair = line
            axes['dchi2'].axhline(y, color=c, ls='--', lw=S.FIT_LW, gid='lr line',
                                  label="%s: likelihood-ratio %g %% line (nested; compare's median p %s)"
                                        % (n, 100.0 * (1.0 - cd.line_p), _fmt(getattr(pair, 'median_p', np.nan), '%.2g')))
    axes['dchi2'].set_ylabel('Δχ² against %s' % ref, fontsize='x-small')
    axes['dk'].set_ylabel('Δ fitted parameters against %s' % ref, fontsize='xx-small')
    axes['dk'].set_xlabel(st['xlabel'], fontsize='x-small')
    axes['dchi2'].tick_params(labelbottom=False)
    _small(axes['dchi2'])
    _small(axes['dk'])
    _key(axes, [axes['dchi2']])


# ---- D5 Misfit against counts -------------------------------------------------------------------------------------------

def build_vs_counts(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 1, height_ratios=[1, 1, 0.4])
    chi2 = fig.add_subplot(gs[0])
    return dict(chi2=chi2, r1=fig.add_subplot(gs[1], sharex=chi2), key=_strip(fig, gs[2]))


def draw_vs_counts(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['chi2'].figure
    text = message(st)
    _title(fig, st or {}, 'D5 Misfit against counts', not text)
    if text:
        mcacheck._empty(axes['chi2'], text)
        return
    cd = st['cmp']
    dofs = np.concatenate([MC.stat(cd, n, 'dof') for n in cd.drawn()])
    ns = np.concatenate([MC.stat(cd, n, 'n') for n in cd.drawn()])
    dof = float(np.median(dofs[np.isfinite(dofs)])) if np.isfinite(dofs).any() else np.nan
    n_ = float(np.median(ns[np.isfinite(ns)])) if np.isfinite(ns).any() else np.nan
    if np.isfinite(dof) and dof > 0:
        b = np.sqrt(2.0 / dof)
        axes['chi2'].axhspan(1.0 - b, 1.0 + b, color='0.88', lw=0, zorder=0)
    if np.isfinite(n_) and n_ > 0:
        b = 1.0 / np.sqrt(n_)
        axes['r1'].axhspan(-b, b, color='0.88', lw=0, zorder=0)
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    V.ref_line(axes['r1'], y=0.0, colour_='0.5', ls='-')
    tops_all = []
    for n in cd.drawn():
        top = MC.tops(cd, n)
        tops_all.append(top)
        for key, statkey in (('chi2', 'chi2_dof'), ('r1', 'r1')):
            y = MC.stat(cd, n, statkey)
            _trace(axes[key], top, y, None, cd.colour(n), n, joined=False)
            _register(axes[key], n, top, y)
    tops = np.concatenate(tops_all) if tops_all else np.array([])
    if (np.isfinite(tops) & (tops > 0)).any():
        axes['chi2'].set_xscale('log', nonpositive='mask')
    axes['chi2'].set_ylabel('χ²/dof (band 1 ± √(2/dof))', fontsize='x-small')
    axes['r1'].set_ylabel('lag-1 (band 0 ± 1/√n)', fontsize='x-small')
    axes['r1'].set_xlabel("the line's top (counts)", fontsize='x-small')
    axes['chi2'].tick_params(labelbottom=False)
    _small(axes['chi2'])
    _small(axes['r1'])
    _key(axes, [axes['chi2']])


# ---- the pages D1 to D5 ---------------------------------------------------------------------------------------------------

AREAS_NOT_CENTRES = ("The tail shape's stated errors run too large (the study of #565, the scatter peaks in real EXAFS "
                     "scans), and its centre and height are the core's: compare areas, not centres.")

ONE_POINT = mcacheck.Layout(
    'D1 One point', build_one_point, draw_one_point,
    'The point picked in the spin box: the data as compare fitted them (escape stripped where a preset stripped it), '
    'log y, with every preset\'s model in its colour, and the reference preset\'s parts: the core, tail, step, '
    'background and the held scatter. The held scatter is drawn as one curve (elastic and Compton together): compare '
    'does not split elastic and Compton yet, and gives their sizes on D3. Under it, one panel per preset of its '
    'Pearson residuals (data − model)/√model with a ±1 band, titled with χ²/dof and its noise band 1 ± √(2/dof), the '
    'lag-1 correlation of the residuals (0 ± 1/√n), the runs test\'s z (0 ± 1), the area against the reference\'s (%) '
    'and its stated error (%). A preset outside its bands misfits this spectrum. ' + AREAS_NOT_CENTRES,
    pick_tip='The point shown on D1 and D7, counted in the order of the selection (the spectra Fit lines fitted). The '
             'pick is shared with the Fit check\'s spectrum box', controls=False)

ALONG = mcacheck.Layout(
    'D2 Along the scan', build_along, draw_along,
    'Per preset, along the scan (energy, Qz or frame, as the MCA tab\'s x): its area (compare\'s combined area of the '
    'elements) with its error; its area against the reference preset\'s, in % and in the reference\'s errors (bands '
    'at ±1 and ±2); its area over its own median along the scan (%), what a normalised EXAFS scan sees (a constant '
    'offset taken out); its χ²/dof, log y, dotted at 1. An open marker: a parameter of that fit sat at its bound; hover '
    'over a point for compare\'s words. ' + AREAS_NOT_CENTRES + ' At high rate the line moves by more than its errors '
    'whatever the preset (#631, the issue on the line\'s rate blur and the live-time correction).', controls=False)

PARAMS = mcacheck.Layout(
    'D3 Parameters along the scan', build_params, draw_params,
    'Per preset, along the scan, the parameters compare gives: the centre and FWHM (keV), the tail\'s share and '
    'length, the step, the background at the line\'s centre, the scatter\'s elastic and Compton sizes and its shift. A '
    'preset without a part draws nothing there. An open marker: the parameter sat at a bound (where no such feature is '
    'in the spectrum it often does: it is then not measured); hover for compare\'s words. ' + AREAS_NOT_CENTRES,
    controls=False)

WARRANTED = mcacheck.Layout(
    'D4 Is the extra component warranted?', build_warranted, draw_warranted,
    'Per point, Δχ² of each preset against the reference (top) and the difference in fitted parameters (bottom), '
    'compare\'s, the elements added. A dashed line in a preset\'s colour is the likelihood-ratio 95 % line, drawn only '
    'where compare says the two are nested (one\'s model is the other\'s with parameters fixed); beyond it the extra '
    'parameters are warranted at that point. Caveat: a held component (the scatter, a held shape) adds no fitted '
    'parameter, so a preset that differs there is not nested and gets no line; where a component is freed from 0 the '
    'plain χ² reference of the test does not hold exactly (fitcore.presets.nested\'s docs). NaN where a preset was '
    'fitted to other channels than the reference (another window or escape strip).', controls=False)

VS_COUNTS = mcacheck.Layout(
    'D5 Misfit against counts', build_vs_counts, draw_vs_counts,
    'For every point and preset, χ²/dof and the lag-1 correlation of the residuals against the line\'s top in counts '
    '(the top of the preset\'s model), log x. The grey bands are the noise of a fit that is right: 1 ± √(2/dof) and '
    '0 ± 1/√n, with the median dof and channels. A preset that misfits only at high counts has the wrong shape, hidden '
    'by the noise at low counts. Hover over a point for compare\'s words.', controls=False)
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `"$(git config lss.python)" -m pytest tests/test_views_mcacompare.py -n 4 -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add views/mcacompare.py tests/test_views_mcacompare.py
git commit -m "Compare presets, task 2: pages D1 to D5 (#636)

One point, along the scan, the parameters, the extra component's Δχ² and the misfit against counts, each a
mcacheck.Layout drawn from compare's result; they wait, with no numbers, until compare is synced.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: pages D6 to D9, the page list and the controls' tooltips

**Files:**
- Modify: `views/mcacompare.py` (append), `tests/test_views_mcacompare.py` (append)

**Interfaces:**
- Consumes: Task 1 (`MC.source`, `MC.health_rows`, `MC.summary_rows`, `HEALTH_HEADS`, `SUMMARY_HEADS`,
  `CompareData.scatter_names`, `rates`), Task 2's helpers.
- Produces: `NO_RATE`, `NO_LAW`, `NO_SCATTER`, `NO_SOURCE`; Layouts `VS_RATE` ('D6 Shape against rate'), `SCATTER`
  ('D7 The scatter held'), `HEALTH` ('D8 Fit health'), `SUMMARY` ('D9 Summary table'); `COMPARE` (the nine, in order);
  `HOVER = (ALONG, PARAMS, VS_COUNTS, VS_RATE)`; `NAME = 'Compare presets'`, `TIP`, `PICK_TIP`, `LIST_TIP`, `REF_TIP`,
  `BUTTON_TIP`, `BUTTON_NEEDS`, `BUTTON_STOP`, `BUTTON_PICKS` (a `%d` for MAX_PRESETS), `EXPORT_TIP`,
  `SELECTOR_TIP`, `SELECTOR_FIT_LINES = "Fit lines' fits"`. Axes keys: D6 `tail`, `tail_kev`, `law`, `key`; D7
  `source`, `sresid`, `window`, `fitdev`, `shift`, `key`; D8 and D9 `table` (one matplotlib table in `ax.tables[0]`).

- [ ] **Step 1: Append the failing tests to `tests/test_views_mcacompare.py`**

```python
# ---- task 3: D6 to D9 -----------------------------------------------------------------------------------------------

LATER = (CV.VS_RATE, CV.SCATTER, CV.HEALTH, CV.SUMMARY)


@pytest.mark.parametrize('layout', LATER, ids=lambda l: l.name)
def test_each_later_page_waits_says_none_yet_or_again(layout):
    for st, text in ((dict(waits=True), CV.WAITS_TEXT), (dict(waits=False, cmp=None, why=''), CV.NONE_YET),
                     (dict(waits=False, cmp=None, why='other spectra'), CV.AGAIN)):
        fig, _axes = _draw(layout, st)
        assert text in _texts(fig) and not _labelled(fig) and not [ax.tables for ax in fig.axes if ax.tables]


def test_d6_draws_the_tail_against_the_summed_rate_and_says_no_law_ships(cd):
    fig, axes = _draw(CV.VS_RATE, _st(cd))
    l = _line(axes['tail'], cd.names[1])
    order = np.argsort(cd.rates)
    assert np.allclose(l.get_xdata(), cd.rates[order]) and np.allclose(l.get_ydata(), MC.stat(cd, cd.names[1], 'tail'))
    assert cd.names[0] not in [x.get_label() for x in axes['tail'].lines]        # gauss has no tail
    assert CV.NO_LAW in [t.get_text() for t in axes['law'].texts] and 'no rate law ships' in CV.VS_RATE.tip.lower()
    assert axes['tail'].get_xlabel() == 'summed rate (Mcps)'


def test_d6_says_no_rate_is_known(monkeypatch):
    cd = FC.compare_data(monkeypatch, rates=False)
    fig, axes = _draw(CV.VS_RATE, _st(cd))
    assert CV.NO_RATE in _texts(fig) and not _labelled(fig)


def test_d7_draws_the_source_the_point_and_the_sizing_numbers(cd):
    fig, axes = _draw(CV.SCATTER, _st(cd, picked=1))
    ts = cd.names[2]
    s = MC.source(cd, ts)
    assert np.allclose(_line(axes['source'], ts + ': shape fit').get_ydata(), s['model'])
    assert np.allclose(axes['sresid'].lines[-1].get_ydata(), s['resid'])
    c = MC.curves(cd, ts, 1)
    assert np.allclose(_line(axes['window'], ts + ': scatter held').get_ydata(), c['held'])
    assert np.allclose(_line(axes['fitdev'], ts).get_ydata(), MC.stat(cd, ts, 'fitdev'))
    assert np.allclose(_line(axes['shift'], ts).get_ydata(), MC.stat(cd, ts, 'shift_kev'))
    assert 'sizing window' in CV.SCATTER.tip and 'family' in CV.SCATTER.tip


def test_d7_says_no_preset_holds_the_scatter(monkeypatch):
    cd = FC.compare_data(monkeypatch, ids=('gauss', 'tail'))
    fig, axes = _draw(CV.SCATTER, _st(cd))
    assert CV.NO_SCATTER in _texts(fig)


def _cells(ax):
    t = ax.tables[0]
    cells = t.get_celld()
    nrow = 1 + max(r for r, _c in cells)
    ncol = 1 + max(c for _r, c in cells)
    return [[cells[(r, c)].get_text().get_text() if (r, c) in cells else None for c in range(-1, ncol)]
            for r in range(nrow)]


def test_d8_is_one_table_row_per_preset(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(mcapresets.label(mcapresets.built_in('tail'), False),))
    fig, axes = _draw(CV.HEALTH, _st(cd))
    rows = _cells(axes['table'])
    assert rows[0][1:] == list(MC.HEALTH_HEADS) + ['failed']
    h = MC.health_rows(cd)
    assert [r[0] for r in rows[1:]] == list(cd.names)
    assert rows[1][1] == str(h[0]['at_bound']) and rows[2][-1] == 'ValueError: a test failure'
    t = axes['table'].tables[0]
    assert t.get_celld()[(1, -1)].get_text().get_color() == cd.colour(cd.names[0])


def test_d9_is_one_table_row_per_preset_with_compares_advice(cd):
    fig, axes = _draw(CV.SUMMARY, _st(cd))
    rows = _cells(axes['table'])
    assert rows[0][1:] == list(MC.SUMMARY_HEADS) + ['QAIC', 'advice']
    s = MC.summary_rows(cd)
    assert [r[0] for r in rows[1:]] == list(cd.names)
    assert rows[2][1] == '%+.3g' % s[1]['area_vs_ref_pct'] and rows[2][2] == '%.3g' % s[1]['chi2_dof']
    assert rows[1][-1] == 'reference, recommended' and rows[2][-1] == ''
    assert "the test double recommends the reference" in fig._suptitle.get_text()


def test_the_nine_pages_and_the_tooltips():
    assert [p.name for p in CV.COMPARE] == [
        'D1 One point', 'D2 Along the scan', 'D3 Parameters along the scan', 'D4 Is the extra component warranted?',
        'D5 Misfit against counts', 'D6 Shape against rate', 'D7 The scatter held', 'D8 Fit health',
        'D9 Summary table']
    assert all(p.tip for p in CV.COMPARE) and [p for p in CV.COMPARE if p.pick_tip] == [CV.ONE_POINT, CV.SCATTER]
    assert CV.HOVER == (CV.ALONG, CV.PARAMS, CV.VS_COUNTS, CV.VS_RATE)
    assert CV.NAME == 'Compare presets'
    for words in ('compare areas, not centres', 'beam energies', 'below the edge', 'family', 'No measured rate law',
                  '#631', MC.WAITS, 'kept in memory'):
        assert words in CV.TIP, words
    for tip in (CV.PICK_TIP, CV.LIST_TIP, CV.REF_TIP, CV.BUTTON_TIP, CV.BUTTON_NEEDS, CV.BUTTON_STOP, CV.EXPORT_TIP,
                CV.SELECTOR_TIP):
        assert tip and len(tip) > 40
    assert '%d' in CV.BUTTON_PICKS and 'preset compare' in CV.EXPORT_TIP
    assert CV.SELECTOR_FIT_LINES == "Fit lines' fits"
```

- [ ] **Step 2: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_views_mcacompare.py -n 4 -q`
Expected: the new tests fail with `AttributeError: module 'views.mcacompare' has no attribute 'VS_RATE'`.

- [ ] **Step 3: Append D6–D9, the list and the tooltips to `views/mcacompare.py`**

```python
# ---- D6 Shape against rate ----------------------------------------------------------------------------------------------

NO_RATE = 'no summed rate is known for these spectra'
NO_LAW = 'rate law: none ships'                    #: on the canvas; the why in the tooltip
RATE_LABELS = dict(tail="tail's share", tail_kev='tail length (keV)')


def build_vs_rate(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 1, height_ratios=[1, 1, 0.2, 0.4])
    t = fig.add_subplot(gs[0])
    return dict(tail=t, tail_kev=fig.add_subplot(gs[1], sharex=t), law=_strip(fig, gs[2]), key=_strip(fig, gs[3]))


def draw_vs_rate(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    axes['law'].axis('off')
    fig = axes['tail'].figure
    text = message(st)
    _title(fig, st or {}, 'D6 Shape against rate', not text)
    if text:
        mcacheck._empty(axes['tail'], text)
        return
    cd = st['cmp']
    rate = np.asarray(cd.rates, float) if cd.rates is not None else np.full(cd.P, np.nan)
    if not np.isfinite(rate).any():
        mcacheck._empty(axes['tail'], NO_RATE)
        return
    order = np.argsort(np.where(np.isfinite(rate), rate, np.inf))
    for key, label in RATE_LABELS.items():
        ax = axes[key]
        drawn = False
        for n in cd.drawn():
            y = MC.stat(cd, n, key)
            if not (np.isfinite(y) & np.isfinite(rate)).any():
                continue
            _trace(ax, rate[order], y[order], MC.bound_mask(cd, n)[order], cd.colour(n), n)
            _register(ax, n, rate, y)
            drawn = True
        if not drawn:
            mcacheck._empty(ax, NO_PARAM)
        ax.set_ylabel(label, fontsize='x-small')
        ax.set_xlabel('summed rate (Mcps)', fontsize='x-small')
        _small(ax)
    axes['law'].text(0.0, 0.5, NO_LAW, transform=axes['law'].transAxes, ha='left', va='center', fontsize='x-small',
                     color='0.4')
    _key(axes, [axes['tail'], axes['tail_kev']])


# ---- D7 The scatter held --------------------------------------------------------------------------------------------------

NO_SCATTER = 'no preset compared holds the scatter'
NO_SOURCE = "the source sum is not in compare's result"


def build_scatter(fig):
    """The below-edge source sum with its shape fit, 'source', and its residuals, 'sresid'; at the point picked the
    fit window, 'window'; along the scan the sizing fit's deviance per dof, 'fitdev', and the shift, 'shift'; 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 2, height_ratios=[2, 1, 1.4, 0.4])
    src = fig.add_subplot(gs[0, 0])
    out = dict(source=src, sresid=fig.add_subplot(gs[1, 0], sharex=src), window=fig.add_subplot(gs[0:2, 1]))
    out['fitdev'] = fig.add_subplot(gs[2, 0])
    out['shift'] = fig.add_subplot(gs[2, 1], sharex=out['fitdev'])
    out['key'] = _strip(fig, gs[3, :])
    return out


def draw_scatter(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['source'].figure
    text = message(st)
    _title(fig, st or {}, 'D7 The scatter held', not text)
    if text:
        mcacheck._empty(axes['source'], text)
        return
    cd = st['cmp']
    names = cd.scatter_names()
    if not names:
        mcacheck._empty(axes['source'], NO_SCATTER)
        return
    i = min(max(int(st.get('picked') or 0), 0), cd.P - 1)
    x = _x(st)
    data_drawn = window_drawn = False
    said = []
    for n in names:
        c = cd.colour(n)
        s = MC.source(cd, n)
        if s is not None and s['x'] is not None:
            if not data_drawn:
                axes['source'].plot(s['x'], s['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW,
                                    mfc='none', label='the source sum (below the edge)')
                data_drawn = True
            axes['source'].plot(s['x'], s['model'], '-', color=c, lw=S.FIT_LW, label=n + ': shape fit')
            axes['sresid'].plot(s['x'], s['resid'], '-', color=c, lw=S.LINE_LW, drawstyle='steps-mid')
            said.append('%s: %s' % (n, s['words']))
        cv = MC.curves(cd, n, i)
        if cv is not None:
            if not window_drawn:
                axes['window'].plot(cv['x'], cv['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW,
                                    mfc='none', label='the data at the point (as fitted)')
                window_drawn = True
            axes['window'].plot(cv['x'], cv['held'], '--', color=c, lw=S.FIT_LW, label=n + ': scatter held')
            axes['window'].plot(cv['x'], cv['model'], '-', color=c, lw=S.LINE_LW, label=n + ': model')
        for key in ('fitdev', 'shift'):
            y = MC.stat(cd, n, 'fitdev' if key == 'fitdev' else 'shift_kev')
            _trace(axes[key], x, y, None, c, n)
    if not data_drawn:
        mcacheck._empty(axes['source'], NO_SOURCE)
    else:
        axes['source'].set_title('; '.join(said), fontsize='xx-small', loc='left', wrap=True)
        V.ref_line(axes['sresid'], y=0.0, colour_='0.4', ls='-')
    axes['source'].set_ylabel('counts', fontsize='x-small')
    axes['sresid'].set_ylabel('(d−m)/√m', fontsize='xx-small')
    axes['sresid'].set_xlabel('Energy (keV)', fontsize='x-small')
    axes['window'].set_title('spectrum %d of %d: the fit window' % (i + 1, cd.P), fontsize='x-small', loc='left')
    axes['window'].set_xlabel('Energy (keV)', fontsize='x-small')
    axes['fitdev'].set_ylabel('sizing deviance / dof', fontsize='x-small')
    axes['shift'].set_ylabel('scatter shift (keV)', fontsize='x-small')
    for key in ('fitdev', 'shift'):
        axes[key].set_xlabel(st['xlabel'], fontsize='x-small')
    for ax in axes.values():
        _small(ax)
    _key(axes, [axes['source'], axes['window']])


# ---- D8 Fit health and D9 Summary table ------------------------------------------------------------------------------------

def build_table(fig):
    fig.set_layout_engine('constrained')
    ax = fig.add_subplot(1, 1, 1)
    ax.axis('off')
    return dict(table=ax)


def _table(ax, cd, heads, rows):
    """One matplotlib table: a row per preset, its row label in the preset's colour."""
    t = ax.table(cellText=rows, colLabels=list(heads), rowLabels=list(cd.names), loc='upper center',
                 cellLoc='center')
    t.auto_set_font_size(False)
    t.set_fontsize(7)
    for r, n in enumerate(cd.names, 1):
        t.get_celld()[(r, -1)].get_text().set_color(cd.colour(n))
    return t


def draw_health(axes, st, part=None):
    ax = axes['table']
    ax.clear()
    ax.axis('off')
    fig = ax.figure
    text = message(st) if (not st or st.get('waits') or st.get('cmp') is None) else ''
    _title(fig, st or {}, 'D8 Fit health', not text)
    if text:
        mcacheck._empty(ax, text)
        return
    cd = st['cmp']
    rows = [[str(h['at_bound']), str(h['not_converged']), str(h['no_error']), str(h['pulled']),
             _fmt(h['seconds'], '%.2f'), h['failed']] for h in MC.health_rows(cd)]
    _table(ax, cd, MC.HEALTH_HEADS + ('failed',), rows)


def draw_summary(axes, st, part=None):
    ax = axes['table']
    ax.clear()
    ax.axis('off')
    fig = ax.figure
    text = message(st) if (not st or st.get('waits') or st.get('cmp') is None) else ''
    _title(fig, st or {}, 'D9 Summary table', not text)
    if text:
        mcacheck._empty(ax, text)
        return
    cd = st['cmp']
    rows = []
    for s in MC.summary_rows(cd):
        advice = ', '.join(w for w, on in (('reference', s['reference']), ('recommended', s['recommended'])) if on)
        if s['failed']:
            advice = s['failed']
        elif s['unranked'] and not advice:
            advice = 'not ranked: ' + s['unranked']
        rows.append([_fmt(s['area_vs_ref_pct'], '%+.3g'), _fmt(s['chi2_dof']), _fmt(s['abs_r1']),
                     _fmt(s['runs_z'], '%+.3g'), str(s['at_bound']), _fmt(s['seconds'], '%.2f'),
                     _fmt(s['qaic'], '%.1f'), advice])
    _table(ax, cd, MC.SUMMARY_HEADS + ('QAIC', 'advice'), rows)
    reason = str(getattr(cd.comparison, 'reason', '') or '')
    if reason:
        fig.suptitle(fig._suptitle.get_text() + "\ncompare's advice: " + reason, fontsize='small', wrap=True)


VS_RATE = mcacheck.Layout(
    'D6 Shape against rate', build_vs_rate, draw_vs_rate,
    'The tail\'s share and length of each preset that has a tail, against the summed rate of the elements fitted '
    '(Mcps: the counts per second of preset time of the elements in use, dead time taken out). A shape that grows '
    'with the rate is pile-up or the detector\'s response, not the sample. An open marker: the parameter sat at a '
    'bound. The rate law\'s curve is not drawn: no measured rate law ships with the code yet (#632\'s caveats), so no '
    'preset can use one in the reader (its rate blur is fitted without and said). Hover over a point for compare\'s '
    'words.', controls=False)

SCATTER = mcacheck.Layout(
    'D7 The scatter held', build_scatter, draw_scatter,
    'For the presets that hold the scatter peak under the line: (left, top) the source compare sized the scatter\'s '
    'shape on, the sum of the points below the edge, with each preset\'s shape fit and (under it) its residuals; '
    '(right) at the point picked, the fit window\'s data with each preset\'s held scatter (dashed, elastic and Compton '
    'together) and model. Compare does not give the scatter\'s sizing window itself, nor the other lines fitted beside '
    'it there, yet, so the fit window stands in for it. Along the scan: the sizing fit\'s deviance per degree of '
    'freedom and the fitted shift. The scatter held needs the points\' beam energies and points below the edge (or the '
    'series\' own sum above the line is used); the other lines in the sizing window are the fixed list of the line\'s '
    'family: name the family, or a missing line is read as scatter.',
    pick_tip='The point shown on D1 and D7, counted in the order of the selection (the spectra Fit lines fitted). The '
             'pick is shared with the Fit check\'s spectrum box', controls=False)

HEALTH = mcacheck.Layout(
    'D8 Fit health', build_table, draw_health,
    'One row per preset, over the points compared: the points with a parameter at a bound, the points whose fit did not '
    'converge, the points with an area but no area error (compare could not state it: a singular or ill-conditioned '
    'fit), the points pulled toward the sum\'s centre or width, the seconds the preset took, and why it failed (or '
    '"stopped" when Stop came first). A preset with many bounds or missing errors fits more than the data hold.',
    controls=False)

SUMMARY = mcacheck.Layout(
    'D9 Summary table', build_table, draw_summary,
    'One row per preset: the medians over the points of its area against the reference\'s (%), its χ²/dof, |lag-1| and '
    'runs z; the points at a bound; the seconds; compare\'s QAIC and its advice. compare ranks only presets fitted to '
    'the same counts as the reference, by QAIC on the deviance (dev/c + 2k, c the smallest χ²/dof and at least 1; held '
    'shapes counted once per element); a preset with fewer parameters within 2 of the lowest wins. The advice is not '
    'applied: Fit lines keeps the preset in use. "To workbook" saves this table.', controls=False)

COMPARE = [ONE_POINT, ALONG, PARAMS, WARRANTED, VS_COUNTS, VS_RATE, SCATTER, HEALTH, SUMMARY]
HOVER = (ALONG, PARAMS, VS_COUNTS, VS_RATE)        #: the pages whose points give compare's words on hover

NAME = 'Compare presets'
TIP = ('Nine pages that compare the presets picked in the list on the spectra Fit lines fitted, each preset in one '
       'colour on every page, picked in the page box (D1 to D9; each item\'s tooltip says what its page shows). '
       '"Compare" fits each preset\'s per-element fit with fitbench\'s compare (lss_core.fitcore.presets.compare) in a '
       'worker process, on the spectra, elements, dead-time factors and beam energies Fit lines used, so a preset gives '
       'the numbers Fit lines would give with it; Stop keeps the presets finished. Only the per-element fit is '
       'compared: two presets that differ only in the sum fit\'s width or noise compare equal. Diagnostics: kept in '
       'memory only, and Fit lines\' numbers are unchanged; "To workbook" saves D9\'s table. Caveats: the tail '
       'shape\'s stated errors are too large and its centre is the core\'s, so compare areas, not centres; the scatter '
       'held needs the points\' beam energies, and points below the edge; the other lines in the scatter\'s sizing '
       'window are the line\'s family\'s fixed list; No measured rate law ships with the code (rung 5); at high rate '
       'the line moves by more than its errors whatever the preset (#631). Drawn only for the spectra compared; after '
       'other scans, elements or values the pages say \'' + AGAIN + '\' and their tooltip says why. Shown only with '
       'the Preferences\' per-element fits on and a file of several elements. Until compare is synced the pages say '
       'only "' + WAITS_TEXT + '" and the button is off: this tab ' + MC.WAITS + '.')
PICK_TIP = ('The page drawn: ' + '; '.join('"%s"' % p.name for p in COMPARE) + '. Each item\'s tooltip says what its '
            'page shows.')
LIST_TIP = ('The presets to compare (tick several; at most %d, one colour each): the built-ins, then your saved '
            'presets, and the preset in use as an item of its own when it is edited and not saved. At first: the one '
            'in use and built-ins 1, 3 and 5 (Gaussian; Tail; Tail, scatter held). Each item\'s tooltip says what it '
            'is.' % MC.MAX_PRESETS)
REF_TIP = ('The reference preset: the one the others are measured against (D1, D2, D4, D9; every such axis names it). '
           'At first the preset in use. compare replaces a reference that fails with the first preset that gave a '
           'fit, and says so.')
BUTTON_TIP = ('Compare the presets ticked on the spectra Fit lines fitted, with fitbench\'s compare in a worker '
              'process, the progress in the status bar; while it runs this button reads "Stop comparing", which '
              'keeps the presets finished. Fit lines\' results are not changed, and nothing is saved.')
BUTTON_NEEDS = ('Fit lines first, with the per-element fits on: the presets are compared on the spectra Fit lines '
                'fitted, over its window.')
BUTTON_STOP = 'Stop comparing: the presets finished are kept and drawn; the rest are listed as stopped.'
BUTTON_PICKS = 'Tick 1 to %d presets in the list to compare them (one colour each).'
EXPORT_TIP = ('Save D9\'s summary table into the workbook: one result of kind "preset compare", label "Compare", a '
              'row per preset (the medians, the bounds, the time), the presets in full, the reference and compare\'s '
              'advice in its settings. The workbook keeps its seven sheets: filter Saved or Data by the kind or the '
              'label to see it.')
SELECTOR_FIT_LINES = "Fit lines' fits"
SELECTOR_TIP = ('Whose per-element fits the Element checks pages read: Fit lines\' own (the preset Fit lines used), or '
                'one of the presets compared on the Compare presets sub-tab (its fit by compare, converted as Fit '
                'lines converts its own). A preset appears here once it was compared on the spectra on show.')
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `"$(git config lss.python)" -m pytest tests/test_views_mcacompare.py -n 4 -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add views/mcacompare.py tests/test_views_mcacompare.py
git commit -m "Compare presets, task 3: pages D6 to D9 and the controls' tooltips (#636)

Shape against rate (no rate law ships: said), the scatter held, the fit health and the summary tables; the nine
pages' list and the tooltips with the spec's caveats (#636 section 7).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: the window's Compare presets sub-tab, replacing the Alternative fits

**Files:**
- Modify: `mainwindow.py` (the blocks named below), `views/mcameta.py`, `lss_core/mcameta.py`,
  `lss_core/procjob.py`, `lss_core/plotstyle.py`, `statusprogress.py:29`
- Create: `tests/test_gui_mca_compare.py`, `docs/notes/2026-12-14-mca-compare-view.md`
- Modify tests: `tests/test_gui_mca_meta.py`, `tests/test_mcameta.py`
- Docs: `docs/MANUAL_NOTES.md` (lines near 2268 and 2536), `docs/COMPARISONS.md` (a new row)

**Interfaces:**
- Consumes: Tasks 1–3; `makeMcaCheckPage(tabs, layout, pages=None, name=None, tip=None, page_tip=None, point=True,
  widgets=())` and its entry dict (`page`, `canvas`, `axes`, `pick`, `picker`, `pages`, `layout`, `dirty`, `state`);
  `mcaFitsCurrent()`, `mcaElementsPlan(nums)`, `mcaElementsSeries(nums, ents, elements)`, `mcaElementsKeyOf(nums)`,
  `mcaElementsStale(n=None, kept=None)`, `mcaKeV(n)`, `mcaSumScript` (`(scans, lo_keV, hi_keV, all)`), `mcaIntData`,
  `runInBackground(label, fn, *args, process=..., soft_stop_s=..., keep_task=...)`, `endedTasks`, `backgroundTasks`,
  `saveToWorkbook(kind, items, auto=False, note=None)`, `workbookPath()`, `selectedScanNums`, `prefs`, `notify`.
- Produces on `MainWindow`: `COMPARE_LABEL = 'Compare presets'`; `mcaComparePage` (entry with `compare=True`,
  `list`, `reference`, `button`, `export`); `mcaCompareData` (CompareData or None); `mcaComparePicks` (list of
  names); `makeMcaComparePage(tabs)`, `mcaCompareChoices()`, `mcaCompareFill()`, `mcaCompareListChanged()`,
  `mcaCompareFillReference()`, `mcaCompareReference()`, `mcaCompareTarget()`, `mcaCompareButtonState()`,
  `mcaLinesPlan(nums, data, width=('', None))`, `mcaSummedRates(ents, elements)`, `mcaCompareInputs(nums, eplan)`,
  `mcaCompare()`, `mcaCompareState()`, `mcaCompareExport()`, `forgetMcaCompare()`; `mcaCompareClosing`.
  Widget names: `mcaComparePresetsListWidget`, `mcaCompareReferenceComboBox`, `mcaComparePushButton`,
  `mcaCompareExportPushButton`; the page picker stays `mcaMetaPagePicker1`; the spin box `mcaCheckSpectrumSpinBox<n>`.

- [ ] **Step 1: Say so on #636 before editing `mainwindow.py`** (AGENTS.md: a large change to `mainwindow.py` is
  announced on the task's issue), one sentence: "gui man: Task 4 of the compare-view plan replaces the MCA tab's
  Alternative fits sub-tab and its 'Fit alternatives' code in mainwindow.py with Compare presets." (The controller
  posts it; a subagent does not.)

- [ ] **Step 2: Write the failing GUI tests `tests/test_gui_mca_compare.py`**

```python
"""#636 §4: the MCA tab's "Compare presets" sub-tab (views.mcacompare, lss_core.mcacompare), which replaced #577's
Alternative fits: a list of presets, a reference, "Compare" (fitbench's presets.compare in a worker job, Stop keeps
the presets finished), nine pages and "To workbook". With the test double of compare (tests/fake_compare.py); before
gidder's sync lss_core.fitcore.presets has no compare, and the button is off and the pages wait. Seven-element data is
synthetic (tests/synthetic/mca_elements.py), written under tmp_path."""
import json
import threading

import numpy as np
import pytest

import fake_compare as FC
import mcacheck
import sweep
import test_gui_mca_elements as T
from lss_core import fitlines, mcaelements_fit, mcapresets
from lss_core import mcacompare as MC
from lss_core import workbook as workbookmod
from views import mcacompare as CV

NAME = 'Compare presets'


def _names(w):
    tabs = w.mcaSubTabs
    return tabs, [tabs.tabText(i) for i in range(tabs.count())]


def _fitted(window, qapp, tmp_path):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    T._fit(w, qapp)
    return w


def _show(w, qapp):
    tabs, names = _names(w)
    tabs.setCurrentIndex(names.index(NAME))
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e is not None and e['pages'] == CV.COMPARE
    return e


def _find(w, cls, name):
    from PyQt5 import QtWidgets
    return w.findChild(getattr(QtWidgets, cls), name)


def _picker(w):
    return _find(w, 'QComboBox', 'mcaMetaPagePicker1')


def _button(w):
    return _find(w, 'QPushButton', 'mcaComparePushButton')


def _list(w):
    return _find(w, 'QListWidget', 'mcaComparePresetsListWidget')


def _ref(w):
    return _find(w, 'QComboBox', 'mcaCompareReferenceComboBox')


def _export(w):
    return _find(w, 'QPushButton', 'mcaCompareExportPushButton')


def _page(w, qapp, k):
    _picker(w).setCurrentIndex(k)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'] is CV.COMPARE[k]
    return e


def _texts(e):
    return [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]


def _labelled(e):
    return [l for ax in e['canvas'].figure.axes for l in ax.lines if not l.get_label().startswith('_')]


def _title(e):
    return ' '.join(e['canvas'].figure._suptitle.get_text().split())


def _run(w, qapp, wrap=None):
    """Press "Compare", runInBackground wrapped to see what it is given; the calls."""
    calls = []
    real = w.runInBackground

    def spy(label, fn, *a, **k):
        calls.append((label, fn, a, k))
        if wrap is not None:
            return wrap(real, label, fn, *a, **k)
        return real(label, fn, *a, **k)
    w.runInBackground = spy
    try:
        _button(w).click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    return calls


def _gated(w, qapp, monkeypatch, action):
    """Run with the double waiting after the first preset; ``action(w)`` runs then, before the double goes on."""
    from PyQt5.QtCore import QTimer
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    seen = []

    def poll():
        if gate['reached'].is_set() and not seen:
            seen.append(_button(w).text())
            action(w)
            gate['go'].set()
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(poll)
    timer.start()
    try:
        _run(w, qapp)
    finally:
        timer.stop()
        gate['go'].set()
    return seen


@pytest.fixture
def compare(monkeypatch):
    return FC.install(monkeypatch)


@pytest.fixture
def no_compare(monkeypatch):
    FC.remove(monkeypatch)


@pytest.mark.gui
def test_the_sub_tab_replaces_the_alternative_fits_and_shows_with_element_checks(window, qapp, tmp_path, compare,
                                                                                recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    tabs, names = _names(w)
    assert names == ['Spectra'] + [l.name for l in mcacheck.LAYOUTS] + ['Elements', 'Element checks', NAME]
    i = names.index(NAME)
    assert tabs.isTabVisible(i) and tabs.tabToolTip(i) == CV.TIP
    assert w.mcaComparePage is w.mcaCheckPages[-1] and w.mcaComparePage['compare']
    p = _picker(w)
    assert [p.itemText(k) for k in range(p.count())] == [l.name for l in CV.COMPARE]
    choices, used = w.mcaCompareChoices()
    lst = _list(w)
    assert [lst.item(k).text() for k in range(lst.count())] == [c.name for c in choices]
    picked = [lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
    assert picked == MC.default_picks(choices, used) == w.mcaComparePicks
    r = _ref(w)
    assert [r.itemText(k) for k in range(r.count())] == picked and r.currentText() == used
    for wdg, tip in ((lst, CV.LIST_TIP), (r, CV.REF_TIP), (_export(w), CV.EXPORT_TIP)):
        assert wdg.toolTip() == tip
    assert lst.item(0).toolTip() == mcapresets.BUILT_IN_TIPS['gauss']
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert not tabs.isTabVisible(i)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_without_compare_the_button_is_off_and_the_pages_wait(window, qapp, tmp_path, no_compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    b = _button(w)
    assert not b.isEnabled() and MC.WAITS in b.toolTip() and b.text() == 'Compare' and not _export(w).isEnabled()
    for k in range(len(CV.COMPARE)):
        e = _page(w, qapp, k)
        assert CV.WAITS_TEXT in _texts(e) and not _labelled(e)
        assert not [ax for ax in e['canvas'].figure.axes if ax.tables]
    assert _run(w, qapp) == [] and w.mcaCompareData is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_compare_runs_the_job_on_fit_lines_spectra_with_the_presets_picked(window, qapp, tmp_path, compare, recorder):
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    e = _show(w, qapp)
    assert _button(w).isEnabled() and _button(w).toolTip() == CV.BUTTON_TIP and CV.NONE_YET in _texts(e)
    nums = w.mcaFitsCurrent()['nums']
    calls = _run(w, qapp)
    assert [c[0] for c in calls] == [w.COMPARE_LABEL] and calls[0][1] is MC.compare_job
    _, _, args, kw = calls[0]
    assert kw == dict(process=True, soft_stop_s=procjob.SOFT_STOP_S, keep_task=True)
    inp = args[0]
    assert [p['meta']['name'] for p in inp.presets] == w.mcaComparePicks
    assert inp.reference == _ref(w).currentText()
    assert len(inp.spectra) == len(nums) == 3
    assert all(np.array_equal(inp.spectra[k], w.mcaKeV(n)) for k, n in enumerate(nums))
    assert inp.line_options.x_range == pytest.approx((4.6, 5.4))            # Fit lines' window, keV
    ents, els = w.mcaElementsPlan(nums)
    series = w.mcaElementsSeries(nums, ents, els)
    assert inp.numbers == tuple(sorted(series))
    for k, el in enumerate(inp.numbers):                                    # the per-element fits' own series
        assert all(np.array_equal(a, b) for a, b in zip(inp.elements[k], series[el]))
    dt = mcaelements_fit.dt_factors_of(fitlines.elements_dt_factors(ents, sorted(series)), sorted(series),
                                       series, len(nums))
    assert np.array_equal(inp.dt_factors, dt)
    assert inp.beam_kev is None                     # the synthetic file's beam is fixed: the gate holds no scatter
    cd = w.mcaCompareData
    assert cd is not None and cd.key == w.mcaElementsKeyOf(nums) and cd.P == 3 and not cd.stopped
    assert np.array_equal(cd.frame, [n + 1 for n in nums]) and cd.rates is not None
    assert any(m.startswith('Compare: 3 of 3 presets fitted') for m in recorder.messages)
    assert w.mcaIntData is rows and w.mcaElementsData is elements            # Fit lines' results untouched
    assert _button(w).text() == 'Compare' and _export(w).isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_nine_pages_draw_from_the_result(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    for k, layout in enumerate(CV.COMPARE):
        e = _page(w, qapp, k)
        texts = _texts(e)
        assert CV.WAITS_TEXT not in texts and CV.AGAIN not in texts and CV.NONE_YET not in texts, layout.name
        assert ('reference: %s' % cd.reference) in _title(e)
        for l in _labelled(e):
            for n in cd.names:
                if l.get_label() == n:
                    assert l.get_color() == cd.colour(n)
    e = _page(w, qapp, 0)
    assert e['pick'].isEnabled() and [e['axes']['r%d' % k].get_visible() for k in range(3)] == [True] * 3
    e = _page(w, qapp, 8)
    assert len(e['axes']['table'].tables) == 1
    e = _page(w, qapp, 1)
    assert cd.reference in e['axes']['vs_ref_pct'].get_ylabel() and not e['pick'].isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_picks_and_the_reference_follow_the_list(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    lst = _list(w)
    first = [lst.item(k) for k in range(lst.count()) if lst.item(k).isSelected()]
    first[0].setSelected(False)                                    # keep two
    qapp.processEvents()
    two = [it.text() for it in first[1:]]
    assert w.mcaComparePicks == two
    r = _ref(w)
    assert [r.itemText(k) for k in range(r.count())] == two
    r.setCurrentIndex(1)
    calls = _run(w, qapp)
    assert calls[0][2][0].reference == two[1] and w.mcaCompareData.reference == two[1]
    for it in first[1:]:
        it.setSelected(False)
    qapp.processEvents()
    assert not _button(w).isEnabled() and _button(w).toolTip() == CV.BUTTON_PICKS % MC.MAX_PRESETS
    assert recorder.exceptions == []


@pytest.mark.gui
def test_more_presets_than_colours_are_refused(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    store = {}
    for k in range(3):
        p = mcapresets.built_in('gauss')
        p['line']['pull_centre_ev'] = 5.0 + k
        store, _ = mcapresets.save_user(store, 'mine %d' % k, p)
    w.setPreference('mca_presets', store)
    _show(w, qapp)
    lst = _list(w)
    for k in range(lst.count()):
        lst.item(k).setSelected(True)
    qapp.processEvents()
    assert len(w.mcaComparePicks) == 9 > MC.MAX_PRESETS
    assert not _button(w).isEnabled() and _button(w).toolTip() == CV.BUTTON_PICKS % MC.MAX_PRESETS
    assert recorder.exceptions == []


@pytest.mark.gui
def test_stop_keeps_the_presets_finished(window, qapp, tmp_path, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    _show(w, qapp)
    seen = _gated(w, qapp, monkeypatch, lambda w_: _button(w_).click())
    assert seen == ['Stop comparing']
    cd = w.mcaCompareData
    assert cd is not None and cd.stopped and cd.drawn() == [cd.names[0]]
    assert 'stopped: 2 of 3 presets not fitted' in _title(w.mcaCheckShown())
    assert w.mcaIntData is rows and w.mcaElementsData is elements and _button(w).text() == 'Compare'
    assert any('(stopped)' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_cancel_keeps_the_sum_and_the_element_results(window, qapp, tmp_path, compare, recorder):
    from lss_core import progress as progressmod
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    before = [list(r) for r in rows]
    _show(w, qapp)

    def cancelled(real, label, fn, *a, **k):
        raise progressmod.Cancelled()
    _run(w, qapp, wrap=cancelled)
    assert w.mcaCompareData is None
    assert w.mcaIntData is rows and [list(r) for r in w.mcaIntData] == before and w.mcaElementsData is elements
    assert any('Compare: stopped before any preset was kept' in m for m in recorder.messages)
    assert _button(w).text() == 'Compare' and _button(w).isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stop_whose_result_does_not_come_back_says_so(window, qapp, tmp_path, compare, recorder):
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)

    def timed_out(real, label, fn, *a, **k):
        raise procjob.StopTimedOut('cancelled: no result within %g s of Stop' % procjob.SOFT_STOP_S)
    seen = len(recorder.messages)
    _run(w, qapp, wrap=timed_out)
    new = recorder.messages[seen:]
    assert w.mcaCompareData is None
    assert any('did not come back within %g s of Stop' % procjob.SOFT_STOP_S in m for m in new), new
    assert not any('before any preset was kept' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_result_after_the_preference_was_turned_off_is_dropped(window, qapp, tmp_path, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _gated(w, qapp, monkeypatch, lambda w_: w_.setPreference('mca_elements', False))
    assert w.mcaCompareData is None
    assert any('turned off while the presets were compared' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stale_selection_says_compare_again_and_a_new_fit_lines_clears(window, qapp, tmp_path, compare, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    assert w.mcaCompareData is not None
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    _show(w, qapp)
    w.mcaCheckChanged()
    for k in range(len(CV.COMPARE)):
        e = _page(w, qapp, k)
        assert CV.AGAIN in _texts(e) and not _labelled(e)
        assert 'comparison kept is not of the spectra on show' in e['canvas'].toolTip()
    assert not _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_NEEDS)
    assert not _export(w).isEnabled()
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    T._fit(w, qapp)
    assert w.mcaCompareData is None
    _show(w, qapp)
    w.mcaCheckChanged()
    assert CV.NONE_YET in _texts(w.mcaCheckShown()) and _button(w).isEnabled()
    assert w.mcaCheckShown()['canvas'].toolTip() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_spectra_of_other_energies_are_refused(window, qapp, tmp_path, compare, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    nums = w.mcaFitsCurrent()['nums']
    real = w.mcaKeV

    def shifted(n):
        d = real(n)
        if n == nums[1]:
            d[:, 0] += 0.01                     # another calibration, the same channels
        return d
    monkeypatch.setattr(w, 'mcaKeV', shifted)
    seen = len(recorder.messages)
    assert _run(w, qapp) == [] and w.mcaCompareData is None
    new = recorder.messages[seen:]
    assert any('cannot be compared as one series' in m and 'different energy axes' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_showing_the_sub_tab_with_nothing_to_pick_keeps_the_shared_pick(window, qapp, tmp_path, compare, recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    w.mcaCheckPicked = 2
    e = _show(w, qapp)
    assert w.mcaCheckPicked == 2 and e['pick'].value() == 1
    assert recorder.exceptions == []


@pytest.mark.gui
def test_fit_lines_live_fits_do_not_redraw_the_page(window, qapp, tmp_path, compare, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    cur = w.mcaFitsCurrent()
    nums, fit = cur['nums'], cur['each'][0]
    e = _show(w, qapp)
    _run(w, qapp)
    w.mcaLiveStart(nums)
    draws = []
    monkeypatch.setattr(e['canvas'], 'draw_idle', lambda: draws.append(1))
    for k in range(len(nums)):
        w.mcaLiveFits([('fit', k, fit)])
    qapp.processEvents()
    assert draws == [] and w.mcaCheckShown() is e
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_closing_the_window_ends_a_running_compare_at_once(window, qapp, recorder):
    from PyQt5.QtGui import QCloseEvent

    class Running:
        done = False
        killed = 0

        def kill(self):
            self.killed += 1
    task = Running()
    window.__dict__.setdefault('backgroundTasks', {})[window.COMPARE_LABEL] = task
    try:
        window.closeEvent(QCloseEvent())
    finally:
        window.backgroundTasks.pop(window.COMPARE_LABEL, None)
    assert task.killed == 1 and window.mcaCompareClosing is True
    assert recorder.exceptions == []


@pytest.mark.gui
def test_hover_over_a_point_gives_compares_words(window, qapp, tmp_path, compare, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    e = _page(w, qapp, 1)
    e['canvas'].draw()
    ax = e['axes']['vs_ref_pct']
    name, xs, ys = ax._lss_cmp_points[0]
    px, py = ax.transData.transform((xs[0], ys[0]))
    text = CV.point_words(e['axes'], e['state'], MouseEvent('motion_notify_event', e['canvas'], px, py))
    assert text.startswith(name + ', point 1') and 'fake words' in text
    w.mcaMetaHover(e, MouseEvent('motion_notify_event', e['canvas'], px, py))      # the window's hover runs
    assert recorder.exceptions == []


@pytest.mark.gui
def test_to_workbook_saves_the_summary_as_one_result(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    _export(w).click()
    qapp.processEvents()
    wb = workbookmod.Workbook(w.workbookPath())
    saved = wb.results(kind=MC.KIND)
    assert len(saved) == 1 and saved[0]['label'] == MC.LABEL
    assert np.asarray(wb.data(saved[0]['id']), float).shape[0] == len(cd.names)
    st = json.loads(saved[0]['settings'])
    assert st['presets'] == list(cd.names) and st['reference'] == cd.reference
    assert wb.wb.sheetnames == list(workbookmod.SHEETS)
    assert recorder.exceptions == []
```

- [ ] **Step 3: Run them to see them fail**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_compare.py -n 4 -q`
Expected: failures, the sub-tab named 'Alternative fits' and `AttributeError: ... 'mcaCompareChoices'`.

- [ ] **Step 4: Factor Fit lines' plan into `mcaLinesPlan`**

In `mainwindow.py`, add after `mcaWidthCheck` (ends near line 15614):

```python
    def mcaLinesPlan(self,nums,data,width=('',None)):
        """Fit lines' plan (lss_core.fitlines.plan) of spectra ``nums`` (``data``: their mcaKeV) from the window's
        settings now: Fit lines' own, and the compare view's (#636 §4), so that both fit the same way. ``width``: what
        mcaWidthCheck said and its result (Fit lines'), or ('', None) for none. Raises fitlines.Refused (a ValueError)
        when the spectra do not share one energy axis."""
        return fitlines.plan(data,[self.mcaPar[n] for n in nums],self.mcaFitOptions,
                             typed_range=self.ui.mcaRanLineEdit.text(),k=self.mcaTabScale(),unit=self.mcaUnitName(),
                             line_opts=self.mcaLineOptions(),poisson=self.mcaFitPoisson(),
                             beam=self.mcaBeamEnergy(nums),
                             recommended=bool(self.prefs.get('mca_fit_recommended',False)),
                             width=width,elements_extra=self.mcaPresetExtra(),preset=self.mcaPreset)
```

and in `mcaFitLines` replace the `plan=fitlines.plan(...)` call (lines 15630–15636) by
`plan=self.mcaLinesPlan(nums,data,(width,self.mcaWidthResult))`, keeping the `try`/`except fitlines.Refused` around
it. Then run the golden window tests (memory: a change to Fit lines' path is checked by them first):
`"$(git config lss.python)" -m pytest tests/test_fitlines_window.py tests/test_gid_script_window.py -n 4 -q` — expected:
pass, byte-identical text.

- [ ] **Step 5: Replace the sub-tab and its code in `mainwindow.py`**

1. Imports: after `from lss_core import mcapresets` (line 58) add `from lss_core import mcacompare`.
2. In `updateMcaElementsTab`, replace the block from the comment `# the 'Alternative fits' sub-tab (#570)` to the end of
   the method (lines 2965–2980) with:

```python
        # the 'Compare presets' sub-tab (#636 §4; it replaced #577's Alternative fits): after Element checks, shown
        # exactly when it is; its list and reference pick what is compared, "Compare" runs fitbench's compare
        cmp=getattr(self,'mcaComparePage',None)
        if on and cmp is None:
            cmp=self.mcaComparePage=self.makeMcaComparePage(tabs)
        if cmp is not None:
            tabs.setTabVisible(tabs.indexOf(cmp['page']),on)
```

3. Rename `forgetMcaAlternatives` to `forgetMcaCompare` at its definition (line 3173) and its three callers (lines
   2590, 3031, 3171), with the body:

```python
    def forgetMcaCompare(self):
        """No comparison kept (#636 §4): a new file, a new Fit lines or sum, or the preference off."""
        self.mcaCompareData=None            # lss_core.mcacompare.CompareData, kept in memory only
```

   and in `forgetMcaElements`' docstring say "nor does the comparison of presets (#636), which is compared with those
   integrals".
4. In `closeEvent` (line 14669) replace `self.ALT_LABEL` by `self.COMPARE_LABEL`, `mcaAltClosing` by
   `mcaCompareClosing`, and the comment `#570: the Alternative fits end at once` by `#636: Compare presets ends at
   once`.
5. In `mcaMetaPageChanged` change the comment `# the spin box is the One point page's (the Alternative fits)` to
   `# the spin box is D1's and D7's (Compare presets)`.
6. In `mcaMetaHover`, replace the `elif ... metaview.ALT_HOVER` branch with:

```python
        elif any(e['layout'] is p for p in cview.HOVER):     # Compare presets: a preset's words, its bounds
            text=cview.point_words(e['axes'],e.get('state'),ev)
```

   with `from views import mcacompare as cview` at the top of the method.
7. Delete the whole section `# ---- #570: the Alternative fits ...` (from `ALT_LABEL='Fit alternatives'`, line 16140,
   through the end of `mcaFitAlternatives`, line 16339) and put in its place:

```python
    # ---- #636 §4: Compare presets (fitbench's compare, views.mcacompare.COMPARE) ----

    COMPARE_LABEL='Compare presets'        # the background task's label (runInBackground)

    def makeMcaComparePage(self,tabs):
        """The 'Compare presets' sub-tab (#636 §4): the nine pages on one canvas with the page picker and the spin box
        (D1, D7), and in the control row the presets' list, the reference, "Compare" and "To workbook"."""
        from PyQt5.QtWidgets import QAbstractItemView,QComboBox,QListWidget
        from views import mcacompare as cview
        lst=QListWidget()
        lst.setObjectName('mcaComparePresetsListWidget')
        lst.setSelectionMode(QAbstractItemView.MultiSelection)
        lst.setFixedHeight(4*lst.fontMetrics().height()+10)        # four rows in view, a fixed size
        lst.setMinimumWidth(220)
        lst.setToolTip(cview.LIST_TIP)
        ref=QComboBox()
        ref.setObjectName('mcaCompareReferenceComboBox')
        ref.setToolTip(cview.REF_TIP)
        btn=QPushButton('Compare')
        btn.setObjectName('mcaComparePushButton')
        btn.clicked.connect(lambda _c=False:self.mcaCompare())
        exp=QPushButton('To workbook')
        exp.setObjectName('mcaCompareExportPushButton')
        exp.setToolTip(cview.EXPORT_TIP)
        exp.clicked.connect(lambda _c=False:self.mcaCompareExport())
        ent=self.makeMcaCheckPage(tabs,cview.COMPARE[0],pages=cview.COMPARE,name=cview.NAME,tip=cview.TIP,
                                  page_tip=cview.PICK_TIP,widgets=(lst,ref,btn,exp))
        ent.update(compare=True,list=lst,reference=ref,button=btn,export=exp)
        self.mcaComparePage=ent
        lst.itemSelectionChanged.connect(self.mcaCompareListChanged)
        ref.currentIndexChanged.connect(lambda _k:self.mcaCompareButtonState())
        self.mcaCompareFill()
        self.mcaCompareButtonState()
        return ent

    def mcaCompareChoices(self):
        """(the presets offered, the in-use one's name): lss_core.mcacompare.choices of the preset in force
        (mcaPreset) and the user's presets (the preference 'mca_presets')."""
        store={k:v for k,v in (self.prefs.get('mca_presets') or {}).items() if isinstance(v,dict)}
        return mcacompare.choices(self.mcaPreset,store)

    def mcaCompareFill(self):
        """The list made again from mcaCompareChoices, the picks kept where their names still exist (else the
        defaults: the one in use and built-ins 1, 3 and 5), then the reference."""
        from PyQt5.QtWidgets import QListWidgetItem
        ent=getattr(self,'mcaComparePage',None)
        if ent is None:
            return
        choices,used=self.mcaCompareChoices()
        names=[c.name for c in choices]
        kept=[n for n in (getattr(self,'mcaComparePicks',None) or []) if n in names]
        picks=kept or mcacompare.default_picks(choices,used)
        lst=ent['list']
        lst.blockSignals(True)
        lst.clear()
        for c in choices:
            it=QListWidgetItem(c.name)
            it.setToolTip(c.tip)
            lst.addItem(it)
            it.setSelected(c.name in picks)
        lst.blockSignals(False)
        self.mcaComparePicks=[n for n in names if n in picks]
        self.mcaCompareUsed=used
        self.mcaCompareFillReference()

    def mcaCompareListChanged(self):
        ent=self.mcaComparePage
        lst=ent['list']
        self.mcaComparePicks=[lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
        self.mcaCompareFillReference()
        self.mcaCompareButtonState()

    def mcaCompareFillReference(self):
        """The reference combo: the presets picked; the one shown kept, else the one in use, else the first."""
        ref=self.mcaComparePage['reference']
        now=ref.currentText()
        picks=list(getattr(self,'mcaComparePicks',None) or [])
        ref.blockSignals(True)
        ref.clear()
        ref.addItems(picks)
        want=now if now in picks else getattr(self,'mcaCompareUsed',None)
        ref.setCurrentIndex(picks.index(want) if want in picks else 0)
        ref.blockSignals(False)

    def mcaCompareReference(self):
        ent=getattr(self,'mcaComparePage',None)
        return ent['reference'].currentText() if ent is not None else None

    def mcaCompareTarget(self):
        """(nums, plan) of the spectra compare would be given: Fit lines' spectra while its result is current
        (mcaFitsCurrent) and its rows are on show, with the per-element plan (mcaElementsPlan) and Fit lines' window
        (mcaSumScript); else (None, why not)."""
        cur=self.mcaFitsCurrent()
        if cur is None or not getattr(self,'mcaSumScript',None):
            return None,'no Fit lines of the spectra on show'
        nums=list(cur['nums'])
        if len(getattr(self,'mcaIntData',None) or [])!=len(nums):
            return None,'the result rows on show are not Fit lines\' of these spectra'
        plan=self.mcaElementsPlan(nums)
        if plan is None:
            return None,'no per-element spectra (the preference off, or a file of one element)'
        return nums,plan

    def mcaCompareButtonState(self):
        """"Compare": off, saying WAITS, without fitbench's compare; "Stop comparing" while it runs; on after a Fit
        lines whose spectra are on show with 1 to MAX_PRESETS presets ticked; else off, saying what it needs. The
        list and the reference are off while it runs; "To workbook" is on while a comparison of the spectra on show is
        kept."""
        from views import mcacompare as cview
        ent=getattr(self,'mcaComparePage',None)
        if ent is None:
            return
        b=ent['button']
        task=(getattr(self,'backgroundTasks',None) or {}).get(self.COMPARE_LABEL)
        running=task is not None and not task.done
        ent['list'].setEnabled(not running)
        ent['reference'].setEnabled(not running)
        ent['export'].setEnabled(not running and self.mcaCompareState().get('cmp') is not None)
        if running:
            b.setText('Stop comparing')
            b.setEnabled(True)
            b.setToolTip(cview.BUTTON_STOP)
            return
        b.setText('Compare')
        if not mcacompare.available():
            b.setEnabled(False)
            b.setToolTip('Off: this tab '+mcacompare.WAITS+'.'+(
                ' The module did not import: %s.' % mcacompare.import_error if mcacompare.import_error else ''))
            return
        nums,why=self.mcaCompareTarget()
        if nums is None:
            b.setEnabled(False)
            b.setToolTip(cview.BUTTON_NEEDS+' Now: %s.' % why)
            return
        picks=getattr(self,'mcaComparePicks',None) or []
        if not 1<=len(picks)<=mcacompare.MAX_PRESETS:
            b.setEnabled(False)
            b.setToolTip(cview.BUTTON_PICKS % mcacompare.MAX_PRESETS)
            return
        b.setEnabled(True)
        b.setToolTip(cview.BUTTON_TIP)

    @staticmethod
    def mcaSummedRates(ents,elements):
        """The summed rate of ``elements`` per spectrum (Mcps; ElementSpectra.rate, NaN where none is known), or None
        when none is: D6's x."""
        rates=[]
        for es,p in ents:
            use=[e for e in elements if e in es.elements]
            r=np.asarray(es.rate()[p,es.indices(use)],float)
            r=r[np.isfinite(r)]
            rates.append(float(r.sum())/1e6 if r.size else float('nan'))
        rates=np.asarray(rates,float)
        return rates if np.isfinite(rates).any() else None

    def mcaCompareInputs(self,nums,eplan):
        """(lss_core.mcacompare.CompareInputs, the summed rates) for spectra ``nums`` with the per-element plan
        ``eplan``: Fit lines' plan made again (mcaLinesPlan) with Fit lines' window (mcaSumScript), the elements'
        series (mcaElementsSeries), dead-time factors and beam energies as Fit lines' per-element fits get them, the
        presets picked (in the list's order) and the reference. Raises ValueError (fitlines.Refused among them) where
        the spectra do not share one energy axis."""
        data=[self.mcaKeV(n) for n in nums]
        plan=self.mcaLinesPlan(nums,data)
        lo,hi=sorted(float(v) for v in self.mcaSumScript[1:3])
        plan.options=dataclasses.replace(plan.options,x_range=(lo,hi))
        ents,elements=eplan
        spectra=self.mcaElementsSeries(nums,ents,elements)
        dt=fitlines.elements_dt_factors(ents,sorted(spectra))
        choices,_used=self.mcaCompareChoices()
        by={c.name:c.preset for c in choices}
        picks=[n for n in (getattr(self,'mcaComparePicks',None) or []) if n in by]
        inp=mcacompare.inputs([by[n] for n in picks],plan,spectra,dt,fitlines.elements_beams(ents),
                              self.mcaCompareReference())
        return inp,self.mcaSummedRates(ents,elements)

    def mcaCompare(self):
        """The button "Compare" (#636 §4; the owner, 2026-12-13: "compare fit models/presets on the scan, and view all
        the diagnostic plots"): fitbench's compare of the presets picked on the spectra Fit lines fitted, in a worker
        process (mcacompare.compare_job), with the soft stop: pressed again ("Stop comparing"), the presets finished
        are kept. Fit lines' results are not touched. The result is kept in memory (mcaCompareData), keyed with
        mcaElementsKeyOf, and dropped if Fit lines' rows changed meanwhile."""
        task=(getattr(self,'backgroundTasks',None) or {}).get(self.COMPARE_LABEL)
        if task is not None and not task.done:
            task.cancel()
            return
        if not mcacompare.available():
            self.notify('Compare: this tab '+mcacompare.WAITS+'.',title=self.COMPARE_LABEL,level='info')
            return
        nums,eplan=self.mcaCompareTarget()
        if nums is None:
            self.notify('Compare: Fit lines first, with the per-element fits on (%s).' % eplan,
                        title=self.COMPARE_LABEL,level='info')
            return
        if not 1<=len(getattr(self,'mcaComparePicks',None) or [])<=mcacompare.MAX_PRESETS:
            self.notify('Compare: tick 1 to %d presets in the list.' % mcacompare.MAX_PRESETS,
                        title=self.COMPARE_LABEL,level='info')
            return
        try:
            inp,rates=self.mcaCompareInputs(nums,eplan)
        except (ValueError,IndexError) as e:
            self.notify('Compare: the spectra cannot be compared as one series (%s).' % e,title=self.COMPARE_LABEL)
            return
        rows=self.mcaIntData
        key=self.mcaElementsKeyOf(nums)
        t0=time.monotonic()
        try:
            cmp=self.runInBackground(self.COMPARE_LABEL,mcacompare.compare_job,inp,process=True,
                                     soft_stop_s=procjob.SOFT_STOP_S,keep_task=True)
        except procjob.StopTimedOut:
            self.notify('Compare: fitbench\'s compare did not come back within %g s of Stop; nothing is kept. Fit '
                        'lines\' results are as they were.' % procjob.SOFT_STOP_S,title=self.COMPARE_LABEL,
                        level='info')
            return
        except progressmod.Cancelled:
            if not getattr(self,'mcaCompareClosing',False):
                self.notify('Compare: stopped before any preset was kept; Fit lines\' results are as they were.',
                            title=self.COMPARE_LABEL,level='info')
            return
        except (procjob.JobFailed,ImportError,np.linalg.LinAlgError,ValueError,RuntimeError,FloatingPointError,
                TypeError,AttributeError,KeyError) as e:        # the last three: compare's interface not as expected
            self.log.exception('Compare failed')
            self.notify('Compare: fitbench\'s compare failed (%s); Fit lines\' results are as they were.' % e,
                        title=self.COMPARE_LABEL)
            return
        finally:
            task=(getattr(self,'endedTasks',None) or {}).pop(self.COMPARE_LABEL,None)
            self.mcaCompareButtonState()
        if cmp is statusprogress.BUSY:
            return
        stopped=bool(getattr(task,'stopped',False) or getattr(getattr(task,'progress',None),'cancelled',False))
        seconds=time.monotonic()-t0
        if not self.prefs.get('mca_elements',False):      # turned off meanwhile: nothing is kept with it off
            self.notify('Compare: the per-element fits were turned off while the presets were compared; the '
                        'comparison is dropped.',title=self.COMPARE_LABEL,level='info')
            return
        if self.mcaIntData is not rows or self.mcaElementsKeyOf(nums)!=key:
            self.notify('Compare: the result rows or the spectra changed while the presets were compared (a sum, a '
                        'merge or another selection); the comparison is dropped. Press "Compare" again to make it.',
                        title=self.COMPARE_LABEL,level='info')
            return
        r=np.asarray(rows,float)
        try:
            cd=mcacompare.build(cmp,inp,r[:,0],dict(frame=r[:,0],q=r[:,1],energy=r[:,2]),rates=rates,
                                seconds=seconds,stopped=stopped,
                                line_p=getattr(mcacompare.compare_function(),'LINE_P',None))
        except (ValueError,TypeError,AttributeError,KeyError) as e:
            self.log.exception('Compare: the result was not read')
            self.notify('Compare: fitbench\'s result is not of these spectra (%s); dropped.' % e,
                        title=self.COMPARE_LABEL)
            return
        cd.key=key
        self.mcaCompareData=cd
        self.notify(mcacompare.done_text(cd),title=self.COMPARE_LABEL,level='info')
        self.mcaCompareButtonState()
        self.mcaCheckChanged()

    def mcaCompareState(self):
        """The state the Compare presets pages draw (views.mcacompare): ``cmp``, the kept CompareData while it is of
        the spectra on show (mcaElementsStale with it, and Fit lines' rows the same frames), else None; ``why`` and
        ``why_tip``, why a kept one is not drawn; ``waits``, compare not there; ``spectra``, the points for the spin
        box; ``xkey``, ``xlabel``."""
        from views import mcameta as metaview
        xkey=('frame','q','energy')[min(max(self.ui.mcaXAxisComboBox.currentIndex(),0),2)]
        waits=not mcacompare.available()
        cd=getattr(self,'mcaCompareData',None)
        why=''
        if cd is not None and not waits:
            why=self.mcaElementsStale(kept=cd) or ''
            rows=getattr(self,'mcaIntData',None) or []
            if not why:
                try:
                    same=len(rows)==cd.P and np.allclose([float(r[0]) for r in rows],cd.frame)
                except (TypeError,ValueError,IndexError):
                    same=False
                if not same:
                    why='the result rows on show were made anew since (a Sum All, a merge or an edit)'
        drawn=cd if (cd is not None and not waits and not why) else None
        xlabel=metaview.XLABELS[xkey]
        if drawn is not None:
            xkey,xlabel=metaview.x_axis(dict(x=drawn.x),xkey)
        nums,_why=self.mcaCompareTarget()
        n=drawn.P if drawn is not None else len(nums or [])
        return dict(cmp=drawn,waits=waits,why=why,
                    why_tip=('The comparison kept is not of the spectra on show: %s. Press "Compare" again for these '
                             'spectra.' % why) if why else '',
                    spectra=list(range(n)),xkey=xkey,xlabel=xlabel)

    def mcaCompareExport(self):
        """"To workbook": D9's table as one saved result (lss_core.mcacompare.workbook_item, kind 'preset compare');
        the ids saved."""
        cd=self.mcaCompareState().get('cmp')
        if cd is None:
            self.notify('Compare: nothing to save: press "Compare" for the spectra on show first.',
                        title=self.COMPARE_LABEL,level='info')
            return []
        return self.saveToWorkbook(mcacompare.KIND,[mcacompare.workbook_item(cd,self.selectedScanNums)])
```

8. In `mcaCheckRefresh` (line 16363) replace the two lines `if e is not None and e.get('alt'): self.mcaAltButtonState()`
   with:

```python
        if e is not None and e.get('compare') and not (getattr(self,'backgroundTasks',None) or {}).get(
                self.COMPARE_LABEL):
            self.mcaCompareFill()               # on show: the presets as the library holds them now
            self.mcaCompareButtonState()
```

9. In `mcaCheckState` (line 16581) replace `return self.mcaAlternativesState() if e.get('alt') else
   self.mcaMetaState()` with `return self.mcaCompareState() if e.get('compare') else self.mcaMetaState()`.

- [ ] **Step 6: Remove the Alternative fits from the other modules**

- `views/mcameta.py`: delete the docstring paragraph from "The "Alternative fits" sub-tab" (line 22) through "One
  colour per shape ... no fit is made here." (line 44), putting in its place one sentence: "The Compare presets
  sub-tab, which replaced the Alternative fits (#636 §4), is views/mcacompare.py." Delete everything from the line
  `# ==== the Alternative fits (fitbench's candidate shapes)` (line 285) to the end of the file. Remove the import
  `from lss_core import mcameta as M` if nothing left uses `M` (grep `M\.` in the file).
- `lss_core/mcameta.py`: delete the docstring paragraph "The "Alternative fits" pages draw ..." (lines 23–27) and
  everything from `# ---- the Alternative fits` (line 101) to the end; remove `import dataclasses` and
  `import importlib` if unused.
- `lss_core/procjob.py`: delete `fit_alternatives_job` (from line 393 to its end); in the module docstring (line 16)
  replace "(a soft stop, opt-in: the Alternative fits, whose Stop keeps the points finished)" with "(a soft stop,
  opt-in: Compare presets, whose Stop keeps the presets finished)"; line 48's comment "(the Alternative fits)" with
  "(Compare presets)"; and in the docstring near line 190 replace "the window passes ``stopped`` to
  ``mcameta.build_alternatives``, whose ``partial`` is stopped with points missing" with "the window passes
  ``stopped`` to ``mcacompare.build``".
- `lss_core/plotstyle.py`: delete `SHAPE_COLOURS` and its comment (lines 23–25), and in `PRESET_COLOURS`' comment
  replace "the first five are the Alternative fits' shape colours it replaced" with "the first five were the
  Alternative fits' shape colours".
- `statusprogress.py:29`: replace "Alternative fits" with "Compare presets" in the comment.
- `tests/test_mcameta.py`: delete from `# ---- task 3: the Alternative fits' job and series` (line 257) through
  `test_import_error_says_what_the_last_attempt_gave` (ends line 694); keep the two tests after it. In the module
  docstring replace the "Task 3: ..." paragraph with "The Alternative fits' tests were replaced by
  tests/test_mcacompare.py and tests/test_gui_mca_compare.py (#636 §4)." Remove imports no longer used
  (`dataclasses`, `functools`, `pickle`, `sys`, `threading`, `time`, `procjob`, `pg`, `lss_core.fitcore` — check each
  with grep; `types` stays, the last test uses it).
- `tests/test_gui_mca_meta.py`: delete from `# ---- task 4: the Alternative fits sub-tab` (line 356) to the end; in
  the module docstring replace the "Task 4: ..." paragraph with "The Alternative fits' tests were replaced by
  tests/test_gui_mca_compare.py (#636 §4)."; set `ALT = 'Compare presets'` (line 23) and keep the first test's names
  assertion, which then reads `['Spectra'] + [...] + ['Elements', NAME, 'Compare presets']`; remove imports no longer
  used (`threading`, `TM`, `S` — check with grep).

The removed tests and what replaces each (none is weakened: each behaviour is asserted again on the new path):

| removed (test_gui_mca_meta / test_mcameta) | replaced by |
|---|---|
| `test_without_fitbenchs_function_the_button_is_off_and_the_pages_wait` | `test_gui_mca_compare::test_without_compare_the_button_is_off_and_the_pages_wait` |
| `test_the_button_runs_fitbenchs_job_on_fit_lines_spectra` | `test_compare_runs_the_job_on_fit_lines_spectra_with_the_presets_picked` |
| `test_the_five_pages_draw_from_the_result`, `test_fitbenchs_rate_curve_is_drawn_as_a_line_when_given`, `test_a_fit_that_did_not_converge_is_drawn_pale_with_fitbenchs_reason` | `test_the_nine_pages_draw_from_the_result`; `test_views_mcacompare` (D1–D9, D6's no-law, D8's not converged) |
| `test_stop_keeps_the_points_fitted`, `test_stopping_after_two_points_keeps_the_two`, `test_a_thread_task_cancelled_returns_the_partial_result`, `test_stop_in_a_worker_process_keeps_the_points_finished` | `test_stop_keeps_the_presets_finished`; `test_mcacompare::test_a_stop_keeps_the_presets_finished` (a worker process with the real compare: Task 7) |
| `test_no_known_rate_gives_none_to_fitbench_and_page_5_says_so` | `test_views_mcacompare::test_d6_says_no_rate_is_known` |
| `test_a_result_after_the_preference_was_turned_off_is_dropped`, `test_a_cancel_keeps_the_sum_and_the_element_results`, `test_a_stale_selection_says_again_and_a_new_fit_lines_clears`, `test_showing_the_sub_tab_with_nothing_to_pick_keeps_the_shared_pick`, `test_spectra_of_other_energies_are_refused`, `test_a_stop_whose_result_does_not_come_back_says_so`, `test_fit_lines_live_fits_do_not_redraw_the_page`, `test_closing_the_window_ends_a_running_job_at_once` | the tests of the same names (or "compare" for "job") in `test_gui_mca_compare.py` |
| `test_a_point_with_no_fit_on_a_run_not_stopped_is_not_called_stopped`, `test_a_gap_before_the_stop_is_fitbenchs_and_one_after_it_the_stops` | `test_mcacompare::test_a_failed_preset_is_kept_as_a_row_and_not_drawn`; `test_views_mcacompare::test_the_titles_name_the_reference_and_the_gaps` |
| `test_alternatives_off_without_fitbenchs_function`, `test_alternatives_on_with_the_fake`, `test_a_shapes_module_that_fails_otherwise_is_off_and_says_why`, `test_import_error_says_what_the_last_attempt_gave` | `test_mcacompare::test_off_without_compare_and_on_with_it`, `test_a_presets_module_that_fails_to_import_is_off_and_says_why` |
| `test_the_job_steps_its_progress_and_its_result_pickles`, `test_the_job_steps_once_per_point_and_not_for_the_sum` | `test_mcacompare::test_the_job_calls_compare_and_its_result_pickles` (compare steps its own progress, one stage per preset) |
| `test_build_alternatives_keeps_the_result`, `test_the_series_by_hand`, `test_a_series_with_no_fits_is_nan`, `test_bad_values_are_nan_not_errors`, `test_param_and_param_at_bound`, `test_more_points_than_frames_or_names_not_one_per_kind_raise`, `test_the_rate_curve_is_carried_when_given_and_empty_otherwise`, `test_the_docstrings_say_no_stand_in_numbers_are_made` | `test_mcacompare::test_build_*`, `test_along_by_hand`, `test_stats_lists_bounds_and_curves`, `test_health_and_summary_rows` |

- [ ] **Step 7: Run the tests to see them pass**

Run: `"$(git config lss.python)" -m pytest tests/test_mcacompare.py tests/test_views_mcacompare.py tests/test_mcameta.py tests/test_procjob.py tests/test_gui_status_progress.py -n 4 -q`
then: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_compare.py tests/test_gui_mca_meta.py tests/test_gui_mca_fit_check.py tests/test_gui_mca_element_views.py tests/test_gui_mca_elements.py tests/test_gui_mca_presets.py tests/test_fitlines_window.py -n 4 -q`
Expected: all pass. Then grep for leftovers: `grep -rn "fit_candidates_series\|AlternativesData\|ALT_LABEL\|mcaAlt\|SHAPE_COLOURS\|fit_alternatives" --include=*.py .`
must print nothing outside `.superpowers/` and `docs/`.

- [ ] **Step 8: The trail**

`docs/MANUAL_NOTES.md`:
1. At the start of the 'Alternative fits' entry (line 2268) replace `- **MCA sub-tab 'Alternative fits' (#570 meta
   tabs, 2026-12-10;` with `- **(Replaced on 2026-12-14 by 'Compare presets', #636 §4; kept as the record of #577.)
   MCA sub-tab 'Alternative fits' (#570 meta tabs, 2026-12-10;`.
2. Replace the two lines `  - **Not yet:** comparing presets on a scan (#636 §4, which replaces the Alternative fits
   tab) comes after fitbench's` / `    `compare` is synced.` with `  - **Comparing presets on a scan** (#636 §4): the
   MCA tab's 'Compare presets' sub-tab, which replaced the Alternative fits tab; it waits for fitbench's` /
   `    `compare` until gidder's sync.`
3. Add at the end of the file:

```markdown
- **MCA sub-tab 'Compare presets' (#636 §4, 2026-12-14; owner, 2026-12-13: "compare fit models/presets on the scan,
  and view all the diagnostic plots"; it replaced #577's 'Alternative fits'):** shown exactly when 'Element checks' is,
  after it. It fits the presets ticked in its list on the spectra Fit lines fitted, with fitbench's compare
  (`lss_core.fitcore.presets.compare`), on the elements, dead-time factors and beam energies Fit lines used, so a
  preset gives the numbers Fit lines would give with it. Diagnostics only: kept in memory, Fit lines' numbers are
  unchanged. Until gidder's sync brings `compare`, the button is off and every page says it waits.
  - **The presets list** (`mcaComparePresetsListWidget`): tick 1 to 8 (one colour each). At first the one in use and
    built-ins 1, 3 and 5 (Gaussian; Tail; Tail, scatter held). An edited preset in use not saved is an item of its
    own, "In use: … (modified)". Caveat: only the per-element fit is compared; presets that differ only in the sum
    fit's width or noise compare equal.
  - **The reference** (`mcaCompareReferenceComboBox`): what the others are measured against on D1, D2, D4 and D9; at
    first the preset in use. compare replaces a reference that fails, and says so.
  - **Compare / Stop comparing** (`mcaComparePushButton`): runs in a worker process with its progress in the status
    bar; Stop keeps the presets finished (the titles say "stopped: k of n presets not fitted"); without a result
    within 10 s of Stop nothing is kept. The spectra must share one energy axis.
  - **The page box** picks D1 One point (the spin box's spectrum with every preset's model, the reference's parts, a
    residual panel per preset with χ²/dof, lag-1, runs z and the area against the reference; the held scatter drawn as
    one, elastic and Compton not split yet), D2 Along the scan, D3 Parameters, D4 Is the extra component warranted?
    (Δχ² against the reference; the likelihood-ratio 95 % line only on pairs compare says are nested), D5 Misfit
    against counts, D6 Shape against rate (no rate law's curve: none ships), D7 The scatter held (the below-edge
    source and its shape fit; at the point the fit window stands in for the sizing window, which compare does not give
    yet), D8 Fit health and D9 Summary table (compare's QAIC and advice, not applied). Hover over a point on D2, D3, D5
    and D6 for compare's words.
  - **To workbook** (`mcaCompareExportPushButton`): D9's table as one saved result of kind "preset compare", label
    "Compare" (a Data row per preset; the presets, the reference and the advice in its settings). The workbook keeps
    its seven sheets (the owner's limit), so there is no "Compare" sheet; filter Saved or Data by the kind or label.
  - Caveats (tooltips): compare areas, not centres (the tail's stated errors run large, its centre is the core's); the
    scatter held needs the beam energies and points below the edge; the sizing window's other lines are the family's
    fixed list; no measured rate law ships; at high rate the line moves by more than its errors whatever the preset
    (#631, the issue on the line's rate blur).
```

`docs/COMPARISONS.md`: add a row after the last (take the next free C-number after merging `origin/main`; C142 at the
time of writing):

```markdown
| C142 | The MCA tab's comparison of line models (2026-12-14, #636 §4, the MCA fit options as presets): old, #577's Alternative fits, fitbench's five fixed candidate shapes (`fit_candidates_series`, never shipped); new, the user's presets compared on Fit lines' spectra by fitbench's `fitcore.presets.compare`, nine pages D1–D9 (`lss_core.mcacompare`, `views/mcacompare.py`) | synthetic: the window's seven-element file and synthetic spectra, with a test double of compare (`tests/fake_compare.py`); real: none yet (compare is not synced) | the view's wiring: compare is given Fit lines' plan, window, element series, dead-time factors and gated beams; Stop keeps the presets finished; the pages draw compare's numbers and wait without it. No output number changes | T (tests, the double); reading only for the real compare until the sync (Task 7 of `docs/superpowers/plans/2026-12-14-mca-compare-view.md`) | none | `pytest tests/test_mcacompare.py tests/test_views_mcacompare.py tests/test_gui_mca_compare.py` | `docs/notes/2026-12-14-mca-compare-view.md` |
```

Create `docs/notes/2026-12-14-mca-compare-view.md`:

```markdown
# The MCA tab's Compare presets view, built against compare's interface before the sync

- **Date, who:** 2026-12-14, gui man (the compare view of #636 §4, the spec of the MCA fit options as presets)
- **Answer:** the MCA tab's "Alternative fits" sub-tab became "Compare presets": the presets ticked in a list are
  fitted on Fit lines' spectra by fitbench's `fitcore.presets.compare` (gidder's, settled on 2026-12-14), with a
  reference preset, and nine pages D1–D9 draw compare's numbers. Element checks gained a preset selector, and the
  experiment layout's Fluorescence page the same tab. Compare is given Fit lines' own inputs (the plan rebuilt by the
  same call, Fit lines' window, the elements' series, dead-time factors and the beams behind the reader's gate on the
  held scatter), so a preset compared gives the numbers Fit lines would give with it. The old path
  (`fit_candidates_series`, which never shipped) was removed with its tests replaced.
- **What waits:** until gidder's sync the view is off and says so. compare does not split the held scatter into
  elastic and Compton yet (D1 draws it as one), gives no sizing window (D7 draws the fit window), and no rate law
  ships (D6 draws no curve).
- **A choice made here:** D9's export is a saved result of kind 'preset compare', label 'Compare', not a "Compare"
  sheet: the workbook keeps seven sheets (the owner's limit, pinned by tests/test_workbook.py and tests/test_masks.py).
- **How it is known:** tests with a test double of compare (`tests/test_mcacompare.py`,
  `tests/test_views_mcacompare.py`, `tests/test_gui_mca_compare.py`, `tests/test_expgui_fluo_compare.py`); the real
  compare is reading only until the sync, when `tests/test_mcacompare_real.py` and the private
  `tests/test_private_mca_compare.py` (rule 16) run.
- **Numbers that changed:** none (diagnostics; Fit lines is untouched).
```

- [ ] **Step 9: Commit**

```bash
git add mainwindow.py views/mcacompare.py views/mcameta.py lss_core/mcameta.py lss_core/procjob.py lss_core/plotstyle.py statusprogress.py tests/test_gui_mca_compare.py tests/test_gui_mca_meta.py tests/test_mcameta.py docs/MANUAL_NOTES.md docs/COMPARISONS.md docs/notes/2026-12-14-mca-compare-view.md
git commit -m "Compare presets, task 4: the MCA sub-tab replaces the Alternative fits (#636)

The presets list, the reference, Compare with Stop (a worker process; Stop keeps the presets finished) and To
workbook (D9's table as a 'preset compare' result: the workbook keeps seven sheets). The Fit alternatives path,
which waited for a function that never shipped, is removed and its tests replaced.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Element checks' preset selector

**Files:**
- Modify: `mainwindow.py` (`updateMcaElementsTab`'s Element checks block, `mcaMetaState`, `mcaCompare`,
  `mcaCheckRefresh`), `tests/test_gui_mca_compare.py` (append), `docs/MANUAL_NOTES.md` (one line)

**Interfaces:**
- Consumes: `mcacompare.elements_data_of(cd, name, q, energy)`, `mcameta.element_checks(d, rows)`,
  `views.mcacompare.SELECTOR_TIP`, `SELECTOR_FIT_LINES`; `mcaCompareState()`.
- Produces: `MainWindow.mcaMetaPresetCombo` (QComboBox `mcaMetaPresetComboBox` in Element checks' control row; item 0
  `SELECTOR_FIT_LINES` with data None, then one item per compared preset with a fit, data its name);
  `MainWindow.mcaCompareFillSelector()`; `mcaMetaState()` reads the selector.

- [ ] **Step 1: Append the failing tests to `tests/test_gui_mca_compare.py`**

```python
# ---- task 5: Element checks' preset selector ---------------------------------------------------------------------------

def _selector(w):
    return _find(w, 'QComboBox', 'mcaMetaPresetComboBox')


def _meta_show(w, qapp):
    tabs, names = _names(w)
    tabs.setCurrentIndex(names.index('Element checks'))
    qapp.processEvents()
    return w.mcaCheckShown()


@pytest.mark.gui
def test_the_selector_reads_fit_lines_fits_until_a_preset_is_compared(window, qapp, tmp_path, compare, recorder):
    from views import mcameta as MV
    w = _fitted(window, qapp, tmp_path)
    s = _selector(w)
    assert s is not None and s.count() == 1 and s.itemText(0) == CV.SELECTOR_FIT_LINES and s.itemData(0) is None
    assert s.toolTip() == CV.SELECTOR_TIP
    e = _meta_show(w, qapp)
    assert e['pages'] == MV.ELEMENT_CHECKS and e['state']['meta'] is not None
    _show(w, qapp)
    _run(w, qapp)                    # the double gives no fits: no preset is offered
    assert s.count() == 1
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_selector_draws_a_compared_presets_element_checks(window, qapp, tmp_path, monkeypatch, recorder):
    from lss_core import mcameta
    w = _fitted(window, qapp, tmp_path)
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    s = _selector(w)
    assert [s.itemText(k) for k in range(s.count())] == [CV.SELECTOR_FIT_LINES] + list(cd.names)
    s.setCurrentIndex(2)
    e = _meta_show(w, qapp)
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    d = MC.elements_data_of(cd, cd.names[1], cd.x['q'], cd.x['energy'])
    want = mcameta.element_checks(d, np.asarray(w.mcaIntData, float))
    got = e['state']['meta']
    for el in want['fwhm_ev']:
        assert np.allclose(got['fwhm_ev'][el], want['fwhm_ev'][el], equal_nan=True)
    assert cd.names[1] in e['state']['method']
    fl = mcameta.element_checks(w.mcaElementsPaired(), np.asarray(w.mcaIntData, float))
    s.setCurrentIndex(0)
    qapp.processEvents()
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    for el in fl['fwhm_ev']:
        assert np.allclose(e['state']['meta']['fwhm_ev'][el], fl['fwhm_ev'][el], equal_nan=True)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_selector_says_compare_again_for_other_spectra(window, qapp, tmp_path, monkeypatch, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    _show(w, qapp)
    _run(w, qapp)
    _selector(w).setCurrentIndex(1)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    e = _meta_show(w, qapp)
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    assert e['state']['meta'] is None and 'comparison kept is not of the spectra on show' in e['state']['why']
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_compare.py -k selector -n 4 -q`
Expected: fail, `_selector(w)` is None.

- [ ] **Step 3: Implement the selector**

1. In `updateMcaElementsTab`, the Element checks block (lines 2957–2964), make the combo and pass it as a widget:

```python
        meta=getattr(self,'mcaMetaPage',None)
        if on and meta is None:
            from PyQt5.QtWidgets import QComboBox
            from views import mcameta as metaview
            from views import mcacompare as cview
            sel=self.mcaMetaPresetCombo=QComboBox()
            sel.setObjectName('mcaMetaPresetComboBox')
            sel.addItem(cview.SELECTOR_FIT_LINES,None)
            sel.setToolTip(cview.SELECTOR_TIP)
            sel.currentIndexChanged.connect(lambda _k:self.mcaCheckChanged())
            meta=self.mcaMetaPage=self.makeMcaCheckPage(tabs,metaview.ELEMENT_CHECKS[0],pages=metaview.ELEMENT_CHECKS,
                                                       name=metaview.NAME,tip=metaview.TIP,
                                                       page_tip=metaview.PICK_TIP,point=False,widgets=(sel,))
            self.mcaCompareFillSelector()
```

2. Add after `mcaCompareExport`:

```python
    def mcaCompareFillSelector(self):
        """Element checks' preset selector (#636 §4): "Fit lines' fits", then each preset compared on the spectra on
        show that has a per-element fit; the one chosen kept where it is still offered."""
        from views import mcacompare as cview
        sel=getattr(self,'mcaMetaPresetCombo',None)
        if sel is None:
            return
        cd=self.mcaCompareState().get('cmp')
        names=[n for n in (cd.drawn() if cd is not None else []) if getattr(cd.row(n),'fit',None) is not None]
        now=sel.currentData()
        sel.blockSignals(True)
        sel.clear()
        sel.addItem(cview.SELECTOR_FIT_LINES,None)
        for n in names:
            sel.addItem(n,n)
        sel.setCurrentIndex(1+names.index(now) if now in names else 0)
        sel.blockSignals(False)
```

   Call it in `mcaCompare` right after `self.mcaCompareData=cd`, and in `forgetMcaCompare` after clearing (guarded by
   `getattr(self,'mcaMetaPresetCombo',None)`; `forgetMcaCompare` may run before the page exists).
   Do **not** call it from `mcaCheckRefresh`: the stale case keeps the preset chosen and says why (Step 3.3).
3. In `mcaMetaState`, after `meta=None`/`xlabel=...` and before `return`, read the selector:

```python
        sel=getattr(self,'mcaMetaPresetCombo',None)
        chosen=sel.currentData() if sel is not None else None
        if chosen is not None and on:
            cst=self.mcaCompareState()
            cd=cst.get('cmp')
            if cd is None or chosen not in cd.names:
                why=cst.get('why') or 'the comparison kept is not of the spectra on show'
                why='the comparison kept is not of the spectra on show: '+why if not why.startswith('the comparison') \
                    else why
                return dict(meta=None,xkey=xkey,xlabel=xlabel,method='',why=why)
            d=mcacompare.elements_data_of(cd,chosen,cd.x.get('q'),cd.x.get('energy'))
            if d is None:
                return dict(meta=None,xkey=xkey,xlabel=xlabel,method='',
                            why='preset "%s" has no per-element fit in the comparison' % chosen)
            try:
                rows=np.asarray(getattr(self,'mcaIntData',None),float)
            except (TypeError,ValueError):
                rows=None
            meta=mcameta.element_checks(d,rows)
            xkey,xlabel=metaview.x_axis(meta,xkey)
            return dict(meta=meta,xkey=xkey,xlabel=xlabel,
                        method='preset "%s" (lss_core.fitcore.presets.compare)' % chosen,why='')
```

   Put this block right after `xkey=...` and `on=...` are set, before the existing `d=self.mcaElementsPaired()` lines,
   and keep the existing code for `chosen is None` unchanged. (The tests read `e['state']['why']`; `mcaCheckElementsTip`
   shows it in the canvas's tooltip, as today.)

4. `docs/MANUAL_NOTES.md`, add under the Compare presets entry:

```markdown
  - **Element checks' preset selector** (`mcaMetaPresetComboBox`, #636 §4): whose per-element fits the two Element
    checks pages read: Fit lines' own, or a preset compared on the spectra on show (its fit by compare, converted as
    Fit lines converts its own). A preset is offered once it was compared there; after other spectra the pages say
    so. Display only: Fit lines' results and what is saved do not change.
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gui_mca_compare.py tests/test_gui_mca_meta.py -n 4 -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add mainwindow.py tests/test_gui_mca_compare.py docs/MANUAL_NOTES.md
git commit -m "Compare presets, task 5: Element checks reads any preset compared (#636)

A selector on the Element checks sub-tab: Fit lines' own per-element fits, or a compared preset's, converted as Fit
lines converts its own; display only.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: the experiment layout's Fluorescence page

**Files:**
- Modify: `expgui/fluo.py` (`FluoResult`, `fluo_job`, `ReducePage._xfntr_view`, `draw_meta`, new methods),
  `tests/test_expgui_fluo.py:347`, `docs/MANUAL_NOTES.md` (line near 1361)
- Create: `tests/test_expgui_fluo_compare.py`

**Interfaces:**
- Consumes: Tasks 1–3; `expgui.base.Worker(fn)` (signal `done(object)`, kept in `base._LIVE`), `figure_card(caption,
  height)`, `message_on(ax, text)`; `lss_core.procjob.start(fn, args, kwargs=None, label='', soft_stop_s=None,
  progress=None)`; `FluoResult.plan`, `.element_spectra`, `.pars`, `.flu.rows`; `fitlines.pars_beams(pars)`;
  `lss_core.preferences.load()`.
- Produces on `ReducePage`: `compareTab`, `comparePages` (`fluoComparePageComboBox`), `compareList`
  (`fluoComparePresetsListWidget`), `compareRef` (`fluoCompareReferenceComboBox`), `compareButton`
  (`fluoComparePushButton`), `figX`/`canX` (card `fluoCompareCard`), `metaPreset` (`fluoMetaPresetComboBox`);
  `compare` (CompareData or None), `compareFor` (the FluoResult it is of), `compareRun`, `comparePicks`;
  `compare_choices()`, `fill_compare()`, `compare_picked()`, `compare_target_why(r)`, `compare_state()`,
  `compare_clicked()`, `compare_landed(out)`, `compare_st()`, `draw_compare()`, `compare_hover(ev)`,
  `fill_meta_presets()`. `FluoResult.element_dt` (dict or None).

- [ ] **Step 1: Write the failing tests `tests/test_expgui_fluo_compare.py`**

```python
"""#636 §4 in the experiment layout: Fluorescence › Reduce & fit's "Compare presets" tab, which replaced its
Alternative fits tab, and the Element checks' preset selector, with the test double of compare
(tests/fake_compare.py). Synthetic data only, written under tmp_path."""
import threading

import numpy as np
import pytest

import fake_compare as FC
from lss_core import mcacompare as MC
from test_expgui_fluo import _reduce_page, _settle, _window
from views import mcacompare as CV


def _page(qapp, tmp_path):
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
    assert m.result.elements is not None
    page.tabs.setCurrentIndex(page.tabs.indexOf(page.compareTab))
    qapp.processEvents()
    return w, m, page


def _texts(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def test_the_tab_waits_without_compare(qapp, recorder, tmp_path, monkeypatch):
    FC.remove(monkeypatch)
    w, m, page = _page(qapp, tmp_path)
    try:
        names = [page.tabs.tabText(k) for k in range(page.tabs.count())]
        assert CV.NAME in names and 'Alternative fits' not in names
        b = page.compareButton
        assert not b.isEnabled() and MC.WAITS in b.toolTip()
        for k in range(len(CV.COMPARE)):
            page.comparePages.setCurrentIndex(k)
            qapp.processEvents()
            assert CV.WAITS_TEXT in _texts(page.figX)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_compare_on_the_layout_runs_and_draws_every_page(qapp, recorder, tmp_path, monkeypatch):
    calls = []
    FC.install(monkeypatch, calls=calls)
    w, m, page = _page(qapp, tmp_path)
    try:
        r = m.result
        assert page.compareButton.isEnabled() and page.compareButton.toolTip() == CV.BUTTON_TIP
        picks = list(page.comparePicks)
        page.compareButton.click()
        _settle(qapp, m)
        cd = page.compare
        assert cd is not None and page.compareFor is r and list(cd.names) == picks
        c = calls[0]
        assert all(np.array_equal(a, b) for a, b in zip(c['spectra'], r.plan.data))
        assert c['line_options'] is r.plan.options and c['reference'] == page.compareRef.currentText()
        for k in range(len(CV.COMPARE)):
            page.comparePages.setCurrentIndex(k)
            qapp.processEvents()
            assert CV.WAITS_TEXT not in _texts(page.figX) and CV.NONE_YET not in _texts(page.figX)
        assert 'presets fitted' in page.status.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_stop_on_the_layout_keeps_the_presets_finished(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5.QtCore import QTimer
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    w, m, page = _page(qapp, tmp_path)
    seen = []

    def poll():
        if gate['reached'].is_set() and not seen:
            seen.append(page.compareButton.text())
            page.compareButton.click()
            gate['go'].set()
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(poll)
    timer.start()
    try:
        page.compareButton.click()
        _settle(qapp, m)
        for _ in range(200):
            if page.compareRun is None:
                break
            _settle(qapp, m, t=0.1)
    finally:
        timer.stop()
        gate['go'].set()
    try:
        assert seen == ['Stop comparing']
        assert page.compare is not None and page.compare.stopped and len(page.compare.drawn()) == 1
        assert page.compareButton.text() == 'Compare'
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_new_result_says_compare_again(qapp, recorder, tmp_path, monkeypatch):
    FC.install(monkeypatch)
    w, m, page = _page(qapp, tmp_path)
    try:
        page.compareButton.click()
        _settle(qapp, m)
        assert page.compare is not None
        page.rangeEdit.setText('4650:5350')
        page.rangeEdit.editingFinished.emit()
        _settle(qapp, m)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.compareTab))
        qapp.processEvents()
        assert CV.AGAIN in _texts(page.figX)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_element_checks_preset_selector_on_the_layout(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import mcameta
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    w, m, page = _page(qapp, tmp_path)
    try:
        s = page.metaPreset
        assert s.objectName() == 'fluoMetaPresetComboBox' and s.count() == 1 and s.toolTip() == CV.SELECTOR_TIP
        page.compareButton.click()
        _settle(qapp, m)
        cd = page.compare
        assert [s.itemText(k) for k in range(s.count())] == [CV.SELECTOR_FIT_LINES] + list(cd.names)
        s.setCurrentIndex(1)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.metaTab))
        qapp.processEvents()
        d = MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy'])
        want = mcameta.element_checks(d, np.asarray(m.result.flu.rows, float))
        assert page.meta_state()['meta']['fwhm_ev'].keys() == want['fwhm_ev'].keys()
        assert page.figM.axes
    finally:
        w.close()
    assert recorder.exceptions == []
```

In `tests/test_expgui_fluo.py` replace line 347

```python
        assert page.altLabel.text() and page.altLabel.isVisibleTo(page.tabs.widget(page.tabs.indexOf(page.altTab)))
```

with

```python
        assert page.tabs.indexOf(page.compareTab) >= 0 and page.compareButton.objectName() == 'fluoComparePushButton'
```

- [ ] **Step 2: Run them to see them fail**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo_compare.py -n 4 -q`
Expected: fail, `AttributeError: 'ReducePage' object has no attribute 'compareTab'`.

- [ ] **Step 3: Implement in `expgui/fluo.py`**

1. Imports: add `import time` beside `import os`; `from PyQt5.QtCore import Qt, QTimer, pyqtSlot`; add
   `QAbstractItemView` to the `PyQt5.QtWidgets` import.
2. `FluoResult`: add `element_dt: dict = None  # {element: [dead-time factor per point]} the per-element fits had`
   after `element_spectra`; in `fluo_job`, where `out.elements, out.element_spectra = d, inputs[0]` is set (line
   228), add `out.element_dt = inputs[1]`.
3. In `ReducePage.__init__`, before `h.addWidget(scroll)`: `self.compare = self.compareFor = self.compareRun = None`
   and `self.comparePicks = []`.
4. In `_xfntr_view`, the Element checks tab: add the selector above the figure, after `mv.addWidget(self.metaCombo)`:

```python
        from views import mcacompare as cview
        self.metaPreset = QComboBox()
        self.metaPreset.setObjectName('fluoMetaPresetComboBox')
        self.metaPreset.addItem(cview.SELECTOR_FIT_LINES, None)
        self.metaPreset.setToolTip(cview.SELECTOR_TIP)
        mv.addWidget(self.metaPreset)
```

   and replace the Alternative fits block (lines 745–753) with:

```python
        self.compareTab = QWidget()
        xv = QVBoxLayout(self.compareTab)
        xv.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.comparePages = QComboBox()
        self.comparePages.setObjectName('fluoComparePageComboBox')
        for k, p in enumerate(cview.COMPARE):
            self.comparePages.addItem(p.name)
            self.comparePages.setItemData(k, p.tip, Qt.ToolTipRole)
        self.comparePages.setToolTip(cview.PICK_TIP)
        self.compareList = QListWidget()
        self.compareList.setObjectName('fluoComparePresetsListWidget')
        self.compareList.setSelectionMode(QAbstractItemView.MultiSelection)
        self.compareList.setFixedHeight(4 * self.compareList.fontMetrics().height() + 10)
        self.compareList.setToolTip(cview.LIST_TIP)
        self.compareRef = QComboBox()
        self.compareRef.setObjectName('fluoCompareReferenceComboBox')
        self.compareRef.setToolTip(cview.REF_TIP)
        self.compareButton = QPushButton('Compare')
        self.compareButton.setObjectName('fluoComparePushButton')
        for wdg in (self.comparePages, self.compareList, self.compareRef, self.compareButton):
            row.addWidget(wdg)
        row.addStretch(1)
        xv.addLayout(row)
        c4, self.figX, self.canX = figure_card(cview.NAME, height=420)
        c4.setObjectName('fluoCompareCard')
        c4.setToolTip(cview.TIP)
        xv.addWidget(c4, 1)
        self.tabs.addTab(self.compareTab, cview.NAME)
```

   Then: `self.tab_draws = (self.draw_curve, self.draw_check, self.draw_elements, self.draw_meta,
   self.draw_compare)`, the comment above it "(what draws each tab, in the tabs' order)", and connect:

```python
        self.comparePages.currentIndexChanged.connect(lambda _k: self.redraw_tab(4))
        self.compareList.itemSelectionChanged.connect(self.compare_picked)
        self.compareRef.currentIndexChanged.connect(lambda _k: self.compare_state())
        self.compareButton.clicked.connect(self.compare_clicked)
        self.metaPreset.currentIndexChanged.connect(lambda _k: self.redraw_tab(3))
        self.canX.mpl_connect('motion_notify_event', self.compare_hover)
        self.fill_compare()
```

   Update the spin box's tooltip (`self.pick`) to "The spectrum the Fit check's (b), the Elements page and Compare
   presets' D1 and D7 show, counted from 0 in the order of the series".
5. Add the methods (after `draw_meta`):

```python
    def redraw_tab(self, k):
        """Tab ``k`` to be drawn again: now if on show, else when it is shown."""
        self.stale.add(k)
        self.draw_tab()

    # ---- Compare presets (#636 §4)
    def compare_choices(self):
        from lss_core import mcacompare, mcapresets, preferences
        p = self.model.settings.get('preset') or mcapresets.built_in(mcapresets.start_id())
        return mcacompare.choices(p, preferences.load().get('mca_presets') or {})

    def fill_compare(self):
        """The presets list (the picks kept where their names still exist, else the defaults) and the reference."""
        from lss_core import mcacompare
        choices, used = self.compare_choices()
        names = [c.name for c in choices]
        picks = [n for n in self.comparePicks if n in names] or mcacompare.default_picks(choices, used)
        self.compareList.blockSignals(True)
        self.compareList.clear()
        for c in choices:
            it = QListWidgetItem(c.name)
            it.setToolTip(c.tip)
            self.compareList.addItem(it)
            it.setSelected(c.name in picks)
        self.compareList.blockSignals(False)
        self.comparePicks = [n for n in names if n in picks]
        self.compareUsed = used
        self.fill_reference()
        self.compare_state()

    def fill_reference(self):
        now = self.compareRef.currentText()
        self.compareRef.blockSignals(True)
        self.compareRef.clear()
        self.compareRef.addItems(self.comparePicks)
        want = now if now in self.comparePicks else getattr(self, 'compareUsed', None)
        self.compareRef.setCurrentIndex(self.comparePicks.index(want) if want in self.comparePicks else 0)
        self.compareRef.blockSignals(False)

    def compare_picked(self):
        lst = self.compareList
        self.comparePicks = [lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
        self.fill_reference()
        self.compare_state()

    @staticmethod
    def compare_target_why(r):
        """'' when result ``r`` can be compared (Fit lines with the per-element fits made), else why not."""
        if r is None or r.mode != 'xfntr' or r.plan is None or r.outcome is None or r.outcome.empty:
            return 'Fit lines first (a range typed)'
        if r.elements is None or not r.element_spectra:
            return 'the per-element fits first ("Per element" ticked, a file of several elements)'
        return ''

    def compare_state(self):
        """"Compare" as the window's (MainWindow.mcaCompareButtonState): off and saying WAITS before the sync; "Stop
        comparing" while it runs; on with a result to compare and 1 to MAX_PRESETS presets ticked."""
        from lss_core import mcacompare
        from views import mcacompare as cview
        b = self.compareButton
        running = self.compareRun is not None
        self.compareList.setEnabled(not running)
        self.compareRef.setEnabled(not running)
        if running:
            b.setText('Stop comparing')
            b.setEnabled(True)
            b.setToolTip(cview.BUTTON_STOP)
            return
        b.setText('Compare')
        if not mcacompare.available():
            b.setEnabled(False)
            b.setToolTip('Off: this tab ' + mcacompare.WAITS + '.')
            return
        why = self.compare_target_why(self.model.result)
        if why:
            b.setEnabled(False)
            b.setToolTip(cview.BUTTON_NEEDS + ' Now: %s.' % why)
            return
        if not 1 <= len(self.comparePicks) <= mcacompare.MAX_PRESETS:
            b.setEnabled(False)
            b.setToolTip(cview.BUTTON_PICKS % mcacompare.MAX_PRESETS)
            return
        b.setEnabled(True)
        b.setToolTip(cview.BUTTON_TIP)

    def compare_clicked(self):
        """"Compare": fitbench's compare of the presets ticked on the result on show, in a worker (procjob.start with
        the soft stop, waited for in an expgui Worker thread); pressed again, Stop keeps the presets finished."""
        from lss_core import fitlines, mcacompare, procjob
        from lss_core import progress as progressmod
        if self.compareRun is not None:
            self.compareRun['task'].cancel()
            return
        r = self.model.result
        why = self.compare_target_why(r)
        if why or not mcacompare.available():
            self.status.setText('Compare: ' + (why or mcacompare.WAITS))
            return
        choices, _used = self.compare_choices()
        by = {c.name: c.preset for c in choices}
        picks = [n for n in self.comparePicks if n in by]
        inp = mcacompare.inputs([by[n] for n in picks], r.plan, r.element_spectra, r.element_dt,
                                fitlines.pars_beams(r.pars), self.compareRef.currentText())
        progress = progressmod.Progress('Compare presets', track=False)
        task = procjob.start(mcacompare.compare_job, (inp,), label='Compare presets',
                             soft_stop_s=procjob.SOFT_STOP_S, progress=progress)
        w = base.Worker(task.get)
        w.inp, w.of, w.t0 = inp, r, time.monotonic()
        w.done.connect(self.compare_landed)
        self.compareRun = dict(worker=w, task=task)
        w.start()
        self.compare_state()

    @pyqtSlot(object)
    def compare_landed(self, out):
        """A comparison landed: kept with the result it is of, or said why not."""
        from lss_core import mcacompare
        from lss_core import progress as progressmod
        w = self.sender()
        run, self.compareRun = self.compareRun, None
        task = run['task'] if run else None
        if isinstance(out, progressmod.Cancelled):
            self.status.setText('Compare: stopped before any preset was kept')
        elif isinstance(out, Exception):
            self.status.setText("Compare: fitbench's compare failed (%s)" % out)
        elif w is None or w.of is not self.model.result:
            self.status.setText('Compare: the result on show changed meanwhile; the comparison is dropped')
        else:
            rows = np.asarray(w.of.flu.rows, float)
            stopped = bool(getattr(task, 'stopped', False) or getattr(getattr(task, 'progress', None), 'cancelled',
                                                                      False))
            try:
                cd = mcacompare.build(out, w.inp, rows[:, 0], dict(frame=rows[:, 0], q=rows[:, 1], energy=rows[:, 2]),
                                      seconds=time.monotonic() - w.t0, stopped=stopped,
                                      line_p=getattr(mcacompare.compare_function(), 'LINE_P', None))
            except (ValueError, TypeError, AttributeError, KeyError) as e:
                self.status.setText("Compare: fitbench's result is not of these spectra (%s)" % e)
            else:
                self.compare, self.compareFor = cd, w.of
                self.status.setText(mcacompare.done_text(cd))
                self.fill_meta_presets()
        self.compare_state()
        self.stale.update({3, 4})
        self.draw_tab()

    def compare_st(self):
        """The pages' state (views.mcacompare's module docs) of the comparison kept, if it is of the result on show."""
        from lss_core import mcacompare
        from views import mcameta as metaview
        r = self.model.result
        kept = self.compare is not None
        cd = self.compare if (kept and self.compareFor is r) else None
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        xlabel = metaview.XLABELS[xkey]
        if cd is not None:
            xkey, xlabel = metaview.x_axis(dict(x=cd.x), xkey)
        n = cd.P if cd is not None else 0
        return dict(cmp=cd, waits=not mcacompare.available(),
                    why='another result is on show' if kept and cd is None else '', why_tip='',
                    picked=min(self.pick.value(), max(n - 1, 0)), spectra=list(range(n)), xkey=xkey, xlabel=xlabel)

    def draw_compare(self):
        from views import mcacompare as cview
        self.figX.clf()
        layout = cview.COMPARE[max(self.comparePages.currentIndex(), 0)]
        self.compareAxes = layout.build(self.figX)
        self.compareState = self.compare_st()
        layout.draw(self.compareAxes, self.compareState)
        self.canX.setToolTip('' if not self.compareState['why'] else
                             'The comparison kept is of another result: press "Compare" again for this one.')
        self.canX.draw_idle()

    def compare_hover(self, ev):
        from PyQt5.QtGui import QCursor
        from PyQt5.QtWidgets import QToolTip
        from views import mcacompare as cview
        layout = cview.COMPARE[max(self.comparePages.currentIndex(), 0)]
        if layout not in cview.HOVER or not hasattr(self, 'compareAxes'):
            return
        text = cview.point_words(self.compareAxes, self.compareState, ev)
        if text:
            QToolTip.showText(QCursor.pos(), text, self.canX)

    def fill_meta_presets(self):
        """Element checks' preset selector: "Fit lines' fits", then each preset compared with a per-element fit."""
        from views import mcacompare as cview
        cd = self.compare if self.compareFor is self.model.result else None
        names = [n for n in (cd.drawn() if cd is not None else []) if getattr(cd.row(n), 'fit', None) is not None]
        now = self.metaPreset.currentData()
        self.metaPreset.blockSignals(True)
        self.metaPreset.clear()
        self.metaPreset.addItem(cview.SELECTOR_FIT_LINES, None)
        for n in names:
            self.metaPreset.addItem(n, n)
        self.metaPreset.setCurrentIndex(1 + names.index(now) if now in names else 0)
        self.metaPreset.blockSignals(False)
```

6. Element checks reads the selector: split `draw_meta` into `meta_state()` and the drawing:

```python
    def meta_state(self):
        """Element checks' state: of Fit lines' per-element fits (made in the job), or of the preset chosen in the
        selector (lss_core.mcacompare.elements_data_of) while its comparison is of the result on show."""
        from lss_core import mcacompare, mcameta
        from views import mcameta as metaview
        r = self.model.result
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        xlabel = metaview.XLABELS[xkey]
        chosen = self.metaPreset.currentData()
        if chosen is not None:
            cd = self.compare if self.compareFor is r else None
            d = mcacompare.elements_data_of(cd, chosen, cd.x['q'], cd.x['energy']) if (
                cd is not None and chosen in cd.names) else None
            if d is None:
                return dict(meta=None, xkey=xkey, xlabel=xlabel, method='',
                            why='the comparison kept is not of the result on show')
            meta = mcameta.element_checks(d, np.asarray(r.flu.rows, float))
            xkey, xlabel = metaview.x_axis(meta, xkey)
            return dict(meta=meta, xkey=xkey, xlabel=xlabel, why='',
                        method='preset "%s" (lss_core.fitcore.presets.compare)' % chosen)
        d = r.elements if r is not None else None
        meta = r.meta if d is not None else None          # lss_core.mcameta.element_checks, made in the job
        if meta is not None:
            xkey, xlabel = metaview.x_axis(meta, xkey)
        return dict(meta=meta, xkey=xkey, xlabel=xlabel, method=d.method if d is not None else '', why='')

    def draw_meta(self, *_a):
        from views import mcameta as metaview
        self.figM.clf()
        layout = metaview.ELEMENT_CHECKS[max(self.metaCombo.currentIndex(), 0)]
        st = self.meta_state()
        text = metaview.message(st)
        if text:
            message_on(self.figM.add_subplot(111), text)
        else:
            layout.draw(layout.build(self.figM), st)
        self.canM.draw_idle()
```

7. In `show_result`, after the notices are listed and before the exafs/xfntr branch, call `self.compare_state()` and
   `self.fill_meta_presets()` (a new result: the button and the selector follow).
8. In the module docstring, the Reduce & fit line: mention "its Compare presets tab (#636 §4)".
9. `docs/MANUAL_NOTES.md` near line 1361: replace "Tabs: I(Qz) (the reader's fit and XeRay's), Fit check, Elements,
   Element checks; Alternative fits waits for" / "fitbench's function." with "Tabs: I(Qz) (the reader's fit and
   XeRay's), Fit check, Elements, Element checks (with the preset selector) and Compare presets (#636 §4, the MCA
   tab's: the same list, reference, Compare/Stop and nine pages; it waits for fitbench's `compare` until gidder's
   sync; no "To workbook" here: Save saves the fit)."

- [ ] **Step 4: Run the tests to see them pass**

Run: `LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo_compare.py tests/test_expgui_fluo.py tests/test_expgui_window.py -n 4 -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add expgui/fluo.py tests/test_expgui_fluo_compare.py tests/test_expgui_fluo.py docs/MANUAL_NOTES.md
git commit -m "Compare presets, task 6: the experiment layout's Fluorescence page (#636)

Reduce & fit's Alternative fits tab becomes Compare presets (the same list, reference, Compare with Stop and nine
pages), and Element checks gets the preset selector.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7 (after the sync): the real compare, and real data

Do this only once gidder's sync has brought `compare` into `lss_core/fitcore/presets.py` (`git log -1 --
lss_core/fitcore/presets.py` names the sync; `"$(git config lss.python)" -c "from lss_core import mcacompare;
print(mcacompare.available())"` prints True).

**Files:**
- Create: `tests/test_mcacompare_real.py`, `tests/test_private_mca_compare.py`, a new note
  `docs/notes/<date>-mca-compare-view-synced.md`
- Modify: `lss_core/mcacompare.py` and `views/mcacompare.py` only where the real interface differs from the copy above
  (each difference named in the note); `docs/MANUAL_NOTES.md` (drop "waits" from the Compare presets entry);
  `docs/COMPARISONS.md` (the row's evidence column)

**Interfaces:**
- Consumes: the real `presets.compare`; Task 1's `inputs`, `compare_job`, `build`, `elements_data_of`;
  `lss_core.mcaelements_fit.fit_elements(spectra, total, options)`; `fitlines.elements_options`; the private test's
  helpers by import from `tests/test_private_mca_elements.py` (`SCANS`, `NO_LIST`, `_first_in_window`).

- [ ] **Step 1: Write `tests/test_mcacompare_real.py`** (runs in CI once synced; skipped before)

```python
"""#636 §4 after gidder's sync: the real fitcore.presets.compare through lss_core.mcacompare, on synthetic spectra
(tests/fake_compare.synthetic_plan: two elements, a line over a flat background). The key promise: a preset compared
gives the per-element numbers Fit lines' own per-element fit gives with that preset. Skipped before the sync."""
import numpy as np
import pytest

import fake_compare as FC
from lss_core import fitlines, mcaelements_fit, mcaelements_store, mcapresets
from lss_core import mcacompare as MC
from lss_core import progress as pg

pytestmark = pytest.mark.skipif(not MC.available(), reason="before gidder's sync: no presets.compare")
P = 3


def _compared(ids):
    plan, spectra = FC.synthetic_plan(P)
    named = [MC.named(mcapresets.built_in(i), i) for i in ids]
    inp = MC.inputs(named, plan, spectra, {e: [1.0] * P for e in spectra})
    frame = np.arange(1.0, P + 1)
    x = dict(frame=frame, q=np.zeros(P), energy=np.full(P, 10.0))
    return plan, spectra, MC.build(MC.compare_job(pg.Progress('t'), inp), inp, frame, x)


def test_a_preset_compared_gives_fit_lines_per_element_numbers():
    plan, spectra, cd = _compared(('tail', 'gauss'))
    assert cd.drawn() == ['tail', 'gauss'] and not cd.stopped
    plan.elements_extra = {'preset': cd.presets[0]}             # Fit lines with that preset in force
    dt = {e: [1.0] * P for e in spectra}
    fit = mcaelements_fit.fit_elements(spectra, plan.data, fitlines.elements_options(plan, dt))
    want = mcaelements_store.build(fit, list(cd.frame), cd.x['q'], cd.x['energy'])
    got = MC.elements_data_of(cd, 'tail', cd.x['q'], cd.x['energy'])
    assert got is not None and got.elements == want.elements
    for e in want.elements:
        np.testing.assert_allclose(got.each[e]['I'], want.each[e]['I'], rtol=1e-9, equal_nan=True)
        np.testing.assert_allclose(got.each[e]['dI'], want.each[e]['dI'], rtol=1e-9, equal_nan=True)


def test_the_real_comparison_has_every_field_the_pages_read():
    _plan, _sp, cd = _compared(MC.DEFAULT_IDS)
    for n in cd.drawn():
        for key in ('chi2', 'dof', 'n_params', 'chi2_dof', 'n', 'r1', 'runs_z', 'area', 'centre', 'fwhm'):
            assert np.isfinite(MC.stat(cd, n, key)).all(), (n, key)
        c = MC.curves(cd, n, 0)
        assert {'x', 'data', 'sigma', 'model', 'background', 'held', 'core', 'tail', 'step', 'pearson'} <= set(c)
        assert np.allclose(c['background'] + c['core'] + c['tail'] + c['step'] + c['held'], c['model'])
    assert MC.summary_rows(cd) and MC.health_rows(cd)
```

If the first test fails, find which side differs before changing anything: either `mcacompare.inputs` gives compare
other inputs than `fitlines.elements_options` gives Fit lines (fix `inputs`), or compare's fit differs from Fit lines'
(report it to gidder on #636; do not loosen the tolerance, rule 1).

Also in `tests/test_mcacompare.py`, `tests/test_views_mcacompare.py` and `tests/test_gui_mca_compare.py` nothing
changes: the double stays the unit-test input (install overrides the real one per test), and the `no_compare` tests
still prove the wait.

- [ ] **Step 2: Write `tests/test_private_mca_compare.py`** (rule 16, the owner's PC)

```python
"""#636 §4 on the owner's real seven-element scans (private data, not in the repository; AGENTS.md rule 16): the
window's Compare presets with the real fitcore.presets.compare, the default picks, on the first listed scan
(tests/test_private_mca_elements.py's list). Skipped where the data are absent (CI)."""
import numpy as np
import pytest

from test_private_mca_elements import NO_LIST, SCANS, _first_in_window
from lss_core import mcacompare as MC
from views import mcacompare as CV


@pytest.mark.gui
@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.skipif(not MC.available(), reason="before gidder's sync")
def test_compare_presets_on_the_first_listed_scan(window, qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QComboBox, QPushButton
    w, fit_lines = _first_in_window(window, qapp, tmp_path)
    fit_lines(True)
    d = w.mcaElementsData
    assert d is not None and len(d.elements) == 7
    tabs = w.mcaSubTabs
    names = [tabs.tabText(i) for i in range(tabs.count())]
    tabs.setCurrentIndex(names.index(CV.NAME))
    qapp.processEvents()
    w.findChild(QPushButton, 'mcaComparePushButton').click()
    qapp.processEvents()
    cd = w.mcaCompareData
    assert cd is not None and not cd.stopped and cd.drawn() == list(cd.names), cd.failed_names()
    used = w.mcaCompareUsed
    # the preset in use, compared, gives Fit lines' own combined areas where the line stands
    strong = np.isfinite(d.total_I) & np.isfinite(d.total_dI) & (d.total_I > 20 * d.total_dI)
    ed = MC.elements_data_of(cd, used, cd.x['q'], cd.x['energy'])
    assert ed is not None
    np.testing.assert_allclose(ed.combined_I[strong], d.combined_I[strong], rtol=1e-9)
    picker = w.findChild(QComboBox, 'mcaMetaPagePicker1')
    for k in range(len(CV.COMPARE)):
        picker.setCurrentIndex(k)
        qapp.processEvents()
        e = w.mcaCheckShown()
        texts = [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]
        assert CV.WAITS_TEXT not in texts and CV.AGAIN not in texts
    assert recorder.exceptions == []
```

- [ ] **Step 3: Run**

Run: `"$(git config lss.python)" -m pytest tests/test_mcacompare_real.py -n 4 -q` (expected pass), then on the
owner's PC (or the PC runner, `python tools/real_data.py --ref <branch>` in LSS_Reader2-private):
`LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest -m private tests/test_private_mca_compare.py -n 0 -q`.
Say `private: N passed on <sha>` in the pull request (rule 16), with one sentence on what it checks.

- [ ] **Step 4: The trail**

The new note `docs/notes/<date>-mca-compare-view-synced.md` (rule 5: a new file, never appended to the 2026-12-14
note): which fields of the real interface differed from the copy in this plan (ScatterShape's field names for D7, the
Row names, `LINE_P`, `results`' type) and what was changed; the real-data result. `docs/MANUAL_NOTES.md`: in the
Compare presets entry, replace "Until gidder's sync brings `compare`, the button is off and every page says it waits."
with "Since gidder's sync (<date>) compare is the real one." `docs/COMPARISONS.md`: the row's Evidence becomes
"T (tests); C (private, on the owner's PC)" and its Data names the private test.

- [ ] **Step 5: Commit**

```bash
git add tests/test_mcacompare_real.py tests/test_private_mca_compare.py docs/notes/<date>-mca-compare-view-synced.md docs/MANUAL_NOTES.md docs/COMPARISONS.md
git commit -m "Compare presets, task 7: the real compare and the owner's real scans (#636)

After gidder's sync: an integration test that a preset compared gives Fit lines' per-element numbers, and a private
test of the nine pages on a real seven-element scan (rule 16).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Self-review (done while writing; kept for the reviewer)

- **Spec coverage (§4):** the list (Task 4), its default (Decisions 3; `default_picks`), the reference (Task 4), Compare
  with Stop keeping presets (Tasks 1, 4, 6), the call's inputs (Task 1 `inputs`, Task 4 `mcaCompareInputs`), D1–D9
  (Tasks 2, 3), one colour per preset, legends, axes naming the reference (Tasks 2, 3; tests check colours and
  ylabels), D9 exportable (Task 4, as a saved result: Decision 6), Element checks' preset selector (Task 5, layout in
  Task 6), the experiment layout (Task 6). **§5 step 5's trail:** COMPARISONS row and MANUAL_NOTES (Tasks 4–6); no
  OUTPUT_DECISIONS row (Decision 8). **§7 caveats:** in `TIP` and the page tips (tested in Task 3).
- **Not deliverable from the API, said honestly:** the elastic/Compton split (D1, one curve), the rate law's curve (D6),
  the sizing window and the other lines beside it (D7), per-point partial results of a preset stopped mid-fit (a
  stopped preset is a failed row).
- **Types:** `CompareData`'s methods and the module functions are used by the same names in Tasks 2–7; the window's
  methods in Task 5 (`mcaCompareFillSelector`, `mcaMetaPresetCombo`) and the layout's in Task 6 (`compare_st`,
  `meta_state`, `fill_meta_presets`) are defined where they are first used.
