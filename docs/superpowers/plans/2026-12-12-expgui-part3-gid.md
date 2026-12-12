# Experiment layout, part 3: GID Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the experiment layout's GID experiment, functional (#399; the owner, 2026-12-10: all five experiments
functional, in the order Alignment, Fluorescence, GID, GIXOS, GISAXS):
- one formula for a GID peak's d-spacing and coherence length, in a new Qt-free module `lss_core/gidpeaks.py` that
  `lss_core.dynamics.PeakTrack`, `dynamicstab.DynamicsTab` and the new pages all call;
- the GID recipe, the GID cut's recipe and item, the burn test's recipe and the Dynamics workbook items moved out of
  `mainwindow.py` into `lss_core` (`gid.script`, `gid.cut_script`, `gid.cut_item`, `burn.script`,
  `dynamics.workbook_items`), each proved unchanged in the main window by a before/after test;
- `expgui/gid.py`: Raw data (the frames fixed in 2θ, the usable pinhole columns, Monc and absorber), Reduce & fit
  (`Experiment.gid`'s map in Qxy × Qz, the Qxy cut with its peak fits, the Qz rod, each peak's d-spacing and
  coherence length, Save, Export), Dynamics (`dynamics.run`'s peaks against time, `Experiment.burn`'s verdict) and
  Compare (saved cuts overlaid with a linear ratio, each peak's position against the sample position);
- the core pieces the pages need: a Stop for `Experiment.gid` (`progress=`), `Experiment.gid_views` and
  `Experiment.gid_view_image` (the frames as Raw data draws them), `Experiment.dynamics` with a recipe `lss_core.live`
  remakes, `compare.peak_positions`, the burn routing fixed (`burn.scan_dth_deg`);
- a private real-data test the controller runs, the docs a user-visible change needs.

**Architecture:** every number on a page is an `lss_core` call made in a worker thread (expgui/base.py's `Worker`):
the model's job makes the map, the cuts, the fits and the peak table at once (`gid_job`), Raw data's and Dynamics'
pages run their own jobs (`views_job`, `image_job`, `dynamics_job`). The window and the pages write the same recipes
(`gid.script`, `gid.cut_script`, `burn.script`), so one series and one set of settings give one recipe in both.
Results are saved once per series and settings into the workbook in the output folder, each with a recipe
`lss_core.live.remake` runs again.

**Tech Stack:** Python 3, PyQt5, matplotlib (FigureCanvasQTAgg via `expgui.base.figure_card`), numpy, scipy; pytest
with xdist; `lss_core.progress`; `tests/synthetic/gid_pinhole.py`, `tests/synth.py`, `tests/gidkeep.py`.

**Spec:** `docs/superpowers/specs/2026-12-10-expgui-five-experiments-design.md` (section 3, GID; with its Principle,
Architecture, Saving, Tests and Coordination sections). Part 2's plan,
`docs/superpowers/plans/2026-12-10-expgui-part2-fluorescence.md`, its final review and re-review under
`.superpowers/sdd/2026-12-10-expgui-part2-fluorescence/`, and part 1's final review show the patterns this part follows
and the mistakes not to repeat (ensure queues `pending`; exceptions counted before `sweep.dispose`; an
OUTPUT_DECISIONS row for every new or changed output number; a page's own worker follows the series; `savedOf` for a
page's own saves; the private test judges an error by where it was raised).

## Global Constraints

- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is public), `Y:\`, a
  network drive, or a folder named `private`.
- Never write a local file path (a drive letter and a home folder) or a user/account name into any committed file,
  docstring, comment, test, MANUAL_NOTES entry or commit message — the repository is public. Refer to the
  interpreter as `git config lss.python`.
- No Qt in `lss_core`; no edits under `lss_core/fitcore/`; no fit or reduction computed in `expgui/`; never weaken a
  test. Code moved out of `mainwindow.py` is moved, not copied. The legacy export fixtures never change. Tests write
  only under `tmp_path` (one exception, Tasks 2 and 3's golden files, written once by hand with
  `LSS_UPDATE_GID_GOLDEN=1` before the move, as `LSS_UPDATE_CRASHES=1` writes the crash baselines).
- The owner's rule: where one choice is obviously better but more work, choose it.
- No verdict, threshold or default the owner has not given (the spec's Out of scope). The burn test's verdict is the
  existing `burn.analyse` with `Experiment.burn`'s defaults (threshold 0.05, confidence 0.95, the estimator
  `burn.DEFAULT_ESTIMATOR`), nothing new. The two band defaults of Reduce & fit (rulings 2 and 3) were confirmed by the
  owner on 2026-12-12 ("Those defaults are good"); the page and the note say what they are.
- Rule 16: a fit default ships only after a test on real data of that type. The private test of Task 9 is the
  controller's merge gate ("private: N passed on <sha>"); implementers never run it.
- `expgui/refl.py`, `expgui/align.py` and `expgui/fluo.py`'s behaviour and pinned objectNames are unchanged:
  `tests/test_expgui_refl.py`, `tests/test_expgui_atlas.py`, `tests/test_ngui_experiments.py`,
  `tests/test_expgui_align.py`, `tests/test_expgui_base.py`, `tests/test_expgui_window.py`,
  `tests/test_expgui_fluo.py` pass unchanged except for appended tests, with three exceptions, each said in its
  commit:
  - Task 5 changes the `functional_names` sentence of `tests/test_expgui_align.py` (line 376) to
    `'Reflectivity, GID, Fluorescence and Alignment & beam are'`, a deliberate "as coded" change of the registry's
    characterisation (rule 1);
  - Task 7 adds `base.wait_workers()` before `w.close()` in `tests/test_ngui_experiments.py`'s NX routing test
    (its tree click now starts a Dynamics run in a worker); no assertion changes;
  - Task 8 points `tests/test_ngui_experiments.py::test_reduce_on_arrival_fills_the_history` (line 123) at GISAXS's
    Compare history instead of GID's, which is None once GID's Compare is a `base.ComparePage`, and pins that None:
    a deliberate "as coded" change (rule 1).
- Every main-window GID, burn and dynamics test passes unchanged: `tests/test_gid_script.py` (slow),
  `tests/test_live_gid_cuts.py` (slow), `tests/test_workbook_gid_fit_distance.py` (slow),
  `tests/test_gui_gid_cut_distance.py`, `tests/test_gui_peak_fit.py`, `tests/test_detector_sizes.py`,
  `tests/test_gid_background_frame.py`, `tests/test_gui_background_list.py`, `tests/test_gui_burn_trends.py`,
  `tests/test_gui_burn_dose.py`, `tests/test_burn_compare.py`, `tests/test_gui_dynamics.py`, `tests/test_dynamics.py`,
  `tests/test_dynamics_interleaved.py`, `tests/test_gui_gid_burn_tabs.py`, `tests/test_gid_worksheet.py`,
  `tests/test_live.py`, `tests/test_gui_live.py`, `tests/test_burn.py`. Names they pin stay where they are, as thin
  delegates where the body moved: `MainWindow.gidScriptSettings` (returns `(gp, changed)`), `MainWindow.gidScript`,
  `MainWindow.gidBackgroundScript`, `MainWindow.recipe`, the attribute `MainWindow.burnScript`,
  `MainWindow.saveCutsToWorkbook`, `MainWindow.saveDynamicsToWorkbook`, `dynamics.SCHERRER_K`, `dynamics.TWO_PI`,
  `dynamics.PeakTrack.value`, the Script pane's `dynamics.run` line of `MainWindow.dynamicsRun` (unchanged) and every
  objectName of `dynamicstab.DynamicsTab`.
- The output folder is never beside the data (rule 7): tests pass `out_dir` under `tmp_path` or set
  `LSS_READER_LAYOUT_OUT`. NX school is copied into `tmp_path` before a window opens it.
- Rule 9: labels short, the why in tooltips. Rule 11, in the commit of the task that makes the change: every new
  control has a tooltip and a `docs/MANUAL_NOTES.md` line; every new or changed output number a row in the Defaults
  table of `docs/OUTPUT_DECISIONS.md` (after its last row, before "## Changes of output"), with before and after.
  Each task's "Trail" step names its lines; Task 9 adds only the note, the COMPARISONS row and
  `docs/gui/experiment_layout.md`.
- Every test that makes a Qt object, a model or a Worker (model-only tests included) takes the `recorder` fixture and
  asserts `recorder.exceptions == []`; GUI tests pass with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.
- Slots connected to a worker's signal are `@pyqtSlot` methods, never lambdas (part 1, CI of 0bd00b81).
- Text a page shows and a file writes is formatted once, in `lss_core`.
- Whatever `lss_core` computes for a page is computed in a job (a worker thread) and kept in its result; the GUI
  thread only draws it and picks among what is kept (the frame on show, the ticked curves).
- Tests of a GID map use `tests/gidkeep.py` (`gidkeep.keep(monkeypatch)`) where they test the pages and not the patch
  (#439: a patch made once per process), and the synthetic set `gid_pinhole.make_set(root, levels=2, points=11)`
  (2 s a map) unless the test says why it needs more.
- Run tests with `"$(git config lss.python)" -m pytest <files> -q -n 4 -p no:cacheprovider` from the repository root.
- Stage files by name, never `git add -A` or `git add .`. Commit messages end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push. Wrap docs at 120 characters.

## Rulings on questions the spec leaves open

The owner's rule decides where it applies ("where one choice is obviously better but more work, choose it").

1. **Where the one formula goes:** `lss_core/gidpeaks.py`, new, beside `lss_core/dynamics.py`. `dynamics` keeps
   `SCHERRER_K` and `TWO_PI` as names imported from it (tests and the export header use them), `PeakTrack.value`
   calls `gidpeaks.d_spacing` and `gidpeaks.coherence_length`, and `DynamicsTab`'s right axes use
   `gidpeaks.axis_d` and `gidpeaks.axis_coherence` (its local `inv` goes). Why: the spec asks for one formula; a
   bit-for-bit test against the old expressions proves the move changes no number.
2. **The Qxy cut's Qz band, when none is typed: the whole map** (confirmed by the owner, 2026-12-12: "Those defaults are good") (`gidpeaks.band_of` of the map's Qz rows, rounded
   outward to 1e-4), written into the recipe as numbers. Why: the layout's own reduction for a GID series is "the
   pinhole map and the Qxy cut of the whole map, peaks found and fitted" (`expgui/layout.py`, `AUTO_REDUCTION`); the
   window's default `0:1` leaves out the top of a map that reaches Qz 1.2 Å⁻¹ (NX does). The cut keeps the core's
   arithmetic (the last row inside the band is not summed, as in the window). A typed band wins.
3. **The Qz rod's Qxy band, when none is typed: the strongest fitted peak's centre ± FWHM/2** (confirmed by the owner, 2026-12-12)
   (`gidpeaks.rod_band`: the peak of largest area), else, with no peak fitted, the whole map's Qxy. Why: the layout's
   figure is "Qz cut along a Bragg rod"; the window's default `1:2` covers the whole Qxy range of most maps and so is
   no rod. More work than the window's default, and better. The half-width was the plan's choice; the owner
   confirmed it on 2026-12-12.
4. **Peak fits on the Qxy cut only**, with the window's Fit options as the preferences hold them
   (`peaks.options_from_dict(prefs['peak_fit'])`, the main window's "Fit peaks"), through `GIDResult.fit_cut` and
   `cut_distance_errors`. The rod is drawn, not fitted. Why: a Bragg rod's Qz profile is a form factor, not a peak;
   `cut_distance_errors` covers in-plane centres only.
5. **d and its error from the total centre σ:** the fit's σ and the S4–detector distance's σ in quadrature, as the
   Fits sheet's `centre_err_total` (#498, #503), when the distance's σ is known; the fit's alone otherwise. The
   coherence length's error from the FWHM's fit σ. Dynamics keeps the fit's σ (no distance per frame), so
   `PeakTrack` is unchanged. A new output number: an OUTPUT_DECISIONS row (Task 1).
6. **The coherence length is apparent** (0.9 × 2π / FWHM, the resolution not removed), as `lss_core.dynamics` says;
   the column's tooltip says so. Taking the resolution out is new physics (out of scope).
7. **The map's settings on the page:** Response and Distance (`GIDParams`' own choices) and Relax; every other
   worksheet setting at `GIDParams.for_detector`'s default. Background frames, a typed direct beam, bad pixels and
   frame subsets stay in the main window (background frames need frames chosen there, #469). The page says so in its
   Map group's tooltip and the note.
8. **Stop:** `GIDModel.PROGRESS` is True; `Experiment.gid(..., progress=)` checks the Progress before the patch, as
   each Qz level is mapped (the patch's own callback), after the join and before returning. A level being mapped
   finishes first. Why: a map takes 2 to 30 s; a series chosen by mistake must not hold the page.
9. **Burns kept apart from maps:** `GIDModel.KINDS = ('gid',)`; the routed 'burn-gid' series go to `model.burns`,
   which Dynamics lists. So the window's `open_spec` never puts a burn on show as a map, and neither `base.py` nor
   the window changes for it.
10. **Raw data uses the header's S4–detector distance** (`GIDParams.pinhole_distance_mm` 0): the calibrated distance
    is a product of the patch and is shown on Reduce & fit's info line. Raw data's movie is fixed in 2θ and β (one
    pair of limits for every frame of the series) with the usable columns' edges dotted.
11. **Dynamics embeds the window's `DynamicsTab`** (one widget for peaks against time, not built twice) and runs
    `dynamics.run` as the window calls it for GID frames: `fit=FitOptions(shape=tab.shape())`, `dose='photons'`, no
    MCA line, `errors` at the core's default.
12. **The burn test:** `Experiment.burn(scan, estimator=burn.DEFAULT_ESTIMATOR)` on the first scan of the burn
    series (a routed burn is one scan), with the beam size the main window passes when none is typed
    (`expgui.gid.burn_beam`: `exp.beam_width()` and `exp.beam_height(near=scan)`, `beam_mm` only where the height
    is known; the pre-flight scan P12), the dose unit at its default (photons). The verdict is the existing one. Its
    recipe always carries the errors keyword (`errors.script_kw(errors.DEFAULT)`): `live.remake` reads a burn recipe
    without one as `errors='legacy'` (P10), so the saved burn is remade as it was made.
13. **Dynamics saved with a recipe:** a new recipe method, `Experiment.dynamics` (`dynamics.run` on the file), and
    `live` method 'dynamics' (kind 'other'), so the page's Dynamics items are remade as every other result. The
    window's Save of Dynamics writes the same items as before, through `dynamics.workbook_items` (moved), without a
    recipe (unchanged).
14. **`GIDResult.products` is kept** once per axes (read-only arrays): a cut, its fit and the rod each made it again
    (2 to 4 s a call). The kept arrays are made read-only so that no caller can change them by mistake.
15. **`GIDResult.cut` outside the map raises `ValueError` with a sentence** (it raised `IndexError` from
    `np.where(...)[0][0]`), so a typed band outside the map is said on the page; the window's own cut
    (`updatePilGIDCutData`) is not this code and does not change.
16. **The burn routing reads Det_Th as `Experiment.burn` does** (`burn.scan_dth_deg`: the Det_Th column at the first
    point, else 2θ from H and K), the header parameter only where neither is there. The synthetic GID burn, whose
    Det_Th is a column only, then routes 'burn-gid' (it routed 'burn-ref').
17. **Compare tells Qxy cuts from Qz rods by the item's saved `settings['direction']`** (`item_axes`: ('Qxy', 'I') or
    ('Qz', 'I')): both save columns 'Q x', so the base would otherwise divide a rod by a cut.
18. **Peak positions against the sample position:** `Sample_X` of each item's first scan (the header parameter, as
    `compare.entries`' `positions`), against the item's first scan number when an item has none (said on the card).
19. **Not moved:** `MainWindow.updatePilGIDCutData`'s copy of the cut arithmetic, `MainWindow.saveCutFits` and the
    background-frame recipe (`gidBackgroundScript`). The window keeps them; a follow-up issue is opened for the cut
    arithmetic when Task 2 lands.
20. **The cut zone with the mouse** (the owner, 2026-12-12: "Add a feature to allow selecting with mouse on image the
    cut zone"; Task 6b): one band at a time is set by a drag, chosen by "Drag sets" (the Qz band of the cut, the
    default, or the Qxy band of the rod), as a matplotlib `SpanSelector` on the map card. Why one at a time: two
    selectors on one axes both take every press. Why `SpanSelector`: the page's figures are matplotlib cards
    (`base.figure_card`), and it gives resizing by the edges for free. It is made with `drag_from_anywhere=False`
    (a drag inside the band makes a new band; moving it by dragging inside would take every press inside the
    default whole-map band, the pre-flight scan P2) and hidden while its band is the default; a span narrower than
    one row (column) is a click and is ignored; a double-click resets. The map is kept by the file and its settings
    (`MapKeep`, `map_key`) so that a dragged band does not make it again: more work than redrawing, and obviously
    better (the owner's rule); the file is in the key so that a late map of the file before is never reused.

## Coordination (for the controller, not a task)

Post a #55 notice to main man and gidder before Tasks 1-4 land: they change `mainwindow.py`
(`gidScriptSettings`, `gidScript`, `saveCutsToWorkbook`, `burnShowScan`, `saveDynamicsToWorkbook`, as delegates),
`dynamicstab.py` (its right axes), `lss_core/dynamics.py` (`PeakTrack.value`, `workbook_items`, `recipe`),
`lss_core/gid.py` (`script_settings`, `script`, `cut_script`, `cut_item`, `FrameView`), `lss_core/experiment.py`
(`GIDResult.products` kept, `GIDResult.cut`'s error, `GIDResult.frame_shape`, `Experiment.gid(progress=)`,
`Experiment.gid_views`, `Experiment.gid_view_image`, `Experiment.dynamics`, `Experiment.burn` reading
`burn.scan_dth_deg`), `lss_core/burn.py` (`scan_dth_deg`, `script`), `lss_core/live.py` (method 'dynamics'),
`lss_core/compare.py` (`peak_positions`), the new `lss_core/gidpeaks.py`, and `expgui/window.py`
(`session_from_spec`, the registry). Nothing under `lss_core/fitcore/` changes; `expgui/base.py` does not change. Open
the follow-up issue of ruling 19 when Task 2 lands.

## File structure

| File | Role |
|---|---|
| `lss_core/gidpeaks.py` (new) | d-spacing and coherence length (one formula), the axis converters, the peak table's rows, cells and file, the two band defaults |
| `lss_core/dynamics.py` | `SCHERRER_K`, `TWO_PI` from gidpeaks; `PeakTrack.value` through it; `workbook_items` (moved); `recipe` |
| `dynamicstab.py` | right axes through `gidpeaks.axis_d`, `gidpeaks.axis_coherence` |
| `lss_core/gid.py` | `script_settings`, `script`, `cut_script`, `cut_item` (moved), `FrameView` |
| `lss_core/experiment.py` | `GIDResult` (`products` kept, `cut`'s ValueError, `frame_shape`), `Experiment.gid(progress=)`, `gid_views`, `gid_view_image`, `dynamics`; `burn` through `burn.scan_dth_deg` |
| `lss_core/burn.py` | `scan_dth_deg`, `script` (moved) |
| `lss_core/live.py` | method 'dynamics' (kind 'other') |
| `lss_core/compare.py` | `peak_positions` |
| `mainwindow.py` | delegates keep the pinned names |
| `expgui/gid.py` (new) | the model, its job, the four pages |
| `expgui/window.py`, `expgui/layout.py` | registry entry, burn routing, docstrings |
| `tests/test_gidpeaks.py`, `tests/test_gid_core_part3.py`, `tests/test_expgui_gid.py` (new) | public tests |
| `tests/test_gid_script_window.py`, `tests/reference/gid_script_window/*.json` (new) | the before/after tests of Tasks 2 and 3 |
| `tests/test_private_expgui_gid.py` (new) | the real-data test (controller only) |
| `docs/MANUAL_NOTES.md`, `docs/OUTPUT_DECISIONS.md` | the trail of each task, in its own commit (rule 11) |
| `docs/COMPARISONS.md`, `docs/notes/2026-12-12-expgui-gid.md`, `docs/gui/experiment_layout.md` | Task 9's trail |

---

### Task 1: One formula for d and the coherence length: `lss_core/gidpeaks.py`

**Files:**
- Create: `lss_core/gidpeaks.py`, `tests/test_gidpeaks.py`
- Modify: `lss_core/dynamics.py` (lines 42-43 and `PeakTrack.value`, about line 63), `dynamicstab.py` (`draw_panels`,
  about lines 317-325), `docs/MANUAL_NOTES.md`, `docs/OUTPUT_DECISIONS.md`

**Interfaces:**
- Consumes: `lss_core.fitcore.peaks.FitResult` (`.peaks`, each with `centre`, `centre_err`, `fwhm`, `fwhm_err`,
  `area`, `area_err`, `shape`); `GIDResult.cut_distance_errors`' shape (per group, per peak, a σ or None).
- Produces: `gidpeaks.SCHERRER_K`, `TWO_PI`, `d_spacing(centre, err)`, `coherence_length(fwhm, err)`, `axis_d(x)`,
  `axis_coherence(x)`, `PeakRow`, `peak_rows(groups, distance=None)`, `COLUMNS`, `cells(row)`, `HEADER`,
  `write(path, rows, label='GID cut')`, `band_of(values)`, `EMPTY_BAND`, `rows_summed(axis, band)`,
  `rod_band(groups)`, `band_text(band)`, `parse_band(text)`; `PeakRow` equality takes a NaN as equal to a NaN.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gidpeaks.py`:

```python
"""lss_core.gidpeaks: one formula for a GID peak's d-spacing and coherence length (#399 part 3), used by the
experiment layout's GID pages, lss_core.dynamics.PeakTrack and dynamicstab's right axes; bit for bit what PeakTrack
and the tab gave before. The peak table's rows, cells and file, and the two band defaults of Reduce & fit."""
import math

import numpy as np
import pytest

from lss_core import dynamics, gidpeaks
from lss_core.fitcore import peaks

_TWO_PI = 2.0 * math.pi           # dynamics' TWO_PI before the move
_K = 0.9                          # dynamics' SCHERRER_K before the move


def _old_d(c, e):                 # PeakTrack.value('d') before the move, verbatim
    with np.errstate(all='ignore'):
        return _TWO_PI / c, _TWO_PI * e / c ** 2


def _old_coherence(w, e):         # PeakTrack.value('coherence') before the move, verbatim
    with np.errstate(all='ignore'):
        return _K * _TWO_PI / w, _K * _TWO_PI * e / w ** 2


def _old_inv(f):                  # dynamicstab's local inv before the move, verbatim
    def g(x):
        x = np.asarray(x, float)
        with np.errstate(all='ignore'):
            return np.where(x > 0, f / np.where(x > 0, x, 1.0), np.nan)
    return g


VALUES = np.array([1.4637, 1.7135, 0.0, -0.3, np.nan, 1e-9, 12.5])
ERRORS = np.array([1e-4, 2e-3, 1e-3, 0.0, 1e-3, np.nan, 0.5])


def test_the_constants_are_one_and_the_same():
    assert gidpeaks.SCHERRER_K == _K and gidpeaks.TWO_PI == _TWO_PI
    assert dynamics.SCHERRER_K is gidpeaks.SCHERRER_K and dynamics.TWO_PI is gidpeaks.TWO_PI


def test_the_formulas_are_bit_for_bit_what_peaktrack_gave():
    for new, old in ((gidpeaks.d_spacing, _old_d), (gidpeaks.coherence_length, _old_coherence)):
        a, b = new(VALUES, ERRORS), old(VALUES, ERRORS)
        for x, y in zip(a, b):
            assert np.array_equal(x, y, equal_nan=True)
            assert x.tobytes() == y.tobytes()


def test_peaktrack_goes_through_the_one_formula(monkeypatch):
    n = len(VALUES)
    tr = dynamics.PeakTrack(1.46, np.ones(n), np.ones(n), np.ones(n), np.ones(n), VALUES, ERRORS, VALUES, ERRORS)
    for name, fn in (('d', _old_d), ('coherence', _old_coherence)):
        for x, y in zip(tr.value(name), fn(VALUES, ERRORS)):
            assert x.tobytes() == y.tobytes()
    seen = []
    monkeypatch.setattr(gidpeaks, 'd_spacing', lambda c, e: seen.append('d') or (c, e))
    monkeypatch.setattr(gidpeaks, 'coherence_length', lambda w, e: seen.append('L') or (w, e))
    tr.value('d')
    tr.value('coherence')
    assert seen == ['d', 'L']


def test_the_axis_converters_are_the_tab_s():
    x = np.array([0.0, -1.0, 1.4637, 0.05, np.nan])
    for new, f in ((gidpeaks.axis_d, _TWO_PI), (gidpeaks.axis_coherence, _K * _TWO_PI)):
        assert new(x).tobytes() == _old_inv(f)(x).tobytes()


def _fits(n_peaks=2):
    x = np.linspace(1.2, 1.7, 500)
    y = 10.0 + 900.0 * np.exp(-0.5 * ((x - 1.36) / 0.009) ** 2)
    if n_peaks > 1:
        y += 400.0 * np.exp(-0.5 * ((x - 1.4832) / 0.0125) ** 2)
    e = np.sqrt(y)
    return peaks.fit_all(x, y, e, peaks.FitOptions())


def test_peak_rows_take_the_total_centre_sigma_for_d():
    fits = _fits()
    assert sum(len(g.peaks) for g in fits) == 2
    dist = [[1e-3 for _p in g.peaks] for g in fits]
    rows = gidpeaks.peak_rows(fits, dist)
    flat = [p for g in fits for p in g.peaks]
    assert [(r.group, r.peak) for r in rows] == [(g + 1, k + 1) for g, gr in enumerate(fits)
                                                 for k in range(len(gr.peaks))]
    for r, p in zip(rows, flat):
        tot = float(np.hypot(p.centre_err, 1e-3))
        assert r.centre == p.centre and r.centre_err == p.centre_err
        assert r.centre_err_distance == 1e-3 and r.centre_err_total == tot
        assert r.d == _TWO_PI / p.centre and r.d_err == _TWO_PI * tot / p.centre ** 2
        assert r.coherence == _K * _TWO_PI / p.fwhm and r.coherence_err == _K * _TWO_PI * p.fwhm_err / p.fwhm ** 2
    plain = gidpeaks.peak_rows(fits)
    for r, p in zip(plain, flat):
        assert r.centre_err_distance is None and r.centre_err_total == p.centre_err
        assert r.d_err == _TWO_PI * p.centre_err / p.centre ** 2


def test_a_zero_centre_gives_inf_not_an_exception():
    class P:
        centre, centre_err, fwhm, fwhm_err, area, area_err, height, height_err, shape = (
            0.0, 0.1, 0.0, 0.1, 1.0, 0.1, 1.0, 0.1, 'gaussian')

    class G:
        peaks = [P()]
    r, = gidpeaks.peak_rows([G()])
    assert math.isinf(r.d) and math.isinf(r.coherence)


def test_the_cells_and_the_file(tmp_path):
    fits = _fits()
    rows = gidpeaks.peak_rows(fits, [[1e-3 for _p in g.peaks] for g in fits])
    cells = gidpeaks.cells(rows[0])
    assert len(cells) == len(gidpeaks.COLUMNS)
    assert cells[0] == '1' and cells[1] == '1' and '±' in cells[2] and '±' in cells[5]
    path = str(tmp_path / 'x_peaks.txt')
    gidpeaks.write(path, rows)
    lines = open(path).read().splitlines()
    assert lines[0] == gidpeaks.HEADER
    assert lines[0].split('\t')[-6:] == ['centre_err_distance', 'centre_err_total', 'd', 'd_err', 'coherence',
                                         'coherence_err']
    first = lines[1].split('\t')
    assert first[0] == 'GID cut' and first[1] == '1' and first[2] == '1'
    assert float(first[3]) == pytest.approx(rows[0].centre, rel=1e-7)
    assert float(first[-4]) == pytest.approx(rows[0].d, rel=1e-7)
    assert len(lines) == 1 + len(rows)


def test_the_band_defaults():
    assert gidpeaks.band_of(np.array([-0.04423, 0.5, 1.21998])) == (-0.0443, 1.2200)
    assert gidpeaks.band_of(np.array([np.nan, 0.2, 0.3])) == (0.2, 0.3)
    fits = _fits()
    big = max((p for g in fits for p in g.peaks), key=lambda p: p.area)
    lo, hi = gidpeaks.rod_band(fits)
    assert lo == pytest.approx(big.centre - big.fwhm / 2, abs=1e-4)
    assert hi == pytest.approx(big.centre + big.fwhm / 2, abs=1e-4)
    assert lo <= big.centre - big.fwhm / 2 and hi >= big.centre + big.fwhm / 2         # rounded outward
    assert gidpeaks.rod_band([]) is None
    assert gidpeaks.band_text((-0.0443, 1.22)) == '-0.0443:1.2200'
    assert gidpeaks.parse_band(' 0.1 : 0.25 ') == (0.1, 0.25)
    assert gidpeaks.parse_band('') is None
    for bad in ('1', 'a:b', '0.3:0.1', '0.2:0.2'):
        with pytest.raises(ValueError):
            gidpeaks.parse_band(bad)


def test_the_rows_a_cut_sums():
    y = np.array([0.0, 0.1, 0.2, 0.3, 0.4])
    assert gidpeaks.rows_summed(y, (0.1, 0.3)) == 2              # rows 1 and 2: the last inside is not summed
    assert gidpeaks.rows_summed(y, (0.12, 0.18)) == 0            # between two rows
    assert gidpeaks.rows_summed(y, (0.2, 0.2)) == 0              # one row: the core's cut is zeros
    assert gidpeaks.rows_summed(y, (0.5, 0.9)) == 0 and gidpeaks.EMPTY_BAND == 'no rows in this band'


def test_a_row_with_nan_errors_equals_its_copy():
    import dataclasses
    fits = _fits(1)
    r, = gidpeaks.peak_rows(fits)
    bad = dataclasses.replace(r, centre_err=float('nan'), centre_err_total=float('nan'), d_err=float('nan'))
    assert bad == dataclasses.replace(bad) and [bad] == [dataclasses.replace(bad)]
    assert bad != r and r == dataclasses.replace(r)
    assert dataclasses.replace(r, centre=r.centre + 1e-6) != r
```

- [ ] **Step 2: Run it to see it fail**

Run: `"$(git config lss.python)" -m pytest tests/test_gidpeaks.py -q -n 4 -p no:cacheprovider`
Expected: FAIL, `ModuleNotFoundError: No module named 'lss_core.gidpeaks'`.

- [ ] **Step 3: Write `lss_core/gidpeaks.py`**

```python
"""A GID peak's d-spacing and coherence length, one formula for every caller (#399 part 3): the experiment layout's
GID pages, lss_core.dynamics.PeakTrack (a peak followed through a run) and dynamicstab's right axes.

- d = 2π / centre (Å, the centre in Å⁻¹), its error 2π σ / centre² (first order);
- the coherence length L = K · 2π / FWHM with Scherrer's K = 0.9 (Å), its error K · 2π σ / FWHM². Apparent: the
  instrument's resolution is not taken out.

The arithmetic is written exactly as PeakTrack wrote it before (same constants, same order of operations), so the
numbers are the same bit for bit. Also the peak table of Reduce & fit (``peak_rows``, ``cells``, ``write``) and its
two band defaults (``band_of``: the whole map; ``rod_band``: the strongest peak's centre ± FWHM/2). No Qt."""
import math
from dataclasses import dataclass, fields

import numpy as np

SCHERRER_K = 0.9           # Scherrer constant for the coherence length 0.9 × 2π / FWHM(Qxy)
TWO_PI = 2.0 * math.pi

COLUMNS = ('Group', 'Peak', 'Qxy (1/Å)', 'FWHM (1/Å)', 'Area', 'd (Å)', 'L (Å)')
HEADER = ('# cut\tgroup\tpeak\tcentre\tcentre_err\tfwhm\tfwhm_err\theight\theight_err\tarea\tarea_err\tshape'
          '\tcentre_err_distance\tcentre_err_total\td\td_err\tcoherence\tcoherence_err')


def d_spacing(centre, err):
    """(d, σ_d) of a centre (Å⁻¹) and its σ: 2π / centre and 2π σ / centre² (arrays or numpy scalars; a zero centre
    gives inf, not an exception)."""
    c, e = centre, err
    with np.errstate(all='ignore'):
        return TWO_PI / c, TWO_PI * e / c ** 2


def coherence_length(fwhm, err):
    """(L, σ_L) of a FWHM (Å⁻¹) and its σ: SCHERRER_K · 2π / FWHM and SCHERRER_K · 2π σ / FWHM² (apparent: the
    resolution is not taken out)."""
    w, e = fwhm, err
    with np.errstate(all='ignore'):
        return SCHERRER_K * TWO_PI / w, SCHERRER_K * TWO_PI * e / w ** 2


def _inverse(f):
    def g(x):
        x = np.asarray(x, float)
        with np.errstate(all='ignore'):
            return np.where(x > 0, f / np.where(x > 0, x, 1.0), np.nan)
    return g


axis_d = _inverse(TWO_PI)                          # a centre axis (Å⁻¹) read as d (Å), and back: f(f(x)) = x
axis_coherence = _inverse(SCHERRER_K * TWO_PI)     # a FWHM axis (Å⁻¹) read as L (Å), and back


@dataclass(eq=False)
class PeakRow:
    """One fitted peak of a cut: ``group`` and ``peak`` count from 1 (FitResult and its peaks); ``centre_err`` the
    fit's σ, ``centre_err_distance`` the S4–detector distance's (None: not known), ``centre_err_total`` the two in
    quadrature (the fit's alone without the distance's), which ``d_err`` is made from. Two rows are equal when every
    field is, a NaN equal to a NaN (a fit that gave no error): whether a row is already saved must not depend on
    NaN != NaN (the pre-flight scan, P17)."""
    group: int
    peak: int
    centre: float
    centre_err: float
    centre_err_distance: object
    centre_err_total: float
    fwhm: float
    fwhm_err: float
    height: float
    height_err: float
    area: float
    area_err: float
    shape: str
    d: float
    d_err: float
    coherence: float
    coherence_err: float

    def __eq__(self, other):
        if not isinstance(other, PeakRow):
            return NotImplemented
        for f in fields(self):
            a, b = getattr(self, f.name), getattr(other, f.name)
            if a == b or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)):
                continue
            return False
        return True

    __hash__ = None


def peak_rows(groups, distance=None):
    """A PeakRow per fitted peak of ``groups`` (lss_core.fitcore.peaks.FitResult list, GIDResult.fit_cut's), with
    ``distance`` (GIDResult.cut_distance_errors': per group, per peak, a σ or None; None for none)."""
    rows = []
    for g, fr in enumerate(groups):
        for k, p in enumerate(fr.peaks):
            de = None
            if distance is not None and g < len(distance) and distance[g] is not None and k < len(distance[g]):
                de = distance[g][k]
            tot = float(p.centre_err) if de is None else float(np.hypot(p.centre_err, de))
            d, d_err = d_spacing(np.float64(p.centre), np.float64(tot))
            L, L_err = coherence_length(np.float64(p.fwhm), np.float64(p.fwhm_err))
            rows.append(PeakRow(g + 1, k + 1, float(p.centre), float(p.centre_err), None if de is None else float(de),
                                tot, float(p.fwhm), float(p.fwhm_err), float(p.height), float(p.height_err),
                                float(p.area), float(p.area_err), str(p.shape), float(d), float(d_err), float(L),
                                float(L_err)))
    return rows


def cells(row):
    """The texts of ``row`` under ``COLUMNS`` (the page's table)."""
    return ['%d' % row.group, '%d' % row.peak, '%.5g ± %.2g' % (row.centre, row.centre_err_total),
            '%.4g ± %.2g' % (row.fwhm, row.fwhm_err), '%.4g ± %.2g' % (row.area, row.area_err),
            '%.5g ± %.2g' % (row.d, row.d_err), '%.4g ± %.2g' % (row.coherence, row.coherence_err)]


def write(path, rows, label='GID cut'):
    """The peak table as text: ``HEADER``, then a line per row (the columns of the main window's "Export the peak
    fits", with the group, and d, its σ, the coherence length and its σ after them). Returns ``path``."""
    with open(path, 'w') as f:
        f.write(HEADER + '\n')
        for r in rows:
            f.write('%s\t%d\t%d\t%s\t%s\t%s\t%s\t%s\n' % (
                label, r.group, r.peak,
                '\t'.join('%.8g' % v for v in (r.centre, r.centre_err, r.fwhm, r.fwhm_err, r.height, r.height_err,
                                                 r.area, r.area_err)),
                r.shape, '' if r.centre_err_distance is None else '%.8g' % r.centre_err_distance,
                '%.8g' % r.centre_err_total,
                '\t'.join('%.8g' % v for v in (r.d, r.d_err, r.coherence, r.coherence_err))))
    return path


def band_of(values):
    """(lo, hi) over every finite value of ``values`` (a map's Qz rows or Qxy columns), rounded outward to 1e-4."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    return (math.floor(float(v.min()) * 1e4) / 1e4, math.ceil(float(v.max()) * 1e4) / 1e4)


EMPTY_BAND = 'no rows in this band'     # what the page says of a cut that sums no row (column) of the map


def rows_summed(axis, band):
    """How many rows (columns) of the map's ``axis`` GIDResult.cut sums over ``band``, by its arithmetic: from the
    first at or above band[0] up to, but not including, the last at or below band[1]. 0 when the band falls between
    two rows or holds one row only (the core then gives a cut of zeros, as tests/test_gid_error_parts.py pins): the
    page says EMPTY_BAND instead of fitting or saving zeros."""
    a = np.asarray(axis, float)
    at_lo, at_hi = np.where(a >= float(band[0]))[0], np.where(a <= float(band[1]))[0]
    if not len(at_lo) or not len(at_hi):
        return 0
    return max(0, int(at_hi[-1] - at_lo[0]))


def rod_band(groups):
    """(lo, hi) Qxy of the strongest fitted peak of ``groups`` (largest area): its centre ± FWHM/2, rounded outward
    to 1e-4; None when no peak was fitted."""
    best = None
    for fr in groups or []:
        for p in fr.peaks:
            if np.isfinite(p.area) and np.isfinite(p.centre) and np.isfinite(p.fwhm) and p.fwhm > 0 and (
                    best is None or p.area > best.area):
                best = p
    if best is None:
        return None
    return band_of([best.centre - best.fwhm / 2.0, best.centre + best.fwhm / 2.0])


def band_text(band):
    """'lo:hi' of a band, 4 decimals (the field's and the saved item's text)."""
    return '%.4f:%.4f' % (float(band[0]), float(band[1]))


def parse_band(text):
    """(lo, hi) of a typed 'lo:hi' band, None for an empty field; ValueError with a sentence otherwise."""
    t = str(text or '').strip()
    if not t:
        return None
    parts = t.split(':')
    if len(parts) != 2:
        raise ValueError('type the band as lo:hi (1/Å), not %r' % t)
    try:
        lo, hi = float(parts[0]), float(parts[1])
    except ValueError:
        raise ValueError('type the band as two numbers lo:hi (1/Å), not %r' % t) from None
    if not hi > lo:
        raise ValueError('the band\'s hi must be above its lo (%r)' % t)
    return (lo, hi)
```

- [ ] **Step 4: `lss_core.dynamics` and `dynamicstab` through it**

In `lss_core/dynamics.py`, replace lines 42-43

```python
SCHERRER_K = 0.9           # Scherrer constant for the coherence length 0.9 × 2π / FWHM(Qxy)
TWO_PI = 2.0 * math.pi
```

with

```python
from .gidpeaks import SCHERRER_K, TWO_PI     # noqa: E402 (one formula, lss_core.gidpeaks; the names stay here)
```

and the two derived branches of `PeakTrack.value` with

```python
        from . import gidpeaks
        if name == 'd':
            return gidpeaks.d_spacing(self.centre, self.centre_err)
        if name == 'coherence':
            return gidpeaks.coherence_length(self.fwhm, self.fwhm_err)
        return getattr(self, name), getattr(self, name + '_err')
```

Keep `import math` if anything else in the module uses it (`grep -n "math\." lss_core/dynamics.py`); remove it
otherwise. In `dynamicstab.py` `draw_panels`, replace the local `inv` and its two uses with

```python
        from lss_core import gidpeaks
        ax[2].secondary_yaxis('right', functions=(gidpeaks.axis_d, gidpeaks.axis_d)).set_ylabel('d (Å)')
        ax[3].secondary_yaxis('right', functions=(gidpeaks.axis_coherence, gidpeaks.axis_coherence)).set_ylabel(
            'coherence (Å)')
```

- [ ] **Step 5: Run the tests**

Run: `"$(git config lss.python)" -m pytest tests/test_gidpeaks.py tests/test_dynamics.py tests/test_gui_dynamics.py tests/test_dynamics_interleaved.py -q -n 4 -p no:cacheprovider`
Expected: PASS.

- [ ] **Step 6: Trail**

`docs/OUTPUT_DECISIONS.md`, a row after the Defaults table's last row: "GID peak d-spacing error (Experiment layout,
GID › Reduce & fit): before — none on a page (the main window gives no d for a cut's peak; Dynamics gives d with the
fit's σ); after — d = 2π / centre with σ from the total centre σ (fit and S4–detector distance in quadrature, as the
Fits sheet's centre_err_total), L = 0.9 × 2π / FWHM (apparent), both through lss_core.gidpeaks, the one formula
Dynamics also uses (#399)." No MANUAL_NOTES line (no control yet).

- [ ] **Step 7: Commit**

```bash
git add lss_core/gidpeaks.py lss_core/dynamics.py dynamicstab.py tests/test_gidpeaks.py docs/OUTPUT_DECISIONS.md
git commit -m "gidpeaks: one formula for a GID peak's d-spacing and coherence length (#399 part 3)

PeakTrack.value and DynamicsTab's right axes go through lss_core.gidpeaks; bit-for-bit test against the old
expressions. Peak table rows (d from the total centre sigma), cells, file, and the two band defaults.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 2: The GID recipe, the GID cut's recipe and item into `lss_core.gid`; `GIDResult` kept, said, stoppable

**Files:**
- Create: `tests/test_gid_script_window.py`, `tests/reference/gid_script_window/*.json` (written once by hand, Step 2),
  `tests/test_gid_core_part3.py`
- Modify: `lss_core/gid.py` (after `BEFORE_500`, about line 588), `lss_core/experiment.py` (`GIDResult`, about line
  563; `Experiment.gid`, about line 1437), `mainwindow.py` (`gidScriptSettings` about line 9750, `gidScript` about line
  9792, `saveCutsToWorkbook` about line 15455), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: `GIDParams.changed`, `GIDParams.for_detector`, `BEFORE_483`, `BEFORE_500`; `gid.pinhole_patch`'s
  `progress(stage, k, n)`; `lss_core.progress.Progress` (`check`, `update(done, total, text)`, both raise
  `Cancelled` once cancelled; `parallel_map` raises an item's exception again, so a Cancelled raised in the patch's
  callback ends the patch).
- Produces: `gid.script_settings(gp, shape)`, `gid.script(scans, axes, gp, shape, relax=False, points=None, more=(),
  more_head='', name='result')`, `gid.cut_script(map_recipe, direction, lo, hi, fit=None)`, `gid.cut_item(scans,
  direction, range_text, data, axes='Q', fits=None, distance=None, label='GID cut')`; `GIDResult.products` kept
  (read-only views), `GIDResult.cut` raising ValueError outside the map, `GIDResult.frame_shape`;
  `Experiment.gid(..., progress=None)`.

- [ ] **Step 1: Write the before/after test of the window (it passes before the move once its goldens exist)**

Create `tests/test_gid_script_window.py`:

```python
"""Before/after of the moves into lss_core of #399 part 3: the main window's GID recipe (gidScript,
gidScriptSettings), its GID cut items and recipes (saveCutsToWorkbook), its burn test recipe (burnScript) and its
Dynamics items (saveDynamicsToWorkbook) are what they were before the move. The goldens under
tests/reference/gid_script_window/ were written once by hand, before the move, with LSS_UPDATE_GID_GOLDEN=1; a test
never writes them otherwise. Synthetic data only: a noiseless pinhole set of two levels of 11 frames
(tests/synthetic/gid_pinhole.py) and the burn sets of tests/synth.py. Numbers are stored at full precision (repr)
and compared to rel 1e-9 (REL), the numbers inside a recipe's text too, so that a last-digit flip between CI's CPUs
(AGENTS.md: OpenBLAS unpinned, AMD and Intel runners) does not fail a golden; keys, lengths, integers and every word
of text exactly."""
import dataclasses
import json
import os
import re

import numpy as np
import pytest

import gidkeep
import sweep
import synth
from synthetic import gid_pinhole as gp

pytestmark = pytest.mark.gui
HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'reference', 'gid_script_window')
UPDATE = os.environ.get('LSS_UPDATE_GID_GOLDEN') == '1'


REL = 1e-9                         # the relative tolerance of every number (the ruling of the pre-flight scan)
NUM = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?')


def _same(got, want, where='$'):
    """``got`` is ``want``: dict keys, list lengths, integers, None, booleans and the words of a text exactly;
    floats, and the numbers inside a text, to rel REL (abs 1e-12 about zero)."""
    if isinstance(want, dict):
        assert isinstance(got, dict) and sorted(got) == sorted(want), where
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k))
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for k, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, k))
    elif isinstance(want, str):
        assert isinstance(got, str) and NUM.split(got) == NUM.split(want), (where, got, want)
        for g, w in zip(NUM.findall(got), NUM.findall(want)):
            assert g == w or float(g) == pytest.approx(float(w), rel=REL, abs=1e-12), (where, g, w)
    elif want is None or isinstance(want, bool) or (isinstance(want, int) and isinstance(got, int)):
        assert got == want, (where, got, want)
    else:
        assert isinstance(got, (int, float)) and not isinstance(got, bool), (where, got)
        assert float(got) == pytest.approx(float(want), rel=REL, abs=1e-12), (where, got, want)


def _golden(name, got):
    got = json.loads(json.dumps(got, sort_keys=True))     # full precision: json writes a float's repr
    path = os.path.join(REF, name + '.json')
    if UPDATE:
        os.makedirs(REF, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path) as f:
        want = json.load(f)
    _same(got, want)


def _num(v):
    return None if v is None or not np.isfinite(v) else float(v)


def _fit(g):
    """A fitted group as numbers (its summary text rounds the errors to 2 digits): per peak the centre, FWHM and area
    with their errors, then χ²/dof and the message."""
    return dict(peaks=[[_num(getattr(p, k)) for k in ('centre', 'centre_err', 'fwhm', 'fwhm_err', 'area', 'area_err')]
                       for p in (g.peaks or [])],
                chi2_dof=_num(getattr(g, 'chi2_dof', None)), message=str(getattr(g, 'message', '') or ''))


def _items(items):
    """Workbook items as JSON: arrays by shape and column sums, fits by their summaries."""
    out = []
    for it in items:
        d = {}
        for k, v in sorted(it.items()):
            if k == 'data':
                a = np.asarray(v, float)
                d[k] = dict(shape=list(a.shape), sums=[_num(s) for s in np.nansum(a, axis=0)])
            elif k == 'fits':
                d[k] = [[lab, [_fit(g) for g in groups]] for lab, groups in v]
            elif k == 'fit_distance':
                d[k] = {lab: [None if row is None else [_num(x) for x in row] for row in rows]
                        for lab, rows in v.items()}
            elif k == 'map_xyz':
                d[k] = [_num(np.nansum(np.asarray(a, float))) for a in v]
            elif isinstance(v, (str, int, float, list, dict, type(None))):
                d[k] = v
            else:
                d[k] = repr(v)
        out.append(d)
    return out


def _rows(w, scans):
    """The scan list's rows of ``scans``."""
    lw = w.ui.scanListWidget
    out = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            out.append(k)
    return out


@pytest.fixture
def gidset(window, qapp, tmp_path, monkeypatch):
    gidkeep.keep(monkeypatch)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows(window, truth.scan_numbers()))
    sweep._select_images(window, qapp)
    return window


def _script_and_settings(w):
    gpar, changed = w.gidScriptSettings()
    return dict(script=w.gidScript('result', 'Q'), angles=w.gidScript('result', 'Angles'), params=repr(gpar),
                changed=list(changed))


def test_the_gid_recipe_is_as_before(gidset, qapp, recorder):
    w = gidset
    got = dict(default=_script_and_settings(w))
    base = w.gidParams
    w.gidParams = dataclasses.replace(base, response='physical', distance='header')
    got['response_distance'] = _script_and_settings(w)
    w.gidParams = dataclasses.replace(base, pinhole=False)
    got['legacy'] = _script_and_settings(w)
    w.gidParams = base
    w.pilGIDRelax = 1
    got['relax'] = _script_and_settings(w)
    w.pilGIDRelax = 0
    w.ui.pilSpecCheckBox.setChecked(False)
    got['db_pos'] = _script_and_settings(w)
    w.ui.pilSpecCheckBox.setChecked(True)
    w.ui.pilBPCiteSpinBox.setValue(2)
    w.ui.pilBPCfacSpinBox.setValue(3)
    got['bad_pixels'] = _script_and_settings(w)
    w.ui.pilBPCiteSpinBox.setValue(0)
    sweep._select_images(w, qapp, list(range(0, w.ui.imageListWidget.count(), 2)))
    got['subset'] = _script_and_settings(w)
    _golden('gid_script', got)
    assert recorder.exceptions == []


def _cut_items(w, qapp, monkeypatch, direction, fit):
    axis = w.pilGIDYAxs_Q[:, 0] if direction == 0 else w.pilGIDXAxs_Q[0, :]
    lo, hi = float(axis[len(axis) // 4]), float(axis[3 * len(axis) // 4])
    w.ui.pilCutDirComboBox.setCurrentIndex(direction)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (lo, hi))
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    if fit:
        w.fitCuts()
        qapp.processEvents()
    got = []
    monkeypatch.setattr(w, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    w.saveCutsToWorkbook()
    return got


def test_the_gid_cut_items_and_recipes_are_as_before(gidset, qapp, recorder, monkeypatch):
    w = gidset
    w.gidPatchPushButton.click()
    qapp.processEvents()
    got = dict(h_fitted=_cut_items(w, qapp, monkeypatch, 0, True))
    w.cutFitResults = []
    got['v'] = _cut_items(w, qapp, monkeypatch, 1, False)
    assert got['h_fitted'] and got['h_fitted'][0][0] == 'gid cut'
    assert 'fits = gid.fit_cut(' in got['h_fitted'][0][1][0]['recipe']
    _golden('gid_cut_items', got)
    assert recorder.exceptions == []
```

- [ ] **Step 2: Write the goldens before the move, by hand, and see the test pass**

Run, before any code change:
`LSS_UPDATE_GID_GOLDEN=1 QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gid_script_window.py -q -p no:cacheprovider`
then without `LSS_UPDATE_GID_GOLDEN`:
`QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gid_script_window.py -q -n 4 -p no:cacheprovider`
Expected: PASS. Read `tests/reference/gid_script_window/gid_script.json` and `gid_cut_items.json`: they hold recipes,
labels, column names and numbers, and no path (the window's recipes name no file); if a value names a path, stop and
say so. Commit the goldens and the test alone:

```bash
git add tests/test_gid_script_window.py tests/reference/gid_script_window/gid_script.json tests/reference/gid_script_window/gid_cut_items.json
git commit -m "GID recipe and cut items: goldens of the main window before the move (#399 part 3)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 3: Write the failing core test**

Create `tests/test_gid_core_part3.py` (Tasks 3 and 4 append to it):

```python
"""The core pieces of the experiment layout's GID pages (#399 part 3): the GID recipe written once
(lss_core.gid.script, cut_script, cut_item), GIDResult's products kept and its cut said outside the map, a Stop for
Experiment.gid, and (Tasks 3 and 4) the burn routing and recipe, Experiment.dynamics with its recipe, the frames as
Raw data draws them and the peak positions of saved cuts. Synthetic data and NX school (public)."""
import os
import shutil

import numpy as np
import pytest

import synth
from lss_core import gid as gidmod
from lss_core import live, progress
from lss_core.experiment import Experiment
from lss_core.fitcore import peaks
from synthetic import gid_pinhole as gp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
SHAPE = (487, 195)                 # the synthetic set's frames, the Pilatus 100K's


@pytest.fixture(scope='module')
def gidmap(tmp_path_factory):
    root = str(tmp_path_factory.mktemp('gid3'))
    spec, truth = gp.make_set(root, levels=2, points=11)
    scans = truth.scan_numbers()
    return spec, scans, Experiment(spec).gid(scans)


def test_the_recipe_names_what_the_window_names():
    g = gidmod.GIDParams.for_detector(SHAPE)
    assert gidmod.script_settings(g, SHAPE) == ['response', 'distance', 'beam_levels']
    assert gidmod.script([1, 2], 'Q', g, SHAPE) == (
        "from lss_core.gid import GIDParams\n"
        "gid = exp.gid([1, 2], axes='Q', params=GIDParams(response='beam', distance='calibrate', "
        "beam_levels='shared'))\ngid.save('result')")
    legacy = gidmod.GIDParams.for_detector(SHAPE, pinhole=False)
    assert gidmod.script_settings(legacy, SHAPE) == ['pinhole']
    small = gidmod.GIDParams.for_detector((619, 487), pinhole=False)
    assert gidmod.script_settings(small, (619, 487)) == ['row_max', 'pinhole']      # GIDParams' field order
    assert gidmod.script([3], 'Angles', g, SHAPE, relax=True, points={3: [0, 2]}, more=['db_pos=(1.0, 2.0)'],
                         more_head='from lss_core import absorbers\n', name='x') == (
        "from lss_core import absorbers\nfrom lss_core.gid import GIDParams\n"
        "gid = exp.gid([3], axes='Angles', params=GIDParams(response='beam', distance='calibrate', "
        "beam_levels='shared'), relax=True, points={3: [0, 2]}, db_pos=(1.0, 2.0))\ngid.save('x')")


def test_the_cut_recipe_and_item(gidmap):
    spec, scans, res = gidmap
    base = gidmod.script(scans, 'Q', res.params, res.frame_shape)
    rec = gidmod.cut_script(base, 'Q H', 0.0, 0.5)
    assert rec == base + "\ncut = gid.cut('Q H', (0.0, 0.5))"
    opts = peaks.FitOptions()
    fitted = gidmod.cut_script(base, 'Q H', 0.0, 0.5, opts)
    assert fitted == ('from lss_core.fitcore import peaks\n' + base + "\ncut = gid.cut('Q H', (0.0, 0.5))"
                      "\nfits = gid.fit_cut('Q H', (0.0, 0.5), peaks.%r)" % (opts,))
    call, again, used, _pts = live.remake(fitted, scans, Experiment(spec))
    assert np.allclose(again.cut_data, res.cut('Q H', (0.0, 0.5)), rtol=1e-10, equal_nan=True)
    fits = res.fit_cut('Q H', (0.0, 0.5), opts)
    dist = [[1e-4 for _p in g.peaks] for g in fits]
    it = gidmod.cut_item(scans, 'Q H', '0.0000:0.5000', res.cut('Q H', (0.0, 0.5)), fits=fits, distance=dist)
    assert it['label'] == 'GID cut, Q H 0.0000:0.5000' and it['columns'] == ['Q x', 'I', 'dI']
    assert it['settings'] == dict(direction='Q H', range='0.0000:0.5000', axes='Q')
    assert it['fits'] == [('GID cut', fits)] and it['fit_distance'] == {'GID cut': dist}
    plain = gidmod.cut_item(scans, 'Q V', '1.3:1.4', res.cut('Q V', (1.3, 1.4)))
    assert plain['fits'] == [] and 'fit_distance' not in plain and plain['columns'] == ['Q x', 'I', 'dI']


def test_products_are_kept_once_per_axes_and_read_only(gidmap, monkeypatch):
    spec, scans, res = gidmap
    calls = []
    real = gidmod.products
    monkeypatch.setattr(gidmod, 'products', lambda *a, **k: calls.append(a[4]) or real(*a, **k))
    res.__dict__.pop('_products', None)
    p = res.products('Q')
    res.cut('Q H', (0.0, 0.5))
    res.fit_cut('Q H', (0.0, 0.5))
    res.cut('Q V', (1.3, 1.4))
    assert calls == ['Q']
    res.products('Angles')
    assert calls == ['Q', 'Angles']
    with pytest.raises(ValueError):
        p['data'][0, 0] = 1.0                                    # read-only: copy first
    assert res.data.flags.writeable                              # the map's own arrays are not made read-only
    res.err = res.err.copy()                                     # another array: made again
    res.products('Q')
    assert calls == ['Q', 'Angles', 'Q']


def test_a_cut_outside_the_map_says_so(gidmap):
    _spec, _scans, res = gidmap
    with pytest.raises(ValueError, match='outside the map'):
        res.cut('Q H', (5.0, 6.0))
    with pytest.raises(ValueError, match='outside the map'):
        res.cut('Q V', (-3.0, -2.0))


def test_the_map_knows_its_frames_shape(gidmap):
    assert gidmap[2].frame_shape == SHAPE


def test_a_stop_ends_the_map(gidmap, monkeypatch):
    spec, scans, res = gidmap
    exp = Experiment(spec)
    p = progress.Progress('test', track=False)
    p.cancel()
    with pytest.raises(progress.Cancelled):
        exp.gid(scans, progress=p)                               # before the patch
    p2 = progress.Progress('test', track=False)
    real = gidmod.pinhole_patch

    def cancelled_meanwhile(frames, params, log=None, progress=None, workers=None):
        p2.cancel()
        return real(frames, params, log=log, progress=progress, workers=workers)
    monkeypatch.setattr(gidmod, 'pinhole_patch', cancelled_meanwhile)
    with pytest.raises(progress.Cancelled):
        exp.gid(scans, progress=p2)                              # as the first level is mapped


def test_a_progress_changes_no_number(gidmap):
    spec, scans, res = gidmap
    p = progress.Progress('test', track=False)
    again = Experiment(spec).gid(scans, progress=p)
    for k in ('x', 'y', 'data', 'err'):
        assert np.array_equal(getattr(again, k), getattr(res, k), equal_nan=True)
```

- [ ] **Step 4: Run it to see it fail**

Run: `"$(git config lss.python)" -m pytest tests/test_gid_core_part3.py -q -n 4 -p no:cacheprovider`
Expected: FAIL (`AttributeError: module 'lss_core.gid' has no attribute 'script_settings'`, `frame_shape`, the
`progress` keyword).

- [ ] **Step 5: The recipe writers in `lss_core/gid.py`**

After `BEFORE_500` (about line 588), add:

```python
def script_settings(gp, shape):
    """The names a GID recipe must give for the settings ``gp`` on frames of ``shape``: those that differ from
    GIDParams()'s, or the last row alone when only it differs from what exp.gid takes without params (the frames'
    last row: the 100K's 486 typed on a larger detector); for a pinhole map also the settings whose defaults #483
    and #500 changed, always named so that a recipe of today remakes as it was made (moved from the main window's
    gidScriptSettings)."""
    changed = gp.changed()
    if not changed and gp != GIDParams.for_detector(shape):
        changed = ['row_max']
    if gp.pinhole:
        changed += [k for k in list(BEFORE_483) + list(BEFORE_500) if k not in changed]
    return changed


def script(scans, axes, gp, shape, relax=False, points=None, more=(), more_head='', name='result'):
    """The lss_core call that remakes a GID map (moved from the main window's gidScript, #145): ``exp.gid(scans,
    axes=..., params=GIDParams(...), relax=True, points={...}, <more>)`` and ``gid.save(name)``. ``gp`` the settings
    on frames of ``shape`` (``script_settings`` names them); ``points`` {scan: frames} where not every frame was
    used; ``more`` further keywords as text (the window's background frames, error model, typed direct beam, bad
    pixels), ``more_head`` the import lines they need."""
    kw = ['axes=%r' % axes]
    changed = script_settings(gp, shape)
    head = ''
    if changed:
        head = 'from lss_core.gid import GIDParams\n'
        kw.append('params=GIDParams(%s)' % ', '.join('%s=%r' % (k, getattr(gp, k)) for k in changed))
    if relax:
        kw.append('relax=True')
    if points:
        kw.append('points=%r' % points)
    kw += list(more)
    return more_head + head + 'gid = exp.gid(%r, %s)\ngid.save(%r)' % (list(scans), ', '.join(kw), name)


def cut_script(map_recipe, direction, lo, hi, fit=None):
    """A GID cut's recipe: the map's (``script``) and ``cut = gid.cut(direction, (lo, hi))`` (#145); with ``fit`` (a
    FitOptions) the cut's peak fits after it, ``fits = gid.fit_cut(...)`` (#503), which lss_core.live remakes with
    their centres' S4–detector distance σ (moved from the main window's saveCutsToWorkbook)."""
    gidcut = '%r, (%r, %r)' % (direction, lo, hi)
    recipe = map_recipe + '\ncut = gid.cut(%s)' % gidcut
    if fit is not None:
        recipe = 'from lss_core.fitcore import peaks\n' + recipe + '\nfits = gid.fit_cut(%s, peaks.%r)' % (gidcut, fit)
    return recipe


def cut_item(scans, direction, range_text, data, axes='Q', fits=None, distance=None, label='GID cut'):
    """The workbook item of a GID cut (kind 'gid cut'), as the main window's Save writes it (moved from its
    saveCutsToWorkbook): label '<label>, <direction> <range>', columns '<Q> x', I, dI, the settings it was made
    with, its peak fits (``fits``, GIDResult.fit_cut's) and their centres' S4–detector distance σ (``distance``,
    GIDResult.cut_distance_errors'; kept only where some peak has one, #503). The recipe is the caller's."""
    it = dict(scans=list(scans), data=np.asarray(data, float), columns=[direction.split()[0] + ' x', 'I', 'dI'],
              label='%s, %s %s' % (label, direction, range_text),
              settings=dict(direction=direction, range=range_text, axes=axes),
              fits=[(label, fits)] if fits is not None else [])
    if fits is not None and distance and any(v is not None for row in distance if row is not None for v in row):
        it['fit_distance'] = {label: distance}
    return it
```

(`np` is imported at module level further down, line 128; these functions run after import, so they may use it.)

- [ ] **Step 6: `GIDResult` and `Experiment.gid` in `lss_core/experiment.py`**

Add a last field to `GIDResult`:

```python
    frame_shape: tuple = None     # (rows, columns) of the frames the map was made from (the recipe's row_max check)
```

Replace `GIDResult.products` with:

```python
    def products(self, axes='Q'):
        """The window's plotted and saved arrays in 'Angles' or 'Q', made once for these axes and kept (#399 part 3:
        a cut, its fit and a rod each made them again, 2 to 4 s a call); made again when the map's arrays, its join
        details or its geometry are other objects than those they were made from. The arrays returned are read-only
        views (copy one to change it); the dict is the caller's own."""
        from . import gid as gidmod
        src = (self.x, self.y, self.data, self.err, self.info, self.alpha, self.wavelength, self.relax)
        kept = self.__dict__.setdefault('_products', {})
        hit = kept.get(axes)
        if hit is None or not all(a is b or (np.isscalar(a) and np.isscalar(b) and a == b)
                                  for a, b in zip(hit[0], src)):
            parts = gidmod.error_parts(((self.info or {}).get('join')), np.shape(self.data))
            made = gidmod.products(self.x, self.y, self.data, self.err, axes, self.alpha, self.wavelength,
                                   self.relax, parts=parts)
            ro = {}
            for k, v in made.items():
                if isinstance(v, np.ndarray):
                    v = v.view()
                    v.flags.writeable = False
                ro[k] = v
            kept[axes] = (src, ro)
            hit = kept[axes]
        return dict(hit[1])
```

In `GIDResult.cut`, replace the two `ini, fin = ...` lines with calls of a local helper, so that a band outside the
map is said and the arithmetic stays the window's:

```python
        def ends(axis, what):
            at_lo, at_hi = np.where(axis >= lo)[0], np.where(axis <= hi)[0]
            if not len(at_lo) or not len(at_hi):
                raise ValueError('the %s band %g:%g is outside the map (%s %.4g to %.4g 1/Å)'
                                 % (what, lo, hi, what, np.nanmin(axis), np.nanmax(axis)))
            return at_lo[0], at_hi[-1]
        if str(direction).split()[-1].upper().startswith('H'):
            ini, fin = ends(y[:, 0], 'Qz')
            ...                                           # the H branch's next two lines, unchanged
        ini, fin = ends(x[0, :], 'Qxy')
        ...                                               # the V branch's next two lines, unchanged
```

and add to its docstring: "Raises ValueError, with a sentence, when the band holds no row (column) of the map."

`Experiment.gid` gets `progress=None` after `per_photon=False`, said in its docstring ("``progress``: an
lss_core.progress.Progress checked before the patch, as each Qz level is mapped, after the join and before
returning; once cancelled the call raises Cancelled (#399 part 3, the page's Stop); without it nothing changes").
In its body:

```python
        if progress is not None:
            progress.check()
        frames, det = self.gid_frames(scans, points, db_pos, bad_pixel_iterations, bad_pixel_factor, errors)
        ...                                               # unchanged down to the patch
        if gp.pinhole:
            tell = None
            if progress is not None:
                def tell(stage, k, n):
                    progress.update(k, n, 'GID map: %s' % ('Qz level %d of %d' % (k + 1, n) if stage == 'level'
                                                           else 'levels joined'))
            patch, levels, level_info, jinfo = gidmod.pinhole_patch(frames, gp, log=log, progress=tell)
            info = dict(levels=level_info, join=jinfo)
        else:
            patch, levels = gidmod.legacy_patch(frames, gp, det, log=log, warn=warnings.append)
        if progress is not None:
            progress.check()
        X, Y, D, E = gidmod.map_arrays(patch)
        res = GIDResult(X, Y, D, E, log, levels, gp, frames[0].true_alpha, frames[0].wavelength, bool(relax), info,
                        frame_shape=tuple(int(n) for n in np.shape(frames[0].data)))
        res.axes = axes                                   # these two lines stay: GIDResult.save reads self.axes
        res.warnings = warnings
        return res
```

The two lines after the construction (`res.axes = axes`, `res.warnings = warnings`) are in the code today
(set after construction); keep them exactly, or `GIDResult.save` raises on the missing `axes`.

- [ ] **Step 7: The window's three methods as delegates**

In `mainwindow.py`, `gidScriptSettings` keeps its docstring and becomes:

```python
        gp=self.gidEffectiveParams()
        return gp,gidmod.script_settings(gp,self.pilShape())
```

`gidScript` keeps its docstring, its background check and its `scans` and `points` loops, then:

```python
        gp=self.gidEffectiveParams()
        more,more_head=[],''
        if bg is not None:
            more+=bg[0]                     # the error model included: σ_B depends on it
            more_head=bg[1]
        elif script_kw(self.errorModel) and not gp.pinhole:
            more.append(script_kw(self.errorModel))
        if self.ui.pilSpecCheckBox.checkState()==0:
            more.append('db_pos=(%r, %r)' % (float(self.xcenter[0]),float(self.ycenter[0])))
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            more.append('bad_pixel_iterations=%d, bad_pixel_factor=%d' % (int(self.ui.pilBPCiteSpinBox.value()),
                                                                         int(self.ui.pilBPCfacSpinBox.value())))
        return gidmod.script(scans,axes,gp,self.pilShape(),relax=bool(getattr(self,'pilGIDRelax',0)),
                             points=points,more=more,more_head=more_head,name=name)
```

In `saveCutsToWorkbook`, replace the block from `gidcut=None` to the end of the `for` loop with:

```python
        gidcut=None
        if curves[0][0]=='GID cut' and self.pilGISAXSshow==0 and self.ui.pilCutDirComboBox.currentIndex() in (0,1):
            try:                    # the GID map's recipe and the cut of it (#145; lss_core.gid.cut_script)
                lo,hi=(float(t) for t in str(self.ui.pilIntRangeLineEdit.text()).split(':'))
                base=self.recipe(lambda name:self.gidScript(name,'Q'))
                if base:
                    gidcut=(base,cuts.DIRECTIONS[self.ui.pilCutDirComboBox.currentIndex()],lo,hi)
                    recipe=gidmod.cut_script(*gidcut)
            except ValueError:
                recipe=''
        if recipe and fits and getattr(self,'cutFitOptionsUsed',None) is not None:   # remade live with its fit (#145)
            recipe=(gidmod.cut_script(*gidcut,fit=self.cutFitOptionsUsed) if gidcut else          # #503
                    'from lss_core.fitcore import peaks\n'+recipe+'\nfits = cut.fit(peaks.%r)' % (self.cutFitOptionsUsed,))
        for k,(label,x,y,sg,scale) in enumerate(curves):
            if label=='GID cut':
                scans=sorted({int(n) for lv in getattr(self,'gidLevels',[]) for n in lv[1]})
                items.append(dict(gidmod.cut_item(scans,direction,settings['range'],np.column_stack([x,y,sg]),
                                                  axes=settings['axes'],fits=fits.get(label),
                                                  distance=dists.get(label),label=label),recipe=recipe))
                continue
            key=keys[k] if k<len(keys) else None
            frames=getattr(self,'selectedPilFramesNums',[]) if key==-1 else ([key] if key is not None else [])
            scans=sorted({int(self.pilScanNum[i]) for i in frames})
            items.append(dict(scans=scans,data=np.column_stack([x,y,sg]),columns=[direction.split()[0]+' x','I','dI'],
                              label='%s, %s %s' % (label,direction,settings['range']),settings=settings,
                              fits=[(label,fits[label])] if label in fits else [],
                              recipe=recipe))
            d=dists.get(label)
            if label in fits and d and any(v is not None for row in d for v in row):
                items[-1]['fit_distance']={label:d}
```

`gidmod` is `lss_core.gid` as the window already imports it (`grep -n "import gid as gidmod" mainwindow.py`).

- [ ] **Step 8: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gid_core_part3.py tests/test_gid_script_window.py tests/test_detector_sizes.py tests/test_gid_background_frame.py tests/test_gui_background_list.py tests/test_gui_gid_cut_distance.py tests/test_gui_peak_fit.py tests/test_live.py tests/test_gui_live.py tests/test_gid_worksheet.py -q -n 4 -p no:cacheprovider`
then the slow ones: `... -m pytest tests/test_gid_script.py tests/test_live_gid_cuts.py tests/test_workbook_gid_fit_distance.py -q -n 4 -p no:cacheprovider -m "slow or not slow"`
Expected: PASS, the goldens unchanged.

- [ ] **Step 9: Trail**

`docs/MANUAL_NOTES.md`, under the GID heading: "`Experiment.gid(..., progress=)` (#399 part 3): a Progress the
call checks before the patch, as each Qz level is mapped, after the join and before returning; the Experiment
layout's GID Stop. `GIDResult.cut` outside the map now says so (ValueError: 'the Qz band lo:hi is outside the map
…'), where it raised IndexError. The GID recipe is written once, `lss_core.gid.script` / `cut_script` /
`cut_item`, for the window and the layout." No output number changes (the goldens prove it): no OUTPUT_DECISIONS row.

- [ ] **Step 10: Commit**

```bash
git add lss_core/gid.py lss_core/experiment.py mainwindow.py tests/test_gid_core_part3.py docs/MANUAL_NOTES.md
git commit -m "GID recipe, cut recipe and cut item moved into lss_core.gid; GIDResult keeps its products (#399 part 3)

MainWindow.gidScriptSettings, gidScript and saveCutsToWorkbook delegate; goldens unchanged. Experiment.gid takes a
Progress (Stop between levels); GIDResult.cut says a band outside the map; GIDResult.frame_shape.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: The burn routing and recipe, Dynamics' items and recipe: `burn.py`, `dynamics.py`, `live.py`

**Files:**
- Modify: `tests/test_gid_script_window.py` (append), `tests/test_gid_core_part3.py` (append), `lss_core/burn.py`
  (after `is_gid`, about line 254), `lss_core/experiment.py` (`Experiment.burn`'s Det_Th lines, about line 1565; a
  new `Experiment.dynamics` after `burn`), `lss_core/dynamics.py` (end of module), `lss_core/live.py` (`METHODS`,
  `KINDS`, `item_for`, the docstring), `mainwindow.py` (`burnShowScan` about line 8037, `saveDynamicsToWorkbook` about
  line 13176), `expgui/window.py` (`session_from_spec`, about line 101), `docs/MANUAL_NOTES.md`
- Create: `tests/reference/gid_script_window/burn_script.json`, `dynamics_items.json` (written once by hand, Step 2)

**Interfaces:**
- Consumes: `trends.MODELS`, `lss_core.errors.script_kw`, `dynamics.run`, `DynamicsResult` (`frames`, `t_gid`,
  `dose_gid`, `tracks`, `rows`, `line_options`, `notes`, `gid_scans`, `spectra`, `t_mca`, `dose_mca`, `line`,
  `line_xeray`, `mca_scans`).
- Produces: `burn.scan_dth_deg(scan, point=0)`, `burn.SCRIPT_DEFAULTS`, `burn.script(scan, kw, every_point=None,
  extra='', choices=None)`, `dynamics.workbook_items(res, shape)`, `dynamics.recipe(scans, fit=None,
  mca_options=None, dose=None)`, `Experiment.dynamics(scans, **kw)`, live method 'dynamics' (kind 'other').

- [ ] **Step 1: Append the window's burn and Dynamics goldens to the before/after test**

Append to `tests/test_gid_script_window.py`:

```python
def _burn_script(window, qapp, spec, tmp_path):
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    window.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return window.burnScript


def test_the_burn_recipe_is_as_before(window, qapp, recorder, tmp_path):
    got = dict(reflectivity=_burn_script(window, qapp, synth.make_burn_dataset(tmp_path / 'ref'), tmp_path),
               gid=_burn_script(window, qapp, synth.make_gid_burn_dataset(tmp_path / 'gid'), tmp_path))
    assert all(s.startswith(('burn = exp.burn(1', 'from lss_core')) for s in got.values())
    _golden('burn_script', got)
    assert recorder.exceptions == []


def test_the_dynamics_items_are_as_before(window, qapp, recorder, tmp_path, monkeypatch):
    import warnings
    spec = synth.make_gid_burn_dataset(tmp_path / 'gid')
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        window.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    assert window.dynamicsResult is not None
    got = []
    monkeypatch.setattr(window, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    window.saveDynamicsToWorkbook()
    assert got and got[0][0] == 'other'
    _golden('dynamics_items', got)
    assert recorder.exceptions == []
```

- [ ] **Step 2: Write these goldens before the move, by hand**

Run, before any code change of this task:
`LSS_UPDATE_GID_GOLDEN=1 QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gid_script_window.py -q -p no:cacheprovider -k "burn_recipe or dynamics_items"`
then the whole file without it (Expected: PASS). Check that the two new JSON files name no path. Commit them with the
test:

```bash
git add tests/test_gid_script_window.py tests/reference/gid_script_window/burn_script.json tests/reference/gid_script_window/dynamics_items.json
git commit -m "Burn recipe and Dynamics items: goldens of the main window before the move (#399 part 3)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 3: Append the failing core tests**

Append to `tests/test_gid_core_part3.py`:

```python
def test_det_th_is_read_as_the_burn_test_reads_it(tmp_path):
    from lss_core import burn
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    exp = Experiment(spec)
    dth = burn.scan_dth_deg(exp.scans[1], 0)
    assert burn.is_gid(dth) and exp.burn(1).kind == 'gid'
    ref = Experiment(synth.make_burn_dataset(tmp_path / 'rb'))
    assert not burn.is_gid(burn.scan_dth_deg(ref.scans[1], 0))


def test_the_synthetic_gid_burn_routes_to_gid_dynamics(tmp_path):
    from expgui.window import session_from_spec
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    assert [k for _l, _s, k in session_from_spec(spec)] == ['burn-gid']        # it routed 'burn-ref' before


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_nx_routes_as_before(tmp_path):
    from expgui.window import session_from_spec
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)
    kinds = {tuple(s): k for _l, s, k in session_from_spec(spec)}
    assert kinds[(11, 12)] == 'gid' and kinds[(14,)] == 'burn-gid' and kinds[(15,)] == 'burn-gid'
    assert kinds[(6, 7, 8, 9)] == 'reflectivity'


def test_the_burn_recipe_leaves_out_the_defaults():
    from lss_core import burn, trends
    kw = dict(estimator='separated', time='clock', threshold=0.05, models=list(trends.MODELS), points=[0, 1, 2],
              slit=(21, 11), bg_offset=0.5, direction='H')
    assert burn.script(1, kw, every_point=[0, 1, 2]) == (
        "burn = exp.burn(1, estimator='separated')\nprint(burn.summary())")
    assert burn.script(2, dict(kw, points=[0, 2], threshold=0.1), every_point=[0, 1, 2], extra="errors='poisson'",
                       choices={'intensity': 'linear'}) == (
        "burn = exp.burn(2, estimator='separated', threshold=0.1, points=[0, 2], choose={'intensity': 'linear'}, "
        "errors='poisson')\nprint(burn.summary())")
    assert burn.script(3, dict(fit=peaks.FitOptions())).startswith('from lss_core.fitcore.peaks import FitOptions\n')


def test_a_run_is_saved_with_a_recipe_live_remakes(tmp_path):
    from lss_core import dynamics
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb')
    exp = Experiment(spec)
    fit = peaks.FitOptions(shape='gaussian')
    run = exp.dynamics([1], fit=fit, dose='photons')
    want = dynamics.run(exp, [1], fit=fit, dose='photons')
    assert len(run.tracks) == len(want.tracks) >= 1
    rec = dynamics.recipe([1], fit=fit, dose='photons')
    assert rec == 'from lss_core.fitcore.peaks import FitOptions\nrun = exp.dynamics([1], fit=%r, dose=%r)' % (
        fit, 'photons')
    call, res, used, _pts = live.remake(rec, [1], Experiment(spec))
    kind, items = live.item_for(call, res, used)
    assert kind == 'other' and call.method == 'dynamics'
    mine = dynamics.workbook_items(want, 'gaussian')
    assert [it['label'] for it in items] == [it['label'] for it in mine]
    for a, b in zip(items, mine):
        assert a['columns'] == b['columns'] and a['settings'] == b['settings']
        assert np.allclose(a['data'], b['data'], rtol=1e-10, equal_nan=True)
    assert dynamics.recipe([1]) == 'run = exp.dynamics([1])'
```

- [ ] **Step 4: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_gid_core_part3.py -q -n 4 -p no:cacheprovider`
Expected: the new tests FAIL (`AttributeError: module 'lss_core.burn' has no attribute 'scan_dth_deg'`, the routing
says 'burn-ref', `Experiment` has no `dynamics`).

- [ ] **Step 5: `lss_core/burn.py`**

After `is_gid`, add:

```python
def scan_dth_deg(scan, point=0):
    """Det_Th (degrees) of ``scan`` (a scan of lss_core.experiment: ``columns``, ``parameters``) at ``point``, as
    Experiment.burn reads it: the Det_Th column, else 2θ from the H and K columns and the wavelength. KeyError where
    neither is there (the window's routing then reads the header's Det_Th)."""
    cols = scan.columns
    if 'Det_Th' in cols:
        return float(cols['Det_Th'][point])
    return float(np.degrees(2.0 * np.arcsin(np.sqrt(cols['H'][point] ** 2 + cols['K'][point] ** 2)
                                            * scan.parameters['Wavelength'] / 4.0 / np.pi)))


# Experiment.burn's defaults a recipe leaves out (the estimator is always written, #143)
SCRIPT_DEFAULTS = (('time', 'clock'), ('threshold', 0.05), ('slit', (21, 11)), ('bg_offset', 0.5), ('direction', 'H'))


def script(scan, kw, every_point=None, extra='', choices=None):
    """A burn test's recipe, the Script pane's and the saved item's (#145; moved from the main window's
    burnShowScan): ``burn = exp.burn(scan, ...)`` with the keywords ``kw`` that are not Experiment.burn's defaults
    (``SCRIPT_DEFAULTS``, every trend model), ``points`` only where they are not ``every_point`` (the scan's frames),
    ``choose`` the user's models (``choices``, #219), then ``extra`` (the error model's keyword,
    lss_core.errors.script_kw), and ``print(burn.summary())``."""
    from . import trends
    args = dict(kw)
    if tuple(args.get('models', ())) == trends.MODELS:
        args.pop('models')
    for k, v in SCRIPT_DEFAULTS:
        if args.get(k) == v:
            args.pop(k)
    if every_point is not None and args.get('points') == list(every_point):
        args.pop('points')
    if choices:
        args['choose'] = choices
    head = 'from lss_core.fitcore.peaks import FitOptions\n' if 'fit' in args else ''
    return head + 'burn = exp.burn(%d%s%s)\nprint(burn.summary())' % (
        scan, ''.join(', %s=%r' % (k, v) for k, v in args.items()), ', ' + extra if extra else '')
```

(`np` is imported in burn.py; check with `grep -n "^import numpy" lss_core/burn.py`.)

In `Experiment.burn`, replace the five lines from `if 'Det_Th' in cols:` to the `else` branch's `dth = ...` with
`dth = burnmod.scan_dth_deg(sc, idx[0])`. After `Experiment.burn`, add:

```python
    def dynamics(self, scans, **kw):
        """A run's GID frames and MCA spectra on one time axis (lss_core.dynamics.run on this file, F115), so that a
        saved run has a recipe lss_core.live remakes (``run = exp.dynamics([...], fit=FitOptions(...), dose=...)``;
        lss_core.dynamics.recipe writes it). Keywords as dynamics.run's."""
        from . import dynamics as dynmod
        return dynmod.run(self, scans, **kw)
```

- [ ] **Step 6: `lss_core/dynamics.py`**

At the end of the module, add `workbook_items` (the body of the main window's `saveDynamicsToWorkbook` from
`nan=np.nan` to the line item, moved, with `self.dynamicsTab.shape()` as the argument `shape`) and `recipe`:

```python
def workbook_items(res, shape):
    """The workbook items of a run ``res`` (F115), as the main window's Save of Dynamics writes them (the workbook
    keeps at most 8 columns a result): per peak, its area and height, and its centre and FWHM (d and the coherence
    length follow from them, lss_core.gidpeaks); and the line's areas; each with the time, the dose, the scan and the
    point. ``shape``: the peak shape fitted, kept in the settings."""
    nan = np.nan
    dg = res.dose_gid if res.dose_gid is not None else np.full(len(res.frames), nan)
    dm = res.dose_mca if res.dose_mca is not None else np.full(len(res.spectra), nan)
    head = ['t_min', 'dose', 'scan', 'point']
    settings = dict(shape=shape, rows=list(res.rows) if res.rows else [],
                    line=(list(res.line_options.centres) if res.line_options is not None and res.line_options.centres
                          else []), notes='; '.join(res.notes)[:900])
    items = []
    sc = np.array([f[0] for f in res.frames], float)
    pt = np.array([f[1] for f in res.frames], float)
    gscans = sorted(res.gid_scans)
    for k, tr in enumerate(res.tracks):
        for a, b in (('area', 'height'), ('centre', 'fwhm')):
            va, ea = tr.value(a)
            vb, eb = tr.value(b)
            items.append(dict(scans=gscans, data=np.column_stack([res.t_gid, dg, sc, pt, va, ea, vb, eb]),
                              columns=head + [a, a + '_err', b, b + '_err'], settings=settings,
                              label='Dynamics (F115), peak %d at %.4g 1/A: %s and %s over time'
                                    % (k + 1, tr.ref, a, b)))
    if res.line is not None and len(res.spectra):
        ms = np.array([s_[0] for s_ in res.spectra], float)
        mp = np.array([s_[1] for s_ in res.spectra], float)
        items.append(dict(scans=sorted(res.mca_scans),
                          data=np.column_stack([res.t_mca, dm, ms, mp, res.line[0], res.line[1], res.line_xeray[0],
                                                res.line_xeray[1]]),
                          columns=head + ['line', 'line_err', 'line_xeray', 'line_xeray_err'], settings=settings,
                          label='Dynamics (F115): the fluorescence line over time'))
    return items


def recipe(scans, fit=None, mca_options=None, dose=None):
    """A run's recipe, ``run = exp.dynamics(scans, ...)`` (Experiment.dynamics, which lss_core.live remakes), with the
    keywords given. The main window's Script pane keeps its own ``dynamics.run(exp, ...)`` line."""
    kw = [(k, v) for k, v in (('fit', fit), ('mca_options', mca_options), ('dose', dose)) if v is not None]
    head = 'from lss_core.fitcore.peaks import FitOptions\n' if fit is not None or mca_options is not None else ''
    return head + 'run = exp.dynamics(%r%s)' % (sorted(int(s) for s in scans), ''.join(', %s=%r' % kv for kv in kw))
```

- [ ] **Step 7: `lss_core/live.py`**

Add `'dynamics'` to the end of `METHODS` and `'dynamics': 'other'` to `KINDS`; in the docstring's list of accepted
forms nothing changes (it is an ``exp.<method>(...)``), but add after the list: "A run of Dynamics (#399 part 3) is
``run = exp.dynamics([...], fit=FitOptions(...), dose=...)``, saved as kind 'other', one item per peak quantity
pair (lss_core.dynamics.workbook_items)." In `item_for`, after the `burn_fluorescence` branch, add:

```python
    if call.method == 'dynamics':                          # a run (F115): the window's items, one per peak pair
        from . import dynamics as dynmod
        fit = call.kwargs.get('fit')
        return kind, dynmod.workbook_items(res, getattr(fit, 'shape', 'gaussian'))
```

- [ ] **Step 8: The window as delegates; the routing**

In `mainwindow.py` `burnShowScan`, replace the lines from `args=dict(kw)` to the end of the `self.burnScript=...`
statement with:

```python
        self.burnScript=burnmod.script(scan,kw,[f.index for f in self.burnExperiment().frames([scan])],
                                       script_kw(self.errorModel),res.choices())
```

`saveDynamicsToWorkbook` keeps its docstring and its `res is None` notice, then:

```python
        from lss_core import dynamics as dynmod
        self.saveToWorkbook('other',dynmod.workbook_items(res,self.dynamicsTab.shape()),auto=False)
```

In `expgui/window.py` `session_from_spec`, replace the burn branch with:

```python
        if kind == 'burn':
            from lss_core import burn as burnmod
            sc = exp.scans[scans[0]]
            try:                       # as Experiment.burn reads it (#399 part 3); else the header's
                dth = burnmod.scan_dth_deg(sc, 0)
            except (KeyError, TypeError, ValueError, IndexError):
                try:
                    dth = float(sc.parameters.get('Det_Th'))
                except (KeyError, TypeError, ValueError, IndexError):
                    dth = None
            kind = sermod.burn_kind(sc.detectors, dth)
```

and in its docstring say "detector angle (Det_Th as Experiment.burn reads it, lss_core.burn.scan_dth_deg)".

- [ ] **Step 9: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_gid_core_part3.py tests/test_gid_script_window.py tests/test_gui_burn_trends.py tests/test_gui_burn_dose.py tests/test_burn_compare.py tests/test_burn.py tests/test_gui_dynamics.py tests/test_dynamics.py tests/test_dynamics_interleaved.py tests/test_gui_gid_burn_tabs.py tests/test_live.py tests/test_gui_live.py tests/test_expgui_window.py tests/test_expgui_fluo.py tests/test_ngui_experiments.py -q -n 4 -p no:cacheprovider`
Expected: PASS, the goldens unchanged.

- [ ] **Step 10: Trail**

`docs/MANUAL_NOTES.md`: "Experiment layout routing (#399 part 3): a burn's detector angle is read as the burn test
reads it (the Det_Th column at the first point, else 2θ from H and K; lss_core.burn.scan_dth_deg), the header's
Det_Th only where the columns have neither; a burn whose Det_Th is a column only now goes to GID › Dynamics." and
"`Experiment.dynamics(scans, ...)`: lss_core.dynamics.run on the file, so a run saved from the layout has a recipe
(`run = exp.dynamics(...)`, kind 'other'); the window's Save of Dynamics writes the same items as before
(lss_core.dynamics.workbook_items)." No output number changes: no OUTPUT_DECISIONS row.

- [ ] **Step 11: Commit**

```bash
git add lss_core/burn.py lss_core/experiment.py lss_core/dynamics.py lss_core/live.py mainwindow.py expgui/window.py tests/test_gid_core_part3.py docs/MANUAL_NOTES.md
git commit -m "Burn recipe, Det_Th reading and Dynamics items moved into lss_core; Experiment.dynamics (#399 part 3)

MainWindow.burnShowScan and saveDynamicsToWorkbook delegate (goldens unchanged); a burn is routed by Det_Th as
Experiment.burn reads it; live remakes a run (method 'dynamics', kind 'other').

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 4: The frames as Raw data draws them, and the peak positions of saved cuts

**Files:**
- Modify: `lss_core/gid.py` (a `FrameView` dataclass after `GIDFrame`, about line 225), `lss_core/experiment.py`
  (`Experiment.gid_views`, `Experiment.gid_view_image` after `gid_frames`, about line 1405), `lss_core/compare.py`
  (`peak_positions` after `linear_ratio`), `tests/test_gid_core_part3.py` (append), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: `Experiment.gid_frames`, `Experiment.frames` (same order: `gid_frames` lists `self.frames(sorted(scans))`),
  `gid.pinhole_frames([frame], gp)[0][0]` (one PinholeFrame with `geom`), `pinhole.frame_columns(pf, ncols)`,
  `pinhole.frame_range(pf, ncols)` (degrees), `pinhole.pixel_angles(g, rows, cols)` (radians, len(rows) ×
  len(cols), fractional rows and columns allowed), `TwoDDetector`; the workbook's Fits sheet (`wb.fits()`: id, kind,
  scans, curve, peak, centre, centre_err, fwhm, centre_err_total).
- Produces: `gid.FrameView` (scan, point, path, dth_deg, qz, monitor, absorber, shape, geom, distance_mm, columns,
  usable_two_theta, two_theta, beta), `Experiment.gid_views(scans, params=None)`, `Experiment.gid_view_image(view)`
  → (counts per monitor count, 2θ corner edges, β corner edges, degrees), `compare.peak_positions(wb, rids=None,
  positions=None, kind='gid cut')`.

- [ ] **Step 1: Append the failing tests**

Append to `tests/test_gid_core_part3.py`:

```python
def test_the_frames_as_raw_data_shows_them(gidmap):
    from lss_core import pinhole
    spec, scans, _res = gidmap
    exp = Experiment(spec)
    views = exp.gid_views(scans)
    frames, _det = exp.gid_frames(scans)
    assert len(views) == len(frames) == 22
    assert [(v.scan, v.point) for v in views] == [(f.scan, f.index) for f in exp.frames(sorted(scans))]
    for v, f in zip(views, frames):
        assert v.shape == SHAPE and v.monitor == f.monitor and v.dth_deg == float(np.degrees(f.dth))
        assert v.distance_mm == float(f.pdist)                         # the header's S4-detector distance
        lo, hi = v.columns
        assert 0 <= lo <= hi < SHAPE[1]
        assert v.two_theta[0] <= v.usable_two_theta[0] <= v.usable_two_theta[1] <= v.two_theta[1]
        assert v.beta[0] < v.beta[1]
    img, tth, beta = exp.gid_view_image(views[3])
    assert img.shape == SHAPE and tth.shape == beta.shape == (SHAPE[0] + 1, SHAPE[1] + 1)
    assert np.array_equal(img, np.asarray(frames[3].data, float) / frames[3].monitor)
    assert np.nanmin(tth) == pytest.approx(views[3].two_theta[0]) and np.nanmax(beta) == pytest.approx(views[3].beta[1])
    g = views[3].geom
    t, b = pinhole.pixel_angles(g, np.array([10.0]), np.array([20.0]))
    assert tth[10, 20] < np.degrees(t[0, 0]) < tth[11, 21]             # a pixel's centre inside its corners


def _nx_copy(tmp_path, scans):
    """NX school's SPEC file and the Pilatus frames of ``scans`` copied into tmp_path: Experiment.gid_frames reads
    the frames from the pilatus folder beside the SPEC file, and a test never writes beside sample_data (rule 7)."""
    name = os.path.basename(NX)
    keep = tuple('%s_SCAN-%d_' % (name, n) for n in scans)
    shutil.copytree(os.path.join(os.path.dirname(NX), 'pilatus'), str(tmp_path / 'nx' / 'pilatus'),
                    ignore=lambda _d, names: [n for n in names if not n.startswith(keep)])
    spec = str(tmp_path / 'nx' / name)
    shutil.copy(NX, spec)
    return spec


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_nx_frames_cover_what_the_pinhole_sees(tmp_path):
    views = Experiment(_nx_copy(tmp_path, (11, 12))).gid_views([11, 12])
    assert len(views) == 45
    cols = [v.columns for v in views if v.columns is not None]
    assert cols and min(c[0] for c in cols) >= 0 and max(c[1] for c in cols) < 195
    # probed on NX by the pre-flight scan (2026-12-12): the frames' corners and the usable columns' 2θ
    assert min(v.two_theta[0] for v in views) == pytest.approx(12.238, abs=0.05)
    assert max(v.two_theta[1] for v in views) == pytest.approx(23.35, abs=0.05)
    usable = [v.usable_two_theta for v in views if v.usable_two_theta is not None]
    assert min(u[0] for u in usable) == pytest.approx(13.294, abs=0.05)
    assert max(u[1] for u in usable) == pytest.approx(20.181, abs=0.05)


def test_peak_positions_read_the_fits_sheet(gidmap, tmp_path):
    from lss_core import compare, workbook
    spec, scans, res = gidmap
    fits = res.fit_cut('Q H', (0.0, 0.5))
    assert sum(len(g.peaks) for g in fits) >= 1
    dist = [[2e-4 for _p in g.peaks] for g in fits]
    path = str(tmp_path / 'wb.xlsx')
    wb = workbook.Workbook(path)
    a = wb.add_result(**gidmod.cut_item([1], 'Q H', '0.0000:0.5000', res.cut('Q H', (0.0, 0.5)), fits=fits,
                                        distance=dist), kind='gid cut')
    b = wb.add_result(**gidmod.cut_item([2], 'Q H', '0.0000:0.5000', res.cut('Q H', (0.0, 0.5)), fits=fits),
                      kind='gid cut')
    wb.add_result('scan', [3], data=np.ones((3, 3)), columns=['x', 'y', 'dy'], label='other')
    wb.save()
    wb = workbook.Workbook(path)
    got = compare.peak_positions(wb, positions={1: 14.0, 2: 15.5})
    flat = [p for g in fits for p in g.peaks]
    assert [g['rid'] for g in got] == [str(a)] * len(flat) + [str(b)] * len(flat)
    for g, p in zip(got, flat + flat):
        assert g['centre'] == pytest.approx(p.centre, rel=1e-9)
    for g, p in zip(got[:len(flat)], flat):
        assert g['sigma'] == pytest.approx(np.hypot(p.centre_err, 2e-4), rel=1e-6) and g['sx'] == 14.0
    for g, p in zip(got[len(flat):], flat):
        assert g['sigma'] == pytest.approx(p.centre_err, rel=1e-6) and g['sx'] == 15.5
    assert [g['rid'] for g in compare.peak_positions(wb, rids=[b])] == [str(b)] * len(flat)
    assert all(g['sx'] is None for g in compare.peak_positions(wb))
```

- [ ] **Step 2: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_gid_core_part3.py -q -n 4 -p no:cacheprovider`
Expected: the three new tests FAIL (`AttributeError: 'Experiment' object has no attribute 'gid_views'`,
`module 'lss_core.compare' has no attribute 'peak_positions'`).

- [ ] **Step 3: `gid.FrameView`**

In `lss_core/gid.py`, after `GIDFrame`:

```python
@dataclass
class FrameView:
    """One GID frame as the experiment layout's Raw data shows it (Experiment.gid_views, #399 part 3): where it is
    (``scan``, ``point``, ``path``), its Det_Th (degrees), Qz, monitor and absorber, ``shape`` (rows, columns), its
    pinhole geometry (``geom``, lss_core.pinhole.FrameGeometry) at ``distance_mm`` (the header's S4–detector distance
    unless the settings give one), its usable columns ``columns`` (lowest, highest; None: none) and their 2θ range
    ``usable_two_theta`` (degrees), and the 2θ and β (degrees) the whole frame covers, at its pixels' corners."""
    scan: int
    point: int
    path: str
    dth_deg: float
    qz: float
    monitor: float
    absorber: float
    shape: tuple
    geom: object
    distance_mm: float
    columns: tuple
    usable_two_theta: tuple
    two_theta: tuple
    beta: tuple
```

- [ ] **Step 4: `Experiment.gid_views` and `gid_view_image`**

After `Experiment.gid_frames`:

```python
    def gid_views(self, scans, params=None):
        """The frames of ``scans`` as the experiment layout's Raw data shows them (lss_core.gid.FrameView, in the
        window's list order): each frame's place, Det_Th, Qz, monitor and absorber, its pinhole geometry (``params``:
        GIDParams or a dict of settings, as Experiment.gid; by default the header's S4–detector distance), its usable
        columns (lss_core.pinhole.frame_columns) and their 2θ range (pinhole.frame_range), and the 2θ and β the frame
        covers (pinhole.pixel_angles, exact, at the pixels' corners). It reads every frame's image (gid_frames does:
        the geometry needs each frame's header and image), so a page calls it in a worker (expgui.gid.views_job),
        never in the GUI thread; no image is kept (gid_view_image reads one again)."""
        from . import gid as gidmod
        from . import pinhole
        frames, _det = self.gid_frames(scans)
        listed = list(self.frames(sorted(scans)))
        if params is None or isinstance(params, dict):
            gp = gidmod.GIDParams.for_detector(np.shape(frames[0].data), **(params or {}))
        else:
            gp = params
        out = []
        for lf, f in zip(listed, frames):
            pf = gidmod.pinhole_frames([f], gp)[0][0]
            nrows, ncols = np.shape(f.data)
            cols = np.asarray(pinhole.frame_columns(pf, ncols))
            tth, beta = pinhole.pixel_angles(pf.geom, np.arange(-0.5, nrows), np.arange(-0.5, ncols))
            usable = pinhole.frame_range(pf, ncols) if len(cols) else None
            out.append(gidmod.FrameView(
                int(f.scan), int(lf.index), lf.path, float(np.degrees(f.dth)), float(f.qz), float(f.monitor),
                float(f.absorber), (int(nrows), int(ncols)), pf.geom, float(pf.geom.d_pinhole),
                (int(cols.min()), int(cols.max())) if len(cols) else None,
                (float(usable[0]), float(usable[1])) if usable is not None else None,
                (float(np.degrees(np.nanmin(tth))), float(np.degrees(np.nanmax(tth)))),
                (float(np.degrees(np.nanmin(beta))), float(np.degrees(np.nanmax(beta))))))
        return out

    def gid_view_image(self, view):
        """(counts per monitor count, 2θ edges, β edges) of the frame ``view`` (gid_views): its Pilatus image as
        TwoDDetector reads it, divided by the frame's monitor, and the 2θ and β (degrees) of its pixels' corners
        ((rows + 1) × (columns + 1), lss_core.pinhole.pixel_angles, exact), for a map fixed in 2θ."""
        from TwoDDetector import TwoDDetector
        from . import pinhole
        det = TwoDDetector('Pilatus')
        det.openFile(view.path)
        img = np.array(det.imageData, float)
        with np.errstate(all='ignore'):
            img = img / view.monitor
        nrows, ncols = img.shape
        tth, beta = pinhole.pixel_angles(view.geom, np.arange(-0.5, nrows), np.arange(-0.5, ncols))
        return img, np.degrees(tth), np.degrees(beta)
```

(`Frame.index` is the point and `Frame.path` its image, as `gid_frames` reads them; check with
`grep -n "class Frame" -A 12 lss_core/experiment.py`.)

- [ ] **Step 5: `compare.peak_positions`**

In `lss_core/compare.py`, after `linear_ratio`:

```python
def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


def peak_positions(wb, rids=None, positions=None, kind='gid cut'):
    """Every fitted peak of the saved items of ``kind`` in workbook ``wb`` (``rids``: of those ids only), from its
    Fits sheet, in the order saved: dicts with ``rid``, ``scans``, ``curve`` (the fitted curve's label), ``peak``
    (from 1, within its fit), ``centre``, ``sigma`` (``centre_err_total`` where written, the fit's and the
    S4–detector distance's σ in quadrature, #503; else ``centre_err``), ``fwhm`` and ``sx`` (``positions`` {scan:
    position} of the item's first scan, else None). A failed fit's row (peak 0, no centre, workbook._add_fit) is no
    peak and is left out."""
    want = None if rids is None else {str(r) for r in rids}
    out = []
    for r in wb.fits():
        rid = str(r['id'])
        if r.get('kind') != kind or (want is not None and rid not in want):
            continue
        try:
            if int(r.get('peak') or 0) < 1:
                continue
        except (TypeError, ValueError):
            continue
        scans = [int(s) for s in str(r.get('scans') or '').split(',') if s.strip()]
        sigma = r.get('centre_err_total')
        if sigma is None or sigma == '':
            sigma = r.get('centre_err')
        sx = None
        if positions and scans:
            v = positions.get(scans[0])
            sx = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        out.append(dict(rid=rid, scans=scans, curve=str(r.get('curve') or ''), peak=int(r.get('peak') or 0),
                        centre=_float(r.get('centre')), sigma=_float(sigma), fwhm=_float(r.get('fwhm')), sx=sx))
    return out
```

- [ ] **Step 6: Run the tests**

Run: `"$(git config lss.python)" -m pytest tests/test_gid_core_part3.py tests/test_compare.py -q -n 4 -p no:cacheprovider`
(`tests/test_compare.py` if it exists: `ls tests/test_compare*.py`.)
Expected: PASS.

- [ ] **Step 7: Trail and commit**

`docs/MANUAL_NOTES.md`: "`Experiment.gid_views(scans)` and `gid_view_image(view)` (#399 part 3): each GID frame's
Det_Th, Qz, Monc, absorber, usable pinhole columns and the 2θ and β it covers (the header's S4–detector distance),
and its image per Monc on 2θ/β corner edges, for the Experiment layout's GID › Raw data. `compare.peak_positions`:
the fitted peaks of saved GID cuts with the sample position of each item's first scan." No OUTPUT_DECISIONS row (no
saved or exported number).

```bash
git add lss_core/gid.py lss_core/experiment.py lss_core/compare.py tests/test_gid_core_part3.py docs/MANUAL_NOTES.md
git commit -m "Experiment.gid_views / gid_view_image and compare.peak_positions for the GID pages (#399 part 3)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: The GID model and its Raw data page; the registry

**Files:**
- Create: `expgui/gid.py`, `tests/test_expgui_gid.py`
- Modify: `expgui/window.py` (`EXPERIMENT_MODULES`, about line 50), `expgui/layout.py` (the GID cells' "where it
  lives today" texts of Raw data, about line 140: add "Experiment layout, GID › Raw data"), `tests/test_expgui_align.py`
  (line 376 only), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: `base.ExperimentModel` (with `PROGRESS`), `base.SeriesBox`, `base.Worker`, `base.figure_card`,
  `base.left_column`, `base.message_on`; `Experiment.gid(..., progress=)`, `GIDResult.products`, `cut`, `fit_cut`,
  `cut_distance_errors`, `params`, `frame_shape`, `warnings`, `info`; `gidpeaks`; `gid.script`, `gid.cut_script`,
  `gid.cut_item`, `gid.DISTANCES`; `Experiment.gid_views`, `gid_view_image`; `peaks.options_from_dict`,
  `preferences.load`.
- Produces: `expgui.gid` with `KINDS`, `BURN`, `DEFAULTS`, `DISPLAY_ONLY`, `RESPONSES`, `GIDOut`, `gid_job`,
  `GIDModel` (`burns`, `stop_clicked`, `stopping`, `change`, `items`, `save`, `export`), `status_text`,
  `provenance`, `SeriesBox`, `views_job`, `image_job`, `RawPage`, `PAGES`, `Model`. Tasks 6 to 8 add the other
  pages to `PAGES`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_expgui_gid.py`:

```python
"""The experiment layout's GID experiment, functional (#399, part 3). Its pages (expgui/gid.py) share one model whose
every number is an lss_core call: what a page shows must be what a script gets (Experiment.gid and the GIDResult's
cut, fit_cut and cut_distance_errors, lss_core.gidpeaks, Experiment.gid_views, Experiment.dynamics and
Experiment.burn), saved once into the workbook in the output folder (never beside the data) and compared from it.
Data: the synthetic pinhole sets (tests/synthetic/gid_pinhole.py), the synthetic GID burn (tests/synth.py) and NX
school (public), copied into tmp_path before a window opens it. The patch is made once per process where a test
looks at the pages and not the patch (tests/gidkeep.py)."""
import math
import os
import shutil
import threading
import time

import numpy as np
import pytest

import gidkeep
import synth
from expgui import base
from expgui import gid as G
from lss_core import gidpeaks, live, workbook
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.fixture(autouse=True)
def _kept_patch(monkeypatch):
    gidkeep.keep(monkeypatch)


def _settle(qapp, busy=None, t=180):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (busy is None or not busy.running) and not base._LIVE:
            break
    qapp.processEvents()


def _set(tmp_path, name='set'):
    spec, truth = gp.make_set(str(tmp_path / name), levels=2, points=11)
    return spec, truth.scan_numbers()


def _nx_copy(tmp_path, scans):
    """NX school's SPEC file and the Pilatus frames of ``scans`` copied into tmp_path: Experiment.gid_frames reads
    the frames from the pilatus folder beside the SPEC file, and a test never writes beside sample_data (rule 7)."""
    name = os.path.basename(NX)
    keep = tuple('%s_SCAN-%d_' % (name, n) for n in scans)
    shutil.copytree(os.path.join(os.path.dirname(NX), 'pilatus'), str(tmp_path / 'nx' / 'pilatus'),
                    ignore=lambda _d, names: [n for n in names if not n.startswith(keep)])
    spec = str(tmp_path / 'nx' / name)
    shutil.copy(NX, spec)
    return spec


def _model(qapp, spec, out, scans, **settings):
    m = G.GIDModel()
    m.open(spec, out, [(base.series_label(scans), scans, 'gid')])
    m.select(scans)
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


def test_maps_are_series_and_burns_are_kept_apart(qapp, recorder, tmp_path):
    m = G.GIDModel()
    routed = [('S# 1–2', [1, 2], 'gid'), ('S# 4', [4], 'burn-gid'), ('S# 6–9', [6, 7, 8, 9], 'reflectivity')]
    spec, _scans = _set(tmp_path)
    m.open(spec, str(tmp_path / 'out'), routed)
    assert [s['scans'] for s in m.series] == [[1, 2]] and [s['scans'] for s in m.burns] == [[4]]
    assert m.settings['fit_options'] is not None and m.settings['qz_range'] == '' and m.settings['qxy_range'] == ''
    assert recorder.exceptions == []


def test_the_map_cut_fits_and_rod_equal_the_core(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    r = m.result
    res = Experiment(spec).gid(scans, params=dict(response='beam', distance='calibrate'), axes='Q')
    for k in ('x', 'y', 'data', 'err'):
        assert np.array_equal(getattr(r.gid, k), getattr(res, k), equal_nan=True)
    band = gidpeaks.band_of(np.asarray(res.products('Q')['y'], float)[:, 0])
    assert r.band == band and r.band_default
    assert np.array_equal(r.cut, res.cut('Q H', band), equal_nan=True)
    fits = res.fit_cut('Q H', band, r.fit_options)
    want = gidpeaks.peak_rows(fits, res.cut_distance_errors('Q H', band, fits))
    assert len(r.peaks) == len(want) >= 1 and r.peaks == want
    rb = gidpeaks.rod_band(fits)
    assert r.rod_band == rb and r.rod_default == 'peak'
    assert np.array_equal(r.rod, res.cut('Q V', rb), equal_nan=True)
    _call, again, _used, _pts = live.remake(r.cut_recipe, scans, Experiment(spec))
    assert np.allclose(again.cut_data, r.cut, rtol=1e-10, equal_nan=True)
    assert [len(g.peaks) for g in again.cut_fits] == [len(g.peaks) for g in fits]
    _call, rod, _used, _pts = live.remake(r.rod_recipe, scans, Experiment(spec))
    assert np.allclose(rod.cut_data, r.rod, rtol=1e-10, equal_nan=True)
    assert recorder.exceptions == []


def test_typed_bands_are_used_and_written_back(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans, qz_range='0:0.3', qxy_range='1.3:1.4')
    r = m.result
    assert r.band == (0.0, 0.3) and not r.band_default and r.rod_band == (1.3, 1.4) and r.rod_default == ''
    assert "gid.cut('Q H', (0.0, 0.3))" in r.cut_recipe and "gid.cut('Q V', (1.3, 1.4))" in r.rod_recipe
    m.change(qz_range='5:6')                                   # outside the map: said, not raised
    _settle(qapp, m)
    assert isinstance(m.error, ValueError) and 'outside the map' in str(m.error)
    assert 'outside the map' in G.status_text(m)
    m.change(qz_range='abc')
    _settle(qapp, m)
    assert isinstance(m.error, ValueError) and 'lo:hi' in G.status_text(m)
    assert recorder.exceptions == []


def test_a_band_between_two_rows_says_so_and_saves_no_zeros(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    y = np.asarray(m.result.products['y'], float)[:, 0]
    k = len(y) // 2
    a, b = sorted((float(y[k]), float(y[k + 1])))
    step = (b - a) / 3
    m.change(qz_range='%r:%r' % (a + step, a + 2 * step))     # inside the map, between two rows
    _settle(qapp, m)
    r = m.result
    assert m.error is None and r.cut_rows == 0 and r.fits == [] and r.peaks == [] and r.rod_rows > 0
    assert any(gidpeaks.EMPTY_BAND in n for n in r.notes)
    assert [kind for kind, _it in m.items()] == ['gid map', 'gid cut']            # the map and the rod, no zeros
    assert 'Q V' in m.items()[1][1]['label']
    assert recorder.exceptions == []


def test_saved_once_per_settings_and_exported(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    out = str(tmp_path / 'out')
    m = _model(qapp, spec, out, scans)
    wb = workbook.Workbook(m.workbook_path())
    maps, cuts_ = wb.results('gid map'), wb.results('gid cut')
    assert len(maps) == 1 and len(cuts_) == 2
    assert {c['label'] for c in cuts_} == {'GID cut, Q H %s' % gidpeaks.band_text(m.result.band),
                                           'GID cut, Q V %s' % gidpeaks.band_text(m.result.rod_band)}
    assert all('cut = gid.cut(' in c['recipe'] for c in cuts_) and 'gid = exp.gid(' in maps[0]['recipe']
    assert len([f for f in wb.fits() if int(f.get('peak') or 0) >= 1]) == len(m.result.peaks)     # failed: peak 0
    m.change(log=False)                                        # display only: neither reduced nor saved again
    _settle(qapp, m)
    m.reduce()
    _settle(qapp, m)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('gid map')) == 1 and len(wb.results('gid cut')) == 2
    stem = str(tmp_path / 'exp' / 'gid')
    os.makedirs(os.path.dirname(stem))
    paths = m.export(stem)
    names = {os.path.basename(p) for p in paths}
    assert {'gid_qxy_cut.txt', 'gid_qz_cut.txt', 'gid_peaks.txt'} <= names and len(names) >= 6
    rows = open(stem + '_peaks.txt').read().splitlines()
    assert rows[0] == gidpeaks.HEADER and len(rows) == 1 + len(m.result.peaks)
    assert np.allclose(np.loadtxt(stem + '_qxy_cut.txt'), m.result.cut, rtol=1e-3, equal_nan=True)
    assert recorder.exceptions == []


def test_stop_ends_the_map_and_saves_nothing(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(scans)
    assert m.reduce() and m.running
    assert m.stop_clicked() and m.stopping()
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and m.result is None
    assert G.status_text(m) == G.STOPPED
    assert not os.path.exists(m.workbook_path())
    assert recorder.exceptions == []


def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gid']
    m.select(scans)
    assert m.reduce() and m.running
    p = m.job_progress
    w.close()
    assert p is not None and p.cancelled                       # closing stopped the run
    sip.delete(w)
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    path = workbook.path_for(spec, str(tmp_path / 'out'))
    assert not os.path.exists(path) or not workbook.Workbook(path).results('gid map')


def test_a_file_without_scans_opens_every_gid_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line (f2eac559)
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['gid']
        assert m.exp is not None and m.series == [] and m.burns == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in G.PAGES:
            w.goto('gid', st)
            qapp.processEvents()
            assert w.pages[('gid', st)].isVisible()
        assert G.status_text(m).startswith('Choose scans')
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec, _scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_every_gid_page_in_both_hierarchies(qapp, recorder, tmp_path, hierarchy):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gid'] == 'expgui.gid'
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'), hierarchy)
    try:
        assert 'GID' in W.functional_names(w.modules)
        m = w.models['gid']
        assert isinstance(m, G.GIDModel)
        for st, cls in G.PAGES.items():
            page = w.pages[('gid', st)]
            assert isinstance(page, cls) and page.objectName() == 'gid%sPage' % st.capitalize()
            w.goto('gid', st)                                  # every page drawn (PAGES grows with Tasks 6 to 8)
            qapp.processEvents()
            assert page.isVisible()
        m.select(scans)
        w.goto('gid', 'raw')
        raw = w.pages[('gid', 'raw')]
        _settle(qapp, m)
        _settle(qapp, raw)
        assert raw.views is not None and len(raw.views) == 22 and raw.image is not None
        assert raw.slider.maximum() == 21 and raw.image[0] == 0
        raw.slider.setValue(5)
        _settle(qapp, raw)
        assert raw.image[0] == 5
        assert 'S4–detector' in raw.geometry.text() and 'header' in raw.geometry.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_raw_page_follows_the_series(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.views_job

    def held(exp, scans):
        if len(scans) == 2:
            gate.wait(30)
        return real(exp, scans)
    monkeypatch.setattr(G, 'views_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.RawPage(m)
    page.show()
    m.select(scans)                                            # both scans: held
    qapp.processEvents()
    assert page.running
    m.select(scans[:1])                                        # another series meanwhile: read once the first lands
    gate.set()
    _settle(qapp, page)
    assert page.views is not None and {v.scan for v in page.views} == {scans[0]}
    page.close()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -n 4 -p no:cacheprovider`
Expected: FAIL, `ModuleNotFoundError: No module named 'expgui.gid'`.

- [ ] **Step 3: Write `expgui/gid.py`: the module, the job, the model**

```python
"""The experiment layout's GID experiment, functional (#399, part 3; the owner, 2026-12-10: every experiment of the
layout functional, GID third). Four pages share one model (``GIDModel``) whose every number is an lss_core call made
in a worker thread (expgui/base.py's Worker):

- Raw data: the frames of the series on show fixed in 2θ and β (Experiment.gid_views and gid_view_image, the
  header's S4–detector distance), the usable pinhole columns (lss_core.pinhole.frame_columns), Monc and absorber;
- Reduce & fit: Experiment.gid's map in Qxy × Qz, the Qxy cut over a Qz band with its peak fits
  (GIDResult.fit_cut and cut_distance_errors), the Qz rod at the strongest peak, each peak's d-spacing and coherence
  length (lss_core.gidpeaks), Save and Export;
- Dynamics: a GID burn's peaks against time (Experiment.dynamics, drawn by the main window's DynamicsTab) and the
  burn test's verdict (Experiment.burn with its defaults);
- Compare: the workbook's saved GID cuts overlaid with a linear ratio, and each fitted peak's position against the
  sample position.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import dataclasses
import glob
import os

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

KINDS = ('gid',)                  # the series a map is made of (ruling 9: burns apart)
BURN = 'burn-gid'                 # the routed GID burns, Dynamics' list (GIDModel.burns)
DEFAULTS = dict(response='beam', distance='calibrate', relax=False, qz_range='', qxy_range='', fit_options=None,
                log=True)
DISPLAY_ONLY = ('log',)
RESPONSES = ('beam', 'fit', 'physical', 'physical+fit', 'none')     # GIDParams.response's choices
STOPPED = 'Stopped: the map and plots are as they were'
STOPPING = 'Stopping…'
PLAY_MS = 250                     # Raw data's movie: one frame per PLAY_MS


@dataclasses.dataclass
class GIDOut:
    """What the job made for the series on show; every array an lss_core result, kept for the pages to draw."""
    scans: list
    gid: object                   # lss_core.experiment.GIDResult
    products: dict                # GIDResult.products('Q'): x (Qxy), y (Qz), data, err meshes
    band: tuple                   # the Qxy cut's Qz band
    band_default: bool            # the band is the default (the whole map), not typed
    cut: np.ndarray               # (N, 3): Qxy, I, dI
    fit_options: object           # the FitOptions the cut was fitted with
    fits: list                    # FitResult per group of peaks
    distance: object              # GIDResult.cut_distance_errors (None: not known)
    peaks: list                   # gidpeaks.PeakRow per peak
    rod_band: tuple               # the rod's Qxy band
    rod_default: str              # '' typed, 'peak' at the strongest peak, 'map' the whole map (no peak fitted)
    rod: np.ndarray               # (N, 3): Qz, I, dI
    map_recipe: str
    cut_recipe: str
    rod_recipe: str
    notes: list                   # the map's warnings and how the bands were chosen
    cut_rows: int = 1             # the Qz rows the cut sums (gidpeaks.rows_summed); 0: EMPTY_BAND, nothing fitted
    rod_rows: int = 1             # the Qxy columns the rod sums; 0: EMPTY_BAND


def gid_job(exp, scans, st, progress=None):
    """The map, the Qxy cut, its fits, the peak table and the rod of ``scans`` with the settings ``st`` (a copy), in
    the model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop."""
    from lss_core import gid as gidmod
    from lss_core import gidpeaks
    from lss_core.fitcore import peaks
    relax = bool(st.get('relax'))
    res = exp.gid(list(scans), params=dict(response=st['response'], distance=st['distance']), axes='Q',
                  relax=relax, progress=progress)
    prod = res.products('Q')
    if progress is not None:
        progress.check()
    typed = gidpeaks.parse_band(st.get('qz_range'))
    band = typed or gidpeaks.band_of(np.asarray(prod['y'], float)[:, 0])
    opts = st.get('fit_options') or peaks.FitOptions()
    cut = res.cut('Q H', band)                             # outside the map: ValueError with a sentence (ruling 15)
    cut_rows = gidpeaks.rows_summed(np.asarray(prod['y'], float)[:, 0], band)
    if cut_rows:
        fits = res.fit_cut('Q H', band, opts)
        dist = res.cut_distance_errors('Q H', band, fits)
    else:                                                  # a band between two rows: the core's cut is zeros
        fits, dist = [], None
    rows = gidpeaks.peak_rows(fits, dist)
    rtyped = gidpeaks.parse_band(st.get('qxy_range'))
    at_peak = None if rtyped else gidpeaks.rod_band(fits)
    rband = rtyped or at_peak or gidpeaks.band_of(np.asarray(prod['x'], float)[0, :])
    rod = res.cut('Q V', rband)
    rod_rows = gidpeaks.rows_summed(np.asarray(prod['x'], float)[0, :], rband)
    map_recipe = gidmod.script(sorted(int(n) for n in scans), 'Q', res.params, res.frame_shape, relax=relax)
    notes = list(getattr(res, 'warnings', None) or [])
    if not cut_rows:
        notes.append('Qz band %s: %s' % (gidpeaks.band_text(band), gidpeaks.EMPTY_BAND))
    if not rod_rows:
        notes.append('Qxy band %s: %s' % (gidpeaks.band_text(rband), gidpeaks.EMPTY_BAND))
    if not typed:
        notes.append('Qz band: the whole map, %s 1/Å' % gidpeaks.band_text(band))
    if not rtyped:
        notes.append('Rod: %s, Qxy %s 1/Å' % ('at the strongest peak (centre ± FWHM/2)' if at_peak else
                                               'the whole map (no peak fitted)', gidpeaks.band_text(rband)))
    return GIDOut(list(scans), res, prod, band, not typed, cut, opts, fits, dist, rows, rband,
                  '' if rtyped else ('peak' if at_peak else 'map'), rod, map_recipe,
                  gidmod.cut_script(map_recipe, 'Q H', band[0], band[1], opts),
                  gidmod.cut_script(map_recipe, 'Q V', rband[0], rband[1]), notes, cut_rows, rod_rows)


class GIDModel(ExperimentModel):
    """The GID experiment's state, shared by its four pages."""
    settingsChanged = pyqtSignal()        # a page changed the settings: the other pages' controls follow

    KINDS = KINDS
    NAME = 'gid'
    DEFAULTS = DEFAULTS
    PROGRESS = True                       # the map's Stop (Experiment.gid's progress)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.burns = []                   # the routed GID burns ('burn-gid'): Dynamics' list

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does; its routed GID burns go to ``burns`` (Dynamics), not to the
        series a map is made of (ruling 9)."""
        self.burns = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or []) if k == BURN]
        super().open(spec, out_dir, series, exp=exp)

    def reset_file(self):
        """Another file: the window's Fit options as the preferences hold them now (its "Fit peaks"), no band
        typed."""
        from lss_core import preferences
        from lss_core.fitcore import peaks
        self.settings.update(fit_options=peaks.options_from_dict(preferences.load().get('peak_fit')), qz_range='',
                             qxy_range='')

    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY))

    def check(self, settings, scans=None):
        from lss_core import gid as gidmod
        from lss_core import gidpeaks
        missing = [n for n in (scans or []) if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (base.scans_text(missing),
                                                           'is' if len(missing) == 1 else 'are'))
        if settings.get('response') not in RESPONSES:
            raise ValueError('Response is one of %s' % ', '.join(RESPONSES))
        if settings.get('distance') not in gidmod.DISTANCES:
            raise ValueError('Distance is one of %s' % ', '.join(gidmod.DISTANCES))
        for key, what in (('qz_range', 'Qz band'), ('qxy_range', 'Qxy band')):
            try:
                gidpeaks.parse_band(settings.get(key))
            except ValueError as e:
                raise ValueError('%s: %s' % (what, e)) from None

    def busy_text(self, scans, settings):
        return 'Making the GID map of %s (%d scan%s)…' % (series_label(scans), len(scans),
                                                          '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings, progress=None):
        return gid_job(exp, scans, settings, progress)

    def reject(self, err):
        """A failed run's exception is kept and its result goes, except after a Stop (a Cancelled): then the map on
        show stays, with the settings it was made with (``STOPPED``). Base's auto-save saves nothing after an
        error."""
        from lss_core import progress as progressmod
        if isinstance(err, progressmod.Cancelled):
            self.error = err
            return
        super().reject(err)

    def _reduced(self, out, *context):
        """A run that lands after a Stop is taken as stopped (a Cancelled), even one whose job had just finished."""
        p = self.job_progress
        if p is not None and p.cancelled and not isinstance(out, Exception):
            from lss_core import progress as progressmod
            out = progressmod.Cancelled('cancelled')
        exp, spec, scans = context[:3]
        dropped = exp is not self.exp or spec != self.spec or scans != list(self.scans)
        super()._reduced(out, *context)
        if dropped and not self.running:
            self.reduced.emit()            # dropped, nothing queued: the pages say so

    def stop_clicked(self):
        """Stop pressed: the run in flight ends (``stop``) and nothing queued after it runs; where that run is of
        another series or file than the one on show, the series on show is left with a Cancelled (its pages say
        "stopped"). Returns whether a run was stopped."""
        from lss_core import progress as progressmod
        self.pending = False
        rf = self.running_for
        stopped = self.stop()
        if self.running and rf is not None and (rf[0] is not self.exp or rf[2] != tuple(self.scans)):
            self.error = progressmod.Cancelled('cancelled')
        if stopped:
            self.busy.emit(STOPPING)
        return stopped

    def stopping(self):
        """Whether a Stop was taken and its run has not landed yet (nothing queued after it)."""
        p = self.job_progress
        return bool(self.running and p is not None and p.cancelled and not self.pending)

    def change(self, **kw):
        """Settings changed on a page: the other pages' controls follow (settingsChanged); a change of what the
        result is made with reduces again (once more after the run in flight)."""
        again = any(k not in DISPLAY_ONLY and self.settings.get(k) != v for k, v in kw.items())
        self.settings.update(kw)
        self.settingsChanged.emit()
        if again and self.scans:
            self.reduce()

    # ---- saving
    def items(self):
        """(workbook kind, item with its 'recipe') of the result on show: the map ('gid map', as the window's Save
        GID: lss_core.live.item_for), the Qxy cut with its fits and the rod ('gid cut', lss_core.gid.cut_item)."""
        from dataclasses import asdict
        from lss_core import gid as gidmod
        from lss_core import gidpeaks, live
        r = self.result
        if r is None:
            return []
        kind, its = live.item_for(live.parse(r.map_recipe), r.gid, r.scans)
        out = [(kind, dict(its[0], settings=asdict(r.gid.params), recipe=r.map_recipe))]
        if r.cut_rows:                    # a cut that sums no row (EMPTY_BAND) is not saved as zeros
            out.append(('gid cut', dict(gidmod.cut_item(r.scans, 'Q H', gidpeaks.band_text(r.band), r.cut,
                                                        fits=r.fits, distance=r.distance), recipe=r.cut_recipe)))
        if r.rod_rows:
            out.append(('gid cut', dict(gidmod.cut_item(r.scans, 'Q V', gidpeaks.band_text(r.rod_band), r.rod),
                                        recipe=r.rod_recipe)))
        return out

    def save(self, auto=False, note='', settings=None):
        """The result on show into the workbook in the output folder; ``auto``: once per scans and settings, and an
        item already stored with the same content is not stored again. Returns the first id, or None."""
        from lss_core import workbook
        if self.result is None:
            return None
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        items = self.items()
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
        """The result on show as files: the window's three "Save GID" files (GIDResult.save), the Qxy cut
        ``<stem>_qxy_cut.txt`` and the rod ``<stem>_qz_cut.txt`` (lss_core.cuts.save, the window's cut files) and the
        peak table ``<stem>_peaks.txt`` (lss_core.gidpeaks.write). Returns the paths written."""
        from lss_core import cuts, gidpeaks
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        before = set(glob.glob(glob.escape(stem) + '*'))
        r.gid.save(stem)
        paths = sorted(set(glob.glob(glob.escape(stem) + '*')) - before)
        if r.cut_rows:                    # an EMPTY_BAND cut is not written as zeros
            paths += cuts.save(stem, [r.cut], ['_qxy'])
        if r.rod_rows:
            paths += cuts.save(stem, [r.rod], ['_qz'])
        paths.append(gidpeaks.write(stem + '_peaks.txt', r.peaks))
        return paths


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure; '' when a result is on show."""
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: a series above, or scans picked in the list'
    if m.running:
        return STOPPING if m.stopping() else 'Making the map… Stop ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return STOPPED
    if m.error is not None:
        return str(m.error)
    return ''


def provenance(model):
    """The one line under the result: the series, how it was made (the settings it was made with), saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans),
            'Experiment.gid, response %s, distance %s%s' % (st.get('response'), st.get('distance'),
                                                            ', relaxed' if st.get('relax') else '')]
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


class SeriesBox(base.SeriesBox):
    """GID's Input group: its routed map series, typed scans, or any scan picked."""

    def __init__(self, model):
        super().__init__(model, KINDS, 'gid', title='Input', selector=True)
        self.combo.setToolTip('The GID series lss_core.series found in the open SPEC file (Det_Th scans at one or '
                              'more Qz levels). Choosing one puts it on show on every GID page; burns are on '
                              'Dynamics')
```

- [ ] **Step 4: The Raw data page**

Append to `expgui/gid.py`:

```python
# ---------------------------------------------------------------- Raw data
def views_job(exp, scans):
    """Experiment.gid_views of ``scans``, in the page's worker thread (only the arguments are read)."""
    return exp.gid_views(list(scans))


def image_job(exp, view):
    """Experiment.gid_view_image of ``view``, in a worker thread (only the arguments are read)."""
    return exp.gid_view_image(view)


class RawPage(QWidget):
    """GID › Raw data: the frames of the series on show as a movie fixed in 2θ and β (each frame's image per Monc on
    its pixels' exact 2θ and β, Experiment.gid_view_image), the usable pinhole columns of each frame
    (Experiment.gid_views: lss_core.pinhole.frame_columns, the header's S4–detector distance), and Monc and the
    absorber per frame. The frames are read in a worker of the page's own, once per series; each image as it is
    asked for."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gidRawPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.views, self.views_for, self.views_error = None, None, None
        self.running = False              # gid_views in flight
        self.running_for = None
        self.pending = False              # another series put on show meanwhile: read it once that lands
        self.image = None                 # (frame index, (image, 2θ edges, β edges)) on show
        self.image_busy = False
        self.want = 0                     # the frame asked for (the slider)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Raw data', 'The Pilatus frames of the series on show, fixed in 2θ, with the '
                                 'pinhole\'s usable columns and the monitor')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Frames')
        f = QFormLayout(box)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setObjectName('gidRawFrameSlider')
        self.slider.setToolTip('The frame on show, in the window\'s list order (scan, then point)')
        f.addRow('Frame', self.slider)
        self.playButton = QPushButton('Play')
        self.playButton.setObjectName('gidRawPlayPushButton')
        self.playButton.setCheckable(True)
        self.playButton.setToolTip('Step through the frames, one each %d ms, again from the first after the last'
                                   % PLAY_MS)
        f.addRow(self.playButton)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gidRawLogCheckBox')
        self.log.setToolTip('The frame\'s counts per Monc on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.geometry = QLabel('')
        self.geometry.setObjectName('gidRawGeometryLabel')
        self.geometry.setWordWrap(True)
        self.geometry.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.geometry.setToolTip('The frame on show: its scan and point, Det_Th, Qz, the S4–detector distance its '
                                 'angles are drawn at (the header\'s: the calibrated one is a product of the map, on '
                                 'Reduce & fit) and its usable columns with their 2θ (lss_core.pinhole.frame_columns)')
        lv.addWidget(self.geometry)
        self.status = QLabel('')
        self.status.setObjectName('gidRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figF, self.canF = figure_card('The frame, fixed in 2θ', height=300)
        c1.setObjectName('gidRawFrameCard')
        c1.setToolTip('The frame\'s counts per Monc on its pixels\' exact 2θ and β (lss_core.pinhole.pixel_angles: '
                      'the pinhole geometry, not a grid), every frame on the same limits; dotted, the edges of the '
                      'usable columns')
        rv.addWidget(c1, 3)
        c2, self.figP, self.canP = figure_card('The pinhole\'s usable columns, frame by frame', height=160)
        c2.setObjectName('gidRawPinholeCard')
        c2.setToolTip('Each frame\'s usable columns, lowest to highest (lss_core.pinhole.frame_columns: inside the S5 '
                      'window and the footprint seen through S4), and the direct beam\'s column; the frame on show '
                      'marked')
        rv.addWidget(c2, 2)
        c3, self.figM, self.canM = figure_card('Monc and the absorber, frame by frame', height=140)
        c3.setObjectName('gidRawMonitorCard')
        c3.setToolTip('The monitor count (Monc) of each frame and its absorber number, as the SPEC file gives them')
        rv.addWidget(c3, 2)
        h.addWidget(right, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(PLAY_MS)
        self.timer.timeout.connect(self.step)
        self.slider.valueChanged.connect(self.show_frame)
        self.playButton.toggled.connect(self.play)
        self.log.toggled.connect(self.log_changed)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.draw_all()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.load()

    def series_changed(self):
        self.views, self.views_for, self.views_error, self.image = None, None, None, None
        self.playButton.setChecked(False)
        self.draw_all()
        if self.isVisible():
            self.load()

    def sync(self):
        self.log.blockSignals(True)
        self.log.setChecked(bool(self.model.settings.get('log', True)))
        self.log.blockSignals(False)

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw_frame()

    def _key(self):
        m = self.model
        return (m.exp, tuple(m.scans)) if m.exp is not None and m.scans else None

    def load(self):
        """Read the frames of the series on show (views_job) unless they are read or being read; while another
        series' are read, this one is read once they land (``pending``). Returns whether a read started."""
        key = self._key()
        if key is None or (self.views_for == key and (self.views is not None or self.views_error is not None)):
            return False
        if self.running:
            self.pending = self.running_for != key
            return False
        self.running, self.running_for, self.pending = True, key, False
        exp, scans = key[0], list(key[1])
        w = Worker(lambda: views_job(exp, scans))
        w.key = key
        w.done.connect(self._views_done)        # a slot, not a lambda: the page may go first
        w.start()
        self.draw_all()
        return True

    @pyqtSlot(object)
    def _views_done(self, out):
        w = self.sender()
        self.running = False
        if w is None or w.key != self._key():           # another series or file meanwhile: dropped
            self.pending = False
            if self.isVisible():
                self.load()
            self.draw_all()
            return
        self.views_for = w.key
        if isinstance(out, Exception):
            self.views, self.views_error = None, out
        else:
            self.views, self.views_error = list(out), None
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, len(self.views or []) - 1))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.draw_all()
        if self.views:
            self.show_frame(0)

    def show_frame(self, k):
        """Put frame ``k`` on show: its image is read in a worker (image_job); while one is read, the latest asked
        for is read next."""
        self.want = int(k)
        if not self.views or self.image_busy:
            return
        if self.image is not None and self.image[0] == self.want:
            self.draw_frame()
            return
        self.image_busy = True
        exp, view, k = self.model.exp, self.views[self.want], self.want
        w = Worker(lambda: image_job(exp, view))
        w.k, w.views = k, self.views
        w.done.connect(self._image_done)
        w.start()

    @pyqtSlot(object)
    def _image_done(self, out):
        w = self.sender()
        self.image_busy = False
        if w is None or w.views is not self.views:      # another series meanwhile: dropped
            return
        if isinstance(out, Exception):
            self.status.setText('Frame %d not read: %s' % (w.k + 1, out))
        else:
            self.image = (w.k, out)
        if self.want != w.k:
            self.show_frame(self.want)
        self.draw_frame()
        self.draw_marks()

    def play(self, on):
        if on and self.views:
            self.timer.start()
            self.playButton.setText('Pause')
        else:
            self.timer.stop()
            self.playButton.setText('Play')

    def step(self):
        if not self.views:
            self.playButton.setChecked(False)
            return
        if not self.image_busy:
            self.slider.setValue((self.slider.value() + 1) % len(self.views))

    def limits(self):
        """(2θ, β) limits (degrees) every frame of the series is drawn on."""
        v = self.views
        return ((min(x.two_theta[0] for x in v), max(x.two_theta[1] for x in v)),
                (min(x.beta[0] for x in v), max(x.beta[1] for x in v)))

    def draw_all(self):
        m = self.model
        if m.exp is None or not m.scans:
            text = 'Choose scans: a series above, or scans picked in the list'
        elif self.running:
            text = 'Reading the frames…'
        elif self.views_error is not None:
            text = 'The frames could not be read: %s' % self.views_error
        else:
            text = ''
        self.status.setText(text)
        self.draw_frame()
        self.draw_marks()

    def draw_frame(self):
        from matplotlib.colors import LogNorm
        self.figF.clf()
        ax = self.figF.add_subplot(111)
        if not self.views or self.image is None:
            message_on(ax, self.status.text() or 'Reading the frame…')
            self.geometry.setText('')
            self.canF.draw_idle()
            return
        k, (img, tth, beta) = self.image
        v = self.views[k]
        pos = img[np.isfinite(img) & (img > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.pcolormesh(tth, beta, img, shading='flat', norm=norm, cmap='viridis')
        if v.columns is not None:
            lo, hi = v.columns
            for c in (lo, hi + 1):                       # the edges of the usable columns, on every row
                ax.plot(tth[:, c], beta[:, c], ':', color='w', lw=1.0)
        (t0, t1), (b0, b1) = self.limits()
        ax.set_xlim(t0, t1)
        ax.set_ylim(b0, b1)
        ax.set_xlabel('2θ (deg)')
        ax.set_ylabel('β (deg)')
        ax.set_title('S# %d pt %d · Det_Th %.3f°' % (v.scan, v.point, v.dth_deg), fontsize=8)
        self.geometry.setText(
            'Frame %d of %d: S# %d pt %d, Det_Th %.3f°, Qz %.4f 1/Å; S4–detector %.1f mm (header); usable columns %s'
            % (k + 1, len(self.views), v.scan, v.point, v.dth_deg, v.qz, v.distance_mm,
               '%d–%d (2θ %.2f–%.2f°)' % (v.columns + v.usable_two_theta) if v.columns is not None else 'none'))
        self.canF.draw_idle()

    def draw_marks(self):
        self.figP.clf()
        self.figM.clf()
        ap = self.figP.add_subplot(111)
        am = self.figM.add_subplot(111)
        if not self.views:
            message_on(ap, self.status.text() or 'No frames')
            message_on(am, self.status.text() or 'No frames')
        else:
            n = np.arange(1, len(self.views) + 1)
            lo = np.array([v.columns[0] if v.columns else np.nan for v in self.views], float)
            hi = np.array([v.columns[1] if v.columns else np.nan for v in self.views], float)
            ap.vlines(n, lo, hi, color='C0', lw=3, label='usable columns')
            ap.plot(n, [v.geom.c0 for v in self.views], 'k.', ms=3, label='direct beam column')
            am.plot(n, [v.monitor for v in self.views], 'o-', ms=3, lw=0.8, color='C0')
            am.set_ylabel('Monc')
            ab = am.twinx()
            ab.step(n, [v.absorber for v in self.views], where='mid', color='C3', lw=0.8)
            ab.set_ylabel('absorber', color='C3')
            if self.image is not None:
                for a in (ap, am):
                    a.axvline(self.image[0] + 1, color='0.5', lw=0.8)
            ap.set_ylabel('column')
            ap.legend(fontsize=6, frameon=False)
            am.set_xlabel('frame')
        self.canP.draw_idle()
        self.canM.draw_idle()


PAGES = {'raw': RawPage}
Model = GIDModel                      # the registry of expgui/window.py asks every experiment module for Model and PAGES
```

- [ ] **Step 5: The registry and the one "as coded" line**

In `expgui/window.py`:

```python
EXPERIMENT_MODULES = {'reflectivity': 'expgui.refl', 'alignment': 'expgui.align',
                      'fluorescence': 'expgui.fluo', 'gid': 'expgui.gid'}
```

In `tests/test_expgui_align.py` line 376, change `'Reflectivity, Fluorescence and Alignment & beam are'` to
`'Reflectivity, GID, Fluorescence and Alignment & beam are'` (the registry's characterisation, as coded: GID is now
functional; say so in the commit). In `expgui/layout.py`, the GID raw cell's groups gain the page as where they live:
`('Movie fixed in 2θ', 'Pilatus tab (M7); Experiment layout, GID › Raw data')`.

- [ ] **Step 6: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py tests/test_expgui_align.py tests/test_expgui_window.py tests/test_expgui_base.py tests/test_expgui_atlas.py tests/test_ngui_experiments.py tests/test_expgui_refl.py tests/test_expgui_fluo.py -q -n 4 -p no:cacheprovider`
Expected: PASS. If a test other than line 376 pins GID as a mock page (for instance a loop over the mock cells),
stop and report it to the controller: it is a characterisation change the constraints do not allow silently.

- [ ] **Step 7: Trail and commit**

`docs/MANUAL_NOTES.md`, a new "Experiment layout, GID" heading: "Raw data (#399 part 3): the series' frames as a
movie fixed in 2θ and β (Frame slider, Play, Log scale), each frame's usable pinhole columns and the direct beam's
column, Monc and the absorber per frame; the S4–detector distance is the header's (the calibrated one is the map's,
on Reduce & fit)." No OUTPUT_DECISIONS row (display only).

```bash
git add expgui/gid.py expgui/window.py expgui/layout.py tests/test_expgui_gid.py tests/test_expgui_align.py docs/MANUAL_NOTES.md
git commit -m "Experiment layout: the GID model and its Raw data page (#399 part 3)

GIDModel (Stop, burns apart, saved once per settings with recipes) and Raw data (frames fixed in 2theta, usable
columns, Monc). The registry names GID: test_expgui_align's functional_names sentence changes as coded.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 6: Reduce & fit: the map, the Qxy cut with its fits, the rod, the peak table, Save, Export

**Files:**
- Modify: `expgui/gid.py` (the page, `PAGES`), `tests/test_expgui_gid.py` (append), `expgui/layout.py` (the
  GID reduce cell's "where it lives today" texts: add "Experiment layout, GID › Reduce & fit"), `docs/MANUAL_NOTES.md`,
  `docs/OUTPUT_DECISIONS.md`

**Interfaces:**
- Consumes: `GIDModel` (`change`, `stop_clicked`, `save`, `export`, `result: GIDOut`), `status_text`, `provenance`,
  `SeriesBox`; `gidpeaks.COLUMNS`, `cells`; `GIDResult.levels`, `info['join']['distance']`.
- Produces: `facts_text(r)`, `ReducePage` (objectName `gidReducePage`; `responseCombo`, `distanceCombo`, `relax`,
  `log`, `qzEdit`, `qxyEdit`, `reduceButton`, `stopButton`, `saveButton`, `exportButton`, `table`, `facts`,
  `provenance`, `status`, `export_to(stem)`), `PAGES['reduce']`.

- [ ] **Step 1: Append the failing tests**

Append to `tests/test_expgui_gid.py`:

```python
def test_the_reduce_page_draws_the_map_cut_rod_and_peaks(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['gid']
        m.select(scans)
        w.goto('gid', 'reduce')                               # shown: reduced (ensure)
        page = w.pages[('gid', 'reduce')]
        _settle(qapp, m)
        r = m.result
        assert r is not None and m.error is None
        assert page.table.rowCount() == len(r.peaks) >= 1
        assert [page.table.item(0, c).text() for c in range(page.table.columnCount())] == gidpeaks.cells(r.peaks[0])
        assert 'S4–detector' in page.facts.text() and 'Qz band: the whole map' in page.facts.text()
        assert 'Experiment.gid' in page.provenance.text()
        assert page.qzEdit.placeholderText() and page.qzEdit.text() == ''
        page.qzEdit.setText('0:0.3')
        page.qzEdit.editingFinished.emit()
        _settle(qapp, m)
        assert m.result.band == (0.0, 0.3) and page.table.rowCount() == len(m.result.peaks)
        page.responseCombo.setCurrentIndex(page.responseCombo.findData('fit'))
        _settle(qapp, m)
        assert m.made_settings['response'] == 'fit' and 'response fit' in page.provenance.text()
        stem = str(tmp_path / 'exp' / 'mine')
        os.makedirs(os.path.dirname(stem))
        paths = page.export_to(stem)
        assert os.path.exists(stem + '_peaks.txt') and stem + '_qxy_cut.txt' in paths
        n = len(workbook.Workbook(m.workbook_path()).results('gid cut'))
        page.saveButton.click()                               # Save: the user's own copy, saved again
        assert len(workbook.Workbook(m.workbook_path()).results('gid cut')) == n + 2
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_stop_button_stops_the_map(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.ReducePage(m)
    m.select(scans)
    page.reduceButton.click()
    assert m.running and page.stopButton.isEnabled()
    page.stopButton.click()
    assert page.status.text() == G.STOPPING
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == G.STOPPED
    assert not page.stopButton.isEnabled()
    page.close()
    assert recorder.exceptions == []


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_nx_s_map_on_the_page_equals_the_core(qapp, recorder, tmp_path):
    spec = _nx_copy(tmp_path, (11, 12))                            # the SPEC file and its frames (rule 7)
    m = _model(qapp, spec, str(tmp_path / 'out'), [11, 12])
    r = m.result
    res = Experiment(spec).gid([11, 12], params=dict(response='beam', distance='calibrate'), axes='Q')
    assert np.array_equal(r.gid.data, res.data, equal_nan=True)
    assert np.array_equal(r.cut, res.cut('Q H', r.band), equal_nan=True)
    assert r.band[0] <= -0.04 and r.band[1] >= 1.2                 # the whole map (ruling 2), past the window's 0:1
    assert all(np.isfinite(p.d) for p in r.peaks)
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -n 4 -p no:cacheprovider`
Expected: the two new quick tests FAIL (`KeyError: ('gid', 'reduce')` is a mock page, or `AttributeError: module
'expgui.gid' has no attribute 'ReducePage'`).

- [ ] **Step 3: Write the page**

In `expgui/gid.py`, before `PAGES`:

```python
# ---------------------------------------------------------------- Reduce & fit
def facts_text(r):
    """The map's facts under the result (read, not computed): its Qz levels (name, scans, frames, 2θ range), the
    S4–detector distance it was made at and how (the patch's join details), and how the bands were chosen."""
    lines = ['%s: S# %s, %d frames, 2θ %.3f–%.3f°' % (n, base.scans_text([int(s) for s in k]), f, lo, hi)
             for n, k, f, lo, hi in r.gid.levels]
    dist = ((r.gid.info or {}).get('join') or {}).get('distance')
    if dist:
        if dist.get('source') == 'calibrated':
            lines.append('S4–detector %.1f ± %.1f mm, calibrated (header %.1f mm)'
                         % (dist['distance_mm'], dist['error_mm'], dist['header_mm']))
        elif dist.get('source') == 'set':
            lines.append('S4–detector %.1f mm, as typed (header %.1f mm)' % (dist['distance_mm'], dist['header_mm']))
        else:
            lines.append('S4–detector %.1f mm, the header value' % dist['header_mm'])
    return '\n'.join(lines + list(r.notes))


class ReducePage(QWidget):
    """GID › Reduce & fit: Experiment.gid's map in Qxy × Qz (the pinhole patch with the Response and Distance
    chosen), the Qxy cut over a Qz band with its peaks fitted as the window's "Fit peaks" (GIDResult.fit_cut, the
    centres' S4–detector distance σ beside), the Qz rod at the strongest peak, and each peak's d-spacing and
    coherence length (lss_core.gidpeaks). Saved by itself once per series and settings; Save and Export."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gidReducePage')
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Reduce & fit', 'The pinhole map, its Qxy cut with the peaks fitted, a Qz rod, '
                                 'and each peak\'s d-spacing and coherence length (Experiment.gid)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Map')
        box.setToolTip('Experiment.gid with these settings and every other GID worksheet setting at its default '
                       '(GIDParams.for_detector). Background frames, a typed direct beam, bad pixels and a subset of '
                       'frames stay in the main window\'s GID tab')
        f = QFormLayout(box)
        self.responseCombo = QComboBox()
        self.responseCombo.setObjectName('gidReduceResponseComboBox')
        for r in RESPONSES:
            self.responseCombo.addItem(r, r)
        self.responseCombo.setToolTip('The column response the patch divides out (the GID worksheet\'s Response): '
                                      '"beam" (the default since #483, one light for the set), "fit", "physical", '
                                      '"physical+fit" or "none"')
        f.addRow('Response', self.responseCombo)
        from lss_core import gid as gidmod
        self.distanceCombo = QComboBox()
        self.distanceCombo.setObjectName('gidReduceDistanceComboBox')
        for d in gidmod.DISTANCES:
            self.distanceCombo.addItem(d, d)
        self.distanceCombo.setToolTip('The S4–detector distance the map is made at (the worksheet\'s Distance): '
                                      '"calibrate" from single frames (the default since #483, with its error, which '
                                      'the peak centres carry) or the "header" value')
        f.addRow('Distance', self.distanceCombo)
        self.relax = QCheckBox('Relax')
        self.relax.setObjectName('gidReduceRelaxCheckBox')
        self.relax.setToolTip('The relaxed Q grid (the window\'s "GID Patch Relax")')
        f.addRow(self.relax)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gidReduceLogCheckBox')
        self.log.setToolTip('The map on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        box = QGroupBox('Cuts')
        f = QFormLayout(box)
        self.qzEdit = QLineEdit()
        self.qzEdit.setObjectName('gidReduceQzLineEdit')
        self.qzEdit.setPlaceholderText('the whole map')
        self.qzEdit.setToolTip('The Qz band (lo:hi, 1/Å) summed into the Qxy cut. Empty: the whole map (the layout\'s '
                               'own reduction; the window\'s cut takes 0:1). As the window\'s cut, the last row inside '
                               'the band is not summed')
        f.addRow('Qz band', self.qzEdit)
        self.qxyEdit = QLineEdit()
        self.qxyEdit.setObjectName('gidReduceQxyLineEdit')
        self.qxyEdit.setPlaceholderText('at the strongest peak')
        self.qxyEdit.setToolTip('The Qxy band (lo:hi, 1/Å) summed into the Qz rod. Empty: the strongest fitted peak\'s '
                                'centre ± FWHM/2 (the owner\'s choice, 2026-12-12), the whole map when no '
                                'peak was fitted. The rod is drawn, not fitted')
        f.addRow('Qxy band', self.qxyEdit)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName('gidReduceReducePushButton')
        self.reduceButton.setToolTip('Make the map, its cuts and fits again with the settings on show (a page put on '
                                     'show does it by itself)')
        self.stopButton = QPushButton('Stop')
        self.stopButton.setObjectName('gidReduceStopPushButton')
        self.stopButton.setToolTip('End the map being made: it stops as the next Qz level is done; the map on show '
                                   'stays')
        row.addWidget(self.reduceButton)
        row.addWidget(self.stopButton)
        f.addRow(row)
        lv.addWidget(box)
        box = QGroupBox('Save')
        f = QFormLayout(box)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('gidReduceSavePushButton')
        self.saveButton.setToolTip('Save the map, the Qxy cut with its fits and the rod into the workbook in the '
                                   'output folder again, as your own copy (each result is saved by itself once '
                                   'per series and settings already), each with its recipe')
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('gidReduceExportPushButton')
        self.exportButton.setToolTip('Write the window\'s three GID files (GIDResult.save), the Qxy cut and the rod '
                                     '(_qxy_cut.txt, _qz_cut.txt, as the window\'s cuts) and the peak table '
                                     '(_peaks.txt: the fits, d and the coherence length)')
        f.addRow(self.saveButton)
        f.addRow(self.exportButton)
        lv.addWidget(box)
        self.facts = QLabel('')
        self.facts.setObjectName('gidReduceFactsLabel')
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.facts.setToolTip('The map\'s Qz levels, the S4–detector distance it was made at and how, and how the '
                              'bands were chosen')
        lv.addWidget(self.facts)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gidReduceProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with, and its '
                                   'workbook id once saved')
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gidReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figMap, self.canMap = figure_card('The map in Qxy × Qz', height=260)
        c1.setObjectName('gidReduceMapCard')
        c1.setToolTip('Experiment.gid\'s map on its Q grid (GIDResult.products), the Qz band of the cut and the Qxy '
                      'band of the rod marked')
        rv.addWidget(c1, 3)
        c2, self.figCut, self.canCut = figure_card('The Qxy cut and its peaks', height=180)
        c2.setObjectName('gidReduceCutCard')
        c2.setToolTip('The cut ± its error (GIDResult.cut), each fitted peak\'s centre (line) and FWHM (band)')
        rv.addWidget(c2, 2)
        c3, self.figRod, self.canRod = figure_card('The Qz rod', height=160)
        c3.setObjectName('gidReduceRodCard')
        c3.setToolTip('The rod ± its error: the map summed over the Qxy band, against Qz')
        rv.addWidget(c3, 2)
        self.table = QTableWidget(0, len(gidpeaks_columns()))
        self.table.setObjectName('gidReducePeakTable')
        self.table.setHorizontalHeaderLabels(list(gidpeaks_columns()))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.setToolTip('Each fitted peak (lss_core.gidpeaks): its centre ± the fit\'s and the S4–detector '
                              'distance\'s σ in quadrature, FWHM, area, d = 2π / centre (its σ from the centre\'s), and '
                              'the coherence length L = 0.9 × 2π / FWHM (apparent: the resolution is not taken out)')
        self.table.setMaximumHeight(140)
        rv.addWidget(self.table, 1)
        h.addWidget(right, 1)
        self.responseCombo.currentIndexChanged.connect(self.map_changed)
        self.distanceCombo.currentIndexChanged.connect(self.map_changed)
        self.relax.toggled.connect(self.map_changed)
        self.log.toggled.connect(self.log_changed)
        self.qzEdit.editingFinished.connect(self.bands_typed)
        self.qxyEdit.editingFinished.connect(self.bands_typed)
        self.reduceButton.clicked.connect(model.reduce)
        self.stopButton.clicked.connect(model.stop_clicked)
        self.saveButton.clicked.connect(self.save)
        self.exportButton.clicked.connect(self.export)
        model.reduced.connect(self.show_result)
        model.busy.connect(self.show_result)
        model.saved.connect(self.show_result)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.show_result()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.show_result()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)     # after a chooser's own reduce: once, not twice

    def sync(self):
        st = self.model.settings
        for wdg, val in ((self.responseCombo, st.get('response')), (self.distanceCombo, st.get('distance'))):
            wdg.blockSignals(True)
            wdg.setCurrentIndex(max(0, wdg.findData(val)))
            wdg.blockSignals(False)
        for wdg, val in ((self.relax, bool(st.get('relax'))), (self.log, bool(st.get('log', True)))):
            wdg.blockSignals(True)
            wdg.setChecked(val)
            wdg.blockSignals(False)
        for wdg, key in ((self.qzEdit, 'qz_range'), (self.qxyEdit, 'qxy_range')):
            if not wdg.hasFocus():
                wdg.setText(str(st.get(key) or ''))

    def map_changed(self, *_a):
        self.model.change(response=self.responseCombo.currentData(), distance=self.distanceCombo.currentData(),
                          relax=self.relax.isChecked())

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw_map()

    def bands_typed(self):
        self.model.change(qz_range=self.qzEdit.text().strip(), qxy_range=self.qxyEdit.text().strip())

    def save(self):
        try:
            self.model.save(auto=False)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not saved: %s' % e)

    def export(self):
        stem = QFileDialog.getSaveFileName(self, 'Export the GID map, its cuts and peaks (a stem)',
                                           self.model.out_dir or '')[0]
        if stem:
            self.export_to(stem)

    def export_to(self, stem):
        try:
            paths = self.model.export(stem)
        except (ValueError, OSError) as e:
            self.status.setText('Not exported: %s' % e)
            return []
        self.status.setText('Exported %d files: %s' % (len(paths), ', '.join(os.path.basename(p) for p in paths)))
        return paths

    def show_result(self, *_a):
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        self.stopButton.setEnabled(bool(m.running) and not m.stopping())
        self.reduceButton.setEnabled(m.exp is not None and bool(m.scans))
        self.saveButton.setEnabled(r is not None)
        self.exportButton.setEnabled(r is not None)
        self.facts.setText(facts_text(r) if r is not None else '')
        self.provenance.setText(provenance(m) if m.scans else '')
        self.fill_table()
        self.draw_map()
        self.draw_cuts()

    def fill_table(self):
        from lss_core import gidpeaks
        r = self.model.result
        rows = r.peaks if r is not None else []
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for c, text in enumerate(gidpeaks.cells(row)):
                it = QTableWidgetItem(text)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(i, c, it)

    def draw_map(self):
        from matplotlib.colors import LogNorm
        self.figMap.clf()
        ax = self.figMap.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, self.status.text() or 'Choose scans')
            self.canMap.draw_idle()
            return
        p = r.products
        d = np.asarray(p['data'], float)
        pos = d[np.isfinite(d) & (d > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.pcolormesh(p['x'], p['y'], d, shading='nearest', norm=norm, cmap='viridis')
        for v in r.band:
            ax.axhline(v, color='w', ls=':', lw=0.8)
        for v in r.rod_band:
            ax.axvline(v, color='C1', ls=':', lw=0.8)
        ax.set_xlabel('Qxy (1/Å)')
        ax.set_ylabel('Qz (1/Å)')
        self.canMap.draw_idle()

    def draw_cuts(self):
        self.figCut.clf()
        self.figRod.clf()
        ac = self.figCut.add_subplot(111)
        ar = self.figRod.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ac, self.status.text() or 'Choose scans')
            message_on(ar, self.status.text() or 'Choose scans')
        else:
            self.draw_cut(ac, r)
            self.draw_rod(ar, r)
        self.canCut.draw_idle()
        self.canRod.draw_idle()

    @staticmethod
    def draw_cut(ac, r):
        """The Qxy cut with its peaks; a band that sums no row: gidpeaks.EMPTY_BAND, not a line of zeros."""
        from lss_core import gidpeaks
        if not r.cut_rows:
            message_on(ac, '%s (Qz %s)' % (gidpeaks.EMPTY_BAND, gidpeaks.band_text(r.band)))
        else:
            ac.errorbar(r.cut[:, 0], r.cut[:, 1], r.cut[:, 2], fmt='o-', ms=2, lw=0.8, elinewidth=0.5)
            for row in r.peaks:
                ac.axvline(row.centre, color='C3', lw=0.8)
                ac.axvspan(row.centre - row.fwhm / 2, row.centre + row.fwhm / 2, color='C3', alpha=0.12)
            ac.set_xlabel('Qxy (1/Å)')
            ac.set_ylabel('I, Qz %s' % ('%.4g–%.4g' % r.band))
            if not r.peaks:
                ac.set_title('No peak fitted: %s' % '; '.join(g.message for g in r.fits if not g.ok)[:120],
                             fontsize=7)

    @staticmethod
    def draw_rod(ar, r):
        """The Qz rod; a band that sums no column: gidpeaks.EMPTY_BAND."""
        from lss_core import gidpeaks
        if not r.rod_rows:
            message_on(ar, '%s (Qxy %s)' % (gidpeaks.EMPTY_BAND, gidpeaks.band_text(r.rod_band)))
        else:
            ar.errorbar(r.rod[:, 0], r.rod[:, 1], r.rod[:, 2], fmt='o-', ms=2, lw=0.8, elinewidth=0.5, color='C1')
            ar.set_xlabel('Qz (1/Å)')
            ar.set_ylabel('I, Qxy %s' % ('%.4g–%.4g' % r.rod_band))


def gidpeaks_columns():
    from lss_core import gidpeaks
    return gidpeaks.COLUMNS
```

and make `PAGES = {'raw': RawPage, 'reduce': ReducePage}`.

- [ ] **Step 4: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py tests/test_expgui_window.py tests/test_expgui_align.py -q -n 4 -p no:cacheprovider`
then the slow NX one: `... -m pytest tests/test_expgui_gid.py -q -p no:cacheprovider -m slow -k nx`
Expected: PASS.

- [ ] **Step 5: Trail and commit**

`docs/MANUAL_NOTES.md`, under "Experiment layout, GID": "Reduce & fit (#399 part 3): Response, Distance, Relax and
Log scale (Map); Qz band (empty: the whole map) and Qxy band (empty: the strongest peak's centre ± FWHM/2, else the
whole map) (Cuts); Reduce, Stop; Save, Export… (the three GID files, _qxy_cut.txt, _qz_cut.txt, _peaks.txt). The
peak table gives each peak's centre ± total σ, FWHM, area, d and the coherence length. Caveat: a band that holds no
row (column) of the map, one between two rows, says "no rows in this band" and is neither fitted, saved nor
exported (the core's cut of it is zeros)." `docs/OUTPUT_DECISIONS.md`,
three rows after the last: "GID Qxy cut's Qz band in the Experiment layout: before — none (the window's cut field
defaults to 0:1); after — the whole map, rounded outward to 1e-4 (the layout's AUTO_REDUCTION text), typed band
wins"; "GID Qz rod's Qxy band in the Experiment layout: before — none (the window's default 1:2); after — the
strongest fitted peak's centre ± FWHM/2, else the whole map's Qxy (the owner confirmed it, 2026-12-12; said in its
tooltip)"; "GID peak table export `<stem>_peaks.txt`: new file — the window's peak-fit columns (with the
group) and d, d_err, coherence, coherence_err (lss_core.gidpeaks.write)".

```bash
git add expgui/gid.py expgui/layout.py tests/test_expgui_gid.py docs/MANUAL_NOTES.md docs/OUTPUT_DECISIONS.md
git commit -m "Experiment layout, GID: Reduce & fit (#399 part 3)

The map, the Qxy cut with its fits, the Qz rod, d and the coherence length, Save, Export.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6b: The cut zone chosen with the mouse on the map; the map kept while only the bands change

The owner, 2026-12-12 (on this plan): "Add a feature to allow selecting with mouse on image the cut zone." Two pieces,
both in `expgui/gid.py`:
- **A drag on the map sets a band.** A "Drag sets" choice beside the map card says which: the **Qz band** of the
  Qxy cut (a drag up or down, the default) or the **Qxy band** of the rod (a drag left or right). The band being set
  is a matplotlib `SpanSelector` with `interactive=True` and `drag_from_anywhere=False` (probed with matplotlib
  3.11.2, the pre-flight scan and this revision):
  - a drag anywhere on the map, inside the band too, starts a new band (there is no move by dragging inside);
  - a press within 10 px of a shown band's edge drags that edge (resize);
  - while the band is its default (the field empty), the selector is hidden (`set_visible(False)`), so no hidden
    edge is grabbed and every press starts a new band; dotted lines mark the band being set either way, and the
    other band stays drawn as a shade;
  - when the drag ends, the field (`qzEdit` or `qxyEdit`) gets `gidpeaks.band_text` of the band, clamped to the map,
    and the page reduces as if it had been typed;
  - a drag narrower than one map row (or column) is a click: it changes nothing, and the band on show is shown
    again (the selector hides itself on a click, and calls `onselect` with a zero span even when hidden);
  - a double-click on the map clears that field, which brings back the default band;
  - while the toolbar's zoom or pan is on, a drag zooms or pans as before: the toolbar holds the canvas's widget
    lock, and the selector ignores the events.
- **The map is kept** (better and more work, the owner's rule): a band dragged must not make the map again (2 to
  30 s). `GIDModel.maps`, a `MapKeep` (one lock, at most two maps, emptied when a file is opened), holds the
  `GIDResult` made for each `map_key`: the open file (its SPEC path and the Experiment's `id`), the scans, Response,
  Distance and Relax. `gid_job` takes the kept map when its key matches and makes it otherwise. So a band change
  refits the cut and redraws the rod in well under a second (`GIDResult.products` is memoised, ruling 14). The keep
  is filled and read by the job alone, under its lock, so no other thread reads the model (base's rule: the job
  reads only its arguments). The file is in the key because a worker still running for the file before can `put`
  its map after `open` has emptied the keep (the pre-flight scan, P5): with the file in the key, that late map is
  never found for the new file's scans.

**Files:**
- Modify: `expgui/gid.py` (`MAP_KEYS`, `map_key`, `MapKeep`, `gid_job`'s `keep`, `GIDOut.map_key`,
  `GIDModel.maps`/`job`/`open`, `ReducePage`'s drag), `tests/test_expgui_gid.py` (append), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: Task 6's `ReducePage` (`figMap`, `canMap`, `qzEdit`, `qxyEdit`, `bands_typed`, `draw_map`), `GIDOut`
  (`band`, `band_default`, `rod_band`, `rod_default`, `products`), `gid_job`, `GIDModel`; `gidpeaks.band_text`,
  `gidpeaks.band_of`; `canMap.toolbar` (the `NavigationToolbar2QT` that `base.figure_card` makes for the canvas:
  matplotlib sets `canvas.toolbar` when a toolbar is made for it).
- Produces: `map_key(exp, scans, st)`, `MapKeep` (`get(key)`, `put(key, res)`, `clear()`), `gid_job(exp, scans, st,
  progress=None, keep=None)`, `GIDOut.map_key`, `GIDModel.maps`; on `ReducePage`: `dragCombo` (objectName
  `gidReduceDragComboBox`, data `'qz'`/`'qxy'`), `make_selector(ax, which)`, `show_band()`,
  `span_selected(which, lo, hi)`, `map_double_clicked(event)`, `selector` (the active `SpanSelector`, None with no
  map).

- [ ] **Step 1: Append the failing tests**

Append to `tests/test_expgui_gid.py`:

```python
def _drag(canvas, ax, xy0, xy1, button=1, dbl=False):
    """Through matplotlib's own event path on ``ax``: a press at data point xy0, two moves and a release at xy1 (a
    drag); with xy1 None a press and a release at xy0 (a click; ``dbl``: the press of a double-click's second
    click, as the Qt backend sends it). Motion events carry ``buttons``, as Qt's do: the toolbar's zoom cancels a
    drag whose motion events hold no button."""
    from matplotlib.backend_bases import MouseEvent
    canvas.draw()
    x0, y0 = ax.transData.transform(xy0)
    MouseEvent('button_press_event', canvas, x0, y0, button=button, dblclick=dbl)._process()
    if xy1 is None:
        MouseEvent('button_release_event', canvas, x0, y0, button=button)._process()
        return
    x1, y1 = ax.transData.transform(xy1)
    MouseEvent('motion_notify_event', canvas, (x0 + x1) / 2, (y0 + y1) / 2, button=button,
               buttons={button})._process()
    MouseEvent('motion_notify_event', canvas, x1, y1, button=button, buttons={button})._process()
    MouseEvent('button_release_event', canvas, x1, y1, button=button)._process()


def test_a_drag_on_the_map_sets_the_cut_zone_and_keeps_the_map(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import gidpeaks
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [(base.series_label(scans), scans, 'gid')])
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    calls = []
    real = m.exp.gid

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(m.exp, 'gid', counted)
    m.select(scans)
    m.reduce()
    _settle(qapp, m)
    r0 = m.result
    assert r0 is not None and m.error is None and len(calls) == 1
    assert page.dragCombo.currentData() == 'qz' and page.selector is not None
    assert not page.selector.get_visible()                      # the default band: hidden, no edge to grab
    y = np.asarray(r0.products['y'], float)[:, 0]
    x = np.asarray(r0.products['x'], float)[0, :]
    xm = float(np.nanmean(x))
    lo, hi = float(np.nanmin(y)), float(np.nanmax(y))
    tol = 0.02 * (hi - lo)
    a, b = lo + 0.2 * (hi - lo), lo + 0.6 * (hi - lo)
    _drag(page.canMap, page.figMap.axes[0], (xm, a), (xm, b))  # a drag up the map: the cut's Qz band
    _settle(qapp, m)
    band = gidpeaks.parse_band(page.qzEdit.text())
    assert band is not None and abs(band[0] - a) < tol and abs(band[1] - b) < tol
    assert m.result.band == band and not m.result.band_default
    assert len(calls) == 1                                       # the map was kept: only the cut was made again
    assert m.result.gid is r0.gid
    assert page.selector.get_visible()                           # a typed band: shown, its edges resize it
    c, d = band[0] + 0.25 * (band[1] - band[0]), band[0] + 0.75 * (band[1] - band[0])
    _drag(page.canMap, page.figMap.axes[0], (xm, c), (xm, d))  # a drag inside the band: a new band, not a move
    _settle(qapp, m)
    inner = gidpeaks.parse_band(page.qzEdit.text())
    assert abs(inner[0] - c) < tol and abs(inner[1] - d) < tol
    e = inner[1] + 0.2 * (hi - lo)
    _drag(page.canMap, page.figMap.axes[0], (xm, inner[1]), (xm, e))    # its top edge dragged up: a resize
    _settle(qapp, m)
    grown = gidpeaks.parse_band(page.qzEdit.text())
    assert abs(grown[0] - inner[0]) < 2e-4 and abs(grown[1] - e) < tol
    page.dragCombo.setCurrentIndex(page.dragCombo.findData('qxy'))
    xl, xh = float(np.nanmin(x)), float(np.nanmax(x))
    _drag(page.canMap, page.figMap.axes[0], (xl + 0.3 * (xh - xl), float(np.nanmean(y))),
          (xl + 0.5 * (xh - xl), float(np.nanmean(y))))         # a drag across: the rod's Qxy band
    _settle(qapp, m)
    rband = gidpeaks.parse_band(page.qxyEdit.text())
    assert rband is not None and m.result.rod_band == rband and m.result.rod_default == ''
    assert gidpeaks.parse_band(page.qzEdit.text()) == grown     # the other band stays
    assert len(calls) == 1
    page.relax.setChecked(True)                                  # a map setting: the map is made again
    _settle(qapp, m)
    assert len(calls) == 2 and m.result.gid is not r0.gid
    page.close()
    assert recorder.exceptions == []


def test_a_click_a_band_off_the_map_and_a_double_click(qapp, recorder, tmp_path):
    from lss_core import gidpeaks
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ReducePage(m)
    page.show()
    _settle(qapp, m)
    y = np.asarray(m.result.products['y'], float)[:, 0]
    lo, hi = float(np.nanmin(y)), float(np.nanmax(y))
    xm = float(np.nanmean(np.asarray(m.result.products['x'], float)))
    ax = page.figMap.axes[0]
    page.span_selected('qz', lo + 0.1 * (hi - lo), lo + 0.1 * (hi - lo) + 1e-9)    # narrower than a row: a click
    assert page.qzEdit.text() == '' and not page.selector.get_visible()
    _drag(page.canMap, ax, (xm, lo + 0.4 * (hi - lo)), None)                       # a real click: nothing changes
    _settle(qapp, m)
    assert page.qzEdit.text() == '' and m.result.band_default and not page.selector.get_visible()
    page.span_selected('qz', lo - 1.0, lo + 0.5 * (hi - lo))                       # clamped to the map
    _settle(qapp, m)
    band = gidpeaks.parse_band(page.qzEdit.text())
    assert band[0] >= math.floor(lo * 1e4) / 1e4 - 1e-9 and m.result.band == band
    assert page.selector.get_visible()
    _drag(page.canMap, page.figMap.axes[0], (xm, band[0] + 0.5 * (band[1] - band[0])), None)   # a click inside
    _settle(qapp, m)
    assert gidpeaks.parse_band(page.qzEdit.text()) == band and page.selector.get_visible()    # shown again
    assert tuple(round(v, 4) for v in page.selector.extents) == tuple(round(v, 4) for v in band)
    ax = page.figMap.axes[0]
    _drag(page.canMap, ax, (xm, lo + 0.5 * (hi - lo)), None, dbl=True)             # a double-click: the default
    _settle(qapp, m)
    assert page.qzEdit.text() == '' and m.result.band_default and not page.selector.get_visible()
    page.close()
    assert recorder.exceptions == []


def test_the_toolbar_zoom_takes_the_drag(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    ax = page.figMap.axes[0]
    bar = page.canMap.toolbar
    bar.zoom()                                                   # the toolbar's zoom on: it holds the widget lock
    y = np.asarray(m.result.products['y'], float)[:, 0]
    x = np.asarray(m.result.products['x'], float)[0, :]
    ylo, yhi = float(np.nanmin(y)), float(np.nanmax(y))
    xlo, xhi = float(np.nanmin(x)), float(np.nanmax(x))
    p0 = (xlo + 0.3 * (xhi - xlo), ylo + 0.2 * (yhi - ylo))
    p1 = (xlo + 0.7 * (xhi - xlo), ylo + 0.6 * (yhi - ylo))
    page.canMap.draw()
    dx, dy = np.abs(ax.transData.transform(p1) - ax.transData.transform(p0))
    assert dx > 20 and dy > 20                                   # diagonal: the zoom's 5 px rule does not drop it
    ylim0 = ax.get_ylim()
    _drag(page.canMap, ax, p0, p1)
    _settle(qapp, m)
    assert ax.get_ylim() != ylim0                                # the drag zoomed
    assert ax.get_ylim()[0] == pytest.approx(p0[1], abs=0.02 * (yhi - ylo))
    assert page.qzEdit.text() == '' and m.result.band_default    # and set no band
    bar.zoom()
    page.close()
    assert recorder.exceptions == []


def test_the_map_keep(recorder, tmp_path):
    spec_a, _s = _set(tmp_path, 'a')
    exp = Experiment(spec_a)
    keep = G.MapKeep()
    k1 = G.map_key(exp, [2, 1], dict(response='beam', distance='calibrate', relax=False, qz_range='0:1'))
    assert k1 == G.map_key(exp, [1, 2], dict(response='beam', distance='calibrate', relax=False, qz_range='0:2'))
    assert k1 != G.map_key(exp, [1, 2], dict(response='fit', distance='calibrate', relax=False))
    a, b, c = object(), object(), object()
    keep.put(k1, a)
    keep.put(('k2',), b)
    assert keep.get(k1) is a
    keep.put(('k3',), c)                                         # at most two: the oldest goes
    assert keep.get(k1) is None and keep.get(('k3',)) is c
    keep.clear()
    assert keep.get(('k3',)) is None
    assert recorder.exceptions == []


def test_a_kept_map_is_never_handed_to_another_file(recorder, tmp_path, monkeypatch):
    spec_a, scans = _set(tmp_path, 'a')
    spec_b, scans_b = _set(tmp_path, 'b')
    assert scans_b == scans                                      # the same scan numbers in both files
    ea, eb = Experiment(spec_a), Experiment(spec_b)
    st = dict(G.DEFAULTS)
    assert G.map_key(ea, scans, st) != G.map_key(eb, scans, st)
    assert G.map_key(ea, scans, st) != G.map_key(Experiment(spec_a), scans, st)    # another opening of it too
    keep = G.MapKeep()
    late = ea.gid(list(scans), params=dict(response=st['response'], distance=st['distance']), axes='Q')
    keep.put(G.map_key(ea, scans, st), late)                     # a late put by a job of the file before
    calls = []
    real = eb.gid

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(eb, 'gid', counted)
    out = G.gid_job(eb, scans, st, keep=keep)
    assert calls == [1] and out.gid is not late and out.map_key == G.map_key(eb, scans, st)
    assert keep.get(G.map_key(eb, scans, st)) is out.gid
    assert recorder.exceptions == []
```

(`math`, `numpy as np` and `Experiment` are imported at the top of the file by Task 5.)

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -n 4 -p no:cacheprovider -k "drag or click or toolbar or keep or another_file"`
Expected: FAIL (`AttributeError: ... 'dragCombo'`, `... has no attribute 'MapKeep'`, `... 'map_key'`).

- [ ] **Step 3: The map kept**

In `expgui/gid.py`, above `GIDOut`:

```python
MAP_KEYS = ('response', 'distance', 'relax')     # the settings a map is made with; the bands and fits are not


def map_key(exp, scans, st):
    """The key of the map that ``scans`` of the open file ``exp`` with the settings ``st`` make: the file (its SPEC
    path and the Experiment's id, so a map of one file, or of an earlier opening of it, is never found for another),
    the scans (sorted) and MAP_KEYS."""
    return ((str(getattr(exp, 'specfile', '')), id(exp)), tuple(sorted(int(n) for n in scans))) + tuple(
        str(st.get(k)) for k in MAP_KEYS)


class MapKeep:
    """The last maps made (GIDResult), by map_key, at most ``size``: a band changed or dragged on the map reuses its
    map instead of making it again (2 to 30 s). Filled and read by gid_job in the worker thread, under one lock;
    the model only makes it and empties it (another file). GIDResult's products are kept read-only (ruling 14), so
    a kept map is shared safely. The key holds the file, so a late put by a job of the file before is never found
    for the new file."""

    def __init__(self, size=2):
        self.size = size
        self._lock = threading.Lock()
        self._maps = collections.OrderedDict()

    def get(self, key):
        with self._lock:
            res = self._maps.get(key)
            if res is not None:
                self._maps.move_to_end(key)
            return res

    def put(self, key, res):
        with self._lock:
            self._maps[key] = res
            self._maps.move_to_end(key)
            while len(self._maps) > self.size:
                self._maps.popitem(last=False)

    def clear(self):
        with self._lock:
            self._maps.clear()
```

(`import collections` and `import threading` at the top of the module.) `GIDOut` gains a last field
`map_key: tuple = ()` (after Task 5's `cut_rows` and `rod_rows`). In `gid_job`, the signature becomes
`def gid_job(exp, scans, st, progress=None, keep=None):` and its first call becomes:

```python
    key = map_key(exp, scans, st)
    res = keep.get(key) if keep is not None else None
    if res is None:
        res = exp.gid(list(scans), params=dict(response=st['response'], distance=st['distance']), axes='Q',
                      relax=relax, progress=progress)
        if keep is not None:
            keep.put(key, res)
```

and its `return GIDOut(...)` passes `map_key=key` last. In `GIDModel`:

```python
    def __init__(self, parent=None):
        super().__init__(parent)
        self.burns = []                   # the routed GID burns ('burn-gid'): Dynamics' list
        self.maps = MapKeep()             # the maps made, by map_key (Task 6b): a band change keeps its map

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does; its routed GID burns go to ``burns`` (Dynamics), not to the
        series a map is made of (ruling 9). The maps of the file before are dropped (and, by their key, never found
        for this file even if a job still running puts one after this)."""
        self.maps.clear()
        self.burns = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or []) if k == BURN]
        super().open(spec, out_dir, series, exp=exp)

    def job(self, exp, scans, settings, progress=None):
        return gid_job(exp, scans, settings, progress, keep=self.maps)
```

(`self.maps` is made once and never replaced, so the job's read of the attribute is of an object that does not
change; what is in it is read under its lock. The test doubles of Tasks 5 and 6 (`held(exp, scans, st,
progress=None, **kw)`) pass `keep=` through, so they need no change here.)

- [ ] **Step 4: The drag on the map**

In `ReducePage.__init__`, after the map card is added (`rv.addWidget(c1, 3)`), put the choice under it:

```python
        row = QHBoxLayout()
        row.addWidget(QLabel('Drag sets'))
        self.dragCombo = QComboBox()
        self.dragCombo.setObjectName('gidReduceDragComboBox')
        self.dragCombo.addItem('Qz band (the Qxy cut)', 'qz')
        self.dragCombo.addItem('Qxy band (the rod)', 'qxy')
        self.dragCombo.setToolTip('What a drag on the map sets: the Qz band summed into the Qxy cut (drag up or down) '
                                  'or the Qxy band summed into the rod (drag left or right). A drag anywhere, inside '
                                  'the band too, makes a new band; drag a shown band\'s edge to resize it. A drag '
                                  'narrower than one row of the map is a click and changes nothing; a double-click '
                                  'on the map clears the band (its default again). With the toolbar\'s zoom or pan '
                                  'on, a drag zooms or pans instead')
        row.addWidget(self.dragCombo)
        row.addStretch(1)
        rv.addLayout(row)
        self.selector = None
        self._dbl = None
```

with, among the connections, `self.dragCombo.currentIndexChanged.connect(self.draw_map)` and, once,
`self._dbl = self.canMap.mpl_connect('button_press_event', self.map_double_clicked)`. In `draw_map`, replace the
four band lines (`for v in r.band: ...`, `for v in r.rod_band: ...`) with:

```python
        which = self.dragCombo.currentData()
        if which == 'qz':
            ax.axvspan(r.rod_band[0], r.rod_band[1], color='C1', alpha=0.15, lw=0)     # the other band: a shade
            for v in r.band:
                ax.axhline(v, color='w', ls=':', lw=0.8)                                 # the band being set
        else:
            ax.axhspan(r.band[0], r.band[1], color='w', alpha=0.2, lw=0)
            for v in r.rod_band:
                ax.axvline(v, color='C1', ls=':', lw=0.8)
        self.make_selector(ax, which)
```

and `self.selector = None` before the early `return` of the no-result branch. Add the methods:

```python
    def make_selector(self, ax, which):
        """The band being set as a SpanSelector on the map's axes (made again with the axes: draw_map clears the
        figure). drag_from_anywhere=False: a drag inside the band makes a new band, only its edges resize it."""
        from matplotlib.widgets import SpanSelector
        props = dict(facecolor='w', alpha=0.25) if which == 'qz' else dict(facecolor='C1', alpha=0.25)
        self.selector = SpanSelector(ax, lambda lo, hi, w=which: self.span_selected(w, lo, hi),
                                     'vertical' if which == 'qz' else 'horizontal', useblit=False, props=props,
                                     interactive=True, drag_from_anywhere=False, button=1)
        self.show_band()

    def show_band(self):
        """The selector shows the band being set; hidden while that band is its default (the field empty), so that
        no hidden edge is grabbed and a press anywhere starts a new band (draw_map's dotted lines still mark it)."""
        r, s = self.model.result, self.selector
        if r is None or s is None:
            return
        qz = self.dragCombo.currentData() == 'qz'
        band = r.band if qz else r.rod_band
        default = r.band_default if qz else r.rod_default != ''
        s.extents = (float(band[0]), float(band[1]))
        s.set_visible(not default)
        self.canMap.draw_idle()

    def _grid_step(self, which):
        """The map's row (Qz) or column (Qxy) spacing, the narrowest band a drag can set."""
        p = self.model.result.products
        v = np.asarray(p['y'], float)[:, 0] if which == 'qz' else np.asarray(p['x'], float)[0, :]
        d = np.abs(np.diff(v[np.isfinite(v)]))
        return float(np.nanmin(d[d > 0])) if np.any(d > 0) else 0.0

    def span_selected(self, which, lo, hi):
        """A drag ended: the band (clamped to the map) into its field, and reduced as if typed. Narrower than one
        row or column of the map: a click (the selector also calls this with a zero span on a click, and has hidden
        itself), so nothing changes and the band on show is shown again."""
        from lss_core import gidpeaks
        r = self.model.result
        if r is None:
            return
        lo, hi = sorted((float(lo), float(hi)))
        if hi - lo < self._grid_step(which):
            self.show_band()
            return
        p = r.products
        v = np.asarray(p['y'], float)[:, 0] if which == 'qz' else np.asarray(p['x'], float)[0, :]
        mlo, mhi = gidpeaks.band_of(v)
        lo, hi = max(lo, mlo), min(hi, mhi)
        if not hi > lo:
            self.show_band()
            return
        (self.qzEdit if which == 'qz' else self.qxyEdit).setText(gidpeaks.band_text((lo, hi)))
        self.bands_typed()

    def map_double_clicked(self, event):
        """A double-click on the map: the band being set goes back to its default (its field cleared)."""
        if not event.dblclick or event.inaxes is None or self.model.result is None:
            return
        (self.qzEdit if self.dragCombo.currentData() == 'qz' else self.qxyEdit).setText('')
        self.bands_typed()
```

(The `lambda` here is a matplotlib callback, not a slot connected to a worker's signal, so the `@pyqtSlot` rule does
not apply. `SpanSelector` ignores an event while another widget, the toolbar's zoom or pan, holds
`canvas.widgetlock`. Behaviour probed with matplotlib 3.11.2 for this plan, a hidden selector at the default band
and a shown one at (0.2, 0.6): a drag from 0.2 to 0.7 on the hidden one gives (0.2, 0.7); a drag from 0.3 to 0.5
inside the shown one gives (0.3, 0.5), a new band; a press on its edge 0.6 dragged to 0.8 gives (0.2, 0.8); a click,
on either, calls `onselect` with a zero span and hides the selector; a double-click's press and release does the
same; with the toolbar's zoom on, a diagonal drag of 186 px each way zooms to the dragged box and `onselect` is not
called. The zoom drops a drag whose motion events carry no `buttons` (`drag_zoom` cancels it), hence `_drag`'s
`buttons`.)

- [ ] **Step 5: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py tests/test_expgui_window.py -q -n 4 -p no:cacheprovider`
Expected: PASS, Tasks 5 and 6's tests included (their `held` doubles take `**kw`, so `keep=` reaches the real
`gid_job`).

- [ ] **Step 6: Trail and commit**

`docs/MANUAL_NOTES.md`, under "Experiment layout, GID", after Task 6's line: "The cut zone with the mouse (#399
part 3; the owner, 2026-12-12): under the map, Drag sets chooses the Qz band of the Qxy cut (drag up or down) or the
Qxy band of the rod (drag left or right). A drag anywhere on the map, inside the band too, makes a new band; drag a
shown band's edge to resize it (a band at its default is not shown as a selection, only as dotted lines). A
double-click on the map clears the band, so its default comes back. The band goes into its field and the cut is made
again; the map is not made again (it is kept while only the bands change, for the file on show only). Caveat: a drag
narrower than one row of the map is taken as a click and changes nothing, and with the toolbar's zoom or pan on, a
drag zooms or pans."

```bash
git add expgui/gid.py tests/test_expgui_gid.py docs/MANUAL_NOTES.md
git commit -m "Experiment layout, GID: the cut zone dragged on the map; the map kept while only the bands change (#399 part 3)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Dynamics: a GID burn's peaks against time and the burn test

**Files:**
- Modify: `expgui/gid.py` (the page, `PAGES`), `tests/test_expgui_gid.py` (append), `expgui/layout.py` (the GID
  dynamics cell's texts: add "Experiment layout, GID › Dynamics"), `tests/test_ngui_experiments.py` (one wait,
  Step 3b), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: `GIDModel.burns`, `savedOf`; `dynamicstab.DynamicsTab` (`usePushButton`, `runRequested`,
  `exportRequested`, `shape()`, `show_result`, `clear`); `Experiment.dynamics`, `Experiment.burn`,
  `burn.DEFAULT_ESTIMATOR`, `burn.script`, `burn.plot`, `dynamics.recipe`, `live.item_for`, `live.parse`.
- Produces: `DynOut` (with `burn_kw`), `burn_beam(exp, scan)`, `dynamics_job(exp, scans, kw)`, `DynamicsPage`
  (objectName `gidDynamicsPage`; `combo`, `tab`, `summary`, `status`, `result`, `running`, `pending`, `notice`,
  `extra`, `kwargs()`, `scans()`, `run()`, `on_show`, `refill()`, `choose_series(scans)`, `save(out)`,
  `export_to(stem)`), `PAGES['dynamics']`. Also consumes `Experiment.beam_width`, `Experiment.beam_height`,
  `lss_core.errors.script_kw`, `errors.DEFAULT`, `live.remake`.

- [ ] **Step 1: Append the failing tests**

Append to `tests/test_expgui_gid.py`:

```python
def _gburn(tmp_path):
    return synth.make_gid_burn_dataset(tmp_path / 'gb')


def _burn_model(spec, out):
    m = G.GIDModel()
    m.open(spec, out, [('S# 1', [1], 'burn-gid')])
    return m


def test_dynamics_equals_the_core_and_saves_once(qapp, recorder, tmp_path):
    from lss_core import burn
    from lss_core import errors as errmod
    from lss_core.fitcore import peaks
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    assert page.combo.currentData() == [1] and page.tab.usePushButton.text() == 'Run'
    page.run()
    _settle(qapp, page)
    out = page.result
    assert out is not None and out.run_error is None and out.burn_error is None
    exp = Experiment(spec)
    want = exp.dynamics([1], fit=peaks.FitOptions(shape=page.tab.shape()), dose='photons')
    assert len(out.run.tracks) == len(want.tracks) >= 1
    for a, b in zip(out.run.tracks, want.tracks):
        assert np.allclose(a.centre, b.centre, rtol=1e-6, equal_nan=True)
        assert np.allclose(a.value('d')[0], b.value('d')[0], rtol=1e-6, equal_nan=True)
    beam = G.burn_beam(exp, 1)                                 # the window's automatic beam size (or None)
    assert out.burn_kw == dict(estimator=burn.DEFAULT_ESTIMATOR, **({} if beam is None else dict(beam_mm=beam)))
    assert out.burn.summary() == exp.burn(1, **out.burn_kw).summary()
    assert page.summary.text() == out.burn.summary()
    wb = workbook.Workbook(m.workbook_path())
    others, burns = wb.results('other'), wb.results('burn test')
    assert len(others) == 2 * len(want.tracks) and len(burns) == 1
    assert all('run = exp.dynamics([1]' in r['recipe'] for r in others)
    rec = burns[0]['recipe']
    assert rec.startswith("burn = exp.burn(1, estimator='separated'")
    assert errmod.script_kw(errmod.DEFAULT) in rec             # the errors the page's burn ran with, said
    call, again, used, _pts = live.remake(rec, [1], Experiment(spec))     # remade from the saved recipe:
    kind, its = live.item_for(call, again, used)
    assert again.summary() == out.burn.summary()
    assert str(wb.find_content(workbook.content_key(kind, **its[0]))) == str(burns[0]['id'])   # not stale
    page.run()                                                 # the same again: not saved twice
    _settle(qapp, page)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('other')) == len(others) and len(wb.results('burn test')) == 1
    page.close()
    assert recorder.exceptions == []


def test_the_tree_puts_a_gid_burn_on_dynamics(qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QTreeWidgetItem
    from expgui import window as W
    spec = _gburn(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert [b['scans'] for b in w.models['gid'].burns] == [[1]]       # routed 'burn-gid' (Task 3)
        it = QTreeWidgetItem(['S# 1 · burn-gid'])
        it.setData(0, W.CELL_ROLE, ('gid', 'dynamics'))
        it.setData(0, W.CELL_ROLE + 1, [1])
        w.real = True
        w.tree_clicked(it)
        page = w.pages[('gid', 'dynamics')]
        _settle(qapp, page)
        assert page.combo.currentData() == [1] and page.result is not None and page.result.run is not None
        res = page.result
        w.models['gid'].seriesChanged.emit()                   # the model's series again: the burn stays
        assert page.combo.currentData() == [1] and page.result is res
    finally:
        base.wait_workers()
        w.close()
    assert recorder.exceptions == []


def test_refill_keeps_the_burn_and_the_series_added(qapp, recorder, tmp_path):
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    _settle(qapp, page)
    res = page.result
    assert res is not None
    page.extra.append(('S# 9', [9]))                           # as choose_series adds a series (without its run)
    m.seriesChanged.emit()                                     # e.g. another series put on show elsewhere
    labels = [page.combo.itemText(k) for k in range(page.combo.count())]
    assert labels == ['S# 1', 'S# 9', 'The series on show']
    assert page.combo.currentData() == [1] and page.result is res          # what is picked did not change
    other, _scans = _set(tmp_path)
    m.open(other, str(tmp_path / 'out2'), [])                  # another file: its burns only, the result goes
    assert [page.combo.itemText(k) for k in range(page.combo.count())] == ['The series on show']
    assert page.result is None
    page.close()
    assert recorder.exceptions == []


def test_a_burn_of_a_file_closed_meanwhile_is_dropped(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(G, 'dynamics_job', slow)
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    assert page.running
    other, _scans = _set(tmp_path)
    m.open(other, str(tmp_path / 'out2'), [])                 # another file while it runs
    gate.set()
    _settle(qapp, page)
    assert page.result is None and not page.running
    assert not os.path.exists(workbook.path_for(spec, str(tmp_path / 'out')))
    page.close()
    assert recorder.exceptions == []


def test_a_run_landing_after_another_series_was_picked_is_saved_not_drawn(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(G, 'dynamics_job', slow)
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    page.combo.setCurrentIndex(page.combo.count() - 1)        # 'The series on show' (none): picked meanwhile
    gate.set()
    _settle(qapp, page)
    assert page.result is None and 'saved' in page.notice and 'not drawn' in page.notice
    assert workbook.Workbook(m.workbook_path()).results('burn test')
    page.close()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -n 4 -p no:cacheprovider -k "dynamics or burn or run_landing"`
Expected: FAIL, `AttributeError: module 'expgui.gid' has no attribute 'DynamicsPage'`.

- [ ] **Step 3: Write the page**

In `expgui/gid.py`, before `PAGES`:

```python
# ---------------------------------------------------------------- Dynamics
@dataclasses.dataclass
class DynOut:
    """A Dynamics run: the series' peaks against time and the burn test of its first scan, each with its own error
    (one failing does not hide the other)."""
    scans: list
    kw: dict
    run: object = None            # lss_core.dynamics.DynamicsResult (Experiment.dynamics)
    run_error: object = None
    burn: object = None           # lss_core.burn.BurnResult (Experiment.burn) of scans[0]
    burn_error: object = None
    burn_kw: dict = None          # the keywords the burn test ran with: kw['burn'] and the beam size found


def burn_beam(exp, scan):
    """(width, height) in mm of the beam for a burn's dose per mm², as the main window's burnBeam finds it when no
    size is typed: exp.beam_width() (the S1 horizontal slit scans, else the owner's 1 mm) and
    exp.beam_height(near=scan); None when the height is not known (the burn is analysed all the same, the dose in
    photons, as in the window). lss_core calls only; run in the page's worker."""
    try:
        width = exp.beam_width().width_mm
        height = exp.beam_height(near=int(scan)).height_mm
    except (ValueError, KeyError, OSError):
        return None
    if width is None or height is None or not width > 0 or not height > 0:
        return None
    return (float(width), float(height))


def dynamics_job(exp, scans, kw):
    """``Experiment.dynamics(scans, fit=..., dose=...)`` and ``Experiment.burn(scans[0], **kw['burn'])`` with the
    beam size the window would pass (``burn_beam``, ``beam_mm`` where known), in the page's worker thread (only the
    arguments are read); each one's exception kept in its place."""
    out = DynOut(list(scans), kw)
    try:
        out.run = exp.dynamics(list(scans), fit=kw['fit'], dose=kw['dose'])
    except Exception as e:                 # noqa: BLE001 (kept and said; the burn test still runs)
        out.run_error = e
    try:
        bkw = dict(kw['burn'])
        beam = burn_beam(exp, scans[0])
        if beam is not None:
            bkw['beam_mm'] = beam
        out.burn_kw = bkw
        out.burn = exp.burn(int(scans[0]), **bkw)
    except Exception as e:                 # noqa: BLE001 (kept and said)
        out.burn_error = e
    return out


class DynamicsPage(QWidget):
    """GID › Dynamics: a GID burn's peaks against time (Experiment.dynamics: lss_core.dynamics.run, as the main
    window's Dynamics tab runs it for GID frames, drawn by that same tab) and the burn test of its first scan
    (Experiment.burn with its defaults: the existing verdict), saved once per series and settings with their recipes
    (kind 'other' and 'burn test')."""

    def __init__(self, model):
        super().__init__()
        from dynamicstab import DynamicsTab
        self.model = model
        self.setObjectName('gidDynamicsPage')
        self.history = None
        self.result = None
        self.error = None
        self.running = False
        self.pending = False              # Run asked for while one runs: run again, with what is on show, after it
        self.notice = ''                  # a run landed that is not of what is on show: saved, not drawn
        self.saved_keys = {}
        self.last_saved = None
        self.extra = []                   # (label, scans) choose_series added, kept while the file is the same
        self._file = None                 # the Experiment the combo was filled for
        self._picked = None               # (Experiment, scans) of the series the result drawn is of
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Dynamics', 'A GID burn\'s peaks against time (Experiment.dynamics) and the '
                                 'burn test\'s verdict (Experiment.burn)')
        box = QGroupBox('Input')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('gidDynamicsComboBox')
        self.combo.setToolTip('The GID burn scans of the open file (an ascan ih with the Pilatus above 2° Det_Th, '
                              'routed "burn-gid"), then the series on show on the other GID pages')
        f.addRow('Series', self.combo)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('gidDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip('The burn test\'s summary of the first scan of the series (BurnResult.summary, the '
                                'main window\'s words; threshold 5 %, 95 % confidence)')
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('gidDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.tab = DynamicsTab(self)
        self.tab.usePushButton.setText('Run')
        self.tab.usePushButton.setToolTip('Follow the peaks of the series frame by frame (lss_core.dynamics.run on '
                                          'its GID frames: each frame\'s line cut per Monc, the peaks of the mean '
                                          'profile followed, the dose in photons) and test the first scan for a '
                                          'change in time (Experiment.burn)')
        self.tab.runRequested = self.run
        self.tab.exportRequested = self.export
        rv.addWidget(self.tab, 3)
        c, self.fig, self.can = figure_card('Burn: the peak against time, the models\' fits', height=240)
        c.setObjectName('gidDynamicsBurnCard')
        c.setToolTip('The burn test of the first scan: the peak\'s intensity, centre and width against time with the '
                     'trend models fitted (lss_core.burn.plot)')
        rv.addWidget(c, 2)
        h.addWidget(right, 1)
        self.combo.currentIndexChanged.connect(self.series_picked)
        model.seriesChanged.connect(self.refill)
        self.refill()

    def _index_of(self, scans):
        """The combo's row whose scans are ``scans`` (None: 'The series on show'), -1 when none is."""
        for k in range(self.combo.count()):
            d = self.combo.itemData(k)
            if (d is None and scans is None) or (d is not None and scans is not None and list(d) == list(scans)):
                return k
        return -1

    def refill(self):
        """The combo again after the model's series changed (seriesChanged fires on every select and open): the
        file's GID burns, the series choose_series added (dropped with another file), then 'The series on show'.
        What is picked stays picked, and the result drawn stays, unless the series it is of really changed:
        another file, or 'The series on show' picked and now another series (the pre-flight scan, P13)."""
        m = self.model
        if self._file is not m.exp:
            self._file, self.extra = m.exp, []
        cur = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for label, scans in [(s['label'], list(s['scans'])) for s in m.burns] + list(self.extra):
            if self._index_of(scans) < 0:
                self.combo.addItem(label, list(scans))
        self.combo.addItem('The series on show', None)
        k = self._index_of(cur) if cur is not None else -1
        self.combo.setCurrentIndex(k if k >= 0 else self.combo.count() - 1)
        self.combo.blockSignals(False)
        if self._picked != (m.exp, self.scans()):
            self.series_picked()

    def series_picked(self, *_a):
        """Another series here (or another file): the result drawn goes; a run in flight lands saved, not drawn."""
        self._picked = (self.model.exp, self.scans())
        self.result, self.error, self.notice = None, None, ''
        self.draw()

    def choose_series(self, scans):
        """Put ``scans`` on show here and run (the window's tree: a burn chosen in the Data dock); a series not in
        the list is added to it, and kept there by ``refill`` while the file is the same."""
        k = self._index_of(list(scans))
        if k < 0:
            self.extra.append((series_label(scans), list(scans)))
            self.combo.blockSignals(True)
            self.combo.insertItem(self.combo.count() - 1, series_label(scans), list(scans))
            self.combo.blockSignals(False)
            k = self._index_of(list(scans))
        if k != self.combo.currentIndex():
            self.combo.setCurrentIndex(k)
        else:
            self.series_picked()
        self.run()

    def scans(self):
        d = self.combo.currentData()
        return list(d) if d else list(self.model.scans)

    def kwargs(self):
        """The run's keywords: the tab's peak shape, the dose in photons (as the window), the burn test's estimator."""
        from lss_core import burn
        from lss_core.fitcore import peaks
        return dict(fit=peaks.FitOptions(shape=self.tab.shape()), dose='photons',
                    burn=dict(estimator=burn.DEFAULT_ESTIMATOR))

    def on_show(self, scans, kw):
        return list(scans) == self.scans() and kw == self.kwargs()

    def run(self):
        """Run the series here with the settings on show; while one runs, run again once it lands (``pending``)."""
        m = self.model
        scans = self.scans()
        if m.exp is None or not scans:
            self.status.setText('Choose a series: a GID burn, or a series on show')
            return
        kw = self.kwargs()
        if self.running:
            self.pending = True
            self.status.setText('%s waits for the run in flight' % series_label(scans))
            return
        self.running, self.pending, self.notice = True, False, ''
        self.status.setText('Following the peaks of %s…' % series_label(scans))
        exp = m.exp
        w = Worker(lambda: dynamics_job(exp, scans, kw))
        w.exp, w.scans, w.kw = exp, scans, kw
        w.done.connect(self._done)          # a slot, not a lambda: the page may go first
        w.start()

    @pyqtSlot(object)
    def _done(self, out):
        """A run landed. Of another file: dropped. Of another series or settings than those on show: saved (its items
        are right with their own recipes) but not drawn, and said. Then a Run asked for meanwhile runs."""
        w = self.sender()
        self.running = False
        if w is None or w.exp is not self.model.exp:           # another file meanwhile: dropped
            self.pending = False
            self.draw()
            return
        shown = self.on_show(w.scans, w.kw)
        failed = isinstance(out, Exception)
        err, rid = (out if failed else None), None
        if not failed:
            try:
                rid = self.save(out)
            except Exception as e:                 # noqa: BLE001 (said on the page)
                err = e
        if shown:
            self.result, self.error, self.last_saved = (None if failed else out), err, rid
        elif not failed and err is None:
            self.notice = ('The run of %s landed after another series or settings were put on show: saved %s, not '
                           'drawn' % (series_label(w.scans), rid))
        else:
            self.notice = 'The run of %s failed: %s' % (series_label(w.scans), err)
        if self.pending:
            self.pending = False
            self.run()
        self.draw()

    def save(self, out):
        """The run ``out`` into the workbook in the output folder, once per series and settings: its peaks' items
        (kind 'other', lss_core.dynamics.workbook_items via live.item_for) and the burn test ('burn test'), each with
        its recipe; the window marks the Data dock's rows of the scans (``savedOf``). Returns the first id."""
        from lss_core import burn, dynamics, live, workbook
        from lss_core import errors as errmod
        rrec = dynamics.recipe(out.scans, fit=out.kw['fit'], dose=out.kw['dose'])
        key = (tuple(out.scans), rrec)
        if key in self.saved_keys:
            return self.saved_keys[key]
        todo = []
        if out.run is not None:
            kind, its = live.item_for(live.parse(rrec), out.run, out.scans)
            todo += [(kind, it, rrec) for it in its]
        if out.burn is not None:
            # the errors keyword always written: live.remake reads a burn recipe without one as errors='legacy'
            # (live.ERRORS_METHODS), and the page's burn ran with errors.DEFAULT (the pre-flight scan, P10)
            brec = burn.script(out.scans[0], out.burn_kw or out.kw['burn'], choices=out.burn.choices(),
                               extra=errmod.script_kw(errmod.DEFAULT))
            kind, its = live.item_for(live.parse(brec), out.burn, [out.scans[0]])
            todo += [(kind, it, brec) for it in its]
        if not todo:
            return None
        wb = workbook.Workbook(self.model.workbook_path())
        first, added = None, False
        for kind, it, rec in todo:
            same = wb.find_content(workbook.content_key(kind, **it))
            rid = same if same is not None else wb.add_result(kind, recipe=rec, origin='auto', **it)
            added = added or same is None
            first = first or rid
        if added:
            wb.save()
        self.saved_keys[key] = first
        self.model.savedOf.emit(str(first), list(out.scans))
        return first

    def export(self):
        r = self.result
        if r is None or r.run is None:
            self.status.setText('Run first: there is nothing to export')
            return
        stem = QFileDialog.getSaveFileName(self, 'Export the run (the name gets _dynamics.txt)',
                                           self.model.out_dir or '')[0]
        if stem:
            self.export_to(stem)

    def export_to(self, stem):
        """The run as the window's Dynamics Export writes it (DynamicsResult.save: ``<stem>_dynamics.txt``)."""
        try:
            path = self.result.run.save(stem)
        except (AttributeError, OSError) as e:
            self.status.setText('Not exported: %s' % e)
            return None
        self.status.setText('Exported %s' % os.path.basename(path))
        return path

    def draw(self):
        from lss_core import burn
        self.fig.clf()
        r = self.result
        if r is None:
            text = (str(self.error) if self.error is not None else 'Running…' if self.running else
                    self.notice or 'Choose a series and Run')
            self.summary.setText('')
            self.status.setText(text)
            self.tab.clear(text)
            message_on(self.fig.add_subplot(111), text)
        else:
            if r.run is not None:
                self.tab.show_result(r.run)
            else:
                self.tab.clear('The peaks could not be followed: %s' % r.run_error)
            if r.burn is not None:
                burn.plot(r.burn, self.fig, title='S# %d · GID burn' % r.burn.scan)
                self.summary.setText(r.burn.summary())
            else:
                self.summary.setText('')
                message_on(self.fig.add_subplot(111), 'The burn test failed: %s' % r.burn_error)
            self.status.setText('Running…' if self.running else 'Not saved: %s' % self.error
                                if self.error is not None else 'saved %s' % self.last_saved if self.last_saved else '')
        self.can.draw_idle()
```

and make `PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage}`. Check the window's tree hook
needs nothing more: `grep -n "choose_series" expgui/window.py` (part 2 made it generic: a page with `choose_series`
gets the burns routed to it).

- [ ] **Step 3b: The NX routing test waits for the run its click starts**

`tests/test_ngui_experiments.py::test_the_nx_file_is_routed_by_the_scan_identification` clicks NX's burn S# 14 in
the tree (`w.tree_clicked(top[...].child(2))`). With this task that click puts the burn on GID › Dynamics and runs
it in a worker (`choose_series`); the test copies only the SPEC file, so the run fails inside its job (no frames)
and is said on the page, but the worker must not outlive the test (`conftest.free_windows` does not wait for
expgui workers). Add one line, `base.wait_workers()`, in its `finally:` before `w.close()`, and
`from expgui import base` at the top of the file. No assertion changes; this is the second of the two edits the
Global Constraints allow in that file (Task 8 makes the other).

- [ ] **Step 4: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py tests/test_gui_dynamics.py tests/test_expgui_window.py tests/test_ngui_experiments.py -q -n 4 -p no:cacheprovider`
Expected: PASS.

- [ ] **Step 5: Trail and commit**

`docs/MANUAL_NOTES.md`: "Dynamics (#399 part 3): Series (the file's GID burns, then the series on show), Run (the
peaks followed frame by frame with the Dynamics tab's views; the burn test of the first scan beside, its verdict as
the burn dialog's). Each run is saved once with its recipes (`run = exp.dynamics(...)`, `burn = exp.burn(...)`)."
No OUTPUT_DECISIONS row (the same numbers as Dynamics and the burn test, nothing new).

```bash
git add expgui/gid.py expgui/layout.py tests/test_expgui_gid.py tests/test_ngui_experiments.py docs/MANUAL_NOTES.md
git commit -m "Experiment layout, GID: Dynamics (peaks against time, the burn test), saved with recipes (#399 part 3)

tests/test_ngui_experiments.py: the NX routing test now waits for the Dynamics run its tree click starts
(base.wait_workers before close); no assertion changed.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Compare: saved cuts overlaid with a linear ratio, peak positions against the sample position

**Files:**
- Modify: `expgui/gid.py` (the page, `PAGES`), `tests/test_expgui_gid.py` (append), `expgui/layout.py` (the GID
  compare cell's texts), `tests/test_ngui_experiments.py` (`test_reduce_on_arrival_fills_the_history`, about line
  123: a deliberate "as coded" change, Step 3b), `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: `base.ComparePage` (`item_axes`, `build_more`, `read_more`, `draw_more`, `cards`, `entries`, `columns`,
  `not_ratioed`, `ratios`, `refresh`, `list`), `base.item_columns`, `compare.peak_positions`, `gidpeaks.axis_d`.
- Produces: `ComparePage` (objectName `gidComparePage`; `peaks`, `peakNote`, `direction(row)`, `positions()`),
  `PAGES['compare']`.

- [ ] **Step 1: Append the failing test**

```python
def test_compare_overlays_cuts_and_rods_apart_and_draws_peak_positions(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    m.change(qz_range='0:0.3', qxy_range='1.3:1.4')           # another cut and another rod (the map is the same)
    _settle(qapp, m)
    page = G.ComparePage(m)
    page.refresh()
    assert len(page.entries) == 4                              # two Qxy cuts, two rods
    axes = sorted(page.columns.values())
    assert axes == [('Qxy', 'I'), ('Qxy', 'I'), ('Qz', 'I'), ('Qz', 'I')]
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked)
    page.ratioCheck.setChecked(True)
    ratios = page.ratios()
    assert len(ratios) == 1 and len(page.not_ratioed) == 2     # a rod is never divided by a cut
    pts = [p for p in page.peaks if p['rid'] in {e.rid for e in page.shown()}]
    fitted = [f for f in workbook.Workbook(m.workbook_path()).fits() if int(f.get('peak') or 0) >= 1]
    assert len(pts) == len(fitted) >= 1                        # every fitted peak is a Qxy cut's; failed rows are none
    assert 'first scan' in page.peakNote.text() or 'peaks of' in page.peakNote.text()
    page.close()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it to see it fail**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -n 4 -p no:cacheprovider -k compare`
Expected: FAIL, `AttributeError: module 'expgui.gid' has no attribute 'ComparePage'`.

- [ ] **Step 3: Write the page**

In `expgui/gid.py`, before `PAGES`:

```python
# ---------------------------------------------------------------- Compare
class ComparePage(base.ComparePage):
    """GID › Compare: the workbook's saved GID cuts ('gid cut', made here or by the main window's cuts), ticked to
    overlay, with a linear ratio to the first ticked (base.ComparePage); Qxy cuts and Qz rods are told apart by the
    direction each was saved with, so a rod is never divided by a cut. Below, each fitted peak of the ticked cuts
    (the Fits sheet, compare.peak_positions) against the sample position of its first scan, d on the right."""

    def __init__(self, model):
        self.peaks = []                   # compare.peak_positions of the workbook, at each refresh
        super().__init__(model, 'gid cut', label=None, x_label='Qxy (1/Å)', ratio='linear', prefix='gid',
                         title='GID · Compare')

    @staticmethod
    def direction(row):
        """The direction a saved cut was made in ('Q H', 'Q V', …), from its saved settings; '' when none."""
        import json
        try:
            st = json.loads(row.get('settings') or '{}')
        except (TypeError, ValueError):
            st = {}
        return str(st.get('direction') or '') if isinstance(st, dict) else ''

    def item_axes(self, row):
        d = self.direction(row).split()
        if d and d[-1].upper().startswith('V'):
            return ('Qz', 'I')
        if d and d[-1].upper().startswith('H'):
            return ('Qxy', 'I')
        return base.item_columns(row)

    def build_more(self):
        c2, self.figK, self.canK = figure_card('Each fitted peak against the sample position', height=200)
        c2.setObjectName('gidComparePeaksCard')
        c2.setToolTip('The fitted peaks of the ticked cuts (the workbook\'s Fits sheet) ± their total σ (the fit\'s '
                      'and the S4–detector distance\'s in quadrature where saved), against Sample_X of each cut\'s '
                      'first scan (the SPEC header); d = 2π / centre on the right axis (lss_core.gidpeaks)')
        self.cards.addWidget(c2, 1)
        self.peakNote = QLabel('')
        self.peakNote.setObjectName('gidComparePeakNoteLabel')
        self.peakNote.setWordWrap(True)
        self.cards.addWidget(self.peakNote)

    def positions(self):
        """{scan: Sample_X} of the open file (the header parameter), where it is a number."""
        m = self.model
        out = {}
        if m.exp is None:
            return out
        for n, s in m.exp.scans.items():
            v = s.parameters.get('Sample_X')
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[int(n)] = float(v)
        return out

    def read_more(self, wb):
        from lss_core import compare
        self.peaks = compare.peak_positions(wb, positions=self.positions())

    def draw_more(self, shown):
        from lss_core import gidpeaks
        from views.plot import SCAN_COLOURS
        self.figK.clf()
        ax = self.figK.add_subplot(111)
        ids = {e.rid for e in shown}
        pts = [p for p in self.peaks if p['rid'] in ids and np.isfinite(p['centre'])]
        note = ''
        if not shown:
            message_on(ax, 'No curve ticked')
        elif not pts:
            message_on(ax, 'No ticked cut was saved with a peak fit')
        else:
            by_sx = all(p['sx'] is not None for p in pts)
            for p in pts:
                x = p['sx'] if by_sx else (p['scans'][0] if p['scans'] else np.nan)
                ax.errorbar([x], [p['centre']], [p['sigma']] if np.isfinite(p['sigma']) else None, fmt='o', ms=4,
                            color=SCAN_COLOURS[(p['peak'] - 1) % len(SCAN_COLOURS)])
            ax.set_xlabel('Sample_X (header)' if by_sx else 'first scan')
            ax.set_ylabel('centre Qxy (1/Å)')
            ax.secondary_yaxis('right', functions=(gidpeaks.axis_d, gidpeaks.axis_d)).set_ylabel('d (Å)')
            note = ('%d peaks of %d ticked cuts; colour: the peak\'s number within its fit' % (len(pts), len(ids)) +
                    ('' if by_sx else '; against the first scan: a cut\'s scan has no Sample_X in the header'))
        self.peakNote.setText(note)
        self.canK.draw_idle()
```

and make `PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}`.

- [ ] **Step 3b: The simulated history test follows a page that still keeps a history (rule 1, "as coded")**

`tests/test_ngui_experiments.py::test_reduce_on_arrival_fills_the_history` reads
`w.pages[('gid', 'compare')].history` (about line 123), the simulated history list of a mock page. With this task
GID › Compare is a `base.ComparePage`, whose `history` is None (the window's `load_session` and `add_history` already
skip a None history), so the test would raise AttributeError. It characterises the mock pages' simulated history,
which GISAXS (the last experiment to become functional, part 5) still has. Change it deliberately to GISAXS, and pin
the new fact about GID. In that test, replace

```python
        hist = w.pages[('gid', 'compare')].history          # a mock page (Reflectivity's is functional, #399)
```

with

```python
        assert w.pages[('gid', 'compare')].history is None   # GID's Compare is functional (#399 part 3)
        hist = w.pages[('gisaxs', 'compare')].history       # a mock page keeps the simulated history
```

and, further down, `s['exp'] == 'gid'` with `s['exp'] == 'gisaxs'` (in the count of `n`), `s['exp'] != 'gid'` with
`s['exp'] != 'gisaxs'` (the `while` over `w.simulate_new()`, whose kinds include 'gisaxs') and `'GID' in
w.banner.text()` with `'GISAXS' in w.banner.text()`. Nothing else in the test changes: the same history count, the
newest first, the banner and the auto switch, now on GISAXS. The demo session has a GISAXS series (`S# 31`), so `n`
is 1 at first. Say the change in the commit (rule 1).

- [ ] **Step 4: Run the tests**

Run: `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py tests/test_expgui_base.py tests/test_expgui_window.py tests/test_expgui_align.py tests/test_expgui_fluo.py tests/test_expgui_refl.py tests/test_expgui_atlas.py tests/test_ngui_experiments.py -q -n 4 -p no:cacheprovider`
Expected: PASS.

- [ ] **Step 5: Trail and commit**

`docs/MANUAL_NOTES.md`: "Compare (#399 part 3): every saved GID cut of the file's workbook, ticked to overlay, with
a linear ratio to the first ticked (Qxy cuts and Qz rods never divided by each other); each fitted peak of the
ticked cuts against Sample_X (the first scan otherwise), d on the right axis." No OUTPUT_DECISIONS row.

```bash
git add expgui/gid.py expgui/layout.py tests/test_expgui_gid.py tests/test_ngui_experiments.py docs/MANUAL_NOTES.md
git commit -m "Experiment layout, GID: Compare (#399 part 3)

Saved cuts overlaid with a linear ratio; peak positions by sample position.

Deliberate 'as coded' change (rule 1): tests/test_ngui_experiments.py's simulated history test read GID's
Compare history, which is None now that the page is a base.ComparePage; it now follows GISAXS's (a mock page)
and pins that GID's history is None.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---
### Task 9: The private real-data test and the trail

**Files:**
- Create: `tests/test_private_expgui_gid.py`, `docs/notes/2026-12-12-expgui-gid.md`
- Modify: `docs/COMPARISONS.md` (the next free C number after merging `origin/main`; C138 when written),
  `docs/gui/experiment_layout.md` (after the Fluorescence bullet, "GID, GIXOS & diffuse and GISAXS are still mock"
  becomes "GIXOS & diffuse and GISAXS are still mock"). The MANUAL_NOTES lines and OUTPUT_DECISIONS rows went in with
  Tasks 1 to 8, each in its own commit (rule 11).

**Interfaces:**
- Consumes: everything above; `tests/private_data.py` (`bu()`, `private()`); `sweep.dispose`, `sweep._select_scans`,
  `sweep._select_images`; the `window`, `recorder` and `qapp` fixtures.
- Produces: the controller's merge gate, `pytest -m private tests/test_private_expgui_gid.py`.

- [ ] **Step 1: Write the private test (the implementer writes it and never runs it; the controller does)**

Create `tests/test_private_expgui_gid.py`:

```python
"""The experiment layout's GID on the owner's real SPEC files: private data, not in the repository (AGENTS.md rule
16; #399 part 3). Skipped where they are absent (CI).

The files are found at run time by walking ``private_data.bu()`` and ``private_data.private()`` (the controller may
point ``LSS_BU_DIR`` at a large tree). A SPEC file is a text file whose first non-empty line starts with ``#F``; only
that line is read. Folders named pilatus, vortex, do_files, images, mca or __pycache__ and hidden ones are not
entered while looking for SPEC files (a series' frames are still read, by the core, when it is reduced), and a file
over 200 MB is left out. The files are sorted, so the indices in a failure report are stable.

Per file (``expgui.gid.GIDModel`` in a temporary output folder, the series as ``session_from_spec`` routes them):

- up to ``MAX_SERIES`` GID series ('gid') reduced with the page's defaults: the map equals ``Experiment.gid`` with the
  settings it was made with, and so do the Qxy cut over the page's band, the peak table (``GIDResult.fit_cut``,
  ``cut_distance_errors``, ``gidpeaks.peak_rows``) and the rod; the cut and every x are finite where the map has
  data, and each peak with a positive centre has a finite d; on up to ``MAX_REMAKES`` series in the whole run the cut's
  recipe remakes the cut;
- on up to ``MAX_WINDOW_SERIES`` series in the whole run, the main window's GID Patch of the same scans with the
  same Response and Distance gives the same map, when its effective settings are the page's (otherwise counted as
  "settings differ", not compared: the window's worksheet may hold other settings);
- up to ``MAX_BURNS`` GID burns ('burn-gid'): Dynamics' run equals ``Experiment.dynamics`` (the peaks' centres) and its
  burn test ``Experiment.burn`` (the summary);
- Raw data's frames (``Experiment.gid_views``) of the series on show are read, and every GID page drawn once in an
  ``ExperimentWindow`` of its own, freed afterwards; exceptions counted before ``sweep.dispose``, which empties the
  recorder.

Fitted numbers (the map's patch, the peaks, the window's map, the run's centres) are compared to ``RTOL_FIT`` = 1e-6
relative (the page, the core and the window on one machine); the cut and rod of one map to the same.

Where the page fails, the error it kept is judged by where it was raised (``origin``, as part 2's private test):
the innermost frame of this repository's code in its traceback. Under ``lss_core/`` the case is counted as "the core
fails too", not as a page failure (an honest refusal: frames missing beside the SPEC file, a level with too few
frames); so is a file ``Experiment`` cannot open. Anywhere else (``expgui/``, the window, the views), with no
exception, or a TypeError, AttributeError or NameError even from the core (a defect), it is a failure. A file is
tested when at least one of its series was compared with the core, and the test fails when files had a GID series
or burn but none was compared. Failures are kept as (file index, series index, short reason) and never name a file,
a path, a scan number, a date or an element (a reason may name a module of this repository). One summary line of
counts is printed at the end, and no log record is made while it runs (``quiet_logs``).
``LSS_PRIVATE_EXPGUI_MAX_FILES`` caps the files (default: every one); ``LSS_PRIVATE_EXPGUI_SEED``, when set, shuffles
the sorted list with that seed before the cap.
"""
import collections
import dataclasses
import logging
import os
import random
import time
import traceback

import numpy as np
import pytest

import private_data
import sweep

pytestmark = [pytest.mark.private, pytest.mark.gui]

PRUNE = {'pilatus', 'vortex', 'do_files', 'images', 'mca', '__pycache__'}
MAX_BYTES = 200 * 1024 * 1024
RTOL_FIT = 1e-6
MAX_SERIES = 1                # a map takes 2 to 30 s, three times per series (the page, the core, a remake)
MAX_BURNS = 2
MAX_REMAKES = 3
MAX_WINDOW_SERIES = 2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # this repository
DEFECTS = (TypeError, AttributeError, NameError)                        # never an honest refusal, wherever raised


class PageFailed(RuntimeError):
    """The model or page refused or kept an error; ``error`` is what it kept (None for a refusal)."""

    def __init__(self, why, error=None):
        super().__init__(why)
        self.error = error


@pytest.fixture
def quiet_logs():
    """No log record is made while the test runs: pytest prints the captured log of a failure, and an exception's
    text may carry a SPEC file's path."""
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(logging.NOTSET)


def origin(err):
    """(where, module) ``err`` was raised: the innermost frame of this repository's code in its traceback (library
    frames skipped); 'core' when that module is under ``lss_core/``, else 'page'. No frame of this repository:
    'page'."""
    last = None
    root = os.path.normcase(ROOT)
    for frame, _line in traceback.walk_tb(err.__traceback__):
        path = os.path.normcase(os.path.abspath(frame.f_code.co_filename))
        if path.startswith(root + os.sep) and 'site-packages' not in path:
            last = os.path.relpath(path, root).replace(os.sep, '/')
    if last is None:
        return 'page', 'no frame of this repository'
    return ('core' if last.startswith('lss_core/') else 'page'), last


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


def _settle(qapp, busy=None, t=900):
    """Handle events until ``busy`` (a model or a page with ``running``) and every worker are done, at most ``t`` s."""
    from expgui import base
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (busy is None or not busy.running) and not base._LIVE:
            break
    qapp.processEvents()


def _same(a, b, rtol=RTOL_FIT):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=rtol, atol=0, equal_nan=True)


def _exceptions(recorder, fails, fi, where):
    """Count the exceptions the recorder caught as one failure (type names only), then empty it; called before every
    ``sweep.dispose``, which empties it too."""
    if recorder.exceptions:
        names = sorted({t.__name__ for t, _v, _tb in recorder.exceptions})
        fails.append((fi, -1, '%d exception%s %s (%s)' % (len(recorder.exceptions),
                                                         '' if len(recorder.exceptions) == 1 else 's', where,
                                                         ', '.join(names))))
        recorder.exceptions.clear()


def _reduce(qapp, m, scans):
    m.select(list(scans))
    if not m.reduce():
        raise PageFailed('reduce refused', m.error)
    _settle(qapp, m)
    if m.error is not None:
        raise PageFailed('model error', m.error)
    if m.result is None:
        raise PageFailed('no result')
    return m.result


def _peak_numbers(rows):
    return [[p.centre, p.centre_err_total, p.fwhm, p.area, p.d, p.d_err, p.coherence] for p in rows]


def _check_map(r, st, exp, k, fails, fi, remake):
    """The page's result ``r`` (made with ``st``) against the core; returns whether the recipe was remade."""
    from lss_core import gidpeaks, live
    res = exp.gid(r.scans, params=dict(response=st['response'], distance=st['distance']), axes='Q',
                  relax=bool(st.get('relax')))
    if not _same(r.gid.data, res.data):
        fails.append((fi, k, 'the map differs from Experiment.gid'))
    if not _same(r.cut, res.cut('Q H', r.band)):
        fails.append((fi, k, 'the Qxy cut differs from GIDResult.cut'))
    fits = res.fit_cut('Q H', r.band, r.fit_options)
    want = gidpeaks.peak_rows(fits, res.cut_distance_errors('Q H', r.band, fits))
    if len(want) != len(r.peaks) or not _same(_peak_numbers(r.peaks), _peak_numbers(want)):
        fails.append((fi, k, 'the peak table differs from fit_cut'))
    if not _same(r.rod, res.cut('Q V', r.rod_band)):
        fails.append((fi, k, 'the rod differs from GIDResult.cut'))
    if not np.all(np.isfinite(r.cut[:, 0])) or not np.any(np.isfinite(r.cut[:, 1])):
        fails.append((fi, k, 'the Qxy cut is not finite'))
    if any(p.centre > 0 and not (np.isfinite(p.d) and np.isfinite(p.coherence)) for p in r.peaks):
        fails.append((fi, k, 'a peak\'s d or coherence length is not finite'))
    if remake:
        _call, again, _used, _pts = live.remake(r.cut_recipe, r.scans, exp)
        if not _same(again.cut_data, r.cut):
            fails.append((fi, k, 'the recipe does not remake the cut'))
    return remake


def _rows_of(window, scans):
    lw = window.ui.scanListWidget
    out = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            out.append(k)
    return out


def _window_map(window, qapp, spec, out, r, st):
    """The main window's GID Patch of ``r.scans`` with the page's Response and Distance: its map, or None when its
    effective settings are not the page's (``settings differ``)."""
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(out)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows_of(window, r.scans))
    sweep._select_images(window, qapp, None)
    window.gidParams = dataclasses.replace(window.gidParams, response=st['response'], distance=st['distance'])
    window.pilGIDRelax = 1 if st.get('relax') else 0
    if window.gidEffectiveParams() != r.gid.params:
        return None
    window.pilGIDData = None
    window.gidPatchPushButton.click()
    end = time.time() + 900
    while getattr(window, 'pilGIDData', None) is None and time.time() < end:
        qapp.processEvents()
        time.sleep(0.05)
    return getattr(window, 'pilGIDData', None)


def _draw_pages(qapp, recorder, spec, out, scans, fails, fi, judge):
    """Every GID page, once, in a window of its own; its model's reduction of ``scans`` judged (``judge``)."""
    from expgui import base
    from expgui import gid as G
    from expgui.window import ExperimentWindow
    _exceptions(recorder, fails, fi, 'in the model')
    w = ExperimentWindow(None, spec, 'experiment', out)
    try:
        w.timer.stop()
        w.show()
        m = w.models['gid']
        if scans:
            m.select(list(scans))
        for st in G.PAGES:
            w.goto('gid', st)
            qapp.processEvents()
            page = w.pages[('gid', st)]
            _settle(qapp, m)
            if st == 'raw':
                _settle(qapp, page)
                if scans and page.views is None:
                    judge(PageFailed('Raw data read no frames', page.views_error))
            if st == 'compare':
                page.refresh()
            if not page.isVisible():
                fails.append((fi, -1, 'page %s not shown' % st))
        if scans:
            if m.error is not None:
                judge(PageFailed('the window\'s model kept an error', m.error))
            elif m.result is None:
                fails.append((fi, -1, 'the window\'s model has no result'))
    finally:
        base.wait_workers()
        qapp.processEvents()
        _exceptions(recorder, fails, fi, 'while drawing the pages')     # before dispose, which empties the list
        sweep.dispose(w, qapp, recorder)
        _exceptions(recorder, fails, fi, 'while closing the window')


def test_gid_on_the_private_spec_files(qapp, recorder, window, tmp_path, quiet_logs):
    from expgui import gid as G
    from expgui.window import session_from_spec
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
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
    n = dict(candidates=0, files=0, compared=0, maps=0, peaks=0, remakes=0, window=0, settings_differ=0, burns=0)
    by_origin = dict(core=collections.Counter(), page=collections.Counter())

    def page_failed(e, k, fi, what):
        """The page failed (``e``, a PageFailed): judged by its error's ``origin`` (a refusal of the core: counted;
        the page's own code, a defect, or no error kept: a failure)."""
        if e.error is None:
            by_origin['page']['no exception'] += 1
            fails.append((fi, k, '%s: page failed (%s) with no exception kept' % (what, e)))
            return
        where, module = origin(e.error)
        name = type(e.error).__name__
        by_origin[where][name] += 1
        if where == 'core' and not isinstance(e.error, DEFECTS):
            return
        fails.append((fi, k, '%s: page failed (%s, %s raised in %s%s)'
                      % (what, e, name, module, ', a defect' if isinstance(e.error, DEFECTS) else '')))

    for fi, spec in indexed:
        out = str(tmp_path / ('out%d' % fi))
        try:
            exp = Experiment(spec)
        except Exception as e:                     # noqa: BLE001 (the core cannot open it: not the page's failure)
            by_origin['core'][type(e).__name__] += 1
            continue
        before = n['compared']
        try:
            routed = session_from_spec(spec, exp)
            m = G.GIDModel()
            m.open(spec, out, routed, exp=exp)
            maps = [s['scans'] for s in m.series][:MAX_SERIES]
            burns = [s['scans'] for s in m.burns][:MAX_BURNS]
            if not (maps or burns):
                continue
            n['candidates'] += 1
            for k, scans in enumerate(maps):
                try:
                    r = _reduce(qapp, m, scans)
                except PageFailed as e:
                    page_failed(e, k, fi, 'map')
                    continue
                n['maps'] += 1
                n['peaks'] += len(r.peaks)
                st = dict(m.made_settings)
                if _check_map(r, st, exp, k, fails, fi, n['remakes'] < MAX_REMAKES):
                    n['remakes'] += 1
                n['compared'] += 1
                if n['window'] + n['settings_differ'] < MAX_WINDOW_SERIES:
                    got = _window_map(window, qapp, spec, out + '_mw', r, st)
                    if got is None:
                        n['settings_differ'] += 1
                    else:
                        n['window'] += 1
                        if not _same(got, r.gid.data):
                            fails.append((fi, k, 'the main window\'s map differs from the page\'s'))
            for k, scans in enumerate(burns):
                page = G.DynamicsPage(m)
                try:
                    page.choose_series(scans)
                    _settle(qapp, page)
                    o = page.result
                    if o is None:
                        page_failed(PageFailed('no run result', page.error), k, fi, 'burn')
                        continue
                    for what, err in (('run', o.run_error), ('burn test', o.burn_error)):
                        if err is not None:
                            page_failed(PageFailed('%s failed' % what, err), k, fi, what)
                    if o.run is not None:
                        want = exp.dynamics(scans, fit=peaks.FitOptions(shape=page.tab.shape()), dose='photons')
                        if len(want.tracks) != len(o.run.tracks) or not all(
                                _same(a.centre, b.centre) for a, b in zip(o.run.tracks, want.tracks)):
                            fails.append((fi, k, 'the run\'s peaks differ from Experiment.dynamics'))
                    if o.burn is not None and o.burn.summary() != exp.burn(int(scans[0]), **o.kw['burn']).summary():
                        fails.append((fi, k, 'the burn test differs from Experiment.burn'))
                    if o.run is not None or o.burn is not None:
                        n['burns'] += 1
                        n['compared'] += 1
                except Exception as e:             # noqa: BLE001
                    fails.append((fi, k, 'burn raised %s' % type(e).__name__))
                finally:
                    page.close()
                    page.deleteLater()
            _draw_pages(qapp, recorder, spec, out + '_w', maps[0] if maps else None, fails, fi,
                        lambda e, fi=fi: page_failed(e, -1, fi, 'pages'))
        except Exception as e:                     # noqa: BLE001
            fails.append((fi, -1, 'file raised %s' % type(e).__name__))
        _exceptions(recorder, fails, fi, 'in the model')
        n['files'] += n['compared'] > before       # tested: at least one series compared with the core

    def counts(c):
        return ', '.join('%s %d' % (t, c[t]) for t in sorted(c)) or 'none'
    print('private GID: %d files with a GID series or burn, %d tested, %d series compared with the core; %d maps '
          '(%d peaks, %d recipes remade, %d against the window, %d with other window settings), %d burns; errors by '
          'origin: the core %d (%s), the page %d (%s); %d failures'
          % (n['candidates'], n['files'], n['compared'], n['maps'], n['peaks'], n['remakes'], n['window'],
             n['settings_differ'], n['burns'], sum(by_origin['core'].values()), counts(by_origin['core']),
             sum(by_origin['page'].values()), counts(by_origin['page']), len(fails)))
    for fi, k, why in fails:
        print('  file index %d, series index %d: %s' % (fi, k, why))
    if not n['candidates']:
        pytest.skip('none of the %d candidate files has a GID series or burn' % len(indexed))
    assert fails == []
    assert n['compared'] >= 1, 'files with a GID series or burn, but none was compared with the core'
```

- [ ] **Step 2: Append a public test of the private test's judging, and see the private test skip**

Append to `tests/test_expgui_gid.py` (part 2's lesson I1: an error is judged by where it was raised):

```python
def test_the_private_test_judges_an_error_by_where_it_was_raised(qapp, recorder, tmp_path):
    import test_private_expgui_gid as P
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(scans)
    m.settings['qz_range'] = '5:6'                             # outside the map: raised in lss_core (GIDResult.cut)
    assert m.reduce()
    _settle(qapp, m)
    assert P.origin(m.error) == ('core', 'lss_core/experiment.py')
    with pytest.raises(AttributeError) as ei:
        G.facts_text(None)                                     # the page's own code
    assert P.origin(ei.value) == ('page', 'expgui/gid.py')
    assert recorder.exceptions == []
```

Run only the public test and a collection of the private one (this PC holds private data: never run the private
test itself, with or without `-m private`; the controller does):
`QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_expgui_gid.py -q -p no:cacheprovider -k judges`
and `"$(git config lss.python)" -m pytest tests/test_private_expgui_gid.py --collect-only -q -p no:cacheprovider`.
Expected: the judging test PASSES; the private test is collected (one test, marked `private`), not run.

- [ ] **Step 3: The note**

Create `docs/notes/2026-12-12-expgui-gid.md` with: what the GID pages do and where each number comes from (the chain:
frames → `Experiment.gid` → `GIDResult.products` → `cut('Q H', band)` → `fit_cut` with the window's Fit options →
`cut_distance_errors` → `gidpeaks.peak_rows` (d from the total σ) → the table; the rod at the strongest peak; Raw
data's `gid_views`; Dynamics' `Experiment.dynamics` and `Experiment.burn`); the two band defaults the owner confirmed
on 2026-12-12 (ruling 2: the whole map; ruling 3: centre ± FWHM/2), and the cut zone dragged on the map (Task 6b); what stays in the main window (background frames, a typed direct
beam, bad pixels, frame subsets; `updatePilGIDCutData`'s copy of the cut arithmetic, the follow-up issue); the moves
into `lss_core` and the before/after goldens that prove them; the private test's last count line once the controller
has run it ("private: N passed on <sha>", counts only). No path, file name of the private sets, scan number of them or
date.

- [ ] **Step 4: COMPARISONS and the layout doc**

`docs/COMPARISONS.md`, the next free row (C138 when written): "Experiment layout GID against the main window and the
core (#399 part 3): the page's map, Qxy cut, peaks and rod equal `Experiment.gid` / `GIDResult.cut` / `fit_cut` on
the synthetic pinhole set and NX school (tests/test_expgui_gid.py), the window's GID recipe, cut items, burn recipe
and Dynamics items unchanged by the moves (tests/test_gid_script_window.py goldens), and on the private sets
(tests/test_private_expgui_gid.py, controller)." `docs/gui/experiment_layout.md`: a bullet after Fluorescence's: "GID
is functional too (#399 part 3): Raw data (the frames fixed in 2θ, the usable pinhole columns, Monc), Reduce & fit
(the map, the Qxy cut over the whole map with its peaks fitted, the rod at the strongest peak, d and the coherence
length, Save, Export), Dynamics (the peaks against time, the burn test) and Compare (cuts overlaid, peak positions by
sample position)", and the "still mock" sentence without GID.

- [ ] **Step 5: Check the trail for paths and names, then commit**

Run: `git diff --cached --name-only` after staging, and on the staged text
`git diff --cached | grep -nE "[A-Za-z]:\\\\|/Users/|\\\\Users\\\\"` — Expected: no output. Also read the new note
once for any private file, scan or date.

```bash
git add tests/test_private_expgui_gid.py tests/test_expgui_gid.py docs/notes/2026-12-12-expgui-gid.md docs/COMPARISONS.md docs/gui/experiment_layout.md
git commit -m "Experiment layout, GID: the private real-data test, the note and the docs (#399 part 3)

The private test is the controller's merge gate (rule 16); implementers never run it.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

## Self-review

**Spec coverage (section 3, GID, and the shared sections):**

| Spec item | Where |
|---|---|
| Raw data: frames fixed in 2θ | Task 4 (`gid_views`, `gid_view_image`), Task 5 (RawPage movie on fixed 2θ/β limits) |
| Raw data: pinhole column groups (`pinhole.frame_columns`) | Task 4 (`FrameView.columns`), Task 5 (pinhole card, dotted edges) |
| Raw data: Monc | Task 5 (monitor card, with the absorber) |
| `Experiment.gid` map in Qxy × Qz, Qxy cut, Qz rod, fits via `GIDResult.fit_cut` | Task 6, through `gid_job` (Task 5) |
| d-spacing and coherence length from one core helper that `PeakTrack` also uses | Task 1 (`gidpeaks`, bit-for-bit test) |
| Save once per settings with a recipe `live` remakes; Export through the core's save | Tasks 2 (`script`, `cut_script`, `cut_item`), 5 (`items`, `save`, `export`), 6 (buttons) |
| Dynamics: `Experiment.burn` (GID) and `dynamics.run`, area, d, FWHM against time; existing verdict only | Tasks 3 (`Experiment.dynamics`, recipe), 7 (DynamicsTab, burn card) |
| Compare: saved cuts overlaid with a linear ratio; peak position against sample position | Tasks 4 (`compare.peak_positions`), 8 |
| Public tests: equals the core, saved once and exported, both hierarchies, closed window, empty file, output folder | Tasks 5 to 8 (`tests/test_expgui_gid.py`) |
| Every move into lss_core has a before/after test of the main window | Tasks 2 and 3 (`tests/test_gid_script_window.py` goldens), Task 1 (bit-for-bit) |
| Private test, rule 16, counts only, controller runs it | Task 9 |
| #55 notices before moves; nothing under fitcore | Coordination |

**Placeholder scan:** every code step holds the code; the three "check with grep" notes (Task 1 `math`, Task 4
`Frame`, Task 7 `choose_series`) name exactly what to check and what to do either way. The golden files are written
by the implementer from the window before the move, by a command given in full.

**Names used across tasks:** `gidpeaks.band_of`, `rod_band`, `band_text`, `parse_band`, `peak_rows`, `cells`,
`COLUMNS`, `HEADER`, `write`, `axis_d`, `axis_coherence` (Task 1) are the names Tasks 5 to 9 call; `gid.script`,
`cut_script`, `cut_item` (Task 2) those of Tasks 5, 6 and 9; `GIDResult.frame_shape` (Task 2) is read by `gid_job`
(Task 5); `burn.script`, `dynamics.recipe`, `Experiment.dynamics`, live 'dynamics' (Task 3) those of Task 7;
`Experiment.gid_views`, `gid_view_image`, `FrameView` fields (Task 4) those of Task 5's RawPage; `GIDOut`'s fields
(`band`, `band_default`, `cut`, `fit_options`, `fits`, `distance`, `peaks`, `rod_band`, `rod_default`, `rod`,
`map_recipe`, `cut_recipe`, `rod_recipe`, `notes`, `cut_rows`, `rod_rows`, and Task 6b's `map_key`) are what Tasks
6, 6b, 8 and 9 read; `gidpeaks.EMPTY_BAND` and `rows_summed` (Task 1) what `gid_job` (Task 5) and the cut cards
(Task 6) use; `DynOut`'s (`run`, `run_error`, `burn`, `burn_error`, `burn_kw`, `kw`) what Tasks 7 and 9 read;
`RawPage.views`, `views_error`, `running`, `image`, `slider`,
`geometry` are what Tasks 5 and 9 test.

**Risks the implementer should watch:**
- `GIDResult` is a dataclass: `frame_shape` must be its last field (with a default), and `_products` lives in
  `__dict__`, outside the fields (equality and `asdict` ignore it).
- `gidkeep.keep` replaces `gid.pinhole_patch` and `gid.products` in the public tests; the memo of `products` calls
  `gidmod.products` at call time, so it still goes through the kept one.
- The window's GID Patch may finish after `click()` returns (#303 runs it in the background): the private test waits
  for `pilGIDData`; the golden test of Task 2 reads only recipes and cut items made after `processEvents`, as
  `tests/test_live_gid_cuts.py` does. If the golden test sees no map after the click, wait the same way.
- If a test outside line 376 of `tests/test_expgui_align.py` and line 123 of `tests/test_ngui_experiments.py` pins GID
  as a mock page, stop and report it.

**The pre-flight scan (`.superpowers/sdd/2026-12-12-expgui-part3-gid/preflight.md`), folded in:**

| Row | Where it is now handled |
|---|---|
| P1 test doubles and `keep=` | Tasks 5 and 6: every `held(exp, scans, st, progress=None, **kw)` passes `**kw` on; Task 6b Step 5 |
| P2 SpanSelector moving the span | Task 6b: `drag_from_anywhere=False`, hidden at the default band, a narrow span a click (shown again), double-click resets; tests of a drag inside (a new band) and an edge (a resize); probed with matplotlib 3.11.2 |
| P3 zoom test that tested nothing | Task 6b: a diagonal drag over 20 px each way, motion events with `buttons`; asserts the y limits moved and no band was set |
| P5 a late map of the file before | Task 6b: `map_key(exp, scans, st)` holds the SPEC path and `id(exp)`; `test_a_kept_map_is_never_handed_to_another_file` |
| P7 a band between two rows | Task 1 `rows_summed`, `EMPTY_BAND`; Task 5 `gid_job` fits nothing and says it, `items`/`export` skip it; Task 6 cards say "no rows in this band"; a test in Task 5 |
| P9 goldens rounded to 6 digits | Tasks 2 and 3: full precision, `_same` compares numbers (also inside recipe text) to rel 1e-9, keys and words exactly; fits stored as numbers |
| P10 burn recipe without errors | Task 7: `extra=errors.script_kw(errors.DEFAULT)`; the test remakes the saved burn and finds its content already saved (not stale) |
| P12 beam size | Task 7: `burn_beam` (the window's automatic width and height), `DynOut.burn_kw` in the recipe; ruling 12 |
| P13 refill and the NX click | Task 7: `refill` keeps what is picked and `extra`; `test_refill_keeps_the_burn_and_the_series_added`; Step 3b waits for workers in the NX routing test |
| P14 GID Compare's history | Task 8 Step 3b: the history test follows GISAXS, pins GID's None; Global Constraints and the commit say so |
| P15 `gid_views` docstring | Task 4: says it reads every image, so it runs in a worker |
| P17 NaN rows and counts | Task 1: `PeakRow.__eq__` takes NaN as equal (a test); Task 4 `peak_positions` leaves out failed rows (peak 0); Tasks 5 and 8 count fitted rows only |
| B T2 `res.axes`/`res.warnings` | Task 2 Step 6 keeps both lines |
| B T4/T6 NX without `pilatus/` | Tasks 4 and 6: `_nx_copy` copies the SPEC file and the frames of the scans used; the probed 2θ values (12.238, 23.35; usable 13.294, 20.181) |
| B T5 `import math` | Task 5's test header imports it |
