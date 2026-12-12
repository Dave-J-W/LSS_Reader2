# Experiment layout, part 1: the shared base and Alignment & beam — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Give every experiment of the Experiment layout (`expgui/`) one shared base and a page registry.
- Make Alignment & beam functional on all four of its pages.
- Move the main window's g_l2, g_l3 and absorber-ratio arithmetic into `lss_core`.

**Architecture:**
- `expgui/base.py` holds what `expgui/refl.py` built: the background thread, the model's reduce, save-once and
  drop-stale pattern, the Input group with a scan selector, and a generic Compare page.
- `ReflModel` becomes a subclass of the base and behaves as before.
- `expgui/window.py` builds its pages from a registry: experiment id to module.
- `expgui/align.py` is the first new experiment. All its numbers come from `lss_core`: `Experiment.curve`,
  `peaks.fit_scan`, `Experiment.beam_height` and `beam_width`, `timeline.build` and the new `lss_core/alignment.py`.

**Tech stack:** PyQt5, matplotlib (`FigureCanvasQTAgg`), numpy, scipy (`leastsq`, as the window uses today) and
pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-expgui-five-experiments-design.md`.

## Global Constraints

- **No fit or reduction is computed in `expgui/`.** Every number comes from an `lss_core` call, the same call the
  main window or a script makes.
- **Code moved out of `mainwindow.py` is moved, not copied:** the main window then calls the `lss_core` function.
- No Qt imports in `lss_core`. Never edit anything under `lss_core/fitcore/`.
- `expgui/refl.py`'s behaviour and every objectName its tests pin stay as they are. `tests/test_expgui_refl.py`,
  `tests/test_expgui_atlas.py` and `tests/test_ngui_experiments.py` must pass unchanged.
- Alignment shows numbers only: no pass or fail verdict, and no threshold (the owner, 2026-12-10).
- The output folder is never beside the data (AGENTS.md rule 7). Tests write only under `tmp_path`, and set
  `LSS_READER_LAYOUT_OUT` or pass an `out_dir`.
- Rule 9: labels short, the why in tooltips. Rule 11: a user-visible control gets a tooltip and a line in
  `docs/MANUAL_NOTES.md`.
- GUI tests assert `recorder.exceptions == []`, and also pass with `QT_QPA_PLATFORM=windows
  LSS_TEST_SCREEN=portrait`.
- Run from the repository root with `"$(git config lss.python)" -m pytest <files> -q -n 4 -p no:cacheprovider`.
- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is public), `Y:\`,
  a network drive, or a folder named `private`.
- Never write a local file path (anything like `C:\Users\...`) or a user or account name into any committed file,
  docstring, comment, test, `MANUAL_NOTES` entry or commit message: the repository is public. Refer to the
  interpreter as `git config lss.python`.
- Stage files by name, never `git add -A`. Commits end with `Co-Authored-By: Claude Opus 5.5
  <noreply@anthropic.com>`. Do not push.

---

### Task 1: `lss_core/alignment.py`, the g_l2, g_l3 and absorber-ratio fits moved out of the main window

**Files:**
- Create: `lss_core/alignment.py`
- Modify: `mainwindow.py`. In `g_lfunction`, `calg_l2`, `g_l2plot`, `calg_l3`, `g_l3plot`, `absratiofunction`
  and `calabsrat` (about lines 16816-16970), the arithmetic is replaced by calls to the new module. The dialogs and
  their text stay as they are.
- Test: `tests/test_alignment.py` (new). The existing `tests/test_gui_absorber_ratio.py` and
  `tests/test_gui_plot_style_calib.py` must pass unchanged.

**Interfaces (produces):**

```python
def incidence_deg(params):
    """The incidence angle (degrees) of a scan from its parameters, as the g_l dialogs compute it:
    round(degrees(arctan(round(Q[2], 3) * Wavelength / 4 / pi)), 5)."""

@dataclass
class GeometryFit:
    kind: str            # 'g_l2' or 'g_l3'
    alpha: np.ndarray    # incidence angles (deg)
    centre: np.ndarray   # the fitted scan centres (mm)
    offset: float        # fp[0]
    length: float        # fp[1]: g_l2 for 'g_l2'; g_l2 - g_l3 for 'g_l3'
    old_nominal: np.ndarray   # the centres the old lengths predict (the dialog's "Old Values" Sh/Oh Nom)
    new_nominal: np.ndarray   # offset - length * sin(alpha)
    def model(self, alpha): ...   # offset - length * sin(alpha in deg)

def fit_g_l2(alpha_deg, centres, g_l2): ...
def fit_g_l3(alpha_deg, centres, g_l2, g_l3): ...

@dataclass
class AbsorberRatio:
    absorber: np.ndarray; y: np.ndarray    # y = log(counts / monc * mean(monc) / seconds), as calabsrat
    source: float; ratio: float; dead: float   # fp[0], fp[1], fp[2]
    def model(self, x): ...   # source / ratio**x * exp(-dead * source / ratio**x)

def fit_absorber_ratio(absorber, counts, monc, seconds): ...
```

- `fit_g_l2` and `fit_g_l3` raise `ValueError` for fewer than 2 scans or fewer than 2 distinct angles.
- `fit_g_l2` is today's `leastsq(g_lfunction, [0, g_l2], args=(alpha, centre), maxfev=5000)`, with residual
  `centre - offset + length * sin(alpha)`.
- `fit_g_l3` uses the start `[0, g_l2 - g_l3]`.
- `old_nominal`:
  - for g_l2, `-sin(a) * g_l2`;
  - for g_l3, `sin(a) * (g_l3 - g_l2)`.
- `fit_absorber_ratio` uses the start `[1e10, 1.5, 1e-8]`, `maxfev=5000`, and the residual of today's
  `absratiofunction`.

**Steps:**
- [ ] Write `tests/test_alignment.py`:
  - **g_l2:** a known truth (offset 0.12 mm, length 678 mm, three angles 0.05°, 0.1° and 0.15°, centres from
    `offset - length * sin`). The fit returns it within 1e-6, and `old_nominal` matches the formula.
  - **g_l3:** likewise.
  - **Absorber ratio:** noiseless data from `source / ratio**x * exp(-dead * source / ratio**x)`, with source
    1e6, ratio 1.6, dead 1e-7 and absorbers 0 to 8. The fit returns ratio within 1e-4.
  - **Refusals:** one scan, or two scans at the same angle, raise `ValueError`.
  - **`incidence_deg`:** on a params dict, it matches the dialog's formula.
- [ ] Run it and watch it fail (no module).
- [ ] Write `lss_core/alignment.py`. Use `scipy.optimize.leastsq`, as the window does, so the numbers are the
  same. Give each function a docstring that cites `MainWindow` as where it came from.
- [ ] Replace the arithmetic in `mainwindow.py`:
  - `g_l2plot` and `g_l3plot` call `fit_g_l2` and `fit_g_l3`, and print from the result's fields, with text
    identical to today's;
  - `calabsrat` calls `fit_absorber_ratio`;
  - `g_lfunction` and `absratiofunction` are deleted if nothing else uses them (grep first);
  - the alpha lists are built with `incidence_deg`.
- [ ] Run `tests/test_alignment.py`, `tests/test_gui_absorber_ratio.py` and `tests/test_gui_plot_style_calib.py`.
  All pass.
- [ ] Commit: "Alignment: g_l2, g_l3 and the absorber ratio fitted in lss_core/alignment.py (#399)".

### Task 2: `expgui/base.py`, with `ReflModel` and Reflectivity's widgets on it

**Files:**
- Create: `expgui/base.py`
- Modify: `expgui/refl.py`. Import the moved names from `base`, and keep them importable as `refl.Worker`,
  `refl.wait_workers`, `refl._LIVE`, `refl.parse_scans`, `refl.scans_text`, `refl.series_label`,
  `refl.default_out_dir`, `refl.figure_card`, `refl.message_on`, `refl.left_column` and `refl.SeriesBox`: the tests
  use them.
- Test: `tests/test_expgui_base.py` (new). `tests/test_expgui_refl.py` must pass unchanged.

**Interfaces (produces):**

```python
# expgui/base.py
_LIVE: set; class Worker(QThread); def wait_workers(timeout_ms=60000)
def parse_scans(text); def scans_text(scans); def series_label(scans); def default_out_dir(spec)
def figure_card(caption, height=200) -> (card, fig, canvas); def message_on(ax, text); def left_column(title, tip='')

class ExperimentModel(QObject):
    seriesChanged = pyqtSignal(); busy = pyqtSignal(str); reduced = pyqtSignal(); saved = pyqtSignal(str)
    KINDS = ()                 # the routed series kinds this experiment keeps
    NAME = ''                  # the experiment id, as in expgui.layout.EXPERIMENTS
    DEFAULTS = {}
    # state: exp, spec, out_dir, series, scans, label, settings, result, error, made_with, running, pending,
    #        saved_keys, last_saved, auto_save
    def open(self, spec, out_dir=None, series=None)   # makes the Experiment; keeps series of KINDS; calls self.reset()
    def reset(self)            # subclass hook: clears its own results (called by open and select)
    def select(self, scans, label=None)
    def frames(self)
    def settings_key(self, st=None); def current(self)
    def job(self, exp, scans, settings)   # subclass: the core call(s), run in the Worker; returns the result
    def check(self, settings)  # subclass: raise ValueError with a sentence for settings that can't be read
    def reduce(self) -> bool   # check, then job in a Worker (a slot, never a lambda); pending; drop stale
    def accept(self, out)      # subclass hook: store a good result (default: self.result = out)
    def save(self, auto=False, note='', settings=None)   # subclass: write the workbook; returns the id or None
    def workbook_path(self)
    def all_scans(self)        # every scan of the file: list of (number, command, points), for the selector
    def reduce_series(self, scans, label=None)

class SeriesBox(QGroupBox):
    def __init__(self, model, kinds, prefix, title='Input', reduce_on_choose=True, selector=False): ...
```

- `SeriesBox`'s objectNames are `'%sSeriesComboBox_%s' % (prefix, kinds[0])` and `'%sScansLineEdit_%s'`. With
  prefix 'refl' they are today's names.
- With `selector=True` it adds a multi-selection `QListWidget`, `'%sScanSelector'`, of `model.all_scans()`. Each
  row reads "S# n  command  (k pts)". Selecting rows and pressing "Use selected" (`'%sUseSelectedButton'`) calls
  `model.select` with those scans, then `model.reduce()` when `reduce_on_choose`.
- `refl.SeriesBox(model, kinds=('reflectivity',), title='Input')` keeps its signature, through a thin subclass or
  a wrapper with prefix 'refl'. Its reduce-on-choose is True only for `('reflectivity',)`, as the code tests today.

**Steps:**
- [ ] Write `tests/test_expgui_base.py`. A tiny `Echo(ExperimentModel)` with `KINDS=('alignment',)` returns its
  scans from `job`. Check that:
  - `open` keeps only `KINDS` series;
  - `reduce` runs and `accept` stores the result;
  - a change made while running sets `pending`, and the series is reduced once more;
  - a result of scans no longer on show is dropped;
  - `check` raising `ValueError` sets `error` without raising;
  - `all_scans` lists every scan of the `dataset` fixture;
  - `SeriesBox(selector=True)` selecting two rows and "Use selected" puts them on show.
- [ ] Run it and watch it fail.
- [ ] Write `expgui/base.py` by moving the generic code out of `refl.py` (`refl.py` lines 43-75 and 339-480;
  read them).
- [ ] Rebase `ReflModel` on `ExperimentModel`. Its `job` is today's closure (reflectivity, join checks, atlas).
  Its `accept` sets `result`, `checks` and `atlas`, and its `save` is today's. Keep `burnDone`, `run_burn`,
  `export`, `reflectivity_series` and `burn_series`.
- [ ] Run `tests/test_expgui_base.py`, `tests/test_expgui_refl.py`, `tests/test_expgui_atlas.py` and
  `tests/test_ngui_experiments.py`. All pass.
- [ ] Commit: "Experiment layout: a shared base for every experiment's model and Input (#399)".

### Task 3: the page registry in `expgui/window.py`

**Files:**
- Modify: `expgui/window.py`
- Test: `tests/test_expgui_window.py` (new).

**Interfaces:**
- `EXPERIMENT_MODULES = {'reflectivity': 'expgui.refl', 'alignment': 'expgui.align'}`. This task registers
  reflectivity only; Task 4 adds alignment.
- Each module has `Model` (a class; `refl.Model = ReflModel`) and `PAGES` (stage to page class).
- The window holds `self.models = {exp_id: Model(self)}`, and `self.refl = self.models['reflectivity']` stays.
- A page is `module.PAGES[stage](model)` when the module has that stage, else the mock `Page`.
- **`open_spec`** opens every model with the routed series. It selects and reduces as today for reflectivity.
  For any other model it selects its fullest series but does not reduce it (a model may reduce on show).
- **`load_session`** marks a real file's series 'mock' only when their experiment has no module.
- **`tree_clicked`:** a click on a series of an experiment with a module selects it on that model, and reduces it
  (Reflectivity's Dynamics keeps its combo behaviour).
- **`result_saved`** is connected for every model. It marks the session row of that experiment's scans
  'reduced', with the id.
- The mock label's text says which experiments are functional, built from the registry.

**Steps:**
- [ ] Write `tests/test_expgui_window.py`:
  - with a fake module registered through monkeypatch (`EXPERIMENT_MODULES['gid'] = 'tests.<a module-level fake
    in the test file>'`, or a dict entry that holds the module object), GID's Reduce page is the fake's page and
    its series are not 'mock';
  - the other experiments stay mock pages;
  - both hierarchies show every page;
  - Reflectivity still reduces on open.
- [ ] Implement the registry, and let `EXPERIMENT_MODULES` values be a module or a dotted name.
- [ ] Run `tests/test_expgui_window.py`, `tests/test_expgui_refl.py` and `tests/test_ngui_experiments.py`.
- [ ] Commit: "Experiment layout: pages from a registry of experiments (#399)".

### Task 4: `expgui/align.py`, the four Alignment & beam pages

**Files:**
- Create: `expgui/align.py`
- Modify: `expgui/window.py` (register 'alignment'), `expgui/layout.py`. Leave CELLS alone; only update the
  module docstring's "Prototype:" line if it names what is functional.
- Test: `tests/test_expgui_align.py` (new).

**The model, `AlignModel(ExperimentModel)`:**
- `NAME = 'alignment'`, `KINDS = ('alignment', 'direct_beam')`.
- `DEFAULTS = dict(x=None, y=None, monitor='Monc', monitor_gain=True, per_photon=False, log=False, fit=True)`.
  `None` for x means the scan's first column. `None` for y means the default the main window's spec plot uses:
  find it in `updateSpecPlotData` and `specPlotSettings`, and use the same rule.
- `job` returns `AlignResult(curves={scan: CurveResult}, fits={scan: FitResult or None}, height={scan: super-
  Gaussian fit or None}, beam_height=BeamHeight or exception, beam_width=BeamWidth or exception)`.
  - `curves` and `fits` come from `exp.curve(scan, x, y, monitor, monitor_gain, per_photon, fit=True)` for each
    scan on show.
  - `height` is `peaks.fit_super_gaussian` on a height scan (`peaks.is_height_scan(command)`), with the arguments
    the main window's `drawHeightScanFit` passes; find them there.
  - `beam_height` and `beam_width` are `exp.beam_height(scans)` and `exp.beam_width(scans)`. A ValueError from
    either becomes the stored exception, said on the page.
- **`save`** writes the main window's 'scan' item for each curve, with its recipe, shaped as
  `MainWindow.saveSpecToWorkbook` shapes it (read it; reuse `lss_core.live.item_for` if it covers 'scan'), and the
  fit's numbers in settings.
- `geometry(kind)` returns `alignment.fit_g_l2` or `fit_g_l3`, from the fitted centres of the scans on show and
  `incidence_deg` of their parameters. A ValueError is said on the page.
- `absorber_ratio(scan)` returns `alignment.fit_absorber_ratio` on an absorber scan. The y column is the one on
  show; the counts are `Seconds` and `Monc`, as `calabsrat` uses them.

**The pages (`PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}`),
each `history = None`, objectNames `align<Stage>Page`:**
- **RawPage:**
  - left: `SeriesBox(model, KINDS, 'align', selector=True)`; X, Y and Monitor combos with the columns of the first
    scan on show; the checkboxes / gain, / photon and log y;
  - right: one figure card with every scan on show overlaid, y ± err, coloured with `views.plot.SCAN_COLOURS`.
  - A change re-reduces after 450 ms, as Reflectivity does.
- **ReducePage:**
  - the same Input;
  - a fits table (`alignFitTable`), one row per scan: scan, kind (peak, edge, box, flat or no range), centre,
    FWHM, height or step, χ²/dof;
  - for a height scan, the half-cut beam size;
  - a line with the beam height and width (`exp.beam_height` and `beam_width`) and their sources;
  - two figure cards: the data with each fit's model, and the residuals;
  - the buttons "g_l2…", "g_l3…" and "Absorber ratio…" (`alignG_l2Button` …). Each draws its fit into a third card
    and writes its numbers into a read-only text box, with the same lines as the main window's dialog;
  - Save, and Export of the curve as text (`CurveResult`'s columns).
  - **No verdict text and no threshold.**
- **DynamicsPage:**
  - "Make the session timeline" runs `timeline.build(exp)` in a `Worker`. It then draws the sample height over the
    session with each set-zero marked (`.heights`, `.of_kind('set-zero')`; read `lss_core/timeline.py`), and Monc
    per second over the session (`timeline.column_track(exp, 'Monc')`, divided by `Seconds` as the Timeline tab
    does; read `views/timelineview.py` for how it draws these).
  - A message on the card while it runs or fails.
- **ComparePage:** base `ComparePage`-like. List the workbook's 'scan' items (`lss_core.compare.entries(wb,
  kind='scan', label=None)`), tick to overlay, with a linear ratio to the first ticked on a common x (np.interp,
  with NaN outside the overlap). A second card shows each ticked item's fitted centre against its scan number.
  Refresh on `model.saved`.

**Steps:**
- [ ] Write `tests/test_expgui_align.py` on the NX school file (`sample_data/NX_school`; find how
  `tests/conftest.py` or other tests locate it, e.g. a fixture) and on the `dataset` fixture:
  - **The model equals the script:** the model's curve and fit for an sh scan equal `Experiment(spec).curve(...,
    fit=True)`.
  - **Save:** it saves once, in the output folder.
  - **g_l2:** on two or more sh scans at different angles it equals `alignment.fit_g_l2` with the same inputs, or
    says why not, when NX has a single angle. Also check it by monkeypatching the centres onto synthetic values.
  - **Pages:** every page builds and draws in both hierarchies through `ExperimentWindow`.
  - **Dynamics:** the timeline draws on NX.
  - **Compare:** it lists what Reduce saved, and the ratio of an item to itself is 1.
  - **No verdict:** no "pass", "fail", "OK" or "65" text is on the Reduce page.
- [ ] Run it and watch it fail.
- [ ] Write `expgui/align.py` and register it.
- [ ] Run `tests/test_expgui_align.py`, `tests/test_expgui_window.py` and `tests/test_expgui_refl.py`, and the
  same with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.
- [ ] Commit: "Experiment layout: Alignment & beam made functional (#399)".

### Task 5: the private real-data test, and the docs

**Files:**
- Create: `tests/test_private_expgui_align.py`, `docs/notes/2026-12-10-expgui-alignment.md`
- Modify: `docs/MANUAL_NOTES.md` (the Alignment pages and the moved calibrations), `docs/gui/experiment_layout.md`
  (§1 status line: Alignment functional), `expgui/window.py` (the CLI description string, if it says only
  Reflectivity is functional).

**The private test** (`pytestmark = [pytest.mark.private, pytest.mark.gui]`; the implementer cannot run it):
- Find the SPEC files of the private sets at run time: walk `tests.private_data.bu()` and
  `tests.private_data.private()`, if they exist; skip the module if neither does.
- A SPEC file is a text file whose first non-empty line starts with `#F` (read only that line).
- For each file whose `lss_core.experiment.Experiment` has at least one scan with an sh or other alignment command
  (use `peaks.is_height_scan` and the routing: series kinds 'alignment' or 'direct_beam', or any `a2scan`/`ascan`
  with 3 or more points), take up to 3 such scans per file and:
  - check that `AlignModel` reduces them;
  - check that its curves and fits equal `Experiment.curve(..., fit=True)`;
  - check that every page draws without an exception.
- Failures are collected and reported as counts and indices only ("file 3 of 41, scan index 2"). **Never print a
  file name, path, scan number or date.**
- At the end, assert that at least one file was tested and no failure was collected.
- Cap the run with the environment variable `LSS_PRIVATE_EXPGUI_MAX_FILES` (default: every file).

**Steps:**
- [ ] Write the test; collect it with `--co -m private` to check that it imports (it skips without the data).
- [ ] Write the note: what was built, how it is known (the tests), and what is left (parts 2 to 5).
- [ ] Add the `MANUAL_NOTES` lines (rule 11).
- [ ] Commit: "Experiment layout, Alignment: private real-data test, notes (#399)".
