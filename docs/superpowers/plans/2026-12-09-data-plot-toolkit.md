# Data-plot toolkit and the first three plots (#465 plan 4, batch 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** one shared matplotlib drawing toolkit (`views/plot.py`) with the atlas's look and lines 60 % heavier, and the
Scans tab, the Ref Patch dialogs and the Reflectivity tab drawn through it.

**Architecture:** `views/plot.py` holds the style numbers and small drawing functions that every 1D plot calls
(`colour`, `points`, `by_scan`, `fit_line`, `legend`, `scans_of`). They draw with `ax.errorbar`, so the
`ErrorbarContainer`s that Plot options' curve rules, the declutter passes and the tests read stay as they are; only the
style changes. `atlasplot.py` takes its colours and weights from it. The window's plots keep their data path and their
features (index labels, flags, masked points, joint fit, residual strips); only their curve calls change.

**Tech Stack:** Python 3, matplotlib, PyQt5; pytest (offscreen and `QT_QPA_PLATFORM=windows`).

**Spec:** `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md` Part B. The owner's words on
2026-12-09, after seeing the prototypes (NX school scans 6-9, each plot as now beside the atlas's style): first
"Figures first" (a look chosen per plot from side-by-side pictures), then "I like your prototypes. Just increase the
line weight 60%. Work on the three you showed me and send prototypes for others. Proceed systematically so we can
gain maintainability from this refactor". The inventory: `local-studies/465-plan4-look/INVENTORY.md` (outside the
clone).

## Global Constraints

- The repository is public: never write a local path (anything like `C:\Users\...`) or an account name into any
  committed file, docstring, comment, test, MANUAL_NOTES entry or commit message. Refer to the interpreter as
  `git config lss.python`.
- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is public), `Y:\`, a
  network drive, or a folder named `private`. Tests never write into `sample_data/` (a window opening a SPEC file
  writes a workbook lock beside it: copy NX school into `tmp_path` first, or use `synth`).
- Plots only: nothing that is computed or saved changes (no `_ref.txt`/`_rrf.txt` number, no `normRefData`,
  `RrfData`, `refData`, fit result). AGENTS.md rule 3's fixtures must not move.
- Never weaken a test (rule 1). A test that asserted the old look (a label, a colour, a line count) is changed only
  where the look changed on purpose, and the commit says which assertion changed and why.
- `mainwindow.py` style: dense 4-space, no space after commas, as the surrounding code. `views/*.py`: 4 spaces,
  PEP 8. `mplwidget.py` is indented with tabs (not touched here).
- The style numbers (owner, 2026-12-09, "increase the line weight 60%" of the prototype), exactly:
  `WEIGHT = 1.6`; markers `'o'`, `MARKER_MS = 3.4`, `MARKER_MEW = 0.4 * WEIGHT`; the line joining a scan's points
  `LINE_LW = 0.6 * WEIGHT`; error bars `ERROR_LW = 0.8 * WEIGHT`, `ERROR_ALPHA = 0.75`, no caps; the lower end of a bar
  on a log axis clipped at `y * LOG_CLIP`, `LOG_CLIP = 1e-3`; fit and model lines `FIT_LW = 1.0 * WEIGHT`; the atlas's
  thin curve `CURVE_LW = 0.5 * WEIGHT`; legend `LEGEND_PT = 6.5` points, no frame. Colours `SCAN_COLOURS`
  (atlasplot's eight, moved here).
- Every subagent brief forbids private and network files, as above.
- Stage files by name, never `git add -A`. Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  Subagents commit on the current branch (`gui-local`); the controller pushes.
- Run `pytest` with `git config lss.python` from the repository root, `QT_QPA_PLATFORM=offscreen`, `-n 4`; label and
  geometry checks also with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`.

## Files

- Create `views/plot.py`: the toolkit.
- Create `tests/test_views_plot.py`: its tests.
- Modify `atlasplot.py`: colours and weights from `views.plot` (its look gains the same 60 %).
- Modify `expgui/refl.py:39`: its copy of `SCAN_COLOURS` becomes `from views.plot import SCAN_COLOURS`.
- Modify `mainwindow.py`: `specPlot` (2001-2006), `updateSpecPlotData`'s fit line (about 1879) and
  `drawHeightScanFit` (1896-1911); `pilRefSameScanPlot` (9997-10020) and `pilRefPatchPlot` (10068-10153), whose two
  near-copies become one; `updateRefPlotData`'s curve calls (10378-10413). Line numbers are at 92f6a9cf; find the
  functions by name.
- Docs: `docs/MANUAL_NOTES.md` (one entry), `docs/notes/2026-12-09-data-plot-style.md` (the owner's words and the
  numbers).

---

### Task 1: the toolkit, `views/plot.py`

**Files:**
- Create: `views/plot.py`
- Create: `tests/test_views_plot.py`
- Modify: `atlasplot.py` (constants at lines 28-29 and the weights in `_draw_points`, `_draw_errors`)
- Modify: `expgui/refl.py:39`

**Interfaces:**
- Produces (exact names; later tasks use them):
  - constants `WEIGHT, MARKER_MS, MARKER_MEW, LINE_LW, ERROR_LW, ERROR_ALPHA, LOG_CLIP, FIT_LW, CURVE_LW, LEGEND_PT,
    SCAN_COLOURS, DATASET_COLOURS`;
  - `colour(k) -> str`;
  - `lower_error(y, s, log) -> ndarray`;
  - `points(ax, x, y, yerr=None, *, k=0, colour_=None, label=None, joined=False, log=False, **kw) -> ErrorbarContainer`;
  - `scans_of(q, per_scan, tol=None) -> list[tuple]`;
  - `by_scan(ax, x, y, yerr, scans, order, *, label=None, log=False) -> list[ErrorbarContainer]`;
  - `fit_line(ax, x, y, *, colour_='k', ls='--', label=None, **kw) -> Line2D`;
  - `legend(ax, loc=None)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_views_plot.py`:

```python
"""The data-plot toolkit (#465 plan 4): the atlas's look with lines 60 % heavier (owner, 2026-12-09), drawn as
ErrorbarContainers so that Plot options and the declutter passes read them as before. Headless figures."""
import numpy as np
import pytest
from matplotlib.colors import to_rgba
from matplotlib.container import ErrorbarContainer
from matplotlib.figure import Figure

from views import plot as V


def _ax():
    return Figure().add_subplot(111)


def test_the_weights_are_the_prototypes_times_1_6():
    assert V.WEIGHT == 1.6
    assert (V.LINE_LW, V.ERROR_LW, V.FIT_LW, V.MARKER_MEW, V.CURVE_LW) == pytest.approx((0.96, 1.28, 1.6, 0.64, 0.8))
    assert V.MARKER_MS == 3.4 and V.ERROR_ALPHA == 0.75 and V.LOG_CLIP == 1e-3


def test_points_draw_one_errorbar_container_in_the_scan_colour():
    ax = _ax()
    c = V.points(ax, [1, 2, 3], [1.0, 2.0, 3.0], [0.1, 0.2, 0.3], k=1, label='S 7', joined=True)
    assert isinstance(c, ErrorbarContainer) and ax.containers == [c] and c.get_label() == 'S 7'
    line = c.lines[0]
    assert line.get_color() == V.SCAN_COLOURS[1] and line.get_marker() == 'o'
    assert line.get_linewidth() == pytest.approx(V.LINE_LW) and line.get_markersize() == V.MARKER_MS
    bars = c.lines[2][0]
    assert bars.get_linewidth()[0] == pytest.approx(V.ERROR_LW)
    assert tuple(bars.get_colors()[0]) == pytest.approx(to_rgba(V.SCAN_COLOURS[1], V.ERROR_ALPHA))
    assert not c.lines[1]                                           # no caps
    assert V.points(ax, [1, 2], [1.0, 2.0], k=0).lines[0].get_linestyle() == 'None'   # points only by default


def test_a_bar_below_zero_on_a_log_axis_stops_at_a_thousandth_of_its_point():
    y, s = np.array([1.0, 1.0]), np.array([0.5, 2.0])
    assert V.lower_error(y, s, log=False) == pytest.approx([0.5, 2.0])
    assert V.lower_error(y, s, log=True) == pytest.approx([0.5, 1.0 - 1e-3])
    ax = _ax()
    c = V.points(ax, [1, 2], y, s, log=True)
    seg = c.lines[2][0].get_segments()
    assert [p[0][1] for p in seg] == pytest.approx([0.5, 1e-3])
    assert [p[1][1] for p in seg] == pytest.approx([1.5, 3.0])


def test_colours_cycle_through_the_eight_scan_colours():
    assert [V.colour(k) for k in (0, 7, 8)] == [V.SCAN_COLOURS[0], V.SCAN_COLOURS[7], V.SCAN_COLOURS[0]]


def test_each_point_is_given_the_scans_it_came_from():
    per_scan = {6: np.array([0.02, 0.03, 0.04]), 7: np.array([0.035, 0.04, 0.05])}
    assert V.scans_of(np.array([0.02, 0.04, 0.05, 0.9]), per_scan) == [(6,), (6, 7), (7,), ()]


def test_by_scan_draws_a_group_per_scan_and_shared_points_half_in_each():
    ax = _ax()
    q = np.array([0.02, 0.04, 0.05])
    got = V.by_scan(ax, q, [1.0, 0.5, 0.2], [0.1, 0.05, 0.02], [(6,), (6, 7), (7,)], order=[6, 7], label='#0')
    assert len(got) == 3 and len(ax.containers) == 3
    one, shared, two = (c.lines[0] for c in got)
    assert one.get_color() == V.SCAN_COLOURS[0] and two.get_color() == V.SCAN_COLOURS[1]
    assert shared.get_fillstyle() == 'left' and shared.get_markerfacecoloralt() == V.SCAN_COLOURS[1]
    assert [c.get_label() for c in got] == ['#0 S# 6', '_#0 S# 6, 7', '#0 S# 7']   # shared points: no legend entry
    unknown = V.by_scan(_ax(), q, [1.0, 0.5, 0.2], None, [(), (), ()], order=[6, 7], label='#0')
    assert len(unknown) == 1 and unknown[0].get_label() == '#0'                       # no scan known: one curve


def test_fit_lines_and_the_legend():
    ax = _ax()
    V.points(ax, [1, 2], [1.0, 2.0], label='S 1')
    f = V.fit_line(ax, [1, 2], [1.0, 2.0], label='Fit (peak)')
    assert f.get_linewidth() == pytest.approx(V.FIT_LW) and f.get_linestyle() == '--'
    lg = V.legend(ax, loc=2)
    assert lg.get_frame_on() is False and lg.get_texts()[0].get_fontsize() == V.LEGEND_PT
    assert [t.get_text() for t in lg.get_texts()] == ['S 1', 'Fit (peak)']
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_views_plot.py -q -n0`
Expected: errors, `cannot import name 'plot' from 'views'`.

- [ ] **Step 3: Write `views/plot.py`:**

```python
"""The shared look of the 1D data plots (#465 plan 4; spec Part B): the reflectivity atlas's style, lines 60 % heavier.

The owner, 2026-12-09, on prototypes of the Scans tab, Ref Patch and the Reflectivity tab redrawn in the atlas's
style: "I like your prototypes. Just increase the line weight 60%" (docs/notes/2026-12-09-data-plot-style.md). Every
plot that moves here draws its points, error bars, fits and legend through these functions, so that one change of
look is one change here. They draw with ``ax.errorbar``: the ErrorbarContainers are what Plot options' curve rules
(mplwidget.apply_plot_options), the declutter passes and the tests read, so those keep working unchanged.

- points: filled circles; within one scan a thin line of the same colour joins them where the plot joined them
  before ('o-');
- error bars: thin, without caps, a little transparent; on a log axis the lower end of a bar that would reach zero
  or below stops at a thousandth of its point (atlasplot's clip), instead of running off the axis;
- colours by scan (SCAN_COLOURS, the atlas's eight), in the order the plot gives; a point two scans share (an
  overlap averaged by the patch) is drawn half in each colour.
"""
import numpy as np
from matplotlib.colors import to_rgba

WEIGHT = 1.6              # the owner's "increase the line weight 60%" of the prototypes (2026-12-09)
MARKER_MS = 3.4           # points (atlasplot's)
MARKER_MEW = 0.4 * WEIGHT
LINE_LW = 0.6 * WEIGHT    # the line joining a scan's points
ERROR_LW = 0.8 * WEIGHT
ERROR_ALPHA = 0.75
LOG_CLIP = 1e-3           # on a log axis a bar's lower end stops at y * LOG_CLIP
FIT_LW = 1.0 * WEIGHT     # fit and model lines
CURVE_LW = 0.5 * WEIGHT   # the atlas's thin grey curve under its points
LEGEND_PT = 6.5
SCAN_COLOURS = ('#2f6fdf', '#d95f02', '#1b9e77', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d')
DATASET_COLOURS = ('#1f4e9c', '#c2410c', '#15803d', '#7e22ce', '#be185d', '#4d7c0f', '#a16207', '#0e7490')


def colour(k):
    """The k-th scan colour (0-based), cycling through the eight."""
    return SCAN_COLOURS[int(k) % len(SCAN_COLOURS)]


def lower_error(y, s, log):
    """The length of each bar below its point: ``s``, or on a log axis at most down to ``y * LOG_CLIP``."""
    y = np.asarray(y, float)
    s = np.where(np.isfinite(np.asarray(s, float)), np.asarray(s, float), 0.0)
    if not log:
        return s
    return np.where(y - s > 0, s, y * (1.0 - LOG_CLIP))


def points(ax, x, y, yerr=None, *, k=0, colour_=None, label=None, joined=False, log=False, **kw):
    """One curve: its points, its error bars (``yerr``, or none) and, if ``joined``, the line between them.
    ``k``: its scan colour; ``colour_``: a colour of its own. ``log``: the y axis will be logarithmic. ``kw`` goes to
    ``ax.errorbar`` (``gid``, ``zorder``, ``fillstyle``, ``markerfacecoloralt`` and the like). Returns the
    ErrorbarContainer."""
    c = colour_ if colour_ is not None else colour(k)
    y = np.asarray(y, float)
    err = None
    if yerr is not None:
        s = np.where(np.isfinite(np.asarray(yerr, float)), np.asarray(yerr, float), 0.0)
        err = np.vstack([lower_error(y, s, log), s])
    style = dict(fmt='o-' if joined else 'o', ms=MARKER_MS, mew=MARKER_MEW, mfc=c, mec=c, color=c, lw=LINE_LW,
                 elinewidth=ERROR_LW, ecolor=to_rgba(c, ERROR_ALPHA), capsize=0)
    style.update(kw)
    return ax.errorbar(x, y, err, label=label, **style)


def scans_of(q, per_scan, tol=None):
    """For each value of ``q``, the scans (keys of ``per_scan``, a dict scan -> its q values) that have a point
    there, in key order: () for none, (s,) for one, (s, t) where two scans overlap. ``tol``: how close counts as the
    same point, by default a thousandth of the smallest spacing of any scan (or 1e-9)."""
    q = np.asarray(q, float)
    if tol is None:
        steps = [np.min(np.diff(np.unique(v))) for v in per_scan.values() if len(np.unique(v)) > 1]
        tol = 1e-3 * min(steps) if steps else 1e-9
    out = []
    for v in q:
        out.append(tuple(s for s, qs in per_scan.items() if len(qs) and np.min(np.abs(np.asarray(qs, float) - v)) <= tol))
    return out


def by_scan(ax, x, y, yerr, scans, order, *, label=None, log=False, **kw):
    """One result drawn by the scan each point came from (the atlas's colours): ``scans`` gives each point's scans
    (``scans_of``), ``order`` the scans' order, whose k-th colour is ``colour(k)``. A point of two scans is drawn half
    in each colour and has no legend entry of its own. With no scan known for any point, one curve in colour 0,
    labelled ``label``. Returns the containers, in the order drawn."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    e = None if yerr is None else np.asarray(yerr, float)
    if not any(scans):
        return [points(ax, x, y, e, k=0, label=label, log=log, **kw)]
    groups = {}
    for i, s in enumerate(scans):
        groups.setdefault(tuple(s[:2]), []).append(i)
    out = []
    pos = {s: k for k, s in enumerate(order)}
    for key in sorted(groups, key=lambda t: ([pos.get(s, len(order)) for s in t], len(t))):
        idx = np.array(groups[key], int)
        name = 'S# ' + ', '.join(str(s) for s in key) if key else 'S# ?'
        lab = name if label is None else '%s %s' % (label, name)
        extra = dict(kw)
        k0 = pos.get(key[0], len(order)) if key else len(order)
        if len(key) > 1:
            extra.update(fillstyle='left', markerfacecoloralt=colour(pos.get(key[1], len(order))), mec='#333333')
            lab = '_' + lab
        out.append(points(ax, x[idx], y[idx], None if e is None else e[idx], k=k0, label=lab, log=log, **extra))
    return out


def fit_line(ax, x, y, *, colour_='k', ls='--', label=None, **kw):
    """A fit or model line, ``FIT_LW`` wide."""
    line, = ax.plot(x, y, ls=ls, color=colour_, lw=FIT_LW, label=label, **kw)
    return line


def legend(ax, loc=None):
    """The plots' legend: no frame, one marker per entry, LEGEND_PT points. ``loc`` as matplotlib's (None: best)."""
    return ax.legend(loc=loc if loc is not None else 'best', frameon=False, scatterpoints=1, numpoints=1,
                     fontsize=LEGEND_PT)
```

- [ ] **Step 4: Run the tests** (same command). Expected: 7 passed. Fix the toolkit (never the tests' numbers) until they
  pass; if a test is wrong about matplotlib's behaviour, say so in the report.

- [ ] **Step 5: atlasplot and expgui take their colours and weights from the toolkit.**
  - `atlasplot.py`: replace the `SCAN_COLOURS` and `DATASET_COLOURS` tuples (lines 28-29) with
    `from views.plot import SCAN_COLOURS, DATASET_COLOURS` plus `from views import plot as V`; in `_draw_points` the
    curve's `lw=0.5` becomes `lw=V.CURVE_LW`, the marker's `mew=0.4` becomes `mew=V.MARKER_MEW` (keep `mew=0.9` of
    the comparison's open markers times `V.WEIGHT`); in `_draw_errors`, `_violins` (if it has a line width) and the
    plain-bars branch, `lw=0.8` becomes `lw=V.ERROR_LW` and `alpha=0.75` becomes `alpha=V.ERROR_ALPHA`, and
    `_clip`'s `1e-3` becomes `V.LOG_CLIP`; the join fit lines, if drawn with `lw=1`-ish, take `V.FIT_LW`. Leave the
    stacked parts' widths (2.2, 0.9) times `V.WEIGHT`. Don't change what is drawn, only widths.
  - `expgui/refl.py:39`: `SCAN_COLOURS = (...)` becomes `from views.plot import SCAN_COLOURS`.
  - Run `tests/test_atlasplot.py tests/test_expgui_atlas.py tests/test_atlas.py tests/test_views_plot.py`. Expected: all
    pass (they check structure, not widths). If one asserts a width, update it to the toolkit constant and say so.

- [ ] **Step 6: Commit**

```bash
git add views/plot.py tests/test_views_plot.py atlasplot.py expgui/refl.py
git commit -m "Data-plot toolkit views/plot.py: the atlas's look, lines 60 % heavier (#465 plan 4)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: the Scans tab through the toolkit

**Files:**
- Modify: `mainwindow.py` `specPlot` (about 2001-2006), the fit line in `updateSpecPlotData` (about 1879,
  `ax.plot(xf,res.model(xf),'g--',label=lab)`), `drawHeightScanFit` (about 1909, the super-Gaussian line)
- Test: `tests/test_gui_spec_plot_style.py` (new)

**Interfaces:**
- Consumes: `views.plot.points`, `fit_line`, `colour`.

- [ ] **Step 1: Write the failing test** `tests/test_gui_spec_plot_style.py`, on `synth.make_dataset` (the `loaded`
  fixture; see `tests/test_gui_scan_shape_fit.py` and `tests/test_plot_customization.py` for how scans are
  selected and drawn). Assert, after selecting two scans: each scan's container is drawn in `V.colour(k)` for its
  draw order k, `lw == V.LINE_LW`, marker `'o'`, `ms == V.MARKER_MS`, bars `ERROR_LW`, labels still `'S <n>'`; the fit
  line, when a fit is drawn, has `lw == V.FIT_LW`, colour green, style `'--'`, its label unchanged (`Fit (...)`); with
  Log Y on and a scan with a zero, the lowest bar ends at `y * 1e-3`, not below. `assert recorder.exceptions == []`.
- [ ] **Step 2: Run it, see it fail** (`-q -n0`).
- [ ] **Step 3: Change the calls.**
  - `specPlot`: `self.ui.specPlotMplWidget.canvas.ax.errorbar(x,y,yerr,label=self.label,fmt='o-')` becomes
    `V.points(ax,x,y,yerr,k=len(ax.containers),label=self.label,joined=True,log=self.ui.spLogYCheckBox.isChecked())`,
    with `from views import plot as V` at the module's imports (next to the other `views` imports). Find the Log Y
    checkbox's real name in `specPlotSettings` (it applies `set_yscale`); use that.
  - The fit line: `V.fit_line(ax,xf,res.model(xf),colour_='g',label=lab)`. The super-Gaussian:
    `V.fit_line(ax,xf,sg.model(xf),colour_='tab:purple',ls='-.',label=...)`.
  - `index_labels` and the residual strip are unchanged.
- [ ] **Step 4: Run** the new test and the Scans tab's guards: `tests/test_gui_spec_plot_style.py tests/test_gui_per_second.py
  tests/test_plot_customization.py tests/test_plot_fonts.py tests/test_index_labels.py tests/test_residuals.py
  tests/test_gui_scan_shape_fit.py tests/test_gui_specplot_monc_detector.py tests/test_gui_specplot_no_column.py
  tests/test_guards_remaining.py tests/test_gui_plot_options.py`. `test_gui_per_second` reads the error bars'
  segments: on a linear axis they are unchanged (the lower length is `s`). If a test asserted the old default colour
  (C0, C1...) or line width, change it to the toolkit's and say so in the report.
- [ ] **Step 5: Commit** (`mainwindow.py`, the new test, any test changed): "Scans tab drawn through views.plot (#465 plan 4)".

---

### Task 3: the Ref Patch dialogs through the toolkit, the two copies made one

**Files:**
- Modify: `mainwindow.py` `pilRefPatchPlot` (about 10068-10153), `pilRefSameScanPlot` (about 9997-10020),
  `refDrawJoinFit` (about 10820-10842: the joint fit's line width only)
- Test: `tests/test_gui_ref_patch_style.py` (new)

**Interfaces:**
- Consumes: `views.plot.points`, `fit_line`, `legend`, `colour`.
- Produces: `MainWindow.refPatchDrawJoin(self, old, old_label, fac, xmin, xmax, ymin, ymax)`.

- [ ] **Step 1: Write the failing test** `tests/test_gui_ref_patch_style.py` on `synth.make_dataset` with two scans
  selected and Ref Patch clicked (as `tests/test_dialog_workflows.py`'s `patch` fixture; three scans for a second
  join). Assert for the first and for a later join: two containers labelled `'#<scan>'`; the old curve in
  `V.colour(p)` and the new in `V.colour(p+1)`, where p is the old scan's position in `w.pilrefsort` (so the dialog's
  colours are the scans' colours in the Reflectivity tab); `lw == V.LINE_LW`, joined (`'-'`); index labels present as
  before (`_lss_index` texts: see `tests/test_index_labels.py`); the axes limits as `oneDjoin` gave; the legend has
  no frame. For the same-scan dialog (`synth.make_identical_scans_dataset`, as the `same` fixture): one container per
  repeat, `V.colour(k)`. `recorder.exceptions == []`.
- [ ] **Step 2: Run it, see it fail.**
- [ ] **Step 3: One drawing for both branches.** Move the drawing part shared by `pilRefPatchPlot`'s `pilreforder==0`
  branch and its later-joins branch (from `ax.clear()` to `canvas.draw()`, including the two `index_labels`, the
  masked points, the joint fit, legend and limits) into `refPatchDrawJoin(old, old_label, fac, xmin, xmax, ymin,
  ymax)`, where `old` is `self.scanqzframe[self.pilrefsort[self.pilreforder]]` in the first branch and
  `self.pilrefdata` in the other, and the new scan is always `self.scanqzframe[self.pilrefsort[self.pilreforder+1]]`.
  The two branches keep everything else (labels, overlap warning, `oneDjoin` call, known ratio, `updateRefJoinTable`)
  exactly as now. The curves: `V.points(ax,old[:,0],old[:,1],old[:,2],k=p,label=old_label,joined=True)` and
  `V.points(ax,new[:,0],new[:,1]*fac,new[:,2]*fac,k=p+1,label=...,joined=True)` with `p=self.pilreforder`; the
  legend `V.legend(ax)`. `refDrawMasked` (grey `x`, `gid='masked'`) and `refDrawJoinFit`'s artists keep their gids;
  the joint fit's line takes `lw=V.FIT_LW`.
- [ ] **Step 4: `pilRefSameScanPlot`:** each repeat `V.points(ax,f[:,0],f[:,1],f[:,2],k=i,label='#'+str(n),joined=True)`,
  legend `V.legend(ax)`.
- [ ] **Step 5: Run** the new test and `tests/test_gui_ref_patch_steps.py tests/test_ref_join_residuals.py
  tests/test_index_labels.py tests/test_gui_ref_mask.py tests/test_gui_ref_patch_place.py tests/test_known_ratio_patch.py
  tests/test_dialog_workflows.py tests/test_repeats_merge.py`, plus a check that the stitched numbers are unchanged:
  `tests/test_legacy_export*.py` (rule 3).
- [ ] **Step 6: Commit**: "Ref Patch dialogs drawn through views.plot; the two copies of a join's drawing made one (#465 plan 4)".

---

### Task 4: the Reflectivity tab, its points coloured by scan

**Files:**
- Modify: `mainwindow.py` `updateRefPlotData` (the curve calls, about 10378-10413)
- Test: `tests/test_gui_ref_plot_style.py` (new)

**Interfaces:**
- Consumes: `views.plot.by_scan`, `scans_of`, `points`, `legend`.
- Produces: `MainWindow.refPointScans(self, qz0) -> list[tuple]`.

- [ ] **Step 1: Write the failing test** `tests/test_gui_ref_plot_style.py`: patch three synthetic scans (as Task 3's
  test) to the end, then on the Reflectivity tab: the result is drawn as one container per scan group, coloured
  `V.colour(k)` by the scan's position in the patch's order; points in two scans' overlap drawn half and half
  (`fillstyle == 'left'`); `normRefData`, `RrfData` and `refData` equal to what they were before the change (compute
  them with the drawing patched out, or compare against a copy taken before `updateRefPlotData` is called again: the
  numbers must not depend on the drawing); with R/RF and Qz² ticked the colouring still holds (the match is on Qz
  before Qoff and Qz²); a loaded `_ref.txt` file (as `tests/test_gui_ref_checks.py` loads one) drawn with
  `V.points` in `V.colour(n)` after the result's scans; the flags (`refFlagMarks`) and masked points unchanged. With
  the old single-detector path (no `scanqzframe`), one curve labelled `'#0'`.
- [ ] **Step 2: Run it, see it fail.**
- [ ] **Step 3: `refPointScans(qz0)`:** `V.scans_of(qz0, {s: self.scanqzframe[s][:,0] for s in order})` where `order`
  is the result's scans in the patch's order (`self.refResultScans()` if it gives them in that order, else
  `self.pilrefsort`); `[()]*len(qz0)` when `scanqzframe` is empty or the result is not a Pilatus patch. Read how
  `drawRefFlags` matches marks on `qz0` (about 9315) and do the same.
- [ ] **Step 4: The curves.** The result: `V.by_scan(ax,data[:,0],data[:,1],data[:,2],self.refPointScans(qz0),order,
  label='#0',log=<Log Y ticked>)` in place of `errorbar(...,fmt='o',label='#0')`; the single-scan Pilatus case (s, lb,
  rb) keeps three curves through `V.points` (s with its error bars, lb and rb as lines `joined=True` with
  `marker=''`), colours `V.colour(0..2)`; each loaded file `V.points(ax,...,k=len(order)+i,label='#'+...)`. Legend
  `V.legend(ax,loc=self.ui.refLegendLocComboBox.currentIndex()+1)` when ticked. Nothing above the drawing (the
  arithmetic from 10303 to 10376) changes.
- [ ] **Step 5: Run** the new test and `tests/test_gui_ref_checks.py tests/test_gui_ref_mask.py tests/test_gui_plot_options.py
  tests/test_gui_pilatus_1m.py tests/test_gui_workbook.py tests/test_gui_ref_typed_redraw.py tests/test_gui_rrf_stale.py
  tests/test_legacy_export*.py`. Tests that look for the label `'#0'` find it on the first group (`'#0 S# 6'`) or on
  the one curve: change an exact-label assertion to the new label only where the look changed, and say so.
- [ ] **Step 6: Docs.** `docs/notes/2026-12-09-data-plot-style.md` (template in `docs/notes/README.md`): the owner's
  words (Spec above), the style numbers, what moved, how known (tests; the prototypes were figures only). A
  `docs/MANUAL_NOTES.md` entry "## The Scans, Ref Patch and Reflectivity plots in the atlas's style (2026-12-09)" with
  What / When / Caveats (colours by scan; a shared overlap point half in each colour; bars on a log axis stop at a
  thousandth of their point; Plot options still override colours, lines and markers per curve).
- [ ] **Step 7: Commit**: "Reflectivity tab coloured by scan through views.plot; the plot-style note (#465 plan 4)".
