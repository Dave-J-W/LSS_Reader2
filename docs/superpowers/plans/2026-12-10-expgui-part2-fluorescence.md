# Experiment layout, part 2: Fluorescence (XFNTR and EXAFS) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the experiment layout's Fluorescence experiment, functional (#399; the owner, 2026-12-10: all five
experiments functional, in the order Alignment, Fluorescence, GID, GIXOS, GISAXS):
- Fit lines' orchestration (`MainWindow.mcaFitLines`, the elements after the sum, the Fit check's numbers) moved out
  of `mainwindow.py` into a new Qt-free module, `lss_core/fitlines.py`, which the main window and the new pages both
  call; a before/after test proves the main window's numbers, texts and states unchanged;
- `expgui/fluo.py`: Raw data, Reduce & fit (XFNTR with Fit lines, its Fit check, Elements and Element checks pages,
  I(Qz), Save, Export; EXAFS's first screen with mu(E), I0, IF, Save and an Athena/Larch export), Dynamics (a line
  against time and the burn test's verdict) and Compare;
- the core pieces the pages need: `Experiment.exafs` (saved and remade as a workbook kind 'exafs'),
  `Experiment.burn_fluorescence` (`burn.from_line`), the routed series kind 'burn-fluo', `compare.normalise_at`;
- a private real-data test the controller runs, the docs a user-visible change needs.

**Architecture:** every number on a page is an `lss_core` call made in the model's worker thread (expgui/base.py's
`Worker`); Fit lines itself runs in a process of its own (`lss_core.procjob`, the window's path), so Stop ends it at
once. The window and the pages share one decision path (`fitlines.plan` → `fitlines.run`/the window's
`runInBackground` → `fitlines.outcome`), so one series gives the same rows, command and notices in both. Results are
saved once per series and settings into the workbook in the output folder, each with a recipe
`lss_core.live.remake` runs again.

**Tech Stack:** Python 3, PyQt5, matplotlib (FigureCanvasQTAgg), pyqtgraph (`views/spectra.SpectraPanel`), numpy,
scipy; pytest with xdist; `lss_core.procjob`, `lss_core.progress`.

**Spec:** `docs/superpowers/specs/2026-12-10-expgui-five-experiments-design.md` (section 2, Fluorescence; with its
Architecture, Saving, Tests and Coordination sections). Part 1's plan,
`docs/superpowers/plans/2026-12-10-expgui-part1-base-alignment.md`, and its final review,
`.superpowers/sdd/2026-12-10-expgui-part1-base-alignment/final-review.md`, show the patterns this part follows and the
mistakes not to repeat.

## Global Constraints

- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is public), `Y:\`, a
  network drive, or a folder named `private`.
- Never write a local file path (a drive letter and a home folder) or a user/account name into any committed file,
  docstring, comment, test, MANUAL_NOTES entry or commit message — the repository is public. Refer to the interpreter
  as `git config lss.python`.
- No Qt or views in `lss_core`. No edits under `lss_core/fitcore/`. No fit or reduction computed in `expgui/`. Code
  moved out of `mainwindow.py` is moved, not copied. Never weaken a test. The legacy export fixtures never change.
  Tests write only under `tmp_path` (one exception, Task 1's golden files, written once by hand with
  `LSS_UPDATE_FITLINES_GOLDEN=1` before the move, as `LSS_UPDATE_CRASHES=1` writes the crash baselines).
- The owner's rule: where one choice is obviously better but more work, choose it.
- No verdict, threshold or default the owner has not given (the spec's Out of scope). The burn test's verdict is the
  existing `burn.analyse` with `Experiment.burn`'s defaults (threshold 0.05, confidence 0.95), nothing new.
- Rule 16: a fit default ships only after a test on real data of that type. The private test of Task 10 is the
  controller's merge gate ("private: N passed on <sha>"); implementers never run it.
- `expgui/refl.py`'s behaviour and pinned objectNames are unchanged: `tests/test_expgui_refl.py`,
  `tests/test_expgui_atlas.py`, `tests/test_ngui_experiments.py`, `tests/test_expgui_align.py`,
  `tests/test_expgui_base.py`, `tests/test_expgui_window.py` pass unchanged except for appended tests, with one
  exception: Task 5 changes the `functional_names` sentence of `tests/test_expgui_align.py` (line 376) to name
  Fluorescence, a deliberate "as coded" change of the registry's characterisation (rule 1), said in its commit.
- Every main-window MCA test passes unchanged: `tests/test_gui_mca_fit_check.py`,
  `tests/test_gui_mca_fit_recommended.py`, `tests/test_gui_mca_elements.py`, `tests/test_live_mca_lines.py`,
  `tests/test_mca_run_width_words.py`, `tests/test_gui_mca_results_pane.py`, `tests/test_gui_workbook.py`. Names they
  pin stay where they are (`mainwindow.escape_key`, `MainWindow.MCA_WIDTH_SKIPPED`, `MainWindow.mcaRunWidthWhy`,
  `MainWindow.mcaExperimentType`, `MainWindow.mcaBeamEnergy`), as thin delegates where the body moved.
- The output folder is never beside the data (rule 7): tests pass `out_dir` under `tmp_path` or set
  `LSS_READER_LAYOUT_OUT`.
- Rule 9: labels short, the why in tooltips. Rule 11, in the commit of the task that makes the change: every new
  control has a tooltip and a `docs/MANUAL_NOTES.md` line; every new or changed output number a row in the Defaults
  table of `docs/OUTPUT_DECISIONS.md` (after its last row, before "## Changes of output"), with before and after (I3 of
  part 1's review). Each task's "Trail" step names its lines; Task 10 adds only the note, the COMPARISONS row and
  `docs/gui/experiment_layout.md`.
- Every test that makes a Qt object, a model or a Worker (model-only tests included) takes the `recorder` fixture and
  asserts `recorder.exceptions == []` (a slot that raises aborts PyQt5 without it); GUI tests pass with
  `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.
- Slots connected to a worker's signal are `@pyqtSlot` methods, never lambdas (part 1, CI of 0bd00b81).
- Text a page shows and a file writes is formatted once, in `lss_core` (M4 of part 1's review).
- Whatever `lss_core` computes for a page is computed in the job (the worker thread) and kept in the result; the GUI
  thread only draws it and picks among what is kept (the x column, the spectrum on show).
- Run tests with `"$(git config lss.python)" -m pytest <files> -q -n 4 -p no:cacheprovider`.
- Stage files by name, never `git add -A` or `git add .`. Commit messages end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push. Wrap docs at 120 characters (M11).

## Rulings on questions the spec leaves open

1. **Where the orchestration goes:** `lss_core/fitlines.py`, a new module beside (not under) `lss_core/fitcore/`. It
   holds decisions, texts and bookkeeping; the fits stay `fitcore`'s. The window keeps the names tests pin as
   one-line delegates and keeps what only it has: reading its widgets, its live drawing, PyQt dialogs, PyMca beside
   (`mcaPymcaFit`, a window preference), its caches.
2. **Before/after test:** golden JSON files written by the unmodified window (Task 1, step 1-3) and committed before
   anything moves; after each move the same test compares the window's rows, command, recipe settings, limits,
   notices, list tooltip, per-element rows and Fit check numbers to them (rtol 1e-8, strings exact).
3. **Off the GUI thread:** the model's job runs in base's `Worker` thread and calls `fitlines.run`, which hands the
   fit to `procjob.start` (a process when worker processes are on, else a thread; the same function either way). Base
   gains an opt-in `PROGRESS` flag: the job then gets an `lss_core.progress.Progress`, Stop cancels it (the process is
   ended at once), and a new series or file stops a run whose result would be dropped. No live per-fit drawing on
   the pages (the window keeps its own); no progress bar (the busy text and a Stop button).
4. **Fit lines on show:** Reduce reduces on show as Alignment does. Fit lines runs only when a Range (eV) is typed;
   until then the page shows the sums `Experiment.fluorescence` gives and says "Type the line's range". No range is
   guessed (no default the owner has not given). The Fit options, line options, data weights, the recommender and the
   per-element preference are read from the preferences when a file opens (`fitlines.line_options`,
   `fitlines.poisson`, `fitlines.options_from_saved`), so a page fits as the window does with the same preferences.
5. **The series:** Fluorescence keeps its routed kinds ('xfntr', 'energy', 'burn-fluo') and, like Alignment, lists
   the file's runs of consecutive MCA scans no series took (most XFNTR runs are one `getandsave_mca` per Qz, which
   `lss_core.series` does not route). A series is EXAFS when every scan is an `escan`, else XFNTR.
6. **EXAFS saved and remade (better, more work):** `Experiment.exafs(scans, window=None, fitted=False, ...)`, a
   recipe method of `lss_core.live`, and a workbook kind 'exafs'. The default box is the edge's line ± 0.275 keV
   (`exafs.default_box`, the batch tool's choice, `tests/tools/exafs_batch.py`), an OUTPUT_DECISIONS row; it reads
   the start energy with `exafs.scan_start_kev`, the one parse `_scan_edge` uses too (made public, not copied).
   Export writes the Athena/Larch file of one scan, or of the scans merged (`ExafsResult.merge`).
7. **The fluorescence burn:** `burn.from_line(dyn, ...)` makes a `BurnResult` of kind 'fluorescence' from
   `dynamics.run`'s line (t = t_mca × 60 s, errors 'given', non-finite points left out with a note), analysed by
   `burn.analyse` with `Experiment.burn`'s defaults; time axis only (no dose axis yet). `Experiment.burn_fluorescence`
   wraps both; a recipe method of `lss_core.live` (kind 'burn test').
8. **Routing 'burn-fluo':** `series.burn_kind(detectors, dth_deg)`: 'burn-fluo' for a burn scan with the Vortex and
   no Pilatus, else `display.kind_of('burn', dth)` as now. 'burn-fluo' is a routed kind beside 'burn-ref' and
   'burn-gid', outside `series.KINDS` (which keeps 'burn'), as `tests/test_ngui_experiments.py:40` takes it;
   `expgui/layout.py` routes it already. The window's tree selects such a series on Dynamics.
9. **Per-element fits on the page:** the core's per-element spectra (`Experiment.fluorescence(..., elements=True)`,
   `result.elements`, normalised per element by `Experiment._normalised` as the sum is) go to the window's job
   (`procjob.fit_elements_job`) after the sum, as the window does. The window's own per-element arithmetic (which
   element, which calibration, the shared-axis check, `normalise_spectrum`; `mcaElementsSeries` and
   `mcaElementNormalised`) moves into `fitlines.elements_series`, the window passing what it reads from its widgets
   (the Calib box, the monitor, absorber and gain factors); the golden test pins it, the Calib box ticked and
   unticked. The private test compares the page's per-element rows with the window's on real data.
10. **Alternative fits:** the meta tab is shown in its "waits" state (`views.mcameta.ALT_WAITS`) until fitbench's
    `fit_candidates_series` is synced; no button. A follow-up issue, not a task.
11. **Compare:** one page with a kind box (fluorescence | exafs), an x column (frame, Qz, energy) and y (the reader's
    I or XeRay's), a linear ratio to the first ticked, and "Normalise at Qc" (`compare.normalise_at`, Qz only). Base
    gains two hooks, `item_axes(row)` and `curve(entry)`, so a saved item's columns other than its first two can be
    compared.
12. **One writer of `exp.fluorescence(...)`'s keywords:** `fitlines.fluorescence_keywords`, moved out of the window's
    `fluorescenceScript` (which writes only the keywords not at their default, unchanged) and called by the layout's
    `fluorescence_recipe` with `every=True` (every keyword written, so `live.remake`'s defaults for old recipes never
    apply). The golden test pins the window's script.
13. **The pages draw, the job computes:** the Fit check's rows against each x column (`fitlines.check_x`), each
    point's per-element numbers (`fitlines.elements_point`) and the Element checks (`lss_core.mcameta.
    element_checks`) are made in `fluo_job` and kept in `FluoResult`; the pages pick among them.

## Coordination (for the controller, not a task)

Post a #55 notice before Tasks 1-4 land: they change `mainwindow.py`, `lss_core/experiment.py`, `lss_core/series.py`,
`lss_core/burn.py`, `lss_core/live.py`, `lss_core/workbook.py`, `lss_core/procjob.py`, `lss_core/exafs.py`,
`expgui/window.py` (`session_from_spec`) and `docs/SYNTHETIC_DATA.md`. Tasks 5 and 9 change `expgui/base.py`, which
Reflectivity and Alignment share, and Task 9 `lss_core/compare.py`: say so on #399 before each. Nothing under
`lss_core/fitcore/` changes. Open the follow-up issue for the Alternative fits page (ruling 10) when Task 6 lands.

## File structure

| File | Role |
|---|---|
| `lss_core/fitlines.py` (new) | Fit lines' orchestration without Qt: options from preferences, plan, run, outcome, the recipe's keywords and line, the per-element series and fits after the sum, the Fit check's numbers |
| `lss_core/procjob.py` | `start(..., progress=None)`: a caller's Progress (Stop from the caller) |
| `lss_core/experiment.py` | `FluorescenceResult.take_lines` (fit_lines' second half, factored out), `Experiment.exafs`, `Experiment.burn_fluorescence` |
| `lss_core/exafs.py` | `scan_start_kev` (the parse `_scan_edge` used, made public), `DEFAULT_BOX_HALF_KEV`, `default_box`, `script_line` |
| `lss_core/burn.py` | `QUANTITIES['fluorescence']`, `UNITS['fluorescence']`, `from_line`, `fluorescence_script` |
| `lss_core/series.py` | `burn_kind` ('burn-fluo' stays outside `KINDS`, as 'burn-ref' and 'burn-gid' do) |
| `lss_core/live.py`, `lss_core/workbook.py` | recipe methods 'exafs' and 'burn_fluorescence'; workbook kind 'exafs' |
| `lss_core/compare.py` | `normalise_at` |
| `mainwindow.py` | Fit lines, elements after the sum and the Fit check call `fitlines`; delegates keep pinned names |
| `expgui/base.py` | `PROGRESS`, `stop`; ComparePage hooks `item_axes`, `curve` |
| `expgui/fluo.py` (new) | the model, the job, the four pages |
| `expgui/window.py`, `expgui/layout.py` | registry entry, burn routing, tree hook, docstrings |
| `tests/test_fitlines_window.py`, `tests/reference/fitlines_window/*.json` (new) | the before/after test |
| `tests/test_fitlines.py`, `tests/test_fluo_core.py`, `tests/test_expgui_fluo.py` (new) | public tests, synthetic data |
| `tests/test_private_expgui_fluo.py` (new) | the real-data test (controller only) |
| `docs/MANUAL_NOTES.md`, `docs/OUTPUT_DECISIONS.md` | the trail of each task, in its own commit (rule 11) |
| `docs/COMPARISONS.md`, `docs/notes/2026-12-10-expgui-fluorescence.md`, `docs/gui/experiment_layout.md` | Task 10's trail |

---

### Task 1: Fit lines' orchestration into `lss_core/fitlines.py`

**Files:**
- Create: `tests/test_fitlines_window.py`, and in `tests/reference/fitlines_window/` (written by the test, step 2):
  `default.json`, `default_check.json`, `recommended.json`, `elements.json`, `elements_check.json`,
  `elements_typed.json`
- Create: `lss_core/fitlines.py`, `tests/test_fitlines.py`
- Modify: `lss_core/procjob.py:343-357` (`start`), `lss_core/experiment.py:413-470` (`FluorescenceResult.fit_lines`)
- Modify: `mainwindow.py:303-313` (`MCA_WIDTHS`, `MCA_ESCAPES`, `escape_key`), `mainwindow.py:3495-3515`
  (`mcaLineOptions`, `mcaFitPoisson`), `mainwindow.py:12581-12620` (`mcaBeamEnergy`, `mcaRunWidthWhy`),
  `mcaElementNormalised` and `mcaElementsSeries` (about 3080-3138), `mcaElementsDtFactors` (about 3095),
  `fluorescenceScript` (its keywords and the `chosen`/`lines` part, about 4236-4290), `mainwindow.py:15352-15640` (`mcaNoiseSet`,
  `mcaExperimentType`, `MCA_WIDTH_SKIPPED`, `mcaFitLines`), `mcaNoiseWords` (about 15692), `mcaFitOptionsFromSaved`
  and `MCA_FIT_ENERGIES`/`MCA_FIT_EV_FROM` (about 15733-15765)

**Interfaces:**
- Consumes: nothing new.
- Produces (later tasks rely on these exact names):
  - `fitlines.WIDTHS`, `fitlines.ESCAPES`, `fitlines.escape_key(value) -> str`, `fitlines.WIDTH_SKIPPED: str`,
    `fitlines.ENERGIES`, `fitlines.EV_FROM`, `fitlines.DEFAULT_OPTIONS -> peaks.FitOptions`
  - `fitlines.line_options(prefs: dict) -> dict` (keys width, detector_width, noise_kev, strip_escape, ...),
    `fitlines.poisson(prefs) -> bool`, `fitlines.noise_set(line_opts) -> bool`,
    `fitlines.options_from_saved(saved, default) -> (FitOptions, str)`
  - `fitlines.experiment_type(pars: list) -> (str, str)`,
    `fitlines.beam_energy(energies: list, wavelengths: list[(scan, Å or None)]) -> (keV or None, str)`,
    `fitlines.run_width_why(meas, beam, energies) -> str`, `fitlines.noise_words(both) -> str`
  - `fitlines.Refused(ValueError)`, `fitlines.DIFFERENT_AXES: str`
  - `fitlines.Plan` (fields data, options, fit, line_opts, noise_set, beam_kev, beam_from, recommended, kind,
    kind_why, k, unit, notices; methods `job()`, `kwargs(live=False)`)
  - `fitlines.plan(data, pars, options, typed_range='', k=1000.0, unit='eV', line_opts=None, poisson=True,
    beam=(None, ''), recommended=False, width=('', None)) -> Plan` (raises `Refused`)
  - `fitlines.STOPPED: str`, `fitlines.FAILURES: tuple`, `fitlines.failure_text(plan, exc) -> str`
  - `fitlines.Outcome` (fields rows, lines_fit, limits, width_err, fallback, command, tooltip, notices, empty, ref,
    each, j, step, xeray, options_used), `fitlines.outcome(plan, both, frames, pars, scans) -> Outcome`
  - `fitlines.run(plan, progress=None) -> dict` (fit_line_series' dict)
  - `fitlines.FIT_LINES_KEYS` (fit_lines' keywords among `Outcome.lines_fit`), `fitlines.RECIPE_KEYS`
    (Experiment.fluorescence's keywords a recipe carries)
  - `fitlines.recipe_line(lines_fit, pymca=None) -> str`,
    `fitlines.fluorescence_keywords(window, monitor='Monc', calibration=None, errors=None, absfac=None, gain=None,
    channels=None, every=False) -> [str]`, `fitlines.fluorescence_recipe(scans, kwargs, lines_fit=None) -> str`
  - `fitlines.NO_ELEMENT_SPECTRA: str`, `fitlines.ELEMENT_AXES` (a `%d` template),
    `fitlines.elements_series(ents, elements, pars, norm, typed=None) -> ({element: [series or None]}, [element])`,
    `fitlines.elements_dt_factors(ents, elements) -> {element: [f]}`, `fitlines.elements_options(plan, dt) -> dict`
  - `procjob.start(fn, args=(), kwargs=None, label='', soft_stop_s=None, progress=None)`
  - `FluorescenceResult.take_lines(both, error_scale=1.0) -> dict`

- [ ] **Step 1: Write the before/after test (on the unmodified code)**

Create `tests/test_fitlines_window.py`:

```python
"""Before/after test of moving Fit lines' orchestration out of the main window into lss_core.fitlines (#399, the
experiment layout's part 2): the window's rows, command, recipe settings, limits, notices, list tooltip, per-element
rows and Fit check numbers on synthetic series are those it gave before the move, written once by the unmodified
window into tests/reference/fitlines_window/ (LSS_UPDATE_FITLINES_GOLDEN=1, by hand, as LSS_UPDATE_CRASHES=1
writes the crash baselines). rtol 1e-8; strings exact."""
import json
import math
import os

import numpy as np
import pytest

import sweep
import synth
from synthetic import mca_elements as me

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'fitlines_window')
UPDATE = os.environ.get('LSS_UPDATE_FITLINES_GOLDEN') == '1'
XF_RANGE = '5600:7200'                    # eV, the synthetic XFNTR line's (test_gui_mca_fit_check's WINDOW)
EL_RANGE = '4600:5400'                    # eV, the seven-element file's (test_gui_mca_elements)


def _plain(v):
    """JSON-ready: arrays and tuples to lists, numpy scalars to Python ones, other objects to their repr."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.ndarray):
        return _plain(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v)
    if v is None or isinstance(v, str):
        return v
    return repr(v)


def _same(got, want, where):
    if isinstance(want, dict):
        assert isinstance(got, dict) and sorted(got) == sorted(want), where
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k))
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for i, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, i))
    elif isinstance(want, float) and not isinstance(want, bool):
        assert isinstance(got, (int, float)), where
        assert (math.isnan(got) and math.isnan(want)) or math.isclose(got, want, rel_tol=1e-8, abs_tol=1e-300), \
            '%s: %r != %r' % (where, got, want)
    else:
        assert got == want, '%s: %r != %r' % (where, got, want)


def _check(name, got):
    got = json.loads(json.dumps(_plain(got)))
    path = os.path.join(GOLDEN, name + '.json')
    if UPDATE:
        os.makedirs(GOLDEN, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path, encoding='utf-8') as f:
        want = json.load(f)
    _same(got, want, name)


def _state(w, recorder):
    lf = dict(getattr(w, 'mcaLinesFit', None) or {})
    if 'options' in lf:
        lf['options'] = repr(lf['options'])
    return dict(rows=w.mcaIntData, command=w.command, lines_fit=lf, limits=w.mcaLineLimits,
                width_err=w.mcaLineWidthErr, fallback=w.mcaLineFallback,
                tooltip=w.ui.mcaDataListWidget.toolTip(), script=w.fluorescenceScript('golden'),
                messages=[str(m) for m in recorder.messages if 'Fit lines' in str(m)])


def _check_state(w):
    st = w.mcaCheckState()
    out = {k: st.get(k) for k in ('k', 'xlabel', 'labels', 'qz', 'markers', 'windows', 'qc', 'partner_why', 'view',
                                  'sum', 'e')}
    rows = st.get('rows')
    out['rows'] = {k: rows[k] for k in ('x', 'y', 'dy', 'xeray', 'net', 'xname', 'xlabel')} if rows else None
    p = st.get('partner')
    out['partner'] = {k: p[k] for k in ('ratio', 'ratio_err', 'table', 'partner', 'partner_kev', 'element')} \
        if p else None
    return out


def _open_xf(w, qapp, tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(XF_RANGE)
    return w


def _elements_spec(root, npts=3, name='m'):
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts,
                          share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name)
    return spec


def test_default_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('default', _state(w, recorder))
    _check('default_check', _check_state(w))


def test_recommended_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    w.setPreference('mca_fit_recommended', True)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('recommended', _state(w, recorder))


def _point(p):
    """The Elements page's numbers of one point (MainWindow.mcaElementsPoint), the fit objects left out."""
    if p is None:
        return None
    return dict(series=p['series'], combined=p['combined'],
                each={e: {k: v for k, v in g.items() if k != 'result'} for e, g in p['each'].items()})


def _open_elements(w, qapp, tmp_path):
    spec = _elements_spec(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    return w


def _elements_state(w, recorder):
    from lss_core import mcaelements_store
    d = w.mcaElementsData
    assert d is not None
    arr, cols = mcaelements_store.long_rows(d)
    return dict(_state(w, recorder), elements=dict(rows=arr, cols=cols, command=w.mcaElementsCommand()),
                point=_point(w.mcaElementsPoint(w.selectedMcaScanNums[0])))


def test_elements_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_elements(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('elements', _elements_state(w, recorder))
    _check('elements_check', _check_state(w))


def test_elements_with_a_typed_calibration_unchanged(window, qapp, tmp_path, recorder):
    """The Calib box unticked: every element's spectra on the typed calibration (mcaElementsSeries' other branch,
    moved into fitlines.elements_series), here the file's own scaled by 1.001 so that the branch shows."""
    w = _open_elements(window, qapp, tmp_path)
    cal = (list(w.mcaPar[w.selectedMcaScanNums[0]]['Calib']) + [0.0, 0.0, 0.0])[:3]
    for edit, c in zip((w.ui.mcaCalibConLineEdit, w.ui.mcaCalibLinLineEdit, w.ui.mcaCalibQuaLineEdit), cal):
        edit.setText(repr(float(c) * 1.001))
    w.ui.mcaCalibCheckBox.setChecked(False)
    qapp.processEvents()
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('elements_typed', _elements_state(w, recorder))
```

`recorder.messages` holds the message texts `notify` was given (tests/conftest.py); `.clear()` drops those of the
opening. If `recorder.messages` turns out to be a tuple-like record, keep `str(m)` as written: the golden file holds
whatever `str` gives, before and after alike.

- [ ] **Step 2: Write the golden files with the unmodified window**

Run (Git Bash): `LSS_UPDATE_FITLINES_GOLDEN=1 "$(git config lss.python)" -m pytest tests/test_fitlines_window.py -q -n 0 -p no:cacheprovider`
Expected: 4 passed; `tests/reference/fitlines_window/` holds `default.json`, `default_check.json`,
`recommended.json`, `elements.json`, `elements_check.json` and `elements_typed.json`. Open one and check it holds
rows with seven numbers each, a command beginning `Flu Fit lines, scans=[` and a script beginning
`from lss_core.fitcore import peaks` or `flu = exp.fluorescence(`. If the window refuses to untick the Calib box
on this file (a message instead of a fit), say so to the controller instead of dropping the test.

- [ ] **Step 3: Run it against the files, then commit them before anything moves**

Run: `"$(git config lss.python)" -m pytest tests/test_fitlines_window.py -q -n 4 -p no:cacheprovider`
Expected: 4 passed.

```bash
git add tests/test_fitlines_window.py tests/reference/fitlines_window/default.json \
  tests/reference/fitlines_window/default_check.json tests/reference/fitlines_window/recommended.json \
  tests/reference/fitlines_window/elements.json tests/reference/fitlines_window/elements_check.json \
  tests/reference/fitlines_window/elements_typed.json
git commit -m "Fit lines: the window's numbers and texts before the move into lss_core.fitlines (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 4: Write the failing core tests**

Create `tests/test_fitlines.py`:

```python
"""lss_core.fitlines, Fit lines' orchestration without Qt (#399 part 2): the decisions before the fit, the fit in a
process (here a thread: LSS_READER_PROCESSES=0), the rows, command and notices after it, on synthetic spectra."""
import dataclasses

import numpy as np
import pytest

import synth
from lss_core import fitlines, procjob, progress as progressmod
from lss_core.experiment import Experiment
from lss_core.fitcore import peaks


def _xf(tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return exp, scans, flu, pars


def test_escape_key_and_tables():
    assert fitlines.escape_key(True) == 'strip' and fitlines.escape_key(False) == 'none'
    assert fitlines.escape_key('auto') == 'auto' and fitlines.escape_key('nonsense') == 'strip'
    assert fitlines.WIDTHS == {'auto': None, 'detector': True, 'sum': False}
    assert fitlines.ESCAPES == {'none': False, 'strip': True, 'auto': 'auto', 'fit': 'fit'}


def test_line_options_from_preferences():
    lo = fitlines.line_options({})
    assert lo['width'] == 'auto' and lo['detector_width'] is None and lo['noise_kev'] == 0.12
    assert fitlines.line_options({'mca_line_options': {'detector_width': True}})['width'] == 'detector'
    assert fitlines.line_options({'mca_line_options': {'width': 'odd'}})['width'] == 'auto'
    assert fitlines.poisson({}) is True and fitlines.poisson({'mca_fit_data_weights': True}) is False
    assert fitlines.noise_set(lo) is False


def test_options_from_saved_reads_old_ev():
    o, said = fitlines.options_from_saved({'centres': [6400.0]}, fitlines.DEFAULT_OPTIONS)
    assert o.centres == (6.4,) and 'read as eV' in said
    o, said = fitlines.options_from_saved({'centres': [6.4], 'x_units': 'keV'}, fitlines.DEFAULT_OPTIONS)
    assert o.centres == (6.4,) and said == ''


def test_experiment_type():
    assert fitlines.experiment_type([{'Q': [0, 0, 0.01]}])[0] == 'single_spectrum'
    kind, why = fitlines.experiment_type([{'Q': [0, 0, q]} for q in (0.01, 0.02, 0.03)])
    assert kind == 'xfntr' and 'XFNTR' in why
    assert fitlines.experiment_type([{'Q': [0, 0, 0.01]}] * 3)[0] == 'time_series'
    assert fitlines.experiment_type([{}, {}])[0] == 'time_series'


def test_beam_energy():
    assert fitlines.beam_energy([10.0, None], []) == (10.0, '#Energy of the first selected spectrum')
    kev, words = fitlines.beam_energy([None], [(3, 1.0)])
    assert kev == pytest.approx(12.398, rel=1e-3) and words == 'from the wavelength of scan 3'
    assert fitlines.beam_energy([None], [(3, None)]) == (None, '')


def test_plan_refuses_different_axes():
    a = np.column_stack([np.linspace(1, 10, 50), np.ones(50), np.ones(50)])
    b = a.copy()
    b[:, 0] += 0.5
    with pytest.raises(fitlines.Refused, match='different energy axes'):
        fitlines.plan([a, b], [{}, {}], fitlines.DEFAULT_OPTIONS)


def test_plan_reads_the_typed_range_and_drops_a_centre_outside(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, centres=(9.0,))
    p = fitlines.plan(flu.spectra, pars, o, typed_range='5600:7200', line_opts=fitlines.line_options({}))
    assert p.options.x_range == (5.6, 7.2) and p.options.centres == ()
    assert any('outside the Range 5600:7200 eV' in t for t, _lvl in p.notices)
    assert p.job() is procjob.fit_line_series
    assert p.kwargs(live=True)['live'] is True


def test_run_and_outcome_equal_the_core_fit_lines(tmp_path):
    exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, scans)
    ref = exp.fluorescence(scans)
    ref.fit_lines(**{k: v for k, v in out.lines_fit.items() if k in fitlines.FIT_LINES_KEYS})
    np.testing.assert_allclose(np.asarray(out.rows, float), np.asarray(ref.rows, float), rtol=1e-10)
    assert out.command.startswith('Flu Fit lines, scans=[%s]' % ', '.join(str(n) for n in scans))
    assert out.empty == '' and out.notices[-1][0].startswith('Fit lines, %d spectra' % len(pars))
    flu.take_lines(both)
    np.testing.assert_allclose(np.asarray(flu.rows, float), np.asarray(out.rows, float), rtol=1e-12)


def test_run_stops_when_cancelled(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    prog = progressmod.Progress('Fit lines', track=False)
    prog.cancel()
    with pytest.raises(progressmod.Cancelled):
        fitlines.run(p, prog)


def test_failure_texts(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200')
    assert fitlines.failure_text(p, procjob.JobFailed('boom')).startswith('Fit lines: the fitting process failed (boom)')
    assert fitlines.failure_text(p, ValueError('no line\nmore')) == \
        'Fit lines: no fit in the range 5600:7200 (no line). Is the line inside the Range (eV)?'


def test_recipe_line_and_recipe_remake(tmp_path):
    from lss_core import live
    exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    out = fitlines.outcome(p, fitlines.run(p), list(range(len(pars))), pars, scans)
    line = fitlines.recipe_line(out.lines_fit)
    assert line.startswith('flu.fit_lines(peaks.FitOptions(') and line.endswith(')\n')
    recipe = fitlines.fluorescence_recipe(scans, dict(errors=None, absfac=None, monitor_gain=True), out.lines_fit)
    _call, res, used, _pts = live.remake(recipe, scans, exp)
    np.testing.assert_allclose(np.asarray(res.rows, float), np.asarray(out.rows, float), rtol=1e-10)


def test_fluorescence_keywords_as_the_window_and_every_one():
    from lss_core.errors import as_model, script_kw
    e = script_kw(as_model(None))
    assert fitlines.fluorescence_keywords((5.6, 7.2)) == ['window=(5.6, 7.2)', e, 'monitor_gain=False']
    assert fitlines.fluorescence_keywords((5.6, 7.2), monitor=None, gain='photons', channels=[1, 2]) == \
        ['window=(5.6, 7.2)', 'monitor=None', e, 'per_photon=True', 'channels=[1, 2]']
    assert fitlines.fluorescence_keywords((5.6, 7.2), gain=True, every=True) == \
        ['window=(5.6, 7.2)', "monitor='Monc'", e, 'absfac=None', 'monitor_gain=True']
```

- [ ] **Step 5: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_fitlines.py -q -n 4 -p no:cacheprovider`
Expected: FAIL, `ModuleNotFoundError: No module named 'lss_core.fitlines'`.

- [ ] **Step 6: `procjob.start` takes the caller's Progress**

In `lss_core/procjob.py`, replace `start`:

```python
def start(fn, args=(), kwargs=None, label='', soft_stop_s=None, progress=None):
    """A ProcessTask for ``fn``, or a BackgroundTask (a thread) when worker processes are off or a process cannot be
    started; see the module's docstring. ``soft_stop_s``: ProcessTask's; a thread ignores it, as it already stops
    softly (the job and the window share one Progress). With ``soft_stop_s``, either task's ``progress.keeps_partial``
    is True (the status bar's Cancel then says Stop keeps the points finished). ``progress``: the caller's
    lss_core.progress.Progress (the experiment layout's Stop, #399): cancelling it stops the job, a process at once;
    None makes one, tracked for the status bar, as before."""
    from . import procpool
    if procpool.state() != 'off':
        try:
            return ProcessTask(fn, args, kwargs, label=label, soft_stop_s=soft_stop_s, progress=progress)
        except Exception:                         # no process (a frozen build without freeze_support, a limit)
            pass
    if progress is None:
        progress = progressmod.Progress(label, track=True)
    progress.keeps_partial = soft_stop_s is not None
    return progressmod.BackgroundTask(fn, args, kwargs, label=label, progress=progress)
```

- [ ] **Step 7: Factor `FluorescenceResult.take_lines` out of `fit_lines`**

In `lss_core/experiment.py`, `FluorescenceResult.fit_lines`: keep its signature and docstring; replace the part from
`if error_scale != 1.0 and both['each']:` to `self.elements_fit = None` with one call, and add the method below it.
The `pymca` part stays in `fit_lines`, after the call:

```python
        both = fluo.fit_line_series([np.asarray(s, float) for s in self.spectra], o, poisson=poisson,
                                    detector_width=detector_width, noise_kev=noise_kev, strip_escapes=strip_escapes,
                                    credible=credible, progress=progress, noise_set=noise_set, family=family,
                                    beam_kev=beam_kev)
        self.take_lines(both, error_scale)
        if pymca:                                 # as before, but the energies now read self.rows: the local
            from .fitcore import xrf_pymca        # ``rows`` went into take_lines
            centre = o.centres[0] if o.centres else (ref_centre(both))
            self.pymca = xrf_pymca.fit_spectra([np.asarray(s, float) for s in self.spectra],
                                               [r[2] for r in self.rows],
                                               centre_kev=centre, group=pymca_group, mode=pymca_mode)
        return both

    def take_lines(self, both, error_scale=1.0):
        """``fit_lines``' second half, for a fit made elsewhere (the experiment layout fits in a process of its own,
        lss_core.fitlines.run, #399): ``both``, fit_line_series' dict for these spectra, becomes the rows [frame, qz,
        energy, I, dI, I_xeray, dI_xeray] (the reader's fit first, NaN where a fit failed) and ``lines``;
        ``error_scale`` as ``fit_lines``'. ``pymca`` and ``elements_fit`` are cleared. Returns ``both``."""
        if error_scale != 1.0 and both['each']:
            both['each'] = fluo._scale_errors(both['each'], both['j'], float(error_scale))
        each, j, step, xr = both['each'], both['j'], both['step'], both['xeray']
        nan = float('nan')
        rows = []
        for k, (r0, f) in enumerate(zip(self.rows, xr)):
            r = each[k] if each else None
            fi, fe = (r.peaks[j].area / step, r.peaks[j].area_err / step) if r is not None and j is not None \
                else (nan, nan)
            xi, xe = (f.area, f.area_err) if f.ok else (nan, nan)
            rows.append([r0[0], r0[1], r0[2], fi, fe, xi, xe])
        self.rows = rows
        self.lines = both
        self.pymca = None
        self.elements_fit = None
        return both
```

- [ ] **Step 8: Create `lss_core/fitlines.py` (moved code; the window's `self.` reads become arguments)**

```python
"""Fit lines' orchestration, without Qt (#399, the experiment layout's part 2). The main window's MCA tab and the
experiment layout's Fluorescence › Reduce & fit run Fit lines through this module, so that one series gives the same
rows, command and notices in both:

- ``plan`` makes the decisions before the fit: one energy axis, the #@CHANN and channel-width checks, the range
  typed, a centre outside it, the options, the beam energy (#459), the recommender's experiment type (#485);
- ``run`` fits in a process of its own (lss_core.procjob, stopped at once; a thread when worker processes are off);
  the window runs ``Plan.job()`` with ``Plan.kwargs`` through its own runInBackground instead, for its live drawing;
- ``outcome`` turns the fit into the result rows, the recipe's settings, the command, the list's tooltip and the
  notices, ``recipe_line`` and ``fluorescence_recipe`` into a recipe lss_core.live remakes;
- the per-element fits after the sum (#570) and the Fit check's numbers (mcacheck) follow (``elements_*``,
  ``check_*``, ``partner_areas``).

The fits are lss_core.fitcore's, unchanged. Moved from mainwindow.py (MainWindow.mcaFitLines and its helpers): the
window keeps only what it reads from its widgets, draws and keeps."""
import dataclasses

import numpy as np

from . import preferences as prefs_store
from . import procjob
from .fitcore import fluorescence, mca_checks, peaks

# the Fit options' line width (#344): the choice -> fit_line_series' detector_width
WIDTHS = {'auto': None, 'detector': True, 'sum': False}
# the Fit options' Si escape (#366): the choice -> fit_line_series' strip_escapes
ESCAPES = {'none': False, 'strip': True, 'auto': 'auto', 'fit': 'fit'}
DEFAULT_OPTIONS = peaks.FitOptions(background='quadratic', n_peaks=1)     # the preference 'mca_fit''s default
WIDTH_SKIPPED = ('the channel-width check was not made: it needs raw counts (whole numbers), and these are '
                 'scaled (a live-time factor, for one). The fit is not affected.')
# The Fit options' energies (FitOptions' centres, x_range, fwhm, window): the fit works in keV, the MCA tab in eV
# since 2026-12-01, so the dialog shows and reads the tab's units and the options are kept, and saved, in keV
# with x_units 'keV' (the owner, 2026-12-08, "Fix it completely").
ENERGIES = ('centres', 'x_range', 'fwhm', 'window')
# Options saved without x_units hold what was typed: since 2026-12-01 the tab's eV. A value no line can have in
# keV is read as eV: a centre or range bound at or above 100, a fixed FWHM at or above 2, a window half width at or
# above 5. Smaller values were typed in keV and stay.
EV_FROM = {'centres': 100.0, 'x_range': 100.0, 'fwhm': 2.0, 'window': 5.0}
# fit_lines' keywords among the recipe's settings (Outcome.lines_fit), for FluorescenceResult.fit_lines(**...)
FIT_LINES_KEYS = ('options', 'poisson', 'detector_width', 'noise_kev', 'strip_escapes', 'credible', 'error_scale',
                  'noise_set', 'beam_kev')
DIFFERENT_AXES = 'The selected spectra have different energy axes; fit them in groups with the same axis.'
STOPPED = 'Fit lines: stopped; the fits and plots are as they were.'
FAILURES = (np.linalg.LinAlgError, ValueError, RuntimeError, FloatingPointError)


class Refused(ValueError):
    """A series Fit lines does not fit as one (``DIFFERENT_AXES``); the window says it in a message box."""


def escape_key(value):
    """'none', 'strip', 'auto' or 'fit' for a kept strip_escape (True, False or a name)."""
    return {True: 'strip', False: 'none'}.get(value, value) if value in (True, False, 'auto', 'fit', 'none',
                                                                         'strip') else 'strip'


def line_options(prefs):
    """The MCA "Fit lines" options F90 P2 and P3 (preference 'mca_line_options' of ``prefs``): width ('auto',
    'detector' or 'sum'; #344), detector_width (what fit_line_series takes for it: None, True or False), noise_kev,
    strip_escape. Options kept before #344 hold only detector_width: True reads as 'detector', False as 'auto'."""
    lo = dict(prefs_store.DEFAULTS['mca_line_options'])
    kept = dict((prefs or {}).get('mca_line_options') or {})
    if 'width' not in kept:
        kept['width'] = 'detector' if kept.get('detector_width') else 'auto'
    lo.update(kept)
    if lo['width'] not in WIDTHS:
        lo['width'] = 'auto'
    lo['detector_width'] = WIDTHS[lo['width']]
    return lo


def poisson(prefs):
    """True when Fit lines fits each spectrum by Poisson maximum likelihood (F90 P1): the default since 2026-11-24
    (C47). The legacy switch 'mca_fit_data_weights' gives least squares weighted by the data's σ, as before."""
    return not bool((prefs or {}).get('mca_fit_data_weights', False))


def noise_set(line_opts):
    """True where the user has set the detector noise of the Fit lines options (fluorescence.noise_was_set)."""
    return fluorescence.noise_was_set(line_opts, prefs_store.DEFAULTS['mca_line_options']['noise_kev'])
```

Then move, body for body, with the substitutions listed (the bodies are otherwise unchanged; the golden test of
step 1 checks every word):

| Moved from `mainwindow.py` | To `lss_core/fitlines.py` | Substitutions |
|---|---|---|
| `MainWindow.mcaFitOptionsFromSaved(cls, saved, default)` | `def options_from_saved(saved, default)` | `cls.MCA_FIT_EV_FROM` → `EV_FROM` |
| `MainWindow.mcaExperimentType(self, nums)` | `def experiment_type(pars)` | `len(nums)` → `len(pars)`; `float(self.mcaPar[n]['Q'][2]) for n in nums` → `float(p['Q'][2]) for p in pars` |
| `MainWindow.mcaRunWidthWhy(meas, beam, energies)` (staticmethod) | `def run_width_why(meas, beam, energies)` | none |
| `MainWindow.mcaNoiseWords(both)` (staticmethod) | `def noise_words(both)` | none |

and write `beam_energy` from `mcaBeamEnergy`'s second half (the window keeps the part that reads its own state):

```python
def beam_energy(energies, wavelengths):
    """The beam energy (keV) for the line markers and for Fit lines (#459: the detector's width measured from the
    run's elastic peak), and where it was read: ``energies``, each selected spectrum's #Energy (None where it has
    none), the first positive one; else ``wavelengths``, (scan, Å or None) of the selected spectra's scans in order,
    the first positive one; (None, '') when neither is known."""
    from .absorbers import energy_kev
    es = [float(e) for e in energies if isinstance(e, (int, float)) and e > 0]
    if es:
        spread = (', the selection spans %.3f-%.3f keV' % (min(es), max(es)) if max(es) - min(es) > 1e-3 else '')
        return es[0], '#Energy of the first selected spectrum' + spread
    for scan, wl in wavelengths:
        if isinstance(wl, (int, float)) and wl > 0:
            return energy_kev(wl), 'from the wavelength of scan %s' % scan
    return None, ''
```

Then the plan, the run, the outcome and the recipe (from `mcaFitLines` and `fluorescenceScript`):

```python
@dataclasses.dataclass
class Plan:
    """What Fit lines fits and how, decided before the fit (``plan``)."""
    data: list                    # the spectra in keV, (N, 3): energy, value, σ
    options: object               # peaks.FitOptions as fitted (the range typed, centres outside it left out)
    fit: dict                     # poisson, detector_width, strip_escapes
    line_opts: dict               # line_options(...)
    noise_set: bool
    beam_kev: object              # keV or None
    beam_from: str
    recommended: bool
    kind: str = ''                # the recommender's experiment type and why ('' when not recommended)
    kind_why: str = ''
    k: float = 1000.0             # the unit typed per keV (1000: eV; 1: channels)
    unit: str = 'eV'
    notices: list = dataclasses.field(default_factory=list)      # (text, level) said before the fit

    def job(self):
        """The procjob function that fits: the recommender's or the reader's fit."""
        return procjob.fit_line_series_recommended if self.recommended else procjob.fit_line_series

    def kwargs(self, live=False):
        """``job()``'s keywords after (data, options), as the window passed them. ``live``: each fit emitted as it
        is made (the reader's fit only; the result does not depend on it)."""
        if self.recommended:
            return dict(noise_kev=self.line_opts['noise_kev'], beam_kev=self.beam_kev, experiment_type=self.kind,
                        noise_set=self.noise_set, **self.fit)
        return dict(noise_kev=self.line_opts['noise_kev'], noise_set=self.noise_set, beam_kev=self.beam_kev,
                    live=bool(live), **self.fit)


def plan(data, pars, options, typed_range='', k=1000.0, unit='eV', line_opts=None, poisson=True, beam=(None, ''),
         recommended=False, width=('', None)):
    """The decisions of Fit lines before the fit, for spectra ``data`` (keV) with header parameters ``pars``: raises
    Refused when they do not share one energy axis; else a Plan, its ``notices`` the #@CHANN check (#408), the
    channel-width check (``width``: (what width_check said, its result), #458) and a centre the options name
    outside the range. ``options``: the Fit options (keV); ``typed_range``: the Range as typed, 'lo:hi' in the
    unit (``k`` per keV), used when the options give none; ``line_opts``: line_options(...); ``beam``: (keV,
    whence) from beam_energy; ``recommended``: the method from the conditions (#485)."""
    if any(len(d) != len(data[0]) or not np.allclose(d[:, 0], data[0][:, 0]) for d in data):
        raise Refused(DIFFERENT_AXES)
    lopt = line_opts if line_opts is not None else line_options({})
    notices = []
    chann = mca_checks.chann_series(list(pars), [len(d) for d in data])
    if chann:
        notices.append(('Fit lines: ' + chann, 'warning'))
    said, result = width
    if said:
        # a refusal is a check not made, not a fault of the fit: said as information (owner, 2026-12-08)
        refused = bool((result or {}).get('refused'))
        notices.append(('Fit lines: ' + (WIDTH_SKIPPED if refused else said), 'info' if refused else 'warning'))
    o = options
    if o.x_range is None:
        try:
            lo, hi = (float(t) / k for t in str(typed_range).split(':'))
            o = dataclasses.replace(o, x_range=(lo, hi))
        except ValueError:
            pass
    if o.centres and o.x_range is not None:
        # a line the Fit options name outside the range has nothing to fit there (the owner, 2026-12-08): this fit
        # leaves it out and finds the line in the range, as with no centre; the options keep it
        lo, hi = min(o.x_range), max(o.x_range)
        out = [c for c in o.centres if not lo <= c <= hi]
        if out:
            o = dataclasses.replace(o, centres=tuple(c for c in o.centres if lo <= c <= hi))
            notices.append((
                'Fit lines: the Fit options name a line at %s, outside %s %g:%g %s; this fit leaves it out and %s. '
                'Fit options... keeps it: clear the Centres there, or set the range around the line.'
                % (', '.join('%g %s' % (c * k, unit) for c in out),
                   'the Fit options\' energy range' if options.x_range is not None else 'the Range',
                   lo * k, hi * k, unit, 'fits the lines named inside it' if o.centres else
                   'finds the line in the range itself'), 'warning'))
    fit = dict(poisson=bool(poisson), detector_width=lopt['detector_width'], strip_escapes=lopt['strip_escape'])
    kind = kind_why = ''
    if recommended:
        kind, kind_why = experiment_type(pars)
    return Plan(data=[np.asarray(d, float) for d in data], options=o, fit=fit, line_opts=lopt,
                noise_set=bool(noise_set(lopt)), beam_kev=beam[0], beam_from=beam[1], recommended=bool(recommended),
                kind=kind, kind_why=kind_why, k=float(k), unit=unit, notices=notices)


def run(plan, progress=None):
    """Fit ``plan`` in a process of its own (lss_core.procjob.start; a thread when worker processes are off): the
    same function the window runs, on the same data. ``progress``: an lss_core.progress.Progress whose cancel stops
    it (raises Cancelled). Returns fit_line_series' dict; raises procjob.JobFailed when the process failed, or one
    of ``FAILURES``."""
    task = procjob.start(plan.job(), (plan.data, plan.options), plan.kwargs(live=False), label='Fit lines',
                         progress=progress)
    return task.get()


def failure_text(plan, exc):
    """What Fit lines says when the fit raised ``exc``: the process failed (procjob.JobFailed, a RuntimeError, so
    tested first), or no fit in the range (a range with no line in it makes the fit raise; #353)."""
    if isinstance(exc, procjob.JobFailed):
        return 'Fit lines: the fitting process failed (%s); the fits and plots are as they were.' % exc
    x = plan.data[0][:, 0]
    lo, hi = plan.options.x_range if plan.options.x_range is not None else (float(x.min()), float(x.max()))
    return ('Fit lines: no fit in the range %.6g:%.6g (%s). Is the line inside the Range (eV)?'
            % (lo * plan.k, hi * plan.k, str(exc).split('\n')[0][:80]))


@dataclasses.dataclass
class Outcome:
    """What a Fit lines run gives (``outcome``)."""
    rows: list = dataclasses.field(default_factory=list)     # [frame, qz, energy, I, dI, I_xeray, dI_xeray]
    lines_fit: dict = None        # the recipe's settings (the window's mcaLinesFit)
    limits: object = None         # (limits, step) when there is one per row (#366), else None
    width_err: object = None      # ([error from the sum's width per row], step) (#420), else None
    fallback: str = ''            # #407
    command: str = ''
    tooltip: str = ''             # the recommender's choice and why ('' for the reader's fit)
    notices: list = dataclasses.field(default_factory=list)  # (text, level) after the fit
    empty: str = ''               # no fit at all: what to say ('' when there are fits)
    ref: object = None
    each: list = None
    j: object = None
    step: float = None
    xeray: list = None
    options_used: object = None
```

`outcome` is `mcaFitLines`' code from `base=self.restoreMcaListToolTip()` to the final summary notice, with these
substitutions (and nothing else changed):

| In `mcaFitLines` | In `outcome(plan, both, frames, pars, scans)` |
|---|---|
| `typed` (set in the recommended branch) | `typed = 'Experiment type: %s (%s).\n' % (plan.kind.replace('_', ' '), plan.kind_why) if plan.recommended else ''` |
| `fit` | `fit = dict(both['fit'], error_scale=float(both.get('error_scale', 1.0))) if plan.recommended else dict(plan.fit)` |
| `self.ui.mcaDataListWidget.setToolTip(typed + recommended_words(both) + base...)` | `out.tooltip = typed + fluorescence.recommended_words(both)` when `'method' in both` |
| `self.notify(text, title='Fit lines', level=L)` | `out.notices.append((text, L))` (`L` 'warning' where the call gives none) |
| the empty check's notify and `return` | `out.empty = 'Fit lines: %s' % (ref.message or 'no line found'); return out` |
| `for k, (n, f) in enumerate(zip(nums, xr))` and `self.mcaPar[n]` | `for i, (n, f) in enumerate(zip(frames, xr))` and `pars[i]` |
| `self.mcaIntData` | `out.rows` |
| `o.x_range`, `x` | `plan.options.x_range`, `plan.data[0][:, 0]` |
| `lopt`, `self.mcaNoiseSet(lopt)`, `beamKeV`, `beamFrom` | `plan.line_opts`, `plan.noise_set`, `plan.beam_kev`, `plan.beam_from` |
| `self.mcaLinesFit = dict(...)` | `out.lines_fit = dict(...)` (`MCA_ESCAPES` → `ESCAPES`) |
| `self.mcaLinesFit['escape_used']` (the command's Si escape words) | `out.lines_fit['escape_used']` |
| `self.mcaLineLimits`, `self.mcaLineWidthErr`, `self.mcaLineFallback` | `out.limits`, `out.width_err`, `out.fallback` |
| `listText(np.sort(self.selectedScanNums))` | `', '.join(str(int(v)) for v in sorted(scans))` |
| `self.mcaNoiseWords(both)`, `self.mcaRunWidthWhy(...)` | `noise_words(both)`, `run_width_why(...)` |
| `energies = [(self.mcaPar.get(n) or {}).get('Energy') for n in nums]` | `energies = [p.get('Energy') if isinstance(p, dict) else None for p in pars]` |
| `len(nums)` in the summary | `len(frames)` |
| the window-only lines (`noteMcaIntOrigin`, `forgetMcaElements`, list clear, `mcaSumScript`, `mcaMerges`, `mcaLineFits`, `mcaLineJ`, `mcaXeRayFits`, `mcaPymca`, `keepMcaRange`, `updateMcaInt`, `mcaFitCurves`, redraw, `mcaCheckChanged`, the dialog label, the elements call) | stay in the window (step 9); `out.ref, out.each, out.j, out.step, out.xeray, out.options_used = ref, each, j, step, xr, both['options']` |

After the move, `grep -nE "self\.(mca|ui|notify|prefs|selected|command)" lss_core/fitlines.py` prints nothing: a
`self.` left in a moved body is a window read the table missed (map it to an argument as above, never to a global).

Add the recipe helpers, moved out of `fluorescenceScript`: its keywords (`fluorescence_keywords`, which the window
calls with what its widgets hold, so its script is unchanged) and its `chosen`/`lines` part (`recipe_line`);
`fluorescence_recipe` is new, for the experiment layout, and calls `fluorescence_keywords` with `every=True` so that
`live.remake`'s defaults for old recipes never apply:

```python
def recipe_line(lines_fit, pymca=None):
    """The recipe's ``flu.fit_lines(...)`` line for Fit lines' settings ``lines_fit`` (Outcome.lines_fit, the
    window's mcaLinesFit): the same fit, remade live (#145). ``pymca``: (group, mode) of PyMca's fit beside, or
    None."""
    lf = lines_fit
    noise_guess = abs(float(lf['noise_kev']) - fluorescence.NOISE_KEV_DEFAULT) > 1e-12
    chosen = ''.join(t for t, on in ((', credible=False', not lf.get('credible', True)),
                                     (', noise_set=%r' % bool(lf.get('noise_set')),     # the fallback's words
                                      'noise_set' in lf and bool(lf['noise_set']) != noise_guess),
                                     (', error_scale=%r' % float(lf.get('error_scale', 1.0)),
                                      float(lf.get('error_scale', 1.0)) != 1.0),
                                     (', beam_kev=%r' % lf.get('beam_kev'),     # #459: the remake measures the
                                      lf.get('beam_kev') is not None)) if on)   # detector's width as the window did
    return 'flu.fit_lines(peaks.%r, poisson=%r, detector_width=%r, noise_kev=%r, strip_escapes=%r%s%s)\n' % (
        lf['options'], lf['poisson'], lf['detector_width'], lf['noise_kev'], lf['strip_escapes'], chosen,
        ', pymca=True, pymca_group=%r%s' % (pymca[0], ", pymca_mode='each'" if pymca[1] == 'each' else '')
        if pymca is not None else '')


RECIPE_KEYS = ('window', 'monitor', 'calibration', 'channels', 'absfac', 'monitor_gain', 'per_photon')


def fluorescence_keywords(window, monitor='Monc', calibration=None, errors=None, absfac=None, gain=None,
                          channels=None, every=False):
    """The keywords of a recipe's ``exp.fluorescence(...)``, in the order the window's fluorescenceScript wrote them
    (moved out of it, #399). ``window``: (lo, hi) keV; ``monitor``: a column or None (no monitor); ``calibration``:
    the typed (con, lin, qua), or None (each spectrum's own); ``errors``: an ErrorModel or what errors.as_model takes
    (written always: a script without it is legacy); ``absfac``: the absorber model, or None where none is to be
    written (the window: no absorber in, or no monitor); ``gain``: 'photons' (per_photon=True), True
    (monitor_gain=True), or False/None (monitor_gain=False written where the monitor is Monc, the script default
    being True since #333); ``channels``: the elements summed, or None. ``every``: also the keywords at their
    defaults (monitor=, absfac=None, monitor_gain=False), as the experiment layout writes them."""
    from .errors import as_model, script_kw
    kw = ['window=(%r, %r)' % (window[0], window[1])]
    if every or monitor != 'Monc':
        kw.append('monitor=%r' % (monitor,))
    if calibration is not None:
        kw.append('calibration=(%r, %r, %r)' % tuple(float(c) for c in calibration))
    kw.append(script_kw(as_model(errors)))
    if absfac is not None or every:
        kw.append('absfac=%r' % (absfac,))
    if gain:
        kw.append('per_photon=True' if gain == 'photons' else 'monitor_gain=True')
    elif every or monitor == 'Monc':
        kw.append('monitor_gain=False')
    if channels:
        kw.append('channels=%r' % (channels,))
    return kw


def fluorescence_recipe(scans, kwargs, lines_fit=None):
    """A recipe (lss_core.live) for ``Experiment.fluorescence(scans, **kwargs)`` and, with ``lines_fit``, the Fit
    lines that followed. Every keyword is written (``fluorescence_keywords(..., every=True)``), errors= and absfac=
    too (None: the core's default; a recipe without them would be remade with the defaults of before 2026-11-28 and
    11-29, live.remake). No window given: Experiment.fluorescence's own default, read from its signature."""
    import inspect
    from . import absorbers
    from .experiment import Experiment
    window = kwargs.get('window')
    if window is None:
        window = inspect.signature(Experiment.fluorescence).parameters['window'].default
    gain = 'photons' if kwargs.get('per_photon') else bool(kwargs.get('monitor_gain', True))
    kw = fluorescence_keywords(tuple(float(v) for v in window), monitor=kwargs.get('monitor', 'Monc'),
                               calibration=kwargs.get('calibration'), errors=kwargs.get('errors'),
                               absfac=kwargs.get('absfac'), gain=gain,
                               channels=list(kwargs['channels']) if kwargs.get('channels') else None, every=True)
    head = 'from lss_core import absorbers\n' if isinstance(kwargs.get('absfac'), absorbers.Foils) else ''
    head += 'from lss_core.fitcore import peaks\n' if lines_fit else ''
    text = '%sflu = exp.fluorescence(%r, %s)\n' % (head, sorted(int(n) for n in scans), ', '.join(kw))
    return text + (recipe_line(lines_fit) if lines_fit else '')
```

- [ ] **Step 9: The window calls `fitlines`**

In `mainwindow.py`:
- line 303-313: replace the two dicts and `escape_key` by `from lss_core.fitlines import WIDTHS as MCA_WIDTHS,
  ESCAPES as MCA_ESCAPES, escape_key  # moved to lss_core.fitlines (#399); importable from here as before`;
  `MCA_ESCAPE_TEXT` and `MCA_WIDTH_TEXT` stay.
- `mcaLineOptions` → `return fitlines.line_options(self.prefs)`; `mcaFitPoisson` → `return fitlines.poisson(self.prefs)`;
  `mcaNoiseSet(self, lo=None)` → `return fitlines.noise_set(self.mcaLineOptions() if lo is None else lo)`;
  `mcaExperimentType(self, nums)` → `return fitlines.experiment_type([self.mcaPar[n] for n in nums])`;
  `mcaRunWidthWhy` → `return fitlines.run_width_why(meas, beam, energies)` (still a staticmethod);
  `mcaNoiseWords` → `return fitlines.noise_words(both)`; `MCA_WIDTH_SKIPPED = fitlines.WIDTH_SKIPPED`;
  `MCA_FIT_ENERGIES = fitlines.ENERGIES`, `MCA_FIT_EV_FROM = fitlines.EV_FROM`;
  `mcaFitOptionsFromSaved(cls, saved, default)` → `return fitlines.options_from_saved(saved, default)`. Keep each
  docstring's first line and add "(moved to lss_core.fitlines, #399)".
- `mcaBeamEnergy(self, nums=None)`: keep its first lines (``sel``, ``par``), then
  `sof = getattr(self, 'mcaScanOf', {})` and
  `return fitlines.beam_energy([par.get(i, {}).get('Energy') if isinstance(par.get(i), dict) else None for i in sel],
  [(sof.get(i), self.specPar.get(sof.get(i), {}).get('Wavelength')) for i in sel])`.
- `fluorescenceScript`: replace the `noise_guess`/`chosen`/`lines=...` statements by
  `lines = fitlines.recipe_line(lf, (self.mcaPymca['group'], self.mcaPymca.get('mode')) if pm is not None else None)`,
  and the statements from `kw=['window=...` to the `channels=` append (keep `head=` for the absorbers' import as it
  is) by:

```python
        mon=self.mcaMonitor()
        calib=None
        if self.ui.mcaCalibCheckBox.checkState()==0:
            calib=(float(self.ui.mcaCalibConLineEdit.text()),float(self.ui.mcaCalibLinLineEdit.text()),
                   float(self.ui.mcaCalibQuaLineEdit.text()))
        absfac=None
        if mon!='None' and any(self.mcaAbsorber.get(i) for i in self.selectedMcaScanNums):
            absfac=getattr(self,'mcaAbsfacUsed',ABSFAC_10KEV)   # always: the script default follows the energy (2026-11-29)
        chans=self.mcaChannels() if self.mcaChannels() and any('Channels' in self.mcaPar[i]
                                                                for i in self.selectedMcaScanNums) else None
        kw=fitlines.fluorescence_keywords((lo,hi),monitor=None if mon=='None' else mon,calibration=calib,
                                          errors=self.errorModel,absfac=absfac,
                                          gain=getattr(self,'mcaGainUsed',False) or None,channels=chans)
```

  (the golden files' `script` pins the text: the same keywords, in the same order).
- `mcaElementsSeries(self, nums, ents, elements)`: keep its docstring (add "(the arithmetic moved to
  lss_core.fitlines.elements_series, #399)") and its `typed=...` lines, then
  `spectra, dropped = fitlines.elements_series(ents, elements, [self.mcaPar[n] for n in nums],
  lambda i: self.mcaElementNorm(nums[i]), typed)`, `for e in dropped: self.notify(fitlines.ELEMENT_AXES % e,
  title='Fit lines')`, `return spectra`.
- `mcaElementNormalised(self, n, counts, calib)` becomes `mcaElementNorm(self, n)` (no other caller: `grep -rn
  mcaElementNormalised` shows only `mcaElementsSeries`), returning what the normalisation needs and no longer doing
  it:

```python
    def mcaElementNorm(self,n):
        """What spectrum ``n``'s elements are normalised with, as the window normalises the sum's
        (updateMcaPlotData): (monitor counts, absorber factor, gain factor, error model), or None with no monitor
        (lss_core.fitlines.elements_series does the arithmetic, #399)."""
        if self.mcaMonitor()=='None':
            return None
        monitor=self.mcaMonitor()
        mon=self.mcaData[n][monitor]
        a=self.mcaAbsorberFactor(n)
        try:
            r=float(mon)/float(self.mcaPar[n]['Time'][1])
        except (KeyError,IndexError,TypeError,ValueError,ZeroDivisionError):
            r=None
        g=self.monitorGainFactor(self.mcaScanOf.get(n),monitor,rate=r)
        return (mon,a,g,self.errorModel)
```
- add `from lss_core import fitlines` beside `from lss_core import procjob` (line 56).
- `mcaFitLines`: from `k=self.mcaTabScale()` to the end becomes:

```python
        k=self.mcaTabScale()
        data=[self.mcaKeV(n) for n in nums]             # the fits count in keV
        width=self.mcaWidthCheck(nums)                  # #458: kept in mcaWidthResult, as before
        try:
            plan=fitlines.plan(data,[self.mcaPar[n] for n in nums],self.mcaFitOptions,
                               typed_range=self.ui.mcaRanLineEdit.text(),k=k,unit=self.mcaUnitName(),
                               line_opts=self.mcaLineOptions(),poisson=self.mcaFitPoisson(),
                               beam=self.mcaBeamEnergy(nums),
                               recommended=bool(self.prefs.get('mca_fit_recommended',False)),
                               width=(width,self.mcaWidthResult))
        except fitlines.Refused as e:
            self.messageBox(str(e))
            return
        for text,level in plan.notices:
            self.notify(text,title='Fit lines',level=level)
        self.mcaShowFitCheck()         # owner, 2026-12-08: the Fit check on show while the fits run, then played
        both=None
        eplan=self.mcaElementsPlan(nums)     # #570: the elements, fitted once the sum is fitted and drawn
        spectra=dt=None
        if eplan is not None:
            spectra=self.mcaElementsSeries(nums,*eplan)
            dt=fitlines.elements_dt_factors(eplan[0],sorted(spectra))
            if not spectra:
                self.notify(fitlines.NO_ELEMENT_SPECTRA,title='Fit lines',level='info')
                eplan=None
        fl=getattr(self,'mcaFitLinesPushButton',None)
        if fl is not None:
            fl.setText('Stop fitting')            # mcaFitAction stops it (owner, 2026-12-08)
        eopts=fitlines.elements_options(plan,dt) if eplan is not None else None
        try:
            if not plan.recommended:
                self.mcaLiveStart(nums)        # each fit drawn in the Fit check as it comes (owner, 2026-12-08)
            both=self.runInBackground('Fit lines',plan.job(),plan.data,plan.options,process=True,   # #398
                                      on_partial=None if plan.recommended else self.mcaLiveFits,
                                      **plan.kwargs(live=not plan.recommended))
            if both is statusprogress.BUSY:
                return
        except progressmod.Cancelled:
            self.notify(fitlines.STOPPED,title='Fit lines',level='info')
            return
        except (procjob.JobFailed,)+fitlines.FAILURES as e:
            self.log.info('Fit lines failed',exc_info=True)
            self.notify(fitlines.failure_text(plan,e),title='Fit lines')
            return
        finally:
            self.applyMcaFitMode()                # the button reads Fit lines again
            self.mcaLiveEnd(redraw=not isinstance(both,dict))     # stopped or failed: the Fit check as it was
        out=fitlines.outcome(plan,both,nums,[self.mcaPar[n] for n in nums],self.selectedScanNums)
        base=self.restoreMcaListToolTip()
        if out.tooltip:                 # the choice and why, then what the list always says
            self.ui.mcaDataListWidget.setToolTip(out.tooltip+('\n\n'+base if base else ''))
        if out.empty:
            self.notify(out.empty,title='Fit lines')
            return
        self.mcaIntData=out.rows
        self.noteMcaIntOrigin()
        self.forgetMcaElements()
        self.ui.mcaDataListWidget.clear()
        lo,hi=plan.options.x_range if plan.options.x_range is not None else (float(data[0][:,0].min()),
                                                                             float(data[0][:,0].max()))
        self.mcaSumScript=(sorted(int(n) for n in self.selectedScanNums),float(lo),float(hi),
                           len(nums)==self.ui.imageListWidget.count())      # a recipe: remade live (#145)
        self.mcaLinesFit=out.lines_fit
        self.mcaLineLimits=out.limits
        self.mcaLineWidthErr=out.width_err
        self.mcaLimitsRows=self.mcaIntData
        self.mcaLineFallback=out.fallback
        self.mcaMerges=[]
        self.mcaLineFits=(out.ref,out.each,nums) if out.each else None
        self.mcaLineJ=out.j
        self.mcaXeRayFits=(out.xeray,nums)
        self.mcaPymca=self.mcaPymcaFit(data,both,plan.options)
        self.keepMcaRange()
        self.updateMcaInt()
        self.mcaFitCurves=self.mcaFitCurvesOf(nums,out.each,out.xeray)
        try:
            self.redrawMcaKeepingView()
        except Exception:
            self.log.exception('Fit lines: the fits were not drawn')
        self.mcaCheckChanged(play=True)         # #354: the Fit check shows each fit as it comes in
        self.command=out.command
        for text,level in out.notices:
            self.notify(text,title='Fit lines',level=level)
        if self.mcaFitDialog is not None:
            self.mcaFitDialog.findChild(QLabel,'mcaFitResultLabel').setText(self.mcaFitSummary())
        if eplan is not None:        # #570: the sum is fitted and drawn; now the elements (owner, 2026-12-10)
            self.mcaFitElementsAfterSum(nums,spectra,data,eopts,both,plan.recommended)
```

Add to `fitlines.py` the per-element pieces `mcaFitLines` uses before the fit (Task 2 adds the rest): the series,
moved out of `mcaElementsSeries` and `mcaElementNormalised`; the dead-time factors, out of `mcaElementsDtFactors`
(its `nums` argument was unused); and the two inline pieces:

```python
NO_ELEMENT_SPECTRA = 'Fit lines: no element has spectra to fit as a series; the sum is fitted alone.'
ELEMENT_AXES = ("Fit lines: element %d's spectra have different energy axes (its calibration changes between "
                "points); it is left out of the per-element fits.")


def elements_series(ents, elements, pars, norm, typed=None):
    """The per-element fits' series (#570; moved out of the window's mcaElementsSeries, #399): ({element: [its
    series (energy keV, y, sigma) per spectrum, None where the element is absent]}, [the elements left out because
    their spectra do not share an energy axis, to be said with ELEMENT_AXES]). ``ents``: (mcaelements.ElementSpectra,
    row) per spectrum; ``pars``: each spectrum's header parameters; ``norm(i)``: (monitor counts, absorber factor,
    gain factor, ErrorModel) of spectrum ``i``, or None with no monitor (called only where an element is present);
    ``typed``: the typed calibration (con, lin, qua), or None: each element's own #@CALIB, else the spectrum's."""
    spectra, dropped = {}, []
    for e in elements:
        lst = []
        for i, ((es, p), par) in enumerate(zip(ents, pars)):
            k = es.elements.index(e) if e in es.elements else None
            if k is None or not es.present[p, k]:
                lst.append(None)
                continue
            cal = typed
            if cal is None:
                cal = tuple(es.calib[p, k])
                if not np.all(np.isfinite(cal)):
                    cal = tuple(par['Calib'])
            nm = norm(i)
            if nm is None:
                lst.append(fluorescence.normalise_spectrum(es.counts[p, k], par, None, cal))
            else:
                mon, a, g, model = nm
                lst.append(fluorescence.normalise_spectrum(es.counts[p, k], par, mon, cal, model, a, g))
        used = [s for s in lst if s is not None]
        if not used:
            continue
        if any(len(s) != len(used[0]) or not np.allclose(s[:, 0], used[0][:, 0]) for s in used):
            dropped.append(e)
            continue
        spectra[e] = lst
    return spectra, dropped


def elements_dt_factors(ents, elements):
    """{element: [the Xspress3's dead-time factor f per spectrum, NaN where the element is absent]} for the elements'
    own fits (ElementSpectra.dt_factor, 1.0 where the file has no #@DCT); ``ents``: (ElementSpectra, point) per
    spectrum. NaN goes in as 1.0, with no weight (mcaelements_fit.dt_factors_of)."""
    out = {}
    for e in elements:
        row = []
        for es, p in ents:
            i = es.elements.index(e) if e in es.elements else None
            row.append(float(es.dt_factor[p, i]) if i is not None and es.present[p, i] else float('nan'))
        out[e] = row
    return out


def elements_options(plan, dt):
    """The per-element fits' options (procjob.fit_elements_job's): the sum's as set, before the recommender's
    replace them; ``dt``: elements_dt_factors(...)."""
    return dict(options=plan.options, noise_kev=plan.line_opts['noise_kev'], noise_set=plan.noise_set,
                beam_kev=plan.beam_kev, dt_factors=dt, **plan.fit)
```

`mcaElementsDtFactors(self, nums, ents, elements)` becomes `return fitlines.elements_dt_factors(ents, elements)`.

Two things to check by reading, not by guessing: (1) `self.mcaUnitName()` returns 'eV' or 'channels', the words the
window wrote before (it did: `u=self.mcaUnitName()`); (2) the window's old code computed the notices of the elements
plan after the centre notice and before the fit: the order above keeps it.

- [ ] **Step 10: Run the new tests, the before/after test and the window's MCA tests**

Run: `"$(git config lss.python)" -m pytest tests/test_fitlines.py tests/test_fitlines_window.py tests/test_gui_mca_fit_check.py tests/test_gui_mca_fit_recommended.py tests/test_gui_mca_elements.py tests/test_live_mca_lines.py tests/test_mca_run_width_words.py tests/test_gui_mca_results_pane.py tests/test_gui_workbook.py tests/test_procjob.py -q -n 4 -p no:cacheprovider`
Expected: all pass. A golden mismatch names the key (`default.messages[3]`, `recommended.rows[2][4]`): the move
changed something; fix the move, never the golden file.

- [ ] **Step 11: Commit**

```bash
git add lss_core/fitlines.py lss_core/procjob.py lss_core/experiment.py mainwindow.py tests/test_fitlines.py
git commit -m "Fit lines: its orchestration moved into lss_core.fitlines; the window calls it (#399)

The window's rows, command, recipe settings and notices are unchanged (tests/test_fitlines_window.py against the
files written before the move). procjob.start takes the caller's Progress; FluorescenceResult.take_lines is
fit_lines' second half, for a fit made in a process.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 2: The elements after the sum and the Fit check's numbers into `fitlines`

**Files:**
- Modify: `lss_core/fitlines.py` (append), `tests/test_fitlines.py` (append)
- Modify: `mainwindow.py`: `mcaElementsPoint` (about 2729), `mcaElementsRows`, `mcaElementsCommand`,
  `saveMcaElementsToWorkbook` (about 3140-3190), `mcaFitElementsAfterSum` (about 15642), `mcaCheckState` and
  `mcaPartnerFits` (about 16545-16650)
- Test: `tests/test_fitlines_window.py` (unchanged: `elements`, `elements_check`, `default_check` already pin these)

**Interfaces:**
- Consumes: Task 1's `fitlines.Plan`, `fitlines.FAILURES`, `fitlines.escape_key`, `procjob.start(..., progress=)`.
- Produces:
  - `fitlines.ELEMENTS_START` (a `%d` template), `ELEMENTS_STOPPED`, `ELEMENTS_DROPPED`, `ELEMENTS_RECOMMENDED`,
    `elements_failed_text(exc) -> str`
  - `fitlines.run_elements(spectra, data, options, both, progress=None) -> ElementsFit`
  - `fitlines.elements_rows(fit, frames, pars) -> (total, ElementsData or None, notice str)`
  - `fitlines.elements_command(command, d) -> str`, `fitlines.elements_item(d, scans, command) -> dict` (a workbook
    item with 'recipe')
  - `fitlines.elements_inputs(flu) -> ({element: [spectrum]}, {element: [f per point]}) or None`
  - `fitlines.elements_key(spec, scans, flu) -> dict`
  - `fitlines.elements_point(d, frame, series, strip) -> dict or None`
  - `fitlines.check_strip(lines_fit, default_escape) -> bool`
  - `fitlines.check_base(spectra, frames, qz, scans, k=1000.0, beam_kev=None, qc=None, strip=False) -> dict`
  - `fitlines.check_fits(st, each, j, rows, x_index, half_kev=0.3, partner_fits=None) -> dict`,
    `fitlines.check_x(st, rows, x_index) -> dict`, `fitlines.X_NAMES` ('frame', 'qz', 'energy'), `fitlines.X_LABELS`
  - `fitlines.partner_areas(spectra, pl, half, main_fwhm, main_kev, lines_fit, default_options) -> (areas, errors)
    or None`

- [ ] **Step 1: Write the failing core tests**

Append to `tests/test_fitlines.py`:

```python
def _elements(tmp_path):
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return spec, exp, scans, flu, pars


def test_elements_after_the_sum(tmp_path):
    from lss_core import mcaelements_store
    spec, exp, scans, flu, pars = _elements(tmp_path)
    spectra, dt = fitlines.elements_inputs(flu)
    assert sorted(spectra) == list(flu.elements['numbers']) and all(len(v) == len(pars) for v in spectra.values())
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    efit = fitlines.run_elements(spectra, p.data, fitlines.elements_options(p, dt), both)
    total, d, notice = fitlines.elements_rows(efit, list(range(len(pars))), pars)
    assert notice == '' and d is not None and list(d.frame) == [1, 2, 3]
    d.key = fitlines.elements_key(spec, scans, flu)
    item = fitlines.elements_item(d, scans, 'Flu Fit lines, scans=[1]')
    assert item['label'].startswith('Flu Fit lines, scans=[1] -- per-element fits of')
    assert item['recipe'].startswith('# per-element fits of') and item['settings']['key']['scans'] == scans
    arr, cols = mcaelements_store.long_rows(d)
    np.testing.assert_array_equal(item['data'], arr)


def test_elements_inputs_none_for_one_element(tmp_path):
    _exp, _scans, flu, _pars = _xf(tmp_path)
    assert fitlines.elements_inputs(flu) is None


def test_check_state_from_the_core(tmp_path):
    _exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, scans)
    strip = fitlines.check_strip(out.lines_fit, True)
    st = fitlines.check_base(p.data, list(range(len(pars))), [q[1] for q in out.rows], scans, beam_kev=None,
                             strip=strip)
    spectra = st['spectra']
    assert st['labels'][0] == '1 Qz=%.4f' % out.rows[0][1] and st['xlabel'] == 'Energy (eV)'
    st = fitlines.check_fits(st, out.each, out.j, out.rows, 1, 0.3,
                             lambda pl, half, fw, c: fitlines.partner_areas(p.data, pl, half, fw, c, out.lines_fit,
                                                                            fitlines.DEFAULT_OPTIONS))
    assert st['rows']['xname'] == 'qz' and len(st['rows']['net']) == len(pars)
    assert st['view'][0] < st['view'][1]
    fitlines.check_x(st, out.rows, 0)
    assert st['rows']['xname'] == 'frame' and list(st['rows']['x']) == [r[0] for r in out.rows]
    empty = fitlines.check_fits(fitlines.check_base(spectra, [0], [0.01], scans[:1]), None, None, [], 1)
    assert empty['partner_why'].startswith('run Fit lines')
```

Run: `"$(git config lss.python)" -m pytest tests/test_fitlines.py -q -n 4 -p no:cacheprovider`
Expected: the three new tests FAIL with `AttributeError: module 'lss_core.fitlines' has no attribute 'elements_inputs'`.

- [ ] **Step 2: Append the elements and the Fit check to `lss_core/fitlines.py`**

```python
# ---- the per-element fits after the sum (#570; the owner, 2026-12-10: "do the individual fits after the sum and sum
# fit results plotting")
ELEMENTS_START = ('Fit lines: the sum is fitted and drawn; now the %d elements (Stop fitting stops them; the sum '
                  'stays).')
ELEMENTS_STOPPED = 'Fit lines: the per-element fits were stopped; the sum is as it was fitted.'
ELEMENTS_DROPPED = ('Fit lines: the result rows changed while the elements were fitted (a sum, a merge or another '
                    'selection); the per-element fits are dropped. Fit lines again to make them.')
ELEMENTS_RECOMMENDED = ('Fit lines: the per-element fits are fitbench\'s method (lss_core.fitcore.elements); the sum '
                        'is the method chosen from the conditions, so the combined result and the sum differ in '
                        'method.')


def elements_failed_text(exc):
    return 'Fit lines: the per-element fits failed (%s) and are skipped; the sum is as it was fitted.' % exc


def run_elements(spectra, data, options, both, progress=None):
    """fitbench's per-element fits of ``spectra`` ({element: [spectrum per point]}) after the sum ``data``, from the
    sum's own result ``both`` (not fitted again), in a process of its own (procjob.fit_elements_job, as the window
    runs it). ``options``: elements_options(...). Returns the ElementsFit (lss_core.mcaelements_fit)."""
    task = procjob.start(procjob.fit_elements_job, (spectra, data, options), dict(sum_result=both),
                         label='Fit lines', progress=progress)
    return task.get()


def elements_rows(fit, frames, pars):
    """(the sum's fit, ElementsData or None, '' or what to say) from the per-element fit ``fit`` of the spectra
    ``frames`` (0-based) with header parameters ``pars``. The only place an ElementsFit is read: storage, exports
    and views read the ElementsData (lss_core.mcaelements_store)."""
    from . import mcaelements_store
    total = fit.total
    if getattr(fit, 'failed', None):      # fitbench's stage failed: the sum stands, the elements are skipped
        return total, None, ('Fit lines: fitbench\'s per-element fits failed (%s) and are skipped; the sum is as it '
                             'was fitted.' % fit.failed)
    energy = [p.get('Energy', 10.0) if isinstance(p, dict) else 10.0 for p in pars]
    data = mcaelements_store.build(fit, [n + 1 for n in frames], [p['Q'][2] for p in pars], energy)
    return total, data, ''


def elements_command(command, d):
    from . import mcaelements_store
    return '%s -- per-element fits of %s (method: %s)' % (command, mcaelements_store.elements_words(d), d.method)


def elements_item(d, scans, command):
    """The workbook item of the per-element result ``d`` (kind 'fluorescence elements', long form), with its recipe
    (a comment only: the sum's own recipe remakes the sum; the elements are made again by Fit lines)."""
    from . import mcaelements_store
    arr, cols = mcaelements_store.long_rows(d)
    settings = dict(method=d.method, elements=[int(e) for e in d.elements], command=str(command),
                    element_codes='the column element: 0 is the combined result, 1 to 7 the detector elements',
                    flag='0: a value, 1: none (the element is absent or no line was fitted)',
                    notes={str(e): list(v) for e, v in (d.notes or {}).items() if v},
                    sum_free=mcaelements_store.sum_free(d),        # the ratio's denominator, kept for a reopen
                    key=mcaelements_store.key_settings(d.key))     # what it is of: a reopened one is checked too
    recipe = ('# per-element fits of %s, method: %s. Not a script: the sum is the \'fluorescence\' result of the '
              'same scans, remade by its own recipe (channels=...); the elements are made again by Fit lines.'
              % (mcaelements_store.elements_words(d), d.method))
    return dict(scans=list(scans), data=arr, columns=cols, label=elements_command(command, d), settings=settings,
                recipe=recipe)


def elements_inputs(flu):
    """The per-element fits' inputs from a FluorescenceResult made with ``elements=True``: ({element: [its spectrum
    at each point]}, {element: [the Xspress3's dead-time factor f per point]}, 1.0 where the files give none), or
    None on a single-element file. The experiment layout's: the core normalised each element as the sum
    (Experiment.fluorescence(elements=True)); the window's series come from elements_series, its widgets' choices."""
    el = getattr(flu, 'elements', None)
    if not el:
        return None
    nums = [int(e) for e in el['numbers']]
    spectra = {e: [np.asarray(s, float) for s in el['spectra'][i]] for i, e in enumerate(nums)}
    f = el.get('dt_factors')
    P = len(flu.spectra)
    dt = {e: ([float(v) for v in np.asarray(f, float)[i]] if f is not None else [1.0] * P)
          for i, e in enumerate(nums)}
    return spectra, dt


def elements_key(spec, scans, flu):
    """The identity of a per-element result made of ``flu``'s spectra (mcaelements_store.make_key): the SPEC file,
    the scans, the elements, a digest of each point's sum."""
    from . import mcaelements_store
    return mcaelements_store.make_key(spec, sorted(int(s) for s in scans), list(flu.elements['numbers']),
                                      {n + 1: mcaelements_store.spectrum_digest(np.asarray(s, float))
                                       for n, s in enumerate(flu.spectra)})
```

Then `elements_point` from `mcaElementsPoint`, its part after the series is known:

```python
def elements_point(d, frame, series, strip=False):
    """What the Elements page shows of spectrum ``frame`` (0-based) of the per-element result ``d``: dict(series=
    {element: (x keV, y, sigma)}, each={element: I, dI, flag, centre_offset, summing_cost, result, words},
    combined={I, dI}, sum_result), or None where ``d`` has no point of it. ``series``: {element: that point's
    spectrum}; ``strip``: the escapes stripped, as Fit lines strips them."""
    hit = np.nonzero(np.isclose(d.frame, frame + 1))[0]
    if not len(hit):
        return None
    j = int(hit[0])
    if strip:               # as the sum's spectra are shown, the escapes stripped as Fit lines strips them
        series = {e: fluorescence.strip_escape(s) for e, s in series.items()}
    each = {e: {key: (g[key][j] if key != 'flag' else int(g[key][j]))
                for key in ('I', 'dI', 'flag', 'centre_offset', 'summing_cost')}
            for e, g in d.each.items() if e in series}
    for e, g in each.items():            # the fits themselves, kept in memory by Fit lines (None after a reopen)
        res = d.each[e].get('results')
        g['result'] = res[j] if res is not None and j < len(res) else None
        words = d.each[e].get('words')      # fitbench's words for this point (none after a reopen)
        g['words'] = list(words[j]) if words is not None and j < len(words) else []
    tot = getattr(d, 'total_results', None)
    return dict(series=series, each=each, combined=dict(I=d.combined_I[j], dI=d.combined_dI[j]),
                sum_result=tot[j] if tot is not None and j < len(tot) else None)
```

And the Fit check (from `mcaCheckState` and `mcaPartnerFits`):

```python
# ---- the Fit check's numbers (mcacheck; #354)
def check_strip(lines_fit, default_escape):
    """Whether the Fit check shows the spectra with the escapes stripped, as the fit saw them (#366): Fit lines'
    escape setting (``lines_fit``, or the options' ``default_escape`` before any fit), 'auto' as it ran."""
    lf = lines_fit or {}
    mode = escape_key(lf.get('strip_escapes', default_escape))
    return mode == 'strip' or (mode == 'auto' and not lf.get('escape_used', False))


def check_base(spectra, frames, qz, scans, k=1000.0, beam_kev=None, qc=None, strip=False):
    """The Fit check's state before any fit: the spectra (keV; ``strip``: the escapes stripped as the fit saw them,
    check_strip), their sum, a label per spectrum ('frame Qz=...'), the elastic and its escape marked
    (``beam_kev``), Qc. ``frames``: 0-based; ``k``: the axis's unit per keV (1: channels)."""
    from .fitcore import xrf_lines
    spectra = [fluorescence.strip_escape(np.asarray(d, float)) if strip else np.asarray(d, float) for d in spectra]
    e_kev = spectra[0][:, 0]
    same = all(len(d) == len(spectra[0]) for d in spectra)
    st = dict(k=k, xlabel='Energy (eV)' if k != 1.0 else 'Channel', e=e_kev,
              sum=np.sum([d[:, 1] for d in spectra], axis=0) if same else spectra[0][:, 1], spectra=spectra,
              labels=['%d Qz=%.4f' % (n + 1, q) for n, q in zip(frames, qz)], scans=list(scans), qz=list(qz),
              fits=[], windows=[], markers=[], qc=qc)
    if beam_kev:
        st['markers'] += [(beam_kev, 'elastic'), (xrf_lines.escape_kev(beam_kev), 'elastic esc')]
        st['markers'] = [m for m in st['markers'] if m[0] is not None]     # no escape below the Si K edge
    return st
```

`check_fits(st, each, j, rows, x_index, half_kev=0.3, partner_fits=None)` is `mcaCheckState`'s code from
`if not cur or not cur['each'] or cur['j'] is None:` to `return st`, with: `cur['each']`, `cur['j']` → `each`, `j`
(the early return when `not each or j is None`); `np.asarray(getattr(self,'mcaIntData',[]) or [], float)` →
`np.asarray(rows if rows is not None else [], float)`; `self.ui.mcaXAxisComboBox.currentIndex()` → `x_index`;
`len(nums)` → `len(st['spectra'])`; `spectra` → `st['spectra']`; the `half` line → `half = half_kev`; the
`net = ...` and `st['rows'] = dict(...)` statements → `net = ...` then `st['rows'] = dict(y=rows[:, 3], dy=rows[:, 4],
xeray=rows[:, 5], net=net)` and `check_x(st, rows, x_index)`;
`self.mcaPartnerFits(nums, spectra, pl, half, main.fwhm, main.centre)` →
`partner_fits(pl, half, main.fwhm, main.centre) if partner_fits is not None else None`.

and `check_x`, the x column of the result rows the page (c) draws against (display only):

```python
X_NAMES = ('frame', 'qz', 'energy')
X_LABELS = ('Frame', r'$Q_z$ $[\AA^{-1}]$', 'Energy (keV)')


def check_x(st, rows, x_index):
    """Put the x column ``x_index`` (0 frame, 1 Qz, 2 energy) of the result ``rows`` into ``st['rows']``: x, xname,
    xlabel (the MCA tab's x axis box). Nothing without rows."""
    if st.get('rows') is None:
        return st
    i = min(max(int(x_index), 0), 2)
    st['rows'].update(x=np.asarray(rows, float)[:, i], xname=X_NAMES[i], xlabel=X_LABELS[i])
    return st
```

`partner_areas(spectra, pl, half, main_fwhm, main_kev, lines_fit, default_options)` is `mcaPartnerFits`' code from
`o=lf.get('options') or self.mcaFitOptions` to the `out=(...)` assignment, with `lf = lines_fit or {}`,
`self.mcaFitOptions` → `default_options`, `[self.mcaKeV(n) for n in nums]` → `spectra`, no try/except (the window
catches), returning `out` (None when the fit gave no number). The cache stays in the window.

- [ ] **Step 3: The window calls them**

In `mainwindow.py`:
- `mcaElementsRows(self, fit, nums)`: `total, data, notice = fitlines.elements_rows(fit, nums, [self.mcaPar[n] for n
  in nums])`; `if notice: self.notify(notice, title='Fit lines')`; `return total, data`.
- `mcaElementsCommand(self)`: `return fitlines.elements_command(getattr(self, 'command', ''), self.mcaElementsData)`.
- `saveMcaElementsToWorkbook(self, scans, note='')`: `item = fitlines.elements_item(self.mcaElementsData, scans,
  getattr(self, 'command', ''))`; `return self.saveToWorkbook('fluorescence elements', [item],
  auto=getattr(self, 'autoSaving', False), note=note)`.
- `mcaFitElementsAfterSum`: its four texts become `fitlines.ELEMENTS_START % len(spectra)`,
  `fitlines.ELEMENTS_STOPPED`, `fitlines.elements_failed_text(e)`, `fitlines.ELEMENTS_DROPPED`,
  `fitlines.ELEMENTS_RECOMMENDED`; its `except` tuple becomes `(procjob.JobFailed,) + fitlines.FAILURES`. It keeps
  `runInBackground` (the status bar and its Stop).
- `mcaElementsPoint(self, n, strip=False)`: keep its first lines to the stale check, compute `series` as now (without
  the strip), then `return fitlines.elements_point(d, n, series, strip)`.
- `mcaCheckState(self, e=None)`: keep the meta-pages branch and the `live`/`cur`/`nums` lines, then:

```python
        lf=getattr(self,'mcaLinesFit',None) or {}
        strip=fitlines.check_strip(lf,self.mcaLineOptions().get('strip_escape',True))   # as the fit saw them (#366)
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except (ValueError,AttributeError):
            qc=None
        st=fitlines.check_base([self.mcaKeV(n) for n in nums],nums,[self.mcaPar[n]['Q'][2] for n in nums],
                               [getattr(self,'mcaScanOf',{}).get(n) for n in nums],k=self.mcaTabScale(),
                               beam_kev=self.mcaBeamEnergy()[0],qc=qc,strip=strip)
        spectra=st['spectra']
        on=self.mcaElementsViewOn()
        st.update(elements_at=(lambda i,nums=nums,strip=strip:self.mcaElementsPoint(nums[i],strip)) if on else None,
                  elements_stale=(lambda i,nums=nums:(self.mcaElementsStale(nums[i]) or '') if 0<=i<len(nums) else '')
                  if on else None,
                  method=self.mcaElementsMethodText(),b_element=getattr(self,'mcaCheckElement',None),nums=nums,
                  picked=self.mcaCheckPicked)
        if live:
            st.update(fits=live['fits'],live=True,partner_why='Fit lines is running')
            return st
        half=(e['half'].value() if e and e.get('half') is not None else 300.0)/1000.0
        return fitlines.check_fits(st,cur['each'] if cur else None,cur['j'] if cur else None,
                                   getattr(self,'mcaIntData',[]) or [],self.ui.mcaXAxisComboBox.currentIndex(),half,
                                   lambda pl,h,fw,c:self.mcaPartnerFits(nums,spectra,pl,h,fw,c))
```

- `mcaPartnerFits`: keep the cache lines; the fit becomes
  `out = fitlines.partner_areas([self.mcaKeV(n) for n in nums], pl, half, main_fwhm, main_kev, lf, self.mcaFitOptions)`
  inside `try: ... except fitlines.FAILURES: self.log.info('Fit check: the partner fit failed', exc_info=True)`.

- [ ] **Step 4: Run the core tests, the before/after test and the window's MCA tests**

Run: `"$(git config lss.python)" -m pytest tests/test_fitlines.py tests/test_fitlines_window.py tests/test_gui_mca_fit_check.py tests/test_gui_mca_fit_recommended.py tests/test_gui_mca_elements.py tests/test_live_mca_lines.py tests/test_gui_mca_results_pane.py tests/test_gui_workbook.py -q -n 4 -p no:cacheprovider`
Expected: all pass, the golden files unchanged (`git status` shows none of `tests/reference/fitlines_window/`).

- [ ] **Step 5: Commit**

```bash
git add lss_core/fitlines.py mainwindow.py tests/test_fitlines.py
git commit -m "Fit lines: the elements after the sum and the Fit check's numbers moved into lss_core.fitlines (#399)

The window's per-element rows, workbook item and Fit check are unchanged (tests/test_fitlines_window.py).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: EXAFS saved and remade: `Experiment.exafs`, its default box, the workbook kind 'exafs'

**Files:**
- Modify: `lss_core/exafs.py` (`_scan_edge`, about line 390; after `edge_line`, about line 524),
  `lss_core/experiment.py` (an `Experiment` method beside `fluorescence`), `lss_core/live.py:36-41` and `item_for`,
  `lss_core/workbook.py:97`, `docs/OUTPUT_DECISIONS.md` (one row)
- Create: `tests/test_fluo_core.py`

**Interfaces:**
- Consumes: `exafs.exafs`, `exafs.fitted`, `exafs.edge_line`, `exafs.COLUMNS`, `exafs.EDGE_TOLERANCE_KEV`,
  `exafs._scan_edge`'s parse.
- Produces:
  - `exafs.scan_start_kev(exp, scan) -> keV or None` (the parse `_scan_edge` used, made public; `_scan_edge` calls it)
  - `exafs.DEFAULT_BOX_HALF_KEV = 0.275`, `exafs.default_box(exp, scans, half_kev=DEFAULT_BOX_HALF_KEV) -> (lo, hi)`
    (raises ValueError with a sentence)
  - `exafs.script_line(scans, window, fitted=False, **kw) -> str` (a recipe)
  - `Experiment.exafs(scans, window=None, fitted=False, line_kev=None, **kw) -> ExafsResult`
  - `live.METHODS` gains 'exafs'; `live.KINDS['exafs'] = 'exafs'`; `workbook.KINDS` gains 'exafs'

- [ ] **Step 1: Write the failing tests**

Create `tests/test_fluo_core.py`:

```python
"""The core pieces of the experiment layout's Fluorescence (#399 part 2): Experiment.exafs and its default box, saved
and remade as the workbook kind 'exafs'; the fluorescence burn (burn.from_line, Experiment.burn_fluorescence) and its
routing ('burn-fluo'); compare.normalise_at. Synthetic data only: NX school has no MCA."""
import os

import numpy as np
import pytest

import synth
from lss_core import exafs as ex
from lss_core import live, workbook
from lss_core.experiment import Experiment


def _escan_run(tmp_path):
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['escan'])
    d = m.get('escan')                         # the DataSet (Manifest.run would evaluate its call)
    return Experiment(m.spec_path(d)), list(d.scans)


def _one_scan(tmp_path, command, name='e'):
    rows = np.column_stack([np.linspace(8.9, 9.1, 5), np.zeros(5), np.ones(5), np.full(5, 1e5)])
    return Experiment(synth.write_spec(str(tmp_path / name), [synth.spec_scan(1, name, ['en', 'L', 'Seconds', 'Monc'],
                                                                               rows, command=command, image=False)]))


def test_default_box_is_the_edge_line_plus_minus_0275(tmp_path):
    exp = _one_scan(tmp_path, 'escan 8.979 8.9 9.1 4 1')
    found = ex.edge_line(8.979)
    assert found is not None
    assert ex.scan_start_kev(exp, 1) == 8.979 and ex._scan_edge(exp, 1) == found[1]
    assert ex.default_box(exp, [1]) == pytest.approx((found[2] - 0.275, found[2] + 0.275))
    assert ex.DEFAULT_BOX_HALF_KEV == 0.275


def test_default_box_refuses_without_an_edge(tmp_path):
    assert ex.edge_line(4.5) is None                  # no K or L3 edge of the table within 0.06 keV of 4.5 keV
    exp = _one_scan(tmp_path, 'escan 4.5 4.4 4.6 4 1', 'a')
    with pytest.raises(ValueError, match='no edge of the table within .* of 4.5 keV: give window='):
        ex.default_box(exp, [1])
    exp = _one_scan(tmp_path, 'ascan ih 0 0 4 1', 'b')   # no start energy to read
    assert ex.scan_start_kev(exp, 1) is None and ex._scan_edge(exp, 1) is None
    with pytest.raises(ValueError, match='no start energy.*give window='):
        ex.default_box(exp, [1])


def test_experiment_exafs_equals_the_module_call(tmp_path):
    exp, scans = _escan_run(tmp_path)
    a = exp.exafs(scans, window=(4.8, 5.2), absorbers='point', errors='legacy')
    b = ex.exafs(exp, scans, (4.8, 5.2), absorbers='point', errors='legacy')
    np.testing.assert_array_equal(a.rows, b.rows)


def test_exafs_saved_and_remade(tmp_path):
    exp, scans = _escan_run(tmp_path)
    recipe = ex.script_line(scans, (4.8, 5.2), absorbers='point', errors='legacy')
    assert recipe.startswith('res = exp.exafs([')
    call, res, used, _pts = live.remake(recipe, scans, exp)
    np.testing.assert_array_equal(res.rows, exp.exafs(scans, window=(4.8, 5.2), absorbers='point',
                                                      errors='legacy').rows)
    kind, items = live.item_for(call, res, used)
    assert kind == 'exafs' and 'exafs' in workbook.KINDS
    assert items[0]['columns'] == list(ex.COLUMNS)
    wb = workbook.Workbook(str(tmp_path / 'wb.xlsx'))
    rid = wb.add_result(kind, recipe=recipe, origin='auto', **items[0])
    wb.save()
    assert rid
```

Run: `"$(git config lss.python)" -m pytest tests/test_fluo_core.py -q -n 4 -p no:cacheprovider`
Expected: FAIL, `AttributeError: module 'lss_core.exafs' has no attribute 'scan_start_kev'` (and `default_box`,
`exafs` of `Experiment`, `script_line`).

- [ ] **Step 2: `exafs.default_box` and `exafs.script_line`**

In `lss_core/exafs.py`, make the start-energy parse of `_scan_edge` public (moved, not copied; `_scan_edge` keeps
its name, `tests/test_real_exafs_monc.py` calls it):

```python
def scan_start_kev(exp, scan):
    """The scan's start energy (keV), its command's first argument (an ``escan``'s), or None: the one parse of it
    (``_scan_edge``, ``default_box``)."""
    try:
        return float(exp.scans[scan].command.split()[1])
    except (AttributeError, IndexError, KeyError, ValueError):
        return None


def _scan_edge(exp, scan):
    """The K or L3 edge (keV) nearest the scan's first energy (an ``escan``'s first argument), or None."""
    e0 = scan_start_kev(exp, scan)
    r = None if e0 is None else edge_line(e0)
    return None if r is None else r[1]
```

and, after `edge_line`:

```python
DEFAULT_BOX_HALF_KEV = 0.275    # keV: the box around the edge's line (tests/tools/exafs_batch.py's --half, #531)


def default_box(exp, scans, half_kev=DEFAULT_BOX_HALF_KEV):
    """(lo, hi) keV: the summing box ``exafs`` uses when none is given (the experiment layout, #399): the line of the
    edge nearest the first scan's start energy (``scan_start_kev``; ``edge_line``) ± ``half_kev``, as the batch tool
    chooses it. Raises ValueError, saying to give window=, for a scan with no start energy to read or an energy with
    no edge of the table within EDGE_TOLERANCE_KEV."""
    n = sorted(int(s) for s in scans)[0]
    e0 = scan_start_kev(exp, n)
    if e0 is None:
        raise ValueError('scan %d has no start energy (an escan\'s first number): give window=(lo, hi) keV' % n)
    found = edge_line(e0)
    if found is None:
        raise ValueError('no edge of the table within %g keV of %g keV: give window=(lo, hi) keV'
                         % (EDGE_TOLERANCE_KEV, e0))
    line = float(found[2])
    return (line - half_kev, line + half_kev)


def script_line(scans, window, fitted=False, **kw):
    """The recipe (lss_core.live) of ``Experiment.exafs(scans, window, fitted, **kw)``: errors= always written (a
    recipe without it would be remade with another default)."""
    from .errors import as_model, script_kw
    kw = dict(kw)
    errors = script_kw(as_model(kw.pop('errors', None)))
    words = ['window=(%r, %r)' % (float(window[0]), float(window[1])), 'fitted=%r' % bool(fitted)]
    words += ['%s=%r' % (k, kw[k]) for k in sorted(kw) if kw[k] is not None]
    words.append(errors)
    return 'res = exp.exafs(%r, %s)\n' % (sorted(int(s) for s in scans), ', '.join(words))
```

- [ ] **Step 3: `Experiment.exafs`**

In `lss_core/experiment.py`, after `Experiment.fluorescence`:

```python
    def exafs(self, scans, window=None, fitted=False, line_kev=None, **kw):
        """The EXAFS curve of energy scans ``scans`` (lss_core.exafs; a recipe method, #399): the line's counts
        summed over ``window`` (keV; None: ``exafs.default_box``, the edge's line ± 0.275 keV) per point, or, with
        ``fitted``, each point's line fitted (``exafs.fitted``, ``line_kev`` its energy). ``kw``: those functions'
        keywords (channels, monitor, monitor_gain, absorbers, absfac, errors, ...). Returns the ExafsResult."""
        from . import exafs as exafsmod
        scans = sorted(int(s) for s in scans)
        if window is None:
            window = exafsmod.default_box(self, scans)
        if fitted:
            return exafsmod.fitted(self, scans, tuple(window), line_kev=line_kev, **kw)
        return exafsmod.exafs(self, scans, tuple(window), **kw)
```

- [ ] **Step 4: The recipe method and the workbook kind**

In `lss_core/live.py`: `METHODS = ('reflectivity', 'fluorescence', 'gid', 'burn', 'cut', 'curve', 'exafs')`;
`KINDS['exafs'] = 'exafs'` (add it to the dict literal). In `item_for`, before the `if call.method == 'gid':` branch:

```python
    if call.method == 'exafs':
        from .exafs import COLUMNS
        return kind, [dict(scans=list(scans), data=np.asarray(res.rows, float), columns=list(COLUMNS),
                           label=label or 'EXAFS')]
```

In `lss_core/workbook.py:97`, add `'exafs'` to `KINDS` after `'fluorescence elements'`, and a comment line
`#  'exafs': an EXAFS curve, energy_eV, I0, IF, mu, mu_err (lss_core.exafs, #399)`.

- [ ] **Step 5: Run the tests**

Run: `"$(git config lss.python)" -m pytest tests/test_fluo_core.py tests/test_exafs.py tests/test_live.py tests/test_workbook.py -q -n 4 -p no:cacheprovider`
Expected: all pass. (If `tests/test_live.py` or `tests/test_workbook.py` pin `METHODS` or `KINDS` as a whole tuple,
that pin is an "as coded" characterisation: extend it with 'exafs' in this commit and say so in the message.)

- [ ] **Step 6: Trail**

`docs/OUTPUT_DECISIONS.md`, the Defaults table, after its last row (before "## Changes of output"):

```markdown
| EXAFS default box (#399) | the line of the edge nearest the escan's start energy ± 0.275 keV (`exafs.default_box`) | `Experiment.exafs(scans)` without `window=`, and the experiment layout's EXAFS with Box empty, sum the line's counts over this box; before: `window` was required (no output) | the batch tool's box (`tests/tools/exafs_batch.py --half 0.275`, #531), used on the owner's real EXAFS scans | A (the batch tool's choice; the private test of #399 exercises it, it does not judge it) | `lss_core/exafs.py`; `tests/test_fluo_core.py` | 2026-12-10 |
```

- [ ] **Step 7: Commit**

```bash
git add lss_core/exafs.py lss_core/experiment.py lss_core/live.py lss_core/workbook.py tests/test_fluo_core.py \
  docs/OUTPUT_DECISIONS.md
git commit -m "EXAFS: Experiment.exafs with its default box, saved and remade as the workbook kind 'exafs' (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 4: The fluorescence burn and its routing

**Files:**
- Create: `tests/synthetic/mca_burn.py`
- Modify: `lss_core/burn.py` (`QUANTITIES`, `UNITS`, new `from_line`, `fluorescence_script`),
  `lss_core/experiment.py` (`Experiment.burn_fluorescence`), `lss_core/live.py` (`METHODS`, `KINDS`, `item_for`),
  `lss_core/series.py` (new `burn_kind`; `KINDS` unchanged), `expgui/window.py:85-106` (`session_from_spec`),
  `docs/SYNTHETIC_DATA.md` (one line), `docs/OUTPUT_DECISIONS.md` (two rows)
- Test: `tests/test_fluo_core.py` (append)

**Interfaces:**
- Consumes: `dynamics.run`, `burn.analyse`, `burn.BurnResult`, `display.kind_of`, `Scan.detectors`.
- Produces:
  - `burn.QUANTITIES['fluorescence'] == ('intensity',)`, `burn.UNITS['fluorescence'] == {'intensity': 'Line
    intensity / Monc'}` (`burn.plot`'s axis label: it reads `UNITS[res.kind]`)
  - `burn.from_line(dyn, threshold=0.05, confidence=0.95, models=None, seconds=None) -> BurnResult` (kind
    'fluorescence')
  - `burn.fluorescence_script(scans, **kw) -> str`
  - `Experiment.burn_fluorescence(scans, window=None, options=None, channels=None, monitor='Monc', errors=None,
    threshold=0.05, confidence=0.95, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True)
    -> BurnResult` with `.dynamics` (the DynamicsResult)
  - `series.burn_kind(detectors, dth_deg) -> 'burn-fluo' | 'burn-gid' | 'burn-ref'` (routed kinds, like
    'burn-ref' and 'burn-gid' outside `series.KINDS`)
  - `synthetic.mca_burn.write(root, npts=8, decay=0.0, ctime=2.0, seed=0, name='burnfluo') -> (spec, truth)`,
    `mca_burn.LINE_KEV`, `mca_burn.CHANNELS`

- [ ] **Step 1: The synthetic burn scan**

Create `tests/synthetic/mca_burn.py`:

```python
"""A fluorescence burn scan (#399, the experiment layout's Fluorescence › Dynamics): 'ascan ih 0 0 N-1 ctime' with
the Vortex alone, one MCA spectrum per point in the real per-point layout (synthetic.interleaved), a Gaussian line at
LINE_KEV whose area falls as exp(-decay t) (t: each spectrum's middle, s from the first one's start) over a flat
background. Known truth: the area per spectrum."""
import os

import numpy as np

from synthetic import interleaved as il

LINE_KEV = 6.40
CHANNELS = 2048             # 0 to 10.24 keV at interleaved.CALIB's 5 eV a channel: the line and its window inside
SIGMA_CH = 6.0              # the line's σ, channels
BACKGROUND = 20.0           # counts per channel
AREA0 = 5e4                 # the line's counts at t = 0


def write(root, npts=8, decay=0.0, ctime=2.0, seed=0, name='burnfluo'):
    """Write the SPEC file and vortex/ into ``root``; returns (spec path, dict(t_mid, area, line_kev))."""
    rng = np.random.default_rng(seed)
    root = str(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    chan = int(round(LINE_KEV / il.CALIB[1]))
    ch = np.arange(CHANNELS)
    assert il.CALIB[0] == 0.0 and il.CALIB[2] == 0.0 and chan + 10 * SIGMA_CH < CHANNELS   # the line on the array
    epochs = [il.T0_EPOCH + 10.0 + ctime * j for j in range(npts)]
    t_mid = np.array(epochs) - epochs[0] + ctime / 2
    area = AREA0 * np.exp(-decay * t_mid)
    spectra = [rng.poisson(BACKGROUND + a * np.exp(-0.5 * ((ch - chan) / SIGMA_CH) ** 2)
                           / (SIGMA_CH * np.sqrt(2 * np.pi))).astype(float) for a in area]
    mon = np.full(npts, 100000)
    mca = '%s_1_mca' % name
    il.mca_file(os.path.join(root, 'vortex', mca), name, 1, epochs, spectra, ctime, mon)
    columns = ['ih', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Vortex']
    rows = [[0.0, 0, 0, 0.016, epochs[j] - il.T0_EPOCH, ctime, mon[j], spectra[j].sum()] for j in range(npts)]
    text = il.file_header(name, il.T0_EPOCH)
    text += il.scan_text(1, 'ascan ih 0 0 %d %g' % (npts - 1, ctime), epochs[0], ctime,
                         {m: 0.0 for m in il.MOTORS}, columns, rows, mca=mca)
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(text)
    return spec, dict(t_mid=t_mid, area=area, line_kev=LINE_KEV)
```

Add to `docs/SYNTHETIC_DATA.md`, in its list of generators, the line: `` `tests/synthetic/mca_burn.py` — a
fluorescence burn scan (ascan ih, Vortex alone), the line's area falling as exp(-decay t); for the experiment layout's
Fluorescence › Dynamics (#399). ``

- [ ] **Step 2: Write the failing tests**

Append to `tests/test_fluo_core.py`:

```python
def test_mca_burn_routed_to_fluorescence(tmp_path):
    from synthetic import mca_burn
    from expgui.window import session_from_spec
    from lss_core import series
    spec, _truth = mca_burn.write(tmp_path / 'b')
    kinds = [k for _l, _s, k in session_from_spec(spec)]
    assert kinds == ['burn-fluo']
    assert series.burn_kind(('Vortex',), 0.0) == 'burn-fluo'
    assert series.burn_kind(('Pilatus', 'Vortex'), 5.0) == 'burn-gid'
    assert series.burn_kind(('Pilatus',), 0.0) == 'burn-ref'


def test_from_line_finds_a_falling_line(tmp_path):
    from synthetic import mca_burn
    from lss_core import burn, dynamics
    from lss_core.fitcore import peaks
    spec, truth = mca_burn.write(tmp_path / 'b', npts=10, decay=0.01)
    exp = Experiment(spec)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(6.0, 6.8))
    dyn = dynamics.run(exp, [1], mca_options=o)
    res = burn.from_line(dyn)
    assert res.kind == 'fluorescence' and list(res.values) == ['intensity']
    np.testing.assert_allclose(res.t, np.asarray(dyn.t_mca, float) * 60.0)
    assert res.trends['intensity'].best != 'constant'          # a 10 %/10 s fall is seen
    from matplotlib.figure import Figure
    burn.plot(res, Figure())                                     # its axis label: burn.UNITS['fluorescence']
    b = exp.burn_fluorescence([1], window=(6.0, 6.8))
    np.testing.assert_allclose(b.values['intensity'][0], res.values['intensity'][0], rtol=1e-12)
    assert b.dynamics is not None
    np.testing.assert_allclose(b.seconds, np.full(len(b.t), 2.0))   # each spectrum's own count time (#@CTIME)


def test_mca_burn_line_is_inside_its_spectra(tmp_path):
    from synthetic import mca_burn
    spec, truth = mca_burn.write(tmp_path / 'b', npts=3)
    exp = Experiment(spec)
    _s, _n, d, par = next(iter(exp.spectra([1])))
    e = np.asarray(exp.fluorescence([1]).spectra[0], float)[:, 0]
    assert e.min() < 6.0 and e.max() > 6.8 and len(d['Vortex']) == mca_burn.CHANNELS


def test_from_line_needs_three_spectra(tmp_path):
    from synthetic import mca_burn
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=3)
    exp = Experiment(spec)
    from lss_core import burn, dynamics
    dyn = dynamics.run(exp, [1], mca_options=None)
    dyn.line = (np.array([1.0, np.nan, 2.0]), np.array([0.1, 0.1, 0.1]))
    with pytest.raises(ValueError, match='3 spectra'):
        burn.from_line(dyn)


def test_fluorescence_burn_saved_and_remade(tmp_path):
    from synthetic import mca_burn
    from lss_core import burn
    spec, _truth = mca_burn.write(tmp_path / 'b', npts=8)
    exp = Experiment(spec)
    recipe = burn.fluorescence_script([1], window=(6.0, 6.8), errors=None)
    assert recipe.startswith('res = exp.burn_fluorescence([1], window=(6.0, 6.8)')
    call, res, used, _pts = live.remake(recipe, [1], exp)
    kind, items = live.item_for(call, res, used)
    assert kind == 'burn test' and items[0]['scans'] == [1] and items[0]['columns'][0] == 'time_s'
    np.testing.assert_allclose(res.values['intensity'][0],
                               exp.burn_fluorescence([1], window=(6.0, 6.8)).values['intensity'][0], rtol=1e-12)
```

Run: `"$(git config lss.python)" -m pytest tests/test_fluo_core.py -q -n 4 -p no:cacheprovider`
Expected: the five new tests FAIL (`AttributeError: module 'lss_core.series' has no attribute 'burn_kind'` and the
like).

- [ ] **Step 3: `burn.from_line` and `burn.fluorescence_script`**

In `lss_core/burn.py`: `QUANTITIES = {'reflectivity': ('intensity',), 'gid': ('intensity', 'centre', 'fwhm'),
'fluorescence': ('intensity',)}`; `UNITS` (about line 935) gains `'fluorescence': {'intensity': 'Line intensity /
Monc'}` (the fitted line's area per monitor count, Fit lines' I column; `plot` reads `UNITS[res.kind]`); after
`analyse`:

```python
def from_line(dyn, threshold=0.05, confidence=0.95, models=None, seconds=None):
    """A fluorescence burn test (#399, the experiment layout's Fluorescence › Dynamics): the fitted line of a run's
    MCA spectra against time (``dyn``, lss_core.dynamics.run's DynamicsResult), analysed as every burn test is
    (``analyse``, errors 'given': the line's own errors). t: each spectrum's middle in seconds from the first one's
    start (``dyn.t_mca`` × 60). A spectrum whose line has no finite value or error is left out, and a note says
    how many. ``seconds``: each spectrum's count time (``duration``), or None. Raises ValueError without a line or
    with fewer than 3 spectra that have one."""
    if dyn.line is None or dyn.t_mca is None or not len(dyn.t_mca):
        raise ValueError("no line was fitted in the spectra: give the line's window")
    t = np.asarray(dyn.t_mca, float) * 60.0
    y, s = (np.asarray(v, float) for v in dyn.line)
    ok = np.isfinite(t) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    notes = list(dyn.notes)
    if not ok.all():
        notes.append('%d of %d spectra left out: their line has no finite value or error' % (int((~ok).sum()), len(ok)))
    if ok.sum() < 3:
        raise ValueError('a burn test needs 3 spectra with a line; %d have one' % int(ok.sum()))
    values = {'intensity': (y[ok], s[ok])}
    tr = analyse(t[ok], values, models=trends.MODELS if models is None else models, threshold=threshold,
                 confidence=confidence, errors='given')
    points = [int(p) for (_scan, p), keep in zip(dyn.spectra, ok) if keep]
    return BurnResult(scan=int(dyn.mca_scans[0]), kind='fluorescence', t=t[ok], time='clock', points=points,
                      values=values, trends=tr, notes=notes, threshold=threshold,
                      seconds=None if seconds is None else np.asarray(seconds, float)[ok],
                      limit_quantities=('intensity',))


def fluorescence_script(scans, **kw):
    """The recipe (lss_core.live) of ``Experiment.burn_fluorescence(scans, **kw)``: errors= always written; an
    ``options`` FitOptions written as peaks.FitOptions(...)."""
    from .errors import as_model, script_kw
    kw = dict(kw)
    errors = script_kw(as_model(kw.pop('errors', None)))
    head = 'from lss_core.fitcore import peaks\n' if kw.get('options') is not None else ''
    words = []
    for k in sorted(kw):
        v = kw[k]
        if v is None:
            continue
        if k == 'window':
            words.insert(0, 'window=(%r, %r)' % (float(v[0]), float(v[1])))
        elif k == 'options':
            words.append('options=peaks.%r' % (v,))
        else:
            words.append('%s=%r' % (k, v))
    words.append(errors)
    return '%sres = exp.burn_fluorescence(%r, %s)\n' % (head, sorted(int(s) for s in scans), ', '.join(words))
```

- [ ] **Step 4: `Experiment.burn_fluorescence`**

In `lss_core/experiment.py`, after `Experiment.burn`:

```python
    def burn_fluorescence(self, scans, window=None, options=None, channels=None, monitor='Monc', errors=None,
                          threshold=0.05, confidence=0.95, poisson=True, detector_width=None, noise_kev=0.12,
                          strip_escapes=True):
        """A fluorescence burn test (#399; a recipe method): the line of the MCA spectra of ``scans`` against time
        (lss_core.dynamics.run, Fit lines on each spectrum) analysed as every burn test is (burn.from_line,
        burn.analyse with this method's ``threshold`` and ``confidence``, those of ``burn``). ``window``: the line's
        range (keV), with ``options`` (peaks.FitOptions; default: a quadratic background, one peak) or alone; neither:
        the strongest line (dynamics' own choice, said in the notes). ``poisson`` ... ``strip_escapes``: Fit lines'
        keywords. Returns the BurnResult, its DynamicsResult as ``dynamics``."""
        import dataclasses
        from . import burn as burnmod
        from . import dynamics as dynmod
        from .fitcore import peaks
        scans = sorted(int(s) for s in ([scans] if np.ndim(scans) == 0 else scans))
        opts = options
        if window is not None:
            opts = dataclasses.replace(opts or peaks.FitOptions(background='quadratic', n_peaks=1),
                                       x_range=(float(window[0]), float(window[1])))
        dyn = dynmod.run(self, scans, mca_options=opts, channels=channels, monitor=monitor, errors=errors,
                         line_kw=dict(poisson=poisson, detector_width=detector_width, noise_kev=noise_kev,
                                      strip_escapes=strip_escapes))
        # each spectrum's count time from its own header (#@CTIME, Par 'Time'[1], as dynamics' dose reads it): keyed
        # by (scan, spectrum number), the 1-based numbers dyn.spectra holds; a getandsave_mca scan has no columns
        times = {(int(s), int(n)): (par.get('Time') or [None, None])[1] for s, n, _d, par in self.spectra(scans, channels)}
        try:
            seconds = [float(times[(int(s), int(n))]) for s, n in dyn.spectra]
        except (KeyError, TypeError, ValueError):
            seconds = None
        res = burnmod.from_line(dyn, threshold=threshold, confidence=confidence, seconds=seconds)
        res.dynamics = dyn
        return res
```

- [ ] **Step 5: The recipe method**

In `lss_core/live.py`: `METHODS` gains `'burn_fluorescence'` (after 'exafs'); `KINDS['burn_fluorescence'] = 'burn
test'`. It is a list method (not in `ONE_SCAN`): `remake`'s default branch calls
`exp.burn_fluorescence(used, *args[1:], **kw)`. In `item_for`, before the last (default) branch:

```python
    if call.method == 'burn_fluorescence':
        cols, arr = res.data(('intensity',))
        return kind, [dict(scans=list(scans), data=arr, columns=cols, label=label or 'fluorescence burn',
                           trends=list(res.trends.items()), time_axis=res.time)]
```

- [ ] **Step 6: `series.burn_kind` and the window's routing**

In `lss_core/series.py`, after `is_burn`:

```python
def burn_kind(detectors, dth_deg):
    """The routed kind of a burn scan (#399): 'burn-fluo' when its detectors are the Vortex without the Pilatus (an
    MCA burn: the fluorescence line against time, Fluorescence › Dynamics), else lss_core.display.kind_of('burn',
    dth_deg) ('burn-gid' above 2° Det_Th, else 'burn-ref')."""
    from . import display
    dets = tuple(detectors or ())
    if 'Vortex' in dets and 'Pilatus' not in dets:
        return 'burn-fluo'
    return display.kind_of('burn', dth_deg)
```

In `expgui/window.py`, `session_from_spec`: replace `kind = display.kind_of('burn', dth)` by
`kind = sermod.burn_kind(exp.scans[scans[0]].detectors, dth)`, drop the now unused `from lss_core import display`,
and change the docstring's second sentence to "a burn is routed by its detectors and detector angle
(``lss_core.series.burn_kind``: the Vortex alone to Fluorescence › Dynamics, else GID above 2° Det_Th)".

- [ ] **Step 7: Run the tests**

Run: `"$(git config lss.python)" -m pytest tests/test_fluo_core.py tests/test_burn.py tests/test_dynamics.py tests/test_series.py tests/test_display.py tests/test_live.py tests/test_expgui_window.py -q -n 4 -p no:cacheprovider`
Expected: all pass (NX's burns stay 'burn-gid' in `test_expgui_window.py`: their scans have the Pilatus).

- [ ] **Step 8: Trail**

`docs/OUTPUT_DECISIONS.md`, the Defaults table, after the EXAFS row of Task 3:

```markdown
| Fluorescence burn test (#399) | the line of each spectrum (Fit lines, `dynamics.run`) against the middle of its exposure, `burn.analyse` with errors 'given', threshold 0.05, confidence 0.95; spectra without a finite line left out; plotted as "Line intensity / Monc" (`burn.UNITS['fluorescence']`) | a new output: a 'burn test' item of kind 'fluorescence' (`Experiment.burn_fluorescence`); before: none | the burn test's own defaults (`Experiment.burn`), no new threshold (the owner, 2026-12-10: no verdict not given) | A | `lss_core/burn.py` `from_line`, `UNITS`; `tests/test_fluo_core.py` | 2026-12-10 |
| MCA burn routing (#399) | a burn scan of the Vortex without the Pilatus is routed 'burn-fluo' (Fluorescence › Dynamics) | the experiment layout's Data dock lists such a burn under Fluorescence; before: under GID or Reflectivity by its Det_Th | the line against time is the fluorescence burn's quantity | A | `lss_core/series.py` `burn_kind`; `tests/test_fluo_core.py` | 2026-12-10 |
```

- [ ] **Step 9: Commit**

```bash
git add tests/synthetic/mca_burn.py docs/SYNTHETIC_DATA.md lss_core/burn.py lss_core/experiment.py lss_core/live.py \
  lss_core/series.py expgui/window.py tests/test_fluo_core.py docs/OUTPUT_DECISIONS.md
git commit -m "Burn: the fluorescence burn test (burn.from_line, Experiment.burn_fluorescence), routed as 'burn-fluo' (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 5: Base's Stop, the Fluorescence model and its Raw data page

**Files:**
- Modify: `expgui/base.py` (`ExperimentModel`: `PROGRESS`, `job_progress`, `stop`, `reduce`, `_reduced`, `open`,
  `select`)
- Create: `expgui/fluo.py`, `tests/test_expgui_fluo.py`
- Modify: `expgui/window.py` (`EXPERIMENT_MODULES`, module docstring lines 17-22), `expgui/layout.py` (docstring line
  ~16), `tests/test_expgui_base.py` (append), `tests/test_expgui_align.py:376` (one "as coded" sentence: the
  functional experiments now include Fluorescence; the one exception the Global Constraints name),
  `docs/MANUAL_NOTES.md` (the Fluorescence bullet: Input and Raw data)

**Interfaces:**
- Consumes: Tasks 1-3: `fitlines.plan`, `run`, `outcome`, `check_base`, `check_fits`, `check_strip`, `check_x`,
  `partner_areas`, `elements_inputs`, `run_elements`, `elements_options`, `elements_rows`, `elements_key`,
  `elements_item`, `elements_point`, `ELEMENTS_START`, `ELEMENTS_STOPPED`, `ELEMENTS_RECOMMENDED`,
  `elements_failed_text`, `fluorescence_recipe`, `RECIPE_KEYS`, `FIT_LINES_KEYS`, `FAILURES`, `STOPPED`,
  `DEFAULT_OPTIONS`, `line_options`, `poisson`, `options_from_saved`, `beam_energy`, `failure_text`;
  `FluorescenceResult.take_lines`; `Experiment.exafs`, `exafs.default_box`, `exafs.script_line`;
  `experiment.width_check`; `lss_core.mcameta.element_checks`; `dynamics.classify`.
- Produces:
  - `base.ExperimentModel.PROGRESS` (class flag), `.job_progress`, `.stop() -> bool`; with `PROGRESS`, `job(exp,
    scans, settings, progress=p)`
  - `expgui.fluo`: `KINDS`, `MCA`, `DEFAULTS`, `DISPLAY_ONLY`, `X_KEYS`, `WAIT_RANGE`, `parse_range(text) -> (lo,
    hi)`, `mode_of(exp, scans) -> 'xfntr' | 'exafs'`, `fluo_kwargs(st) -> dict`, `FluoResult`, `FitFailed`,
    `fluo_job(exp, scans, st, progress=None) -> FluoResult`, `mca_series(exp, routed=()) -> [dict]`, `FluoModel`
    (`change(**kw)`, `items(st=None) -> [(kind, item)]`, `save(auto=False, note='', settings=None)`, `export(stem)
    -> [paths]`, `settingsChanged`), `provenance(model) -> str`, `status_text(model) -> str`, `RAW_SHOWN`,
    `facts_text(r) -> str`, `SeriesBox`, `RawPage` (objectName 'fluoRawPage'; `series`, `element`, `log`, `panel`,
    `facts`, `status`; `shown`, `markers`), `PAGES`, `Model`
  - `FluoResult` fields: `mode`, `scans`, `flu`, `pars`, `ids`, `monc`, `beam`, `plan`, `outcome`, `check`,
    `check_rows` ({x key: the Fit check's rows against it}), `check_strip`, `elements`, `element_spectra`,
    `element_points` (per spectrum, `fitlines.elements_point`'s), `meta` (`lss_core.mcameta.element_checks`'),
    `exafs`, `exafs_window`, `notices`, `waiting`, `recipe`

- [ ] **Step 1: Write the failing base tests**

Append to `tests/test_expgui_base.py`:

```python
class _Slow(B.ExperimentModel):
    """A PROGRESS model whose job on scan 1 runs until it is stopped, and on any other scan returns at once."""
    NAME = 'toy'
    PROGRESS = True

    def job(self, exp, scans, settings, progress=None):
        if list(scans) == [1]:
            for _ in range(6000):
                progress.check()
                time.sleep(0.005)
        return 'done %s' % list(scans)


def _toy_spec(tmp_path):
    import synth
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'toy')
    return spec


def test_a_progress_model_stops_at_once(qapp, recorder, tmp_path):
    from lss_core import progress as progressmod
    m = _Slow()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce() and m.running and m.job_progress is not None
    assert m.stop()
    t0 = time.time()
    while m.running and time.time() - t0 < 20:
        qapp.processEvents()
        B.wait_workers(100)
    assert not m.running and m.result is None and isinstance(m.error, progressmod.Cancelled)
    assert not m.ensure()                       # a stopped run stays stopped until asked again
    assert not m.stop() and recorder.exceptions == []


def test_a_new_series_stops_the_run_it_would_drop(qapp, recorder, tmp_path):
    m = _Slow()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce()
    m.select([2])                               # stops the run of scan 1
    assert m.ensure()                           # queued behind the stopped one
    t0 = time.time()
    while (m.running or m.result is None) and time.time() - t0 < 20:
        qapp.processEvents()
        B.wait_workers(100)
    assert m.result == 'done [2]' and m.error is None and recorder.exceptions == []


def test_a_model_without_progress_is_called_as_before(qapp, recorder, tmp_path):
    class Plain(B.ExperimentModel):
        NAME = 'plain'

        def job(self, exp, scans, settings):
            return 'plain'
    m = Plain()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce() and m.job_progress is None and not m.stop()
    B.wait_workers()
    qapp.processEvents()
    assert m.result == 'plain' and recorder.exceptions == []
```

(`tests/test_expgui_base.py` imports `time` and `from expgui import base as B` at its top already: the appended
tests use `B.`, never `base.`.)

Run: `"$(git config lss.python)" -m pytest tests/test_expgui_base.py -q -n 4 -p no:cacheprovider`
Expected: the three new tests FAIL (`AttributeError: ... 'job_progress'`).

- [ ] **Step 2: Base's `PROGRESS` and `stop`**

In `expgui/base.py`, `ExperimentModel`: add after `REDUCE_ON_CHOOSE`:

```python
    PROGRESS = False                      # True: job(..., progress=p) gets an lss_core.progress.Progress; stop() ends it
```

in `__init__`, after `self.pending = False`: `self.job_progress = None         # the Progress of the run in flight
(PROGRESS models)`; at the start of `open` (before anything else): `self.stop()          # a run whose result would
be dropped: ended now (PROGRESS models)`; at the start of `select`: `if sorted(int(n) for n in scans) != self.scans:
self.stop()          # another series: the run in flight would be dropped (the same one again keeps running)`; in
`reduce`, replace the line
`w = Worker(lambda: self.job(exp, scans, st))` by:

```python
        p = None
        if self.PROGRESS:
            from lss_core import progress as progressmod
            p = progressmod.Progress(self.busy_text(scans, st), track=False)
        self.job_progress = p
        w = Worker((lambda: self.job(exp, scans, st, progress=p)) if p is not None else
                   (lambda: self.job(exp, scans, st)))
```

in `_reduced`, first line: `self.running, self.running_for, self.job_progress = False, None, None`; and add the
method after `reduce_series`:

```python
    def stop(self):
        """End the run in flight of a ``PROGRESS`` model (its Progress cancelled: the job raises Cancelled, a process
        is ended at once). Its result is then dropped (another series or file on show) or kept as the error, a
        Cancelled, which the pages say as "stopped" and which ``ensure`` leaves alone until a reduce is asked for.
        Returns whether a run was stopped."""
        p = self.job_progress
        if self.running and p is not None:
            p.cancel()
            return True
        return False
```

Add to the class docstring, after the ``save`` sentence: "A subclass with ``PROGRESS`` True gets ``job(exp,
scans, settings, progress=p)``, an lss_core.progress.Progress that ``stop`` cancels (Fluorescence's Fit lines)."

Run: `"$(git config lss.python)" -m pytest tests/test_expgui_base.py tests/test_expgui_refl.py tests/test_expgui_align.py -q -n 4 -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 3: Write the failing Fluorescence tests**

Create `tests/test_expgui_fluo.py`:

```python
"""The experiment layout's Fluorescence experiment, functional (#399, part 2). Its pages (expgui/fluo.py) share one
model whose every number is an lss_core call: what a page shows must be what a script gets (Experiment.fluorescence
and FluorescenceResult.fit_lines, Fit lines' own path in lss_core.fitlines, Experiment.exafs,
Experiment.burn_fluorescence), saved once into the workbook in the output folder (never beside the data) and
compared from it. Synthetic data only: NX school has no MCA."""
import os
import threading
import time

import numpy as np
import pytest

import synth
from expgui import base
from expgui import fluo as F
from lss_core import fitlines, live, workbook
from lss_core.experiment import Experiment

XF_RANGE = '5600:7200'


def _settle(qapp, model=None, t=120):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (model is None or not model.running) and not base._LIVE:
            break
    qapp.processEvents()


def _xf(tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    return spec


def _model(qapp, spec, out, scans=None, **settings):
    m = F.FluoModel()
    m.open(spec, out, [])
    m.select(scans or sorted(m.exp.scans))
    m.settings.update(settings)
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None, m.error
    return m


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp)
    return w


def _core_rows(spec, scans, lines_fit):
    flu = Experiment(spec).fluorescence(scans)
    flu.fit_lines(**{k: v for k, v in lines_fit.items() if k in fitlines.FIT_LINES_KEYS})
    return np.asarray(flu.rows, float)


def test_the_file_s_mca_runs_are_series(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [])
    runs = [s for s in m.series if s['kind'] == F.MCA]
    assert len(runs) == 1 and runs[0]['scans'] == sorted(m.exp.scans)
    assert m.settings['fit_options'] == fitlines.DEFAULT_OPTIONS
    assert m.settings['line_options'] == fitlines.line_options({})
    assert F.mode_of(m.exp, runs[0]['scans']) == 'xfntr'
    assert recorder.exceptions == []


def test_sums_wait_for_a_range_and_are_not_auto_saved(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    r = m.result
    assert r.mode == 'xfntr' and r.waiting == F.WAIT_RANGE and r.outcome is None
    np.testing.assert_allclose(np.asarray(r.flu.rows, float),
                               np.asarray(Experiment(spec).fluorescence(r.scans).rows, float), rtol=1e-12)
    assert m.last_saved is None and not os.path.exists(m.workbook_path())
    assert len(r.monc) == len(r.flu.spectra) and all(v == v for v in r.monc)   # each spectrum's own #Monc
    assert recorder.exceptions == []


def test_fit_lines_on_the_page_equals_the_core_and_is_saved_once(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), range_ev=XF_RANGE)
    r = m.result
    assert r.waiting == '' and r.outcome.empty == '' and len(r.flu.rows[0]) == 7
    np.testing.assert_allclose(np.asarray(r.flu.rows, float), _core_rows(spec, r.scans, r.outcome.lines_fit),
                               rtol=1e-10)
    assert r.flu.command == r.outcome.command and r.notices[-1][0].startswith('Fit lines, %d spectra' % len(r.scans))
    _call, res, _used, _pts = live.remake(r.recipe, r.scans, Experiment(spec))
    np.testing.assert_allclose(np.asarray(res.rows, float), np.asarray(r.flu.rows, float), rtol=1e-10)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('fluorescence')) == 1 and m.last_saved
    first = m.last_saved
    m.reset()
    assert m.reduce()
    _settle(qapp, m)
    assert m.last_saved == first and len(workbook.Workbook(m.workbook_path()).results('fluorescence')) == 1
    assert recorder.exceptions == []


def test_the_check_state_is_made_in_the_job(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), range_ev=XF_RANGE)
    r = m.result
    st = r.check
    assert st['rows']['xname'] == 'qz' and len(st['spectra']) == len(r.scans) and st['view'][0] < st['view'][1]
    assert sorted(r.check_rows) == sorted(F.X_KEYS) and r.check_rows['frame']['xname'] == 'frame'
    np.testing.assert_array_equal(r.check_rows['energy']['x'], np.asarray(r.flu.rows, float)[:, 2])
    assert recorder.exceptions == []


def test_stop_ends_fit_lines(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod

    def held(plan, progress=None):
        while True:
            progress.check()
            time.sleep(0.005)
    monkeypatch.setattr(fitlines, 'run', held)
    m = F.FluoModel()
    m.open(_xf(tmp_path), str(tmp_path / 'out'), [])
    m.select(sorted(m.exp.scans))
    m.settings['range_ev'] = XF_RANGE
    assert m.reduce()
    time.sleep(0.2)
    assert m.stop()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and F.status_text(m) == fitlines.STOPPED
    assert recorder.exceptions == []


def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = F.fluo_job

    def held(exp, scans, st, progress=None):
        gate.wait(30)
        return real(exp, scans, st, progress)
    monkeypatch.setattr(F, 'fluo_job', held)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    m.select(sorted(m.exp.scans))
    m.settings['range_ev'] = XF_RANGE
    assert m.reduce() and m.running
    w.close()
    sip.delete(w)
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert not os.path.exists(workbook.path_for(spec, str(tmp_path / 'out'))) or \
        not workbook.Workbook(workbook.path_for(spec, str(tmp_path / 'out'))).results('fluorescence')


def test_a_file_without_scans_opens_every_fluorescence_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line (f2eac559)
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        assert m.exp is not None and m.series == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in F.PAGES:
            w.goto('fluorescence', st)
            qapp.processEvents()
            assert w.pages[('fluorescence', st)].isVisible()
        assert F.status_text(m).startswith('Choose scans')
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_the_raw_page_in_both_hierarchies(qapp, recorder, tmp_path, hierarchy):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['fluorescence'] == 'expgui.fluo'
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'), hierarchy)
    try:
        assert 'Fluorescence' in W.functional_names(w.modules)
        m = w.models['fluorescence']
        assert isinstance(m, F.FluoModel)
        for st, cls in F.PAGES.items():
            assert isinstance(w.pages[('fluorescence', st)], cls)
            assert w.pages[('fluorescence', st)].objectName() == 'fluo%sPage' % st.capitalize()
            w.goto('fluorescence', st)                    # every page drawn (PAGES grows with Tasks 6, 8, 9)
            qapp.processEvents()
            assert w.pages[('fluorescence', st)].isVisible()
        _settle(qapp, m)
        raw = w.pages[('fluorescence', 'raw')]
        raw.series.combo.setCurrentIndex(0)
        raw.series.chosen(0)
        w.goto('fluorescence', 'raw')
        _settle(qapp, m)
        assert m.result is not None and raw.shown == min(len(m.result.flu.spectra), F.RAW_SHOWN)
        assert raw.facts.text().count('\n') + 1 == raw.shown
        k = raw.element.findData('Fe K')                 # xrf_lines.elements()' names: 'Fe K', 'Pb L', ...
        assert k >= 0
        raw.element.setCurrentIndex(k)
        assert raw.markers and all(mk['energy'] > 100 for mk in raw.markers)       # eV on the eV axis
    finally:
        w.close()
    assert recorder.exceptions == []
```

Run: `"$(git config lss.python)" -m pytest tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider`
Expected: FAIL, `ImportError: cannot import name 'fluo' from 'expgui'`.

- [ ] **Step 4: Create `expgui/fluo.py`: the model and the job**

```python
"""The experiment layout's Fluorescence experiment, XFNTR and EXAFS, functional (#399, part 2; the owner,
2026-12-10: every experiment of the layout functional, Fluorescence second). Four pages share one model
(``FluoModel``) whose every number is an lss_core call made in its worker thread (expgui/base.py's Worker):

- an XFNTR series: ``Experiment.fluorescence``, then, once the line's range is typed, Fit lines as the main window
  runs it (lss_core.fitlines: the same decisions, the fit in a process of its own that Stop ends at once, the same
  rows, command and notices) and the per-element fits after the sum (#570);
- energy scans: ``Experiment.exafs`` (the edge's line ± 0.275 keV unless a box is typed);
- Dynamics: ``Experiment.burn_fluorescence`` (the line against time, analysed as every burn test is);
- Compare: the workbook's saved 'fluorescence' and 'exafs' items.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import dataclasses
import glob
import os

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox, QStackedWidget,
                             QTabWidget, QVBoxLayout, QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

KINDS = ('xfntr', 'energy', 'burn-fluo')
MCA = 'mca'                       # a run of MCA scans no series took (mca_series): most XFNTR runs
DEFAULTS = dict(window=None, monitor='Monc', monitor_gain=True, per_photon=False, calibration=None, channels=None,
                errors=None, absfac=None, range_ev='', fit_options=None, line_options=None, poisson=True,
                recommended=False, elements=True, exafs_window=None, exafs_fit=False, absorbers='point',
                x='qz', log=True, qc=None)
DISPLAY_ONLY = ('x', 'log', 'qc')
X_KEYS = ('frame', 'qz', 'energy')
WAIT_RANGE = "Type the line's range (eV) to fit it"
RAW_SHOWN = 20                    # spectra drawn on Raw data (the window draws the fits of the first 20)


def parse_range(text):
    """(lo, hi) from 'lo:hi' as typed; ValueError with a sentence otherwise."""
    try:
        lo, hi = (float(t) for t in str(text).split(':'))
    except ValueError:
        raise ValueError('type the range as lo:hi, as 5600:7200, not %r' % str(text)) from None
    if not lo < hi:
        raise ValueError('the range\'s low end must be below its high end: %r' % str(text))
    return lo, hi


def mode_of(exp, scans):
    """'exafs' when every scan of ``scans`` is an energy scan (escan), else 'xfntr'."""
    words = [str(exp.scans[int(n)].command).split()[:1] for n in scans if int(n) in exp.scans]
    return 'exafs' if words and all(w == ['escan'] for w in words) else 'xfntr'


def fluo_kwargs(st):
    """Experiment.fluorescence's keywords from the settings (None: the core's default), as the recipe writes them."""
    from lss_core import fitlines
    kw = {k: st.get(k) for k in fitlines.RECIPE_KEYS if st.get(k) is not None}
    kw['errors'] = st.get('errors')
    kw['absfac'] = st.get('absfac')
    return kw


def _qz(p):
    try:
        return float(p['Q'][2])
    except (KeyError, IndexError, TypeError, ValueError):
        return float('nan')


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


class FitFailed(RuntimeError):
    """Fit lines raised; the message is Fit lines' own words (fitlines.failure_text)."""


@dataclasses.dataclass
class FluoResult:
    """One series reduced (``fluo_job``)."""
    mode: str                     # 'xfntr' or 'exafs'
    scans: list
    flu: object = None            # lss_core.experiment.FluorescenceResult (rows with Fit lines' columns once fitted)
    pars: list = None             # each spectrum's header parameters
    ids: list = None              # (scan, spectrum number, 1-based) of each spectrum
    monc: list = None             # each spectrum's own #Monc (its MCA block's, Data['Monc']; NaN where none)
    beam: tuple = (None, '')      # (keV, whence): fitlines.beam_energy
    plan: object = None           # fitlines.Plan
    outcome: object = None        # fitlines.Outcome
    check: dict = None            # the Fit check's state (fitlines.check_base / check_fits)
    check_rows: dict = None       # {x key: the Fit check's rows against that x column} (fitlines.check_x)
    check_strip: bool = False
    elements: object = None       # mcaelements_store.ElementsData
    element_spectra: dict = None  # {element: [spectrum per point]} the per-element fits were made of
    element_points: list = None   # per spectrum, what the Elements page shows (fitlines.elements_point)
    meta: object = None           # the Element checks' numbers (lss_core.mcameta.element_checks)
    exafs: object = None          # lss_core.exafs.ExafsResult
    exafs_window: tuple = None    # the box it was summed over (keV)
    notices: list = dataclasses.field(default_factory=list)     # (text, level)
    waiting: str = ''             # why no fit was made ('' when it was)
    recipe: str = ''


def fluo_job(exp, scans, st, progress=None):
    """The result of ``scans`` of ``exp`` with settings ``st``, in the model's worker thread (base.Worker: only the
    arguments are read, no Qt object touched). XFNTR: Experiment.fluorescence, then, with a range, Fit lines as the
    window runs it and the per-element fits after the sum; EXAFS: Experiment.exafs too. ``progress``: the run's
    lss_core.progress.Progress (Stop)."""
    from lss_core import exafs as exafsmod
    from lss_core import experiment as E
    from lss_core import fitlines, mcameta, procjob
    from lss_core import progress as progressmod
    scans = sorted(int(n) for n in scans)
    mode = mode_of(exp, scans)
    kw = fluo_kwargs(st)
    elements = bool(st.get('elements')) and mode == 'xfntr'
    flu = exp.fluorescence(scans, elements=elements, **kw)
    sp = exp.spectra(scans, st.get('channels'))
    pars = [p for _s, _n, _d, p in sp]
    out = FluoResult(mode=mode, scans=scans, flu=flu, pars=pars, ids=[(int(s), int(n)) for s, n, _d, _p in sp],
                     monc=[_num(d.get('Monc')) for _s, _n, d, _p in sp])
    out.beam = fitlines.beam_energy([p.get('Energy') if isinstance(p, dict) else None for p in pars],
                                    [(s, exp.scans[s].parameters.get('Wavelength')) for s, _n, _d, _p in sp])
    frames = list(range(len(flu.spectra)))
    qz = [_qz(p) for p in pars]
    if mode == 'exafs':
        ekw = dict(channels=st.get('channels'), monitor=st.get('monitor'), monitor_gain=st.get('monitor_gain'),
                   absorbers=st.get('absorbers'), errors=st.get('errors'))
        win = st.get('exafs_window')
        if win is None:
            try:
                win = exafsmod.default_box(exp, scans)
            except ValueError as e:
                out.waiting = str(e)
                return out
        out.exafs_window = tuple(float(v) for v in win)
        out.exafs = exp.exafs(scans, window=out.exafs_window, fitted=bool(st.get('exafs_fit')), **ekw)
        out.recipe = exafsmod.script_line(scans, out.exafs_window, fitted=bool(st.get('exafs_fit')), **ekw)
        out.notices += [(str(n), 'info') for n in (out.exafs.notes or [])]
        return out
    out.recipe = fitlines.fluorescence_recipe(scans, kw)
    options = st.get('fit_options') or fitlines.DEFAULT_OPTIONS
    lopt = st.get('line_options') or fitlines.line_options({})
    if not str(st.get('range_ev') or '').strip() and options.x_range is None:
        out.waiting = WAIT_RANGE
        out.check = fitlines.check_base(flu.spectra, frames, qz, [i[0] for i in out.ids], beam_kev=out.beam[0])
        return out
    width = E.width_check([d['Vortex'] for _s, _n, d, _p in sp], pars[0]) if pars else ('', None)   # raw counts
    plan = fitlines.plan([np.asarray(s, float) for s in flu.spectra], pars, options,
                         typed_range=st.get('range_ev') or '', line_opts=lopt, poisson=st.get('poisson', True),
                         beam=out.beam, recommended=bool(st.get('recommended')), width=width)
    out.plan = plan
    out.notices += plan.notices
    try:
        both = fitlines.run(plan, progress)
    except (procjob.JobFailed,) + fitlines.FAILURES as e:
        raise FitFailed(fitlines.failure_text(plan, e)) from e
    oc = fitlines.outcome(plan, both, frames, pars, scans)
    out.outcome = oc
    out.notices += oc.notices
    out.check_strip = fitlines.check_strip(oc.lines_fit, lopt.get('strip_escape', True))
    st0 = fitlines.check_base(flu.spectra, frames, qz, [i[0] for i in out.ids], beam_kev=plan.beam_kev,
                              strip=out.check_strip)
    if oc.empty:
        out.notices.append((oc.empty, 'warning'))
        out.check = st0
        return out
    flu.take_lines(both)
    flu.command = oc.command
    out.recipe = fitlines.fluorescence_recipe(scans, kw, oc.lines_fit)

    def partner(pl, half, fwhm, centre):
        try:
            return fitlines.partner_areas(plan.data, pl, half, fwhm, centre, oc.lines_fit, plan.options)
        except fitlines.FAILURES:
            return None
    out.check = fitlines.check_fits(st0, oc.each, oc.j, flu.rows, X_KEYS.index('qz'), 0.3, partner)
    if out.check.get('rows') is not None:       # each x column the page may draw against, made here (display only)
        out.check_rows = {x: fitlines.check_x(dict(rows=dict(out.check['rows'])), flu.rows, i)['rows']
                          for i, x in enumerate(X_KEYS)}
    inputs = fitlines.elements_inputs(flu) if elements else None
    if inputs is None:
        return out
    out.notices.append((fitlines.ELEMENTS_START % len(inputs[0]), 'info'))
    try:
        efit = fitlines.run_elements(inputs[0], plan.data, fitlines.elements_options(plan, inputs[1]), both, progress)
    except progressmod.Cancelled:
        out.notices.append((fitlines.ELEMENTS_STOPPED, 'info'))
        return out
    except (procjob.JobFailed,) + fitlines.FAILURES as e:
        out.notices.append((fitlines.elements_failed_text(e), 'warning'))
        return out
    _total, d, notice = fitlines.elements_rows(efit, frames, pars)
    if notice:
        out.notices.append((notice, 'warning'))
    if d is not None:
        d.key = fitlines.elements_key(exp.specfile, scans, flu)
        out.elements, out.element_spectra = d, inputs[0]
        out.element_points = [fitlines.elements_point(d, i, {e: sp[i] for e, sp in inputs[0].items()
                                                             if sp[i] is not None}, out.check_strip)
                              for i in range(len(frames))]
        out.meta = mcameta.element_checks(d, np.asarray(flu.rows, float))
        if plan.recommended:
            out.notices.append((fitlines.ELEMENTS_RECOMMENDED, 'info'))
    return out


def mca_series(exp, routed=()):
    """The file's runs of consecutive MCA scans (a #V line or an MCA file beside the SPEC file, as
    lss_core.dynamics.classify tells them) that no routed series of Fluorescence's kinds ((label, scans, kind) of
    ``KINDS``) holds, as series of kind ``MCA``: most XFNTR runs are one getandsave_mca scan per Qz, which
    lss_core.series does not route as 'xfntr' (it may route them as another kind, which Fluorescence does not list)."""
    from lss_core import dynamics
    taken = {int(n) for _l, s, k in routed if k in KINDS for n in s}
    _gid, mca, _skipped = dynamics.classify(exp, [n for n in sorted(exp.scans) if int(n) not in taken])
    runs, cur = [], []
    for n in mca:
        if cur and n != cur[-1] + 1:
            runs.append(cur)
            cur = []
        cur.append(int(n))
    if cur:
        runs.append(cur)
    return [dict(label=series_label(r), scans=r, kind=MCA) for r in runs]


class FluoModel(ExperimentModel):
    """The Fluorescence experiment's state, shared by its four pages."""
    settingsChanged = pyqtSignal()        # a page changed the settings: the other pages' controls follow

    KINDS = KINDS
    NAME = 'fluorescence'
    DEFAULTS = DEFAULTS
    PROGRESS = True                       # Fit lines' Stop

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does, then list its runs of MCA scans no series took
        (``mca_series``) after the routed series."""
        super().open(spec, out_dir, series, exp=exp)
        self.series += mca_series(self.exp, series or [])
        self.seriesChanged.emit()

    def reset_file(self):
        """Another file: Fit lines' options as the preferences hold them now (the main window's: Fit options, line
        options, data weights, the recommender, the per-element fits), no range typed, the default EXAFS box."""
        from lss_core import fitlines, preferences
        p = preferences.load()
        self.settings.update(
            fit_options=fitlines.options_from_saved(p.get('mca_fit'), fitlines.DEFAULT_OPTIONS)[0],
            line_options=fitlines.line_options(p), poisson=fitlines.poisson(p),
            recommended=bool(p.get('mca_fit_recommended', False)), elements=bool(p.get('mca_elements', True)),
            range_ev='', exafs_window=None)

    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY))

    def check(self, settings, scans=None):
        from expgui.base import scans_text
        missing = [n for n in (scans or []) if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (scans_text(missing), 'is' if len(missing) == 1 else 'are'))
        if str(settings.get('range_ev') or '').strip():
            parse_range(settings['range_ev'])

    def busy_text(self, scans, settings):
        what = 'Fitting the line of' if str(settings.get('range_ev') or '').strip() else 'Reducing'
        return '%s %s (%d scan%s)…' % (what, series_label(scans), len(scans), '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings, progress=None):
        return fluo_job(exp, scans, settings, progress)

    def change(self, **kw):
        """Settings changed on a page: the other pages' controls follow (settingsChanged); a change of what the
        result is made with reduces again (once more after the run in flight)."""
        again = any(k not in DISPLAY_ONLY and self.settings.get(k) != v for k, v in kw.items())
        self.settings.update(kw)
        self.settingsChanged.emit()
        if again and self.scans:
            self.reduce()

    # ---- saving
    def items(self, st=None):
        """(workbook kind, item with its 'recipe') of the result on show: 'fluorescence' (as the window's Save makes
        it, live.item_for) and 'fluorescence elements' (fitlines.elements_item), or 'exafs'."""
        from lss_core import fitlines, live
        r = self.result
        if r is None or not r.recipe:
            return []
        if r.mode == 'exafs':
            if r.exafs is None:
                return []
            kind, its = live.item_for(live.parse(r.recipe), r.exafs, r.scans)
            return [(kind, dict(its[0], recipe=r.recipe))]
        kind, its = live.item_for(live.parse(r.recipe), r.flu, r.scans, label=r.flu.command)
        out = [(kind, dict(its[0], recipe=r.recipe))]
        if r.elements is not None:
            out.append(('fluorescence elements', fitlines.elements_item(r.elements, r.scans, r.flu.command)))
        return out

    def save(self, auto=False, note='', settings=None):
        """The result on show into the workbook in the output folder; ``auto``: once per scans and settings, only a
        fitted XFNTR result or an EXAFS curve (sums waiting for a range are saved by Save alone), and an item already
        stored with the same content is not stored again. Returns the first id, or None."""
        from lss_core import workbook
        r = self.result
        if r is None:
            return None
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        if auto and r.mode == 'xfntr' and (r.outcome is None or r.outcome.empty):
            return None
        items = self.items(self.save_settings(settings))
        if not items:
            return None
        wb = workbook.Workbook(self.workbook_path())
        first, added = None, False
        for kind, it in items:
            it = dict(it)
            recipe = it.pop('recipe')
            if auto:
                same = wb.find_content(workbook.content_key(kind, **it))
                if same is not None:
                    first = first or same
                    continue
            rid = wb.add_result(kind, note=note, recipe=recipe, origin='auto' if auto else 'user', **it)
            first, added = first or rid, True
        if added:
            wb.save()
        self.saved_keys[key] = first
        self.last_saved = first
        self.saved.emit(str(first))
        return first

    def export(self, stem):
        """The result on show as files, as the window's Export writes them: XFNTR ``<stem>_flu.txt`` and its
        companions (FluorescenceResult.save; x the axis on show), with the per-element files beside
        (``_flu_combined.txt``, ``_flu_elements.txt``); EXAFS ``<stem>_exafs.txt`` for Athena and Larch, the scans
        merged when there are several (ExafsResult.merge). Returns the paths written."""
        from lss_core import mcaelements_store
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        if r.mode == 'exafs':
            if r.exafs is None:
                raise ValueError(r.waiting or 'no EXAFS curve to export')
            e = r.exafs
            res = e if e.merged or len(set(np.atleast_1d(e.scans))) <= 1 else e.merge()
            res.save(stem + '_exafs.txt')
            return [stem + '_exafs.txt']
        before = set(glob.glob(glob.escape(stem) + '_flu*.txt'))
        r.flu.save(stem, x=self.settings.get('x', 'qz'))
        paths = sorted(set(glob.glob(glob.escape(stem) + '_flu*.txt')) - before) or [stem + '_flu.txt']
        if r.elements is not None:
            for end, make in (('_flu_combined.txt', mcaelements_store.combined_text),
                              ('_flu_elements.txt', mcaelements_store.elements_text)):
                with open(stem + end, 'w') as f:
                    f.write(make(r.elements, self.settings.get('x', 'qz'), r.flu.command))
                paths.append(stem + end)
        return paths


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure, why no fit was made; '' when a result
    is on show."""
    from lss_core import fitlines
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: a series above, or scans picked in the list'
    if m.running:
        return 'Running… "Stop fitting" ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return fitlines.STOPPED
    if m.error is not None:
        return str(m.error)
    if m.result is not None and m.result.waiting:
        return m.result.waiting
    return ''


def provenance(model):
    """The one line under the result: the series, how it was made (with the settings it was made with), saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    if r is not None and r.mode == 'exafs':
        bits.append('Experiment.exafs, box %s keV%s' % ('%.4g:%.4g' % r.exafs_window if r.exafs_window else 'none',
                                                        ', each point fitted' if st.get('exafs_fit') else ''))
    else:
        bits.append('Experiment.fluorescence / %s%s' % (st.get('monitor') or 'no monitor',
                                                        ', Fit lines %s eV' % st['range_ev']
                                                        if str(st.get('range_ev') or '').strip() else ''))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group
class SeriesBox(base.SeriesBox):
    """Fluorescence's Input group: its routed series, the file's runs of MCA scans, typed scans, or any scan picked."""

    def __init__(self, model):
        super().__init__(model, KINDS + (MCA,), 'fluo', title='Input', selector=True)
        self.combo.setToolTip('The XFNTR, energy-scan and fluorescence burn series lss_core.series found in the open '
                              'SPEC file, then the runs of consecutive MCA scans no series took (most XFNTR runs: '
                              'one getandsave_mca scan per Qz). Choosing one puts it on show on every Fluorescence '
                              'page; a series of energy scans only is reduced as EXAFS')
```

- [ ] **Step 5: The Raw data page**

Append to `expgui/fluo.py`:

```python
# ---------------------------------------------------------------- Raw data
def facts_text(r):
    """One line per spectrum drawn: scan and spectrum number (1-based), Qz, #Energy, the MCA time, Monc, the
    calibration, the elements (each spectrum's own header values, read in the job: its MCA block's #Monc, so a
    getandsave_mca scan with no columns has one too; read, not computed)."""
    lines = []
    for (s, n), p, monc in list(zip(r.ids, r.pars, r.monc or [float('nan')] * len(r.ids)))[:RAW_SHOWN]:
        lines.append('S# %d pt %d: Qz %.4g, E %s keV, time %s, Monc %s, calib %s, elements %s' % (
            s, n, _qz(p), p.get('Energy', '?'), p.get('Time', '?'), '?' if monc != monc else '%g' % monc,
            p.get('Calib', '?'), p.get('Channels') or 'one'))
    return '\n'.join(lines)


class RawPage(QWidget):
    """Fluorescence › Raw data: the spectra of the series on show, per monitor count as Experiment.fluorescence gives
    them (what Fit lines fits), on the eV axis, with the lines of the element chosen and the elastic marked, and each
    spectrum's header values."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoRawPage')
        self.history = None
        self.shown = 0
        self.markers = []
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Raw data', 'The MCA spectra of the series on show, per monitor '
                                 'count (Experiment.fluorescence), as Fit lines fits them')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Show')
        f = QFormLayout(box)
        from lss_core.fitcore import xrf_lines
        self.element = QComboBox()
        self.element.setObjectName('fluoRawElementComboBox')
        self.element.addItem('No lines', '')
        self.element.addItem('Scatter only', 'scatter')
        for name in xrf_lines.elements():
            self.element.addItem(name, name)
        self.element.setToolTip('Mark where an element\'s lines fall (Kα, Kβ or the L lines, with their Si escapes '
                                '1.740 keV lower, dotted), and, once the beam energy is known (#Energy, else the '
                                'scan\'s wavelength), the elastic and Compton peaks with their escapes. Display only '
                                '(lss_core.fitcore.xrf_lines.markers, as the MCA tab\'s Lines box)')
        f.addRow('Lines of', self.element)
        self.log = QCheckBox('Log y')
        self.log.setObjectName('fluoRawLogCheckBox')
        self.log.setToolTip('The spectra on a log scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.facts = QLabel('')
        self.facts.setObjectName('fluoRawFactsLabel')
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.facts.setToolTip('Each spectrum\'s header values as the MCA file and the SPEC file give them: Qz, the '
                              'beam energy (#Energy), the MCA time, the monitor count, the calibration (#@CALIB) '
                              'and the detector elements; the first %d spectra' % RAW_SHOWN)
        lv.addWidget(self.facts)
        self.status = QLabel('')
        self.status.setObjectName('fluoRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        from views.spectra import SpectraPanel
        self.panel = SpectraPanel(self, name='fluoRawSpectra', plot_key='fluo_raw')
        self.panel.setObjectName('fluoRawSpectraPanel')
        self.panel.setToolTip('The first %d spectra of the series, counts per monitor count against energy (eV), '
                              'each in its colour' % RAW_SHOWN)
        h.addWidget(self.panel, 1)
        self.element.currentIndexChanged.connect(self.draw_markers)
        self.log.toggled.connect(self.log_changed)
        model.reduced.connect(self.draw)
        model.busy.connect(self.draw)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.draw()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.draw()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)     # after a chooser's own reduce: once, not twice

    def sync(self):
        self.log.blockSignals(True)
        self.log.setChecked(bool(self.model.settings.get('log', True)))
        self.log.blockSignals(False)

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw()

    def draw(self, *_a):
        from views.plot import SCAN_COLOURS
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        if r is None or r.flu is None or not r.flu.spectra:
            self.shown = 0
            self.panel.show_plot(dict(spectra=[], title='', xlabel='Energy (eV)', ylabel='Counts per monitor count'))
            self.facts.setText('')
            self.draw_markers()
            return
        spectra = []
        for k, (s, (sc, n)) in enumerate(list(zip(r.flu.spectra, r.ids))[:RAW_SHOWN]):
            a = np.asarray(s, float)
            spectra.append(dict(x=a[:, 0] * 1000.0, y=a[:, 1], e=a[:, 2], label='S# %d pt %d' % (sc, n),
                                colour=SCAN_COLOURS[k % len(SCAN_COLOURS)]))
        self.shown = len(spectra)
        self.panel.show_plot(dict(spectra=spectra, logy=bool(m.settings.get('log', True)), legend=len(spectra) <= 8,
                                  title=m.label, xlabel='Energy (eV)', ylabel='Counts per monitor count'))
        self.facts.setText(facts_text(r))
        self.draw_markers()

    def draw_markers(self, *_a):
        from lss_core.fitcore import xrf_lines
        r = self.model.result
        choice = self.element.currentData()
        marks = []
        if choice and r is not None:
            beam, src = r.beam
            marks = [dict(mk, energy=mk['energy'] * 1000.0)             # keV lines on the eV axis
                     for mk in xrf_lines.markers(None if choice == 'scatter' else choice, beam, beam_from=src)]
        self.markers = marks
        self.panel.set_markers(marks)


PAGES = {'raw': RawPage}
Model = FluoModel                     # the registry of expgui/window.py asks every experiment module for Model and PAGES
```

- [ ] **Step 6: The registry, the docstrings, the one "as coded" sentence**

In `expgui/window.py`: `EXPERIMENT_MODULES = {'reflectivity': 'expgui.refl', 'alignment': 'expgui.align',
'fluorescence': 'expgui.fluo'}`; in the module docstring, after the Alignment & beam sentence: "**Fluorescence** is
too (2026-12-10): ``expgui/fluo.py``, XFNTR by the main window's Fit lines (lss_core.fitlines) with its Fit check and
per-element pages, EXAFS's first screen, a fluorescence burn on Dynamics, saved curves compared." In
`expgui/layout.py`'s docstring, name Fluorescence (``expgui/fluo.py``) beside Alignment & beam among the functional
experiments. In `tests/test_expgui_align.py:376`, the sentence becomes
`'Reflectivity, Fluorescence and Alignment & beam are'` (`functional_names` lists in `layout.EXP_IDS` order:
reflectivity, gid, fluorescence, gixos, gisaxs, alignment; an "as coded" characterisation of the registry, changed
deliberately, the one exception the Global Constraints name: say so in the commit).

- [ ] **Step 7: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py tests/test_expgui_base.py tests/test_expgui_window.py tests/test_expgui_align.py tests/test_expgui_refl.py tests/test_expgui_atlas.py tests/test_ngui_experiments.py -q -n 4 -p no:cacheprovider`
Expected: all pass. (`test_the_raw_page_in_both_hierarchies` passes with Raw data the only page in `PAGES`; the
other three stay mock pages until Tasks 6, 8 and 9 add them.)

- [ ] **Step 8: Trail**

`docs/MANUAL_NOTES.md`, in the Experiment layout section after the "Alignment & beam, functional" bullet (about line
1301; wrap at 120). Tasks 6 to 9 add their lines under it:

```markdown
  - **Fluorescence, functional** (2026-12-10, #399): XFNTR and EXAFS, each number an `lss_core` call.
    - Input lists the routed XFNTR, energy-scan and fluorescence burn series, then the file's runs of MCA scans no
      series took (most XFNTR runs); a series of energy scans only is reduced as EXAFS.
    - Raw data draws the first 20 spectra per monitor count on the eV axis; **Lines of** marks an element's lines and
      the elastic and Compton peaks (display only); each spectrum's header values are listed, its Monc its MCA
      block's own.
```

- [ ] **Step 9: Commit**

```bash
git add expgui/base.py expgui/fluo.py expgui/window.py expgui/layout.py tests/test_expgui_fluo.py \
  tests/test_expgui_base.py tests/test_expgui_align.py docs/MANUAL_NOTES.md
git commit -m "Fluorescence: the experiment's model, its job and its Raw data page; base's Stop (#399)

tests/test_expgui_align.py: the registry's sentence now names Fluorescence, 'Reflectivity, Fluorescence and
Alignment & beam are' (before: 'Reflectivity and Alignment & beam are'); an as-coded characterisation changed
deliberately (rule 1).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: Reduce & fit, XFNTR: Fit lines, the Fit check, Elements, Element checks, I(Qz), Save, Export

**Files:**
- Modify: `expgui/fluo.py` (append `ReducePage`; `PAGES` gains 'reduce'), `docs/MANUAL_NOTES.md` (the Reduce & fit
  lines), `docs/OUTPUT_DECISIONS.md` (one row)
- Test: `tests/test_expgui_fluo.py` (append)

**Interfaces:**
- Consumes: Task 5's `FluoModel`, `FluoResult` (fields `check`, `check_rows`, `check_strip`, `elements`,
  `element_points`, `meta`, `notices`, `outcome`), `status_text`, `provenance`, `parse_range`, `X_KEYS`;
  `fitlines.X_LABELS`; `mcacheck.FIT_CHECK`, `mcacheck.ELEMENTS`; `views.mcameta.ELEMENT_CHECKS`, `XLABELS`,
  `x_axis`, `message`, `ALT_WAITS`, `ALT_TIP`. (Nothing of `lss_core` is computed on this page: `check_x`,
  `elements_point` and `element_checks` ran in the job.)
- Produces: `ReducePage` (objectName 'fluoReducePage'; widgets `rangeEdit`, `recommendedCheck`, `elementsCheck`,
  `xCombo`, `fitButton`, `pick`, `tabs`, `elementsTab`, `metaTab`, `altTab`, `altLabel`, `metaCombo`, `notices`,
  `saveButton`, `exportButton`, `status`, `prov`, `stack`, `exafsBox`; figures `figI`, `figC`, `figE`, `figM`;
  `typed_error` (what a Range or Box typed could not be read as, '' when read); methods `check_state() -> dict or
  None`, `export_to(stem)`, `range_typed()`, `fit_clicked()`, `save()`, `show_result()`, `sync()`); Task 7 adds the
  EXAFS widgets to the same page (`boxEdit`, `fittedCheck`, `figMu`, `figIF`, `box_typed()`).

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_expgui_fluo.py`:

```python
def _reduce_page(qapp, w, m, scans, rng):
    page = w.pages[('fluorescence', 'reduce')]
    w.goto('fluorescence', 'reduce')
    m.select(scans)
    page.rangeEdit.setText(rng)
    page.rangeEdit.editingFinished.emit()
    _settle(qapp, m)
    return page


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_reduce_page_fits_lines_draws_its_checks_saves_and_exports(qapp, recorder, tmp_path, hierarchy):
    spec = _xf(tmp_path)
    out = str(tmp_path / 'out')
    w = _window(qapp, spec, out, hierarchy)
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), XF_RANGE)
        r = m.result
        assert m.settings['range_ev'] == XF_RANGE and r.outcome is not None and r.outcome.empty == ''
        np.testing.assert_allclose(np.asarray(r.flu.rows, float), _core_rows(spec, r.scans, r.outcome.lines_fit),
                                   rtol=1e-10)
        assert page.notices.count() == len(r.notices) and page.status.text() == ''
        assert len(page.figI.axes[0].containers) == 2                    # the reader's fit and XeRay
        for k in range(page.tabs.count()):
            page.tabs.setCurrentIndex(k)
            qapp.processEvents()
        assert len(page.figC.axes) >= 4                                   # the Fit check's four panels
        st = page.check_state()
        assert st['rows']['xname'] == 'qz' and st['picked'] == 0
        page.xCombo.setCurrentIndex(0)
        assert page.check_state()['rows']['xname'] == 'frame' and m.settings['x'] == 'frame'
        assert m.last_saved and page.prov.text().endswith('saved %s' % m.last_saved)
        paths = page.export_to(str(tmp_path / 'export' / 'xf'))
        assert any(p.endswith('_flu.txt') for p in paths) and all(os.path.exists(p) for p in paths)
        assert all(os.path.dirname(p) == str(tmp_path / 'export') for p in paths)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_bad_range_is_said_not_fitted(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), 'six to seven')   # the reduce on show runs after it
        assert m.settings['range_ev'] == '' and m.result is not None and m.result.outcome is None
        assert 'lo:hi' in page.status.text() and page.typed_error == page.status.text()   # kept over the redraw
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        _settle(qapp, m)
        assert page.typed_error == '' and m.result.outcome is not None and 'lo:hi' not in page.status.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_stop_button_stops_fit_lines(qapp, recorder, tmp_path, monkeypatch):
    def held(plan, progress=None):
        while True:
            progress.check()
            time.sleep(0.005)
    monkeypatch.setattr(fitlines, 'run', held)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(sorted(m.exp.scans))
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        qapp.processEvents()
        assert m.running and page.fitButton.text() == 'Stop fitting'
        page.fitButton.click()
        _settle(qapp, m)
        assert page.status.text() == fitlines.STOPPED and page.fitButton.text() == 'Fit lines'
        monkeypatch.undo()
        page.fitButton.click()                                            # Fit lines again: it fits
        _settle(qapp, m)
        assert m.result is not None and m.result.outcome is not None
    finally:
        w.close()
    assert recorder.exceptions == []


def test_per_element_fits_on_the_page_equal_the_core(qapp, recorder, tmp_path):
    from test_fitlines_window import _elements_spec
    from lss_core import mcaelements_store
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
        r = m.result
        assert r.elements is not None
        exp = Experiment(spec)
        flu = exp.fluorescence(r.scans, elements=True)
        pars = [p for _s, _n, _d, p in exp.spectra(r.scans)]
        p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                          line_opts=fitlines.line_options({}))
        both = fitlines.run(p)
        spectra, dt = fitlines.elements_inputs(flu)
        d = fitlines.elements_rows(fitlines.run_elements(spectra, p.data, fitlines.elements_options(p, dt), both),
                                   list(range(len(pars))), pars)[1]
        np.testing.assert_allclose(mcaelements_store.long_rows(r.elements)[0], mcaelements_store.long_rows(d)[0],
                                   rtol=1e-10, equal_nan=True)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.elementsTab))
        qapp.processEvents()
        assert len(page.figE.axes) >= 8                                   # seven elements and the sum
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.metaTab))
        for k in range(page.metaCombo.count()):
            page.metaCombo.setCurrentIndex(k)
            qapp.processEvents()
            assert page.figM.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('fluorescence elements')) == 1 and len(wb.results('fluorescence')) == 1
        assert page.altLabel.text() and page.altLabel.isVisibleTo(page.tabs.widget(page.tabs.indexOf(page.altTab)))
    finally:
        w.close()
    assert recorder.exceptions == []
```

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider`
Expected: the four new tests FAIL (`KeyError: ('fluorescence', 'reduce')` has a mock Page without `rangeEdit`:
`AttributeError`).

- [ ] **Step 2: Write `ReducePage`**

Append to `expgui/fluo.py` (before `PAGES`), and make `PAGES = {'raw': RawPage, 'reduce': ReducePage}`:

```python
# ---------------------------------------------------------------- Reduce & fit
class ReducePage(QWidget):
    """Fluorescence › Reduce & fit: an XFNTR series' line by Fit lines (the main window's, lss_core.fitlines) with
    its Fit check, Elements and Element checks and I(Qz); for energy scans, the EXAFS curve (Task 7's panel). Save
    and Export."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoReducePage')
        self.history = None
        self.typed_error = ''          # a Range or Box typed that could not be read: said until one is read
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Reduce & fit', 'XFNTR: each spectrum\'s line by Fit lines (the '
                                 'main window\'s); energy scans: the EXAFS curve (Experiment.exafs)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        lv.addWidget(self._fit_box())
        self.exafsBox = self._exafs_box()
        lv.addWidget(self.exafsBox)
        self.notices = QListWidget()
        self.notices.setObjectName('fluoNoticesList')
        self.notices.setMinimumHeight(120)
        self.notices.setWordWrap(True)
        self.notices.setToolTip('What Fit lines said of this series, in the order said, the words of the main '
                                'window\'s Messages pane (lss_core.fitlines): checks of the headers, the detector '
                                'noise, the Si escape, a fallback, the summary')
        lv.addWidget(self.notices)
        row = QHBoxLayout()
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('fluoSavePushButton')
        self.saveButton.setToolTip('Save the result on show into the workbook in the output folder, with its recipe '
                                   '(a fitted result is saved by itself once per series and settings)')
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('fluoExportPushButton')
        self.exportButton.setToolTip('Write the result as the main window\'s Export writes it: _flu.txt and its '
                                     'companions (and the per-element files), or the EXAFS curve for Athena and Larch')
        row.addWidget(self.saveButton)
        row.addWidget(self.exportButton)
        lv.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('fluoReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        self.prov = QLabel('')
        self.prov.setObjectName('fluoProvenanceLabel')
        self.prov.setWordWrap(True)
        self.prov.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lv.addWidget(self.prov)
        lv.addStretch(1)
        h.addWidget(scroll)
        self.stack = QStackedWidget()
        self.stack.setObjectName('fluoReduceStack')
        self.stack.addWidget(self._xfntr_view())
        self.stack.addWidget(self._exafs_view())
        h.addWidget(self.stack, 1)
        self.saveButton.clicked.connect(self.save)
        self.exportButton.clicked.connect(self.export)
        model.reduced.connect(self.show_result)
        model.busy.connect(self.show_result)
        model.saved.connect(self.show_result)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.show_result()

    # ---- the left column
    def _fit_box(self):
        box = QGroupBox('Fit lines')
        box.setObjectName('fluoFitGroupBox')
        f = QFormLayout(box)
        self.rangeEdit = QLineEdit()
        self.rangeEdit.setObjectName('fluoRangeLineEdit')
        self.rangeEdit.setPlaceholderText('lo:hi, as 5600:7200')
        self.rangeEdit.setToolTip('The line\'s range in eV, as the MCA tab\'s Range: Fit lines fits each spectrum '
                                  'there. Empty: the sums only, no fit (no range is guessed)')
        f.addRow('Range (eV)', self.rangeEdit)
        self.recommendedCheck = QCheckBox('From the conditions')
        self.recommendedCheck.setObjectName('fluoRecommendedCheckBox')
        self.recommendedCheck.setToolTip('Fit lines with the method the rule table chooses from the conditions (the '
                                         'preference "mca_fit_recommended", off by default, #485); off: the reader\'s '
                                         'fit. Read from the preferences when a file opens')
        f.addRow(self.recommendedCheck)
        self.elementsCheck = QCheckBox('Per element')
        self.elementsCheck.setObjectName('fluoElementsCheckBox')
        self.elementsCheck.setToolTip('After the sum, each detector element\'s line fitted on its own (fitbench\'s '
                                      'method, #570), on a file of several elements. Read from the preferences when a '
                                      'file opens')
        f.addRow(self.elementsCheck)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('fluoXComboBox')
        for text, key in (('Frame', 'frame'), ('Qz', 'qz'), ('Energy', 'energy')):
            self.xCombo.addItem(text, key)
        self.xCombo.setToolTip('What I is drawn against, and the x column Export writes (display: no number changes)')
        f.addRow('x', self.xCombo)
        self.fitButton = QPushButton('Fit lines')
        self.fitButton.setObjectName('fluoFitPushButton')
        self.fitButton.setToolTip('Fit the series again with the settings on show; while it fits, "Stop fitting" '
                                  'ends it at once (the fit runs in a process of its own)')
        f.addRow(self.fitButton)
        self.rangeEdit.editingFinished.connect(self.range_typed)
        self.recommendedCheck.toggled.connect(lambda on: self.model.change(recommended=bool(on)))
        self.elementsCheck.toggled.connect(lambda on: self.model.change(elements=bool(on)))
        self.xCombo.currentIndexChanged.connect(lambda _i: self.model.change(x=self.xCombo.currentData()))
        self.fitButton.clicked.connect(self.fit_clicked)
        return box

    def _exafs_box(self):
        box = QGroupBox('EXAFS')
        box.setObjectName('fluoExafsGroupBox')
        QFormLayout(box)
        return box                                    # Task 7 fills it

    # ---- the right side
    def _xfntr_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(QLabel('Spectrum'))
        self.pick = QSpinBox()
        self.pick.setObjectName('fluoCheckSpinBox')
        self.pick.setToolTip('The spectrum the Fit check\'s (b) and the Elements page show, counted from 0 in the '
                             'order of the series')
        top.addWidget(self.pick)
        top.addStretch(1)
        v.addLayout(top)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('fluoReduceTabs')
        c, self.figI, self.canI = figure_card('Each spectrum\'s line against x', height=320)
        c.setObjectName('fluoCurveCard')
        c.setToolTip('The reader\'s fit (●, the value saved and exported) and XeRay\'s beside it (×), each ± its '
                     'error; before a fit, the window sums. Qc dotted where typed')
        self.tabs.addTab(c, 'I(Qz)')
        c2, self.figC, self.canC = figure_card('The fit, checked four ways', height=420)
        c2.setObjectName('fluoCheckCard')
        import mcacheck
        c2.setToolTip(mcacheck.FIT_CHECK.tip)
        self.tabs.addTab(c2, 'Fit check')
        self.elementsTab, self.figE, self.canE = figure_card('Each element at the spectrum picked', height=420)
        self.elementsTab.setObjectName('fluoElementsCard')
        self.elementsTab.setToolTip(mcacheck.ELEMENTS.tip)
        self.tabs.addTab(self.elementsTab, 'Elements')
        from views import mcameta as metaview
        self.metaTab = QWidget()
        mv = QVBoxLayout(self.metaTab)
        mv.setContentsMargins(0, 0, 0, 0)
        self.metaCombo = QComboBox()
        self.metaCombo.setObjectName('fluoMetaComboBox')
        for p in metaview.ELEMENT_CHECKS:
            self.metaCombo.addItem(p.name)
        self.metaCombo.setToolTip(metaview.PICK_TIP)
        mv.addWidget(self.metaCombo)
        c3, self.figM, self.canM = figure_card(metaview.NAME, height=380)
        c3.setObjectName('fluoMetaCard')
        c3.setToolTip(metaview.TIP)
        mv.addWidget(c3, 1)
        self.tabs.addTab(self.metaTab, metaview.NAME)
        self.altTab = QWidget()
        av = QVBoxLayout(self.altTab)
        self.altLabel = QLabel(metaview.ALT_WAITS)
        self.altLabel.setObjectName('fluoAltLabel')
        self.altLabel.setWordWrap(True)
        self.altLabel.setToolTip(metaview.ALT_TIP)
        av.addWidget(self.altLabel)
        av.addStretch(1)
        self.tabs.addTab(self.altTab, metaview.ALT_NAME)
        v.addWidget(self.tabs, 1)
        self.pick.valueChanged.connect(self.draw_xfntr)
        self.metaCombo.currentIndexChanged.connect(self.draw_meta)
        return w

    def _exafs_view(self):
        w = QWidget()
        w.setObjectName('fluoExafsView')
        QVBoxLayout(w)
        return w                                      # Task 7 fills it

    # ---- events
    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.show_result()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)

    def sync(self):
        st = self.model.settings
        for wdg, setter, value in ((self.rangeEdit, self.rangeEdit.setText, str(st.get('range_ev') or '')),
                                   (self.recommendedCheck, self.recommendedCheck.setChecked,
                                    bool(st.get('recommended'))),
                                   (self.elementsCheck, self.elementsCheck.setChecked, bool(st.get('elements'))),
                                   (self.xCombo, self.xCombo.setCurrentIndex,
                                    max(self.xCombo.findData(st.get('x', 'qz')), 0))):
            wdg.blockSignals(True)
            setter(value)
            wdg.blockSignals(False)
        self.show_result()

    def range_typed(self):
        text = self.rangeEdit.text().strip()
        if text:
            try:
                parse_range(text)
            except ValueError as e:
                self.typed_error = 'Range (eV): %s' % e     # kept: show_result says it over the status
                self.status.setText(self.typed_error)
                return
        self.typed_error = ''
        self.model.change(range_ev=text)

    def fit_clicked(self):
        m = self.model
        if m.running:
            m.stop()
            return
        m.reset()
        m.reduce()

    def save(self):
        try:
            rid = self.model.save()
        except Exception as e:                     # noqa: BLE001 (said on the page)
            self.status.setText('Not saved: %s' % e)
            return
        self.status.setText('Saved %s' % rid if rid else 'Nothing to save')

    def export(self):
        m = self.model
        start = os.path.join(m.out_dir or '', os.path.splitext(os.path.basename(m.spec or 'fluorescence'))[0])
        stem, _f = QFileDialog.getSaveFileName(self, 'Export the result', start, 'Text files (*.txt)')
        if stem:
            self.export_to(os.path.splitext(stem)[0])

    def export_to(self, stem):
        os.makedirs(os.path.dirname(stem) or '.', exist_ok=True)
        try:
            paths = self.model.export(stem)
        except Exception as e:                     # noqa: BLE001 (said on the page)
            self.status.setText('Not exported: %s' % e)
            return []
        self.status.setText('Written: %s' % ', '.join(os.path.basename(p) for p in paths))
        return paths

    # ---- drawing
    def show_result(self, *_a):
        m = self.model
        r = m.result
        exafs = (r.mode == 'exafs') if r is not None else bool(m.exp is not None and m.scans and
                                                                mode_of(m.exp, m.scans) == 'exafs')
        self.stack.setCurrentIndex(1 if exafs else 0)
        self.exafsBox.setVisible(exafs)
        self.fitButton.setText('Stop fitting' if m.running else 'Fit lines')
        self.saveButton.setEnabled(r is not None and m.current())
        self.exportButton.setEnabled(r is not None)
        self.status.setText(self.typed_error or status_text(m))
        self.prov.setText(provenance(m))
        self.notices.clear()
        for text, _level in (r.notices if r is not None else []):
            it = QListWidgetItem(text)
            it.setToolTip(text)
            self.notices.addItem(it)
        if exafs:
            self.draw_exafs()
        else:
            n = len(r.flu.spectra) if r is not None and r.flu is not None else 0
            self.pick.blockSignals(True)
            self.pick.setRange(0, max(n - 1, 0))
            self.pick.blockSignals(False)
            self.draw_xfntr()

    def check_state(self):
        """The Fit check's state of the result on show, everything in it made in the job (fitlines.check_base,
        check_fits, check_x for each x column, elements_point for each spectrum); here only picked among: the spectrum
        on show, the x column, Qc."""
        r = self.model.result
        if r is None or r.mode != 'xfntr' or r.check is None:
            return None
        st = dict(r.check)
        n = len(st['spectra'])
        st.update(qc=self.model.settings.get('qc'), picked=min(self.pick.value(), max(n - 1, 0)),
                  nums=list(range(n)), b_element=None, elements_at=None, elements_stale=None, method='')
        if r.check_rows is not None:
            st['rows'] = r.check_rows[self.model.settings.get('x', 'qz')]
        pts = r.element_points
        if r.elements is not None and pts is not None:
            st['elements_at'] = lambda i: pts[i] if 0 <= i < len(pts) else None
            st['elements_stale'] = lambda i: ''
            st['method'] = r.elements.method
        return st

    def draw_xfntr(self, *_a):
        self.draw_curve()
        self.draw_check()
        self.draw_elements()
        self.draw_meta()

    def draw_curve(self):
        from lss_core import fitlines
        m, r = self.model, self.model.result
        self.figI.clf()
        ax = self.figI.add_subplot(111)
        if r is None or r.flu is None or not r.flu.rows:
            message_on(ax, status_text(m) or 'No result')
            self.canI.draw_idle()
            return
        rows = np.asarray(r.flu.rows, float)
        i = X_KEYS.index(m.settings.get('x', 'qz'))
        fitted = rows.shape[1] >= 7
        ax.errorbar(rows[:, i], rows[:, 3], rows[:, 4], fmt='o-', ms=3, lw=0.8, color='k',
                    label="reader's fit" if fitted else 'window sum')
        if fitted:
            ax.errorbar(rows[:, i], rows[:, 5], rows[:, 6], fmt='x:', ms=4, lw=0.8, color='#d23', label='XeRay')
        qc = m.settings.get('qc')
        if qc and X_KEYS[i] == 'qz':
            ax.axvline(float(qc), ls=':', color='0.5', lw=0.8)
        if m.settings.get('log', True) and np.any(rows[:, 3] > 0):
            ax.set_yscale('log')
        ax.set_xlabel(fitlines.X_LABELS[i])
        ax.set_ylabel('I')
        ax.legend(fontsize=7, frameon=False)
        self.canI.draw_idle()

    def draw_check(self):
        import mcacheck
        self.figC.clf()
        st = self.check_state()
        if st is None:
            message_on(self.figC.add_subplot(111), status_text(self.model) or 'Reduce a series to check its fit')
        else:
            mcacheck.FIT_CHECK.draw(mcacheck.FIT_CHECK.build(self.figC), st)
        self.canC.draw_idle()

    def draw_elements(self):
        import mcacheck
        self.figE.clf()
        st = self.check_state()
        r = self.model.result
        if st is None or r is None or r.elements is None:
            message_on(self.figE.add_subplot(111), 'Per-element fits: a file of several elements, "Per element" '
                                                   'ticked, and Fit lines run')
        else:
            mcacheck.ELEMENTS.draw(mcacheck.ELEMENTS.build(self.figE), st)
        self.canE.draw_idle()

    def draw_meta(self, *_a):
        from views import mcameta as metaview
        r = self.model.result
        self.figM.clf()
        layout = metaview.ELEMENT_CHECKS[max(self.metaCombo.currentIndex(), 0)]
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        d = r.elements if r is not None else None
        meta = r.meta if d is not None else None          # lss_core.mcameta.element_checks, made in the job
        xlabel = metaview.XLABELS[xkey]
        if meta is not None:
            xkey, xlabel = metaview.x_axis(meta, xkey)
        st = dict(meta=meta, xkey=xkey, xlabel=xlabel, method=d.method if d is not None else '', why='')
        text = metaview.message(st)
        if text:
            message_on(self.figM.add_subplot(111), text)
        else:
            layout.draw(layout.build(self.figM), st)
        self.canM.draw_idle()

    def draw_exafs(self):
        """Task 7."""
```

Two things to read before running, not to guess: `mcacheck.FIT_CHECK.build(fig)` returns the axes dict its `draw`
takes (it does: `Layout.build(fig) -> dict of axes`, mcacheck.py:29-36); `views.mcameta.ELEMENT_CHECKS` items are
`mcacheck.Layout`s (`p.name`, `p.build`, `p.draw`). If `metaview.message` reads keys the state above lacks, add
them from `MainWindow.mcaMetaState` (mainwindow.py, about 16062), which this state copies.

- [ ] **Step 3: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py tests/test_expgui_window.py -q -n 4 -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 4: Trail**

`docs/MANUAL_NOTES.md`, under the Fluorescence bullet of Task 5:

```markdown
    - Reduce & fit: type **Range (eV)** and Fit lines runs as the MCA tab's does (`lss_core.fitlines`: the same rows,
      command and messages), in a process of its own; **Stop fitting** ends it at once. **From the conditions** and
      **Per element** are read from the preferences when a file opens. Tabs: I(Qz) (the reader's fit and XeRay's),
      Fit check, Elements, Element checks; Alternative fits waits for fitbench's function. With no range, only the
      sums are shown: no range is guessed. A range that cannot be read is said until one is. Caveat: the
      per-element spectra are the core's, normalised per element as the sum.
    - Save writes the result with its recipe into the workbook in the output folder (a fitted result saves by itself,
      once per series and settings); Export writes `_flu.txt` and its companions as the MCA tab's Export.
```

`docs/OUTPUT_DECISIONS.md`, the Defaults table, after Task 4's rows:

```markdown
| Experiment layout: Fit lines only with a range (#399) | no range typed: the sums only, nothing fitted or saved by itself | the layout's XFNTR rows are the window sums until a range is typed; before: no layout page | no default range without real data (rule 16; the owner's rule: no default not given) | O (2026-12-10: no verdict or default not given) | `expgui/fluo.py` `fluo_job`; `tests/test_expgui_fluo.py` | 2026-12-10 |
```

- [ ] **Step 5: Commit**

```bash
git add expgui/fluo.py tests/test_expgui_fluo.py docs/MANUAL_NOTES.md docs/OUTPUT_DECISIONS.md
git commit -m "Fluorescence: Reduce & fit for XFNTR, Fit lines with Stop, its Fit check, Elements and Element checks (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: Reduce & fit, EXAFS: the box, mu(E), I0 and IF, Save, the Athena/Larch export

**Files:**
- Modify: `expgui/fluo.py` (`ReducePage._exafs_box`, `_exafs_view`, `draw_exafs`, `sync`), `docs/MANUAL_NOTES.md`
  (the EXAFS line)
- Test: `tests/test_expgui_fluo.py` (append)

**Interfaces:**
- Consumes: Task 3's `Experiment.exafs`, `exafs.default_box`, `exafs.COLUMNS`; Task 5's `fluo_job` (EXAFS branch),
  `FluoModel.export`; Task 6's `ReducePage`.
- Produces: `ReducePage.boxEdit` ('fluoExafsBoxLineEdit'), `ReducePage.fittedCheck` ('fluoExafsFittedCheckBox'),
  `ReducePage.box_typed()`, `ReducePage.figMu`, `ReducePage.figIF` (cards 'fluoExafsMuCard', 'fluoExafsCountsCard'),
  `ReducePage.canMu`, `ReducePage.canIF`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_expgui_fluo.py`:

```python
def _escan(tmp_path):
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['escan'])
    d = m.get('escan')                         # the DataSet (Manifest.run would evaluate its call)
    return m.spec_path(d), list(d.scans)


def test_exafs_on_the_page_equals_the_core_saved_and_exported(qapp, recorder, tmp_path):
    from lss_core import exafs as ex
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        assert m.result.mode == 'exafs' and page.stack.currentIndex() == 1
        # the synthetic run starts at 6.21 keV, an edge of the table (Nd L3, 6.208 keV): the default box is its
        # line ± 0.275 keV, which holds the run's line (5.0 keV), so the first reduce sums it and saves it
        box = ex.default_box(Experiment(spec), scans)
        assert m.result.exafs is not None and m.result.exafs_window == pytest.approx(box)
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == 1
        page.boxEdit.setText('4.8:5.2')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        r = m.result
        assert m.settings['exafs_window'] == (4.8, 5.2) and r.exafs is not None
        want = Experiment(spec).exafs(scans, window=(4.8, 5.2), channels=None, monitor='Monc', monitor_gain=True,
                                      absorbers='point', errors=None)
        np.testing.assert_array_equal(r.exafs.rows, want.rows)
        assert page.figMu.axes and page.figIF.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('exafs')) == 2 and m.last_saved          # the default box's and the typed box's
        _call, res, _used, _pts = live.remake(r.recipe, scans, Experiment(spec))
        np.testing.assert_array_equal(res.rows, r.exafs.rows)
        paths = page.export_to(str(tmp_path / 'export' / 'e'))
        assert paths == [str(tmp_path / 'export' / 'e_exafs.txt')] and os.path.exists(paths[0])
        with open(paths[0]) as f:
            assert f.readline().startswith('# LSS_Reader EXAFS output')
    finally:
        w.close()
    assert recorder.exceptions == []
```

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider -k exafs`
Expected: FAIL, `AttributeError: 'ReducePage' object has no attribute 'boxEdit'`.

- [ ] **Step 2: The EXAFS controls and panel**

In `expgui/fluo.py`, replace `ReducePage._exafs_box`, `_exafs_view` and `draw_exafs`:

```python
    def _exafs_box(self):
        box = QGroupBox('EXAFS')
        box.setObjectName('fluoExafsGroupBox')
        f = QFormLayout(box)
        self.boxEdit = QLineEdit()
        self.boxEdit.setObjectName('fluoExafsBoxLineEdit')
        self.boxEdit.setPlaceholderText('the edge\'s line ± 0.275')
        self.boxEdit.setToolTip('The energies (keV, lo:hi) the line\'s counts are summed over at each point. Empty: '
                                'the line of the edge nearest the scan\'s start energy ± 0.275 keV '
                                '(lss_core.exafs.default_box, the batch tool\'s box); a scan with no edge of the '
                                'table near its start needs one typed')
        f.addRow('Box (keV)', self.boxEdit)
        self.fittedCheck = QCheckBox('Fit each point')
        self.fittedCheck.setObjectName('fluoExafsFittedCheckBox')
        self.fittedCheck.setToolTip('Each point\'s line fitted (Fit lines, lss_core.exafs.fitted) instead of summed '
                                    'over the box; slower')
        f.addRow(self.fittedCheck)
        self.boxEdit.editingFinished.connect(self.box_typed)
        self.fittedCheck.toggled.connect(lambda on: self.model.change(exafs_fit=bool(on)))
        return box

    def box_typed(self):
        text = self.boxEdit.text().strip()
        if not text:
            self.typed_error = ''
            self.model.change(exafs_window=None)
            return
        try:
            box = parse_range(text)
        except ValueError as e:
            self.typed_error = 'Box (keV): %s' % e       # kept over the redraw, as the Range's
            self.status.setText(self.typed_error)
            return
        self.typed_error = ''
        self.model.change(exafs_window=box)

    def _exafs_view(self):
        w = QWidget()
        w.setObjectName('fluoExafsView')
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        c1, self.figMu, self.canMu = figure_card('mu(E) of each scan', height=300)
        c1.setObjectName('fluoExafsMuCard')
        c1.setToolTip('mu = IF / I0 at each point ± its error (lss_core.exafs; the absorbers and the monitor as the '
                      'notes say), each scan in its colour')
        v.addWidget(c1, 3)
        c2, self.figIF, self.canIF = figure_card('I0 and IF against energy', height=200)
        c2.setObjectName('fluoExafsCountsCard')
        c2.setToolTip('I0, the monitor (left axis), and IF, the line\'s counts in the box (right axis), at each '
                      'point')
        v.addWidget(c2, 2)
        return w

    def draw_exafs(self):
        from views.plot import SCAN_COLOURS
        r = self.model.result
        self.figMu.clf()
        self.figIF.clf()
        ax, ax0 = self.figMu.add_subplot(111), self.figIF.add_subplot(111)
        if r is None or r.exafs is None:
            text = status_text(self.model) or 'No EXAFS curve'
            message_on(ax, text)
            message_on(ax0, '')
            self.canMu.draw_idle()
            self.canIF.draw_idle()
            return
        rows = np.asarray(r.exafs.rows, float)
        sc = np.atleast_1d(np.asarray(r.exafs.scans))
        groups = [(s, rows[sc == s]) for s in sorted(set(sc.tolist()))] if len(sc) == len(rows) else [(None, rows)]
        ax1 = ax0.twinx()
        for k, (s, g) in enumerate(groups):
            col = SCAN_COLOURS[k % len(SCAN_COLOURS)]
            label = 'S# %d' % s if s is not None else 'all'
            ax.errorbar(g[:, 0], g[:, 3], g[:, 4], fmt='o-', ms=2, lw=0.8, color=col, label=label)
            ax0.plot(g[:, 0], g[:, 1], '-', lw=0.8, color=col)
            ax1.plot(g[:, 0], g[:, 2], ':', lw=0.8, color=col)
        ax.set_xlabel('Energy (eV)')
        ax.set_ylabel('mu')
        ax.legend(fontsize=7, frameon=False)
        ax0.set_xlabel('Energy (eV)')
        ax0.set_ylabel('I0 (—)')
        ax1.set_ylabel('IF (···)')
        self.canMu.draw_idle()
        self.canIF.draw_idle()
```

In `sync`, add the two EXAFS controls to the loop:
`(self.boxEdit, self.boxEdit.setText, '%g:%g' % tuple(st['exafs_window']) if st.get('exafs_window') else '')` and
`(self.fittedCheck, self.fittedCheck.setChecked, bool(st.get('exafs_fit')))`.

Check by reading `lss_core/exafs.py`'s `ExafsResult` whether `scans` holds one scan number per row (what `save`'s
`len(set(self.scans))` suggests) or one per scan: `draw_exafs` handles both; `FluoModel.export` uses only
`set(scans)`.

- [ ] **Step 3: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py tests/test_fluo_core.py -q -n 4 -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 4: Trail**

`docs/MANUAL_NOTES.md`, under the Fluorescence bullet, after the Reduce & fit lines:

```markdown
    - EXAFS: **Box (keV)** empty sums the edge's line ± 0.275 keV (a scan with no edge near its start needs one
      typed); **Fit each point** fits instead. Export writes `_exafs.txt` for Athena and Larch, the scans merged.
```

- [ ] **Step 5: Commit**

```bash
git add expgui/fluo.py tests/test_expgui_fluo.py docs/MANUAL_NOTES.md
git commit -m "Fluorescence: Reduce & fit for energy scans, the EXAFS curve, saved and exported for Athena and Larch (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 8: Dynamics: the fluorescence burn test, and the tree's burn on its page

**Files:**
- Modify: `expgui/fluo.py` (append `dynamics_job`, `DynamicsPage`; `PAGES` gains 'dynamics'), `expgui/window.py`
  (`tree_clicked`, about line 616), `docs/MANUAL_NOTES.md` (the Dynamics line)
- Test: `tests/test_expgui_fluo.py` (append)

**Interfaces:**
- Consumes: Task 4's `Experiment.burn_fluorescence`, `burn.fluorescence_script`, `live` method
  'burn_fluorescence', `series.burn_kind`, `synthetic.mca_burn.write`; `burn.plot(res, fig, title='',
  residuals=False, fontsize=None)`, `BurnResult.summary()`.
- Produces: `fluo.dynamics_job(exp, scans, kw) -> BurnResult`; `DynamicsPage` (objectName 'fluoDynamicsPage';
  `combo`, `windowEdit`, `runButton`, `summary`, `status`, `fig`; `result`, `running`, `last_saved`; `kwargs() ->
  dict`, `run()`, `choose_series(scans)`); the window's tree calls `choose_series` of any target page that has it.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_expgui_fluo.py`:

```python
def _burn(tmp_path, **kw):
    from synthetic import mca_burn
    spec, _truth = mca_burn.write(tmp_path / 'b', **kw)
    return spec


def test_dynamics_runs_the_burn_test_equal_to_the_core_and_saves_it_once(qapp, recorder, tmp_path):
    spec = _burn(tmp_path, npts=10, decay=0.01)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        assert [s['kind'] for s in m.series] == ['burn-fluo']
        page = w.pages[('fluorescence', 'dynamics')]
        assert page.combo.itemData(0) == [1]
        w.goto('fluorescence', 'dynamics')
        page.windowEdit.setText('6.0:6.8')
        page.run()
        _settle(qapp)
        assert page.result is not None and page.result.kind == 'fluorescence'
        want = Experiment(spec).burn_fluorescence([1], window=(6.0, 6.8))
        np.testing.assert_allclose(page.result.values['intensity'][0], want.values['intensity'][0], rtol=1e-12)
        assert page.summary.text().startswith('Burn test, scan 1 (fluorescence)') and page.fig.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('burn test')) == 1 and page.last_saved
        page.run()
        _settle(qapp)
        assert len(workbook.Workbook(m.workbook_path()).results('burn test')) == 1
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_tree_puts_a_fluorescence_burn_on_dynamics(qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QTreeWidgetItem
    from expgui import window as W
    spec = _burn(tmp_path, npts=6)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        it = QTreeWidgetItem(['S# 1 · burn-fluo'])
        it.setData(0, W.CELL_ROLE, ('fluorescence', 'dynamics'))
        it.setData(0, W.CELL_ROLE + 1, [1])
        w.real = True
        w.tree_clicked(it)
        _settle(qapp)
        page = w.pages[('fluorescence', 'dynamics')]
        assert page.combo.currentData() == [1] and (page.result is not None or page.status.text())
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_burn_of_a_file_closed_meanwhile_is_dropped(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = F.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(F, 'dynamics_job', slow)
    spec = _burn(tmp_path, npts=6)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1', [1], 'burn-fluo')])
    page = F.DynamicsPage(m)
    page.windowEdit.setText('6.0:6.8')
    page.run()
    assert page.running
    m.open(_xf(tmp_path), str(tmp_path / 'out2'), [])                 # another file while it runs
    gate.set()
    _settle(qapp)
    assert page.result is None and not page.running and recorder.exceptions == []
```

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider -k "dynamics or burn"`
Expected: FAIL (`AttributeError: module 'expgui.fluo' has no attribute 'dynamics_job'`).

- [ ] **Step 2: Write `DynamicsPage`**

Append to `expgui/fluo.py` (before `PAGES`), and make `PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics':
DynamicsPage}`:

```python
# ---------------------------------------------------------------- Dynamics
def dynamics_job(exp, scans, kw):
    """``Experiment.burn_fluorescence(scans, **kw)``, in the page's worker thread (only the arguments are read)."""
    return exp.burn_fluorescence(scans, **kw)


class DynamicsPage(QWidget):
    """Fluorescence › Dynamics: a fluorescence burn test, the line of a series' spectra against time and the burn
    test's verdict (``Experiment.burn_fluorescence``: lss_core.dynamics.run, then burn.analyse with the burn test's
    own defaults), saved once per series and settings as a 'burn test' item with its recipe."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoDynamicsPage')
        self.history = None
        self.result = None
        self.error = None
        self.running = False
        self.saved_keys = {}
        self.last_saved = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Dynamics', 'A fluorescence line against time, and the burn test\'s '
                                 'verdict (Experiment.burn_fluorescence)')
        box = QGroupBox('Burn test')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('fluoDynamicsComboBox')
        self.combo.setToolTip('The fluorescence burn scans the open file has (an ascan ih of the Vortex alone, routed '
                              '"burn-fluo"), then the series on show on the other Fluorescence pages')
        f.addRow('Series', self.combo)
        self.windowEdit = QLineEdit()
        self.windowEdit.setObjectName('fluoDynamicsWindowLineEdit')
        self.windowEdit.setPlaceholderText('lo:hi keV')
        self.windowEdit.setToolTip('The line\'s range in keV for Fit lines on each spectrum. Empty: Reduce & fit\'s '
                                   'Range when one is typed, else the strongest line (lss_core.dynamics, said in the '
                                   'notes)')
        f.addRow('Line (keV)', self.windowEdit)
        self.runButton = QPushButton('Run')
        self.runButton.setObjectName('fluoDynamicsRunPushButton')
        self.runButton.setToolTip('Fit the line of every spectrum of the series and test it for a change in time, as '
                                  'every burn test is tested (lss_core.burn.analyse: the threshold 5 %, 95 % '
                                  'confidence)')
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('fluoDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip('The burn test\'s summary (BurnResult.summary, the main window\'s words)')
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('fluoDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('The line against time, with its trends', height=360)
        c.setObjectName('fluoDynamicsCard')
        c.setToolTip('The reader\'s fit of the line in each spectrum ± its error against the middle of its exposure, '
                     'with the trend models fitted (lss_core.burn.plot)')
        h.addWidget(c, 1)
        self.runButton.clicked.connect(self.run)
        model.seriesChanged.connect(self.refill)
        self.refill()

    def refill(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        for s in self.model.series:
            if s['kind'] == 'burn-fluo':
                self.combo.addItem(s['label'], list(s['scans']))
        self.combo.addItem('The series on show', None)
        self.combo.blockSignals(False)
        self.result, self.error = None, None
        self.draw()

    def choose_series(self, scans):
        """Put ``scans`` on show here and run (the window's tree: a burn chosen in the Data dock)."""
        k = self.combo.findData(list(scans))
        if k < 0:
            self.combo.addItem(series_label(scans), list(scans))
            k = self.combo.count() - 1
        self.combo.setCurrentIndex(k)
        self.run()

    def scans(self):
        d = self.combo.currentData()
        return list(d) if d else list(self.model.scans)

    def kwargs(self):
        """Experiment.burn_fluorescence's keywords: the line's range and Fit lines' options as Reduce & fit has
        them."""
        st = self.model.settings
        text = self.windowEdit.text().strip()
        if text:
            window = parse_range(text)
        elif str(st.get('range_ev') or '').strip():
            lo, hi = parse_range(st['range_ev'])
            window = (lo / 1000.0, hi / 1000.0)
        else:
            window = None
        lo_ = st.get('line_options') or {}
        return dict(window=window, options=st.get('fit_options') if window is not None else None,
                    channels=st.get('channels'), monitor=st.get('monitor'), errors=st.get('errors'),
                    poisson=bool(st.get('poisson', True)), detector_width=lo_.get('detector_width'),
                    noise_kev=float(lo_.get('noise_kev', 0.12)), strip_escapes=lo_.get('strip_escape', True))

    def run(self):
        m = self.model
        scans = self.scans()
        if m.exp is None or not scans:
            self.status.setText('Choose a series: a burn scan, or a series on show')
            return
        if self.running:
            return
        try:
            kw = self.kwargs()
        except ValueError as e:
            self.status.setText('Line (keV): %s' % e)
            return
        self.running = True
        self.status.setText('Fitting the line of %s…' % series_label(scans))
        exp = m.exp
        w = Worker(lambda: dynamics_job(exp, scans, kw))
        w.exp, w.scans, w.kw = exp, scans, kw
        w.done.connect(self._done)          # a slot, not a lambda: the page may go first
        w.start()

    @pyqtSlot(object)
    def _done(self, out):
        w = self.sender()
        self.running = False
        if w is None or w.exp is not self.model.exp:           # another file meanwhile: dropped
            self.draw()
            return
        if isinstance(out, Exception):
            self.result, self.error = None, out
        else:
            self.result, self.error = out, None
            try:
                self.save(w.scans, w.kw)
            except Exception as e:                 # noqa: BLE001 (said on the page)
                self.error = e
        self.draw()

    def save(self, scans, kw):
        """The burn test into the workbook in the output folder, once per series and settings, with its recipe."""
        from lss_core import burn, live, workbook
        recipe = burn.fluorescence_script(scans, **kw)
        key = (tuple(scans), recipe)
        if key in self.saved_keys:
            return self.saved_keys[key]
        kind, its = live.item_for(live.parse(recipe), self.result, scans)
        wb = workbook.Workbook(self.model.workbook_path())
        same = wb.find_content(workbook.content_key(kind, **its[0]))
        rid = same if same is not None else wb.add_result(kind, recipe=recipe, origin='auto', **its[0])
        if same is None:
            wb.save()
        self.saved_keys[key] = rid
        self.last_saved = rid
        self.model.saved.emit(str(rid))
        return rid

    def draw(self):
        from lss_core import burn
        self.fig.clf()
        r = self.result
        if r is None:
            self.summary.setText('')
            text = str(self.error) if self.error is not None else ('Running…' if self.running else
                                                                   'Choose a series and Run')
            self.status.setText(text)
            message_on(self.fig.add_subplot(111), text)
        else:
            burn.plot(r, self.fig, title='S# %d · fluorescence burn' % r.scan)
            self.summary.setText(r.summary())
            self.status.setText('saved %s' % self.last_saved if self.last_saved else '')
        self.can.draw_idle()
```

- [ ] **Step 3: The tree's burn on its page**

In `expgui/window.py`, `tree_clicked`, between the refl Dynamics branch and the `else:`:

```python
            elif hasattr(self.pages.get(cell), 'choose_series'):    # a burn of another experiment: on its page
                self.pages[cell].choose_series(scans)
```

- [ ] **Step 4: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_fluo.py tests/test_expgui_window.py tests/test_fluo_core.py -q -n 4 -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 5: Trail**

`docs/MANUAL_NOTES.md`, under the Fluorescence bullet, after the EXAFS line:

```markdown
    - Dynamics: **Run** fits the line in every spectrum of a burn scan (or the series on show) and tests it as every
      burn test (5 %, 95 %); **Line (keV)** empty takes Reduce's range, else the strongest line. Saved as a burn test.
```

- [ ] **Step 6: Commit**

```bash
git add expgui/fluo.py expgui/window.py tests/test_expgui_fluo.py docs/MANUAL_NOTES.md
git commit -m "Fluorescence: Dynamics, the fluorescence burn test; the tree puts such a burn on its page (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 9: Compare: XFNTR and EXAFS curves, a linear ratio, normalised at Qc

**Files:**
- Modify: `lss_core/compare.py` (append `normalise_at`), `expgui/base.py` (`ComparePage.item_axes`, `curve`;
  `refresh`, `ratios`, `draw` use them), `expgui/fluo.py` (append `ComparePage`; `PAGES` gains 'compare'),
  `docs/MANUAL_NOTES.md` (the Compare line)
- Test: `tests/test_fluo_core.py`, `tests/test_expgui_base.py`, `tests/test_expgui_fluo.py` (append)

**Interfaces:**
- Consumes: `base.ComparePage`, `compare.linear_ratio`, the workbook's 'fluorescence' and 'exafs' items (Tasks 3, 5).
- Produces: `compare.normalise_at(curve, x0) -> array`; `base.ComparePage.item_axes(row) -> (x, y)`,
  `base.ComparePage.curve(entry) -> array`; `fluo.ComparePage` (objectName 'fluoComparePage'; `kindCombo`,
  `xCombo`, `yCombo`, `qcCheck`, `qcEdit`).

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_fluo_core.py`:

```python
def test_normalise_at():
    from lss_core import compare
    c = compare.normalise_at([[0.0, 2.0, 0.2], [1.0, 4.0, 0.4], [2.0, 6.0, 0.6]], 0.5)
    np.testing.assert_allclose(c, [[0.0, 2 / 3, 0.2 / 3], [1.0, 4 / 3, 0.4 / 3], [2.0, 2.0, 0.2]])
    assert np.all(np.isnan(compare.normalise_at([[0.0, 1.0, 0.1], [1.0, 1.0, 0.1]], 3.0)[:, 1:]))
    assert np.all(np.isnan(compare.normalise_at([[0.0, 0.0, 0.1], [1.0, 0.0, 0.1]], 0.5)[:, 1:]))
```

Append to `tests/test_expgui_base.py`:

```python
def test_compare_page_hooks_choose_the_columns(qapp, recorder, tmp_path):
    from lss_core import workbook

    class Toy(B.ExperimentModel):
        NAME = 'toy'
    m = Toy()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    wb = workbook.Workbook(m.workbook_path())
    x = np.array([0.0, 1.0, 2.0])
    for k, (y, dy) in enumerate(((1.0, 2.0), (3.0, 4.0))):
        wb.add_result('scan', recipe='', origin='user', scans=[k + 1], label='c%d' % k, columns=['x', 'y', 'dy'],
                      data=np.column_stack([x, x * 0 + y, x * 0 + dy]))
    wb.save()

    class OnDy(B.ComparePage):
        def item_axes(self, row):
            return ('x', 'dy')

        def curve(self, e):
            d = np.asarray(e.data, float)
            return d[:, [0, 2, 2]]
    plain = B.ComparePage(m, 'scan', prefix='toyA')
    hooked = OnDy(m, 'scan', prefix='toyB')
    assert [round(float(r[2][0]), 9) for r in plain.ratios()] == [3.0]
    assert [round(float(r[2][0]), 9) for r in hooked.ratios()] == [2.0]
    assert hooked.columns[hooked.entries[0].rid] == ('x', 'dy')
    assert recorder.exceptions == []
```

(`np` and `B` (`from expgui import base as B`) are imported at the top of `tests/test_expgui_base.py`; the
appended tests use `B.`, never `base.`.)

Append to `tests/test_expgui_fluo.py`:

```python
def test_compare_overlays_saved_xfntr_curves_with_a_ratio_and_qc(qapp, recorder, tmp_path):
    from lss_core import compare
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        m.select(sorted(m.exp.scans))
        for rng in (XF_RANGE, '5700:7100'):
            m.change(range_ev=rng)
            _settle(qapp, m)
            assert m.result.outcome is not None
        page = w.pages[('fluorescence', 'compare')]
        w.goto('fluorescence', 'compare')
        page.refresh()
        qapp.processEvents()
        assert page.list.count() == 2 and len(page.ticked_ids()) == 2
        e0 = page.shown()[0]
        assert page.columns[e0.rid] == ('Qz', 'I')
        ratios = page.ratios()
        assert len(ratios) == 1 and np.all(np.isfinite(ratios[0][2]))
        page.yCombo.setCurrentIndex(page.yCombo.findData('I_xeray'))
        assert page.columns[page.shown()[0].rid] == ('Qz', 'I_xeray')
        qz = np.asarray(e0.data, float)[:, 1]
        qc = float(np.mean(qz[:2]))
        page.qcEdit.setText('%r' % qc)
        page.qcCheck.setChecked(True)
        c = page.curve(page.shown()[0])
        raw = np.asarray(page.shown()[0].data, float)
        np.testing.assert_allclose(c, compare.normalise_at(raw[:, [1, 5, 6]], qc))
        page.kindCombo.setCurrentIndex(page.kindCombo.findData('exafs'))
        assert page.list.count() == 0 and not page.qcCheck.isEnabled()
    finally:
        w.close()
    assert recorder.exceptions == []
```

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_fluo_core.py tests/test_expgui_base.py tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider -k "normalise or hooks or compare"`
Expected: FAIL (`AttributeError: module 'lss_core.compare' has no attribute 'normalise_at'`, and the like).

- [ ] **Step 2: `compare.normalise_at`**

Append to `lss_core/compare.py`:

```python
def normalise_at(curve, x0):
    """``curve`` (columns x, y and, optionally, dy) divided by its y at ``x0`` (linear between the two points around
    it, the points sorted by x), dy likewise: the value at ``x0`` is taken as exact, so the errors stay each point's
    own. All y and dy NaN where ``x0`` is outside the x range the curve covers, or its y there is 0 or not finite.
    For XFNTR curves compared at Qc (#399), where only the shape is compared."""
    c = np.array(curve, float)
    if c.ndim != 2 or not len(c):
        return c
    x, y = c[:, 0], c[:, 1]
    order = np.argsort(x, kind='stable')
    if not x[order[0]] <= x0 <= x[order[-1]]:
        c[:, 1:] = np.nan
        return c
    y0 = float(np.interp(x0, x[order], y[order]))
    if not np.isfinite(y0) or y0 == 0:
        c[:, 1:] = np.nan
        return c
    c[:, 1:] = c[:, 1:] / y0
    return c
```

- [ ] **Step 3: Base's two hooks**

In `expgui/base.py`, `ComparePage`: add after `build_more`:

```python
    def item_axes(self, row):
        """(x, y) names of a workbook 'Saved' row as this page compares it (default: its first two columns,
        ``item_columns``); only curves of the first ticked curve's names are divided."""
        return item_columns(row)

    def curve(self, e):
        """The (N, 2 or 3) array x, y[, dy] this page draws and divides for entry ``e`` (default: its data as
        saved, whose first columns are x, y, dy)."""
        return np.asarray(e.data, float)
```

and use them: in `refresh`, `self.columns = {str(r['id']): self.item_axes(r) for r in wb.results(self.kind)}`; in
`ratios`, `ref = self.curve(shown[0])` and `out.append((e,) + tuple(fn(ref, self.curve(e))))`; in `draw`, the loop's
`d = np.asarray(e.data, float)` becomes `d = self.curve(e)`, and the log check
`any(np.any(self.curve(e)[:, 1] > 0) for e in shown)`. The class docstring gains: "``item_axes`` and ``curve``
choose other columns of the saved items (Fluorescence's x and y)".

- [ ] **Step 4: Fluorescence's Compare page**

Append to `expgui/fluo.py` (before `PAGES`), and make `PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics':
DynamicsPage, 'compare': ComparePage}`:

```python
# ---------------------------------------------------------------- Compare
class ComparePage(base.ComparePage):
    """Fluorescence › Compare: the workbook's saved XFNTR ('fluorescence') or EXAFS ('exafs') curves, ticked to
    overlay, with a linear ratio to the first ticked (base.ComparePage); an XFNTR curve against frame, Qz or energy,
    the reader's I or XeRay's, and optionally normalised at Qc (compare.normalise_at)."""

    def __init__(self, model):
        # Set before the base's __init__, whose first refresh calls item_axes and curve.
        self.xkey, self.ykey, self.qc = 'Qz', 'I', None
        self.names = {}                   # rid -> the item's column names
        super().__init__(model, 'fluorescence', label=None, x_label='Qz', ratio='linear', prefix='fluo',
                         title='Fluorescence · Compare')

    def build_more(self):
        box = QGroupBox('Curves')
        box.setObjectName('fluoCompareGroupBox')
        f = QFormLayout(box)
        self.kindCombo = QComboBox()
        self.kindCombo.setObjectName('fluoCompareKindComboBox')
        self.kindCombo.addItem('XFNTR', 'fluorescence')
        self.kindCombo.addItem('EXAFS', 'exafs')
        self.kindCombo.setToolTip('Which saved results are listed: XFNTR curves (the workbook\'s "fluorescence" '
                                  'items, made here or by the MCA tab\'s Save) or EXAFS curves ("exafs")')
        f.addRow('Kind', self.kindCombo)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('fluoCompareXComboBox')
        for text, key in (('Frame', 'frame'), ('Qz', 'Qz'), ('Energy', 'energy')):
            self.xCombo.addItem(text, key)
        self.xCombo.setCurrentIndex(1)
        self.xCombo.setToolTip('What an XFNTR curve is drawn and divided against')
        f.addRow('x', self.xCombo)
        self.yCombo = QComboBox()
        self.yCombo.setObjectName('fluoCompareYComboBox')
        self.yCombo.addItem("Reader's fit", 'I')
        self.yCombo.addItem('XeRay', 'I_xeray')
        self.yCombo.setToolTip('Which intensity: the reader\'s fit (the value exported) or XeRay\'s beside it')
        f.addRow('y', self.yCombo)
        self.qcCheck = QCheckBox('Normalise at Qc')
        self.qcCheck.setObjectName('fluoCompareQcCheckBox')
        self.qcCheck.setToolTip('Each XFNTR curve divided by its value at Qc (linear between the points around it; '
                                'compare.normalise_at), so that only the shapes are compared; x must be Qz')
        self.qcEdit = QLineEdit()
        self.qcEdit.setObjectName('fluoCompareQcLineEdit')
        self.qcEdit.setPlaceholderText('Qc (1/Å)')
        self.qcEdit.setToolTip('The critical Qz the curves are normalised at')
        f.addRow(self.qcCheck, self.qcEdit)
        self.cards.insertWidget(0, box)
        for wdg in (self.kindCombo, self.xCombo, self.yCombo):
            wdg.currentIndexChanged.connect(self.options_changed)
        self.qcCheck.toggled.connect(self.options_changed)
        self.qcEdit.editingFinished.connect(self.options_changed)

    def options_changed(self, *_a):
        self.kind = self.kindCombo.currentData()
        self.xkey, self.ykey = self.xCombo.currentData(), self.yCombo.currentData()
        try:
            self.qc = float(self.qcEdit.text()) if self.qcCheck.isChecked() else None
        except ValueError:
            self.qc = None
        xfntr = self.kind == 'fluorescence'
        for wdg in (self.xCombo, self.yCombo, self.qcCheck, self.qcEdit):
            wdg.setEnabled(xfntr and (wdg not in (self.qcCheck, self.qcEdit) or self.xkey == 'Qz'))
        self.refresh()

    def _want(self):
        if self.kind == 'exafs':
            return ('energy_eV', 'mu', 'mu_err')
        return (self.xkey, self.ykey, 'd' + self.ykey)

    @staticmethod
    def _names(row):
        return [c.strip() for c in str(row.get('columns') or '').split(',') if c.strip()]

    def item_axes(self, row):
        names = self._names(row)
        x, y, _dy = self._want()
        return (x if x in names else '', y if y in names else '')

    def read_more(self, wb):
        self.names = {str(r['id']): self._names(r) for r in wb.results(self.kind)}

    def curve(self, e):
        names = self.names.get(e.rid, [])
        d = np.asarray(e.data, float)
        x, y, dy = self._want()
        if x not in names or y not in names:
            return np.empty((0, 3))
        c = np.column_stack([d[:, names.index(x)], d[:, names.index(y)],
                             d[:, names.index(dy)] if dy in names else np.full(len(d), np.nan)])
        if self.kind == 'fluorescence' and self.qc is not None and self.xkey == 'Qz':
            from lss_core import compare
            c = compare.normalise_at(c, self.qc)
        return c
```

- [ ] **Step 5: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_fluo_core.py tests/test_expgui_base.py tests/test_expgui_fluo.py tests/test_expgui_align.py tests/test_expgui_refl.py tests/test_compare.py -q -n 4 -p no:cacheprovider`
Expected: all pass (Alignment's Compare is unchanged: the hooks' defaults are the old code).

- [ ] **Step 6: Trail**

`docs/MANUAL_NOTES.md`, under the Fluorescence bullet, after the Dynamics line:

```markdown
    - Compare overlays saved XFNTR or EXAFS curves with a linear ratio; **Normalise at Qc** divides each by its value
      at Qc (x Qz only).
```

- [ ] **Step 7: Commit**

```bash
git add lss_core/compare.py expgui/base.py expgui/fluo.py tests/test_fluo_core.py tests/test_expgui_base.py \
  tests/test_expgui_fluo.py docs/MANUAL_NOTES.md
git commit -m "Fluorescence: Compare, saved XFNTR and EXAFS curves with a linear ratio, normalised at Qc (#399)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 10: The private real-data test and the trail

**Files:**
- Create: `tests/test_private_expgui_fluo.py`, `docs/notes/2026-12-10-expgui-fluorescence.md`
- Modify: `docs/COMPARISONS.md` (the next free C number after merging `origin/main`; C137 when written),
  `docs/gui/experiment_layout.md` (after the "Alignment & beam is functional too" bullet, about line 14). The
  MANUAL_NOTES lines and OUTPUT_DECISIONS rows went in with Tasks 3 to 9, each in its own commit (rule 11).

**Interfaces:**
- Consumes: everything above; `tests/private_data.py` (`bu()`, `private()`); `sweep.dispose`; the `window` and
  `recorder` fixtures; `lss_core.dynamics.strongest_line`, `dynamics.LINE_HALF_KEV`.
- Produces: the controller's merge gate, `pytest -m private tests/test_private_expgui_fluo.py`.

- [ ] **Step 1: Write the private test (the implementer writes it and runs it only to see it skip)**

Create `tests/test_private_expgui_fluo.py`:

```python
"""The experiment layout's Fluorescence on the owner's real SPEC files: private data, not in the repository
(AGENTS.md rule 16; #399). Skipped where they are absent (CI).

The files are found at run time by walking ``private_data.bu()`` and ``private_data.private()`` (the controller may
point ``LSS_BU_DIR`` at a large tree). A SPEC file is a text file whose first non-empty line starts with ``#F``; only
that line is read. Folders named pilatus, vortex, do_files, images, mca or __pycache__ and hidden ones are not
entered, and a file over 200 MB is left out. The files are sorted, so the indices in a failure report are stable.

Per file (``expgui.fluo.FluoModel`` in a temporary output folder):

- up to 2 XFNTR series (routed 'xfntr', or the model's own runs of MCA scans) reduced with Fit lines over the
  strongest line ± ``dynamics.LINE_HALF_KEV`` (the test's choice of range; the page guesses none): the rows equal
  ``FluorescenceResult.fit_lines`` with the recipe's settings, to 1e-10 relative, NaN where the core's are; the
  recipe remakes them; with per-element results, those equal fitlines' path on the core's inputs;
- on up to ``MAX_WINDOW_FILES`` files, the main window's Fit lines on the same scans and range gives the same rows
  and, with elements, the same per-element rows (ruling 9 of the plan: the window's per-element spectra come from
  its widgets, the page's from the core);
- up to 2 energy-scan series reduced as EXAFS (the default box, else the strongest line ± 0.275 keV): the rows equal
  ``Experiment.exafs``;
- up to 2 fluorescence burns: Dynamics' result equals ``Experiment.burn_fluorescence``;
- every Fluorescence page drawn once in an ``ExperimentWindow`` of its own, freed afterwards; exceptions counted
  before ``sweep.dispose``, which empties the recorder.

Failures are kept as (file index, series index, short reason) and never name a file, a path, a scan number, a date
or an element. One summary line of counts is printed at the end. ``LSS_PRIVATE_EXPGUI_MAX_FILES`` caps the files
(default: every one); ``LSS_PRIVATE_EXPGUI_SEED``, when set, shuffles the sorted list with that seed before the cap.
"""
import os
import random
import time

import numpy as np
import pytest

import private_data
import sweep

pytestmark = [pytest.mark.private, pytest.mark.gui]

PRUNE = {'pilatus', 'vortex', 'do_files', 'images', 'mca', '__pycache__'}
MAX_BYTES = 200 * 1024 * 1024
RTOL = 1e-10
MAX_SERIES = 2
MAX_WINDOW_FILES = 3


def spec_files():
    """The sorted SPEC files under the private sets (first non-empty line starts with ``#F``)."""
    found = []
    for top in (private_data.bu(), private_data.private()):
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d.lower() not in PRUNE and not d.startswith('.')]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > MAX_BYTES:
                        continue
                    with open(path, 'r', errors='ignore') as fh:
                        for line in fh:
                            if line.strip():
                                if line.startswith('#F'):
                                    found.append(path)
                                break
                except OSError:
                    continue
    return sorted(set(found))


def _settle(qapp, model=None, t=600):
    from expgui import base
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (model is None or not model.running) and not base._LIVE:
            break
    qapp.processEvents()


def _same(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=RTOL, atol=0, equal_nan=True)


def _exceptions(recorder, fails, fi, where):
    """Count the exceptions the recorder caught as one failure (type names only), then empty it; called before every
    ``sweep.dispose``, which empties it too (I2 of part 1's final review)."""
    if recorder.exceptions:
        names = sorted({t.__name__ for t, _v, _tb in recorder.exceptions})
        fails.append((fi, -1, '%d exception%s %s (%s)' % (len(recorder.exceptions),
                                                         '' if len(recorder.exceptions) == 1 else 's', where,
                                                         ', '.join(names))))
        recorder.exceptions.clear()


def _range_ev(exp, scans, channels=None):
    """'lo:hi' eV around the strongest line of ``scans`` (lss_core.dynamics.strongest_line), or None."""
    from lss_core import dynamics
    e = dynamics.strongest_line(exp, scans, channels)
    if e is None:
        return None
    return '%g:%g' % ((e - dynamics.LINE_HALF_KEV) * 1000.0, (e + dynamics.LINE_HALF_KEV) * 1000.0)


def _reduce(qapp, m, scans, **settings):
    m.select(list(scans))
    m.settings.update(settings)
    if not m.reduce():
        raise RuntimeError('reduce refused')
    _settle(qapp, m)
    if m.error is not None:
        raise RuntimeError('model error %s' % type(m.error).__name__)
    return m.result


def _check_xfntr(m, exp, k, fails, fi):
    from expgui import fluo as F
    from lss_core import fitlines, live, mcaelements_store
    r = m.result
    if r.outcome is None or r.outcome.empty:
        return
    kw = F.fluo_kwargs(m.made_settings)
    ref = exp.fluorescence(r.scans, **kw)
    ref.fit_lines(**{kk: v for kk, v in r.outcome.lines_fit.items() if kk in fitlines.FIT_LINES_KEYS})
    if not _same(r.flu.rows, ref.rows):
        fails.append((fi, k, 'XFNTR rows differ from fit_lines'))
    _call, res, _used, _pts = live.remake(r.recipe, r.scans, exp)
    if not _same(res.rows, r.flu.rows):
        fails.append((fi, k, 'the recipe does not remake the rows'))
    if r.elements is not None:
        flu = exp.fluorescence(r.scans, elements=True, **kw)
        pars = r.pars
        both = r.flu.lines
        spectra, dt = fitlines.elements_inputs(flu)
        d = fitlines.elements_rows(fitlines.run_elements(spectra, r.plan.data, fitlines.elements_options(r.plan, dt),
                                                         both), list(range(len(pars))), pars)[1]
        if d is None or not _same(mcaelements_store.long_rows(r.elements)[0], mcaelements_store.long_rows(d)[0]):
            fails.append((fi, k, 'per-element rows differ'))


def _window_rows(window, qapp, spec, tmp_path, scans, rng):
    """The main window's Fit lines on ``scans`` (every spectrum) over ``rng``: (rows, per-element long rows or
    None)."""
    from lss_core import mcaelements_store
    window.prefs['auto_save'] = False
    window.prefs['save_asks_note'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    lw = window.ui.scanListWidget
    rows = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            rows.append(k)
    sweep._select_scans(window, qapp, rows)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText(rng)
    window.mcaFitLines()
    qapp.processEvents()
    d = getattr(window, 'mcaElementsData', None)
    return window.mcaIntData, (mcaelements_store.long_rows(d)[0] if d is not None else None)


def _draw_pages(qapp, recorder, spec, out, scans, settings, fails, fi):
    from expgui import base
    from expgui import fluo as F
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['fluorescence']
        if scans:
            m.select(list(scans))
            m.settings.update(settings)
            m.reduce()
        _settle(qapp, m)
        for st in F.PAGES:
            w.goto('fluorescence', st)
            qapp.processEvents()
            page = w.pages[('fluorescence', st)]
            if st == 'reduce':
                for k in range(page.tabs.count()):
                    page.tabs.setCurrentIndex(k)
                    qapp.processEvents()
            if st == 'compare':
                page.refresh()
            if not page.isVisible():
                fails.append((fi, -1, 'page %s not shown' % st))
        _settle(qapp, m)
    finally:
        base.wait_workers()
        qapp.processEvents()
        _exceptions(recorder, fails, fi, 'while drawing the pages')     # before dispose, which empties the list
        sweep.dispose(w, qapp, recorder)
        _exceptions(recorder, fails, fi, 'while closing the window')


def test_fluorescence_on_the_private_spec_files(qapp, recorder, window, tmp_path):
    from expgui import fluo as F
    from expgui.window import session_from_spec
    from lss_core import exafs as ex
    from lss_core import mcaelements_store
    from lss_core.experiment import Experiment
    files = spec_files()
    if not files:
        pytest.skip('no private SPEC files found')
    indexed = list(enumerate(files))
    seed = os.environ.get('LSS_PRIVATE_EXPGUI_SEED')
    if seed:
        random.Random(seed).shuffle(indexed)
    cap = os.environ.get('LSS_PRIVATE_EXPGUI_MAX_FILES')
    if cap:
        indexed = indexed[:int(cap)]
    fails = []
    n = dict(files=0, xfntr=0, elements=0, window=0, exafs=0, burn=0)
    for fi, spec in indexed:
        out = str(tmp_path / ('out%d' % fi))
        try:
            exp = Experiment(spec)
            routed = session_from_spec(spec, exp)
            m = F.FluoModel()
            m.open(spec, out, routed, exp=exp)
            xfntr = [s['scans'] for s in m.series if s['kind'] in ('xfntr', F.MCA)][:MAX_SERIES]
            energy = [s['scans'] for s in m.series if s['kind'] == 'energy'][:MAX_SERIES]
            burns = [s['scans'] for s in m.series if s['kind'] == 'burn-fluo'][:MAX_SERIES]
            if not (xfntr or energy or burns):
                continue
            n['files'] += 1
            drawn = None
            for k, scans in enumerate(xfntr):
                rng = _range_ev(exp, scans)
                if rng is None:
                    continue
                try:
                    _reduce(qapp, m, scans, range_ev=rng)
                    n['xfntr'] += 1
                    n['elements'] += m.result.elements is not None
                    _check_xfntr(m, exp, k, fails, fi)
                    drawn = drawn or (scans, dict(range_ev=rng))
                    if n['window'] < MAX_WINDOW_FILES and m.result.outcome is not None:
                        rows, el = _window_rows(window, qapp, spec, tmp_path / ('w%d' % fi), scans, rng)
                        n['window'] += 1
                        if not _same(rows, m.result.flu.rows):
                            fails.append((fi, k, 'the window\'s rows differ from the page\'s'))
                        if (el is None) != (m.result.elements is None) or (
                                el is not None and not _same(el, mcaelements_store.long_rows(m.result.elements)[0])):
                            fails.append((fi, k, 'the window\'s per-element rows differ from the page\'s'))
                        _exceptions(recorder, fails, fi, 'in the main window')
                except Exception as e:             # noqa: BLE001 (counted, never named)
                    fails.append((fi, k, 'XFNTR raised %s' % type(e).__name__))
            for k, scans in enumerate(energy):
                try:
                    try:
                        box = ex.default_box(exp, scans)
                    except ValueError:
                        rng = _range_ev(exp, scans)
                        if rng is None:
                            continue
                        lo, hi = (float(t) / 1000.0 for t in rng.split(':'))
                        box = ((lo + hi) / 2 - ex.DEFAULT_BOX_HALF_KEV, (lo + hi) / 2 + ex.DEFAULT_BOX_HALF_KEV)
                    r = _reduce(qapp, m, scans, exafs_window=tuple(box))
                    n['exafs'] += 1
                    st = m.made_settings
                    want = exp.exafs(scans, window=tuple(box), channels=st['channels'], monitor=st['monitor'],
                                     monitor_gain=st['monitor_gain'], absorbers=st['absorbers'], errors=st['errors'])
                    if r.exafs is None or not _same(r.exafs.rows, want.rows):
                        fails.append((fi, k, 'EXAFS rows differ'))
                    drawn = drawn or (scans, dict(exafs_window=tuple(box)))
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'EXAFS raised %s' % type(e).__name__))
            for k, scans in enumerate(burns):
                try:
                    page = F.DynamicsPage(m)
                    page.choose_series(scans)
                    _settle(qapp)
                    want = exp.burn_fluorescence(scans, **page.kwargs())
                    n['burn'] += 1
                    if page.result is None or not _same(page.result.values['intensity'][0],
                                                        want.values['intensity'][0]):
                        fails.append((fi, k, 'burn intensities differ'))
                    page.deleteLater()
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'burn raised %s' % type(e).__name__))
            scans, settings = drawn or ((xfntr or energy or burns)[0], {})
            _draw_pages(qapp, recorder, spec, out + '_w', scans, settings, fails, fi)
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
    print('private Fluorescence: %d files, %d XFNTR series (%d with elements, %d against the window), %d EXAFS, '
          '%d burns, %d failures' % (n['files'], n['xfntr'], n['elements'], n['window'], n['exafs'], n['burn'],
                                     len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    if not n['files']:
        pytest.skip('none of the %d candidate files has a fluorescence series' % len(indexed))
    assert fails == []
```

Run (to see it skip where there is no private data; the implementer never runs it on private data, the controller
does): `"$(git config lss.python)" -m pytest tests/test_private_expgui_fluo.py -q -p no:cacheprovider -m private --co`
Expected: 1 test collected.

- [ ] **Step 2: The trail**

(The MANUAL_NOTES lines and the OUTPUT_DECISIONS rows are already in, from Tasks 3 to 9.)

`docs/COMPARISONS.md`, one row (the next free C number after merging `origin/main`):

```markdown
| C137 | The experiment layout's Fluorescence against the main window and the core (2026-12-10, #399): Fit lines' orchestration moved into `lss_core.fitlines`; the page's rows against `FluorescenceResult.fit_lines`, the window's rows before and after the move | synthetic XFNTR and seven-element series (public); the owner's private files (counts only) | equal: the window's rows, command and messages unchanged to 1e-8 (golden files), the page's rows equal the core's to 1e-10 | T | `tests/reference/fitlines_window/` | `pytest tests/test_fitlines_window.py tests/test_expgui_fluo.py`; `pytest -m private tests/test_private_expgui_fluo.py` | 2026-12-10 expgui fluorescence |
```

`docs/gui/experiment_layout.md`, after the Alignment bullet:

```markdown
- **Fluorescence is functional too** (#399, 2026-12-10): `expgui/fluo.py`. XFNTR by the MCA tab's own Fit lines
  (`lss_core.fitlines`, moved out of the main window; Stop ends it at once), with its Fit check, Elements and Element
  checks; EXAFS's first screen (mu(E), I0, IF, the Athena/Larch file); a fluorescence burn on Dynamics; saved XFNTR
  and EXAFS curves compared, optionally normalised at Qc.
```

Create `docs/notes/2026-12-10-expgui-fluorescence.md` (the README's template, as the Alignment note):

```markdown
# The experiment layout: Fluorescence functional, Fit lines' orchestration in lss_core

- **Date, who:** 2026-12-10, GUI manager (#399; the owner, 2026-12-10: every experiment of the layout functional,
  Fluorescence after Alignment; no verdict or default not given)
- **Answer:** part 2 of the plan is built.
  - **Fit lines' orchestration moved** out of `MainWindow.mcaFitLines`, the elements after the sum and the Fit
    check into `lss_core/fitlines.py` (no Qt): the decisions before the fit (`plan`), the fit in a process
    (`run`), the rows, recipe settings, command and messages (`outcome`), the per-element rows and item, the Fit
    check's numbers. The window calls it; golden files written by the window before the move pin its numbers and
    words (`tests/test_fitlines_window.py`).
  - **The pages** (`expgui/fluo.py`): Raw data, Reduce & fit (XFNTR with Fit lines, Stop, Fit check, Elements,
    Element checks; EXAFS), Dynamics (a fluorescence burn test), Compare. Nothing is fitted in `expgui/`.
  - **New core pieces:** `Experiment.exafs` (default box: the edge's line ± 0.275 keV) saved as the workbook kind
    'exafs' (`exafs.scan_start_kev`, the start-energy parse made public); `Experiment.burn_fluorescence`
    (`burn.from_line`); 'burn-fluo' routing (`series.burn_kind`); `compare.normalise_at`; `procjob.start(progress=)`;
    base's `PROGRESS` and `stop`. The window's per-element series (`fitlines.elements_series`) and its script's
    keywords (`fitlines.fluorescence_keywords`) moved too, pinned by the golden files.
- **Rulings:** in the plan, `docs/superpowers/plans/2026-12-10-expgui-part2-fluorescence.md` ("Rulings on questions
  the spec leaves open").
- **How it is known:** test (the public tests named above, synthetic data); the private test
  `tests/test_private_expgui_fluo.py` is the merge gate on real data (rule 16), its counts in the pull request.
- **Open:** the Alternative fits page waits for fitbench's `fit_candidates_series` (its own issue); a dose axis for
  the fluorescence burn; whether the page's per-element spectra (the core's, `Experiment.fluorescence(elements=True)`)
  and the window's (`fitlines.elements_series` on its widgets' choices) differ on real files (the private test
  compares the rows).
```

- [ ] **Step 3: Check the trail for paths and names**

Run: `git diff --cached --stat; grep -rnE "[A-Za-z]:\\\\Users|/Users/" docs/MANUAL_NOTES.md docs/OUTPUT_DECISIONS.md docs/COMPARISONS.md docs/notes/2026-12-10-expgui-fluorescence.md docs/gui/experiment_layout.md tests/test_private_expgui_fluo.py`
Expected: the grep prints nothing.

- [ ] **Step 4: Run every test this part touched**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_fitlines.py tests/test_fitlines_window.py tests/test_fluo_core.py tests/test_expgui_fluo.py tests/test_expgui_base.py tests/test_expgui_window.py tests/test_expgui_align.py tests/test_expgui_refl.py tests/test_expgui_atlas.py tests/test_ngui_experiments.py tests/test_gui_mca_fit_check.py tests/test_gui_mca_fit_recommended.py tests/test_gui_mca_elements.py tests/test_live_mca_lines.py tests/test_mca_run_width_words.py tests/test_gui_mca_results_pane.py tests/test_gui_workbook.py tests/test_procjob.py tests/test_exafs.py tests/test_burn.py tests/test_dynamics.py tests/test_live.py tests/test_compare.py -q -n 4 -p no:cacheprovider`
Expected: all pass; the private test is not collected without `-m private`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_private_expgui_fluo.py docs/COMPARISONS.md docs/notes/2026-12-10-expgui-fluorescence.md \
  docs/gui/experiment_layout.md
git commit -m "Fluorescence: the private real-data test and the trail (#399)

The controller runs tests/test_private_expgui_fluo.py (rule 16) before the merge.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```
