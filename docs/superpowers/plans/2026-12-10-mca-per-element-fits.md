# Fitting the seven MCA elements and their sum (#570) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the reader keeps a seven-element MCA scan's spectra apart and fits each element as well as their sum. It
keeps both results (the sum's fit, the seven combined), stores and exports them, and shows them in four views with
on/off switches, behind a preference that stays off until fitbench's method passes on real data.

**Architecture:**
- A GUI-free `lss_core/mcaelements.py` (`ElementSpectra`) reads the per-element fields beside today's reader. Its
  sum is today's `combine_channels` to the bit.
- A reader-side stand-in `fit_elements` with fitbench's interface (xrf-fitbench#50) runs in the existing worker
  process.
- The window keeps `mcaElementsData` next to `mcaIntData`, writes a long-form workbook kind and two export
  files, and draws the views.

**Tech Stack:** Python 3, numpy, PyQt5, pyqtgraph (spectra panel), matplotlib via `views/plot.py`; pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-mca-per-element-fits-design.md` (approved by the owner on 2026-12-10;
§1 has main man's conditions and gidder's fields).

## Global Constraints

- **Public repository:** never write a local path, an account name, or a private run's name, file, scan number,
  date, edge or line energy beside its element into anything committed. The words "element 1–7" mean detector
  elements, which are fine to name.
- **Data you may read:** never open, list or read anything under `sample_data/` (except `sample_data/NX_school`),
  `Y:\`, a network drive, or a folder named `private`. Tests never write into `sample_data/`. Seven-element test data
  is synthetic (Task 1's writer), written to `tmp_path`.
- **Lane boundaries:** nothing is edited under `lss_core/fitcore/` (pinned by `tests/test_fitcore_pin.py`).
  `mca_routines.py` and `lss_core/mcafiles.py` stay unchanged. `lss_core/` never imports Qt or `views`.
- **The sum is unchanged:** today's summed path (`combine_channels`, `mcaIntData`, the `'fluorescence'` workbook
  kind, `_flu.txt`) gives exactly the same numbers. The legacy and reflectivity goldens pass (rule 3).
- **The stand-in:** its method name is `'stand-in: line areas summed'`, and it appears in every view, file header
  and workbook recipe. Everything new sits behind the preference `mca_elements` (default off) until fitbench's
  `fit_elements` replaces the stand-in and a `private` test on a real seven-element run passes (rule 16).
- **House rules (AGENTS.md):**
  - never weaken a test;
  - stage files by name, never stash, reset, switch branches or push;
  - commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`;
  - tooltips for every new control (rule 9);
  - a new control goes in the GUI inventory yaml and in `ngui/layout.py` (RETIRED or placed; placing widens the
    window) in the same commit;
  - run GUI tests offscreen and with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.
- **Owner's view defaults (2026-12-10):**
  - "Sum + combined only" until "Elements" is ticked;
  - ratio = element / sum;
  - overlay of the seven for the picked point only.

---

### Task 1: `ElementSpectra` and a synthetic seven-element file

**Files:**
- Create: `lss_core/mcaelements.py`
- Create: `tests/synthetic/mca_elements.py` (writes a seven-element `_mca` text file in the format
  `mca_routines.mcaread.APS_15IDC` parses: one `#S` block per point and element, with `#@CHANNEL k`, `#@CALIB a b c`,
  `#@CTIME t t t`, `#@DCT a b f flag`, `#Monc x y`, `#Energy`, `#Q` and the counts). Read `mca_routines.py` and the
  inline builder in `tests/test_mca_channels.py` for the exact line formats; the generator takes per-element gains
  (share), calibration offsets, dead-time factors, a dead element and a missing element.
- Test: `tests/test_mcaelements.py`
- Docs: `docs/SYNTHETIC_DATA.md` (a short entry for the writer)

**Interfaces (produces):**

    @dataclass
    class ElementSpectra:
        elements: tuple            # detector element numbers, 1-based as #@CHANNEL writes them (1 = centre)
        counts: np.ndarray         # (P, E, C), as read, the dtype combine_channels sums
        present: np.ndarray        # (P, E) bool; all seven slots are kept
        calib: np.ndarray          # (P, E, 3) from #@CALIB
        ctime: np.ndarray          # (P, E) preset count time from #@CTIME (not a live time: these files have none)
        good_events_cps: np.ndarray   # (P, E) #@DCT a: a one-second sample, not the point's rate
        all_events_cps: np.ndarray    # (P, E) #@DCT b: NaN where the file wrote 0 ("not recorded")
        dt_factor: np.ndarray      # (P, E) #@DCT f: already multiplied into counts when dtc is on; 1.0 when absent
        dtc: np.ndarray            # (P, E) str, the #@DCT flag ('' when absent)
        monc: np.ndarray           # (P,)
        monp: np.ndarray           # (P,) the parser's 'Monb'
        q: np.ndarray              # (P,)
        energy: np.ndarray         # (P,)
        mca_point: np.ndarray      # (P,) 0-based, file order
        frame: np.ndarray          # (P,) the reader's 1-based frame (mca_point + 1)
        def sum(self, elements=None) -> np.ndarray     # (P, C); == combine_channels' counts, bit for bit
        def rate(self) -> np.ndarray                   # (P, E) S / (f * ctime); NaN where not present
        def counts_raw(self) -> np.ndarray             # (P, E, C) counts / f
        def sum_variance(self, elements=None) -> np.ndarray   # (P, C) sum_k f_k^2 N_k
        def calib_differs(self) -> np.ndarray          # (E,) bool: an element whose calibration is not the first's
    def read(path, scan=None) -> ElementSpectra        # counts from lss_core.mcafiles.read_mca; #@DCT etc. from the
                                                       # file's lines, keyed by #S block (never by counting lines)
    def is_multi_element(path_or_data) -> bool

- [ ] **Step 1: Tests first** (`tests/test_mcaelements.py`), all on files from the new writer in `tmp_path`:
  - **the exact sum** (main man's condition): for every element subset (all, the centre `[1]`, `[1,2,3]`, one
    missing element), `ElementSpectra.sum(subset)` has the same dtype as, and is `np.array_equal` to, what
    `lss_core.fitcore.fluorescence.combine_channels` gives for that subset (read how it is called in
    `mainwindow.updateMcaImageList` and `lss_core/experiment.spectra`). Never `allclose`.
  - **every field:**
    - shapes P×E, and P×E×C for counts;
    - element numbers 1-based;
    - `all_events_cps` NaN where the file wrote 0;
    - `dt_factor` read;
    - `monp` taken from the second `#Monc` number;
    - `mca_point` 0-based and `frame` = `mca_point + 1`.
  - **`rate()`** equals S/(f·t) computed by hand; **`counts_raw()`** times f gives back counts; **`sum_variance`**
    equals Σ f²N.
  - **a missing element:** its slot is kept, `present` is False there, `rate` is NaN there, and the sum skips it,
    as `combine_channels` does.
  - **a single-element file:** `is_multi_element` is False, and `read` gives E = 1.
  - **no Qt:** importing `lss_core.mcaelements` in a subprocess loads neither `PyQt5` nor `views` (copy
    `tests/test_plotstyle.py`'s check).

  Run; see them fail.
- [ ] **Step 2: The writer**, then `lss_core/mcaelements.py`. The `#@DCT` parse is the module's own, from the file's
  lines grouped by `#S`; `mca_routines` is not edited. Each array's docstring names its source line and its meaning.
- [ ] **Step 3: Run** `tests/test_mcaelements.py tests/test_mca_channels.py tests/test_fitcore_pin.py
  tests/test_mca_checks.py`. Commit: "ElementSpectra: a seven-element MCA scan kept apart, with each element's
  calibration, count time and dead-time numbers; its sum is combine_channels' to the bit (#570)".

### Task 2: the stand-in `fit_elements`, in the worker process

**Files:**
- Create: `lss_core/mcaelements_fit.py` (no Qt, not in `fitcore/`)
- Modify: `lss_core/procjob.py` (a `fit_elements_job` beside `fit_line_series`'s job, same progress and Cancel)
- Test: `tests/test_mcaelements_fit.py`

**Interfaces (produces):**

    @dataclass
    class ElementsFit:
        method: str            # 'stand-in: line areas summed'
        total: dict            # what fit_line_series returns for the sum's series
        each: dict             # element number -> per element: dict of arrays over points:
                               #   centre, fwhm, height, height_err, area, area_err, chi2_dof, dof, background
                               #   (taken from that element's fit_line_series result; NaN where it gives none)
        combined: dict         # 'I', 'dI' (P,), 'method' (str): the stand-in adds the heights, errors in quadrature
        flags: dict            # element number -> dict: 'centre_offset' (P,) keV (centre - area-weighted mean),
                               #   'summing_cost' (P,) (the total's chi2 excess minus the elements' summed excess),
                               #   'notes' list of str
    def fit_elements(spectra, total, options) -> ElementsFit
        # spectra: {element: list of (N,3) arrays}; total: list of (N,3) arrays; options: as fit_line_series takes,
        # plus 'method', 'shifts' {element: (P,) keV}, 'rate' {element: (P,)} - accepted and ignored by the stand-in
        # (recorded in flags[...]['notes']), so fitbench's method can drop in.

- [ ] **Step 1: Tests first:**
  - on synthetic seven-element spectra (Task 1's writer, read through `ElementSpectra`, converted to (N,3)
    energy/y/sigma the way `mainwindow.mcaFitLines` converts one spectrum: read `mcaKeV` and the conversion
    there), `fit_elements` returns every field;
  - `total` equals `fit_line_series` on the sum, to the bit (same call, same options);
  - `combined['I']` equals the elements' heights added;
  - `flags` hold the two numbers;
  - `options['shifts']` and `options['rate']` change nothing and are noted;
  - `fit_elements_job` gives the same result in the worker as in the process (`LSS_READER_PROCESSES=0` in the
    suite; see `tests/test_procpool.py` / the existing `fit_line_series` job test for how a job is tested).

  Run; see them fail.
- [ ] **Step 2: Implement** by calling `lss_core.fitcore.fluorescence.fit_line_series` (unchanged) once for the sum
  and once per present element.
- [ ] **Step 3: Run** the new tests and `tests/test_procjob*.py tests/test_fitcore_pin.py`. Commit: "fit_elements
  stand-in (line areas summed) with fitbench's interface, in the worker process (#570)".

### Task 3: the preference, the selector and switches on the MCA tab, Fit lines with elements, storage, exports

**Files:**
- Modify:
  - `lss_core/preferences.py`: `mca_elements` False;
  - `prefsdialog.py`: a check Row in the "Fluorescence detector" group, "Per-element fits (stand-in)", whose
    tooltip says what the stand-in is and that it waits for fitbench;
  - `mainwindow.py`;
  - `lss_core/workbook.py`: `'fluorescence elements'` in `KINDS`;
  - `docs/gui/inventory/*.yaml`, `ngui/layout.py`, `ngui/inventory_text.py`.
- Test: `tests/test_gui_mca_elements.py`

- [ ] **Step 1: Tests first** (synthetic seven-element file copied to `tmp_path`, `window.directory = str(tmp_path)`):
  - **the preference off** (default): the MCA tab looks and behaves as today, with no new control visible.
  - **the preference on, the controls:**
    - a row on the MCA tab with seven element tick boxes, "All" and "Centre" (element 1);
    - the switches "Elements" (off), "Sum" (on), "Combined" (on) and "Ratio" (off);
    - the selection and the switches are saved per SPEC file in its workbook Settings and restored when it
      reopens;
    - the Preferences `mca_channels` is the default for a file with no saved selection;
    - changing the selection re-sums without reading the file again (count `read_mca` calls).
  - **Fit lines with the preference on:**
    - it runs `fit_elements_job`;
    - `mcaIntData` stays the sum's, bit for bit against the preference off;
    - a new `window.mcaElementsData` holds, per point: frame, Qz, energy, the combined I and dI, and per element
      I, dI and flags.
  - **storage and export:**
    - Save to workbook writes the kind `'fluorescence elements'` in long form (frame, Qz, energy, element, I, dI,
      flag; element `'combined'` for the combined), with the method in the recipe;
    - reopening restores it;
    - the export writes `_flu_combined.txt` (x, I, dI) and `_flu_elements.txt` (x, then I and dI for each
      element), each with a header naming the elements and the method;
    - `_flu.txt` is unchanged.

  Run; see them fail.
- [ ] **Step 2: Implement.** Read how `mcaFitLines`, `saveMcaToWorkbook`, `mcaSaveIntData` and the workbook
  Settings work (`readSettings`/`writeSettings` or their names), and follow the same patterns. A long job reports
  progress and can be cancelled as Fit lines does (the `progress-and-threads` skill in `.claude/skills/`).
- [ ] **Step 3: Run** the new test and `tests/test_gui_mca*.py tests/test_mca_channels.py tests/test_gui_workbook.py
  tests/test_workbook*.py tests/test_gui_preferences*.py tests/test_gui_map.py tests/test_ngui*.py
  tests/test_mca_checks.py`, both modes. Commit: "MCA tab: element selector and view switches per SPEC file, Fit lines
  per element (stand-in), the 'fluorescence elements' workbook kind and exports, behind a preference off by default
  (#570)".

### Task 4: the four views

**Files:** `views/spectra.py` (overlay), `mainwindow.py` (`updateMcaIntPlot`, the ratio panel, the Fit check
page), `mcacheck.py` (an "Elements" page: 2×4 panels); tests `tests/test_gui_mca_element_views.py`.

- [ ] **Step 1: Tests first** (preference on, after Fit lines on the synthetic file):
  - **element colours:** seven fixed colours in a new `ELEMENT_COLOURS` in `lss_core/plotstyle.py`, distinct
    from `SCAN_COLOURS`. Choose them colour-blind distinct: the dataviz skill's validator, or a published
    colour-blind-safe set such as Okabe–Ito; say which.
  - **spectra overlay:** with "Elements" on, the picked point shows seven curves in `ELEMENT_COLOURS` plus its
    sum in black; other selected points show their sums only; with "Elements" off, nothing new is drawn.
  - **integrated pane:**
    - the sum as today (toolkit points);
    - "Combined" as hollow points (`V.points(..., mfc='none')`);
    - "Elements" as seven markerless thin lines in `ELEMENT_COLOURS`;
    - each switch hides or shows its curves;
    - the legend names them.
  - **ratio panel:** with "Ratio" on, a panel under the integrated pane draws each element's I divided by the
    sum's I against the same x, in `ELEMENT_COLOURS`, with errors propagated (`V.points` with yerr).
  - **Fit check "Elements" page:** 8 small panels (the seven and the sum) for the picked point, each with its data,
    fit and pulls, and its flags in the title; a click on one opens it in panel (b).

  Run; see them fail.
- [ ] **Step 2: Implement** through `views/plot.py` for the matplotlib panes and the SpectraPanel API for the
  overlay (keep its API names: main man's build self-test calls it).
- [ ] **Step 3: Run** the new test and `tests/test_gui_mca*.py tests/test_views_spectra*.py tests/test_gui_plot_style_*.py
  tests/test_plot_speed.py`, both modes. Commit: "MCA per-element views: overlay, result per element, ratio to the
  sum, Fit check Elements page; each with its switch (#570)".

### Task 5: docs and the real-data test

**Files:**
- `docs/MANUAL_NOTES.md`: one entry covering the preference, the selector, the switches and the views (rule 11).
- `docs/OUTPUT_DECISIONS.md`: a row for the new result. It is a stand-in, behind a preference, and the sum is
  unchanged.
- `docs/notes/2026-12-10-mca-per-element.md`: the owner's answers, gidder's field list and the stand-in.
- `tests/test_private_mca_elements.py`: marked `private`; it finds a real seven-element run through
  `tests/private_data.py`. Read how other `private` tests find their data. Never name the run in the test.

- [ ] **Step 1:** The private test reads the run with `ElementSpectra`. It checks that `sum()` equals
  `combine_channels` bit for bit, that every `dt_factor` lies in [1, 1.1], that `all_events_cps` is NaN, and that
  `rate()` is finite where present. It then runs the stand-in on three points and checks that the combined I is
  within 1 % of the sum's (gidder: 0.02 % on three real spectra). It skips cleanly when the data is absent (CI).
- [ ] **Step 2:** Write the docs.
- [ ] **Step 3:** The implementer runs the test only to see it skip (no private data in its reach). The controller
  runs it on this PC (`pytest -m private tests/test_private_mca_elements.py`) and reports `private: N passed on <sha>`. Commit: "Per-element MCA fits: docs, and the real-data test (#570)".
