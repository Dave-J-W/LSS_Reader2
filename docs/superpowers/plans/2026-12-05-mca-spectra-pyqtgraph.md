# MCA spectra on pyqtgraph (#475): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The MCA tab's spectra plot (`mcaPlotMplWidget`, matplotlib) is replaced by a pyqtgraph panel,
`views.spectra.SpectraPanel`, that draws everything the canvas drew: the spectra with their Offset factors, colours,
labels and error bars, log y with its zeros, the range lines, the Fit lines' curves, the older Fit Peak dialog's fit
and residuals, the #170 line markers, the legend, the grid and log x. It stays quick with many spectra, as in an
EXAFS run: 300 spectra draw in about 0.2 s, where matplotlib replotted 1000 in 9.6 s (#475). Save image… writes a
matplotlib redraw of the panel's state (`views.spectra_save`). The integrals plot below stays matplotlib.

**Architecture:** The window keeps every decision: what is drawn (`mcaPlot` collects the spectra, `mcaPlotSettings`
hands the panel one plot dict), the range lines, the fits, the residuals switch, the markers' energies, the legend
place and Plot options. The panel only draws, navigates (wheel zoom, left-drag pan, right-drag box zoom; Home, Back,
Show all) and reports the cursor and the user's view (`cursor`, `view_changed`). The Plot options dialog talks to it
through four duck-typed calls (`drawn_texts`, `view_range`, `curve_names`, `scales`). The saver is a pure function of
`panel.state()`.

**Tech Stack:** Python 3, PyQt5 5.15, pyqtgraph 0.14 (`>=0.14,<0.15`, already pinned by #465), numpy, matplotlib
(files only), pytest offscreen (`QT_QPA_PLATFORM=offscreen`).

**Spec:** `.superpowers/sdd/2026-12-05-mca-spectra-pyqtgraph/issue-475.md` (the issue body: its scope checklist and
its "Tests to rewrite" list are binding). Context: `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md`
Part B (this plot leaves Part B's matplotlib `DataPlot`). The project skill `.claude/skills/pyqtgraph/SKILL.md` holds
the pyqtgraph rules. The image panel `views/image.py` is the model; this panel reuses its view box `_TileBox`.

**How this plan was checked:** every code block below was applied, task by task, by a script, to a `git archive`
of `gui-local` at 215e95c6 (public data only), and the tests named in each task were run there offscreen: each
task's failing-first run (Tasks 1, 2, 3, 5, 6), its passing run, Task 4's Step 8 list (243 passed, 1 failed: the
environment failure of the precondition) and the bench. The final state ran the whole quick suite: 2500 passed and
9 failed, the same 9 that fail in an unpatched archive of 215e95c6 on this PC (encodings, path lengths, no git
repository in an archive, the screen size; none touches the MCA tab).
The numbers marked MEASURED come from those runs or from the probes made for this plan; the facts marked READ were
read in the pyqtgraph 0.14 or matplotlib source and not measured.

## Global Constraints

- **Push protocol (owner, 2026-12-03):** the implementing agents commit locally only, on `gui-local`. The controller
  pushes:
  - `gh run list --repo Dave-J-W/LSS_Reader2 --branch main` first, never over a running run;
  - `git pull --rebase origin main`;
  - the scan gate (no local path, no account name in the diff), then `git push origin HEAD:main`;
  - then a DM with the SHA to main man and to gidder.

  Push points: after Task 3 (new modules only, nothing wired), after Task 5 (the window switched and Save image…
  wired: Tasks 4 and 5 go together, because Task 4 leaves Save image… unconnected), then after Tasks 6, 7 and 8.
- **Announce on #55 before each task that edits `mainwindow.py`** (Tasks 4 and 5): name the methods it changes,
  as listed in the task.
- **Rule 1: never weaken a test.** Every rewritten assertion keeps its meaning; Appendix A is the record.
- **Display only:**
  - no saved or exported number changes (the spectra, their sums, fits and workbook exports are untouched);
  - `lss_core/` imports no Qt;
  - `lss_core/fitcore/` is never edited;
  - MCA line-fit methods are gidder's: this plan draws the curves `mcaFitCurvesOf` already makes, nothing more.
- **Not touched:**
  - `TwoDDetector.py`, `lss_core/reflectivity.py`, `lss_core/burn.py`, the `_ref`/`_rrf` writers,
    `lss_core/export.py`, the CI workflows;
  - main man's #476 work: `lss_core/series.py`, `point_times` in `lss_core/experiment.py`, `_span_times` in
    `lss_core/timeline.py`;
  - `tests/conftest.py` and `tests/sweep.py` (this plan needs no change to either).
- **pyqtgraph rules (skill):** import PyQt5 before pyqtgraph; no `pg.mkQApp()`; `useOpenGL` stays False; the pin
  `pyqtgraph>=0.14,<0.15` stays as #465 left it. Never add items through `PlotItem.addItem` with auto-range on
  (quadratic, #475's profile): the panel adds them to its `ViewBox` with `ignoreBounds=True`, auto-range off.
- **Tests:**
  - every GUI test takes the `recorder` fixture and ends with `assert recorder.exceptions == []`;
  - public or synthetic data only (the window tests use the fixtures already in their files);
  - files are written under `tmp_path` only; after opening a SPEC file a test sets `window.directory = str(tmp_path)`
    (the fixtures already do);
  - run with `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest ... -q` and `-n 4` or `-n0`;
  - never name `tests/test_gui_status_progress.py` or `tests/test_gui_reader_lock.py` in a run command.
- **Privacy:** never write a local file path (anything like `C:\Users\...`) or a user/account name into any
  committed file, docstring, comment, test, MANUAL_NOTES entry or commit message — the repository is public. Refer
  to the interpreter as `git config lss.python`. Never open `sample_data/` (except `sample_data/NX_school`), `Y:\`,
  network drives or folders named `private`. Stage files by name, never `git add -A`; the privacy guard runs on
  commit; never use `--no-verify`.
- **Trail (rule 11):** MANUAL_NOTES gets an entry (Task 8) and every new control has a tooltip; derived files are
  not regenerated except `ngui/inventory_text.py`, which the inventory tests read (Tasks 4 and 6). No
  `OUTPUT_DECISIONS` row: nothing saved changes.
- **Commits** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` (each implementer puts its own
  model name).
- **Precondition (baseline):** before Task 1, run the baseline below at your HEAD. At 215e95c6 it was 30 passed and
  1 failed: `tests/test_ngui.py::test_window_builds_with_every_placed_control` fails on some screens with
  `(1908, 900) != (1440, 900)` (the window is wider than the test's screen; environment, not code). Note any other
  failure in your report before starting, and do not count these as yours later.

  ```bash
  QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_mca_plots.py \
    tests/test_gui_mca_line_markers.py tests/test_gui_peakfit_residuals.py tests/test_gui_plot_options.py \
    tests/test_plot_speed.py tests/test_ngui.py tests/test_gui_map.py
  ```

## Measured and read facts this plan rests on

MEASURED (offscreen, pyqtgraph 0.14.0, matplotlib 3.11.2, the CPU shared with other sessions, so times are
inflated; ratios hold better):

1. **Colours and widths.** matplotlib draws spectrum k of a plot in `C(k % 10)`; `lines.linewidth` 1.5 pt,
   `lines.markersize` 6 pt, `figure.dpi` 100, so a point is 100/72 px. The panel's colours equal matplotlib's
   (`tests/test_views_spectra.py::test_colours_widths_and_paths_are_the_canvas_s`, at 3, 12 and 21 spectra).
2. **The home view equals `autoscale(tight=True)`** for linear, log y, and log x + log y, with range lines and fits
   (`test_a_new_drawing_shows_what_tight_autoscale_showed`). matplotlib's `nonsingular` widening: 5 → (4.75, 5.25),
   0 → (−0.05, 0.05), log 5 → (1, 10). The old range lines (`vlines`) entered the autoscale; so do the panel's.
3. **Log zeros.** matplotlib clips values ≤ 0 to 1e-1000, so an isolated channel between zeros is a spike from the
   bottom. pyqtgraph's own log mode makes them NaN and the spike vanishes. The panel draws them `FLOOR_DECADES = 100`
   decades below the smallest positive value and stops zooming out one decade above that floor, with a narrowest
   log view of `MIN_LOG_SPAN = 1e-3` decades. With a 20-decade floor only 0.79 of a spike's column showed (its
   sides slanted); with 100 the whole column shows at views of 1e-1, 1e-2 and 1e-3 decades. Left over: zoomed to
   about 2 channels, a spike's side leans by (view decades / 100) of a channel, about 0.7 px at 28 px a channel.
4. **`DETAIL_MAX = 20`** (offscreen, 3022 × 399, 2048 channels): 20 spectra with markers and 2 px lines build in
   0.17 s, repaint in 0.06 s and zoom in 0.04 s; 50 take 0.40, 0.16 and 0.10 s. A 2 px line repaints about ten
   times slower than a 1 px one (100 spectra: 0.26 against 0.025 s). Above 20 spectra the panel draws 1 px lines
   without markers and collapses the legend to the first, "… N more" and the last.
5. **Speed.** 300 spectra, show + repaint: 0.33, 0.21, 0.21 s (best of 3: 0.21 s). 1000 spectra: 1.15 s linear,
   1.10 s log; a repaint at 1000 takes 0.29 s. (#475's table: matplotlib replotted 1000 in 9.6 s.)
6. **The residual strip.** With the strip the plot is 511 px high against 599 without. Removing the strip from the
   layout left a gap until both its row stretch (18 → 0) and its row spacing (6 px → 0) are reset.
7. **The saver.** 3 spectra: PNG 0.23 s, PDF 0.40 s, SVG 0.31 s. 100 spectra (no markers above 20): PNG 0.42 s,
   PDF 0.93 s (#475 measured 19.8 s for today's PDF with markers on every channel).
8. **The tip.** A real mouse move over a marker line shows its tip; 60 px off it shows none. pyqtgraph drops mouse
   moves closer than 10 ms apart (`tests/panelpix.py MOVE_GAP_MS`), so the helper waits 20 ms.

READ (pyqtgraph 0.14 / matplotlib source):

- `ViewBox.addItem(item, ignoreBounds=True)` does not list the item in `vb.addedItems`: tests enumerate
  `vb.childGroup.childItems()`.
- `PlotCurveItem.setData` takes `pen=` and `connect=` (`'pairs'` for the bars, `'finite'` for a log line); paths are
  built at paint, so a timing must include a repaint.
- `ViewBox.setLimits(yMin=None)` removes the lower limit but pyqtgraph's own default is ±1e307
  (`state['limits']['yLimits']`); the panel puts ±1e307 back on a linear axis (`NO_LIMIT`).
- `AxisItem.setGrid` lengthens the ticks into grid lines drawn with the tick pen: while the grid shows, the short
  tick marks are the grid lines (a small difference from matplotlib, noted in Intended visible changes).
- `AxisItem.setStyle(tickLength=n)`: positive points outward; pyqtgraph's default is −5 (inward).
- `ItemSample` (the legend's sample) reads `item.opts['pen']` and, for a `PlotDataItem`, `item.scatter.opts`: the
  legend's entries are `PlotDataItem([0], [0], ...)` proxies.
- `TextItem(angle=90)` reads bottom to top; `anchor=(1, 0)` puts its top at the line.
- matplotlib's legend codes (`Legend.codes`): 'best' 0, 'upper right' 1, 'upper left' 2, 'lower left' 3, …

## Intended visible changes (everything else stays as it is)

Each goes into MANUAL_NOTES (Task 8) and into the report to the owner.

1. **Navigation** is the image panel's: wheel zoom, left-drag pan, right-drag box zoom. The matplotlib toolbar is
   gone from the spectra; below the plot are Home, Back, Show all, Save image… and the cursor readout
   (`x = …, y = …` and the name of the spectrum within 10 px). pyqtgraph's own menu and "A" button are off.
2. **Above 20 spectra** the spectra are 1 px lines without point markers and the legend lists the first, "… N more"
   and the last (before: every spectrum, with an 'o' on every channel). Up to 20, as before. The Legend box's
   tooltip says so, with the numbers.
3. **The range lines** span the plot's full height (they stopped at the largest drawn count before). The home view
   still includes them, as before.
4. **The legend combo's third place** reads "lower left", which is where matplotlib put it (code 3); it read "lower
   right" (Task 6). The same mislabel in `spLegendLocComboBox`, `refLegendLocComboBox` and `cutLegendLocComboBox`
   is a follow-up (not in #475's scope).
5. **Saved files** (Save image…, new on this plot) mirror the screen: the size of the panel, its view, its legend
   (collapsed above 20), no markers above 20, the title above the residual strip when the strip shows (on screen and
   in the file; matplotlib's canvas drew the strip over the title).
6. **Small drawing differences:** the grid lines are pyqtgraph's (the tick marks give way to them while the grid
   shows); "in and out" tick direction draws "out" (pyqtgraph draws ticks on one side); marker labels sit on a
   translucent white box instead of matplotlib's halo; a fixed range typed high to low is drawn low to high
   (matplotlib inverted the axis); the legend place 'best' is 'upper right'.
7. **Log y with zeros** looks as before (spikes from the bottom), and zooming out stops one decade above the floor.

## File structure

| File | Task | What |
|---|---|---|
| `views/spectra.py` (new, ~970 lines) | 1 | `SpectraPanel`: the drawing, navigation, legend, markers, residual strip, state |
| `tests/spectrapix.py` (new) | 1 | synthetic spectra, grabs, real mouse moves, the view's items |
| `tests/test_views_spectra.py` (new) | 1, 7 | the panel against matplotlib; the 300-spectra guard (Task 7) |
| `plotoptions.py` | 2 | four helpers: a plot is a matplotlib Axes or a panel that answers for itself |
| `tests/test_plotoptions_panel.py` (new) | 2 | the dialog on a panel |
| `views/spectra_save.py` (new, ~90 lines) | 3 | `figure_for(state)`, `save_spectra(state, path)` |
| `tests/test_views_spectra_save.py` (new) | 3 | the file draws what the panel shows |
| `mainwindow.py` | 4, 5 | the panel in the MCA tab; every drawing through it; Plot options plumbing; Save image… |
| `mainwindow.ui` | 4, 6 | the canvas removed; the legend combo's third item renamed |
| `docs/gui/inventory/mca.yaml`, `ngui/layout.py`, `ngui/inventory_text.py` | 4, 6 | the panel and its 4 buttons; regenerated |
| `tests/test_gui_mca_plots.py` | 4, 5, 6 | rewritten (Appendix A); Save image… and legend places added |
| `tests/test_gui_mca_line_markers.py` | 4 | rewritten: the panel's markers, a real mouse move |
| `tests/test_gui_peakfit_residuals.py` | 4 | the MCA test rewritten (the Plot tab test unchanged) |
| `tests/test_gui_plot_options.py` | 4 | the toolbar loop without the MCA canvas; the panel has no editor |
| `tests/test_plot_speed.py` | 4 | `test_mca_spectra_are_drawn_with_one_bar_path_each` rewritten |
| `tests/benchout.py`, `tests/test_benchout.py` (new) | 7 | a bench's own section of `docs/timings.md` |
| `tests/test_bench_mca_spectra.py` (new) | 7 | `-m bench` at 100 and 1000 spectra |
| `tests/test_bench_selection.py` | 7 | keeps the other benches' sections when it rewrites the table |
| `docs/MANUAL_NOTES.md`, `docs/gui/assessment_b.md`, `docs/notes/2026-12-06-mca-spectra-panel.md` | 8 | the trail |

## The Plot options dialog on the panel

Every option of `mplwidget.PLOT_OPTION_DEFAULTS`, and what the panel does with it (`SpectraPanel._options`,
`_axes`, `_draw_legend`, `_style_curves`, `_fixed`). The plot id stays `mcaPlotMplWidget:0`, so options saved
before #475 still apply.

| Option | On the panel |
|---|---|
| font | the axis labels and tick numbers at this size, the title at 1.2 ×, marker labels at 0.85 ×, residual axes at 0.83 × (as matplotlib's 'large', `INDEX_SCALE` and 'small') |
| major | about this many labelled ticks on linear axes (matplotlib's `MaxNLocator(nbins)` rule in `_Axis.tickSpacing`) |
| minor | 'on' / 'off'; as drawn: minor ticks on log axes only (matplotlib's default) |
| direction | 'out' / 'in'; 'in and out' draws 'out' (pyqtgraph draws ticks on one side) |
| mirror | 'on': the top and right axes shown, without numbers |
| grid | 'off' hides the Grid box's grid; 'major' / 'major and minor' show a grey grid (`GRID_GREY`); the Grid box draws red dashes as before |
| ticknum | 'plain' (`%.*f`) or 'scientific' (`0.5e4`) on linear axes |
| legend | 'shown' / 'hidden' override the Legend box; 'shown' uses the dialog's place |
| legend_loc | used when the dialog shows the legend; 'best' is 'upper right' |
| legend_frame | 'on': a white box with a grey edge; as drawn: none (`frameon=False`, as before) |
| linewidth, markersize | the tab-wide widths of the spectra (fits keep theirs), as `mplwidget._style_curve` |
| titles | 'hidden' hides the title |
| plots → labels | the title and axis labels renamed |
| plots → xlim / ylim | the fixed ranges are the Home view and apply at once |
| plots → curves | the curve rules by position or name, over spectra then fits (`curve_names`) |
| index (F113) | does not apply, because this plot has no point index labels |
| `edit_axes` (Axes and curves…) | does not apply, because the panel is not a matplotlib Axes: the menu lists only matplotlib plots and says "(no matplotlib plot on this tab)" when the tab has none (the integrals plot still has it) |
| Use the view | the panel's `view_range()` in data units |


### Task 1: `views.spectra.SpectraPanel`

The whole panel in one module, tested against matplotlib itself. Nothing in the window uses it yet.

**Files:**
- Create: `views/spectra.py`
- Create: `tests/spectrapix.py`
- Create: `tests/test_views_spectra.py`

**Interfaces (what later tasks use):**
- `SpectraPanel(parent=None, name='spectra', plot_key='spectra')`; signals `cursor(float, float, str)`,
  `view_changed(object, str)` (a move by the user has ended: the view in data units, and 'drag', 'box', 'wheel', 'home', 'back' or 'all'; the program's own views are never reported),
  `save_requested()`.
- `show_plot(plot, view='all')`: `plot` is a dict with any of `spectra` (list of `dict(x, y, e, label)`), `fits`
  (list of `dict(x, y, colour, style, width, name, legend, z, key)`), `ranges` (`(left, right, top)` or None),
  `residuals` (`dict(x, r)` or None), `logx`, `logy`, `grid`, `legend`, `legend_loc` (matplotlib's code 1..10),
  `title`, `xlabel`, `ylabel`. `view`: 'all' (every point: `autoscale(tight=True)`), 'home' (that or Plot options'
  fixed ranges), 'keep' (the user's view while the scales stay), or `((x0, x1), (y0, y1))`.
- `set_markers(marks)`: `[dict(energy, label, kind, tip)]` in the x axis' units; never moves the view.
- `clear()`, `repaint_now()`, `home()`, `back()`, `show_all()`, `user_zoom(view, how='box')`,
  `view_range()` → `((x0, x1), (y0, y1))` in data units, `set_view_range(view)`, `scales()` → ('linear'|'log',)*2,
  `plot_id()` → `'<plot_key>:0'`, `drawn_texts()` → `{'title', 'x', 'y'}`, `curve_names()`, `state()`,
  `marker_tip_at(scene_pos)`, `nearest(x, y)`.
- Attributes: `plot_options` (a callable returning the tab's options, set by the window; None: no options), `vb`, `plot`, `res`,
  `res_points`, `glw`, `home_button`, `back_button`, `all_button`, `save_button`, `tip_shown`.
- Constants: `DETAIL_MAX`, `FLOOR_DECADES`, `MIN_LOG_SPAN`, `NO_LIMIT`, `DEFER_HIDDEN`.
- The bar's objectNames: `name + 'HomePushButton'`, `'BackPushButton'`, `'ShowAllPushButton'`,
  `'SaveImagePushButton'`, `'CursorLabel'`.

- [ ] **Step 1: Write the test helpers** `tests/spectrapix.py`:

```python
"""The MCA spectra panel (views.spectra, #475) for tests: synthetic spectra, its pixels from a grab, and the mouse
over it as real Qt events. Public or synthetic data only."""
import numpy as np
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets

MOVE_GAP_MS = 20        # pyqtgraph drops mouse moves closer than 10 ms apart (panelpix.MOVE_GAP_MS)


def spectra(n, channels=2048, seed=0, step=10.0):
    """``n`` spectra of ``channels`` channels (x in eV, ``step`` per channel): a flat background of 0.25 counts (so
    about 74 % of the channels are 0), a line at 30 % and one at 80 % of the range; e = sqrt(y)."""
    rng = np.random.default_rng(seed)
    c = np.arange(channels, dtype=float)
    out = []
    for k in range(n):
        mu = 0.25 + 300 * np.exp(-(c - 0.8 * channels) ** 2 / 72) + (50 + k) * np.exp(-(c - 0.3 * channels) ** 2 / 50)
        y = rng.poisson(mu).astype(float)
        out.append(dict(x=c * step, y=y, e=np.sqrt(y), label='%d Qz=%.4f' % (k + 1, 0.01 * k)))
    return out


def host(qapp, panel, size=(1200, 700)):
    """``panel`` in a shown window of ``size``, laid out."""
    w = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(w)
    lay.addWidget(panel)
    w.resize(*size)
    w.show()
    for _ in range(5):
        qapp.processEvents()
    return w


def grab(panel):
    """The panel's plot viewport as uint8 RGB (rows from the top) and its device pixel ratio."""
    QtWidgets.QApplication.processEvents()
    q = panel.glw.viewport().grab().toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888)
    p = q.constBits()
    p.setsize(q.sizeInBytes())
    a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())[:, :3 * q.width()]
    return a.reshape(q.height(), q.width(), 3).copy(), q.devicePixelRatio()


def pixel(panel, x, y):
    """The viewport's pixel (QPoint) at the drawn point (x, y): log10 of the data on a log axis."""
    p = panel.glw.mapFromScene(panel.vb.mapViewToScene(QtCore.QPointF(float(x), float(y))))
    return QtCore.QPoint(int(round(p.x())), int(round(p.y())))


def column(panel, x, y0, y1, colour, reach=1):
    """Of the device-pixel rows between the drawn points (x, y0) and (x, y1), the fraction with ``colour`` (hex)
    within ``reach`` pixels of x (3 rows trimmed at each end)."""
    rgb, dpr = grab(panel)
    want = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)])
    p0, p1 = pixel(panel, x, y0), pixel(panel, x, y1)
    cx = int(round(p0.x() * dpr))
    ra, rb = sorted((int(round(p0.y() * dpr)), int(round(p1.y() * dpr))))
    rows = range(ra + 3, rb - 2)
    hit = sum(np.any(np.all(np.abs(rgb[r, cx - reach:cx + reach + 1].astype(int) - want) <= 40, axis=1)) for r in rows)
    return hit / float(max(len(rows), 1))


def move(panel, x, y, dx=0):
    """The mouse moved, no button held, to the drawn point (x, y), ``dx`` pixels to its right."""
    QtTest.QTest.qWait(MOVE_GAP_MS)
    p = pixel(panel, x, y) + QtCore.QPoint(int(dx), 0)
    ev = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, QtCore.QPointF(p), QtCore.Qt.MouseButton.NoButton,
                           QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(panel.glw.viewport(), ev)
    QtWidgets.QApplication.processEvents()


def view_items(panel, kind=None):
    """The items shown in the panel's view (the ViewBox's child group), of ``kind`` if given."""
    return [i for i in panel.vb.childGroup.childItems() if i.isVisible() and (kind is None or isinstance(i, kind))]
```

- [ ] **Step 2: Write the failing tests** `tests/test_views_spectra.py`:

```python
"""The MCA spectra panel (views.spectra, #475): what the matplotlib canvas drew, drawn by pyqtgraph. The references
are made by matplotlib itself (mplwidget.errorbars, autoscale(tight=True)), not by the panel's code."""
import numpy as np
import pytest
from PyQt5 import QtWidgets      # PyQt5 before pyqtgraph (skill)
import pyqtgraph as pg
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import colors as mcolors

import mplwidget
import spectrapix as sx
from views import spectra as S

pytestmark = pytest.mark.gui
RANGES = (5600.0, 7200.0, 400.0)


@pytest.fixture
def panel(qapp):
    p = S.SpectraPanel(name='testSpectra', plot_key='testPlot')
    w = sx.host(qapp, p)
    yield p
    w.close()
    w.deleteLater()


def _fit():
    return dict(x=np.linspace(7000.0, 9000.0, 300), y=np.full(300, 50.0), colour='k', style='--', width=1.6,
                name="reader's fit", legend=True, z=2.5, key=(0, 'reader'))


def _mpl(sp, fits, ranges, logx=False, logy=False):
    """matplotlib's picture of the same: the colours of the data lines and the limits of autoscale(tight=True)."""
    fig = Figure()
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    lines = [mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='o-', label=s['label'])[0] for s in sp]
    if ranges:
        ax.vlines(x=list(ranges[:2]), ymin=0, ymax=ranges[2], color='k')
    for f in fits:
        ax.plot(f['x'], f['y'], '--')
    if logx:
        ax.set_xscale('log')
    if logy:
        ax.set_yscale('log')
    ax.autoscale(tight=True)
    return [mcolors.to_hex(l.get_color()) for l in lines], (ax.get_xlim(), ax.get_ylim())


def test_colours_widths_and_paths_are_the_canvas_s(panel, recorder):
    for n in (3, 12, S.DETAIL_MAX + 1):
        sp = sx.spectra(n, channels=256)
        panel.show_plot(dict(spectra=sp))
        st = panel.state()
        colours, _ = _mpl(sp, [], None)
        assert [s['colour'] for s in st['spectra']] == colours            # C(k % 10), as matplotlib's cycle
        detail = n <= S.DETAIL_MAX
        assert {s['width'] for s in st['spectra']} == {1.5 if detail else 0.72}
        assert {s['marker'] for s in st['spectra']} == {'o' if detail else 'None'}
        bars = [i for i in sx.view_items(panel, pg.PlotCurveItem) if i.opts['connect'] == 'pairs']
        lines = [i for i in sx.view_items(panel, pg.PlotCurveItem) if i.opts['connect'] != 'pairs']
        assert len(bars) == len(lines) == n                               # one bar path and one data path each
        assert all(len(b.getData()[0]) == 2 * 256 for b in bars)
        assert len(sx.view_items(panel, pg.ScatterPlotItem)) == (n if detail else 0)
        assert all(b.zValue() < l.zValue() for b in bars for l in lines)  # every bar under every data line
    assert recorder.exceptions == []


@pytest.mark.parametrize('logx,logy', [(False, False), (False, True), (True, True)])
def test_a_new_drawing_shows_what_tight_autoscale_showed(panel, recorder, logx, logy):
    sp = sx.spectra(3, channels=512)
    fits = [_fit()]
    panel.show_plot(dict(spectra=sp, fits=fits, ranges=RANGES, logx=logx, logy=logy))
    _c, (mx, my) = _mpl(sp, fits, RANGES, logx, logy)
    (x0, x1), (y0, y1) = panel.state()['view']
    assert (x0, x1) == pytest.approx(mx, rel=1e-9) and (y0, y1) == pytest.approx(my, rel=1e-9)
    assert recorder.exceptions == []


def test_a_view_of_no_width_is_widened_as_matplotlib_widened_it():
    """MEASURED with matplotlib 3.11.2's autoscale(tight=True), #475 plan."""
    assert S.nonsingular((5.0, 5.0), False) == pytest.approx((4.75, 5.25))
    assert S.nonsingular((0.0, 0.0), False) == pytest.approx((-0.05, 0.05))
    assert S.nonsingular((3.0, 3.0), False) == pytest.approx((2.85, 3.15))
    assert S.nonsingular((5.0, 5.0), True) == pytest.approx((1.0, 10.0))
    assert S.nonsingular((1.0, 2.0), False) == (1.0, 2.0)


def test_zeros_on_a_log_axis_are_drawn_down_to_the_bottom(panel, recorder):
    """matplotlib clipped log10 of values <= 0 to -1000: an isolated channel between zeros is a spike from the bottom
    of the plot. The panel draws them FLOOR_DECADES below the smallest positive value, where no view can reach."""
    x = np.arange(40, dtype=float)
    y = np.zeros(40)
    y[[10, 20, 30]] = [5.0, 50.0, 500.0]
    e = np.sqrt(y)
    panel.show_plot(dict(spectra=[dict(x=x, y=y, e=e, label='spikes')], logy=True))
    st = panel.state()
    low = min(v[v > 0].min() for v in (y, y - e, y + e))
    assert st['floor'][1] == pytest.approx(np.log10(low) - S.FLOOR_DECADES)
    dx, dy = panel._drawn[0]
    assert np.all(dy[y == 0] == st['floor'][1]) and np.allclose(dy[y > 0], np.log10(y[y > 0]))
    colour = st['spectra'][0]['colour']
    bottom = np.log10(st['view'][1][0])
    for cx, v in ((10, 5.0), (20, 50.0)):
        assert sx.column(panel, cx, bottom, np.log10(v), colour) >= 0.95      # the whole column up to its value
    top = np.log10(50.0)
    for span in (1e-1, 1e-2, S.MIN_LOG_SPAN):                                 # down to the narrowest view
        panel.vb.setRange(xRange=(19.0, 21.0), yRange=(top - span, top), padding=0)
        assert sx.column(panel, 20, top - span, top, colour, reach=4) >= 0.95
    panel.vb.setRange(xRange=(19.0, 21.0), yRange=(1.69, 1.69 + 1e-6), padding=0)
    assert np.diff(panel.vb.viewRange()[1])[0] == pytest.approx(S.MIN_LOG_SPAN)
    panel.set_view_range(((0.0, 40.0), (1e-300, 1e4)))                        # zoomed out: the floor stays below
    assert np.log10(panel.view_range()[1][0]) == pytest.approx(st['floor'][1] + 1.0)
    panel.show_plot(dict(spectra=[dict(x=x, y=y, e=e, label='spikes')]))      # linear again: no floor, no limits
    assert panel.state()['floor'] == (None, None)
    assert panel.vb.state['limits']['yLimits'] == [-S.NO_LIMIT, S.NO_LIMIT]   # pyqtgraph's defaults back
    assert panel.vb.state['limits']['yRange'] == [None, None]
    assert recorder.exceptions == []


def test_the_legend_lists_each_spectrum_up_to_detail_max_then_collapses(panel, recorder):
    sp = sx.spectra(S.DETAIL_MAX, channels=64)
    panel.show_plot(dict(spectra=sp, fits=[_fit(), dict(_fit(), legend=False)], legend=True, legend_loc=2))
    leg = panel.state()['legend']
    assert leg['shown'] and leg['loc'] == 2 and not leg['collapsed']
    assert [e['label'] for e in leg['entries']] == [s['label'] for s in sp] + ["reader's fit"]
    assert len(panel._legend.items) == S.DETAIL_MAX + 1
    sp = sx.spectra(60, channels=64)
    panel.show_plot(dict(spectra=sp, legend=True))
    leg = panel.state()['legend']
    assert leg['collapsed'] and [e['label'] for e in leg['entries']] == [sp[0]['label'], '… 58 more', sp[-1]['label']]
    assert [s['label'] for s in panel.state()['spectra']] == [s['label'] for s in sp]     # every label kept
    panel.show_plot(dict(spectra=sp, legend=False))
    assert not panel.state()['legend']['shown'] and panel._legend is None
    for code in range(1, 11):                                                 # the combo's places, matplotlib's codes
        panel.show_plot(dict(spectra=sp[:2], legend=True, legend_loc=code))
        assert S.LEGEND_PLACES[panel.state()['legend']['loc']] in S._ANCHORS
    assert recorder.exceptions == []


def test_line_markers_never_move_the_view_and_crowded_labels_give_way(panel, qapp, recorder):
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp, legend=True))
    before = panel.state()
    marks = [dict(energy=8638.9, label='Zn Kα', kind='line', tip='Zn Kα 8.639 keV'),
             dict(energy=9572.0, label='Zn Kβ', kind='line', tip='Zn Kβ'),
             dict(energy=10000.0, label='elastic', kind='elastic', tip='elastic'),
             dict(energy=8260.0, label='elastic esc', kind='escape', tip='esc')]
    panel.set_markers(marks)
    qapp.processEvents()
    after = panel.state()
    assert after['view'] == before['view'] and after['legend'] == before['legend']
    assert [m['label'] for m in after['markers']] == [m['label'] for m in marks]
    assert len([i for i in panel.vb.childGroup.childItems() if getattr(i, '_lss_tip', None)]) == 2 * len(marks)
    panel.set_view_range(((0.0, 400000.0), before['view'][1]))
    shown = [m['label'] for m in panel.state()['markers'] if m['shown']]
    assert 'Zn Kα' in shown and len(shown) < len(marks)                       # element lines first; some hidden
    panel.set_view_range(((9400.0, 10100.0), before['view'][1]))
    shown = {m['label']: m['shown'] for m in panel.state()['markers']}
    assert shown == {'Zn Kα': False, 'Zn Kβ': True, 'elastic': True, 'elastic esc': False}   # out of view: hidden
    panel.show_all()
    y = np.mean(panel.vb.viewRange()[1])
    sx.move(panel, 8638.9, y)
    assert panel.tip_shown == 'Zn Kα 8.639 keV' and panel.readout.text().startswith('x = ')
    sx.move(panel, 8638.9, y, dx=60)
    assert panel.tip_shown == ''
    panel.set_markers([])
    assert panel.state()['markers'] == [] and not [i for i in panel.vb.childGroup.childItems()
                                                   if getattr(i, '_lss_tip', None)]
    assert recorder.exceptions == []


def test_the_residual_strip_comes_and_goes(panel, qapp, recorder):
    sp = sx.spectra(2)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum'))
    qapp.processEvents()
    h = panel.plot.geometry().height()
    r = np.random.default_rng(1).normal(size=30)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum', residuals=dict(x=np.linspace(6000, 7000, 30), r=r)))
    qapp.processEvents()
    assert panel.res.scene() is not None and panel.plot.geometry().height() < h
    assert np.array_equal(panel.res_points.getData()[1], r)
    assert np.array_equal(panel.state()['residuals']['r'], r)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum'))
    qapp.processEvents()
    assert panel.res.scene() is None and panel.plot.geometry().height() == pytest.approx(h, abs=1)   # no gap left
    assert recorder.exceptions == []


def test_plot_options_reach_the_panel(panel, recorder):
    sp = sx.spectra(3, channels=1000)
    opts = dict(font=16, major=5, minor='on', direction='in', mirror='on', grid='major', ticknum='scientific',
                legend='shown', legend_loc='lower left', legend_frame='on', linewidth=2.5, titles='hidden',
                plots={'testPlot:0': dict(labels={'Intensity': 'Counts'}, xlim=[5000.0, 8000.0], ylim=None,
                                          curves=[dict(match='name', key=sp[0]['label'], linewidth=3.0,
                                                       color='tab:red', linestyle='--', marker='s')])})
    panel.plot_options = lambda: opts
    panel.show_plot(dict(spectra=sp, fits=[_fit()], title='Fluorescence Spectrum', xlabel='Energy (eV)',
                         ylabel='Intensity', grid=True), view='home')
    st = panel.state()
    assert st['texts'] == dict(title='', x='Energy (eV)', y='Counts') and st['font'] == 16.0
    first = st['spectra'][0]
    assert (first['width'], first['colour'], first['style'], first['marker']) == (3.0, '#d62728', '--', 's')
    assert {s['width'] for s in st['spectra'][1:]} == {2.5} and st['fits'][0]['width'] == 2.5
    assert st['view'][0] == (5000.0, 8000.0) and st['all'][0] != (5000.0, 8000.0)    # a fixed range at a new drawing
    assert st['legend']['shown'] and st['legend']['loc'] == 3 and st['legend']['frame']
    assert st['grid'] == dict(shown=True, minor=False, colour='r', style='--')
    left = panel.plot.getAxis('left')
    assert left.style['tickLength'] < 0 and left.nbins == 5 and left.ticknum == 'scientific'
    assert panel.plot.getAxis('top').isVisible() and panel.plot.getAxis('right').isVisible()
    assert left.tickStrings([0.0, 5000.0, 10000.0], 1.0, 5000.0) == ['0.0e4', '0.5e4', '1.0e4']
    panel.show_all()
    assert panel.view_range()[0] == pytest.approx(st['all'][0])
    panel.home()
    assert panel.view_range()[0] == (5000.0, 8000.0)
    assert panel.curve_names() == [s['label'] for s in sp] + ["reader's fit"]
    assert panel.drawn_texts() == dict(title='Fluorescence Spectrum', x='Energy (eV)', y='Intensity')
    panel.plot_options = None
    panel.show_plot(dict(spectra=sp, title='T'), view='home')
    st = panel.state()
    assert st['texts']['title'] == 'T' and {s['width'] for s in st['spectra']} == {1.5}   # as drawn again
    assert panel.plot.getAxis('left').style['tickLength'] > 0 and not panel.plot.getAxis('top').isVisible()
    assert recorder.exceptions == []


def test_zoom_back_home_and_keep(panel, recorder):
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp, logy=True), view='home')
    seen = []
    panel.view_changed.connect(lambda r, how: seen.append(how))
    home = panel.view_range()
    assert not panel.back_button.isEnabled()
    panel.user_zoom(((6000.0, 6800.0), (1.0, 100.0)), 'box')
    zoom = panel.view_range()
    assert zoom[0] == pytest.approx((6000.0, 6800.0)) and zoom[1] == pytest.approx((1.0, 100.0))
    assert panel.back_button.isEnabled()
    panel.show_all()
    panel.back()
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(zoom))
    panel.home()
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(home))
    assert seen == ['box', 'all', 'back', 'home']
    panel.user_zoom(zoom, 'box')
    panel.show_plot(dict(spectra=sp, logy=True, legend=True), view='keep')     # the same scales: the view stays
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(zoom)) and panel.back_button.isEnabled()
    panel.show_plot(dict(spectra=sp, legend=True), view='keep')                # another scale: every point
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(panel.state()["all"]))
    assert recorder.exceptions == []


def test_a_panel_behind_another_tab_draws_when_shown(qapp, recorder, monkeypatch):
    tabs = QtWidgets.QTabWidget()
    p = S.SpectraPanel()
    tabs.addTab(QtWidgets.QLabel('in front'), 'a')
    tabs.addTab(p, 'b')
    tabs.resize(800, 500)
    tabs.show()
    qapp.processEvents()
    calls = []
    real = S.SpectraPanel._apply
    monkeypatch.setattr(S.SpectraPanel, '_apply', lambda self: (calls.append(1), real(self)))
    p.show_plot(dict(spectra=sx.spectra(3)))
    p.set_markers([dict(energy=8000.0, label='a', kind='line', tip='a')])
    assert p._dirty and calls == [] and p._pool == []                         # nothing built while hidden
    tabs.setCurrentIndex(1)
    qapp.processEvents()
    assert not p._dirty and calls == [1] and len(p._pool) == 3 and len(p.state()['markers']) == 1
    monkeypatch.setattr(S, 'DEFER_HIDDEN', False)                             # LSS_READER_DRAW_HIDDEN=1
    tabs.setCurrentIndex(0)
    p.show_plot(dict(spectra=sx.spectra(2)))
    assert calls == [1, 1]
    tabs.close()
    tabs.deleteLater()
    assert recorder.exceptions == []

```

- [ ] **Step 3: Run them and watch them fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_views_spectra.py
```

Expected: an error at collection, `ImportError: cannot import name 'spectra' from 'views'`.

- [ ] **Step 4: Write the panel** `views/spectra.py`:

```python
"""The MCA spectra panel (#475): the selected spectra drawn with pyqtgraph, with their fits, range lines, residuals
and line markers.

The window decides what is shown (``show_plot``: the spectra with their labels and Offset factors, the fits, the range
lines, the residuals, the log scales, the grid and the legend; ``set_markers``: the line markers); the panel draws it,
navigates, and tells the window where the cursor is (``cursor``) and when the user moved the view (``view_changed``).
It never reads the window. It draws what the matplotlib canvas drew before #475 (mplwidget.errorbars,
mplwidget.MARKER_STYLE, lss_core.residuals), checked against matplotlib where it matters:

- each spectrum is one data path and one bar path (``connect='pairs'``) in matplotlib's colour cycle: spectrum k in
  C(k % 10) (MEASURED, matplotlib 3.11.2). Later spectra lie on top, and every bar under every data line (the bars'
  zorder 1.9, the lines' 2);
- up to DETAIL_MAX spectra, markers and 1.5 pt lines as before; above, 1-pixel lines without markers and the legend
  collapsed (DETAIL_MAX's comment has the numbers);
- on a log axis, values <= 0 are drawn FLOOR_DECADES below the smallest positive value, out of every view the user
  can reach (``ViewBox.setLimits``). matplotlib clipped them to 1e-1000, so an isolated channel between zeros was a
  spike from the bottom of the plot, and it is again (pyqtgraph's own log mode makes them NaN and drops the spike,
  MEASURED);
- a new drawing shows what matplotlib's ``autoscale(tight=True)`` showed (``data_view``): every point and error bar,
  the fits and the range lines, without the non-positive values on a log axis; or Plot options' fixed ranges.

Interaction as the image panel's (views.image, whose view box it shares): wheel zoom, left-drag pan, right-drag box
zoom; and the panel's own bar: Home, Back, Show all, Save image… and the cursor readout. The rules of the project
skill ``.claude/skills/pyqtgraph`` hold: PyQt5 imported first, no ``mkQApp``, no OpenGL. Items go straight into the
ViewBox with ``ignoreBounds`` and auto-range off (PlotItem.addItem with auto-range on was quadratic, #475), and are
reused from one drawing to the next.
"""
import os

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets      # PyQt5 first: pyqtgraph takes the binding already imported (skill)
import pyqtgraph as pg
import matplotlib
from matplotlib import colors as mcolors

import mplwidget
from views.image import WHEEL_SETTLE_MS, _TileBox

PT_PX = 100.0 / 72.0      # the canvas drew at figure.dpi 100 (MEASURED): one point was 1.39 pixels
LINE_PT = 1.5             # matplotlib's lines.linewidth (MEASURED)
MARKER_PT = 6.0           # matplotlib's lines.markersize (MEASURED)
EDGE_PT = 1.0             # matplotlib's lines.markeredgewidth
THIN_PT = 0.72            # one pixel: the lines above DETAIL_MAX
DETAIL_MAX = 20           # up to 20 spectra: markers, 1.5 pt lines and a legend entry each; above, 1 px lines, no
#                           markers, the legend collapsed. MEASURED (#475 plan, offscreen, 3022 x 399, 2048 channels):
#                           20 spectra with markers and 2 px lines build in 0.17 s, repaint in 0.06 s and zoom in
#                           0.04 s; 50 take 0.40, 0.16 and 0.10 s. A 2 px line repaints about 10 times slower than a
#                           1 px one (100 spectra: 0.26 against 0.025 s); 300 spectra of 1 px lines build in 0.48 s
FLOOR_DECADES = 100.0     # log axes: values <= 0 drawn this far below the smallest positive value (matplotlib
#                           clips them to 1e-1000). Measured (#475 dry run): at 20 decades a spike's sides slanted
#                           enough that 0.79 of its column showed; at 100 the whole column shows at views of 1e-1,
#                           1e-2 and 1e-3 decades. Left: zoomed to about 2 channels a side leans by (view decades /
#                           100) of a channel, about 0.7 px at 28 px a channel.
MIN_LOG_SPAN = 1e-3       # decades: the narrowest view of a log axis (setLimits), so that the floor always draws
NO_LIMIT = 1e307          # pyqtgraph's own default limits (ViewBox state['limits']), put back on a linear axis
PICK_PT = 5.0             # a line marker's hover reach: matplotlib's pickradius (points)
NEAR_PX = 10.0            # the readout names the spectrum drawn within this many pixels of the mouse
LABEL_SCALE = mplwidget.INDEX_SCALE      # the line markers' labels: 0.85 of the plot's font, as before
MARKER_LINE_PT = 0.9      # the line markers' width and opacity (mplwidget.line_markers)
MARKER_ALPHA = 0.85
TICK_PX = 5               # matplotlib's ticks: 3.5 pt, 4.9 px
GRID_RED = dict(colour='r', style='--', width=0.8)       # the Grid box: ax.grid(color='r', linestyle='--')
GRID_GREY = dict(colour='#b0b0b0', style='-', width=0.8)  # Plot options' grid alone: matplotlib's grid.color
DEFER_HIDDEN = os.environ.get('LSS_READER_DRAW_HIDDEN', '').strip().lower() not in ('1', 'true', 'yes', 'on')
LEGEND_PLACES = mplwidget.PLOT_OPTION_CHOICES['legend_loc']   # by matplotlib's code: 'best' 0, 'upper right' 1, ...
# where each place puts the legend: (the legend's point, the view's point, the offset in pixels)
_ANCHORS = {
    'upper right': ((1, 0), (1, 0), (-10, 10)), 'upper left': ((0, 0), (0, 0), (10, 10)),
    'lower left': ((0, 1), (0, 1), (10, -10)), 'lower right': ((1, 1), (1, 1), (-10, -10)),
    'right': ((1, 0.5), (1, 0.5), (-10, 0)), 'center left': ((0, 0.5), (0, 0.5), (10, 0)),
    'center right': ((1, 0.5), (1, 0.5), (-10, 0)), 'lower center': ((0.5, 1), (0.5, 1), (0, -10)),
    'upper center': ((0.5, 0), (0.5, 0), (0, 10)), 'center': ((0.5, 0.5), (0.5, 0.5), (0, 0)),
}
_STYLES = {'-': QtCore.Qt.PenStyle.SolidLine, '--': QtCore.Qt.PenStyle.DashLine, ':': QtCore.Qt.PenStyle.DotLine,
           '-.': QtCore.Qt.PenStyle.DashDotLine, 'None': QtCore.Qt.PenStyle.NoPen, '': QtCore.Qt.PenStyle.NoPen}
_SYMBOLS = {'o': 'o', 's': 's', '^': 't1', 'D': 'd', '+': '+', 'x': 'x', '.': 'o'}
_KIND_ORDER = {k: i for i, k in enumerate(mplwidget.MARKER_STYLE)}
_NO = (None, '', 'None', 'none')


def cycle_colours():
    """matplotlib's colour cycle as hex: the spectra's colours as the canvas drew them (C0, C1, ...)."""
    cols = matplotlib.rcParams['axes.prop_cycle'].by_key().get('color') or ['C0']
    return [mcolors.to_hex(c) for c in cols]


def _qcolor(c, alpha=None):
    r, g, b, a = mcolors.to_rgba(c, alpha)
    return QtGui.QColor.fromRgbF(r, g, b, a)


def _px(pt):
    return round(float(pt) * PT_PX, 6)       # 0.72 pt is 1.0 px exactly: the fast path for 1 px pens (READ)


def _pen(colour, width_pt, style='-', alpha=None):
    return pg.mkPen(color=_qcolor(colour, alpha), width=_px(width_pt),
                    style=_STYLES.get(style, QtCore.Qt.PenStyle.SolidLine))


def to_log(v, floor):
    """``v`` as drawn on a log axis: log10 of its positive values, ``floor`` (decades) for the others; NaN stays."""
    v = np.asarray(v, float)
    out = np.full(v.shape, float(floor))
    pos = v > 0
    out[pos] = np.log10(v[pos])
    out[np.isnan(v)] = np.nan
    return out


def log_floor(arrays):
    """The floor of a log axis that draws ``arrays``: FLOOR_DECADES below the log10 of their smallest positive value
    (``-FLOOR_DECADES`` when nothing is positive)."""
    low = [float(np.min(a[a > 0])) for a in (np.asarray(x, float) for x in arrays) if np.any(a > 0)]
    return (float(np.log10(min(low))) if low else 0.0) - FLOOR_DECADES


def _span(arrays, log):
    lo, hi = np.inf, -np.inf
    for a in arrays:
        a = np.asarray(a, float)
        a = a[np.isfinite(a)]
        if log:
            a = a[a > 0]
        if a.size:
            lo, hi = min(lo, float(a.min())), max(hi, float(a.max()))
    return (lo, hi) if lo <= hi else None


def nonsingular(lim, log):
    """A view of no width widened as matplotlib's tight autoscale widened it (MEASURED, matplotlib 3.11.2): 5 gives
    4.75 to 5.25, 0 gives -0.05 to 0.05; on a log axis 5 gives 1 to 10 (whole decades)."""
    lo, hi = float(lim[0]), float(lim[1])
    if hi - lo > 1e-12 * max(abs(lo), abs(hi)):
        return lo, hi
    if log:
        d = float(np.log10(lo))
        a, b = (np.floor(d), np.ceil(d)) if d != np.floor(d) else (d - 1.0, d + 1.0)
        return float(10.0 ** a), float(10.0 ** b)
    if lo == 0.0 and hi == 0.0:
        return -0.05, 0.05
    return lo - 0.05 * abs(lo), hi + 0.05 * abs(hi)


def data_view(plot):
    """What matplotlib's ``autoscale(tight=True)`` showed of ``plot`` (a show_plot dict, normalised), as
    ((x0, x1), (y0, y1)): every point, its error bar's ends, the fits, the range lines (x, and 0 to their top on a
    linear y: ``vlines`` entered the autoscale); non-positive values left out on a log axis (MEASURED, #475 plan)."""
    sp, fits, ranges = plot['spectra'], plot['fits'], plot['ranges']
    xs = [s['x'] for s in sp] + [f['x'] for f in fits]
    ys = [a for s in sp for a in (s['y'], s['y'] - s['e'], s['y'] + s['e'])] + [f['y'] for f in fits]
    if ranges is not None:
        xs.append(np.array(ranges[:2], float))
        ys.append(np.array([0.0, ranges[2]], float))
    x = _span(xs, plot['logx']) or ((1.0, 10.0) if plot['logx'] else (0.0, 1.0))
    y = _span(ys, plot['logy']) or ((1.0, 10.0) if plot['logy'] else (0.0, 1.0))
    return nonsingular(x, plot['logx']), nonsingular(y, plot['logy'])


def normalised(plot):
    """``show_plot``'s dict with every key, the arrays as float copies and the colours as hex."""
    p = dict(plot or {})
    sp = []
    for s in p.get('spectra') or []:
        y = np.array(s['y'], float)
        sp.append(dict(x=np.array(s['x'], float), y=y, e=np.array(s.get('e', 0.0), float) * np.ones_like(y),
                       label=str(s.get('label') or '')))
    fits = [dict(x=np.array(f['x'], float), y=np.array(f['y'], float), colour=mcolors.to_hex(f.get('colour', 'k')),
                 style=str(f.get('style', '-')), width=float(f.get('width', LINE_PT)), name=str(f.get('name') or ''),
                 legend=bool(f.get('legend', False)), z=float(f.get('z', 2.0)), key=f.get('key'))
            for f in p.get('fits') or []]
    r, res = p.get('ranges'), p.get('residuals')
    return dict(spectra=sp, fits=fits, ranges=None if r is None else tuple(float(v) for v in r),
                residuals=None if res is None else dict(x=np.array(res['x'], float), r=np.array(res['r'], float)),
                logx=bool(p.get('logx')), logy=bool(p.get('logy')), grid=bool(p.get('grid')),
                legend=bool(p.get('legend')), legend_loc=int(p.get('legend_loc') or 1),
                title=str(p.get('title') or ''), xlabel=str(p.get('xlabel') or ''), ylabel=str(p.get('ylabel') or ''))


def styled(st, rule, linewidth=0.0, markersize=0.0):
    """A curve's style after the tab's line width and marker size, then its curve rule, as mplwidget._style_curve
    styled a matplotlib line: {'colour', 'width' (points), 'style', 'marker', 'size' (points)}."""
    st, rule, AS = dict(st), rule or {}, mplwidget.AS_DRAWN
    if linewidth:
        st['width'] = float(linewidth)
    if markersize:
        st['size'] = float(markersize)
    if rule.get('linewidth') not in (None, 0, 0.0, AS):
        st['width'] = float(rule['linewidth'])
    if rule.get('markersize') not in (None, 0, 0.0, AS):
        st['size'] = float(rule['markersize'])
    if rule.get('color') not in (None, '', AS):
        st['colour'] = mcolors.to_hex(rule['color'])
    if rule.get('linestyle') not in (None, '', AS):
        st['style'] = str(rule['linestyle'])
    if rule.get('marker') not in (None, '', AS):
        st['marker'] = str(rule['marker'])
    return st


def _decimals(values, most=12):
    """The fewest decimals that write every one of ``values`` exactly (to 1e-9 of its size)."""
    for p in range(most + 1):
        if all(abs(round(v, p) - v) <= 1e-9 * max(1.0, abs(v)) for v in values):
            return p
    return most


class _Axis(pg.AxisItem):
    """An axis whose ticks follow Plot options (F112): about ``nbins`` labelled ticks on a linear axis (matplotlib's
    MaxNLocator; minor ticks as its AutoMinorLocator), and the numbers 'plain' or 'scientific' (None: pyqtgraph's)."""

    def __init__(self, orientation):
        super().__init__(orientation)
        self.enableAutoSIPrefix(False)
        self.nbins = None
        self.ticknum = None

    def tickSpacing(self, minVal, maxVal, size):
        if self.nbins and not self.logMode and maxVal > minVal:
            from matplotlib.ticker import MaxNLocator
            t = MaxNLocator(nbins=int(self.nbins)).tick_values(minVal, maxVal)
            if len(t) > 1:
                major = float(t[1] - t[0])
                m = major / 10.0 ** np.floor(np.log10(major))
                minor = major / (5.0 if np.isclose(m, [1.0, 2.5, 5.0, 10.0]).any() else 4.0)
                return [(major, 0.0), (minor, 0.0)]
        return super().tickSpacing(minVal, maxVal, size)

    def tickStrings(self, values, scale, spacing):
        if self.logMode or self.ticknum is None or not len(values):
            return super().tickStrings(values, scale, spacing)
        vals = [float(v) * scale for v in values]
        if self.ticknum == 'plain':
            p = _decimals(vals)
            return ['%.*f' % (p, v) for v in vals]
        big = max(abs(v) for v in vals) or 1.0
        e = int(np.floor(np.log10(big)))
        p = _decimals([v / 10.0 ** e for v in vals], most=6)
        return [('%.*fe%d' % (p, v / 10.0 ** e, e)) for v in vals]


class SpectraPanel(QtWidgets.QWidget):
    """The spectra, their fits and overlays on one plot, with a residual strip above it when asked for.

    The window's calls: show_plot, set_markers, clear; view_range, set_view_range, user_zoom, home, back, show_all,
    flush_report, repaint_now; and state() for saving and tests. For Plot options (plotoptions.py, F114) it says
    plot_id, drawn_texts, curve_names, scales, and reads the tab's options from ``plot_options`` (a callable the window
    sets, as on the matplotlib canvases) at every drawing.

    Signals:

    - ``cursor(x, y, label)``: the mouse is over the plot at (x, y) (data units), nearest the spectrum ``label`` (''
      for none within NEAR_PX). Sent once as cursor(nan, nan, '') when the mouse leaves the plot.
    - ``view_changed(range, how)``: a move by the user has ended: ((x0, x1), (y0, y1)) in data units, and 'drag',
      'box', 'wheel' (once the wheel has stopped for WHEEL_SETTLE_MS), 'home', 'back' or 'all'. The program's own
      views (show_plot, set_view_range) are never reported.
    - ``save_requested()``: Save image… was pressed (the window asks for the file: views.spectra_save draws it)."""

    cursor = QtCore.pyqtSignal(float, float, str)
    view_changed = QtCore.pyqtSignal(object, str)
    save_requested = QtCore.pyqtSignal()

    def __init__(self, parent=None, name='spectra', plot_key='spectra'):
        super().__init__(parent)
        self.plot_options = None              # the tab's options (F112), a callable set by the window
        self._plot_key = str(plot_key)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground('w')
        self._title = self.glw.addLabel('', row=0, col=0)
        self.vb = _TileBox(self, 0)           # views.image's box: wheel zoom, left-drag pan, right-drag box zoom
        self.vb.disableAutoRange()            # every view is set here (data_view, Home): none of pyqtgraph's own
        self.plot = pg.PlotItem(viewBox=self.vb, axisItems={s: _Axis(s) for s in ('bottom', 'left', 'top', 'right')})
        self.plot.hideButtons()               # no auto-range "A" button: Show all is the panel's
        self.plot.setMenuEnabled(False)       # no pyqtgraph menu: the window's Plot options set the plot
        self.glw.addItem(self.plot, row=2, col=0)
        self.rvb = pg.ViewBox(enableMenu=False)
        self.rvb.setMouseEnabled(False, False)
        self.rvb.disableAutoRange()
        self.res = pg.PlotItem(viewBox=self.rvb, axisItems={s: _Axis(s) for s in ('bottom', 'left')})
        self.res.hideButtons()
        self.res.setMenuEnabled(False)
        self.res.setXLink(self.plot)
        self.res.getAxis('bottom').setStyle(showValues=False)
        self.res_points = pg.ScatterPlotItem()
        self.res_zero = pg.InfiniteLine(pos=0.0, angle=0, movable=False)
        self.rvb.addItem(self.res_zero, ignoreBounds=True)
        self.rvb.addItem(self.res_points, ignoreBounds=True)
        self._res_shown = False
        self.glw.ci.layout.setRowStretchFactor(2, 82)      # the strip, when shown, 18 (residuals.SIZE)
        self.ranges = [pg.InfiniteLine(angle=90, movable=False) for _ in range(2)]
        for line in self.ranges:
            line.setZValue(3.05)             # vlines (zorder 2, drawn after the spectra): over them, under the fits
            line.setVisible(False)
            self.vb.addItem(line, ignoreBounds=True)
        self._pool = []          # per spectrum (bars, line, symbols), reused from one drawing to the next
        self._fit_items = []
        self._marker_items = []  # (line, label, marker): the line markers on show
        self._legend = None
        self._legend_proxies = []
        self._markers = []
        self._plot = normalised({})
        self._view_req = 'all'
        self._applied = None
        self._dirty = False
        self._styles = []
        self._drawn = []         # per spectrum (x, y) as drawn (log10 on a log axis): the readout's nearest spectrum
        self._floor = (None, None)
        self._home = self._all = ((0.0, 1.0), (0.0, 1.0))
        self._history = []
        self._settled = None
        self._opts = dict(mplwidget.PLOT_OPTION_DEFAULTS)
        self._texts = dict(title='', x='', y='')
        self._legend_state = dict(shown=False, loc=1, frame=False, entries=[])
        self._grid_state = dict(shown=False, minor=False, colour='', style='')
        self._base_pt = float(matplotlib.rcParams['font.size'])
        self._wheel = QtCore.QTimer(self)
        self._wheel.setSingleShot(True)
        self._wheel.setInterval(WHEEL_SETTLE_MS)
        self._wheel.timeout.connect(self._report)
        self._pending = None
        self._on_plot = False
        self.tip_shown = ''      # the line marker's tooltip shown now (as MplCanvas._lss_shown_tip)
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(4, 0, 4, 0)
        self.home_button = self._button(name + 'HomePushButton', 'Home', self.home,
                                        'The plot as drawn: every point, or the fixed ranges set in Plot options. '
                                        'The wheel zooms, a left-drag pans, a right-drag zooms to a box.')
        self.back_button = self._button(name + 'BackPushButton', 'Back', self.back,
                                        'The view before your last zoom, pan, Home or Show all')
        self.all_button = self._button(name + 'ShowAllPushButton', 'Show all', self.show_all,
                                       'Every point drawn, whatever the fixed ranges of Plot options (the image '
                                       'panel\'s Fit all; named apart from the Fit All fit)')
        self.save_button = self._button(name + 'SaveImagePushButton', 'Save image…', self.save_requested.emit,
                                        'Save the plot as drawn (PNG, PDF or SVG): matplotlib draws the file from what '
                                        'is shown, with the view, the legend and Plot options as on screen. The '
                                        'readout is not in the file.')
        for b in (self.home_button, self.back_button, self.all_button, self.save_button):
            bar.addWidget(b)
        self.readout = QtWidgets.QLabel('')
        self.readout.setObjectName(name + 'CursorLabel')
        self.readout.setToolTip('Where the mouse is, in the plot\'s units, and the spectrum drawn nearest it (within '
                                '%g pixels)' % NEAR_PX)
        bar.addWidget(self.readout, 1)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(self.glw, 1)
        lay.addLayout(bar)
        self.glw.scene().sigMouseMoved.connect(self._mouse)
        self.glw.viewport().installEventFilter(self)
        self.vb.sigRangeChanged.connect(self._place_markers)
        self._apply()

    def _button(self, name, text, slot, tip):
        b = QtWidgets.QPushButton(text)
        b.setObjectName(name)
        b.setToolTip(tip)
        b.clicked.connect(lambda _c=False: slot())
        return b

    # ---- what is drawn
    def show_plot(self, plot, view='all'):
        """Draw ``plot`` and show ``view``: 'all' (every point drawn: matplotlib's tight autoscale of before), 'home'
        (that, or Plot options' fixed ranges: a new drawing), 'keep' (the view shown now, while the log scales stay;
        else 'all'), or ((x0, x1), (y0, y1)) in data units. On a tab behind another in a shown window the drawing waits
        until the panel is shown (#415, as the matplotlib canvases; LSS_READER_DRAW_HIDDEN=1 draws at once).

        ``plot``, a dict: spectra [{x, y, e, label}] (y and e times the Offset factor), fits [{x, y, colour, style,
        width (points), name, legend (its name in the legend), z (matplotlib's zorder), key}], ranges (left, right,
        top) or None, residuals {x, r} or None, logx, logy, grid, legend, legend_loc (matplotlib's code, 1 to 10),
        title, xlabel, ylabel. A missing key is none, off or ''."""
        self.flush_report()
        self._plot = normalised(plot)
        self._view_req = view
        self._later_or_now()

    def set_markers(self, markers):
        """The line markers (#170): dicts with energy (on the plot's x axis), label, kind and tip, as
        lss_core.fitcore.xrf_lines.markers gives them; [] for none. They never change the view or the legend."""
        self._markers = [dict(m) for m in markers or []]
        if self._dirty or self._deferred():
            self._dirty = True
            return
        self._draw_markers()
        self._place_markers()

    def clear(self):
        """Nothing drawn."""
        self._markers = []
        self.show_plot({}, view='all')

    def _deferred(self):
        try:
            win = self.window()
            return DEFER_HIDDEN and win is not self and win.isVisible() and not self.isVisible()
        except RuntimeError:                  # the Qt object is already deleted
            return False

    def _later_or_now(self):
        if self._deferred():
            self._dirty = True                # #415: drawn when shown
            return
        self._apply()

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._dirty:
            self._apply()

    def repaint_now(self):
        """Paint the plot now (the legacy Fit All steps through the spectra without returning to the event loop)."""
        if not self._dirty:
            self.glw.viewport().repaint()

    def _options(self):
        get = self.plot_options
        opts = None
        try:
            opts = get() if callable(get) else None
        except Exception:                     # a style must never stop a plot: logged, drawn as it is
            import logging
            logging.getLogger('lss_reader').exception('plot options not read')
        return dict(mplwidget.PLOT_OPTION_DEFAULTS, **(opts or {}))

    def _apply(self):
        self._dirty = False
        p = self._plot
        before = self.view_range() if self._applied is not None else None
        keep = (self._view_req == 'keep' and self._applied is not None
                and (self._applied['logx'], self._applied['logy']) == (p['logx'], p['logy']))
        self._opts = opts = self._options()
        self._style_curves(p, opts)
        sp = p['spectra']
        if p['logx']:
            self._floor = (log_floor([s['x'] for s in sp] + [f['x'] for f in p['fits']]
                                     + ([np.array(p['ranges'][:2])] if p['ranges'] else [])), self._floor[1])
        else:
            self._floor = (None, self._floor[1])
        if p['logy']:
            ys = [a for s in sp for a in (s['y'], s['y'] - s['e'], s['y'] + s['e'])] + [f['y'] for f in p['fits']]
            self._floor = (self._floor[0], log_floor(ys + ([np.array([p['ranges'][2]])] if p['ranges'] else [])))
        else:
            self._floor = (self._floor[0], None)
        self._draw_spectra(p)
        self._draw_fits(p)
        self._draw_ranges(p)
        self._draw_residuals(p)
        self._axes(p, opts)
        self._draw_legend(p, opts)
        self._all = data_view(p)
        self._home = self._fixed(self._all, p, opts)
        req = self._view_req
        if keep:
            target = before
        elif req == 'home':
            target = self._home
        elif isinstance(req, (tuple, list)):
            target = ((float(req[0][0]), float(req[0][1])), (float(req[1][0]), float(req[1][1])))
        else:
            target = self._all
        if not keep:
            self._history = []
        self._limits()
        self._set_view(target)
        self._settled = self.view_range()
        self._applied = dict(logx=p['logx'], logy=p['logy'])
        self._draw_markers()
        self._place_markers()
        self._update_buttons()

    def _style_curves(self, p, opts):
        detail = len(p['spectra']) <= DETAIL_MAX
        cyc = cycle_colours()
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        rules = [r for r in entry.get('curves') or [] if mplwidget.curve_rule_set(r)]
        lw, ms = float(opts.get('linewidth') or 0), float(opts.get('markersize') or 0)
        out = []
        for k, s in enumerate(p['spectra']):
            st = dict(colour=cyc[k % len(cyc)], width=LINE_PT if detail else THIN_PT, style='-',
                      marker='o' if detail else 'None', size=MARKER_PT)
            out.append(styled(st, mplwidget._rule_for(rules, k + 1, s['label']), lw, ms))
        n = len(out)
        for j, f in enumerate(p['fits']):
            st = dict(colour=f['colour'], width=f['width'], style=f['style'], marker='None', size=MARKER_PT)
            out.append(styled(st, mplwidget._rule_for(rules, n + j + 1, f['name']), lw, ms))
        self._styles = out

    def _x(self, v):
        return np.asarray(v, float) if self._floor[0] is None else to_log(v, self._floor[0])

    def _y(self, v):
        return np.asarray(v, float) if self._floor[1] is None else to_log(v, self._floor[1])

    def _draw_spectra(self, p):
        sp = p['spectra']
        while len(self._pool) < len(sp):
            items = (pg.PlotCurveItem(connect='pairs'), pg.PlotCurveItem(), pg.ScatterPlotItem())
            for it, z in zip(items, (2.9, 3.0, 3.0)):     # matplotlib's zorders + 1: bars 1.9, lines 2
                it.setZValue(z)
                self.vb.addItem(it, ignoreBounds=True)   # straight in, no auto-range (skill; #475)
            self._pool.append(items)
        self._drawn = []
        for k, (bars, line, sym) in enumerate(self._pool):
            if k >= len(sp):
                for it in (bars, line, sym):
                    if it.isVisible():
                        it.setVisible(False)
                        it.setData(x=np.zeros(0), y=np.zeros(0))
                continue
            s, st = sp[k], self._styles[k]
            dx, dy = self._x(s['x']), self._y(s['y'])
            bx = np.repeat(dx, 2)
            by = np.empty(2 * len(dy))
            by[0::2], by[1::2] = s['y'] - s['e'], s['y'] + s['e']
            by = self._y(by)
            ok = np.isfinite(bx) & np.isfinite(by)
            if not ok.all():
                ok = np.repeat(ok.reshape(-1, 2).all(axis=1), 2)
                bx, by = bx[ok], by[ok]
            bars.setData(bx, by, pen=_pen(st['colour'], st['width']))      # the bars: solid, its colour and width
            finite = bool(np.isfinite(dx).all() and np.isfinite(dy).all())
            line.setData(dx, dy, pen=_pen(st['colour'], st['width'], st['style']),
                         connect='all' if finite else 'finite')
            if st['marker'] not in _NO:
                size = _px(st['size']) * (0.5 if st['marker'] == '.' else 1.0)
                sym.setData(dx, dy, symbol=_SYMBOLS.get(st['marker'], 'o'), size=size,
                            pen=pg.mkPen(_qcolor(st['colour']), width=_px(EDGE_PT)),
                            brush=pg.mkBrush(_qcolor(st['colour'])))
                sym.setVisible(True)
            elif sym.isVisible():
                sym.clear()
                sym.setVisible(False)
            bars.setVisible(True)
            line.setVisible(True)
            self._drawn.append((dx, dy))

    def _draw_fits(self, p):
        fits = p['fits']
        while len(self._fit_items) < len(fits):
            it = pg.PlotCurveItem()
            self.vb.addItem(it, ignoreBounds=True)
            self._fit_items.append(it)
        n = len(p['spectra'])
        for j, it in enumerate(self._fit_items):
            if j >= len(fits):
                it.setVisible(False)
                continue
            f, st = fits[j], self._styles[n + j]
            it.setZValue(f['z'] + 1.0)                    # matplotlib's zorder + 1, as the spectra
            it.setData(self._x(f['x']), self._y(f['y']), pen=_pen(st['colour'], st['width'], st['style']),
                       connect='finite')
            it.setVisible(True)

    def _draw_ranges(self, p):
        r = p['ranges']
        for k, line in enumerate(self.ranges):
            if r is None:
                line.setVisible(False)
                continue
            line.setPen(_pen('k', LINE_PT))
            line.setValue(float(self._x(np.array([r[k]]))[0]))
            line.setVisible(True)

    def _draw_residuals(self, p):
        res = p['residuals']
        if res is None:
            if self._res_shown:
                self.glw.ci.removeItem(self.res)
                self.glw.ci.layout.setRowStretchFactor(1, 0)       # measured: else the empty row keeps its share
                self.glw.ci.layout.setRowSpacing(1, 0)             # and its 6 px gap, once it has held an item
                self._res_shown = False
            self.res_points.clear()
            return
        if not self._res_shown:
            self.glw.addItem(self.res, row=1, col=0)
            self.glw.ci.layout.setRowStretchFactor(1, 18)
            self.glw.ci.layout.setRowSpacing(1, self.glw.ci.layout.verticalSpacing())
            self._res_shown = True
        x, r = self._x(res['x']), np.asarray(res['r'], float)
        self.res_points.setData(x, r, symbol='o', size=_px(3.0), pen=pg.mkPen(_qcolor('r')),
                                brush=pg.mkBrush(_qcolor('r')))      # residuals.draw: 'o', 3 pt, the fit's colour
        self.res_zero.setPen(_pen('0.5', 0.8))                       # its zero line: grey, 0.8 pt
        good = r[np.isfinite(r)]
        lo, hi = (min(0.0, float(good.min())), max(0.0, float(good.max()))) if good.size else (-1.0, 1.0)
        pad = 0.05 * (hi - lo) if hi > lo else 1.0                   # matplotlib's 5 % margins
        self.rvb.setYRange(lo - pad, hi + pad, padding=0)

    def _axes(self, p, opts):
        AS = mplwidget.AS_DRAWN
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        names = {k: v for k, v in (entry.get('labels') or {}).items() if v}
        base = float(opts.get('font') or 0) or float(matplotlib.rcParams['font.size'])
        self._base_pt = base
        hidden = opts.get('titles') == 'hidden'
        self._texts = dict(title='' if hidden else names.get(p['title'], p['title']),
                           x=names.get(p['xlabel'], p['xlabel']), y=names.get(p['ylabel'], p['ylabel']))
        self._title.setText(self._texts['title'], color='k', size='%gpt' % (1.2 * base))
        self._title.setVisible(bool(self._texts['title']))
        self._title.setMaximumHeight(16777215 if self._texts['title'] else 0)
        font = QtGui.QFont()
        font.setPointSizeF(base)
        style = {'color': 'k', 'font-size': '%gpt' % base}
        self.plot.setLabel('bottom', self._texts['x'], **style)
        self.plot.setLabel('left', self._texts['y'], **style)
        grid_opt = opts.get('grid', AS)
        grid = (p['grid'] and grid_opt != 'off') or grid_opt in ('major', 'major and minor')
        g = GRID_RED if p['grid'] else GRID_GREY
        minor_opt = opts.get('minor', AS)
        mirror = opts.get('mirror', AS) == 'on'
        direction = opts.get('direction', AS)
        length = -TICK_PX if direction == 'in' else TICK_PX           # 'in and out': out (one side only)
        nbins = None if opts.get('major', AS) == AS else int(opts['major'])
        ticknum = None if opts.get('ticknum', AS) == AS else opts['ticknum']
        self._grid_state = dict(shown=bool(grid), minor=grid_opt == 'major and minor', colour=g['colour'],
                                style=g['style'])
        for side in ('bottom', 'left', 'top', 'right'):
            ax = self.plot.getAxis(side)
            log = p['logx'] if side in ('bottom', 'top') else p['logy']
            ax.setLogMode(log)
            if minor_opt == 'on' or grid_opt == 'major and minor':
                level = 1
            elif minor_opt == 'off' or (grid and grid_opt != 'major and minor'):
                level = 0
            else:
                level = 1 if log else 0                                # matplotlib: minor ticks on log axes only
            ax.nbins, ax.ticknum = nbins, ticknum
            ax.setPen('k')
            ax.setTextPen('k')
            ax.setStyle(tickLength=length, maxTickLevel=level, tickFont=font)
            if side in ('bottom', 'left'):
                ax.setGrid(255 if grid else False)
                ax.setTickPen(_pen(g['colour'], g['width'], g['style']) if grid else pg.mkPen('k'))
            else:
                ax.setStyle(showValues=False)
        self.plot.showAxis('top', mirror)
        self.plot.showAxis('right', mirror)
        rb = self.res.getAxis('bottom')
        rb.setLogMode(p['logx'])
        rl = self.res.getAxis('left')
        small = QtGui.QFont()
        small.setPointSizeF(0.83 * base)                              # residuals.draw: 'small'
        for ax in (rb, rl):
            ax.setPen('k')
            ax.setTextPen('k')
            ax.setStyle(tickFont=small, tickLength=length)
        self.res.setLabel('left', '(y−fit)/σ', **{'color': 'k', 'font-size': '%gpt' % (0.83 * base)})

    def _draw_legend(self, p, opts):
        AS = mplwidget.AS_DRAWN
        want = opts.get('legend', AS)
        shown = (p['legend'] and want != 'hidden') or want == 'shown'
        loc = p['legend_loc']
        if want == 'shown':
            name = opts.get('legend_loc') or 'best'
            loc = LEGEND_PLACES.index(name) if name in LEGEND_PLACES else 0
        loc = loc if 1 <= loc < len(LEGEND_PLACES) else 1                # 'best': upper right (no 'best' here)
        frame = opts.get('legend_frame', AS) == 'on'
        entries = []
        sp = p['spectra']
        n = len(sp)
        rows = list(range(n)) if n <= DETAIL_MAX else [0, None, n - 1]
        for k in rows:
            if k is None:
                entries.append(dict(label='… %d more' % (n - 2), colour=None, style='None', width=0.0,
                                    marker='None', size=0.0))
            elif sp[k]['label']:
                entries.append(dict(label=sp[k]['label'], **self._styles[k]))
        for j, f in enumerate(p['fits']):
            if f['legend'] and f['name']:
                entries.append(dict(label=f['name'], **self._styles[n + j]))
        shown = bool(shown and entries)
        self._legend_state = dict(shown=shown, loc=loc, frame=frame, entries=entries if shown else [],
                                  collapsed=shown and n > DETAIL_MAX)
        if self._legend is not None:
            self._legend.scene() and self._legend.scene().removeItem(self._legend)
            self._legend.setParentItem(None)
            self._legend = None
        self._legend_proxies = []
        if not shown:
            return
        leg = pg.LegendItem(offset=None, labelTextColor='k', labelTextSize='%gpt' % self._base_pt, frame=frame,
                            pen=pg.mkPen('#cccccc') if frame else None,
                            brush=pg.mkBrush(255, 255, 255, 204) if frame else None)
        leg.setParentItem(self.vb)
        leg.setZValue(50)
        item, parent, offset = _ANCHORS[LEGEND_PLACES[loc]]
        leg.anchor(itemPos=item, parentPos=parent, offset=offset)
        for e in entries:
            if e['colour'] is None:
                proxy = pg.PlotDataItem([0.0], [0.0], pen=None)
            else:
                marker = e['marker'] not in _NO
                proxy = pg.PlotDataItem([0.0], [0.0], pen=_pen(e['colour'], e['width'], e['style']),
                                        symbol=_SYMBOLS.get(e['marker'], 'o') if marker else None,
                                        symbolSize=_px(e['size']), symbolPen=pg.mkPen(_qcolor(e['colour'])),
                                        symbolBrush=pg.mkBrush(_qcolor(e['colour'])))
            self._legend_proxies.append(proxy)
            leg.addItem(proxy, e['label'])
        self._legend = leg

    def _fixed(self, view, p, opts):
        """``view`` with Plot options' fixed ranges (This plot) in place of its own, where they are valid."""
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        out = list(view)
        for i, (key, log) in enumerate((('xlim', p['logx']), ('ylim', p['logy']))):
            lim = entry.get(key)
            try:
                a, b = sorted(float(v) for v in lim)
            except (TypeError, ValueError):
                continue
            if a != b and np.isfinite(a) and np.isfinite(b) and (a > 0 or not log):
                out[i] = (a, b)
        return tuple(out)

    def _limits(self):
        fx, fy = self._floor                                       # zooming out stops one decade above the floor
        self.vb.setLimits(xMin=-NO_LIMIT if fx is None else fx + 1.0, minXRange=None if fx is None else MIN_LOG_SPAN,
                          yMin=-NO_LIMIT if fy is None else fy + 1.0, minYRange=None if fy is None else MIN_LOG_SPAN)

    # ---- the line markers (#170)
    def _draw_markers(self):
        for line, label, _m in self._marker_items:
            self.vb.removeItem(line)
            self.vb.removeItem(label)
        self._marker_items = []
        font = QtGui.QFont()
        font.setPointSizeF(LABEL_SCALE * self._base_pt)
        for m in self._markers:
            st = mplwidget.MARKER_STYLE.get(m.get('kind'), mplwidget.MARKER_STYLE['line'])
            x = float(self._x(np.array([float(m['energy'])]))[0])
            line = pg.InfiniteLine(pos=x, angle=90, movable=False,
                                   pen=_pen(st['color'], MARKER_LINE_PT, st['linestyle'], alpha=MARKER_ALPHA))
            line.setZValue(2.5)                                       # zorder 1.5: under the spectra
            line._lss_tip = m.get('tip', '')
            label = pg.TextItem(str(m.get('label', '')), color=_qcolor(st['color']), anchor=(1, 0), angle=90,
                                fill=pg.mkBrush(255, 255, 255, 170))   # upright, its top at the view's top
            label.setFont(font)
            label.setZValue(4.0)
            label._lss_tip = m.get('tip', '')
            self.vb.addItem(line, ignoreBounds=True)
            self.vb.addItem(label, ignoreBounds=True)
            self._marker_items.append((line, label, dict(m, x=x)))

    def _place_markers(self, *_a):
        """The labels that fit at this zoom shown, at the top of their lines; the others hidden (element lines first,
        then the elastic and Compton lines, then the escapes, each kind in order: mplwidget.declutter_line_markers)."""
        if not self._marker_items:
            return
        (x0, x1), (y0, y1) = self.vb.viewRange()
        w, h = max(self.vb.width(), 1.0), max(self.vb.height(), 1.0)
        kx = w / (x1 - x0) if x1 > x0 else 0.0
        size = LABEL_SCALE * self._base_pt
        placed = []
        order = sorted(range(len(self._marker_items)),
                       key=lambda i: (_KIND_ORDER.get(self._marker_items[i][2].get('kind'), 0), i))
        for i in order:
            _line, label, m = self._marker_items[i]
            px = (m['x'] - x0) * kx
            wl = 1.1 * size * PT_PX                                   # an upright label's width: one line of text
            xl = px + 2.0 * PT_PX
            ok = (np.isfinite(px) and -0.5 <= px <= w + 0.5 and xl + wl <= w + 1
                  and all(xl + wl <= a or b <= xl for a, b in placed))
            label.setVisible(bool(ok))
            if ok:
                placed.append((xl, xl + wl))
                label.setPos(x0 + xl / kx, y1 - 3.0 * PT_PX * (y1 - y0) / h)

    def marker_tip_at(self, pos):
        """The tooltip of the line marker at the scene point ``pos``: a shown label there, else the line nearest in
        x within PICK_PT points; '' for none."""
        if not self.vb.sceneBoundingRect().contains(pos):
            return ''
        for _line, label, m in self._marker_items:
            if label.isVisible() and label.sceneBoundingRect().contains(pos):
                return m.get('tip', '')
        (x0, x1), _y = self.vb.viewRange()
        kx = self.vb.width() / (x1 - x0) if x1 > x0 else 0.0
        x = self.vb.mapSceneToView(pos).x()
        best = min(((abs(m['x'] - x) * kx, m.get('tip', '')) for _l, _t, m in self._marker_items), default=None)
        return best[1] if best is not None and best[0] <= PICK_PT * PT_PX else ''

    # ---- the view
    def plot_id(self):
        """This plot's key in the tab's options (mplwidget.plot_id): the window's, kept from before #475 so that the
        options set then still apply."""
        return mplwidget.plot_id(self._plot_key, 0)

    def drawn_texts(self):
        """{'title', 'x', 'y'}: the title and axis names as drawn, before Plot options' renames (plotoptions.py)."""
        p = self._plot
        return dict(title=p['title'], x=p['xlabel'], y=p['ylabel'])

    def curve_names(self):
        """The curves a Plot options rule can style, in order: the spectra, then the fits (mplwidget.data_curves)."""
        return [s['label'] for s in self._plot['spectra']] + [f['name'] for f in self._plot['fits']]

    def scales(self):
        """('linear' or 'log', 'linear' or 'log'): the x and y scales, as matplotlib's get_xscale and get_yscale."""
        p = self._plot
        return ('log' if p['logx'] else 'linear', 'log' if p['logy'] else 'linear')

    def _to_view(self, r):
        out = []
        for (a, b), floor in zip(r, self._floor):
            if floor is not None:
                a, b = (float(np.log10(v)) if v > 0 else None for v in (a, b))
                if a is None or b is None:
                    return None
            out.append((float(a), float(b)))
        return out

    def _set_view(self, r):
        v = self._to_view(r) or self._to_view(self._all)
        self.vb.setRange(xRange=v[0], yRange=v[1], padding=0)

    def view_range(self):
        """((x0, x1), (y0, y1)) shown, in data units (10 ** the view on a log axis), as matplotlib's limits."""
        (x0, x1), (y0, y1) = self.vb.viewRange()
        out = []
        for (a, b), floor in zip(((x0, x1), (y0, y1)), self._floor):
            out.append((10.0 ** a, 10.0 ** b) if floor is not None else (float(a), float(b)))
        return tuple(out)

    def set_view_range(self, r):
        """Show ((x0, x1), (y0, y1)) (data units). The program's own change: never reported, but a report still
        pending is sent first (flush_report)."""
        self.flush_report()
        self._set_view(r)
        self._settled = self.view_range()

    def user_zoom(self, r, how='box'):
        """What a zoom or pan by the user to ((x0, x1), (y0, y1)) does: shown and reported (view_changed). For tests
        and scripts; the mouse comes here through the view box."""
        self._set_view(r)
        self._user_moved(0, how)

    def home(self):
        self._go(self._home, 'home')

    def show_all(self):
        self._go(self._all, 'all')

    def back(self):
        self.flush_report()
        if not self._history:
            return
        r = self._history.pop()
        self._set_view(r)
        self._settled = self.view_range()
        self._update_buttons()
        self.view_changed.emit(self._settled, 'back')

    def _go(self, r, how):
        self.flush_report()
        self._set_view(r)
        self._moved_to(self.view_range(), how)

    def _moved_to(self, r, how):
        if self._settled is not None and r != self._settled:
            self._history.append(self._settled)
        self._settled = r
        self._update_buttons()
        self.view_changed.emit(r, how)

    def _update_buttons(self):
        self.back_button.setEnabled(bool(self._history))
        self.save_button.setEnabled(bool(self._plot['spectra']))

    def _user_moved(self, k, how):
        """The user moved the view (views.image._TileBox calls this): a 'drag' or 'box' is reported at once, a wheel's
        once it has stopped, a pan in progress ('panning') when it ends (as ImagePanel._user_moved)."""
        r = self.view_range()
        if how == 'wheel':
            self._pending = (r, 'wheel')
            self._wheel.start()
        elif how == 'panning':
            if self._pending is not None and self._pending[1] == 'wheel':
                self.flush_report()
            self._pending = (r, 'drag')
        else:
            if self._pending is not None and self._pending[1] == 'drag':
                self._pending = None
            self.flush_report()
            self._moved_to(r, how)

    def flush_report(self):
        """Send a report still pending (a wheel's, or a pan's in progress) at once."""
        self._wheel.stop()
        self._report()

    def _report(self):
        pending, self._pending = self._pending, None
        if pending is not None:
            self._moved_to(*pending)

    # ---- the mouse
    def nearest(self, x, y):
        """The label of the spectrum drawn nearest the data point (x, y) on screen, within NEAR_PX pixels; ''."""
        if not self._drawn:
            return ''
        (vx0, vx1), (vy0, vy1) = self.vb.viewRange()
        ky = self.vb.height() / (vy1 - vy0) if vy1 > vy0 else 0.0
        xd = float(self._x(np.array([x]))[0])
        yd = float(self._y(np.array([y]))[0])
        best, label = NEAR_PX, ''
        for (dx, dy), s in zip(self._drawn, self._plot['spectra']):
            if not len(dx):
                continue
            i = int(np.clip(np.searchsorted(dx, xd), 1, len(dx) - 1)) if len(dx) > 1 else 0
            for j in {max(i - 1, 0), i}:
                d = abs(dy[j] - yd) * ky
                if np.isfinite(d) and d <= best:
                    best, label = d, s['label']
        return label

    def _mouse(self, pos):
        if self.vb.sceneBoundingRect().contains(pos):
            p = self.vb.mapSceneToView(pos)
            x = 10.0 ** p.x() if self._floor[0] is not None else float(p.x())
            y = 10.0 ** p.y() if self._floor[1] is not None else float(p.y())
            label = self.nearest(x, y)
            self._on_plot = True
            self.readout.setText('x = %.6g, y = %.4g%s' % (x, y, ('   ' + label) if label else ''))
            self.cursor.emit(x, y, label)
            self._show_tip(self.marker_tip_at(pos))
        else:
            self._left()

    def _left(self):
        self._show_tip('')
        if self._on_plot:
            self._on_plot = False
            self.readout.setText('')
            self.cursor.emit(float('nan'), float('nan'), '')

    def _show_tip(self, tip):
        if tip == self.tip_shown:
            return
        self.tip_shown = tip
        if tip:
            QtWidgets.QToolTip.showText(QtGui.QCursor.pos(), tip, self.glw)
        else:
            QtWidgets.QToolTip.hideText()

    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Leave:
            self._left()
        return super().eventFilter(obj, ev)

    # ---- for saving and tests
    def state(self):
        """What is shown, as plain values (views.spectra_save draws a file from it): the spectra and fits with their
        drawn styles, the range lines, the residuals, the line markers (each with 'shown', its label shown), the
        scales, grid and legend as drawn, the texts drawn and shown, the view, Home's view and Show all's, the log
        floors (decades, None on a linear axis), the panel's size in pixels, the base font and the options used."""
        if self._dirty:
            self._apply()
        p = self._plot
        n = len(p['spectra'])
        spectra = [dict(s, **self._styles[k]) for k, s in enumerate(p['spectra'])]
        fits = [dict(f, **self._styles[n + j]) for j, f in enumerate(p['fits'])]
        shown = {id(m): label.isVisible() for _l, label, m in self._marker_items}
        markers = [dict(m, shown=shown.get(id(m), False)) for _l, _t, m in self._marker_items]
        return dict(spectra=spectra, fits=fits, ranges=p['ranges'], residuals=p['residuals'], markers=markers,
                    logx=p['logx'], logy=p['logy'], grid=dict(self._grid_state), legend=dict(self._legend_state),
                    title=p['title'], xlabel=p['xlabel'], ylabel=p['ylabel'], texts=dict(self._texts),
                    view=self.view_range(), home=self._home, all=self._all, floor=self._floor,
                    detail=n <= DETAIL_MAX, size_px=(self.glw.width(), self.glw.height()), font=self._base_pt,
                    options=dict(self._opts), plot_id=self.plot_id())
```

- [ ] **Step 5: Run the tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_views_spectra.py tests/test_views_image.py
```

Expected: `tests/test_views_spectra.py` 12 passed (MEASURED in the dry run), and the image panel's tests still
pass (the panel imports `views.image`).

- [ ] **Step 6: Commit**

```bash
git add views/spectra.py tests/spectrapix.py tests/test_views_spectra.py
git commit -m "MCA spectra panel on pyqtgraph, drawn as the matplotlib canvas drew (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 2: the Plot options dialog reads a panel

`plotoptions.py` reads a plot's drawn texts, its view and its curves from matplotlib's Axes. Four helpers let it read
them from a panel too, and matplotlib's editor (the "Axes and curves…" menu) lists matplotlib plots only. With no
panel on any tab yet, nothing changes for the existing plots.

**Files:**
- Modify: `plotoptions.py` (a new block of helpers above `_combo`; `_load_plot`, `_curve_at`, `use_view`,
  `_fill_axes_menu`)
- Create: `tests/test_plotoptions_panel.py`

**Interfaces:** a plot in `plots_for(key)`'s list is `(plot id, name, ax)`, where `ax` is a matplotlib Axes or any
object with `drawn_texts()`, `view_range()` and `curve_names()` (Task 1's panel). `_matplotlib(ax)` tells them apart.

- [ ] **Step 1: Write the failing test** `tests/test_plotoptions_panel.py`:

```python
"""The Plot options dialog on a pyqtgraph plot (#475): a views.spectra.SpectraPanel answers for its texts, view
and curves itself; matplotlib's editor (Axes and curves...) lists only matplotlib plots. Synthetic data only."""
import pytest

import spectrapix as sx
from plotoptions import PlotOptionsDialog
from views import spectra as S

pytestmark = pytest.mark.gui


def test_the_dialog_reads_a_spectra_panel(qapp, recorder):
    p = S.SpectraPanel(plot_key='mcaPlotMplWidget')
    host = sx.host(qapp, p, size=(900, 500))
    p.show_plot(dict(spectra=sx.spectra(2, channels=256), title='Fluorescence Spectrum', xlabel='Energy (eV)',
                     ylabel='Intensity'))
    saved = {}
    d = PlotOptionsDialog(None, lambda key: dict(saved), lambda key, opts: saved.update(opts),
                          plots_for=lambda key: [(p.plot_id(), 'Plot 1: Intensity', p)])
    d.target('mcaTab', 'MCA', 10.0)
    assert d.plotCombo.currentData() == 'mcaPlotMplWidget:0'
    texts = {k: d.labelEdits[k].placeholderText() for k in ('title', 'x', 'y')}
    assert texts == dict(title='Fluorescence Spectrum', x='Energy (eV)', y='Intensity')      # drawn_texts
    assert [d.curveList.item(i).text() for i in range(d.curveList.count())] == ['1: 1 Qz=0.0000', '2: 2 Qz=0.0100']
    p.user_zoom(((100.0, 900.0), (0.0, 50.0)), 'box')
    d.use_view()                                                                 # view_range, in data units
    assert [d.rangeFields['x'][i].text() for i in (1, 2)] == ['100', '900']
    assert [d.rangeFields['y'][i].text() for i in (1, 2)] == ['0', '50']
    d._fill_axes_menu()
    (only,) = d.axesMenu.actions()
    assert only.text() == '(no matplotlib plot on this tab)' and not only.isEnabled()
    d.close()
    host.close()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it and watch it fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_plotoptions_panel.py
```

Expected: FAIL with `AttributeError: 'SpectraPanel' object has no attribute 'title'` (from `_load_plot`).

- [ ] **Step 3: Edit `plotoptions.py`** (each "old" text occurs exactly once):

**`plotoptions.py`, edit 1: Above `def _combo(parent, items):`, add the helpers.** Replace:

```python
def _combo(parent, items):
```

with:

```python
def _drawn_texts(ax):
    """{'title', 'x', 'y'}: the texts a plot was drawn with, before renames. A matplotlib Axes, or a pyqtgraph panel
    that says them itself (#475: views.spectra.SpectraPanel.drawn_texts)."""
    if hasattr(ax, 'drawn_texts'):
        return dict(ax.drawn_texts())
    return {'title': mplwidget.drawn_text(ax.title), 'x': mplwidget.drawn_text(ax.xaxis.label),
            'y': mplwidget.drawn_text(ax.yaxis.label)}


def _limits(ax, axis):
    """The view of a plot's ``axis`` ('x' or 'y'), in data units: get_xlim / get_ylim, or the panel's view_range."""
    if hasattr(ax, 'view_range'):
        return tuple(ax.view_range()[0 if axis == 'x' else 1])
    return ax.get_xlim() if axis == 'x' else ax.get_ylim()


def _curve_names(ax):
    """The names of the curves a rule can style, in order (mplwidget.data_curves, or the panel's curve_names)."""
    if hasattr(ax, 'curve_names'):
        return list(ax.curve_names())
    return [name for _line, name in mplwidget.data_curves(ax)]


def _matplotlib(ax):
    """Whether a plot is a matplotlib Axes (matplotlib's editor, Axes and curves..., takes only those)."""
    return hasattr(ax, 'get_xlim') and hasattr(ax, 'figure')


def _combo(parent, items):
```

**`plotoptions.py`, edit 2: In `_load_plot`, the drawn texts.** Replace:

```python
            for key, t in (('title', ax.title), ('x', ax.xaxis.label), ('y', ax.yaxis.label)):
                drawn = mplwidget.drawn_text(t)
```

with:

```python
            texts = _drawn_texts(ax)
            for key in ('title', 'x', 'y'):
                drawn = texts[key]
```

**`plotoptions.py`, edit 3: In `_load_plot`, the view.** Replace:

```python
                view = ax.get_xlim() if axis == 'x' else ax.get_ylim()
```

with:

```python
                view = _limits(ax, axis)
```

**`plotoptions.py`, edit 4: In `_load_plot`, the curve list.** Replace:

```python
            for pos, (_line, name) in enumerate(mplwidget.data_curves(ax), 1):
```

with:

```python
            for pos, name in enumerate(_curve_names(ax), 1):
```

**`plotoptions.py`, edit 5: In `_curve_at`.** Replace:

```python
        curves = mplwidget.data_curves(cur[2])
        return (cur[0], row + 1, curves[row][1]) if row < len(curves) else None
```

with:

```python
        names = _curve_names(cur[2])
        return (cur[0], row + 1, names[row]) if row < len(names) else None
```

**`plotoptions.py`, edit 6: In `use_view`.** Replace:

```python
                a, b = ax.get_xlim() if axis == 'x' else ax.get_ylim()
```

with:

```python
                a, b = _limits(ax, axis)
```

**`plotoptions.py`, edit 7: In `_fill_axes_menu`.** Replace:

```python
        self.axesMenu.clear()
        plots = self.plots()
        if not plots:
            a = self.axesMenu.addAction('(no plot drawn on this tab)')
            a.setEnabled(False)
```

with:

```python
        self.axesMenu.clear()
        every = self.plots()
        plots = [p for p in every if _matplotlib(p[2])]       # #475: not the pyqtgraph panels
        if not plots:
            a = self.axesMenu.addAction('(no matplotlib plot on this tab)' if every else '(no plot drawn on this tab)')
            a.setEnabled(False)
```

- [ ] **Step 4: Run the dialog's tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_plotoptions_panel.py tests/test_gui_plot_options.py
```

Expected: all pass (1 + 4).

- [ ] **Step 5: Commit**

```bash
git add plotoptions.py tests/test_plotoptions_panel.py
git commit -m "Plot options: a plot may be a pyqtgraph panel that answers for its texts, view and curves (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: `views.spectra_save`

Save image… draws the panel's state again with matplotlib, as `views/image_save.py` does for the frames: the same
spectra (through `mplwidget.errorbars`, as the canvas drew them), styles, view, scales, legend, labels, residual strip
and markers, at the panel's size.

**Files:**
- Create: `views/spectra_save.py`
- Create: `tests/test_views_spectra_save.py`

**Interfaces:** `figure_for(state) -> matplotlib.figure.Figure`; `save_spectra(state, path, dpi=100)` writes PNG,
PDF or SVG by the extension. `state` is `SpectraPanel.state()`.

- [ ] **Step 1: Write the failing tests** `tests/test_views_spectra_save.py`:

```python
"""The MCA spectra panel's files (views.spectra_save, #475): matplotlib draws the panel's state again, as the canvas
drew it, with what the screen shows now."""
import os

import numpy as np
import pytest

import mplwidget
import spectrapix as sx
from views import spectra as S
from views import spectra_save

pytestmark = pytest.mark.gui


@pytest.fixture
def panel(qapp):
    p = S.SpectraPanel(plot_key='mcaPlotMplWidget')
    w = sx.host(qapp, p, size=(1000, 600))
    yield p
    w.close()
    w.deleteLater()


def _main(fig):
    return [a for a in fig.axes if not getattr(a, '_lss_inset', False)][0]


def test_the_file_draws_what_the_panel_shows(panel, qapp, tmp_path, recorder):
    sp = sx.spectra(3)
    fit = dict(x=np.linspace(7000, 9000, 300), y=np.full(300, 50.0), colour='k', style='--', width=1.6,
               name="reader's fit", legend=True, z=2.5, key=(0, 'reader'))
    panel.plot_options = lambda: dict(font=14, plots={'mcaPlotMplWidget:0': dict(labels={'Intensity': 'Counts'})})
    r = np.random.default_rng(1).normal(size=30)
    panel.show_plot(dict(spectra=sp, fits=[fit], ranges=(5600.0, 7200.0, 400.0), legend=True, legend_loc=2,
                         logy=True, grid=True, title='Fluorescence Spectrum', xlabel='Energy (eV)',
                         ylabel='Intensity', residuals=dict(x=np.linspace(6000, 7000, 30), r=r)), view='home')
    panel.set_markers([dict(energy=8638.9, label='Zn Kα', kind='line', tip='t'),
                       dict(energy=10000.0, label='elastic', kind='elastic', tip='e')])
    qapp.processEvents()
    st = panel.state()
    fig = spectra_save.figure_for(st)
    ax = _main(fig)
    assert tuple(fig.get_size_inches()) == pytest.approx((st['size_px'][0] / 100.0, st['size_px'][1] / 100.0))
    assert (ax.get_xscale(), ax.get_yscale()) == ('linear', 'log')
    assert np.ravel((ax.get_xlim(), ax.get_ylim())) == pytest.approx(np.ravel(st['view']))
    curves = mplwidget.data_curves(ax)
    assert [n for _l, n in curves] == panel.curve_names()
    assert [l.get_color() for l, _n in curves] == [c['colour'] for c in st['spectra'] + st['fits']]
    assert [l.get_linewidth() for l, _n in curves] == [c['width'] for c in st['spectra'] + st['fits']]
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [e['label'] for e in st['legend']['entries']]
    assert ax.get_ylabel() == 'Counts' and ax.xaxis.get_major_ticks()[0].label1.get_size() == 14.0
    strip = [a for a in fig.axes if getattr(a, '_lss_inset', False)]
    assert len(strip) == 1 and strip[0].get_title() == 'Fluorescence Spectrum' and ax.get_title() == ''   # above it
    assert sorted(t.get_text() for t in ax.texts if getattr(t, '_lss_marker', None) is not None) == ['Zn Kα', 'elastic']
    for ext in ('png', 'pdf', 'svg'):
        path = str(tmp_path / ('spectra.' + ext))
        spectra_save.save_spectra(st, path)
        assert os.path.getsize(path) > 1000
    assert recorder.exceptions == []


def test_above_detail_max_the_file_mirrors_the_screen(panel, recorder):
    sp = sx.spectra(60, channels=256)
    panel.show_plot(dict(spectra=sp, legend=True))
    ax = _main(spectra_save.figure_for(panel.state()))
    assert {l.get_marker() for l, _n in mplwidget.data_curves(ax)} == {'None'}
    assert {l.get_linewidth() for l, _n in mplwidget.data_curves(ax)} == {0.72}
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [sp[0]['label'], '… 58 more', sp[-1]['label']]
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them and watch them fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_views_spectra_save.py
```

Expected: errors at collection, `ImportError: cannot import name 'spectra_save' from 'views'`.

- [ ] **Step 3: Write `views/spectra_save.py`:**

```python
"""The MCA spectra panel's picture as a file (#475): matplotlib draws it again from ``SpectraPanel.state()``.

The calls are the ones the matplotlib canvas made before #475 (mplwidget.errorbars, mplwidget.line_markers and
declutter_line_markers, lss_core.residuals, the legend, mplwidget.apply_plot_options), so a PNG, PDF or SVG looks as
the toolbar's Save made it, at the canvas's 100 dpi. It shows what the screen shows now: the view, the spectra's styles
(markers and 1.5 pt lines up to views.spectra.DETAIL_MAX spectra, 1 px lines above), the legend (collapsed above
DETAIL_MAX), the range lines across the whole height, and Plot options' fonts, ticks and renames. Two things differ
from before on purpose: the title stands above the residual strip (it overlapped the strip, MEASURED), and above
DETAIL_MAX spectra the file has no markers (a PDF of 100 spectra took 19.8 s with them, #475)."""
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

import mplwidget
from lss_core import residuals

DPI = 100                 # the canvas's figure.dpi; the toolbar's Save wrote at savefig.dpi 'figure' (MEASURED)
DEFAULT_IN = (6.4, 4.8)   # matplotlib's figure size, for a panel too small to measure (a window not laid out)
_NO = (None, '', 'None', 'none')


def figure_for(state):
    """A matplotlib Figure (Agg) of ``state`` (SpectraPanel.state()), the panel's size at DPI."""
    w, h = state.get('size_px') or (0, 0)
    size = (w / float(DPI), h / float(DPI)) if w >= 200 and h >= 150 else DEFAULT_IN
    fig = Figure(figsize=size, dpi=DPI)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for s in state['spectra']:
        line, bars = mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='-', label=s['label'] or None)
        line.set_color(s['colour'])
        line.set_linewidth(s['width'])
        line.set_linestyle(s['style'])
        line.set_marker(s['marker'] if s['marker'] not in _NO else 'None')
        line.set_markersize(s['size'])
        bars.set_color(s['colour'])
        bars.set_linewidth(s['width'])
    for f in state['fits']:
        line, = ax.plot(f['x'], f['y'], color=f['colour'], linestyle=f['style'], linewidth=f['width'],
                        marker=f['marker'] if f['marker'] not in _NO else 'None', markersize=f['size'],
                        label=f['name'] if (f['legend'] and f['name']) else '_nolegend_', zorder=f['z'])
        line._lss_name = f['name']          # named for Plot options' curve rules, as the canvas's fits were
    if state['ranges'] is not None:
        for x in state['ranges'][:2]:
            ax.axvline(x, color='k')        # across the whole height, as on screen
    if state['logx']:
        ax.set_xscale('log')
    if state['logy']:
        ax.set_yscale('log')
    ax.set_title(state['title'])
    ax.set_xlabel(state['xlabel'])
    ax.set_ylabel(state['ylabel'])
    g = state['grid']
    if g['shown']:
        ax.grid(True, which='major', color=g['colour'], linestyle=g['style'], linewidth=0.8)
        if g['minor']:
            ax.minorticks_on()
            ax.grid(True, which='minor', color=g['colour'], linestyle=g['style'], alpha=0.35, linewidth=0.5)
    leg = state['legend']
    if leg['shown']:
        handles = [Line2D([], [], linestyle='None', marker='None') if e['colour'] is None else
                   Line2D([], [], color=e['colour'], linewidth=e['width'], linestyle=e['style'],
                          marker=e['marker'] if e['marker'] not in _NO else 'None', markersize=e['size'])
                   for e in leg['entries']]
        ax.legend(handles, [e['label'] for e in leg['entries']], loc=leg['loc'], frameon=leg['frame'], numpoints=1)
    rax = None
    if state['residuals'] is not None:
        r = np.asarray(state['residuals']['r'], float)
        rax = residuals.panel(ax, True)
        residuals.draw(rax, state['residuals']['x'], r, np.zeros(len(r)), np.ones(len(r)), color='r')
    opts = dict(state.get('options') or {}, legend=mplwidget.AS_DRAWN, grid=mplwidget.AS_DRAWN)
    mplwidget.apply_plot_options(fig, opts, state['plot_id'].rsplit(':', 1)[0])   # fonts, ticks, renames, rules
    if rax is not None and ax.title.get_visible() and ax.get_title():
        rax.set_title(ax.get_title(), fontsize=ax.title.get_fontsize())         # above the pair (drawFitResiduals)
        ax.set_title('')
    (x0, x1), (y0, y1) = state['view']
    ax.set_xlim(x0, x1)                     # the view on screen, after any fixed range the options set
    ax.set_ylim(y0, y1)
    markers = [dict(energy=m['energy'], label=m['label'], kind=m['kind'], tip=m.get('tip', ''))
               for m in state['markers']]
    if markers:
        mplwidget.line_markers(ax, markers)
        fig.draw_without_rendering()
        mplwidget.declutter_line_markers(fig)
    return fig


def save_spectra(state, path, dpi=DPI):
    """Write ``state`` to ``path`` (PNG, PDF or SVG by its extension) at ``dpi``."""
    figure_for(state).savefig(path, dpi=dpi)
```

- [ ] **Step 4: Run them**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_views_spectra_save.py tests/test_views_spectra.py
```

Expected: 2 + 12 passed.

- [ ] **Step 5: Commit** (push point: the controller may push Tasks 1–3 now)

```bash
git add views/spectra_save.py tests/test_views_spectra_save.py
git commit -m "MCA spectra panel: Save image draws its state again with matplotlib (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 4: the MCA tab draws on the panel

The canvas `mcaPlotMplWidget` leaves `mainwindow.ui`, so every use of it goes in this one task, with the rewrite of
the tests that read it (#475's "Tests to rewrite" list) and the inventory entries the inventory tests check. Save
image… is wired in Task 5 (its button is drawn, enabled with spectra, and does nothing until then: do not push Task 4
alone).

**Announce on #55 first:** "Task 4 of the #475 plan edits `mainwindow.py`: `setupMcaLayout`, `setupMcaLineMarkers`,
`clearAll`, `updateMcaPlotData`, `mcaPlot`, `mcaPlotSettings`, `updateMCAPlotVline`, `drawMcaLineMarkers`,
`redrawMcaLineMarkers`, `drawMcaFitCurves` (becomes `mcaFitCurvesDrawn`), `redrawMcaKeepingView`, the docstring of
`drawPeakFitResiduals`, the Fit All branch of `fitPeak`, and the Plot options plumbing (`registerPlotCanvases`,
`plotTabAxes`, `plotTabViews`, `restorePlotTabViews`, `copyPlotOptionsToAllTabs`, `plotOptionsTabChanged`, a new
`plotTabPanels`)."

**Files:**
- Modify: `mainwindow.py` (the methods above, found by name)
- Modify: `mainwindow.ui` (the `MplWidget` item `mcaPlotMplWidget` removed from `gridLayout_4`)
- Modify: `docs/gui/inventory/mca.yaml`, `ngui/layout.py`; regenerate `ngui/inventory_text.py`
- Test: `tests/test_gui_mca_plots.py`, `tests/test_gui_mca_line_markers.py`, `tests/test_gui_peakfit_residuals.py`
  (its MCA test), `tests/test_gui_plot_options.py`, `tests/test_plot_speed.py`
  (`test_mca_spectra_are_drawn_with_one_bar_path_each`)

**Interfaces:**
- `self.mcaSpectra` (also `self.ui.mcaSpectraPanel`): the panel, objectName `mcaSpectraPanel`, `name='mcaSpectra'`
  (its buttons are `mcaSpectraHomePushButton`, …), `plot_key='mcaPlotMplWidget'` (so its plot id is
  `mcaPlotMplWidget:0`, as the canvas's was, and saved Plot options still apply).
- `self.mcaDrawn`: the spectra `mcaPlot` collected since the last clear, `[dict(x, y, e, label)]`.
- `mcaPlotSettings(*_a, view='all')` draws them; `mcaFitCurvesDrawn()` returns the Fit lines' curves as fit dicts;
  `drawMcaLineMarkers()` returns the marks it set.
- `plotTabPanels(i)`: the `SpectraPanel`s on tab `i`.

- [ ] **Step 1: Rewrite the tests** (each "old" text occurs exactly once in its file; Appendix A says why each new
  form keeps the old meaning).

**`tests/test_gui_mca_plots.py`, edit 1: Helpers: the panel state in place of ax.lines.** Replace:

```python
def _fits(w, kind=None):
    return [l for l in w.ui.mcaPlotMplWidget.canvas.ax.lines if getattr(l, '_lss_mca_fit', None) is not None
            and (kind is None or l._lss_mca_fit[1] == kind)]
```

with:

```python
def _fits(w, kind=None):
    """Fit lines' curves as the spectra panel draws them (#475): its state's fits with a key (n, kind)."""
    return [f for f in w.mcaSpectra.state()['fits'] if f.get('key') is not None
            and (kind is None or f['key'][1] == kind)]


def _spectrum(w, n):
    """Spectrum ``n`` as drawn (its label starts with n + 1, as the legend's)."""
    return [s for s in w.mcaSpectra.state()['spectra'] if s['label'].startswith('%d ' % (n + 1))][0]
```

**`tests/test_gui_mca_plots.py`, edit 2: Widths, one legend entry per kind.** Replace:

```python
    assert {l.get_linewidth() for l in reader} == {1.6} and {l.get_linewidth() for l in xeray} == {1.8}   # doubled
    assert [l.get_label() for l in reader] == ["reader's fit", '_nolegend_', '_nolegend_']    # one legend entry
    assert [n for _, n in mplwidget.data_curves(w.ui.mcaPlotMplWidget.canvas.ax)].count("reader's fit") == 3
    for line, r, n in zip(reader, each, nums):
        x, y = np.asarray(line.get_xdata()) / EV, np.asarray(line.get_ydata())   # drawn in eV, fitted in keV
```

with:

```python
    assert {f['width'] for f in reader} == {1.6} and {f['width'] for f in xeray} == {1.8}   # doubled
    assert [f['legend'] for f in reader] == [True, False, False]                          # one legend entry
    assert w.mcaSpectra.curve_names().count("reader's fit") == 3
    w.ui.mcaLegendCheckBox.setChecked(True)
    labels = [e['label'] for e in w.mcaSpectra.state()['legend']['entries']]
    assert labels.count("reader's fit") == 1 and labels.count('XeRay fit') == 1
    for line, r, n in zip(reader, each, nums):
        x, y = line['x'] / EV, line['y']                                       # drawn in eV, fitted in keV
```

**`tests/test_gui_mca_plots.py`, edit 3: Xeray curve data.** Replace:

```python
    for line, f in zip(xeray, [f for f in xr if f.ok]):
        x, y = np.asarray(line.get_xdata()) / EV, np.asarray(line.get_ydata())
```

with:

```python
    for line, f in zip(xeray, [f for f in xr if f.ok]):
        x, y = line['x'] / EV, line['y']
```

**`tests/test_gui_mca_plots.py`, edit 4: Fine curves data.** Replace:

```python
        x, y = np.asarray(line.get_xdata()), np.asarray(line.get_ydata())
        assert e.min() <= x.min() and x.max() <= e.max()                     # on the spectrum's axis only
```

with:

```python
        x, y = line['x'], line['y']
        assert e.min() <= x.min() and x.max() <= e.max()                     # on the spectrum's axis only
```

**`tests/test_gui_mca_plots.py`, edit 5: Fine reader curves.** Replace:

```python
        assert np.median(np.diff(line.get_xdata())) <= step / 4
```

with:

```python
        assert np.median(np.diff(line['x'])) <= step / 4
```

**`tests/test_gui_mca_plots.py`, edit 6: Offset: the drawn spectrum from the state.** Replace:

```python
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    ref, each, nums = w.mcaLineFits
    for line, r, n in zip(_fits(w, 'reader'), each, nums):
        f = w.mcaPlotFactors[n]
        assert f == pytest.approx(10.0 ** (nums.index(n) + 1))
        x = np.asarray(line.get_xdata()) / EV
        assert np.allclose(line.get_ydata(), f * r.model(x))                 # times its spectrum's factor
        drawn = [l for l, name in mplwidget.data_curves(ax) if name.startswith('%d ' % (n + 1))][0]
        dx, dy = np.asarray(drawn.get_xdata()) / EV, np.asarray(drawn.get_ydata())
```

with:

```python
    ref, each, nums = w.mcaLineFits
    for line, r, n in zip(_fits(w, 'reader'), each, nums):
        f = w.mcaPlotFactors[n]
        assert f == pytest.approx(10.0 ** (nums.index(n) + 1))
        x = line['x'] / EV
        assert np.allclose(line['y'], f * r.model(x))                        # times its spectrum's factor
        drawn = _spectrum(w, n)
        dx, dy = drawn['x'] / EV, drawn['y']
```

**`tests/test_gui_mca_plots.py`, edit 7: Plot options: the panel's view and styles.** Replace:

```python
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    ax.set_xlim(6000.0, 6800.0)                                               # the user zooms on the line (eV)
    ax.set_ylim(0.0, 0.02)
    d = w.showPlotOptions()
    d.pages.setCurrentIndex(2)
    d.plotCombo.setCurrentIndex(d.plotCombo.findData('mcaPlotMplWidget:0'))   # the spectra (the integrals: the other)
    d.curveList.setCurrentRow(0)
    d.curveFields['linewidth'].setValue(3.0)                                  # a curve's width (This plot)
    qapp.processEvents()
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    w.ui.mcaPlotMplWidget.canvas.draw()
    assert ax.get_xlim() == pytest.approx((6000.0, 6800.0)) and ax.get_ylim() == pytest.approx((0.0, 0.02))
    assert len(_fits(w, 'reader')) == 3 and len(_fits(w, 'xeray')) == 3     # the fits are still drawn
    assert mplwidget.data_curves(ax)[0][0].get_linewidth() == 3.0
    d.fields['linewidth'].setValue(2.5)                                       # a tab-wide width too
    qapp.processEvents()
    w.ui.mcaPlotMplWidget.canvas.draw()
    assert ax.get_xlim() == pytest.approx((6000.0, 6800.0)) and len(_fits(w)) == 6
    d.rangeFields['x'][0].setChecked(True)                                    # a fixed range just set: applied
    d.rangeFields['x'][1].setText('5000')
    d.rangeFields['x'][2].setText('8000')
    d.rangeFields['x'][2].editingFinished.emit()
    qapp.processEvents()
    w.ui.mcaPlotMplWidget.canvas.draw()
    assert ax.get_xlim() == pytest.approx((5000.0, 8000.0))
```

with:

```python
    p = w.mcaSpectra
    p.user_zoom(((6000.0, 6800.0), (0.0, 0.02)), 'box')                       # the user zooms on the line (eV)
    d = w.showPlotOptions()
    plots = d.plots()
    assert plots[0][0] == 'mcaPlotMplWidget:0' and plots[0][2] is p           # the key kept from before #475
    d._fill_axes_menu()                                                       # matplotlib's editor: not the panel
    assert plots[0][1] not in [a.text() for a in d.axesMenu.actions()]
    d.pages.setCurrentIndex(2)
    d.plotCombo.setCurrentIndex(d.plotCombo.findData('mcaPlotMplWidget:0'))   # the spectra (the integrals: the other)
    assert d.labelEdits['y'].placeholderText() == 'Intensity'
    d.curveList.setCurrentRow(0)
    d.curveFields['linewidth'].setValue(3.0)                                  # a curve's width (This plot)
    qapp.processEvents()
    v = p.view_range()
    assert v[0] == pytest.approx((6000.0, 6800.0)) and v[1] == pytest.approx((0.0, 0.02))
    assert len(_fits(w, 'reader')) == 3 and len(_fits(w, 'xeray')) == 3     # the fits are still drawn
    assert p.state()['spectra'][0]['width'] == 3.0
    d.fields['linewidth'].setValue(2.5)                                       # a tab-wide width too
    qapp.processEvents()
    assert p.view_range()[0] == pytest.approx((6000.0, 6800.0)) and len(_fits(w)) == 6
    d.rangeFields['x'][0].setChecked(True)                                    # a fixed range just set: applied
    d.rangeFields['x'][1].setText('5000')
    d.rangeFields['x'][2].setText('8000')
    d.rangeFields['x'][2].editingFinished.emit()
    qapp.processEvents()
    assert p.view_range()[0] == pytest.approx((5000.0, 8000.0))
```

**`tests/test_gui_mca_plots.py`, edit 8: Split: the panel above the integrals.** Replace:

```python
    assert split.widget(0) is w.ui.mcaPlotMplWidget and split.widget(1) is w.ui.mcaIntPlotMplWidget
```

with:

```python
    assert split.widget(0) is w.mcaSpectra and split.widget(1) is w.ui.mcaIntPlotMplWidget
    assert w.ui.mcaSpectraPanel is w.mcaSpectra and not hasattr(w.ui, 'mcaPlotMplWidget')   # #475: no canvas left
```

**`tests/test_gui_mca_plots.py`, edit 9: EV axis: the first spectrum drawn.** Replace:

```python
    x = np.asarray(mplwidget.data_curves(w.ui.mcaPlotMplWidget.canvas.ax)[0][0].get_xdata())
```

with:

```python
    x = w.mcaSpectra.state()['spectra'][0]['x']
```

**`tests/test_gui_mca_line_markers.py`, edit 1: Imports: real mouse events on the panel.** Replace:

```python
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent

import sweep
```

with:

```python
import numpy as np
import pytest

import panelpix
import spectrapix as sx
import sweep
```

**`tests/test_gui_mca_line_markers.py`, edit 2: Fixture size, _markers from the panel.** Replace:

```python
    window.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, [3, 4])
    return window


def _markers(ax):
    lines = [a for a in ax.lines if getattr(a, '_lss_tip', None)]      # matplotlib lists every Line2D there
    texts = [t for t in ax.texts if getattr(t, '_lss_marker', None) is not None]
    return lines, texts
```

with:

```python
    window.prefs['auto_save'] = False
    window.resize(1600, 1000)                  # room to place labels and to point at a line (#475)
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, [3, 4])
    return window


def _markers(w):
    """The markers drawn (the panel's state) and the items in its view that carry a tooltip (lines and labels)."""
    p = w.mcaSpectra
    return p.state()['markers'], [i for i in p.vb.childGroup.childItems() if getattr(i, '_lss_tip', None)]
```

**`tests/test_gui_mca_line_markers.py`, edit 3: Element: the panel state, a real mouse move.** Replace:

```python
    w = xf
    canvas = w.ui.mcaPlotMplWidget.canvas
    ax = canvas.ax
    box = w.mcaLinesComboBox
    assert box.currentData() == '' and _markers(ax) == ([], [])          # hidden by default
    curves = list(ax.lines)
    lims = ax.get_xlim(), ax.get_ylim()
    legend = [t.get_text() for t in ax.get_legend().get_texts()] if ax.get_legend() else []
    box.setCurrentIndex(box.findData('Zn K'))
    qapp.processEvents()
    lines, texts = _markers(ax)
    want = {d['label']: 1000 * d['energy'] for d in xrf_lines.markers('Zn K', 10.0)}   # #Energy 10.0; the tab in eV
    assert sorted(t.get_text() for t in texts) == sorted(want)
    for line, t in zip(lines, texts):
        assert line.get_xdata()[0] == pytest.approx(want[t.get_text()])
    assert [l for l in ax.lines if l not in lines] == curves                     # no curve changed
    assert (ax.get_xlim(), ax.get_ylim()) == lims                                # nor the limits
    from mplwidget import data_curves
    assert not any(l in lines for l, _ in data_curves(ax))                       # nor Plot options' curves
    assert ([t.get_text() for t in ax.get_legend().get_texts()] if ax.get_legend() else []) == legend
    # a redraw of the spectra keeps one set of markers
    w.updateMcaPlotData()
    w.updateMCAPlotVline()
    assert len(_markers(ax)[0]) == len(want)
    # hover over Zn Kα: its tooltip
    canvas.draw()
    ka = [l for l, t in zip(*_markers(ax)) if t.get_text() == 'Zn Kα'][0]
    px, py = ax.transData.transform((8638.9, np.mean(ax.get_ylim())))
    canvas.show_marker_tip(MouseEvent('motion_notify_event', canvas, px, py))
    assert canvas._lss_shown_tip == ka._lss_tip and '8.639' in ka._lss_tip
    canvas.show_marker_tip(MouseEvent('motion_notify_event', canvas, px + 60, py))
    assert canvas._lss_shown_tip == ''
    # back to none
    box.setCurrentIndex(0)
    qapp.processEvents()
    assert _markers(ax) == ([], [])
```

with:

```python
    w = xf
    p = w.mcaSpectra
    box = w.mcaLinesComboBox
    assert box.currentData() == '' and _markers(w) == ([], [])          # hidden by default
    before = p.state()
    box.setCurrentIndex(box.findData('Zn K'))
    qapp.processEvents()
    marks, items = _markers(w)
    want = {d['label']: 1000 * d['energy'] for d in xrf_lines.markers('Zn K', 10.0)}   # #Energy 10.0; the tab in eV
    assert sorted(m['label'] for m in marks) == sorted(want)
    for m in marks:
        assert m['energy'] == pytest.approx(want[m['label']])
    after = p.state()
    for key in ('spectra', 'fits', 'legend'):                                   # no curve changed, nor the legend
        assert panelpix.same(after[key], before[key]), key
    assert after['view'] == before['view']                                      # nor the limits
    assert p.curve_names() == [s['label'] for s in before['spectra']] + [f['name'] for f in before['fits']]
    # a redraw of the spectra keeps one set of markers
    w.updateMcaPlotData()
    w.updateMCAPlotVline()
    marks, items = _markers(w)
    assert len(marks) == len(want) and len(items) == 2 * len(want)              # a line and a label each, once
    # hover over Zn Kα: its tooltip
    ka = [m for m in marks if m['label'] == 'Zn Kα'][0]
    sx.move(p, 8638.9, np.mean(p.vb.viewRange()[1]))
    assert p.tip_shown == ka['tip'] and '8.639' in ka['tip']
    sx.move(p, 8638.9, np.mean(p.vb.viewRange()[1]), dx=60)
    assert p.tip_shown == ''
    # back to none
    box.setCurrentIndex(0)
    qapp.processEvents()
    assert _markers(w) == ([], [])
```

**`tests/test_gui_mca_line_markers.py`, edit 4: Crowded: zoom by the user, labels from the state.** Replace:

```python
    w = xf
    canvas = w.ui.mcaPlotMplWidget.canvas
    ax = canvas.ax
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    ax.set_xlim(0, 400000)                    # wide: many keV per label width (the axis in eV)
    canvas.draw()
    texts = _markers(ax)[1]
    shown = [t.get_text() for t in texts if t.get_visible()]
    assert 'Zn Kα' in shown and len(shown) < len(texts)                 # lines first; some hidden
    ax.set_xlim(9400, 10100)
    canvas.draw()
    near = {t.get_text(): t.get_visible() for t in texts if 9400 <= t.xy[0] <= 10050}
    assert near == {'Zn Kβ': True, 'Compton': True, 'elastic': True}
    assert all(not t.get_visible() for t in texts if not 9400 <= t.xy[0] <= 10100)   # out of view
```

with:

```python
    w = xf
    p = w.mcaSpectra
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    y = p.view_range()[1]
    p.user_zoom(((0.0, 400000.0), y))         # wide: many keV per label width (the axis in eV)
    marks = _markers(w)[0]
    shown = [m['label'] for m in marks if m['shown']]
    assert 'Zn Kα' in shown and len(shown) < len(marks)                 # lines first; some hidden
    p.user_zoom(((9400.0, 10100.0), y))
    marks = _markers(w)[0]
    near = {m['label']: m['shown'] for m in marks if 9400 <= m['energy'] <= 10050}
    assert near == {'Zn Kβ': True, 'Compton': True, 'elastic': True}
    assert all(not m['shown'] for m in marks if not 9400 <= m['energy'] <= 10100)   # out of view
```

**`tests/test_gui_mca_line_markers.py`, edit 5: Scatter only.** Replace:

```python
    w = xf
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('scatter'))
    qapp.processEvents()
    assert sorted(t.get_text() for t in _markers(ax)[1]) == ['Compton', 'Compton esc', 'elastic', 'elastic esc']
```

with:

```python
    w = xf
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('scatter'))
    qapp.processEvents()
    assert sorted(m['label'] for m in _markers(w)[0]) == ['Compton', 'Compton esc', 'elastic', 'elastic esc']
```

**`tests/test_gui_mca_line_markers.py`, edit 6: Unknown energy.** Replace:

```python
    texts = _markers(ax)[1]
    assert sorted(t.get_text() for t in texts) == ['Zn Kα', 'Zn Kα esc', 'Zn Kβ', 'Zn Kβ esc']
    assert 'unknown' in texts[0]._lss_tip
```

with:

```python
    marks = _markers(w)[0]
    assert sorted(m['label'] for m in marks) == ['Zn Kα', 'Zn Kα esc', 'Zn Kβ', 'Zn Kβ esc']
    assert 'unknown' in marks[0]['tip']
```

**`tests/test_gui_peakfit_residuals.py`, edit 1: MCA: residuals from the panel.** Replace:

```python
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    assert getattr(ax, '_lss_residuals', None) is None                      # hidden by default
    w.fitResidualsAction.setChecked(True)
    qapp.processEvents()
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    (pts,) = _points(ax._lss_residuals)
    x, r, red = w.peakFitResiduals
    assert np.array_equal(pts.get_xdata(), x) and np.allclose(pts.get_ydata(), r)
```

with:

```python
    p = w.mcaSpectra                                                        # #475: the spectra panel
    assert p.state()['residuals'] is None and p.res.scene() is None         # hidden by default
    w.fitResidualsAction.setChecked(True)
    qapp.processEvents()
    pts = p.state()['residuals']
    x, r, red = w.peakFitResiduals
    assert np.array_equal(pts['x'], x) and np.allclose(pts['r'], r)
    assert p.res.scene() is not None and np.allclose(p.res_points.getData()[1], r)   # the strip drawn
```

**`tests/test_gui_peakfit_residuals.py`, edit 2: MCA: label and switch off.** Replace:

```python
    assert any('χ²/dof' in str(l.get_label()) for l in ax.lines)
    w.fitResidualsAction.setChecked(False)
    qapp.processEvents()
    assert getattr(w.ui.mcaPlotMplWidget.canvas.ax, '_lss_residuals', None) is None
    w.fitResidualsAction.setChecked(True)
    sweep._select_images(w, qapp, [3])                                       # another frame: no fit on show
    assert getattr(w.ui.mcaPlotMplWidget.canvas.ax, '_lss_residuals', None) is None
```

with:

```python
    assert any('χ²/dof' in f['name'] for f in p.state()['fits'])
    w.fitResidualsAction.setChecked(False)
    qapp.processEvents()
    assert p.state()['residuals'] is None and p.res.scene() is None
    w.fitResidualsAction.setChecked(True)
    sweep._select_images(w, qapp, [3])                                       # another frame: no fit on show
    assert p.state()['residuals'] is None and p.res.scene() is None
```

**`tests/test_gui_plot_options.py`, edit 1: One entry: the panel has no editor icon nor pyqtgraph menu.** Replace:

```python
    for name in ('specPlotMplWidget', 'mcaPlotMplWidget', 'refRefDataPlotwidget', 'pilMplWidget'):
        tb = getattr(w.ui, name).canvas.toolbar
        assert not tb._actions['edit_parameters'].isVisible()
```

with:

```python
    for name in ('specPlotMplWidget', 'refRefDataPlotwidget', 'pilMplWidget'):
        tb = getattr(w.ui, name).canvas.toolbar
        assert not tb._actions['edit_parameters'].isVisible()
    p = w.mcaSpectra                          # #475: the spectra panel has no editor of its own (pyqtgraph's menu off)
    assert not p.vb.menuEnabled() and not p.plot.menuEnabled() and not p.findChildren(type(tb))
```

**`tests/test_plot_speed.py`, edit 1: Docstring and imports.** Replace:

```python
@pytest.mark.gui
def test_mca_spectra_are_drawn_with_one_bar_path_each(window, qapp, recorder, tmp_path):
    """60 spectra of 2048 channels, log y: a data line and a bar line each,
    no per-channel LineCollection, one legend entry each."""
```

with:

```python
@pytest.mark.gui
def test_mca_spectra_are_drawn_with_one_bar_path_each(window, qapp, recorder, tmp_path):
    """60 spectra of 2048 channels, log y: a data path and a bar path each, no item per channel; every label kept
    and, above views.spectra.DETAIL_MAX, the legend collapsed (#475)."""
    import pyqtgraph as pg
    import spectrapix
    from views.spectra import DETAIL_MAX
```

**`tests/test_plot_speed.py`, edit 2: The panel's paths and collapsed legend.** Replace:

```python
    ax = window.ui.mcaPlotMplWidget.canvas.ax
    assert len(window.selectedMcaScanNums) == 60 and ax.get_yscale() == 'log'
    assert sum(len(l.get_xdata()) == 3 * 2048 for l in ax.lines) == 60
    assert not [c for c in ax.collections if isinstance(c, LineCollection) and len(c.get_segments()) > 2]
    assert len(ax.get_legend().get_texts()) == 60
```

with:

```python
    p = window.mcaSpectra
    st = p.state()
    assert len(window.selectedMcaScanNums) == 60 and st['logy'] and p.scales() == ('linear', 'log')
    curves = spectrapix.view_items(p, pg.PlotCurveItem)
    bars = [c for c in curves if c.opts['connect'] == 'pairs']
    assert len(bars) == 60 and all(len(b.getData()[0]) == 2 * 2048 for b in bars)     # one bar path each
    assert sum(len(c.getData()[0]) == 2048 for c in curves if c not in bars) == 60    # one data path each
    assert not spectrapix.view_items(p, pg.ScatterPlotItem)                            # no item per point
    assert len(st['spectra']) == 60 > DETAIL_MAX and len({s['label'] for s in st['spectra']}) == 60
    labels = [s['label'] for s in st['spectra']]
    assert [e['label'] for e in st['legend']['entries']] == [labels[0], '… 58 more', labels[-1]]
```

**`tests/test_plot_speed.py`, edit 3: Unused import.** Replace:

```python
from matplotlib.collections import LineCollection, PolyCollection, QuadMesh
```

with:

```python
from matplotlib.collections import PolyCollection, QuadMesh
```

- [ ] **Step 2: Run them and watch them fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_mca_plots.py \
  tests/test_gui_mca_line_markers.py tests/test_gui_peakfit_residuals.py tests/test_gui_plot_options.py \
  tests/test_plot_speed.py
```

Expected: the rewritten tests fail with `AttributeError: 'MainWindow' object has no attribute 'mcaSpectra'`; the
untouched ones (the integrals, the split's kept size, the Plot tab's residuals, the specPlot options, the errorbar
and mesh speed tests) still pass.

- [ ] **Step 3: Replace six whole methods of `mainwindow.py`.** For each, select from its `def` line down to the
  last line of its body (the blank line before the next method stays), and paste the new text in its place.

**Replace the whole method `updateMCAPlotVline` with:**

```python
    def updateMCAPlotVline(self):
        """Return in the Range field: the spectra drawn again with the range lines, every point in view (as before)."""
        self.mcaPlotSettings()
```

**Replace the whole method `mcaPlotSettings` with:**

```python
    def mcaPlotSettings(self,*_a,view='all'):
        """Draw the spectra ``mcaPlot`` collected on the spectra panel (#475, views.spectra) with the tab's choices: log
        x and y (only when something is positive to show, as before), grid, legend and its place, the range lines from
        the Range field, Fit lines' curves, the older Fit Peak dialog's fit and its residuals (F74), the line markers
        (#170). ``view``: 'all' (every point drawn: matplotlib's autoscale(tight=True) of before), 'home' (that, or the
        fixed ranges of Plot options: a new drawing), 'keep' (the view the user is looking at, while the log scales
        stay) or ((x0, x1), (y0, y1)). The box signals call it with their state, which is ignored."""
        u=self.ui
        self.mcaLogX=u.mcaLogXCheckBox.checkState()
        self.mcaLogY=u.mcaLogYCheckBox.checkState()
        self.mcaGrid=u.mcaGridCheckBox.checkState()
        spectra=list(getattr(self,'mcaDrawn',None) or [])
        try:
            left,right=(float(v) for v in str(u.mcaRanLineEdit.text()).split(':'))
            ranges=(left,right,float(getattr(self,'mcaMax',0.0) or 0.0))
        except ValueError:
            ranges=None
        fits=self.mcaFitCurvesDrawn()        # Fit lines' curves, at every redraw
        fitted=self.mcafitplotstatus==1
        if fitted:                           # the older Fit Peak dialog's fit: red, under the spectra (zorder 1)
            fit=np.array(self.peakfitdata)
            label=self.peakFitLabel()        # 'fit, χ²/dof ...' while the residuals are shown, else no legend entry
            fits.append(dict(x=fit[:,0],y=fit[:,1],colour='r',style='-',width=1.5,name=label or '',
                             legend=bool(label),z=1.0))
        item=getattr(self,'peakFitResiduals',None) if fitted else None
        res=dict(x=item[0],r=item[1]) if (item is not None and self.fitResidualsShown()) else None   # F74
        positive=lambda key: any(np.any(np.asarray(s[key],float)>0) or (key=='y' and np.any(s['y']+s['e']>0))
                                 for s in spectra)
        self.mcaSpectra.show_plot(dict(
            spectra=spectra,fits=fits,ranges=ranges,residuals=res,
            logx=self.mcaLogX!=0 and positive('x'),logy=self.mcaLogY!=0 and positive('y'),
            grid=self.mcaGrid!=0,legend=u.mcaLegendCheckBox.checkState()!=0,
            legend_loc=u.mcaLegendLocComboBox.currentIndex()+1,title='Fluorescence Spectrum',
            xlabel='Energy (eV)' if self.mcaTabScale()!=1.0 else 'Channel',ylabel='Intensity'),view=view)
        self.drawMcaLineMarkers()       # #170: markers never change the view
        if getattr(self,'mcaCheckPages',None):
            self.mcaCheckChanged()      # #354: the sub-tabs follow the spectra
```

**Replace the whole method `drawMcaLineMarkers` with:**

```python
    def drawMcaLineMarkers(self):
        """#170: the markers the Lines choice asks for, on the spectra panel, which places their labels and hides the
        ones that would overlap at every zoom (#475). Returns them."""
        from lss_core.fitcore import xrf_lines
        box=getattr(self,'mcaLinesComboBox',None)
        choice=box.currentData() if box is not None else ''
        marks=[]
        if choice:
            beam,src=self.mcaBeamEnergy()
            marks=xrf_lines.markers(None if choice=='scatter' else choice,beam,beam_from=src)
            k=self.mcaTabScale()                       # keV lines on the tab's eV axis
            marks=[dict(m,energy=m['energy']*k) for m in marks]
        self.mcaSpectra.set_markers(marks)
        return marks
```

**Replace the whole method `redrawMcaLineMarkers` with:**

```python
    def redrawMcaLineMarkers(self):
        self.drawMcaLineMarkers()       # the panel draws them itself (#475)
```

**Replace the whole method `drawMcaFitCurves` (it becomes `mcaFitCurvesDrawn`) with:**

```python
    def mcaFitCurvesDrawn(self):
        """Fit lines' curves (``mcaFitCurvesOf``) as the spectra panel draws them (#475): each on the energy axis of
        the data and times its spectrum's Offset factor, as the spectrum is drawn (``mcaPlot``). A fit is left out when
        its spectrum is not on show, or its values changed since the fit (another monitor, absorber or calibration).
        The first curve of each kind carries the legend's name; all are named for Plot options' curve styles."""
        fc=getattr(self,'mcaFitCurves',None)
        if not fc:
            return []
        shown=set(getattr(self,'selectedMcaScanNums',None) or [])
        factors=getattr(self,'mcaPlotFactors',None) or {}
        out=[]
        named=set()
        for n,kind,xx,yy in fc['curves']:
            d=self.nomMcaData.get(n) if isinstance(getattr(self,'nomMcaData',None),dict) else None
            if n not in shown or d is None or not np.array_equal(np.asarray(d,float),fc['spectra'].get(n)):
                continue
            st=self.MCA_FIT_STYLE[kind]
            out.append(dict(x=np.asarray(xx,float),y=factors.get(n,1.0)*np.asarray(yy,float),colour=st['color'],
                            style=st['linestyle'],width=st['linewidth'],name=st['name'],legend=kind not in named,
                            z=2.5,key=(n,kind)))
            named.add(kind)
        return out
```

**Replace the whole method `redrawMcaKeepingView` with:**

```python
    def redrawMcaKeepingView(self):
        """Redraw the spectra panel's extras (the range lines, the fits, the legend) on the spectra as drawn, keeping
        the view the user is looking at (a zoom on the line stays; a change of log scale shows every point)."""
        self.mcaPlotSettings(view='keep')
```

- [ ] **Step 4: The other `mainwindow.py` edits** (each "old" text occurs exactly once):

**`mainwindow.py`, edit 1: In `clearAll`.** Replace:

```python
        self.ui.mcaPlotMplWidget.canvas.ax.clear()
        self.ui.mcaPlotMplWidget.canvas.draw()
```

with:

```python
        self.mcaDrawn=[]
        self.mcaSpectra.clear()             # #475: the spectra panel shows nothing
```

**`mainwindow.py`, edit 2: In `updateMcaPlotData`, where the spectra are cleared.** Replace:

```python
            self.ui.mcaPlotMplWidget.canvas.ax.clear()
            self.nomMcaData={}
```

with:

```python
            self.mcaDrawn=[]                # #475: the spectra mcaPlot collects, drawn by mcaPlotSettings
            self.nomMcaData={}
```

**`mainwindow.py`, edit 3: In `updateMcaPlotData`, at the end of the drawing.** Replace:

```python
            self.mcaPlotSettings()
            self.ui.statusBar.showMessage('Done')
```

with:

```python
            self.mcaPlotSettings(view='home')     # a new drawing: every point, or Plot options' fixed ranges
            self.ui.statusBar.showMessage('Done')
```

**`mainwindow.py`, edit 4: In `mcaPlot`.** Replace:

```python
        # one path for all the bars (mplwidget.errorbars): many spectra on a log axis were slow to draw (2026-11-23)
        errorbars(self.ui.mcaPlotMplWidget.canvas.ax,x,fact*y,fact*yerr,fmt='o-',label=self.mcaLabel)
```

with:

```python
        # #475: collected here, drawn by mcaPlotSettings on the spectra panel (one data path and one bar path each)
        self.mcaDrawn.append(dict(x=np.array(x,dtype=float),y=fact*np.asarray(y,dtype=float),
                                  e=fact*np.asarray(yerr,dtype=float)*np.ones(len(y)),label=self.mcaLabel))
```

**`mainwindow.py`, edit 5: In `setupMcaLineMarkers`.** Replace:

```python
        box.currentIndexChanged.connect(lambda _i: self.redrawMcaLineMarkers())
        self.mcaLinesComboBox=box
        self.mcaMarkerArtists=[]
```

with:

```python
        box.currentIndexChanged.connect(lambda _i: self.redrawMcaLineMarkers())
        self.mcaLinesComboBox=box
```

**`mainwindow.py`, edit 6: The docstring of `drawPeakFitResiduals`, first line.** Replace:

```python
        """F74 on the older Fit Peak dialog's plots (Plot tab, MCA tab): the
```

with:

```python
        """F74 on the older Fit Peak dialog's plot on the Plot tab (the MCA tab's go to its spectra panel,
        mcaPlotSettings, #475): the
```

**`mainwindow.py`, edit 7: In `setupMcaLayout`: the panel in place of the canvas.** Replace:

```python
        from PyQt5.QtWidgets import QSplitter
        u=self.ui
        lay=u.gridLayout_4
        top,bottom=u.mcaPlotMplWidget,u.mcaIntPlotMplWidget
        for w in (top,u.line_3,bottom):
            lay.removeWidget(w)
        u.line_3.hide()                 # the splitter's handle is the divide now
```

with:

```python
        from PyQt5.QtWidgets import QSplitter
        from views.spectra import SpectraPanel, DETAIL_MAX
        u=self.ui
        lay=u.gridLayout_4
        bottom=u.mcaIntPlotMplWidget
        for w in (u.line_3,bottom):
            lay.removeWidget(w)
        u.line_3.hide()                 # the splitter's handle is the divide now
        # #475: the spectra on a pyqtgraph panel. Its plot key stays the old canvas's, so that the Plot options kept
        # before still apply to it
        top=SpectraPanel(u.mcaTab,name='mcaSpectra',plot_key='mcaPlotMplWidget')
        top.setObjectName('mcaSpectraPanel')
        top.plot_options=(lambda:self.plotOptions('mcaTab'))
        u.mcaSpectraPanel=top
        self.mcaSpectra=top
        self.mcaDrawn=[]
        u.mcaLegendCheckBox.setToolTip(
            'The legend, at the place chosen beside it. Up to %d spectra it lists every spectrum; above, the first, '
            '"… N more" and the last, and the spectra are drawn as thin lines without point markers, so that zooming '
            'stays quick (measured, #475: with markers 50 spectra took 0.10 s per zoom step, 20 took 0.04 s). Fit '
            'lines\' fits are listed once per kind.' % DETAIL_MAX)
        u.mcaLogYCheckBox.setToolTip(
            'Intensity on a log scale. Zeros, and error bars that reach zero or below, are drawn down to the bottom of '
            'the plot as before, so an isolated channel between zeros shows as a spike.')
```

**`mainwindow.py`, edit 8: The docstring of `setupMcaLayout`.** Replace:

```python
        """The MCA tab (owner, 2026-12-01): the spectra and the integrals below them in a splitter, its split kept
        between sessions (preference 'mca_split'); the Range field kept between SPEC files and sessions."""
```

with:

```python
        """The MCA tab (owner, 2026-12-01): the spectra (a pyqtgraph panel since #475, views.spectra) and the
        integrals below them in a splitter, its split kept between sessions (preference 'mca_split'); the Range field
        kept between SPEC files and sessions."""
```

**`mainwindow.py`, edit 9: In `fitPeak`, the legacy Fit All branch: from `self.ui.mcaPlotMplWidget.canvas.ax.clear()` (the line before `residuals.panel(`) down to and including `time.sleep(0.25)`.** Replace:

```python
            self.ui.mcaPlotMplWidget.canvas.ax.clear()
            residuals.panel(self.ui.mcaPlotMplWidget.canvas.ax,False)   # F74: Fit All steps through the frames
            errorbars(self.ui.mcaPlotMplWidget.canvas.ax,data[:,0],data[:,1],data[:,2],fmt='o-',label=self.mcaLabelOne)
            self.ui.mcaPlotMplWidget.canvas.ax.plot(x0,self.peakfitdatay,'r-')
            fit=np.array(self.peakfitdata)
            xran=np.abs(fit[:,0][-1]-fit[:,0][0])
            yran=np.max(fit[:,1])-np.min(fit[:,1])
            self.ui.mcaPlotMplWidget.canvas.ax.set_xlim(fit[:,0][0]-0.25*xran,fit[:,0][-1]+0.25*xran)
            self.ui.mcaPlotMplWidget.canvas.ax.set_ylim(np.min(fit[:,1])-0.2*yran,np.max(fit[:,1])+0.2*yran)
            self.ui.mcaPlotMplWidget.canvas.ax.set_xlabel('Energy')
            self.ui.mcaPlotMplWidget.canvas.ax.set_ylabel('Intensity')
            self.ui.mcaPlotMplWidget.canvas.ax.set_title('Fluorescence Spectrum')
            self.ui.mcaPlotMplWidget.canvas.ax.legend(loc=2,frameon=False,scatterpoints=0,numpoints=1)
            self.ui.mcaPlotMplWidget.canvas.draw()
            self.ui.mcaPlotMplWidget.canvas.flush_events()
            time.sleep(0.25)
```

with:

```python
            # #475: Fit All steps through the frames on the spectra panel: each spectrum and its fit (red, on top),
            # zoomed on the fit, no residuals, the legend upper left, as before
            fit=np.array(self.peakfitdata)
            xran=np.abs(fit[:,0][-1]-fit[:,0][0])
            yran=np.max(fit[:,1])-np.min(fit[:,1])
            view=((fit[:,0][0]-0.25*xran,fit[:,0][-1]+0.25*xran),(np.min(fit[:,1])-0.2*yran,np.max(fit[:,1])+0.2*yran))
            self.mcaSpectra.show_plot(dict(
                spectra=[dict(x=data[:,0],y=data[:,1],e=data[:,2],label=self.mcaLabelOne)],
                fits=[dict(x=x0,y=self.peakfitdatay,colour='r',style='-',width=1.5,name='',legend=False,z=2.0)],
                legend=True,legend_loc=2,title='Fluorescence Spectrum',xlabel='Energy',ylabel='Intensity'),view=view)
            self.mcaSpectra.set_markers([])
            self.mcaSpectra.repaint_now()
            time.sleep(0.25)
```

**`mainwindow.py`, edit 10: A new method just above `registerPlotCanvases`.** Replace:

```python
    def registerPlotCanvases(self):
```

with:

```python
    def plotTabPanels(self,i):
        """The pyqtgraph panels of tab ``i`` that take its plot options (#475: the MCA spectra)."""
        from views.spectra import SpectraPanel
        page=self.ui.PlotWidget.widget(i)
        return page.findChildren(SpectraPanel) if page is not None else []

    def registerPlotCanvases(self):
```

**`mainwindow.py`, edit 11: In `registerPlotCanvases`.** Replace:

```python
            for c in self.plotTabCanvases(i):
                c.plot_options=(lambda k=key: self.plotOptions(k))
```

with:

```python
            for p in self.plotTabPanels(i):
                p.plot_options=(lambda k=key: self.plotOptions(k))
            for c in self.plotTabCanvases(i):
                c.plot_options=(lambda k=key: self.plotOptions(k))
```

**`mainwindow.py`, edit 12: In `plotTabAxes`.** Replace:

```python
            if self.plotTabKey(i)!=key:
                continue
            for c in self.plotTabCanvases(i):
                for k,ax in enumerate(mplwidget.main_axes(c.figure)):
```

with:

```python
            if self.plotTabKey(i)!=key:
                continue
            for p in self.plotTabPanels(i):          # #475: a pyqtgraph panel answers for itself (plotoptions.py)
                t=p.drawn_texts()
                what=' '.join(str(t['y'] or t['title'] or 'untitled').split())[:50]
                out.append((p.plot_id(),'Plot %d: %s' % (len(out)+1,what),p))
            for c in self.plotTabCanvases(i):
                for k,ax in enumerate(mplwidget.main_axes(c.figure)):
```

**`mainwindow.py`, edit 13: In `plotTabViews`.** Replace:

```python
        out=[]
        for c in self.plotTabCanvases(i):
            out.append((c,[(mplwidget.plot_id(c.plot_name(),k),
```

with:

```python
        out=[(p,[(p.plot_id(),)+p.scales()+p.view_range()]) for p in self.plotTabPanels(i)]
        for c in self.plotTabCanvases(i):
            out.append((c,[(mplwidget.plot_id(c.plot_name(),k),
```

**`mainwindow.py`, edit 14: In `restorePlotTabViews`.** Replace:

```python
        for c,before in views:
            axes=mplwidget.main_axes(c.figure)
```

with:

```python
        for c,before in views:
            if hasattr(c,'set_view_range'):          # #475: the spectra panel
                (pid,xs,ys,xl,yl),=before
                if pid not in skip and c.scales()==(xs,ys):
                    c.set_view_range((xl,yl))
                continue
            axes=mplwidget.main_axes(c.figure)
```

**`mainwindow.py`, edit 15: In `copyPlotOptionsToAllTabs`.** Replace:

```python
            if not self.plotTabCanvases(i):
                continue
            key=self.plotTabKey(i)
            mine=
```

with:

```python
            if not (self.plotTabCanvases(i) or self.plotTabPanels(i)):
                continue
            key=self.plotTabKey(i)
            mine=
```

**`mainwindow.py`, edit 16: In `plotOptionsTabChanged`.** Replace:

```python
        has=bool(self.plotTabCanvases(i))
```

with:

```python
        has=bool(self.plotTabCanvases(i) or self.plotTabPanels(i))
```

**`mainwindow.py`, edit 17: In `updateMcaPlotData`, the Offset factors' comment.** Replace:

```python
            self.mcaPlotFactors={}      # each spectrum's Offset factor, for its fits (drawMcaFitCurves)
```

with:

```python
            self.mcaPlotFactors={}      # each spectrum's Offset factor, for its fits (mcaFitCurvesDrawn)
```

- [ ] **Step 5: `mainwindow.ui`: the canvas out.** Delete its item (inside `gridLayout_4` of the MCA tab) and its
  line in the tab's `<zorder>` list (the file uses LF line ends):

**`mainwindow.ui`, edit 1: The canvas's item in `gridLayout_4`.** Delete:

```xml
         <item row="0" column="0">
          <widget class="MplWidget" name="mcaPlotMplWidget" native="true">
           <property name="sizePolicy">
            <sizepolicy hsizetype="Expanding" vsizetype="Expanding">
             <horstretch>0</horstretch>
             <verstretch>0</verstretch>
            </sizepolicy>
           </property>
          </widget>
         </item>
```

**`mainwindow.ui`, edit 2: Its line in the MCA tab's `<zorder>` list.** Delete:

```xml
        <zorder>mcaPlotMplWidget</zorder>
```

- [ ] **Step 6: The inventory and the new layout**

**`docs/gui/inventory/mca.yaml`, edit 1: The `mcaPlotMplWidget` entry becomes the panel and its four buttons.** Replace:

```yaml
- id: mcaPlotMplWidget
  kind: plot
  label: ""
  where: "MCA > top"
  handler: ""
  does: "The selected spectra, normalised (monitor, live time, absorber, gain), with the Range markers and line fits"
  workflows: [xfntr, exafs, mca-look]
  needs: "spectra selected"
  shown: always
  tooltip: false
  notes: "Observed: the default Range 1:1000 is in channels but the axis is calibrated (keV), so the marker at 1000 squeezes the spectrum to the left edge. Title clipped. Has a matplotlib toolbar."
```

with:

```yaml
- id: mcaSpectraPanel
  kind: plot
  label: ""
  where: "MCA > Spectra > top"
  handler: mcaPlotSettings
  does: "The selected spectra, normalised (monitor, live time, absorber, gain), with the Range lines, line fits, residuals and line markers"
  workflows: [xfntr, exafs, mca-look]
  needs: "spectra selected"
  shown: always
  tooltip: true
  notes: "#475 (2026-12-06): pyqtgraph (views.spectra) in place of the matplotlib canvas mcaPlotMplWidget, whose plot key it keeps for Plot options. Wheel zoom, left-drag pan, right-drag box zoom; its own bar below."
- id: mcaSpectraHomePushButton
  kind: button
  label: "Home"
  where: "MCA > Spectra (the panel's bar)"
  handler: SpectraPanel.home
  does: "The plot as drawn: every point, or the fixed ranges of Plot options"
  workflows: [xfntr, exafs, mca-look]
  needs: "spectra drawn"
  shown: always
  tooltip: true
  notes: "#475"
- id: mcaSpectraBackPushButton
  kind: button
  label: "Back"
  where: "MCA > Spectra (the panel's bar)"
  handler: SpectraPanel.back
  does: "The view before the last zoom, pan, Home or Show all"
  workflows: [xfntr, exafs, mca-look]
  needs: "a view changed since the spectra were drawn"
  shown: always
  tooltip: true
  notes: "#475; greyed with nothing to go back to"
- id: mcaSpectraShowAllPushButton
  kind: button
  label: "Show all"
  where: "MCA > Spectra (the panel's bar)"
  handler: SpectraPanel.show_all
  does: "Every point drawn, whatever the fixed ranges"
  workflows: [xfntr, exafs, mca-look]
  needs: "spectra drawn"
  shown: always
  tooltip: true
  notes: "#475: the image panel's Fit all, named apart from the Fit All fit button on the same tab"
- id: mcaSpectraSaveImagePushButton
  kind: button
  label: "Save image…"
  where: "MCA > Spectra (the panel's bar)"
  handler: mcaSaveImage
  does: "Writes the plot as drawn to PNG, PDF or SVG, drawn again by matplotlib (views.spectra_save)"
  workflows: [xfntr, exafs, mca-look]
  needs: "spectra drawn"
  shown: always
  tooltip: true
  notes: "#475; greyed with no spectra drawn"
```

**`ngui/layout.py`, edit 1: The plot placeholder.** Replace:

```python
[PLOT('mcaPlotMplWidget', 
```

with:

```python
[PLOT('mcaSpectraPanel', 
```

**`ngui/layout.py`, edit 2: The panel's bar retired in this layout, in `RETIRED`, just above `'statusProgressCancelButton'`.** Replace:

```python
    'statusProgressCancelButton':
```

with:

```python
    **{cid: 'The MCA spectra panel\'s own bar under the plot (#475); this layout\'s plot placeholder stands for '
            'the panel with its bar' for cid in (
        'mcaSpectraHomePushButton', 'mcaSpectraBackPushButton', 'mcaSpectraShowAllPushButton',
        'mcaSpectraSaveImagePushButton')},
    'statusProgressCancelButton':
```

Then regenerate the inventory text the ngui tests read:

```bash
"$(git config lss.python)" tests/tools/ngui_inventory.py
```

Expected: `wrote ngui\inventory_text.py (… bytes)`; `git diff --stat ngui/inventory_text.py` shows the
`mcaPlotMplWidget` entry replaced by `mcaSpectraPanel` and the four buttons.

- [ ] **Step 7: Check that nothing reads the canvas any more**

```bash
git grep -n "mcaPlotMplWidget\|mcaMarkerArtists\|drawMcaFitCurves\|_lss_mca_fit" -- '*.py' '*.ui'
```

Expected, and nothing else (MEASURED in the dry run): `plot_key='mcaPlotMplWidget'` in `setupMcaLayout`; in
`tests/test_gui_mca_plots.py` the plot id `'mcaPlotMplWidget:0'` (twice) and `not hasattr(w.ui, 'mcaPlotMplWidget')`;
the plot key and id in `tests/test_plotoptions_panel.py` and `tests/test_views_spectra_save.py`.

- [ ] **Step 8: Run the rewritten tests and every test that drives the MCA tab**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_mca_plots.py \
  tests/test_gui_mca_line_markers.py tests/test_gui_peakfit_residuals.py tests/test_gui_plot_options.py \
  tests/test_plot_speed.py tests/test_plotoptions_panel.py tests/test_views_spectra.py tests/test_ngui.py \
  tests/test_gui_map.py tests/test_removed_controls.py tests/test_gui_mca_fit_check.py \
  tests/test_gui_mca_accept_rows.py tests/test_gui_mca_fit_recommended.py tests/test_gui_mca_width_column.py \
  tests/test_live_mca_lines.py tests/test_mca_xeray.py tests/test_gui_absfac_energy.py \
  tests/test_gui_error_budget.py tests/test_guards_remaining.py tests/test_fluorescence_absorber.py \
  tests/test_gui_export_save.py tests/test_gui_workbook.py tests/test_xfntr.py tests/test_monitor_gain.py \
  tests/test_per_photon.py tests/test_mca_channels.py tests/test_mca_merge.py tests/test_gui_docks.py \
  tests/test_gui_reduction_options.py tests/test_gui_export_names.py tests/test_gui_export_notice.py \
  tests/test_start_imports.py tests/test_gui_workflows.py
```

Expected: 243 passed and 1 failed in the dry run: `tests/test_ngui.py::test_window_builds_with_every_placed_control`, the precondition's environment failure (it may pass on your screen). Any other failure is yours: fix it before committing.

- [ ] **Step 9: Commit** (do not push yet: Task 5 wires Save image…)

```bash
git add mainwindow.py mainwindow.ui docs/gui/inventory/mca.yaml ngui/layout.py ngui/inventory_text.py \
  tests/test_gui_mca_plots.py tests/test_gui_mca_line_markers.py tests/test_gui_peakfit_residuals.py \
  tests/test_gui_plot_options.py tests/test_plot_speed.py
git commit -m "MCA tab: the spectra on the pyqtgraph panel; the matplotlib canvas removed (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 5: Save image… below the spectra

**Announce on #55 first:** "Task 5 of the #475 plan edits `mainwindow.py`: `setupMcaLayout` (one line) and a new
`mcaSaveImage` after `redrawMcaKeepingView`."

**Files:**
- Modify: `mainwindow.py` (`setupMcaLayout`; new `mcaSaveImage`)
- Test: `tests/test_gui_mca_plots.py` (one test added)

**Interfaces:** consumes `SpectraPanel.save_requested`, `SpectraPanel.state()` and
`views.spectra_save.save_spectra(state, path)`; the window's `saveNotice`, `notify` and `exportNotice`, as the
Pilatus view's Save image… uses them.

- [ ] **Step 1: Write the failing test**

**`tests/test_gui_mca_plots.py`, edit 1: New: Save image….** Replace:

```python
def test_an_ev_calibration_is_read_in_kev():
```

with:

```python
def test_the_spectra_are_saved_as_drawn(xf, qapp, recorder, tmp_path):
    """Save image… below the spectra (#475): the file matplotlib draws from the panel; nothing drawn, no dialog."""
    w = xf
    recorder.save_name = str(tmp_path / 'spectra')                           # no extension typed: .png added
    w.mcaSpectra.save_button.click()
    assert os.path.getsize(str(tmp_path / 'spectra.png')) > 1000
    w.mcaSpectra.clear()
    assert not w.mcaSpectra.save_button.isEnabled()                          # greyed with nothing drawn
    recorder.save_name = str(tmp_path / 'none.png')
    w.mcaSaveImage()
    assert not os.path.exists(str(tmp_path / 'none.png'))                    # no dialog: nothing to save
    assert recorder.exceptions == []


def test_an_ev_calibration_is_read_in_kev():
```

**`tests/test_gui_mca_plots.py`, edit 2: Import os.** Replace:

```python
import numpy as np
import pytest
```

with:

```python
import os

import numpy as np
import pytest
```

- [ ] **Step 2: Run it and watch it fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_mca_plots.py -k saved_as_drawn
```

Expected: FAIL: no `spectra.png` is written (`FileNotFoundError` from `os.path.getsize`).

- [ ] **Step 3: Wire it**

**`mainwindow.py`, edit 1: In `setupMcaLayout`, after the line that sets `top.plot_options`.** Replace:

```python
        top.plot_options=(lambda:self.plotOptions('mcaTab'))
```

with:

```python
        top.plot_options=(lambda:self.plotOptions('mcaTab'))
        top.save_requested.connect(self.mcaSaveImage)
```

**`mainwindow.py`: a new method after `redrawMcaKeepingView`** (after its last line and the blank line that follows):

```python
    def mcaSaveImage(self,*args):
        """Save image… below the spectra (#475): the plot as the panel shows it, in a PNG, PDF or SVG drawn by
        matplotlib (views.spectra_save). With no spectra drawn, no dialog: there is nothing to save."""
        st=self.mcaSpectra.state()
        if not st['spectra']:
            self.saveNotice('Select some spectra first: none are drawn.')
            return
        name,chosen=QFileDialog.getSaveFileName(self,'Save the spectra plot',self.directory,
                                                'PNG (*.png);;PDF (*.pdf);;SVG (*.svg)')[:2]
        name=str(name)
        if not name:
            return
        if not os.path.splitext(name)[1]:       # matplotlib would add .png itself: name the file that is written
            name+=next((e for e in ('.png','.pdf','.svg') if '*'+e in str(chosen)),'.png')
        from views import spectra_save
        try:
            spectra_save.save_spectra(st,name)
        except Exception as e:
            self.notify('The spectra plot was not saved: %s' % e)
            return
        self.exportNotice([name])

```

- [ ] **Step 4: Run the MCA plot tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_mca_plots.py tests/test_views_spectra_save.py
```

Expected: all pass (the file's 10 + 2).

- [ ] **Step 5: Commit** (push point: the controller pushes Tasks 4 and 5 together)

```bash
git add mainwindow.py tests/test_gui_mca_plots.py
git commit -m "MCA spectra: Save image writes the plot as drawn, PNG, PDF or SVG (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: the legend combo names matplotlib's places

The MCA legend combo passes `index + 1` to matplotlib's `loc` code, and its third item read "lower right" where
code 3 is "lower left": two items said "lower right" and the third drew lower left. The panel keeps the codes, so the
fix is the item's text.

**Files:**
- Modify: `mainwindow.ui` (`mcaLegendLocComboBox`, third item); regenerate `ngui/inventory_text.py`
- Test: `tests/test_gui_mca_plots.py` (one test added)

- [ ] **Step 1: Write the failing test**

**`tests/test_gui_mca_plots.py`, edit 1: New: the legend places.** Replace:

```python
def test_an_ev_calibration_is_read_in_kev():
```

with:

```python
def test_the_legend_places_are_matplotlibs(xf, qapp, recorder):
    """The legend combo's places, in order, are matplotlib's codes 1..10: the third said 'lower right' and drew
    'lower left' (code 3) before #475."""
    from matplotlib.legend import Legend
    w = xf
    box = w.ui.mcaLegendLocComboBox
    names = {code: name for name, code in Legend.codes.items()}
    assert [box.itemText(i) for i in range(box.count())] == [names[i + 1] for i in range(box.count())]
    assert box.count() == 10
    w.ui.mcaLegendCheckBox.setChecked(True)
    box.setCurrentIndex(2)
    assert box.currentText() == 'lower left' and w.mcaSpectra.state()['legend']['loc'] == 3
    assert recorder.exceptions == []


def test_an_ev_calibration_is_read_in_kev():
```

- [ ] **Step 2: Run it and watch it fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_mca_plots.py -k legend_places
```

Expected: FAIL at the first assert: `'lower right'` against `'lower left'` at index 2.

- [ ] **Step 3: Rename the item** (this "old" text occurs once in `mainwindow.ui`: it is the only "upper left" item
  followed by "lower right")

**`mainwindow.ui`, edit 1: The third item of `mcaLegendLocComboBox`.** Replace:

```xml
               <item>
                <property name="text">
                 <string>upper left</string>
                </property>
               </item>
               <item>
                <property name="text">
                 <string>lower right</string>
                </property>
               </item>
```

with:

```xml
               <item>
                <property name="text">
                 <string>upper left</string>
                </property>
               </item>
               <item>
                <property name="text">
                 <string>lower left</string>
                </property>
               </item>
```

Then:

```bash
"$(git config lss.python)" tests/tools/ngui_inventory.py
```

Expected: `ngui/inventory_text.py`'s `mcaLegendLocComboBox` list now reads `'upper right', 'upper left', 'lower left',
'lower right', …`.

- [ ] **Step 4: Run**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_mca_plots.py tests/test_ngui.py tests/test_gui_map.py
```

Expected: all pass except the environment failure named in the precondition, if it fails on your screen.

- [ ] **Step 5: Commit**

```bash
git add mainwindow.ui ngui/inventory_text.py tests/test_gui_mca_plots.py
git commit -m "MCA legend combo: the third place is lower left, where matplotlib put it (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: speed, measured and guarded

A `-m bench` case at 100 and 1000 spectra writes its own section of `docs/timings.md`, and the quick suite gets a
guard that 300 spectra draw well under a second. `tests/test_bench_selection.py` rewrites the whole table today
(`open(OUT, 'w')`); it is changed to keep the other benches' sections.

**Files:**
- Create: `tests/benchout.py`, `tests/test_benchout.py`, `tests/test_bench_mca_spectra.py`
- Modify: `tests/test_views_spectra.py` (the guard), `tests/test_bench_selection.py`
- Modify: `docs/timings.md` (written by the bench in Step 6)

- [ ] **Step 1: Write the failing test of the section writer** `tests/test_benchout.py`:

```python
"""tests/benchout.py (#475): a bench replaces its own section of the timings table and keeps the others'."""
import benchout


def test_a_section_is_replaced_and_the_others_kept(tmp_path):
    path = str(tmp_path / 'timings.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('# Timings\n\n| Step | Seconds |\n')
    benchout.write_section(path, 'mca-spectra', ['a 1'])
    benchout.write_section(path, 'other', ['b 1'])
    benchout.write_section(path, 'mca-spectra', ['a 2', 'a 3'])
    text = open(path, encoding='utf-8').read()
    assert text.startswith('# Timings\n\n| Step | Seconds |\n')
    assert 'a 1' not in text and text.count('<!-- bench:mca-spectra -->') == 1
    assert text.index('a 2') < text.index('b 1')                     # replaced in place
    kept = benchout.kept_sections(path)
    assert kept == ('<!-- bench:mca-spectra -->\na 2\na 3\n<!-- /bench:mca-spectra -->\n\n'
                    '<!-- bench:other -->\nb 1\n<!-- /bench:other -->')
    assert benchout.kept_sections(str(tmp_path / 'none.md')) == ''
    assert not (tmp_path / 'timings.md.lock').exists()
```

Run: `"$(git config lss.python)" -m pytest -n0 -q tests/test_benchout.py`. Expected: `ModuleNotFoundError: No
module named 'benchout'`.

- [ ] **Step 2: Write `tests/benchout.py`:**

```python
"""Sections of docs/timings.md that each bench owns (#475), so that one bench's run keeps the others' tables.

A section is the text between ``<!-- bench:NAME -->`` and ``<!-- /bench:NAME -->``. ``write_section`` replaces
its own section (or appends it); ``kept_sections`` returns every section, for a bench that writes the whole file
(test_bench_selection.py) to put back. A lock file beside the table keeps two benches from writing at once."""
import os
import re
import time

LOCK_WAIT_S = 30.0


def _marks(name):
    return '<!-- bench:%s -->' % name, '<!-- /bench:%s -->' % name


def kept_sections(path):
    """Every marked section in ``path`` (with its marks), in order, as one string ('' when there is none)."""
    if not os.path.exists(path):
        return ''
    with open(path, encoding='utf-8') as f:
        text = f.read()
    found = re.findall(r'<!-- bench:([\w-]+) -->.*?<!-- /bench:\1 -->', text, flags=re.S)
    out = []
    for name in found:
        a, b = _marks(name)
        out.append(text[text.index(a):text.index(b) + len(b)])
    return '\n\n'.join(out)


class _Lock:
    def __init__(self, path):
        self.path = path + '.lock'

    def __enter__(self):
        end = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                if time.monotonic() > end:
                    raise TimeoutError('another bench holds %s' % self.path)
                time.sleep(0.1)

    def __exit__(self, *exc):
        os.remove(self.path)


def write_section(path, name, lines):
    """Replace section ``name`` of ``path`` with ``lines`` (appended when it is not there yet)."""
    a, b = _marks(name)
    block = '\n'.join([a] + list(lines) + [b])
    with _Lock(path):
        text = ''
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                text = f.read()
        if a in text and b in text:
            text = text[:text.index(a)] + block + text[text.index(b) + len(b):]
        else:
            text = text.rstrip('\n') + ('\n\n' if text.strip() else '') + block + '\n'
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
```

Run it again. Expected: 1 passed.

- [ ] **Step 3: Keep the other sections in `tests/test_bench_selection.py`**

**`tests/test_bench_selection.py`, edit 1: Import benchout.** Replace:

```python
import pytest

import sweep
```

with:

```python
import pytest

import benchout
import sweep
```

**`tests/test_bench_selection.py`, edit 2: Keep the other benches' sections.** Replace:

```python
    with open(OUT, 'w') as f:
        f.write('\n'.join(lines) + '\n')
```

with:

```python
    kept = benchout.kept_sections(OUT)              # the other benches' sections (#475: the MCA spectra panel)
    with open(OUT, 'w') as f:
        f.write('\n'.join(lines) + '\n' + ('\n' + kept + '\n' if kept else ''))
```

- [ ] **Step 4: The bench** `tests/test_bench_mca_spectra.py`:

```python
"""Wall-clock timing of the MCA spectra panel (views.spectra, #475) at 100 and 1000 spectra, against the matplotlib
drawing it replaced (mplwidget.errorbars, 'o-', a legend entry each), on synthetic 2048-channel spectra.

Not a pass/fail test: it writes its section of docs/timings.md (or of the file in LSS_BENCH_OUT), between the
marks ``<!-- bench:mca-spectra -->`` (tests/benchout.py). Run with

    pytest -m bench -n0 -s tests/test_bench_mca_spectra.py

Each step is timed from the call until the view has painted (``repaint`` of the viewport: pyqtgraph builds its
paths at paint)."""
import os
import platform
import time

import numpy as np
import pytest

import benchout
import spectrapix as sx
from views import spectra as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('LSS_BENCH_OUT', os.path.join(ROOT, 'docs', 'timings.md'))
SIZE = (3022, 600)                     # the tab's width on the owner's screen (#475's table: 3022 px)

pytestmark = [pytest.mark.gui, pytest.mark.bench]


def _timed(fn):
    t = time.perf_counter()
    fn()
    return time.perf_counter() - t


def _mpl(sp, logy):
    """The matplotlib drawing of before #475: errorbars 'o-' per spectrum, a legend, an Agg draw."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    import mplwidget
    fig = Figure(figsize=(SIZE[0] / 100.0, SIZE[1] / 100.0), dpi=100)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for s in sp:
        mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='o-', label=s['label'])
    if logy:
        ax.set_yscale('log')
    ax.legend(loc=1)
    fig.canvas.draw()


def test_mca_spectra_timings(qapp, recorder):
    p = S.SpectraPanel()
    host = sx.host(qapp, p, size=SIZE)
    paint = p.glw.viewport().repaint
    rows = []
    for n in (100, 1000):
        a, b = sx.spectra(n, seed=1), sx.spectra(n, seed=2)
        plot = dict(spectra=a, legend=True, title='Fluorescence Spectrum', xlabel='Energy (eV)', ylabel='Intensity')
        p.clear()
        paint()
        rows.append(('%d spectra: build and paint' % n, _timed(lambda: (p.show_plot(plot), paint())),
                     'markers and full legend' if n <= S.DETAIL_MAX else '1 px lines, legend collapsed'))
        rows.append(('%d spectra: repaint' % n, _timed(paint), ''))
        rows.append(('%d spectra: selection change (other spectra)' % n,
                     _timed(lambda: (p.show_plot(dict(plot, spectra=b)), paint())), 'pool items reused'))
        rows.append(('%d spectra: log y on' % n,
                     _timed(lambda: (p.show_plot(dict(plot, spectra=b, logy=True), view='keep'), paint())), ''))
        p.user_zoom(((4000.0, 8000.0), tuple(p.view_range()[1])), 'box')
        rows.append(('%d spectra: zoom' % n,
                     _timed(lambda: (p.user_zoom(((5000.0, 7000.0), tuple(p.view_range()[1])), 'box'), paint())),
                     ''))
        rows.append(('%d spectra, matplotlib before #475: replot' % n, _timed(lambda: _mpl(a, False)),
                     "'o-' and a legend entry each"))
        rows.append(('%d spectra, matplotlib before #475: replot, log y' % n, _timed(lambda: _mpl(a, True)), ''))
    host.close()
    lines = ['## The MCA spectra panel (#475)', '',
             'Written by `pytest -m bench -n0 tests/test_bench_mca_spectra.py`. Synthetic 2048-channel spectra '
             '(about 74 %% of the channels zero), a %d x %d px view, offscreen Qt, %s, Python %s. Single run.'
             % (SIZE[0], SIZE[1], platform.machine(), platform.python_version()), '',
             '| Step | Seconds | Note |', '|---|---|---|']
    lines += ['| %s | %.2f | %s |' % r for r in rows]
    benchout.write_section(OUT, 'mca-spectra', lines)
    print('\n'.join(lines))
    assert recorder.exceptions == []
```

- [ ] **Step 5: The quick-suite guard.** In `tests/test_views_spectra.py`:

**`tests/test_views_spectra.py`, edit 1: Import time.** Replace:

```python
"""
import numpy as np
```

with:

```python
"""
import time

import numpy as np
```

Append at the end of the file:

```python
def test_300_spectra_draw_well_under_a_second(panel, recorder):
    """The quick suite's guard (#475): 300 spectra of 2048 channels, 1 px lines, built and painted. MEASURED in the
    plan's dry run: 0.21 s (best of 3, the CPU shared); matplotlib replotted 1000 in 9.6 s (#475)."""
    data = sx.spectra(300)
    best = np.inf
    for _ in range(3):
        t = time.perf_counter()
        panel.show_plot(dict(spectra=data))
        panel.glw.viewport().repaint()
        best = min(best, time.perf_counter() - t)
    assert best < 1.0, 'best of 3: %.2f s' % best
    assert recorder.exceptions == []
```

Run:

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_views_spectra.py tests/test_benchout.py
```

Expected: 13 + 1 passed. The guard took 0.21 s best of 3 in the dry run; if it takes more than 0.5 s on your
machine, say so in your report (CI runners are slower), but do not raise the limit.

- [ ] **Step 6: Run the bench and keep its table**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -m bench -n0 -s -q tests/test_bench_mca_spectra.py
```

Expected: 1 passed in about a minute (matplotlib's 1000-spectra replots take most of it); `docs/timings.md` ends
with the section `<!-- bench:mca-spectra -->` … `<!-- /bench:mca-spectra -->`, 14 rows. Read the numbers: the
panel's "1000 spectra: build and paint" should be several times below matplotlib's "1000 spectra … replot". If it is
not, stop and report: do not commit a table that contradicts the guard.

- [ ] **Step 7: Commit**

```bash
git add tests/benchout.py tests/test_benchout.py tests/test_bench_mca_spectra.py tests/test_views_spectra.py \
  tests/test_bench_selection.py docs/timings.md
git commit -m "MCA spectra panel: bench at 100 and 1000 spectra, and a 300-spectra guard in the quick suite (#475)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 8: the trail

**Files:**
- Modify: `docs/MANUAL_NOTES.md` (a new entry at the end)
- Modify: `docs/gui/assessment_b.md` (two "Since #475" notes)
- Create: `docs/notes/2026-12-06-mca-spectra-panel.md`

No `OUTPUT_DECISIONS` row: nothing saved or exported changes. `docs/manual/controls.md` and the GUI map are not
regenerated (main man does those at a release).

- [ ] **Step 1: Append to `docs/MANUAL_NOTES.md`** (after the last line of the file, with one blank line before):

```markdown
## MCA spectra drawn by pyqtgraph: many spectra at once (#475, 2026-12-06)

- **Control:** the MCA tab's spectra plot (Spectra sub-tab, top), and the bar below it: Home, Back, Show all,
  Save image… and the cursor readout.
- **What it does:** the spectra are drawn by pyqtgraph instead of matplotlib, so that many spectra at once (an
  EXAFS run) stay quick: 300 spectra draw in about 0.2 s (matplotlib replotted 1000 in 9.6 s, #475). Everything the
  plot showed is still there: the energy or channel axis, the Offset factors, a colour and a label per spectrum,
  the error bars, log x and y, the grid, the legend and its place, the Range lines, Fit lines' curves, the older
  Fit Peak dialog's fit and its residuals strip, and the line markers with their labels and tips. On a log axis,
  zeros are drawn down to the bottom of the plot as before, so an isolated channel between zeros is a spike.
  The mouse wheel zooms about the cursor, a left-drag pans, a right-drag zooms to a box. Home returns to the plot
  as drawn (or Plot options' fixed ranges), Back to the view before the last move, Show all to every point. The
  readout names the point under the cursor and the spectrum drawn within 10 pixels of it. Save image… writes the
  plot as it is on screen (its size, zoom, legend and markers) to PNG, PDF or SVG, drawn by matplotlib.
- **When to use it:** as before; with many spectra, zoom and pan freely.
- **Caveat:** above 20 spectra the spectra are thin lines without point markers, and the legend lists the first,
  "… N more" and the last (the Legend box's tooltip says so). The Range lines now span the plot's full height. The
  legend place list's third item now reads "lower left", where matplotlib always put it. Plot options reach the
  plot as before, except the point index labels (this plot has none) and "Axes and curves…" (matplotlib's editor:
  it lists the integrals plot only). The grid's lines replace the tick marks while the grid shows; "in and out"
  ticks are drawn "out"; marker labels sit on a white box. Saved numbers and files are unchanged.
- **Where:** `views/spectra.py`, `views/spectra_save.py`; `mainwindow.py` `mcaPlotSettings`; note
  `docs/notes/2026-12-06-mca-spectra-panel.md`.
```

- [ ] **Step 2: Two notes in `docs/gui/assessment_b.md`.** Replace:

```markdown
- The legend-position combos on Reflectivity and MCA list "lower right" twice and no "lower
  left"; the third item puts the legend lower left. Plot's list is right. [seen list; read effect]
```

with:

```markdown
- The legend-position combos on Reflectivity and MCA list "lower right" twice and no "lower
  left"; the third item puts the legend lower left. Plot's list is right. [seen list; read effect]
  Since #475 (2026-12-06): the MCA combo's third item reads "lower left". `refLegendLocComboBox`,
  `spLegendLocComboBox` and `cutLegendLocComboBox` still read "lower right" there (follow-up).
```

and replace:

```markdown
- Integral plot: legend "#0" always on, no log/grid/legend controls (the spectrum plot has them). [seen]
```

with:

```markdown
- Integral plot: legend "#0" always on, no log/grid/legend controls (the spectrum plot has them). [seen]
- Since #475 (2026-12-06): the spectrum plot is a pyqtgraph panel (`views/spectra.py`) with Home, Back, Show all,
  Save image… and a readout below it; above 20 spectra it draws thin lines and a collapsed legend. The integral
  plot is still matplotlib.
```

- [ ] **Step 3: Create `docs/notes/2026-12-06-mca-spectra-panel.md`:**

```markdown
# The MCA spectra on a pyqtgraph panel: drawn as matplotlib drew them, and quick with many spectra

- **Date, who:** 2026-12-06, GUI manager session (found while doing #475)
- **Answer:** the MCA spectra plot (`views/spectra.py`) draws what the matplotlib canvas drew and stays quick with
  hundreds of spectra. Four results:
  1. **Parity.** Colours (matplotlib's cycle, spectrum k in C(k % 10)), line and marker sizes (1.5 pt, 6 pt at
     100 dpi) and the first view (matplotlib's `autoscale(tight=True)`, for linear, log y and log x + y, with the
     range lines and fits) equal matplotlib's, compared against matplotlib itself in the tests.
  2. **Log zeros.** pyqtgraph's log mode drops values ≤ 0, so an isolated channel between zeros vanished. The panel
     draws them 100 decades below the smallest positive value (matplotlib clipped them to 1e-1000) and stops zooming
     out one decade above that floor. With a 20-decade floor a spike's sides slanted and only 0.79 of its column
     showed; with 100 the whole column shows down to views of 1e-3 decades, the narrowest allowed.
  3. **The detail threshold, 20 spectra.** With markers and 2 px lines, 20 spectra build in 0.17 s, repaint in
     0.06 s and zoom in 0.04 s; 50 take 0.40, 0.16 and 0.10 s. A 2 px line repaints about ten times slower than a
     1 px one. Above 20 the panel draws 1 px lines without markers and collapses the legend.
  4. **Speed.** 300 spectra of 2048 channels draw (build and paint) in 0.21 s, best of 3; 1000 in about 1.1 s,
     linear or log. #475 measured 9.6 s for matplotlib to replot 1000. The bench table is in `docs/timings.md`,
     section "The MCA spectra panel (#475)".
- **How it is known:** tests `tests/test_views_spectra.py` (parity, floor, legend, markers, residual strip, Plot
  options, navigation, deferral, the 300-spectra guard) and `tests/test_views_spectra_save.py`; the plan's dry run
  (2026-12-06, offscreen, synthetic spectra, the CPU shared with other sessions) for the threshold and speed
  numbers; `pytest -m bench -n0 tests/test_bench_mca_spectra.py` for the table.
- **Numbers that changed** (rule 1, if any): none. Output files and reduced numbers are untouched; only the screen
  drawing changed.
```

- [ ] **Step 4: Check the privacy rule on everything this plan added**

```bash
git diff origin/main --stat
git diff origin/main | grep -nE "[A-Za-z]:\\\\Users|/Users/|AppData" || echo "no local paths"
```

Expected: `no local paths`.

- [ ] **Step 5: Commit** (push point)

```bash
git add docs/MANUAL_NOTES.md docs/gui/assessment_b.md docs/notes/2026-12-06-mca-spectra-panel.md
git commit -m "Trail for the MCA spectra panel (#475): manual notes, assessment notes, a note" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


## Appendix A: old assertions and their new form (rule 1)

The old tests read matplotlib's artists (`ax.lines`, `Line2D.get_*`, `ax.get_legend()`, `ax._lss_residuals`,
`MouseEvent`). The new ones read the panel's `state()` (what it was told to draw, merged with the styles it drew
them with), its items in the view (`vb.childGroup.childItems()`: items added with `ignoreBounds` are not in
`vb.addedItems`, READ), and real Qt mouse events. Where an old assertion checked a drawn property, the new one
checks the same property of the drawn item or of the state the items are built from, and Task 1's tests check that
the items equal the state (`test_colours_widths_and_paths_are_the_canvas_s`).

### Shared helpers used in the "new" column

- `_fits(w, kind)` (in `test_gui_mca_plots.py`): `w.mcaSpectra.state()['fits']` with a `key` `(n, kind)`; the old
  one filtered `ax.lines` by `_lss_mca_fit`.
- `_spectrum(w, n)`: the drawn spectrum whose label starts with `n + 1`, as the old code found it in
  `data_curves(ax)` by the same prefix.
- `_markers(w)` (in `test_gui_mca_line_markers.py`): `(state()['markers'], the view's items with _lss_tip)`; the old
  one returned `(lines with _lss_tip, texts with _lss_marker)`.
- `spectrapix.move(panel, x, y, dx)`: a real `QMouseEvent` MouseMove on the viewport at the data point, `dx` pixels
  to the right, after a 20 ms wait (pyqtgraph drops moves closer than 10 ms, MEASURED in #465).
- `panelpix.same(a, b)` (existing, #465): deep equality of states holding arrays.

### tests/test_gui_mca_plots.py — 9 tests (6 touch the spectra plot), 2 added

| Test | Old assertion | New form | Meaning kept |
|---|---|---|---|
| `test_fit_curves_sit_on_their_spectra_at_the_fitted_centre` | `{l.get_linewidth()}` = {1.6} / {1.8} | `{f['width']}` = {1.6} / {1.8} | the widths drawn (the state holds the widths the curves are drawn with; Task 1 checks state = items) |
| same | `[l.get_label()] == ["reader's fit", '_nolegend_', '_nolegend_']` | `[f['legend']] == [True, False, False]`, and with the Legend box on, the legend's entries hold "reader's fit" and "XeRay fit" once each | one legend entry per kind; now also checked in the drawn legend itself |
| same | `data_curves(ax)` names count "reader's fit" 3 times | `curve_names().count("reader's fit") == 3` | Plot options can style all three by name |
| same | `line.get_xdata() / EV`, `line.get_ydata()` against `r.model(x)` | `line['x'] / EV`, `line['y']`, the same comparisons | each curve is its fit's model, in eV |
| `test_fit_curves_are_drawn_finely_whatever_the_range` | `get_xdata()` within the spectrum's energies; median step ≤ step / 4 | `line['x']`, the same bounds and step | unchanged |
| `test_fit_curves_follow_the_offset_and_the_selection` | `get_ydata() == f * r.model(x)`; the spectrum found in `data_curves(ax)` by label | the same on `line['y']`; the spectrum from `state()['spectra']` by the same label prefix | each curve times its spectrum's Offset factor, on the spectrum |
| `test_plot_options_keep_the_zoom_and_the_fit` | `ax.set_xlim/ylim` by code; after a style change `ax.get_xlim/ylim` unchanged; the first curve's `get_linewidth() == 3.0`; a fixed range applied | `p.user_zoom(…, 'box')` (a user's zoom, as the old test meant); `view_range()` unchanged; `state()['spectra'][0]['width'] == 3.0`; the fixed range applied. Added: the dialog lists the panel first with the id `'mcaPlotMplWidget:0'`, its y label placeholder is 'Intensity', and the Axes and curves… menu does not list it | the zoom and the fits survive a style change; the width rule reaches the first spectrum; fixed ranges apply at once |
| `test_the_split_and_the_range_are_kept` | `split.widget(0) is w.ui.mcaPlotMplWidget` | `split.widget(0) is w.mcaSpectra`; added: `w.ui.mcaSpectraPanel is w.mcaSpectra` and no `mcaPlotMplWidget` left on `w.ui` | the spectra above the integrals in the splitter |
| `test_fit_lines_on_an_ev_calibrated_series` | x of the first drawn curve, `data_curves(ax)[0][0].get_xdata()` | `state()['spectra'][0]['x']` | the spectra are drawn in eV |
| `test_the_lower_pane_…`, `test_a_new_window_…`, `test_an_ev_calibration_…` | (the integrals plot, the preferences, the parser) | unchanged | — |
| `test_the_spectra_are_saved_as_drawn` (added, Task 5) | — | Save image… writes a PNG (`.png` added to a name without one); with nothing drawn the button is greyed and `mcaSaveImage` opens no dialog | new control |
| `test_the_legend_places_are_matplotlibs` (added, Task 6) | — | the combo's ten texts are matplotlib's names for codes 1..10; index 2 draws code 3, 'lower left' | the fixed mislabel |

### tests/test_gui_mca_line_markers.py — 3 tests (3 touch the spectra plot)

| Test | Old assertion | New form | Meaning kept |
|---|---|---|---|
| fixture `xf` | — | `window.resize(1600, 1000)` before the selection | the old canvas had its own size; the panel needs room to place labels and to point at a line (the markers do not depend on it) |
| `test_lines_marked_for_an_element` | none drawn by default: `_markers(ax) == ([], [])` | `_markers(w) == ([], [])` | unchanged |
| same | the texts are the `xrf_lines.markers('Zn K', 10.0)` labels; each line's x is its energy in eV | `state()['markers']` labels and `energy` against the same list; each marker's drawn `x`, and the view's `InfiniteLine` values, against the energies in eV (fix round 1) | the markers asked for, drawn at their energies |
| same | the other lines unchanged (`ax.lines` minus markers == the curves before, by identity); limits unchanged; not in `data_curves`; legend texts unchanged | the Lines change draws nothing again (the panel's `_apply` not called) and the view's other items are the same objects before and after (identity); the state's `spectra`, `fits` and `legend` equal (`panelpix.same`); `view` unchanged; `curve_names()` lists exactly the spectra and fits, holds no marker label, and no marker is drawn as a `PlotCurveItem` (fix round 1: the identity and the no-redraw check restore the old `ax.lines` identity; the marker-name check can fail) | markers never change a curve, the view, Plot options' curves or the legend |
| same | after `updateMcaPlotData` + `updateMCAPlotVline`, one set of markers | the same, and the view holds exactly one line and one label per marker (2 × n items with `_lss_tip`) | no duplicate markers after a redraw; now also checked on the drawn items |
| same | hover: `canvas.show_marker_tip(MouseEvent(...))` at Zn Kα shows its tip ('8.639' in it); 60 px off shows '' | `spectrapix.move` (a real Qt mouse move) at Zn Kα: `tip_shown == ka['tip']` and '8.639' in it; 60 px off: `''` | the same hover, by a real event instead of a synthetic matplotlib one |
| `test_crowded_labels_are_hidden_and_come_back_on_zoom` | `ax.set_xlim(0, 400000)`: 'Zn Kα' shown, fewer shown than all; `ax.set_xlim(9400, 10100)`: the near ones {'Zn Kβ', 'Compton', 'elastic'} shown, those out of view hidden | `p.user_zoom` to the same x ranges (y kept); the same sets from `state()['markers']` 'shown' | labels give way when crowded and come back on zoom |
| `test_scatter_only_and_unknown_energy` | label texts; the first tip names 'unknown' | the same from `state()['markers']` | unchanged |

### tests/test_gui_peakfit_residuals.py — 2 tests (1 touches the spectra plot)

| Test | Old assertion | New form | Meaning kept |
|---|---|---|---|
| `test_mca_fit_shows_its_residuals_behind_the_switch` | hidden by default: `ax._lss_residuals` None | `state()['residuals'] is None` and the strip not in the scene | hidden by default |
| same | shown: its points' x and y are `peakFitResiduals`' | `state()['residuals']` x and r equal them; added: the strip is in the scene and its points' y are r | the residuals drawn are the fit's; now also on the drawn item |
| same | a line's label holds 'χ²/dof' | a fit's name holds 'χ²/dof' | the label reports χ²/dof |
| same | switch off, then another frame: `_lss_residuals` None | `state()['residuals'] is None` and the strip out of the scene, both times | the switch and a new frame hide them |
| `test_plot_tab_fit_shows_its_residuals` | (the Plot tab's matplotlib canvas) | unchanged | — |

### tests/test_gui_plot_options.py — 4 tests (1 line touches the spectra plot)

| Test | Old assertion | New form | Meaning kept |
|---|---|---|---|
| `test_one_entry_matplotlibs_editor_from_inside` | the toolbars of `specPlotMplWidget`, `mcaPlotMplWidget`, `refRefDataPlotwidget`, `pilMplWidget` hide `edit_parameters` | the three matplotlib canvases as before; the panel has no toolbar at all and pyqtgraph's own menus are off (`vb.menuEnabled()`, `plot.menuEnabled()` False) | one entry to the options: no second editor on the spectra |
| the other 3 | (the specPlot canvas) | unchanged | — |

### tests/test_plot_speed.py — 3 tests (1 touches the spectra plot)

| Test | Old assertion | New form | Meaning kept |
|---|---|---|---|
| `test_mca_spectra_are_drawn_with_one_bar_path_each` | 60 spectra, log y; 60 `Line2D` of 3 × 2048 points (the bars); no `LineCollection` with more than 2 segments; 60 legend texts | 60 spectra, log y (`state()['logy']`, `scales()`, and as drawn: the left axis in log mode and a y log floor in use, fix round 1); exactly 120 `PlotCurveItem`s in the view (fix round 1), of which 60 bar ones (`connect='pairs'`, 2 × 2048 points) and 60 data paths of 2048 points; no `ScatterPlotItem` (no item per point); 60 distinct labels in the state, and the legend collapsed to [first, '… 58 more', last] | one bar path and one data path per spectrum, nothing per channel; every spectrum named. The 60 legend entries become 3 by design above `DETAIL_MAX` (Intended visible change 2); the 60 names are still checked |
| `test_errorbars_draws_errorbars_bars`, `test_mesh_draws_pcolors_cells` | (mplwidget helpers) | unchanged | — |

### Added in Task 4's fix round 1 (the review's Important finding and its minor 7)

- `tests/test_views_spectra.py::test_a_view_set_while_the_drawing_waits_is_the_one_shown`: behind another tab, a
  `set_view_range` after a waiting `show_plot(view='home')` is the view shown; markers set while hidden keep the
  user's zoom; a `show_plot(view='home')` after the view still ends on Home.
- `tests/test_gui_mca_plots.py::test_plot_options_copied_from_another_tab_keep_the_zoom_of_the_spectra`: "Copy to
  all tabs" from the Spec tab redraws the hidden MCA tab; its zoom is the view shown on return.
- `tests/test_xfntr.py::test_fit_all_gives_the_same_curve_shape_as_the_window_sum`: each Fit All step draws one
  spectrum and its red fit (not in the legend), zoomed on the fit as before, no markers or residuals, the legend
  upper left; one picture per frame.

### Tests deleted

None.


## Appendix B: choices taken, and the trade-offs left to the owner

**Better but more work, taken unasked (owner's rule, 2026-12-05):**

1. The first view is matplotlib's `autoscale(tight=True)` reproduced exactly (`data_view`, `nonsingular`), tested
   against matplotlib, rather than pyqtgraph's auto-range with its padding.
2. The log floor reproduces matplotlib's spikes, with zoom limits so the floor never shows, measured (Measured 3),
   rather than accepting pyqtgraph's gaps.
3. Save image… mirrors the screen (size, view, collapsed legend, markers) and puts the title above the residual
   strip, where the canvas drew the strip over it.
4. Plot options reach the panel through four duck-typed calls in `plotoptions.py`, so every option that can apply
   does, the plot id and saved options carry over, and "does not apply" is said in the dialog's menu.
5. The bench writes its own section of `docs/timings.md`, and the existing bench keeps it, rather than overwriting
   each other's tables.
6. The MCA legend combo's mislabel is fixed (Task 6), since the panel would otherwise inherit a wrong name.

**Trade-offs, with the plan's default:**

1. **One pool item per spectrum** (default) against one NaN-separated item per colour. Grouping measured up to
   1.8 × faster at 1000 spectra in this plan's probes (#475's prototype table, made before the pool and
   `ignoreBounds`, showed 1.7 against 6.6 s for the build) but changes the stacking (later
   spectra on top, bars under lines) and makes per-curve Plot options rules and the readout's "nearest spectrum"
   harder. Per-spectrum keeps today's look; 1000 spectra take about 1.1 s here.
2. **Above 20 spectra the saved file also drops the markers and collapses the legend** (default: mirror the
   screen). The other choice is a file with every marker and legend entry, which is what the canvas saved, at
   19.8 s for a 100-spectra PDF.
3. **The range lines span the full height** (default) against stopping at the largest count. Full height is
   simpler and visible at every zoom; the home view still includes the old extent.

## Appendix C: self-review

- **Spec coverage (issue-475 checklist):**
  - Spectra: energy/channel, Offset factors, colour and label, one bar path each, lines only above a threshold
    stated in a tooltip → Task 1 (`DETAIL_MAX`, `_draw_spectra`), Task 4 (`mcaPlot`, `mcaPlotSettings`, the Legend
    box's tooltip).
  - Log y with zeros, the same floor, tested → Task 1 (`FLOOR_DECADES`, `test_zeros_on_a_log_axis_are_drawn_down_to_the_bottom`).
  - Overlays: fit curves (widths 1.6 / 1.8, one legend entry per kind) → Task 4 `mcaFitCurvesDrawn`; range lines as
    `InfiniteLine` → Task 1 `_draw_ranges`; line markers with labels, overlap hiding and tips → Task 1
    `_draw_markers` / `_place_markers` / `marker_tip_at`, Task 4 `drawMcaLineMarkers`; residuals strip → Task 1
    `_draw_residuals`, Task 4; legacy Fit Peak and Fit All → Task 4 (`mcaPlotSettings`' fitted branch, `fitPeak`).
  - Legend: the place combo and the collapse above 20 → Task 1 `_draw_legend`, Task 6.
  - Grid and log x → Task 1 `_axes`.
  - Toolbar: Home, Back, zoom and pan (mouse), readout, Save; hidden-tab deferral → Task 1 (bar, `_TileBox`,
    `DEFER_HIDDEN`), Task 5.
  - Plot options: curve rules, fonts, fixed ranges, titles, `edit_axes` → Task 2, Task 4, and the table above.
  - Saving: a matplotlib redraw from state; PNG and PDF as today's → Task 3, Task 5.
  - Speed: `-m bench` at 100 and 1000 (build, repaint, selection change, log toggle) into `docs/timings.md`, and a
    quick guard at 300 → Task 7.
  - Tests to rewrite: all five → Task 4 (Appendix A).
- **No task leaves the suite red:** Tasks 1–3 add modules nothing imports; Task 4 removes the canvas and rewrites
  every test that read it in the same commit (Step 7 greps for leftovers); Tasks 5–7 each add their test with their
  code. Task 4 alone leaves Save image… unconnected, so the push point is after Task 5.
- **Placeholders:** none. Every code block is the text the dry run applied; every command was run there.
- **Names used across tasks:** `mcaSpectra`, `mcaSpectraPanel`, `mcaDrawn`, `mcaFitCurvesDrawn`, `plotTabPanels`,
  `mcaSaveImage`, `save_requested`, `plot_id()` = `'mcaPlotMplWidget:0'`, `DETAIL_MAX`, `FLOOR_DECADES`,
  `MIN_LOG_SPAN`, `NO_LIMIT`: checked against the code blocks.
- **Privacy:** the plan, its code and its commit messages hold no local path and no account name (checked by a
  grep for `Users`, `AppData` and the account before handing over).
- **Risks:** the 1 s guard on a slow CI runner (0.21 s here, best of 3); other sessions' uncommitted edits in
  `mainwindow.py` (anchors are by method and exact text: re-read before Task 4); label rotation and anchors on a
  hi-DPI screen are not covered offscreen; the legend's layout at 20 entries was not timed apart from the
  20-spectra build (0.17 s).
