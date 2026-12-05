# Image panel (pyqtgraph) and dead code: implementation plan 1 of 4 (#465)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Pilatus frames (movie, tiles, sum) are drawn by one shared pyqtgraph widget, `views.image.ImagePanel`,
by default; its numbers live GUI-free in `lss_core/display.py`; about 300 lines of dead window code are gone first.

**Architecture:** The window keeps the controllers: what to show, the scale, the zoom memory, the ROI boxes and the
preferences. The panel only draws and reports the cursor and the user's zoom. The Pilatus tab's view becomes a
host widget: the movie bar, then a `QStackedWidget` with the frames' panel (page 0) and the old matplotlib canvas,
which still draws the GID map and GISAXS (page 1) until plan 2. Below them are Home, Fit all, Save image… and the
cursor readout. The ROI close-up stays matplotlib until plan 2.

**Tech Stack:** Python 3, PyQt5 5.15, pyqtgraph 0.14 (`>=0.14,<0.15`), numpy, matplotlib (files and the views that
stay), pytest offscreen (`QT_QPA_PLATFORM=offscreen`).

**Spec:** `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md` (Part A steps 1–2, Part C1).
The project skill `.claude/skills/pyqtgraph/SKILL.md` holds every pyqtgraph fact used here, each tagged MEASURED or
READ. Read both before starting.

## Global Constraints

- **Release freeze (main man, 2026-12-05):** no push to `main` until main man sends "v2.1.0 tagged". Until then,
  commit locally on `gui-local` and stop before every push step.
- **Push protocol (owner, 2026-12-03):**
  - run `gh run list --repo Dave-J-W/LSS_Reader2 --branch main` first, and never push over a running run;
  - `git pull --rebase origin main`, then `git push origin HEAD:main`;
  - DM the SHA to main man (`uds:\\.\pipe\LOCAL\cc-msg-81c263b3548dd1cd0124bb99340b66c4`) and gidder
    (`uds:\\.\pipe\LOCAL\cc-msg-d7d4110fdfcbf11475d5fd952c3f10a6`);
  - one push per finished task or pair of tasks; take turns with them.
- **Announce before each task that edits `mainwindow.py`:** a comment on #55 naming the method and line ranges it
  moves (AGENTS.md: large `mainwindow.py` changes are announced).
- **Rule 1:** never weaken a test. Every rewritten assertion keeps its meaning, and Appendix A is the record.
- **Display only:**
  - the legacy export fixtures, the reduction and every saved number stay unchanged;
  - `lss_core/` imports no Qt;
  - `lss_core/fitcore/` is vendored and not edited.
- **Not touched (main man, 2026-12-05):**
  - `TwoDDetector.py`, `lss_core/reflectivity.py` and `lss_core/burn.py`;
  - the `_ref`/`_rrf` writers, `Experiment.reflectivity` and `lss_core/export.py`;
  - the CI workflows.

  `tests/conftest.py` and `tests/sweep.py` take small additions only.
- **gidder's code (ask gidder first):**
  - `mainwindow.py` ~4920–4960 (`pilBgScale`, the #466 background branch) and `gidFrames` are not moved by this
    plan;
  - gidder is editing `gidScript` (~9169) for #469, and Task 1 removes methods just below it (9198–9341). Tell
    gidder before pushing Task 1.
- **pyqtgraph rules (skill):**
  - import PyQt5 before pyqtgraph;
  - `ImageItem(axisOrder='row-major')`;
  - `setRect` after every `setImage`;
  - levels given at every `setImage` (`autoLevels=False`);
  - no `setLimits` with `setAspectLocked`;
  - no `pg.mkQApp()`;
  - `useOpenGL` stays False;
  - `autoDownsample=False`.
- **The pin:** `pyqtgraph>=0.14,<0.15` moves into `requirements.txt` in Task 6. Packaging (#468) is main man's:
  comment on #468 when it lands.
- **Interpreter:** `git config lss.python` (`C:/Users/walwark/.venvs/lssreader/Scripts/python.exe`). Run only the
  tests a task changes (rule 14); CI is the check of record. Offscreen: `QT_QPA_PLATFORM=offscreen`.
- **Privacy:**
  - never open `sample_data/`, `Y:\`, network drives or folders named `private`;
  - stage files by name, never `git add -A`;
  - the privacy guard runs on commit; never use `--no-verify`.
- **Trail (rule 11):**
  - MANUAL_NOTES gets an entry and the new controls get tooltips;
  - no derived files are regenerated (`controls.md`, the GUI map: main man does those at a release);
  - rule 5: one note per file.
- **Commits** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Measured for this plan** (prototype, 2026-12-05, offscreen, the synthetic arrays of Tasks 2–4):
  - the panel's colours equal matplotlib's (`cm(norm(x), bytes=True)`, bad = the lowest colour) for every pixel:
    0 of 95,000 pixels apart, in log and linear, for viridis, jet, gray and magma;
  - a movie step (`set_frame` + paint, 195 × 487 frame, 3015 × 688 widget) takes a median of 6.7 ms (max 10.6),
    against 97 ms for the reader's blitted matplotlib step (#415).

## Intended visible changes (everything else stays as it is)

These come from the spec's A5 and from the old-against-new test table (Appendix A). Each goes into MANUAL_NOTES in
Task 9 and into the report to the owner.

1. The frames look and move as pyqtgraph does:
   - wheel zoom, left-drag pan, right-drag box zoom;
   - a box zoom is the Home view, as a zoom-tool box was;
   - no Zoom/Pan toolbar modes on the frames; the matplotlib toolbar stays on the GID map and GISAXS page;
   - pyqtgraph's own menu and auto-range button are off.
2. The cursor readout moves from the toolbar to a label below the view, and the view's buttons are Home, Fit all
   and Save image…. A point off the frame reads no value (before, a point left of or below the frame read the
   pixel mirrored into it).
3. Axis labels are HTML ("2θ [°]", "Q<sub>z</sub>") instead of matplotlib mathtext. Saved files keep the
   mathtext.
4. With Aspect "equal", pyqtgraph widens one axis to keep the aspect, where matplotlib shrank the box. The
   remembered zoom is the range shown.
5. The Pilatus tab's Plot options (F112: fonts, tick direction, grid) no longer reach the frames; they still apply
   to the GID map and GISAXS page. One old test half (ticks pointing in, a blitting rule) is deleted for this
   reason (Appendix A). Whether the panel should take them is a question for the owner (Task 9).

## The tranche (for context)

1. **This plan:** C1, the dead code; A steps 1–2: the panel, the `lss_core.display` additions, `save_image`, and
   the frames, the movie and the tiles on the panel.
2. **Plan 2:** A steps 3–4:
   - the other views: the GID patched result, **rebuilt, not copied**, with its layout shown to the owner before it
     is built; GISAXS; the 2D tab; the ROI close-ups; the GID burn frames; the error window's frame; the expgui
     movie; the patch-progress label;
   - then the removal: `mark_map`, `mpl2dwidget.py`, the shared `Zdata` / `extent` / `xyzformat` /
     `imageMin` / `imageMax` / `pilCmap`, and the geometry record used by cuts, GIOXS and the GID patch.
3. **Plan 3:** C2, preferences as a table.
4. **Plan 4:** B, the data plots, then C3 and C4 as the tabs move.

Two calls of the spec's A2 table are not in this plan's panel:
- `home()`: the Home view is the window's remembered box zoom (`pilDisplay['zoom']`), which the panel does not
  know, so Home stays the window's (`pilApplyZoom`, Task 6);
- `region_changed(lo, hi)`: the GID burn frames' drag band. It is added in plan 2, with that view.

## File structure

| File | Responsibility | Task |
|---|---|---|
| `mainwindow.py` | C1 removals; the Pilatus view host; frames drawn on the panel | 1, 5, 6, 7, 8 |
| `lss_core/display.py` (append) | `FrameGeometry`, `FrameExtent`, `extent_for`, `screen_label`, `colour_frame`, `pixel_at`, `box_rect` | 2 |
| `views/__init__.py`, `views/image.py` (new) | `ImagePanel`: tiles, scale, frames, overlays, view, cursor, `state()` | 3 |
| `views/image_save.py` (new) | `figure_for(state)`, `save_image(state, path, dpi)`: matplotlib, offscreen | 4 |
| `mplwidget.py` | removes `FrameImage`, `frame_image`, `frame_colours` and the blit machinery of `MplCanvas` | 7 |
| `requirements.txt`, `requirements-dev.txt` | pyqtgraph moves to the program's requirements | 6 |
| `lss_core/gid.py` | two docstrings that name the removed window methods | 1 |
| `tests/test_gui_gid_map_checks.py` (new) | the `pilGIDData` checks (C1) | 1 |
| `tests/test_display_panel.py` (new) | the display additions, against the old window arithmetic | 2 |
| `tests/panelpix.py` (new), `tests/test_views_image.py` (new) | grab helper; the panel and the saved figure | 3, 4 |
| `tests/test_gui_pilatus_view.py` (new) | the host, the stack and the frames on the panel, in the window | 5, 6, 8 |
| the tests of Appendix A | rewritten against the panel | 6 |
| `docs/MANUAL_NOTES.md`, `docs/gui/image_display.md`, `docs/manual/01_window.md`, `docs/manual/14_troubleshooting.md`, `docs/notes/2026-12-06-image-panel.md` (new), `docs/OUTPUT_DECISIONS.md` | the trail | 7, 8, 9 |

---

### Task 1: Dead code out of the window (C1), with the `pilGIDData` checks fixed

**Files:**
- Test: `tests/test_gui_gid_map_checks.py` (new)
- Modify: `mainwindow.py`:
  - `specPeakFit`, `specPeakRes1`, `specPeakRes2`, `specPeakFun1`, `specPeakFun2` (2022–2056);
  - `imagehjoin`, `imagevjoin` (9198–9203);
  - `polynomial` (9228–9230);
  - the method `pilGIDData` (9231–9341);
  - `questionDialog` (16239–16242);
  - the 194 comment lines holding `self.connect(` … `SIGNAL` (the spec says about 227; 194 is the count on
    2026-12-05 of comment lines with both, and the number to expect).
- Modify: `lss_core/gid.py:322` and `:388` (docstrings only)

**Interfaces:** Consumes nothing. Produces nothing new. Afterwards `MainWindow` has no attribute `pilGIDData` until
a GID map is made, so the five `getattr(self, 'pilGIDData', None) is None` checks work:
- 1413 (the live update);
- 8679 (`updateFormFactor`);
- 9141 (`saveGIDData`);
- 12295 (`loadedGidForErrors`);
- 14392 (`saveGIDToWorkbook`).

Today each check finds the bound method, which is never None.

- [ ] **Step 1: Announce.** Comment on #55:

  > GUI manager: #465 step C1 starts. `mainwindow.py` loses dead code:
  > - 2022–2056 (specPeakFit family);
  > - 9198–9203 (imagehjoin/imagevjoin);
  > - 9228–9341 (polynomial and the dead pilGIDData method);
  > - 16239–16242 (questionDialog);
  > - the 194 commented `self.connect(...SIGNAL` lines.
  >
  > Nothing live moves. gidder: this sits just below `gidScript`. Your #469 edits there are not touched, and I'll
  > tell you before I push.

  Also open three issues (labels `defect`, `lane:gui`; body: "Found by the #465 survey, not run"):
  1. "Calibration printouts' scan numbers look off by one (`str(i+1)`, `scannum+1`)". Add: "The owner
     (2026-12-05): leave them as is. Recorded only."
  2. "Defect 13 (PHYSICS_ISSUES P17): the absorber-ratio fit curve is drawn with the initial guess `par[0]` in
     its dead-time term, not the fitted `fp[0]`". The line is `mainwindow.py` ~15510:
     `…plot(x,fp[0]/fp[1]**x*np.exp(-fp[2]*par[0]/fp[1]**x),'-b')`. The issue body says: display only, the
     fitted numbers are not affected.
  3. "Two stray print() calls in the legacy burn". Find them with
     `grep -n "^\s*print(" mainwindow.py` within the ranges of `grep -n "def .*[Bb]urn" mainwindow.py`, and quote
     their lines. If there are none, say so on the issue and close it.

- [ ] **Step 2: Write the failing test** `tests/test_gui_gid_map_checks.py`:

```python
"""C1 (#465): the window's checks for "is there a GID map?" (getattr(self, 'pilGIDData', None) is None) found the
dead method pilGIDData, never None, so Save GID Data went on to its file dialog with no map."""
import pytest

pytestmark = pytest.mark.gui


def test_no_gid_map_before_one_is_made(window):
    import mainwindow
    assert not hasattr(mainwindow.MainWindow, 'pilGIDData')
    assert getattr(window, 'pilGIDData', None) is None


def test_save_gid_data_without_a_map_says_so(window, recorder):
    window.ui.pilAxesComboBox.setCurrentIndex(window.ui.pilAxesComboBox.findText('Q'))
    recorder.save_name = ''
    window.saveGIDData()
    assert any('Make a GID map first' in m for m in recorder.messages)
```

- [ ] **Step 3: Run it to verify it fails**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_gid_map_checks.py -q`
  Expected: 2 failed. The first fails with `assert not True` (the class has the method); the second finds no
  "Make a GID map first" message.

- [ ] **Step 4: Remove the dead code.**
  - Delete the method ranges listed under **Files**. Re-find each by its `def` line first: other lanes may have
    shifted the numbers.
  - Then delete the commented signal lines, and check the count:

```bash
"$(git config lss.python)" - <<'EOF'
import re
p = 'mainwindow.py'
src = open(p, encoding='utf-8').read().split('\n')
pat = re.compile(r'^\s*#\s*(#\s*)*self\.connect\(.*SIGNAL')
kept = [l for l in src if not pat.match(l)]
print(len(src) - len(kept), 'lines removed')
open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(kept))
EOF
```

  Expected: `194 lines removed`. If the number differs, stop and look: a line may have moved or been added. Check
  with `git diff --stat` that only `mainwindow.py` changed, and that `git diff mainwindow.py | grep '^-' | grep -v
  'self.connect\|^---'` lists only the removed methods.

- [ ] **Step 5: Docstrings in `lss_core/gid.py`.**
  - Line 322: `(the window's ``imagehjoin``)` becomes `(the legacy window's ``imagehjoin``, removed in #465)`.
  - Line 388: the same for `imagevjoin`.

- [ ] **Step 6: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_gid_map_checks.py tests/test_gid_window.py tests/test_gui_workflows.py -q -n 4`
  Expected: all pass. (`test_gid_window.py` and `test_gui_workflows.py` cover the GID map and the Save paths. If
  either name does not exist, run `ls tests | grep -i gid` and pick the window-level GID tests.)
  Then run `"$(git config lss.python)" -m pyflakes mainwindow.py | grep -i "undefined name"`: nothing new is
  expected. (If pyflakes is missing, skip it: CI runs the suite.)

- [ ] **Step 7: Commit.**

```bash
git add tests/test_gui_gid_map_checks.py mainwindow.py lss_core/gid.py
git commit -m "Dead window code out (#465 C1): the pilGIDData method, the specPeakFit family, polynomial, imagehjoin/vjoin, questionDialog, 194 commented signal lines

The method pilGIDData was dead and shadowed by the map attribute of the same name; while it existed, the five
'is there a GID map?' checks (getattr(self, 'pilGIDData', None) is None) found it and never fired: Save GID Data
opened its file dialog with no map. Test first (tests/test_gui_gid_map_checks.py).

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 8: Push.** Wait for main man's "v2.1.0 tagged", then follow the protocol. DM gidder before the push
  (it sits below `gidScript`).

---

### Task 2: The panel's numbers in `lss_core/display.py`

**Files:**
- Modify: `lss_core/display.py` (append at the end)
- Test: `tests/test_display_panel.py` (new)

**Interfaces:** Produces, in `lss_core.display`:
- `REAL_AXES = 'Real space (mm)'`;
- `FrameGeometry(n, ncols, nrows, pixel_mm, wavelength, alpha, truealpha, dth, distance, pinhole_distance, xcenter,
  ycenter, pinhole=False)`, a frozen dataclass;
- `FrameExtent(x0, x1, y0, y1, arm, xlabel, ylabel, distance)`, a NamedTuple. `ext[0..6]` are what `pilExtents`
  returned before;
- `extent_for(geo, axes) -> FrameExtent`;
- `screen_label(text) -> str`;
- `colour_frame(data, log, vmin, vmax) -> (ndarray float64, (lo, hi))`;
- `pixel_at(extent, shape, x, y) -> (row, col) | None`;
- `box_rect(box, extent, shape) -> (x, y, w, h)`, where `box` is `(r0, r1, c0, c1)` as `box_on_frame` returns it.

- [ ] **Step 1: Write the failing test** `tests/test_display_panel.py`:

```python
"""lss_core.display's numbers for the image panel (#465): GUI-free."""
import numpy as np
import pytest

from lss_core import display


def old_pil_extents(axes, n, ncols, nrows, pix, xcenter, ycenter, alpha, truealpha, dth, wavelength, dist0,
                    pinhole, pdist):
    """MainWindow.pilExtents before #465, verbatim but for self.* passed in: the reference."""
    pilXMin = np.zeros(n)
    pilYMin = np.zeros(n)
    pilXMax = float(ncols) * np.ones(n) - 1
    pilYMax = float(nrows) * np.ones(n) - 1
    pilXCen = np.asarray(xcenter, dtype=float) * np.ones(n)
    xlabel = 'Pixel X'
    ylabel = 'Pixel Y'
    distance = np.array(dist0)
    if axes == 'Real space (mm)':
        p = float(pix)
        xlabel = 'X from the direct beam [mm]'
        ylabel = 'Y from the direct beam [mm]'
        pilXMin, pilXMax = (pilXMin - pilXCen) * p, (pilXMax - pilXCen) * p
        pilYMin, pilYMax = (pilYMin - ycenter) * p, (pilYMax - ycenter) * p
        pilXCen = 0.0 * pilXCen
    elif axes == 'Angles':
        xlabel = r'$2\theta$' + ' ' + r'$[\deg]$'
        ylabel = r'$\beta$' + ' ' + r'$[\deg]$'
        pilYMin = ((pilYMin - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) * 180 / np.pi
        pilYMax = ((pilYMax - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) * 180 / np.pi
        if pinhole:
            distance = np.where(np.degrees(dth) > 1.0, np.array(pdist, dtype=float), distance)
        pilXMin = (dth + (pilXMin - xcenter) * pix / distance) * 180.0 / np.pi
        pilXMax = (dth + (pilXMax - xcenter) * pix / distance) * 180.0 / np.pi
        pilXCen = dth * 180.0 / np.pi
    elif axes == 'Q':
        xlabel = r'$Q_{xy}$' + ' ' + r'$[\AA^{-1}]$'
        ylabel = r'$Q_z$' + ' ' + r'$[\AA^{-1}]$'
        pilYMin = 2.0 * np.pi * (np.sin((pilYMin - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) / wavelength
        pilYMax = 2.0 * np.pi * (np.sin((pilYMax - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) / wavelength
        if pinhole:
            distance = np.where(np.degrees(dth) > 1.0, np.array(pdist, dtype=float), distance)
        pilXMin = 4.0 * np.pi * np.sin((dth + (pilXMin - xcenter) * pix / distance) / 2.0) / wavelength
        pilXMax = 4.0 * np.pi * np.sin((dth + (pilXMax - xcenter) * pix / distance) / 2.0) / wavelength
        pilXCen = 4.0 * np.pi * np.sin(dth / 2.0) / wavelength
    one = np.ones(n)
    return (pilXMin * one, pilXMax * one, pilYMin * one, pilYMax * one, pilXCen * one, xlabel, ylabel, distance)


@pytest.mark.parametrize('axes', ['Pixels', display.REAL_AXES, 'Angles', 'Q'])
@pytest.mark.parametrize('pinhole', [False, True])
def test_extent_for_is_the_old_pil_extents_to_the_last_bit(axes, pinhole):
    rng = np.random.default_rng(7)
    n = 5
    g = dict(n=n, ncols=487, nrows=195, pixel_mm=0.172, xcenter=rng.uniform(100, 300, n),
             ycenter=rng.uniform(20, 60, n), alpha=rng.uniform(0.001, 0.05, n), truealpha=rng.uniform(0.001, 0.05, n),
             dth=np.array([0.0, 0.01, 0.02, 0.03, 0.2]), wavelength=np.full(n, 0.41328),
             distance=rng.uniform(600, 700, n), pinhole_distance=rng.uniform(300, 400, n), pinhole=pinhole)
    got = display.extent_for(display.FrameGeometry(**g), axes)
    want = old_pil_extents(axes, n, g['ncols'], g['nrows'], g['pixel_mm'], g['xcenter'], g['ycenter'], g['alpha'],
                           g['truealpha'], g['dth'], g['wavelength'], g['distance'], pinhole, g['pinhole_distance'])
    for a, b in zip((got.x0, got.x1, got.y0, got.y1, got.arm), want[:5]):
        assert np.array_equal(a, b)
    assert (got.xlabel, got.ylabel) == want[5:7]
    assert np.array_equal(got.distance, want[7])


def test_colour_frame_marks_the_pixels_matplotlib_calls_bad():
    a = np.array([[0.0, -1.0, np.nan], [np.inf, -np.inf, 10.0]])
    drawn, levels = display.colour_frame(a, True, 1.0, 100.0)
    assert levels == (0.0, 2.0)
    assert np.isneginf(drawn[[0, 0, 0, 1, 1], [0, 1, 2, 0, 1]]).all()
    assert drawn[1, 2] == 1.0
    drawn, levels = display.colour_frame(a, False, -5.0, 5.0)
    assert levels == (-5.0, 5.0)
    assert drawn[0, 0] == 0.0 and drawn[0, 1] == -1.0
    assert np.isneginf(drawn[[0, 1, 1], [2, 0, 1]]).all()


def test_pixel_at_is_the_old_readout_inside_and_none_outside():
    extent, shape = (0.0, 486.0, 0.0, 194.0), (195, 487)
    for x, y in ((0.0, 0.0), (10.3, 5.7), (485.99, 193.99), (243.0, 97.0)):
        old_col = int(np.abs(x - extent[0]) * shape[1] / np.abs(extent[1] - extent[0]))
        old_row = int(np.abs(y - extent[2]) * shape[0] / np.abs(extent[3] - extent[2]))
        assert display.pixel_at(extent, shape, x, y) == (old_row, old_col)
    assert display.pixel_at(extent, shape, -0.5, 10.0) is None     # the old readout mirrored it to column 0
    assert display.pixel_at(extent, shape, 10.0, 194.0) is None
    assert display.pixel_at((0, 0, 0, 1), shape, 0, 0) is None


def test_box_rect_is_the_old_outline_arithmetic():
    extent, shape, on = (-1.5, 2.5, 0.1, 0.9), (195, 487), (40, 60, 100, 130)
    x0, x1, y0, y1 = extent
    dx, dy = (x1 - x0) / shape[1], (y1 - y0) / shape[0]
    want = (x0 + on[2] * dx, y0 + on[0] * dy, (on[3] - on[2]) * dx, (on[1] - on[0]) * dy)
    assert display.box_rect(on, extent, shape) == want


def test_screen_labels_are_html_and_others_lose_their_dollars():
    assert display.screen_label(r'$2\theta$ $[\deg]$') == '2θ [°]'
    assert display.screen_label(r'$Q_z$ $[\AA^{-1}]$') == 'Q<sub>z</sub> [Å<sup>−1</sup>]'
    assert display.screen_label('Pixel X') == 'Pixel X'
    assert display.screen_label('$x$ [mm]') == 'x [mm]'
```

- [ ] **Step 2: Run it to verify it fails**

  Run: `"$(git config lss.python)" -m pytest tests/test_display_panel.py -q`
  Expected: errors with `AttributeError: module 'lss_core.display' has no attribute 'REAL_AXES'`, or
  'FrameGeometry'.

- [ ] **Step 3: Implement.** Append this to the end of `lss_core/display.py`, unchanged. (The module already
  imports numpy as `np` and defines `MAX_TILES`, `DEFAULT_CMAP`, `INTERPOLATION`, `box_on_frame`.)

```python
# ---------------------------------------------------------------- the image panel's numbers (#465)
# Pure numpy, used by views.image (the pyqtgraph panel), views.image_save and the window. Display only.

from dataclasses import dataclass             # noqa: E402
from typing import NamedTuple                 # noqa: E402

REAL_AXES = 'Real space (mm)'                # the Axes box's fourth choice (#300)


@dataclass(frozen=True)
class FrameGeometry:
    """What the Axes choices of the selected Pilatus frames are made from (the window's pilGeometry): per frame,
    the wavelength (Å), the angles alpha, truealpha and dth (rad), the SPEC or typed sample-detector distance
    (mm), the pinhole distance (mm, SPEC's PDist, read only with ``pinhole``) and the direct-beam pixel
    (xcenter, ycenter); the detector's size and pixel (mm); ``n`` frames."""
    n: int
    ncols: int
    nrows: int
    pixel_mm: float
    wavelength: object
    alpha: object
    truealpha: object
    dth: object
    distance: object
    pinhole_distance: object
    xcenter: object
    ycenter: object
    pinhole: bool = False


class FrameExtent(NamedTuple):
    """The extent of every selected frame in one Axes choice: arrays x0, x1, y0, y1 (the image's extent, as
    matplotlib's imshow takes it), the detector-arm column ``arm`` in the same units, the axis labels
    (matplotlib mathtext; ``screen_label`` for the panel), and the distance they were made with (the pinhole
    distance above Det_Th 1 deg in Angles and Q when the Pinhole box is ticked). A tuple: ``ext[0]`` ...
    ``ext[6]`` are what the window's pilExtents returned before #465."""
    x0: object
    x1: object
    y0: object
    y1: object
    arm: object
    xlabel: str
    ylabel: str
    distance: object = None


def extent_for(geo, axes):
    """``FrameExtent`` of the frames of ``geo`` in the Axes choice ``axes`` ('Pixels', REAL_AXES, 'Angles' or
    'Q'): the arithmetic of the window's pilExtents, unchanged (#465 moved it here; its values are the same to
    the last bit, tests/test_display_panel.py)."""
    n = int(geo.n)
    xmin = np.zeros(n)
    ymin = np.zeros(n)
    xmax = float(geo.ncols) * np.ones(n) - 1
    ymax = float(geo.nrows) * np.ones(n) - 1
    arm = np.asarray(geo.xcenter, dtype=float) * np.ones(n)
    xlabel, ylabel = 'Pixel X', 'Pixel Y'
    distance = np.array(geo.distance, dtype=float)
    p = geo.pixel_mm
    if axes == REAL_AXES:
        p = float(p)
        xlabel, ylabel = 'X from the direct beam [mm]', 'Y from the direct beam [mm]'
        xmin, xmax = (xmin - arm) * p, (xmax - arm) * p
        ymin, ymax = (ymin - geo.ycenter) * p, (ymax - geo.ycenter) * p
        arm = 0.0 * arm
    elif axes == 'Angles':
        xlabel = r'$2\theta$' + ' ' + r'$[\deg]$'
        ylabel = r'$\beta$' + ' ' + r'$[\deg]$'
        tilt = np.arcsin(2 * np.sin(geo.alpha) - np.sin(geo.truealpha))
        ymin = ((ymin - geo.ycenter) * p / distance + tilt) * 180 / np.pi
        ymax = ((ymax - geo.ycenter) * p / distance + tilt) * 180 / np.pi
        if geo.pinhole:
            distance = np.where(np.degrees(geo.dth) > 1.0, np.array(geo.pinhole_distance, dtype=float), distance)
        xmin = (geo.dth + (xmin - geo.xcenter) * p / distance) * 180.0 / np.pi
        xmax = (geo.dth + (xmax - geo.xcenter) * p / distance) * 180.0 / np.pi
        arm = geo.dth * 180.0 / np.pi
    elif axes == 'Q':
        xlabel = r'$Q_{xy}$' + ' ' + r'$[\AA^{-1}]$'
        ylabel = r'$Q_z$' + ' ' + r'$[\AA^{-1}]$'
        tilt = np.arcsin(2 * np.sin(geo.alpha) - np.sin(geo.truealpha))
        ymin = 2.0 * np.pi * (np.sin((ymin - geo.ycenter) * p / distance + tilt) + np.sin(geo.truealpha)) / geo.wavelength
        ymax = 2.0 * np.pi * (np.sin((ymax - geo.ycenter) * p / distance + tilt) + np.sin(geo.truealpha)) / geo.wavelength
        if geo.pinhole:
            distance = np.where(np.degrees(geo.dth) > 1.0, np.array(geo.pinhole_distance, dtype=float), distance)
        xmin = 4.0 * np.pi * np.sin((geo.dth + (xmin - geo.xcenter) * p / distance) / 2.0) / geo.wavelength
        xmax = 4.0 * np.pi * np.sin((geo.dth + (xmax - geo.xcenter) * p / distance) / 2.0) / geo.wavelength
        arm = 4.0 * np.pi * np.sin(geo.dth / 2.0) / geo.wavelength
    one = np.ones(n)
    return FrameExtent(xmin * one, xmax * one, ymin * one, ymax * one, arm * one, xlabel, ylabel, distance)


# matplotlib mathtext labels as the panel shows them (pyqtgraph labels are HTML)
SCREEN_LABELS = {r'$2\theta$ $[\deg]$': '2θ [°]', r'$\beta$ $[\deg]$': 'β [°]',
                 r'$Q_{xy}$ $[\AA^{-1}]$': 'Q<sub>xy</sub> [Å<sup>−1</sup>]',
                 r'$Q_z$ $[\AA^{-1}]$': 'Q<sub>z</sub> [Å<sup>−1</sup>]'}


def screen_label(text):
    """An axis label for the panel: the known mathtext labels in HTML, any other with its $ signs dropped."""
    text = str(text)
    return SCREEN_LABELS.get(text, text.replace('$', ''))


def colour_frame(data, log, vmin, vmax):
    """(the array an image panel draws for ``data``, its levels) on the scale (log, vmin, vmax): the values and
    (vmin, vmax), or on a log scale their log10. The pixels matplotlib calls bad (NaN and ±inf; on a log scale
    also <= 0) become -inf, which pyqtgraph draws in the lowest colour: the frames' bad colour, cm(0.0), as
    ``with_extremes(bad=cm(0.0))`` gave them (skill pyqtgraph, MEASURED). float64, as matplotlib's norms."""
    a = np.asarray(data, dtype=float)
    if log:
        good = np.isfinite(a) & (a > 0)
        with np.errstate(divide='ignore', invalid='ignore'):
            out = np.where(good, np.log10(np.where(good, a, 1.0)), -np.inf)
        return out, (float(np.log10(vmin)), float(np.log10(vmax)))
    return np.where(np.isfinite(a), a, -np.inf), (float(vmin), float(vmax))


def pixel_at(extent, shape, x, y):
    """(row, col) of the pixel under the point (x, y) of an image of ``shape`` drawn over ``extent``
    (x0, x1, y0, y1), or None off the image. The cursor readout's pixel (#465: before, a point left of or below
    the frame read the pixel mirrored into it)."""
    x0, x1, y0, y1 = (float(t) for t in extent)
    nrows, ncols = int(shape[0]), int(shape[1])
    if x1 == x0 or y1 == y0:
        return None
    col = int(np.floor((float(x) - x0) / (x1 - x0) * ncols))
    row = int(np.floor((float(y) - y0) / (y1 - y0) * nrows))
    if 0 <= col < ncols and 0 <= row < nrows:
        return row, col
    return None


def box_rect(box, extent, shape):
    """A box of pixels (r0, r1, c0, c1), as ``box_on_frame`` gives it, in the units of ``extent``:
    (x, y, width, height). Any Axes choice: the extent is linear in pixels (the window's pilRoiOutline)."""
    x0, x1, y0, y1 = (float(t) for t in extent)
    dx, dy = (x1 - x0) / shape[1], (y1 - y0) / shape[0]
    return (x0 + box[2] * dx, y0 + box[0] * dy, (box[3] - box[2]) * dx, (box[1] - box[0]) * dy)
```

  Also add one line to the module docstring's first paragraph: "The image panel's numbers (#465:
  ``extent_for``, ``colour_frame``, ``pixel_at``, ``box_rect``) are here too."

- [ ] **Step 4: Run the tests.**

  Run: `"$(git config lss.python)" -m pytest tests/test_display_panel.py tests/test_display.py -q`
  Expected: all pass. That is the 8 `extent_for` cases (4 Axes × Pinhole on/off) plus 4 more, and
  `test_display.py` unchanged.

- [ ] **Step 5: Commit.**

```bash
git add lss_core/display.py tests/test_display_panel.py
git commit -m "lss_core.display: the image panel's numbers (#465): extent_for (pilExtents' arithmetic, to the last bit), colour_frame, pixel_at, box_rect, screen_label

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `views.image.ImagePanel`

**Files:**
- Create: `views/__init__.py`, `views/image.py`
- Create: `tests/panelpix.py` (the grab helper, for this and later tests)
- Test: `tests/test_views_image.py` (new)

**Interfaces:**
- Consumes: Task 2's `display.colour_frame`, `pixel_at`, `screen_label`, and the existing `MAX_TILES`,
  `DEFAULT_CMAP`, `INTERPOLATION`, `HARD_RGBA`.
- Produces `views.image.ImagePanel(QWidget)`:
  - `glw`, its `pg.GraphicsLayoutWidget`;
  - `tiles() -> int`, `set_tiles(n)`;
  - `set_scale(log, vmin, vmax, cmap='viridis', unit='')`, which raises ValueError on a scale it cannot draw;
  - `scale() -> dict` (`log`, `vmin`, `vmax`, `cmap`, `unit`, `levels`);
  - `set_frame(k, data, extent, title=None)`, `colours(k) -> uint8 (rows, cols, 3)`, `value_at(k, x, y)`;
  - `set_title(text)`, `set_labels(xlabel, ylabel)`, `set_aspect('auto' | 'equal')`;
  - `set_overlays(k, boxes=(), lines=(), saturated=None, note='')`, with boxes as
    `{'rect': (x, y, w, h), 'role': 'signal' | 'bg', 'dashed': bool}`;
  - `view_range(k=0) -> ((x0, x1), (y0, y1))`, `set_view_range(r, k=None)`, `fit_all()`;
  - `viewbox(k)`, tile k's ViewBox, kept while the number of tiles stays (a redraw is in place);
  - `user_zoom(r, how='box', k=0)`: what the user's zoom or pan does, for tests and scripts;
  - `state() -> dict`, with keys `tiles`, `title`, `aspect`, `interpolation`, `scale`, `frames`. Each frame has
    `data`, `extent`, `title`, `xlabel`, `ylabel`, `view`, `ticklabels` (x shown, y shown), `boxes`, `lines`,
    `saturated`, `note`. Before anything is drawn there is one tile, and its `data` is None;
  - nothing is coloured until the panel is painted, so a hidden tab costs nothing;
  - pyqtgraph's own menu and auto-range button are off;
  - signals `cursor(int k, float x, float y, object value)` and `view_changed(object range, str how)`, with `how`
    one of 'wheel', 'drag', 'box'.
- Also `views.image.lut(name) -> uint8 (256, 3)`.

- [ ] **Step 1: Write the failing tests.** `tests/panelpix.py`:

```python
"""Reading an ImagePanel's pixels from a grab (#465), for tests: the skill pyqtgraph's offscreen recipe."""
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets


def mpl_colours(data, log, vmin, vmax, cmap='viridis'):
    """matplotlib's own colours of ``data`` as the frames had them before #465 (uint8 RGB): the map with its bad
    colour the lowest (``with_extremes(bad=cm(0.0))``), LogNorm or Normalize. The reference the panel is checked
    against, made without the panel's code."""
    import matplotlib
    from matplotlib.colors import LogNorm, Normalize
    cm = matplotlib.colormaps[cmap]
    cm = cm.with_extremes(bad=cm(0.0))
    norm = LogNorm(vmin=vmin, vmax=vmax) if log else Normalize(vmin=vmin, vmax=vmax)
    return cm(norm(np.ma.masked_invalid(data)), bytes=True)[..., :3]


def same(a, b):
    """Two panel states (dicts, lists, tuples, arrays, numbers) equal; arrays exactly (NaN equal to NaN). A
    state holds arrays, so ``==`` on a whole state cannot be used."""
    if isinstance(a, dict) or isinstance(b, dict):
        return isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return (isinstance(a, np.ndarray) and isinstance(b, np.ndarray) and a.shape == b.shape
                and np.array_equal(a, b, equal_nan=a.dtype.kind in 'fc'))
    if isinstance(a, (list, tuple)) or isinstance(b, (list, tuple)):
        return (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b)
                and all(same(x, y) for x, y in zip(a, b)))
    return a == b


def flat_points(panel, k, n=3):
    """Up to ``n`` data points (x, y) of tile ``k``, spread over its frame, at the centres of pixels whose 3 x 3
    neighbourhood has one colour (panel.colours): a grab there reads that colour whatever the screen's scaling
    (skill pyqtgraph: sample inside pixels, away from edges). Make the window large first (e.g. 1600 x 1000)."""
    c = panel.colours(k).astype(int)
    f = panel.state()['frames'][k]
    x0, x1, y0, y1 = f['extent']
    rows, cols = c.shape[:2]
    centre = c[1:-1, 1:-1]
    flat = np.ones(centre.shape[:2], bool)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            flat &= (c[1 + dr:rows - 1 + dr, 1 + dc:cols - 1 + dc] == centre).all(axis=2)
    rr, cc = np.nonzero(flat)
    if not len(rr):
        return []
    pick = np.unique(np.linspace(0, len(rr) - 1, n).astype(int))
    return [((cc[i] + 1 + 0.5) * (x1 - x0) / cols + x0, (rr[i] + 1 + 0.5) * (y1 - y0) / rows + y0) for i in pick]


def grab(panel):
    """The panel's viewport as uint8 RGB (rows from the top) and its device pixel ratio."""
    QtWidgets.QApplication.processEvents()
    q = panel.glw.viewport().grab().toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888)
    p = q.constBits()
    p.setsize(q.sizeInBytes())
    a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())[:, :3 * q.width()]
    return a.reshape(q.height(), q.width(), 3).copy(), q.devicePixelRatio()


def grab_rgb(panel, k, x, y):
    """(r, g, b) on screen at the data point (x, y) of tile ``k``."""
    rgb, dpr = grab(panel)
    vb = panel._tiles[k].vb
    p = panel.glw.mapFromScene(vb.mapViewToScene(QtCore.QPointF(float(x), float(y))))
    return tuple(int(v) for v in rgb[int(round(p.y() * dpr)), int(round(p.x() * dpr))])
```

  and `tests/test_views_image.py`. Its last test is Task 4's; it fails on `views.image_save` until then.

```python
"""views.image.ImagePanel and views.image_save (#465), offscreen, on synthetic arrays."""
import numpy as np
import pytest
from matplotlib.colors import LogNorm

import panelpix
from panelpix import mpl_colours
from lss_core import display

pytestmark = pytest.mark.gui


@pytest.fixture
def panel(qapp):
    from views.image import ImagePanel
    p = ImagePanel()
    p.resize(900, 500)
    p.show()
    qapp.processEvents()
    yield p
    p.close()
    p.deleteLater()
    qapp.processEvents()


def frame(rows=40, cols=90, seed=3):
    rng = np.random.default_rng(seed)
    return rng.lognormal(3.0, 1.5, (rows, cols))


def test_an_empty_panel_one_tile_no_data(panel):
    s = panel.state()
    assert panel.tiles() == 1 and s['frames'][0]['data'] is None and s['interpolation'] == 'nearest'


def test_redraws_are_in_place_and_pyqtgraphs_own_controls_are_off(panel):
    panel.set_tiles(2)
    vb = panel.viewbox(0)
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    panel.set_tiles(2)
    assert panel.viewbox(0) is vb
    panel.set_tiles(3)
    assert panel.viewbox(0) is not vb
    for k in range(3):
        assert not panel.viewbox(k).menuEnabled() and panel._tiles[k].plot.buttonsHidden


def test_nothing_is_coloured_until_the_panel_is_painted(qapp, monkeypatch):
    import pyqtgraph as pg
    from views.image import ImagePanel
    seen, orig = [], pg.ImageItem.render
    monkeypatch.setattr(pg.ImageItem, 'render', lambda self, *a, **k: (seen.append(self), orig(self, *a, **k))[1])
    p = ImagePanel()
    p.resize(600, 400)
    p.set_scale(True, 1.0, 1000.0)
    p.set_frame(0, frame(), (0, 89, 0, 39))
    qapp.processEvents()
    assert [i for i in seen if i is p._tiles[0].image] == []        # hidden: nothing coloured
    p.show()
    for _ in range(3):
        qapp.processEvents()
    assert [i for i in seen if i is p._tiles[0].image] == [p._tiles[0].image]   # shown: coloured once
    p.close()
    p.deleteLater()


def test_tick_labels_on_the_outer_tiles_when_the_ranges_are_the_same(panel):
    panel.set_tiles(4)
    panel.set_scale(False, 0, 10)
    panel.set_labels('Pixel X', 'Pixel Y')
    for k in range(4):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10))
    panel.fit_all()
    shown = [(f['xlabel'], f['ylabel']) + tuple(f['ticklabels']) for f in panel.state()['frames']]
    assert shown == [('', 'Pixel Y', False, True), ('', '', False, False),
                     ('Pixel X', 'Pixel Y', True, True), ('Pixel X', '', True, False)]
    panel.set_frame(3, np.ones((10, 20)), (0, 40, 0, 10))          # one tile of another range: every tick label
    panel.fit_all()
    assert [tuple(f['ticklabels']) for f in panel.state()['frames']] == [(True, True)] * 4


@pytest.mark.parametrize('log', [True, False])
@pytest.mark.parametrize('cmap', ['viridis', 'jet', 'gray'])
def test_the_colours_are_matplotlibs(panel, log, cmap):
    a = frame()
    a[0, :5] = [0.0, -3.0, np.nan, np.inf, -np.inf]
    vmin, vmax = (1.0, 2000.0) if log else (0.0, 300.0)
    panel.set_scale(log, vmin, vmax, cmap, 'counts / Monc')
    panel.set_frame(0, a, (0, 89, 0, 39), 'S# 1 pt 0')
    got = panel.colours(0)
    want = mpl_colours(a, log, vmin, vmax, cmap)
    assert got.shape == want.shape == (40, 90, 3)
    assert np.array_equal(got, want)            # measured 2026-12-05: 0 of 95k pixels apart, 8 scale/map cases
    assert (got[0, :5] == want[0, 0]).all()     # every bad pixel in the lowest colour, as before


def test_row_zero_is_at_the_bottom_and_the_screen_shows_the_colours(panel):
    a = np.full((20, 30), 1.0)
    a[:10, :15] = 1000.0                        # bottom left bright
    panel.set_scale(True, 1.0, 1000.0, 'viridis')
    panel.set_frame(0, a, (0, 30, 0, 20))
    panel.fit_all()
    c = panel.colours(0)
    assert tuple(c[2, 2]) == tuple(mpl_colours(np.array([[1000.0]]), True, 1.0, 1000.0)[0, 0])
    assert panelpix.grab_rgb(panel, 0, 5.5, 5.5) == tuple(int(v) for v in c[5, 5])
    assert panelpix.grab_rgb(panel, 0, 25.5, 15.5) == tuple(int(v) for v in c[15, 25])


def test_the_screen_shows_the_colours_at_flat_points_and_states_compare(panel):
    a = np.kron(frame(8, 12, seed=5), np.ones((5, 5)))           # 5 x 5 blocks of one value
    panel.set_scale(True, 1.0, 2000.0)
    panel.set_frame(0, a, (0, 60, 0, 40))
    panel.fit_all()
    pts = panelpix.flat_points(panel, 0)
    c = panel.colours(0)
    assert len(pts) == 3
    for x, y in pts:
        row, col = display.pixel_at((0, 60, 0, 40), a.shape, x, y)
        assert panelpix.grab_rgb(panel, 0, x, y) == tuple(int(v) for v in c[row, col])
    s = panel.state()
    assert panelpix.same(s, panel.state())
    panel.set_frame(0, a * 2, (0, 60, 0, 40))
    assert not panelpix.same(s, panel.state())


def test_the_extent_and_a_change_of_shape(panel):
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((20, 30)), (-1.0, 2.0, 5.0, 6.0))
    r = panel._tiles[0].image.mapRectToParent(panel._tiles[0].image.boundingRect())
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    panel.set_frame(0, np.ones((10, 15)), (-1.0, 2.0, 5.0, 6.0))      # a binned frame: the same extent
    r = panel._tiles[0].image.mapRectToParent(panel._tiles[0].image.boundingRect())
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    assert panel.state()['frames'][0]['extent'] == (-1.0, 2.0, 5.0, 6.0)


def test_the_levels_stay_fixed_from_step_to_step(panel):
    panel.set_scale(True, 1.0, 1000.0)
    a, b = frame(seed=1), frame(seed=2) * 10
    panel.set_frame(0, a, (0, 89, 0, 39))
    first = panel.colours(0)
    panel.set_frame(0, b, (0, 89, 0, 39))
    panel.set_frame(0, a, (0, 89, 0, 39))
    assert np.array_equal(panel.colours(0), first)
    assert panel._tiles[0].image.getLevels() == pytest.approx((0.0, 3.0))


def test_a_new_scale_recolours_the_frames_shown(panel):
    a = frame()
    panel.set_scale(True, 1.0, 1000.0)
    panel.set_frame(0, a, (0, 89, 0, 39))
    panel.set_scale(False, 0.0, 50.0, 'magma')
    assert np.array_equal(panel.colours(0), mpl_colours(a, False, 0.0, 50.0, 'magma'))


def test_a_scale_that_cannot_be_drawn_is_refused_and_changes_nothing(panel):
    panel.set_scale(True, 1.0, 100.0)
    for bad in ((True, 0.0, 10.0), (True, -1.0, 10.0), (False, 5.0, 5.0), (False, 6.0, 5.0), (False, 0.0, np.nan)):
        with pytest.raises(ValueError):
            panel.set_scale(*bad)
    assert panel.scale()['levels'] == (0.0, 2.0) and panel.scale()['log']


def test_the_readout_reads_the_tile_under_the_cursor(panel, qapp):
    """The old defect B1: every tile read the last tile's data."""
    panel.set_tiles(4)
    panel.set_scale(False, 0, 10)
    for k in range(4):
        panel.set_frame(k, np.full((10, 20), float(k)), (0, 20, 0, 10), 'tile %d' % k)
    panel.fit_all()
    qapp.processEvents()
    for k in range(4):
        assert panel.value_at(k, 3.5, 2.5) == float(k)
    assert panel.value_at(2, -1.0, 2.5) is None
    seen = []
    panel.cursor.connect(lambda k, x, y, v: seen.append((k, v)))
    vb = panel._tiles[3].vb
    from PyQt5.QtCore import QPointF
    panel._mouse(vb.mapViewToScene(QPointF(3.5, 2.5)))
    assert seen == [(3, 3.0)]


def test_tiles_layout_labels_and_titles(panel):
    panel.set_tiles(6)
    panel.set_labels('Pixel X', 'Pixel Y')
    for k in range(6):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10), 'S# 3 pt %d' % k)
    panel.set_title('scan.spec   S# 3')
    s = panel.state()
    assert s['tiles'] == 6 and s['title'] == 'scan.spec   S# 3'
    assert [f['title'] for f in s['frames']] == ['S# 3 pt %d' % k for k in range(6)]
    assert [f['xlabel'] for f in s['frames']] == ['', '', '', 'Pixel X', 'Pixel X', 'Pixel X']
    assert [f['ylabel'] for f in s['frames']] == ['Pixel Y', '', '', 'Pixel Y', '', '']
    panel.set_tiles(7)
    assert panel.tiles() == display.MAX_TILES


def test_a_zoom_by_the_user_shows_on_every_tile_and_is_reported(panel, qapp):
    panel.set_tiles(2)
    panel.set_scale(False, 0, 10)
    for k in range(2):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10))
    panel.fit_all()
    got = []
    panel.view_changed.connect(lambda r, how: got.append((r, how)))
    panel.user_zoom(((2, 6), (1, 4)), 'box')
    assert np.ravel(panel.view_range(1)) == pytest.approx([2, 6, 1, 4])
    assert got and got[-1][1] == "box" and np.ravel(got[-1][0]) == pytest.approx([2, 6, 1, 4])
    panel.fit_all()
    assert np.ravel(panel.view_range(0)) == pytest.approx([0, 20, 0, 10])


def test_overlays_boxes_lines_saturation_note(panel):
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    sat = np.zeros((10, 20, 4))
    sat[3, 4] = display.HARD_RGBA
    panel.set_overlays(0, boxes=[dict(rect=(1, 2, 3, 4), role='signal'), dict(rect=(5, 2, 3, 4), role='bg', dashed=True)],
                       lines=[(10, 0, 10, 10)], saturated=sat, note='1 px above the limit')
    f = panel.state()['frames'][0]
    assert f['boxes'] == [dict(rect=(1.0, 2.0, 3.0, 4.0), role='signal', dashed=False),
                          dict(rect=(5.0, 2.0, 3.0, 4.0), role='bg', dashed=True)]
    assert f['lines'] == [(10.0, 0.0, 10.0, 10.0)] and f['note'] == '1 px above the limit'
    assert f['saturated'] is not None
    t = panel._tiles[0]
    assert [b.isVisible() for b in t.boxes] == [True, True] and t.line.isVisible() and t.sat.isVisible()
    panel.set_overlays(0)
    t = panel._tiles[0]
    assert not any(b.isVisible() for b in t.boxes) and not t.line.isVisible() and not t.sat.isVisible()
    assert not t.note.isVisible()


def test_the_saved_figure_shows_the_panels_state(panel, tmp_path):
    from views import image_save
    panel.set_tiles(2)
    panel.set_scale(True, 1.0, 1000.0, 'viridis', 'counts / Monc')
    panel.set_labels(r'$2\theta$ $[\deg]$', r'$\beta$ $[\deg]$')
    a, b = frame(seed=1), frame(seed=2)
    panel.set_frame(0, a, (0, 89, 0, 39), 'one')
    panel.set_frame(1, b, (1, 90, 1, 40), 'two')
    panel.set_overlays(1, boxes=[dict(rect=(1, 2, 3, 4), role='signal')])
    panel.set_title('scan.spec')
    fig = image_save.figure_for(panel.state())
    axs = [ax for ax in fig.axes if ax.images]
    assert len(axs) == 2
    assert np.array_equal(axs[0].images[0].get_array(), a) and np.array_equal(axs[1].images[0].get_array(), b)
    assert axs[1].images[0].get_extent() == [1, 90, 1, 40]
    n = axs[0].images[0].norm
    assert isinstance(n, LogNorm) and (n.vmin, n.vmax) == (1.0, 1000.0)
    assert [ax.get_title() for ax in axs] == ['one', 'two']
    assert axs[0].get_xlabel() == r'$2\theta$ $[\deg]$'
    assert len(axs[1].patches) == 1 and axs[1].patches[0].get_bbox().bounds == (1, 2, 3, 4)
    assert fig.get_suptitle() == 'scan.spec'
    path = tmp_path / 'frames.png'
    image_save.save_image(panel.state(), str(path), dpi=40)
    assert path.stat().st_size > 1000
```

- [ ] **Step 2: Run them to verify they fail**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_views_image.py -q`
  Expected: errors with `ModuleNotFoundError: No module named 'views'`.

- [ ] **Step 3: Implement.** `views/__init__.py`:

```python
"""Shared widgets of the reader's views (#465): ``image`` (pyqtgraph frames) and ``image_save`` (their files).

They import Qt, pyqtgraph, matplotlib and ``lss_core``, never ``mainwindow``: the window tells them what to show.
"""
```

  `views/image.py`:

```python
"""The shared image panel (#465): detector frames drawn with pyqtgraph.

The window decides what is shown (the frames, the scale, the boxes, the titles); the panel draws it and tells the
window where the cursor is and when the user moved the view. It never reads the window. The rules of the project
skill ``.claude/skills/pyqtgraph`` hold throughout: row-major images; ``setRect`` after every ``setImage`` that
changes the shape; the levels given at every ``setImage``; no ``setLimits`` with the aspect lock; no ``mkQApp``.

Interaction (owner, 2026-12-05): wheel zoom, left-drag pan, right-drag box zoom; the window's Home and Fit all
buttons. A zoom on one tile is shown on every tile, as before.
"""
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets      # PyQt5 first: pyqtgraph takes the binding already imported (skill)
import pyqtgraph as pg
import matplotlib

from lss_core import display

BOX_COLOURS = {'signal': 'white', 'bg': 'cyan'}   # roipanel.SIGNAL_COLOUR, BG_COLOUR
NOTE_FILL = (191, 0, 0, 204)                      # the saturation note's box, (0.75, 0, 0, 0.8) as before
WHEEL_SETTLE_MS = 250                             # a wheel zoom is reported once the wheel has stopped


def lut(name):
    """The 256 colours (uint8 RGB) of the matplotlib colour map ``name``, or of DEFAULT_CMAP when there is no
    such map: imshow's own colours (skill pyqtgraph, MEASURED: 0 of 255 apart)."""
    try:
        cm = matplotlib.colormaps[str(name)]
    except KeyError:
        cm = matplotlib.colormaps[display.DEFAULT_CMAP]
    return (cm(np.linspace(0, 1, 256))[:, :3] * 255).astype(np.uint8)


class _TileBox(pg.ViewBox):
    """One tile's view: wheel zoom, left-drag pan, right-drag box zoom; the panel hears of every move the user
    makes ('wheel', 'drag' or 'box')."""

    def __init__(self, panel, k):
        super().__init__(enableMenu=False)
        self._panel, self._k = panel, k

    def wheelEvent(self, ev, axis=None):
        super().wheelEvent(ev, axis)
        self._panel._user_moved(self._k, 'wheel')

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() & QtCore.Qt.MouseButton.RightButton and axis is None:
            ev.accept()
            if ev.isFinish():
                self.rbScaleBox.hide()
                r = QtCore.QRectF(pg.Point(ev.buttonDownPos(ev.button())), pg.Point(ev.pos())).normalized()
                r = self.childGroup.mapRectFromParent(r)
                if r.width() > 0 and r.height() > 0:
                    self.showAxRect(r, padding=0)
                    self._panel._user_moved(self._k, 'box')
            else:
                self.updateScaleBox(ev.buttonDownPos(), ev.pos())
            return
        super().mouseDragEvent(ev, axis)
        if ev.isFinish():
            self._panel._user_moved(self._k, 'drag')


class _Tile:
    """The items of one tile: its plot, the frame, the saturation overlay, the arm line, the boxes, the note."""

    def __init__(self, panel, k):
        self.vb = _TileBox(panel, k)
        self.vb.disableAutoRange()             # the window sets every view (pilApplyZoom): no auto-range of its own
        self.plot = pg.PlotItem(viewBox=self.vb)
        self.plot.hideButtons()                # no auto-range "A" button: Fit all is the window's
        self.plot.setMenuEnabled(False)        # no pyqtgraph menu: Home, Fit all and Save image are the window's
        self.image = pg.ImageItem(axisOrder='row-major')
        self.sat = pg.ImageItem(axisOrder='row-major')
        self.sat.setZValue(3)
        self.line = pg.PlotCurveItem(pen=pg.mkPen('w', width=1.5, style=QtCore.Qt.PenStyle.DashLine))
        self.line.setZValue(4)
        self.note = pg.TextItem('', color='w', fill=pg.mkBrush(*NOTE_FILL), anchor=(0, 0))
        self.note.setZValue(6)
        for item in (self.image, self.sat, self.line):
            self.plot.addItem(item)
        self.vb.addItem(self.note, ignoreBounds=True)
        self.boxes = []          # PlotCurveItems, made as needed
        self.data = None         # the values given (the readout and state() read them)
        self.extent = None
        self.shape = None
        self.title = ''
        self.labels = ('', '')
        self.ticks = (True, True)    # tick values shown on the x and y axes
        self.box_specs = []
        self.lines = []
        self.saturated = None
        self.note_text = ''
        self.sat.setVisible(False)
        self.line.setVisible(False)
        self.note.setVisible(False)
        self.vb.sigRangeChanged.connect(self.place_note)

    def place_note(self, *args):
        (x0, x1), (y0, y1) = self.vb.viewRange()
        self.note.setPos(x0, y1)


class ImagePanel(QtWidgets.QWidget):
    """1 to display.MAX_TILES detector frames side by side on one colour scale, with one colour bar.

    The window's calls: set_tiles, set_scale, set_frame, set_labels, set_aspect, set_title, set_overlays,
    view_range / set_view_range / fit_all; and state() for saving and tests. Signals: ``cursor(k, x, y, value)``
    (value None off the frame), ``view_changed(range, how)`` once a move by the user has ended
    (how: 'wheel', 'drag' or 'box'). Before anything is drawn it holds one empty tile (its state's data is None).
    Nothing is rendered until the panel is painted: pyqtgraph colours an image at paint (READ ImageItem.paint),
    so a panel on a hidden tab costs nothing."""

    cursor = QtCore.pyqtSignal(int, float, float, object)
    view_changed = QtCore.pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground('w')
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.glw)
        self._tiles = []
        self._scale = dict(log=False, vmin=0.0, vmax=1.0, cmap=display.DEFAULT_CMAP, unit='', levels=(0.0, 1.0))
        self._lut = lut(display.DEFAULT_CMAP)
        self._aspect = 'auto'
        self._title_text = ''
        self._labels = ('', '')
        self._wheel = QtCore.QTimer(self)
        self._wheel.setSingleShot(True)
        self._wheel.setInterval(WHEEL_SETTLE_MS)
        self._wheel.timeout.connect(lambda: self._report('wheel'))
        self._moved_tile = 0
        self.glw.scene().sigMouseMoved.connect(self._mouse)
        self.set_tiles(1)

    # ---- layout
    def tiles(self):
        return len(self._tiles)

    def set_tiles(self, n):
        """``n`` tiles (1 to MAX_TILES): one row up to 3, else two, as the frames were laid out (#415)."""
        n = int(min(max(n, 1), display.MAX_TILES))
        if n == len(self._tiles):
            return
        self.glw.clear()
        rows = 1 if n <= 3 else 2
        cols = int(np.ceil(n / float(rows)))
        self._title = self.glw.addLabel(self._title_text, row=0, col=0, colspan=cols)
        self._tiles = [_Tile(self, k) for k in range(n)]
        for k, t in enumerate(self._tiles):
            self.glw.addItem(t.plot, row=1 + k // cols, col=k % cols)
        self._bar = pg.ColorBarItem(values=self._scale['levels'], interactive=False,
                                    colorMap=pg.ColorMap(np.linspace(0, 1, 256), self._lut))
        self.glw.addItem(self._bar, row=1, col=cols, rowspan=rows)
        self._cols = cols
        self._apply_scale_items()
        self.set_aspect(self._aspect)
        self.set_labels(*self._labels)

    # ---- scale
    def set_scale(self, log, vmin, vmax, cmap=display.DEFAULT_CMAP, unit=''):
        """One colour scale for every tile: log or linear between vmin and vmax, the matplotlib map ``cmap``;
        ``unit`` labels the colour bar. The frames shown are coloured again (their bad pixels depend on it).
        ValueError, and nothing changed, unless vmin < vmax and, on a log scale, vmin > 0 (display.safe_limits
        makes typed limits so)."""
        vmin, vmax = float(vmin), float(vmax)
        if not (np.isfinite(vmin) and np.isfinite(vmax) and vmin < vmax and (vmin > 0 or not log)):
            raise ValueError('no colour scale from %r to %r%s' % (vmin, vmax, ' (log)' if log else ''))
        self._lut = lut(cmap)
        self._scale = dict(log=bool(log), vmin=vmin, vmax=vmax, cmap=str(cmap), unit=str(unit),
                           levels=display.colour_frame(np.zeros((1, 1)), log, vmin, vmax)[1])
        self._apply_scale_items()
        for t in self._tiles:
            if t.data is not None:
                self._draw(t)

    def scale(self):
        """The colour scale: {'log', 'vmin', 'vmax', 'cmap', 'unit', 'levels'} (levels as drawn: log10 on a log
        scale)."""
        return dict(self._scale)

    def _apply_scale_items(self):
        s = self._scale
        self._bar.setColorMap(pg.ColorMap(np.linspace(0, 1, 256), self._lut))
        self._bar.setLevels(s['levels'])
        self._bar.axis.setLogMode(s['log'])
        self._bar.axis.setLabel(s['unit'])
        for t in self._tiles:
            t.image.setLookupTable(self._lut)

    # ---- frames
    def set_frame(self, k, data, extent, title=None):
        """Tile ``k`` shows ``data`` (rows x columns, row 0 at the bottom) over ``extent`` (x0, x1, y0, y1), on
        the panel's scale; ``title`` above it (None: kept). A movie step is one call."""
        t = self._tiles[k]
        t.data = np.asarray(data)
        t.extent = tuple(float(v) for v in extent)
        if title is not None:
            t.title = str(title)
            t.plot.setTitle(t.title)
        self._draw(t)

    def _draw(self, t):
        drawn, levels = display.colour_frame(t.data, self._scale['log'], self._scale['vmin'], self._scale['vmax'])
        t.image.setImage(drawn, autoLevels=False, levels=levels, autoDownsample=False)
        x0, x1, y0, y1 = t.extent
        t.image.setRect(x0, y0, x1 - x0, y1 - y0)       # after every setImage: cheap, and never stale (skill)
        t.shape = t.data.shape[:2]

    def colours(self, k):
        """Tile ``k``'s pixels as drawn, uint8 RGB per data pixel (rows x columns, row 0 at the bottom): the
        image pyqtgraph paints, from its colour table and levels."""
        img = self._tiles[k].image
        img.render()
        q = img.qimage.convertToFormat(QtGui.QImage.Format.Format_RGB888)
        p = q.constBits()
        p.setsize(q.sizeInBytes())
        a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())
        return a[:, :3 * q.width()].reshape(q.height(), q.width(), 3).copy()

    def value_at(self, k, x, y):
        """The value under the point (x, y) of tile ``k``, or None off its frame."""
        t = self._tiles[k]
        if t.data is None:
            return None
        rc = display.pixel_at(t.extent, t.data.shape, x, y)
        return None if rc is None else t.data[rc]

    # ---- text and shape
    def set_title(self, text):
        self._title_text = str(text)
        self._title.setText(self._title_text)

    def set_labels(self, xlabel, ylabel):
        """The axis names, on the outer tiles only (the bottom row, the first column), as before (#415)."""
        self._labels = (str(xlabel), str(ylabel))
        n = len(self._tiles)
        for k, t in enumerate(self._tiles):
            bottom, left = k + self._cols >= n, k % self._cols == 0
            t.labels = (self._labels[0] if bottom else '', self._labels[1] if left else '')
            t.plot.setLabel('bottom', display.screen_label(t.labels[0]))
            t.plot.setLabel('left', display.screen_label(t.labels[1]))
            t.plot.getAxis('bottom').showLabel(bool(t.labels[0]))
            t.plot.getAxis('left').showLabel(bool(t.labels[1]))

    def set_aspect(self, aspect):
        """'equal' (one unit as long on both axes) or 'auto'."""
        self._aspect = 'equal' if str(aspect) == 'equal' else 'auto'
        for t in self._tiles:
            t.vb.setAspectLocked(self._aspect == 'equal', ratio=1.0)

    # ---- overlays
    def set_overlays(self, k, boxes=(), lines=(), saturated=None, note=''):
        """On tile ``k``: ``boxes`` as outlines, each {'rect': (x, y, w, h) in extent units, 'role': 'signal' or
        'bg', 'dashed': bool}; ``lines`` (x0, y0, x1, y1), dashed white; ``saturated``, an RGBA image over the
        frame (display.saturation_rgba) or None; ``note``, a short text at the view's top left ('' hides it)."""
        t = self._tiles[k]
        t.box_specs = [dict(rect=tuple(float(v) for v in b['rect']), role=b.get('role', 'signal'),
                            dashed=bool(b.get('dashed', False))) for b in boxes]
        while len(t.boxes) < len(t.box_specs):
            item = pg.PlotCurveItem()
            item.setZValue(5)
            t.plot.addItem(item)
            t.boxes.append(item)
        for j, item in enumerate(t.boxes):
            if j >= len(t.box_specs):
                item.setVisible(False)
                continue
            b = t.box_specs[j]
            x, y, w, h = b['rect']
            style = QtCore.Qt.PenStyle.DashLine if b['dashed'] else QtCore.Qt.PenStyle.SolidLine
            item.setPen(pg.mkPen(BOX_COLOURS.get(b['role'], 'white'), width=1.5, style=style))
            item.setData([x, x + w, x + w, x, x], [y, y, y + h, y + h, y])
            item.setVisible(True)
        t.lines = [tuple(float(v) for v in ln) for ln in lines]
        if t.lines:
            xs, ys = [], []
            for x0, y0, x1, y1 in t.lines:
                xs += [x0, x1, np.nan]
                ys += [y0, y1, np.nan]
            t.line.setData(np.array(xs), np.array(ys), connect='finite')
        t.line.setVisible(bool(t.lines))
        t.saturated = None if saturated is None else np.asarray(saturated)
        if t.saturated is not None and t.extent is not None:
            rgba = np.clip(np.round(np.asarray(t.saturated, float) * 255), 0, 255).astype(np.uint8)
            t.sat.setImage(rgba, autoLevels=False, levels=(0, 255), autoDownsample=False)
            x0, x1, y0, y1 = t.extent
            t.sat.setRect(x0, y0, x1 - x0, y1 - y0)
        t.sat.setVisible(t.saturated is not None)
        t.note_text = str(note or '')
        t.note.setText(t.note_text)
        t.note.setVisible(bool(t.note_text))
        t.place_note()

    # ---- the view
    def viewbox(self, k):
        """Tile ``k``'s pyqtgraph ViewBox. It is kept while the number of tiles stays, so a redraw is in place."""
        return self._tiles[k].vb

    def user_zoom(self, r, how='box', k=0):
        """What a zoom or pan of tile ``k`` by the user to ((x0, x1), (y0, y1)) does: shown on every tile and
        reported by view_changed (``how``: 'box', 'drag' or 'wheel'; a wheel's report comes once the wheel has
        stopped). For tests and scripts; the mouse comes here through the tile's view."""
        self._tiles[k].vb.setRange(xRange=tuple(r[0]), yRange=tuple(r[1]), padding=0)
        self._user_moved(k, how)

    def view_range(self, k=0):
        """((x0, x1), (y0, y1)) that tile ``k`` shows."""
        (x0, x1), (y0, y1) = self._tiles[k].vb.viewRange()
        return (float(x0), float(x1)), (float(y0), float(y1))

    def set_view_range(self, r, k=None):
        """Show ((x0, x1), (y0, y1)) on tile ``k``, or on every tile; None: each tile its whole frame."""
        if r is None:
            self.fit_all()
            return
        for j, t in enumerate(self._tiles):
            if k is None or j == k:
                t.vb.setRange(xRange=tuple(r[0]), yRange=tuple(r[1]), padding=0)
        self._tick_labels()

    def fit_all(self):
        """Every tile shows its whole frame."""
        for t in self._tiles:
            if t.extent is not None:
                x0, x1, y0, y1 = t.extent
                t.vb.setRange(xRange=(min(x0, x1), max(x0, x1)), yRange=(min(y0, y1), max(y0, y1)), padding=0)
        self._tick_labels()

    def _tick_labels(self):
        """Tick labels on the outer tiles only when every tile shows the same ranges, as before (#415)."""
        n = len(self._tiles)
        same = len({tuple(np.round(np.ravel(self.view_range(k)), 9)) for k in range(n)}) == 1
        for k, t in enumerate(self._tiles):
            t.ticks = ((not same) or k + self._cols >= n, (not same) or k % self._cols == 0)
            t.plot.getAxis('bottom').setStyle(showValues=t.ticks[0])
            t.plot.getAxis('left').setStyle(showValues=t.ticks[1])

    def _user_moved(self, k, how):
        """The user moved tile ``k``: every tile shows the same region; reported at once ('drag', 'box') or once
        the wheel stops."""
        r = self.view_range(k)
        for j, t in enumerate(self._tiles):
            if j != k:
                t.vb.setRange(xRange=r[0], yRange=r[1], padding=0)
        self._tick_labels()
        self._moved_tile = k
        if how == 'wheel':
            self._wheel.start()
        else:
            self._wheel.stop()
            self._report(how)

    def _report(self, how):
        self.view_changed.emit(self.view_range(self._moved_tile), how)

    def _mouse(self, pos):
        for k, t in enumerate(self._tiles):
            if t.vb.sceneBoundingRect().contains(pos):
                p = t.vb.mapSceneToView(pos)
                self.cursor.emit(k, float(p.x()), float(p.y()), self.value_at(k, p.x(), p.y()))
                return

    # ---- for saving and tests
    def state(self):
        """What is shown, as plain values: the scale, the title, and per tile its data, extent, title, labels,
        view, boxes, lines, saturation overlay and note (views.image_save draws a file from it)."""
        frames = []
        for t in self._tiles:
            frames.append(dict(data=t.data, extent=t.extent, title=t.title, xlabel=t.labels[0], ylabel=t.labels[1],
                               view=self.view_range(self._tiles.index(t)), ticklabels=t.ticks,
                               boxes=[dict(b) for b in t.box_specs], lines=list(t.lines),
                               saturated=t.saturated, note=t.note_text))
        return dict(tiles=len(self._tiles), title=self._title_text, aspect=self._aspect,
                    interpolation=display.INTERPOLATION, scale=self.scale(), frames=frames)
```

- [ ] **Step 4: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_views_image.py -q -k "not saved_figure"`
  Expected: all pass (20).

- [ ] **Step 5: Commit.**

```bash
git add views/__init__.py views/image.py tests/panelpix.py tests/test_views_image.py
git commit -m "views.image.ImagePanel (#465): detector frames with pyqtgraph, colours equal to matplotlib's, one scale for 1-6 tiles, overlays, sticky zoom, cursor readout

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `views.image_save`

**Files:**
- Create: `views/image_save.py`
- Test: `tests/test_views_image.py::test_the_saved_figure_shows_the_panels_state` (written in Task 3)

**Interfaces:**
- Consumes: `ImagePanel.state()` (Task 3).
- Produces `views.image_save.figure_for(state, size=(8.0, 4.5)) -> matplotlib.figure.Figure` and
  `save_image(state, path, dpi=150)`.

- [ ] **Step 1: Run the failing test.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_views_image.py -q -k saved_figure`
  Expected: FAIL with `ImportError: cannot import name 'image_save' from 'views'`.

- [ ] **Step 2: Implement** `views/image_save.py`:

```python
"""An image panel's frames saved to a file with matplotlib (#465): what the panel shows, drawn offscreen.

Screens are pyqtgraph; files stay matplotlib (the house style). ``figure_for(state)`` makes the figure from
``ImagePanel.state()``; ``save_image(state, path, dpi)`` writes it.
"""
import numpy as np
import matplotlib
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LogNorm, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from lss_core import display

BOX_COLOURS = {'signal': 'white', 'bg': 'cyan'}


def figure_for(state, size=(8.0, 4.5)):
    """A matplotlib Figure of the panel's ``state``: the same tiles, values, extents, scale, colour map (its bad
    colour the lowest, as on screen), titles, axis names, boxes, lines and saturation overlays."""
    s = state['scale']
    try:
        cm = matplotlib.colormaps[s['cmap']]
    except KeyError:
        cm = matplotlib.colormaps[display.DEFAULT_CMAP]
    cm = cm.with_extremes(bad=cm(0.0))
    norm = LogNorm(vmin=s['vmin'], vmax=s['vmax']) if s['log'] else Normalize(vmin=s['vmin'], vmax=s['vmax'])
    fig = Figure(figsize=size, layout='constrained')
    FigureCanvasAgg(fig)
    n = int(state['tiles'])
    rows = 1 if n <= 3 else 2
    cols = int(np.ceil(n / float(rows)))
    axs = [fig.add_subplot(rows, cols, k + 1) for k in range(n)]
    im = None
    for ax, f in zip(axs, state['frames']):
        if f['data'] is None:
            ax.set_axis_off()
            continue
        im = ax.imshow(f['data'], extent=f['extent'], origin='lower', interpolation=state['interpolation'],
                       cmap=cm, norm=norm, aspect=state['aspect'])
        if f.get('saturated') is not None:
            ax.imshow(f['saturated'], extent=f['extent'], origin='lower', interpolation=state['interpolation'],
                      aspect=state['aspect'], zorder=3)
        for b in f.get('boxes', ()):
            x, y, w, h = b['rect']
            ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=BOX_COLOURS.get(b['role'], 'white'), lw=1.0,
                                   ls='--' if b['dashed'] else '-', zorder=3.5))
        for x0, y0, x1, y1 in f.get('lines', ()):
            ax.plot([x0, x1], [y0, y1], 'w--', linewidth=1.5)
        (vx0, vx1), (vy0, vy1) = f['view']
        ax.set_xlim(vx0, vx1)
        ax.set_ylim(vy0, vy1)
        ax.set_title(f.get('title', ''), fontsize='small')
        ax.set_xlabel(f.get('xlabel', ''))
        ax.set_ylabel(f.get('ylabel', ''))
        if f.get('note'):
            ax.text(0.02, 0.97, f['note'], transform=ax.transAxes, ha='left', va='top', fontsize='small',
                    color='white', zorder=4, bbox=dict(boxstyle='round,pad=0.2', fc=(0.75, 0.0, 0.0, 0.8), ec='none'))
    if im is not None:
        bar = fig.colorbar(im, ax=axs, format='%.1e')
        bar.set_label(s.get('unit', ''))
    if state.get('title'):
        fig.suptitle(state['title'], fontsize='medium')
    return fig


def save_image(state, path, dpi=150):
    """The panel's ``state`` written to ``path`` (its type from the extension) at ``dpi``."""
    figure_for(state).savefig(path, dpi=dpi)
```

- [ ] **Step 3: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_views_image.py -q`
  Expected: all pass (21).

- [ ] **Step 4: Commit.**

```bash
git add views/image_save.py
git commit -m "views.image_save (#465): an image panel's state drawn into a file with matplotlib, offscreen

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 5: Push Tasks 2–4 together** (protocol; after "v2.1.0 tagged"). Nothing in the program imports
  `views` yet, and pyqtgraph is still a dev requirement, which CI installs (`requirements-dev.txt`).

---

### Task 5: The Pilatus view host: a stack, the movie bar, and Home / Fit all below the view

The frames are still matplotlib in this task: only the place of the widgets changes.

**Files:**
- Modify: `mainwindow.py`:
  - `initPilDisplay` (5164–5256);
  - `pilFigureReset` (5259);
  - `pilDrawFrames` (5572, one line);
  - `initPilMovie` (6101–6182);
  - `initRoiPanels` (6385–6475);
  - a new `pilBuildViewHost` and `_replaceInLayout` next to `_layoutHolding` (6477).
- Test: `tests/test_gui_pilatus_view.py` (new)

**Interfaces:**
- Consumes: `views.image.ImagePanel` (Task 3).
- Produces, on the window:
  - `self.pilFrames` (the ImagePanel), also `self.ui.pilFramesPanel`;
  - `self.ui.pilStack`, a QStackedWidget: page 0 `pilFramesPanel`, page 1 `pilMplWidget`;
  - `self.ui.pilViewHost`, a QWidget whose QVBoxLayout holds the stack, then the movie bar, then
    `self.ui.pilViewButtons` (a QHBoxLayout);
  - `self.ui.pilHomePushButton` and `self.ui.pilFitAllPushButton`, now in `pilViewButtons`;
  - `self._replaceInLayout(old, new)`.

- [ ] **Step 1: Announce** on #55. Name `initPilDisplay` 5164–5256, `initPilMovie` 6101–6182, `initRoiPanels`
  6385–6475, and say the frames move to pyqtgraph in the next task.

- [ ] **Step 2: Write the failing test** `tests/test_gui_pilatus_view.py`:

```python
"""The Pilatus tab's view (#465): a host with the frames' panel and the matplotlib page (GID map, GISAXS) in one
stack, the movie bar and the view's buttons below it, the ROI close-up beside it."""
import os

import numpy as np
import pytest
from PyQt5.QtWidgets import QStackedWidget

import sweep
from lss_core import display

pytestmark = pytest.mark.gui


def _frames(w, qapp):
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()


def test_the_view_host_holds_the_stack_and_the_buttons(window):
    w = window
    from views.image import ImagePanel
    assert isinstance(w.pilFrames, ImagePanel) and w.ui.pilFramesPanel is w.pilFrames
    s = w.ui.pilStack
    assert isinstance(s, QStackedWidget) and s.widget(0) is w.pilFrames and s.widget(1) is w.ui.pilMplWidget
    host = w.ui.pilViewHost
    assert s.parentWidget() is host and w.ui.pilMovieSlider.parentWidget() is host
    for b in (w.ui.pilHomePushButton, w.ui.pilFitAllPushButton):
        assert b.parentWidget() is host and b.toolTip()
        assert b not in w.ui.pilMplWidget.toolbar.findChildren(type(b))
    assert w.ui.pilRoiSplitter.widget(0) is host


def test_the_gid_map_page_and_the_frames_page(loaded, qapp):
    w = loaded
    _frames(w, qapp)
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget      # this task: the frames are still matplotlib
    w.pilFigureReset()
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget
```

- [ ] **Step 3: Run it to verify it fails**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py -q`
  Expected: FAIL with `AttributeError: 'MainWindow' object has no attribute 'pilFrames'`.

- [ ] **Step 4: Implement.**
  **(a)** Next to `_layoutHolding`, add `_replaceInLayout`, and use it in `initRoiPanels`. It replaces the 9-line
  block there that starts `if layout is not None:` and ends `layout.insertWidget(k,split,1)`, with
  `self._replaceInLayout(host,split)`; drop the `layout=self._layoutHolding(host)` line above it.

```python
    def _replaceInLayout(self,old,new):
        """``new`` takes ``old``'s place in the layout that holds it (a grid cell or a box position, stretch 1);
        False when no layout holds ``old``."""
        layout=self._layoutHolding(old)
        if layout is None:
            return False
        if hasattr(layout,'getItemPosition'):
            pos=layout.getItemPosition(layout.indexOf(old))
            layout.removeWidget(old)
            layout.addWidget(new,*pos)
        else:
            k=layout.indexOf(old)
            layout.removeWidget(old)
            layout.insertWidget(k,new,1)
        return True
```

  **(b)** Add `pilBuildViewHost`, called as the first line after the attribute set-up in `initPilDisplay`:

```python
    def pilBuildViewHost(self):
        """#465: the Pilatus tab's view. A stack holds the frames' panel (views.image, pyqtgraph) and the
        matplotlib canvas of the GID map and GISAXS, so neither clears the other's figure; below it the movie bar
        (initPilMovie) and the view's buttons. initRoiPanels puts the ROI close-up beside the host."""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget
        from views.image import ImagePanel
        mpl=self.ui.pilMplWidget
        host=QWidget()
        host.setObjectName('pilViewHost')
        self._replaceInLayout(mpl,host)
        v=QVBoxLayout(host)
        v.setContentsMargins(0,0,0,0)
        stack=QStackedWidget(host)
        stack.setObjectName('pilStack')
        panel=ImagePanel(stack)
        panel.setObjectName('pilFramesPanel')
        stack.addWidget(panel)
        stack.addWidget(mpl)
        stack.setCurrentWidget(mpl)
        v.addWidget(stack,1)
        row=QHBoxLayout()
        row.setSpacing(4)
        v.addLayout(row)
        self.pilFrames=panel
        self.ui.pilFramesPanel=panel
        self.ui.pilStack=stack
        self.ui.pilViewHost=host
        self.ui.pilViewButtons=row
```

  **(c)** In `initPilDisplay`:
  - remove `tb=self.ui.pilMplWidget.toolbar`;
  - in the Home / Fit all loop, create each button with `QPushButton(text,self.ui.pilViewHost)` and add it with
    `self.ui.pilViewButtons.addWidget(b)` instead of `tb.addWidget(b)`;
  - after the loop, add `self.ui.pilViewButtons.addStretch(1)`;
  - the Home tooltip becomes `'Back to the remembered zoom: the last box drawn with the right mouse button (the
    whole frame if none). The zoom is kept between frames, scans and sessions, and forgotten when another SPEC
    file is opened (owner, 2026-11-23, Q9)'`;
  - the Fit all tooltip becomes `'Show the whole frame. The remembered zoom stays: Home brings it back.'`;
  - in the loop that rewires matplotlib's Home, read `self.ui.pilMplWidget.toolbar.actions()` instead of `tb`;
    the rest stays;
  - call `self.pilBuildViewHost()` right after `self.pilKind='other'`.

  **(d)** In `initPilMovie`:
  - `host=self.ui.pilMplWidget` becomes `host=self.ui.pilViewHost`;
  - `host.vbl.insertLayout(1,row)` becomes `host.layout().insertLayout(1,row)`, between the stack and the
    buttons, where it was between the canvas and the toolbar. Leave the key filter on the canvas for now.

  **(e)** In `initRoiPanels`, `host=self.ui.pilMplWidget` becomes `host=self.ui.pilViewHost`.

  **(f)** In `pilFigureReset`, add `self.ui.pilStack.setCurrentWidget(self.ui.pilMplWidget)` as its first line.
  In `pilDrawFrames`, add the same line after `canvas=self.ui.pilMplWidget.canvas`. Task 6 changes it to the panel.

- [ ] **Step 5: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py tests/test_gui_movie.py tests/test_gui_display.py tests/test_gui_roi_panel.py tests/test_gui_pilatus_scale.py -q -n 4`
  Expected: all pass. The frames still draw on the canvas, now on page 1.

- [ ] **Step 6: Commit.**

```bash
git add mainwindow.py tests/test_gui_pilatus_view.py
git commit -m "The Pilatus tab's view in a host (#465): the frames' panel and the GID map/GISAXS canvas in one stack; Home and Fit all below the view

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: The frames, tiles, sum, zoom, sliders, readout and movie on the panel

**Files:**
- Modify: `mainwindow.py` (line numbers as of today; re-find each `def`):

  | Method | Lines | Change |
  |---|---|---|
  | `eventFilter` | 1094–1095 | key filter object |
  | `updatePilMaxSlider`, `updatePilMinSlider` | 5013–5031 | drop `pilResumeLayout` |
  | `initPilDisplay` | 5164 | |
  | `pilSaveDisplay` | 5284 | |
  | `pilDisplayForFile` | 5289 | |
  | `pilExtents` | 5455–5496 | |
  | `pilDrawFrames` | 5572–5676 | |
  | `pilUpdateImages` | 5694–5766 | |
  | `pilSaturationCue` | 5872–5900 | |
  | `pilFramesShown` | 5913–5917 | |
  | `pilApplyZoom` | 5919–5943 | |
  | `pilSlidersLive` | 6018–6039 | |
  | `initPilMovie` | 6179–6181 | key filter |
  | `pilMovieShowFrame` | 6297–6312 | |
  | `pilRoiSettingsChanged` | 6670–6681 | |
  | the `self.pilView=None` in `gidWaitForJob` | 8827 | remove |

  New methods: `pilFrameGeometry`, `pilRoiBoxes`, `pilViewMoved`, `pilCursorMoved`.
  Removed (unused after this task): `pilFrameArtists`, `pilTileTickLabels`, `pilCoordFormatter`,
  `pilLimitsChanged`, `pilViewReleased`, `pilResumeLayout`, `pilRoiPatches`, `pilRoiOutline`. The colour cache
  (`pilColourCache`, `pilFrameColours`, `pilPrecolourSoon`, `pilPrecolour`, `PIL_COLOUR_BUDGET`) goes in Task 7.
- Modify: `requirements.txt` (add `pyqtgraph>=0.14,<0.15`), `requirements-dev.txt` (drop pyqtgraph and its
  comment)
- Test: `tests/test_gui_pilatus_view.py` (extend), and the frames' tests of Appendix A, part 1

**Interfaces:**
- Consumes:
  - Tasks 2–3;
  - the window's `pilGeometry`, `pilLimits`, `pilShowLimits`, `pilViewChoice`, `pilTitle`, `pilRoiOf`,
    `pilRoiSettings`, `pilRoiPanelShow`, `pilStackRejection`, `pilSumNormalised`, `pilSetRange`,
    `pilDisplayData`, `pilSeconds`, `pilHeader`, all unchanged.
- Produces:
  - `self.pilExt`, now a `display.FrameExtent`; indexing as before still works;
  - `pilFrameGeometry() -> display.FrameGeometry`;
  - `pilSaturationCue(frames) -> (rgba or None, note)`;
  - `pilRoiBoxes(roi, extent, shape) -> [box dicts]`;
  - `pilViewMoved(r, how)`, `pilCursorMoved(k, x, y, value)`;
  - `self.ui.pilCursorLabel`;
  - `self.pilMode` is None until frames are drawn.

  Kept for plan 2: `self.pilCmap` (the ROI close-up's matplotlib map), `self.Zdata`, `self.extent`,
  `self.imageMin`, `self.imageMax`, `self.xyzformat`.

- [ ] **Step 1: Announce** on #55. Name the table above and say the frames are drawn by pyqtgraph from this
  commit. Comment on #468: "pyqtgraph is now in requirements.txt (`>=0.14,<0.15`, checked on 0.14.0 with PyQt5
  5.15.11). Over to you for the build pin and the check builds."

- [ ] **Step 2: Write the failing tests.** Append to `tests/test_gui_pilatus_view.py`, and change
  `test_the_gid_map_page_and_the_frames_page`'s first assertion to `w.ui.pilStack.currentWidget() is
  w.pilFrames`, with the comment `# the frames are drawn on the panel`:

```python
def test_the_frames_are_drawn_on_the_panel(loaded, qapp):
    w = loaded
    w.pilDisplay['view'] = 'tiles4'
    w.pilMovieForce = False
    _frames(w, qapp)
    s = w.pilFrames.state()
    frames = list(w.selectedPilFramesNums)
    assert w.pilMode == 'tiles' and s['tiles'] == 4
    disp = w.pilDisplayData(frames)
    for k, p in enumerate(w.pilShown):
        assert np.array_equal(s['frames'][k]['data'], disp[frames[p]])
        e = w.pilExt
        assert s['frames'][k]['extent'] == (e.x0[p], e.x1[p], e.y0[p], e.y1[p])
        assert s['frames'][k]['title'] == w.pilTitle(frames[p])
    assert s['scale']['vmin'] == pytest.approx(float(w.ui.pilMinLineEdit.text()), rel=1e-5)
    assert s['scale']['cmap'] == str(w.ui.pilCMapComboBox.currentText())
    assert s['title'].startswith(os.path.basename(str(w.specFileName)))


def test_a_zoom_is_remembered_shown_on_every_frame_and_home_returns_to_it(loaded, qapp):
    w = loaded
    w.pilDisplay['view'] = 'tiles4'
    _frames(w, qapp)
    p = w.pilFrames
    p.user_zoom(((10, 60), (5, 40)), 'box')
    z = w.pilDisplay['zoom']
    assert np.ravel([z['x'], z['y']]) == pytest.approx(np.ravel(p.view_range(0)))
    assert w.pilDisplay['home'] == z
    assert np.ravel(p.view_range(3)) == pytest.approx(np.ravel(p.view_range(0)))
    w.ui.pilFitAllPushButton.click()
    assert w.pilDisplay['zoom'] is None
    assert np.ravel(p.view_range(0))[:2] == pytest.approx(p.state()['frames'][0]['extent'][:2])
    w.ui.pilHomePushButton.click()
    assert np.ravel(p.view_range(0)) == pytest.approx(np.ravel([z['x'], z['y']]))


def test_the_readout_names_the_value_under_the_cursor(loaded, qapp):
    w = loaded
    _frames(w, qapp)
    f = w.pilFrames.state()['frames'][0]
    x0, x1, y0, y1 = f['extent']
    x, y = x0 + 0.3 * (x1 - x0), y0 + 0.6 * (y1 - y0)
    row, col = display.pixel_at(f['extent'], f['data'].shape, x, y)
    w.pilCursorMoved(0, x, y, w.pilFrames.value_at(0, x, y))
    assert w.ui.pilCursorLabel.text() == w.xyzformat % (x, y, f['data'][row, col])
    w.pilCursorMoved(0, x0 - 5, y, None)
    assert w.ui.pilCursorLabel.text() == 'x=%.2f, y=%.2f' % (x0 - 5, y)


def test_a_movie_step_changes_only_the_frame(loaded, qapp):
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    _frames(w, qapp)
    assert w.pilMode == 'movie'
    before = w.pilFrames.state()
    w.pilMovieStep(1)
    after = w.pilFrames.state()
    frames = list(w.selectedPilFramesNums)
    assert after['scale'] == before['scale'] and after['frames'][0]['view'] == before['frames'][0]['view']
    assert np.array_equal(after['frames'][0]['data'], w.pilDisplayData(frames)[frames[1]])
    assert after['frames'][0]['title'] == w.pilTitle(frames[1])
    stepped = w.pilFrames.colours(0)
    w.pilDrawFrames()                                    # a whole redraw at the same frame: the same colours
    assert w.pilMovieIndex == 1 and np.array_equal(w.pilFrames.colours(0), stepped)
```

- [ ] **Step 3: Run them to verify they fail**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py -q`
  Expected: the new tests fail (`s['tiles'] == 1`: nothing is drawn on the panel; no `pilCursorLabel`).

- [ ] **Step 4: Implement.** Replace or add these methods in `mainwindow.py`. Comments that are kept verbatim are
  marked `(kept)`.

```python
    def pilFrameGeometry(self):
        """The selected frames' geometry as pilGeometry left it (display.FrameGeometry, #465)."""
        return display.FrameGeometry(n=len(self.selectedPilFramesNums),ncols=self.pilatus.NCOLS,
                                     nrows=self.pilatus.NROWS,pixel_mm=self.pilatus.pix_size,
                                     wavelength=self.wavelength,alpha=self.alpha,truealpha=self.truealpha,
                                     dth=self.dth,distance=self._pilDistance0,
                                     pinhole_distance=getattr(self,'pilSelected_PDist',None),
                                     xcenter=self.xcenter,ycenter=self.ycenter,
                                     pinhole=self.ui.pilPinholeCheckBox.checkState()!=0)

    def pilExtents(self,axes):
        """Extent of every selected frame in the Axes choice ``axes``: display.FrameExtent (x0, x1, y0, y1,
        detector-arm column, x label, y label, distance; #465 moved the arithmetic to display.extent_for). Sets
        self.distance as the redraw always did (the pinhole distance for frames above Det_Th 1 deg in Angles
        and Q)."""
        e=display.extent_for(self.pilFrameGeometry(),axes)
        self.distance=e.distance
        return e
```

  `pilDrawFrames`:
  - Keep its body down to `self.pilExt=self.pilExtents(axes)`. In the zoom-conversion loop,
    `old[0][p],old[1][p]` / `new[0][p],new[1][p]` / `old[2][p],old[3][p]` / `new[2][p],new[3][p]` stay valid,
    because FrameExtent is a tuple.
  - Delete `from matplotlib.colors import LogNorm, Normalize`, `canvas=…`, `fig=…` and Task 5's
    `self.ui.pilStack.setCurrentWidget(self.ui.pilMplWidget)`.
  - Replace everything from `log=self.ui.pilLogIntCheckBox…` to the end of the method with:

```python
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        vmin,vmax=self.pilLimits(frames,disp,log)
        self.pilShowLimits(vmin,vmax,log)
        name=str(self.ui.pilCMapComboBox.currentText())
        if name not in mpl.colormaps:
            name=display.DEFAULT_CMAP
        cm=mpl.colormaps[name]
        self.pilCmap=cm.with_extremes(bad=cm(0.0))     # the ROI close-up's map (matplotlib until #465 plan 2)
        self.pilMode=mode
        self.pilShown=shown
        bg=len(self.ui.backgroundListWidget.selectedItems())!=0
        panel=self.pilFrames
        self.ui.pilStack.setCurrentWidget(panel)
        panel.set_tiles(len(shown))
        panel.set_aspect(str(self.ui.pilAspectComboBox.currentText()))
        panel.set_scale(log,vmin,vmax,name,display.units(bg,self.pilPer()))     # #433: by the monitor mode
        panel.set_labels(self.pilExt.xlabel,self.pilExt.ylabel)
        self.pilUpdateImages(arrays)
        # the file's name, not its whole path (a long path ran off the canvas) (kept)
        title=os.path.basename(str(self.specFileName))+'   S# '+listText(np.sort(self.selectedScanNums))
        if mode=='tiles' and display.tiles_title(len(shown),len(frames)):
            title+='   '+display.tiles_title(len(shown),len(frames))
        panel.set_title(title)
        if mode!='movie' and hasattr(self,'pilMovieTimer'):
            self.pilMoviePlay(False)
        if hasattr(self.ui,'pilMovieSlider'):
            self.pilMovieUpdateBar()
```

  (`pilShowLimits` and `pilLimits` return limits that `display.safe_limits` made drawable, so `set_scale` does not
  raise here.)

```python
    def pilUpdateImages(self,arrays):
        """The frames ``arrays`` into the panel's tiles (the positions self.pilShown of the selection) with their
        extents, titles, ROI boxes (F71), detector-arm line (Angles) and count-rate cue (F97); then the
        remembered zoom (#465: the panel draws; the zoom, the boxes and the cue are decided here)."""
        e=self.pilExt
        axes=str(self.ui.pilAxesComboBox.currentText())
        frames=list(self.selectedPilFramesNums)
        panel=self.pilFrames
        cued=False
        rois={}                               # position in the selection -> its ROI (F71), for the panel too (kept)
        roiset=self.pilRoiSettings()
        for k,arr in enumerate(arrays):
            p=self.pilShown[k]
            extent=(e.x0[p],e.x1[p],e.y0[p],e.y1[p])
            if self.pilMode=='sum':
                rej=self.pilStackRejection(frames)     # F40 (#234): kept, so said once (kept)
                n=rej.n_rejected if rej is not None else 0
                title='Sum of %d frames' % len(frames)+(', %d pixel%s left out' % (n,'' if n==1 else 's')
                                                         if n else '')
            else:
                title=self.pilTitle(frames[p])
            panel.set_frame(k,arr,extent,title)
            sat,cue=self.pilSaturationCue(frames if self.pilMode=='sum' else [frames[p]])
            cued=cued or bool(cue)
            boxes=[]
            if self.pilMode!='sum':
                rois[p]=self.pilRoiOf(frames[p],p,roiset)
                boxes=self.pilRoiBoxes(rois[p],extent,arr.shape)
            lines=[(e.arm[p],e.y0[p],e.arm[p],e.y1[p])] if axes=='Angles' else []
            panel.set_overlays(k,boxes=boxes,lines=lines,saturated=sat,note=cue)
            if k==0:
                self.Zdata=arr
                self.extent=list(extent)
        # the cue explained where it is shown (rule 9); no tooltip over the frames otherwise (kept)
        self.ui.pilFramesPanel.setToolTip(self.SATURATION_TIP % (display._short(display.SOFT_CPS),
                                          display._short(display.HARD_CPS)) if cued else '')
        self.pilApplyZoom()
        self.pilRoiPanelShow(rois.get(self.pilShown[0]) if self.pilMode!='sum' and self.pilShown else None)

    def pilRoiBoxes(self,roi,extent,shape):
        """The boxes of ``roi`` (pilRoiOf) as the panel outlines them on a frame drawn over ``extent``: the
        signal box, then the two backgrounds, those off the frame left out (R2; any Axes choice: the extent is
        linear in pixels). None for a str (no ROI)."""
        if not isinstance(roi,dict):
            return []
        out=[]
        for k,(name,box) in enumerate(roi['boxes'][:3]):
            on=display.box_on_frame(box,shape)
            if on is not None:
                out.append(dict(rect=display.box_rect(on,extent,shape),role='signal' if k==0 else 'bg',
                                dashed=False))
        return out
```

  `pilSaturationCue`: change the signature to `def pilSaturationCue(self,frames):`. The docstring becomes:
  "(the pixels of ``frames`` above the count-rate limits as an RGBA overlay, or None; the short note for the
  frame) (F97). Frames with a camserver header get the per-frame limits and the saturated pixels (#389)."
  Delete the `if overlay is not None:` block (its 5 lines), and end the method with:

```python
        rgba=display.saturation_rgba(soft,hard) if n_soft else None
        if limits is not None:
            return rgba,display.saturation_text(n_soft,n_hard,limits[0],limits[1],top_cps=top)
        return rgba,display.saturation_text(n_soft,n_hard)
```

```python
    def pilFramesShown(self):
        """True when the Pilatus tab shows the frames drawn by pilDrawFrames (not the GID map or GISAXS)."""
        return (getattr(self,'pilMode',None) is not None and self.pilGIDshow==0 and self.pilGISAXSshow==0
                and self.ui.pilStack.currentWidget() is self.ui.pilFramesPanel)

    def pilApplyZoom(self):
        """The remembered view on every frame drawn, or each its whole frame."""
        z=self.pilDisplay.get('zoom')
        if z:
            self.pilFrames.set_view_range((tuple(z['x']),tuple(z['y'])))
        else:
            self.pilFrames.fit_all()

    def pilViewMoved(self,r,how):
        """The user zoomed or panned the frames (the panel's view_changed): remembered and kept; a box drawn with
        the right mouse button is the Home view too (Q9)."""
        if not self.pilFramesShown():
            return
        z={'axes':str(self.ui.pilAxesComboBox.currentText()),'x':[float(t) for t in r[0]],
           'y':[float(t) for t in r[1]]}
        self.pilDisplay['zoom']=z
        if how=='box':
            self.pilDisplay['home']=dict(z)
        self.pilSaveDisplay()

    def pilCursorMoved(self,k,x,y,value):
        """The readout below the frames: the point and the value of the tile under the cursor (#465; each tile
        its own data, as since B1)."""
        self.ui.pilCursorLabel.setText(self.xyzformat%(x,y,value) if value is not None else 'x=%.2f, y=%.2f'%(x,y))

    def pilSlidersLive(self):
        """While a slider moves (#300): the colour limits of the frames shown and the Min and Max fields, no
        recomputation; the limits are kept when the slider is released (updatePilMinSlider/updatePilMaxSlider)."""
        if not self.pilFramesShown() or not hasattr(self,'imageMax'):
            return
        vmin,vmax=self.pilSliderValues()
        self.ui.pilMinLineEdit.setText('%.6g' % vmin)
        self.ui.pilMaxLineEdit.setText('%.6g' % vmax)
        s=self.pilFrames.scale()
        self.pilFrames.set_scale(s['log'],vmin,vmax,s['cmap'],s['unit'])
```

  `pilMovieShowFrame`: replace its `if self.pilMovieOn():` block with:

```python
        if self.pilMovieOn():
            disp=self.pilDisplayData(frames)
            self.pilShown=[k]
            self.pilUpdateImages([disp[frames[k]]])     # #465: one set_frame on the panel, 3-11 ms a step
```

  The remaining edits:
  - **`pilRoiSettingsChanged`:** `len(self.pilExt[0])` becomes `len(self.pilExt.x0)`. Delete its last line
    (`…canvas.draw_idle()`).
  - **`initPilDisplay`:** delete `self.pilView=None`, `self._pilSettingLimits=False`, `self._pilZoomUnsaved=False`
    and the `mpl_connect('button_release_event',self.pilViewReleased)` line. Add `self.pilMode=None`. After
    `pilBuildViewHost()`, add:

```python
        from PyQt5.QtWidgets import QLabel, QSizePolicy
        cursor=QLabel('',self.ui.pilViewHost)
        cursor.setObjectName('pilCursorLabel')
        cursor.setToolTip('The point under the cursor in the frames\' axes, and the value of the frame under it '
                          '(per Monc, absorber-corrected, as the colour bar). Wheel: zoom; drag: pan; drag with '
                          'the right mouse button: zoom to a box (remembered: Home)')
        cursor.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        cursor.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ui.pilCursorLabel=cursor
        self.pilFrames.cursor.connect(self.pilCursorMoved)
        self.pilFrames.view_changed.connect(self.pilViewMoved)
```

    Then `self.ui.pilViewButtons.addWidget(cursor,1)` after the Home / Fit all loop, in place of `addStretch(1)`.
  - **`pilSaveDisplay`:** delete `self._pilZoomUnsaved=False`.
  - **`pilDisplayForFile`:** `self.pilView=None` becomes `self.pilMode=None`.
  - **`gidWaitForJob` (~8827):** delete `self.pilView=None` and its comment.
  - **`updatePilMaxSlider` / `updatePilMinSlider`:** delete `self.pilResumeLayout()`.
  - **`initPilMovie`:** replace the 3 lines `canvas=host.canvas` / `canvas.setFocusPolicy(Qt.StrongFocus)` /
    `canvas.installEventFilter(self)` with:

```python
        keys=self.pilFrames.glw
        keys.setFocusPolicy(Qt.StrongFocus)
        keys.installEventFilter(self)
```

  - **`eventFilter` (1094–1095):** `hasattr(self.ui,'pilMplWidget')` and `obj is self.ui.pilMplWidget.canvas`
    become `hasattr(self,'pilFrames')` and `obj is self.pilFrames.glw`.
  - **Delete** `pilFrameArtists`, `pilTileTickLabels`, `pilCoordFormatter`, `pilLimitsChanged`,
    `pilViewReleased`, `pilResumeLayout`, `pilRoiPatches` and `pilRoiOutline`. In `pilDrawFrames`, also drop the
    `self.pilPrecolourSoon()` call. The colour-cache methods stay until Task 7, unused.
  - **Requirements:** `requirements.txt` gets `pyqtgraph>=0.14,<0.15` after `PyQt5`. In `requirements-dev.txt`,
    delete the 3 comment lines and the `pyqtgraph>=0.14,<0.15` line (`-r requirements.txt` brings it).

- [ ] **Step 5: Rewrite the tests of Appendix A.** Change every row exactly as its "new" column says, with the
  appendix's gap resolutions (A.0), in these files:
  - `test_gui_movie.py`, `test_gui_display.py`, `test_gui_pilatus_scale.py`, `test_saturation_cue.py`;
  - `test_gui_roi_panel.py`, `test_gui_draw_hidden.py`, `test_gui_map_preferences.py`;
  - `test_gui_pilatus_monitor_labels.py`, `test_gui_sum_reject.py`, `test_gui_workflows.py`;
  - `test_guards_2dplot.py`, `test_gui_gid_background.py`.

  No assertion is dropped except the two deletions the appendix lists, with their reasons. The colour-cache and
  blitting tests are rewritten here too: from this task nothing calls that code, and Task 7 only deletes it.

- [ ] **Step 6: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py tests/test_views_image.py tests/test_gui_movie.py tests/test_gui_display.py tests/test_gui_pilatus_scale.py tests/test_saturation_cue.py tests/test_gui_roi_panel.py tests/test_gui_draw_hidden.py tests/test_gui_map_preferences.py tests/test_gui_pilatus_monitor_labels.py tests/test_gui_sum_reject.py tests/test_gui_workflows.py tests/test_guards_2dplot.py tests/test_gui_gid_background.py tests/test_monc_normalised.py tests/test_gui_per_second.py tests/test_gid_redraw.py -q -n 4`
  Expected: all pass.

- [ ] **Step 7: Look at it.** Run the reader on the synthetic data set (`tests/synth.py`, the `dataset` fixture's
  `synth.make_dataset(path)`), with `"$(git config lss.python)" LSS_Reader.py`. Open the SPEC file, select scan 1's
  frames and the Pilatus tab, and check:
  - the movie plays, and Space and the arrow keys work on the image;
  - the tiles, Sum All, Log, CMap, Aspect equal and the Axes choices draw;
  - wheel zoom, drag pan, a right-drag box, Home and Fit all behave as their tooltips say;
  - the readout follows the cursor;
  - the sliders move the colours live.

  Take a screenshot for the #465 comment. Synthetic data only; no private data.

- [ ] **Step 8: Commit.**

```bash
git add mainwindow.py requirements.txt requirements-dev.txt tests/test_gui_pilatus_view.py tests/test_gui_movie.py tests/test_gui_display.py tests/test_gui_pilatus_scale.py tests/test_saturation_cue.py tests/test_gui_roi_panel.py tests/test_gui_draw_hidden.py tests/test_gui_map_preferences.py tests/test_gui_pilatus_monitor_labels.py tests/test_gui_sum_reject.py tests/test_gui_workflows.py tests/test_guards_2dplot.py tests/test_gui_gid_background.py
git commit -m "The Pilatus frames drawn by pyqtgraph (#465): the movie, tiles and sum on views.image.ImagePanel; wheel/drag/box zoom, the readout below the view; pyqtgraph in requirements.txt

A movie step is one set_frame (6.7 ms median against 97 ms, offscreen); the colours are matplotlib's to the pixel.
Tests that read matplotlib objects of the frames now read the panel's state, assertion by assertion (Appendix A of
docs/superpowers/plans/2026-12-05-image-panel-and-dead-code.md); two are deleted, with their reasons there.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  Stage only the files you changed; drop any name from the list that the appendix left unchanged.

---

### Task 7: The matplotlib frame machinery out (#415's colour cache and blitting)

**Files:**
- Modify: `mainwindow.py`:
  - delete `pilColourCache`, `pilFrameColours`, `pilPrecolourSoon`, `pilPrecolour`, `PIL_COLOUR_BUDGET` and its
    comment (5768–5836);
  - line 10's import loses `frame_image, frame_colours`.
- Modify: `mplwidget.py`. Delete `frame_colours`, `FrameImage` and `frame_image` (839–899), and the blit
  machinery of `MplCanvas`:
  - `blit_enabled` and its comment (637–638);
  - `blit_artists`, `_lss_live`, `_lss_key`, `_lss_draw_blitted`, `_lss_after_draw`, `_lss_exact`,
    `_lss_style_blitted`, `blit_update` (733–831);
  - whatever `draw()` and `__init__` gained for them.

  `git show 86eea086 -- mplwidget.py` and `git show 183ae3a4 -- mplwidget.py` show exactly what those commits added.
  Take out their blitting and frame-colour parts only, and keep what else they changed (the tile labels).
  `mark_map` stays (plan 2).
- Modify: `docs/manual/01_window.md:272` (the `LSS_READER_BLIT` row) and `docs/manual/14_troubleshooting.md:63`:
  delete the variable. `docs/MANUAL_NOTES.md:1684` stays: it is history, but add "(removed in #465: the frames
  are drawn by pyqtgraph)".
- Test: none new. Task 6 rewrote the tests that read this machinery.

**Interfaces:**
- Consumes: Task 6.
- Produces: nothing new. `MplCanvas.draw` is as before #415 for every other plot.

- [ ] **Step 1: Delete the code** listed under **Files**.
- [ ] **Step 2: Check that nothing else uses it.**

  Run: `grep -rn "blit_artists\|blit_update\|_lss_bg\|FrameImage\|frame_image\|frame_colours\|pilColourCache\|pilPrecolour\|PIL_COLOUR_BUDGET\|LSS_READER_BLIT" --include=*.py --include=*.md . | grep -v "^./build\|^./dist\|docs/superpowers\|MANUAL_NOTES"`
  Expected: no output.

- [ ] **Step 3: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_movie.py tests/test_gui_pilatus_view.py tests/test_gui_plot_options.py tests/test_gui_draw_hidden.py tests/test_gui_display.py tests/test_gui_map_preferences.py -q -n 4`
  Expected: all pass.

- [ ] **Step 4: Commit, then push Tasks 5–7 together** (protocol; after "v2.1.0 tagged"). In the DM, say
  "pyqtgraph is a runtime requirement from this push".

```bash
git add mainwindow.py mplwidget.py docs/manual/01_window.md docs/manual/14_troubleshooting.md docs/MANUAL_NOTES.md
git commit -m "The matplotlib frame machinery out (#465): #415's frame colour cache and movie blitting, FrameImage; LSS_READER_BLIT is gone

Not needed at a few ms a step with pyqtgraph. The tests that guarded them now guard what they protected: a step
changes only the frame, and its colours equal a whole redraw's.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Save image…

**Files:**
- Modify: `mainwindow.py`: `initPilDisplay` (the button), and a new `pilSaveImage` next to `pilFitAll`
- Modify: `docs/OUTPUT_DECISIONS.md` (one row)
- Test: `tests/test_gui_pilatus_view.py` (extend)

**Interfaces:**
- Consumes: `views.image_save.save_image`, `ImagePanel.state()`.
- Produces: `self.ui.pilSaveImagePushButton`, `pilSaveImage()`, and `PIL_SAVE_DPI = 150`.

- [ ] **Step 1: Write the failing test** (append to `tests/test_gui_pilatus_view.py`):

```python
def test_save_image_writes_the_frames_shown(loaded, qapp, recorder, tmp_path):
    w = loaded
    _frames(w, qapp)
    recorder.save_name = str(tmp_path / 'frames.png')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'frames.png').stat().st_size > 1000
    recorder.save_name = ''
    w.ui.pilSaveImagePushButton.click()                      # cancelled: nothing written, nothing said
    assert not recorder.failures
```

- [ ] **Step 2: Run it to verify it fails**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py -q -k save_image`
  Expected: FAIL with `AttributeError: … 'pilSaveImagePushButton'`.

- [ ] **Step 3: Implement.** Add `('pilSaveImagePushButton','Save image…',self.pilSaveImage,'…')` as the third
  entry of the Home / Fit all loop in `initPilDisplay`. Its tooltip: `'Save the frames shown as a picture (PNG,
  PDF or SVG): the same frames, colour scale, zoom, titles and boxes, drawn by matplotlib at %d dpi. On the GID map
  and GISAXS views, the toolbar\'s Save does it' % self.PIL_SAVE_DPI`. Then:

```python
    PIL_SAVE_DPI=150

    def pilSaveImage(self,*args):
        """Save image… (#465): the frames shown, as the panel shows them, in a file drawn by matplotlib
        (views.image_save). The GID map and GISAXS views are saved with their toolbar's Save."""
        if not self.pilFramesShown():
            self.ui.pilMplWidget.toolbar.save_figure()
            return
        name=str(QFileDialog.getSaveFileName(self,'Save the frames shown',self.directory,
                                             'PNG (*.png);;PDF (*.pdf);;SVG (*.svg)')[0])
        if not name:
            return
        from views import image_save
        try:
            image_save.save_image(self.pilFrames.state(),name,dpi=self.PIL_SAVE_DPI)
        except (OSError,ValueError) as e:
            self.notify('The image was not saved: %s' % e)
            return
        self.saveNotice('Saved %s' % name)
```

  (`saveNotice` exists. If its signature differs, use `self.notify('Saved %s' % name, level='info')`.)
  `docs/OUTPUT_DECISIONS.md` gets one row in its table's format:

  | Setting | Default | Effect on output | Rationale | Evidence | Where (code; test) | Since |
  |---|---|---|---|---|---|---|
  | Save image… (Pilatus frames) | 150 dpi, matplotlib, nearest pixels | the picture file only; no data file | screens are pyqtgraph, files stay matplotlib (house style) | O 2026-12-05 (#465) | `views/image_save.py`, `MainWindow.pilSaveImage`; `test_gui_pilatus_view.py` | 2026-12-06 |

- [ ] **Step 4: Run the tests.**

  Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_gui_pilatus_view.py -q`
  Expected: all pass.

- [ ] **Step 5: Commit.**

```bash
git add mainwindow.py docs/OUTPUT_DECISIONS.md tests/test_gui_pilatus_view.py
git commit -m "Save image… below the Pilatus view (#465): the frames shown, drawn by matplotlib at 150 dpi

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: The trail, and the report to the owner

**Files:**
- Modify: `docs/MANUAL_NOTES.md`: a new section at the end, in the file's style
- Modify: `docs/gui/image_display.md`: where it describes the matplotlib frame drawing, the toolbar's zoom modes or
  the #415 blitting, say what replaced them
- Create: `docs/notes/2026-12-06-image-panel.md`: the measurements of this plan (one note, rule 5)

- [ ] **Step 1: MANUAL_NOTES section** "The Pilatus frames are drawn by pyqtgraph (#465)". Cover:
  - what changed for the user: wheel zoom, drag pan, right-drag box zoom (Home returns to the last box), the
    readout below the view, Save image…, and the toolbar's Zoom/Pan modes gone from the frames;
  - what did not change: the colours (equal to matplotlib's pixel for pixel), the scales, the limits, the 6-tile
    limit, the sampling, the sticky zoom and the kept settings;
  - speed: 6.7 ms a step against 97 ms;
  - the GID map and GISAXS: still matplotlib, until plan 2.
- [ ] **Step 2: image_display.md:** the edits named above.
- [ ] **Step 3: the note**, with:
  - the colour-parity table (8 cases, 0 pixels apart);
  - the step times;
  - how they were measured (offscreen, a 3015 × 688 panel, 195 × 487 synthetic frames, `set_frame` + viewport
    repaint, 60 steps).
- [ ] **Step 4: Commit and push** (protocol).

```bash
git add docs/MANUAL_NOTES.md docs/gui/image_display.md docs/notes/2026-12-06-image-panel.md
git commit -m "Trail for the pyqtgraph frames (#465): MANUAL_NOTES, image_display.md, the measurements

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 5: Report on #465.** Give:
  - what landed;
  - the screenshot of Task 6 Step 7;
  - the two numbers (colour parity, step time);
  - what plan 2 does next.

  Ask the owner, as one multiple-choice menu:
  - try the frames on their PC (fine / a problem);
  - should the Pilatus tab's Plot options (fonts, tick direction, grid) reach the frames' panel? (no, as now / yes,
    in plan 2).

  Say that the GID patched result's new layout comes to them before it is built.

---

## Appendix A: old assertions and their new form (rule 1)

The table below was made by a read-only agent from the test files as of 2026-12-05 (line numbers are theirs), then
checked against the prototype. Where a row names a gap (G1 … G10), **A.0 says how the gap is closed. A.0 wins over
the row's note.**

### A.0 The gaps, closed

| Gap | Closed by | In a rewritten test |
|---|---|---|
| G1 a user's zoom | `ImagePanel.user_zoom(r, how='box' or 'drag', k=0)`: the window's `pilViewMoved` remembers it, makes a box the Home view, moves the other tiles, and saves at once. There is no release step: `pilViewReleased` is gone | `def _zoom(w, x, y, box=True): w.pilFrames.user_zoom((tuple(x), tuple(y)), 'box' if box else 'drag')`. The old movie tests' `ax.set_xlim(...)` zooms become `P.user_zoom(..., 'drag')` |
| G2 tile identity | `ImagePanel.viewbox(k)`, kept while the number of tiles stays (Task 3 tests it) | `vb0 = P.viewbox(0)` … `P.viewbox(0) is vb0` |
| G3 the colours a scale gives | no LUT field. The reference is matplotlib's own colours, made without the panel's code: `panelpix.mpl_colours(data, log, vmin, vmax, cmap)`. The panel equals them exactly (Task 3) | `mapped = lambda sc, data: panelpix.mpl_colours(data, sc['log'], sc['vmin'], sc['vmax'], sc['cmap'])` |
| G4 tick labels | `state()['frames'][k]['ticklabels'] == (x shown, y shown)` (Task 3 tests it) | as the table writes it |
| G5 the cue's tooltip | `w.ui.pilFramesPanel.toolTip()` (Task 6's `pilUpdateImages`) | as the table writes it |
| G6 pyqtgraph's own view controls | off: no menu, no auto-range button. Fit all is the window's button. On the GID map / GISAXS page, matplotlib's house icon still calls `pilFitAll`, which fits that page (`pilGenericFit`) | lines 110–112 become `assert not P.viewbox(0).menuEnabled() and P._tiles[0].plot.buttonsHidden`, then `w.ui.pilFitAllPushButton.click(); assert vr(P) == pytest.approx(full) and w.pilDisplay['zoom'] is None` |
| G7 a saved figure of the movie | Task 6 rewrites the test with `views.image_save` directly; Task 8 adds the button's own test | `w.pilMovieShowFrame(2); before = P.state(); fig = image_save.figure_for(before); ax = [a for a in fig.axes if a.images][0]`, then: the title is `'S# 1 pt 2'`; `np.array_equal(ax.images[0].get_array(), before['frames'][0]['data'])`; `len(ax.patches) == len(before['frames'][0]['boxes'])`; `image_save.save_image(before, str(tmp_path / 'f.png'), dpi=40)` writes a file; `panelpix.same(P.state(), before)`. Then lines 288–289 as the table writes them |
| G8 an empty panel | one tile, `state()['frames'][0]['data'] is None`; `interpolation` is always given (Task 3 tests it) | `test_gui_map_preferences` 46–47: `assert w.pilFrames.state()['interpolation'] == display.INTERPOLATION` |
| G9 not coloured while hidden | pyqtgraph colours an image at paint, and the panel never calls `render` itself, except in `colours()`, which tests call (Task 3: `test_nothing_is_coloured_until_the_panel_is_painted`) | the `renders` fixture as the table writes it. Call `colours()` only after the render assertions |
| G10 Plot options | they do not reach the frames' panel (intended change 5); the owner is asked in Task 9 | delete lines 255–265 as the table says |

Also:
- **Helpers:** `same(a, b)` and `flat_points(panel, k, n=3)` are in `tests/panelpix.py` (Task 3). `POINTS` in the table
  is `panelpix.flat_points(P, 0)`.
- **Screen grabs in window tests:** call `w.resize(1600, 1000); qapp.processEvents()` first. The `window` fixture
  shrinks the window to its minimum size, where a data pixel may be smaller than a screen pixel.
- **The name:** the extent record on the window is `w.pilExt` (a `display.FrameExtent`), not `w.pilExtent`.
- **Values on a log scale:** values ≤ 0 are drawn in the lowest colour (`display.colour_frame` sets them to −inf,
  MEASURED), and `state()['frames'][k]['data']` and `value_at` keep the linear values given.

Read only, from `wt-gui` as of 2026-12-05 (`tests/` and `mainwindow.py`/`mplwidget.py` for what each test protects).
Line numbers are the current files'. Scope correction from the coordinator applied: **`w.imageMin`, `w.imageMax`,
`w.Zdata`, `w.extent`, `w.pilCmap` stay in this plan** (they go with the GID map later), so assertions on them are
marked *unchanged*. `pilSaturationCue(frames) -> (rgba or None, note)`, `w.pilSaturated` stays, and the frame's
ROI outlines come from `w.pilRoiBoxes(roi, extent, shape) -> [{'rect','role','dashed'}]`.

### Shared helpers used in the "new" column

```python
P = w.pilFrames                      # views.image.ImagePanel (== w.ui.pilFramesPanel)
st = P.state(); sc = st['scale']; f0 = st['frames'][0]

def vr(P, k=0):                      # flat (x0, x1, y0, y1): pytest.approx refuses nested tuples
    return tuple(np.ravel(P.view_range(k)))

def rc(f, x, y):                     # (row, col) under data point (x, y); origin lower, as pilCoordFormatter (5902)
    e, (H, W) = f['extent'], f['data'].shape
    return int((y - e[2]) * H / (e[3] - e[2])), int((x - e[0]) * W / (e[1] - e[0]))

def same(a, b):                      # state dicts hold ndarrays (== raises): compare recursively, arrays exactly
    ...

mapped = lambda sc, data: panelpix.mpl_colours(data, sc['log'], sc['vmin'], sc['vmax'], sc['cmap'])   # A.0, G3

POINTS = panelpix.flat_points(P, 0)  # A.0: after w.resize(1600, 1000)
grabs = lambda: [panelpix.grab_rgb(P, 0, x, y) for x, y in POINTS]

full = []; real = w.pilDrawFrames    # the whole-redraw spy, as test_gui_pilatus_scale.py 62-63 already does
monkeypatch.setattr(w, 'pilDrawFrames', lambda *a: (full.append(1), real(*a))[1])
```

`G1`...`G10` refer to the "API gaps" list at the end.

---

### tests/test_gui_movie.py — 14 tests (11 touch the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| helper `_image_axes` | 67-68 | `[ax for ax in w.ui.pilMplWidget.canvas.fig.axes if ax.images]` | the frames on show, one entry per tile | `w.pilFrames` (count `P.tiles()`, per tile `P.state()['frames']`) | where "on the canvas" mattered, also `w.ui.pilStack.currentWidget() is w.ui.pilFramesPanel` |
| helper `_key` | 71-74 | `canvas = w.ui.pilMplWidget.canvas ... qapp.sendEvent(canvas, ev)` | Q7 keys reach the movie | `qapp.sendEvent(w.pilFrames.glw, ev)` | event filter moves to `panel.glw` (brief); glw needs `Qt.StrongFocus` as the canvas had (mainwindow 6180) |
| test_three_or_more_frames_play_as_a_movie | 81 | `w.pilMode == 'movie' and len(_image_axes(w)) == 1` | >= 3 frames: one large frame | `w.pilMode == 'movie' and P.tiles() == 1 and w.ui.pilStack.currentWidget() is w.ui.pilFramesPanel` | page check keeps "on the canvas shown" |
| test_three_or_more_frames_play_as_a_movie | 84 | `_image_axes(w)[0].get_title() == 'S# 1 pt 0'` | frame named by scan and point | `P.state()['frames'][0]['title'] == 'S# 1 pt 0'` | |
| test_frames_advance_without_changing_zoom_map_or_scale | 101-103 | `ax = _image_axes(w)[0]; ax.set_xlim(50.0, 130.0); ax.set_ylim(70.0, 150.0)  # the user's zoom` | a user's zoom before the steps | `P.set_view_range(((50.0, 130.0), (70.0, 150.0)))` | must count as the user's zoom (remembered in `pilDisplay['zoom']`, as `xlim_changed` -> `pilLimitsChanged` did), else a step's zoom re-apply resets it: **G1** |
| same | 104-105, 111 | `im = ax.images[0]; norm, cmap = im.norm, im.cmap` ... `im.norm is norm and im.cmap is cmap` | one scale and map for the whole movie (Q-IMG-4) | before loop `sc0 = P.state()['scale']; cm0 = w.pilCmap`; each step `P.state()['scale'] == sc0 and w.pilCmap is cm0` | `scale` holds only floats/str/bool/tuples, so `==` works; covers vmin, vmax, log, cmap, unit, levels. `w.pilCmap` stays (scope note) |
| same | 109 | `_image_axes(w)[0] is ax and ax.images[0] is im` | a step redraws in place (no new tile) | `P.tiles() == 1 and P.viewbox(0) is vb0` (vb0 taken before the loop) | identity needs **G2**; without it only `tiles()==1` is left (weaker) |
| same | 110 | `ax.get_xlim() == approx((50,130)) and ax.get_ylim() == approx((70,150))` | the zoom survives every step | `vr(P) == pytest.approx((50.0, 130.0, 70.0, 150.0))` | |
| same | 112 | `ax.get_title() == 'S# 1 pt %d' % k` | title follows the frame | `P.state()['frames'][0]['title'] == 'S# 1 pt %d' % k` | |
| test_keys_q7 | 124-133 | `_key(w, qapp, Qt.Key_Space)` ... | Q7 keys | calls unchanged; `_key` as above | |
| test_keys_q7 | 134 | `_image_axes(w)[0].get_title() == 'S# 1 pt 0'` | held at the first frame | `P.state()['frames'][0]['title'] == 'S# 1 pt 0'` | |
| test_tiles_instead_of_the_movie | 163-165 | `axs = _image_axes(w)` ... `len(axs) == 4`; `[ax.get_title() for ax in axs] == ['S# 1 pt %d' % p for p in display.sample(9, 4)]` | tiles4: 4 frames sampled first to last | `st = P.state(); st['tiles'] == 4 and [f['title'] for f in st['frames']] == ['S# 1 pt %d' % p for p in display.sample(9, 4)]` | tile order must stay row-major from top-left (old `add_subplot(rows, cols, k+1)`) |
| same | 166 | `'4 of 9 shown (sampled)' in w.ui.pilMplWidget.canvas.fig._suptitle.get_text()` | the sampled-tiles note in the figure title | `'4 of 9 shown (sampled)' in P.state()['title']` | |
| same | 170 | `w.pilMode == 'movie' and len(_image_axes(w)) == 1` | back to the movie | `w.pilMode == 'movie' and P.tiles() == 1` | |
| fixture `full_draws` | 194-204 | spy on `mplwidget.FigureCanvas.draw` | counts whole draws of the frames canvas | the `pilDrawFrames` spy (`full`, preamble) | removed machinery (blitting); keeps "a step is not a whole redraw". `import mplwidget`, `io` may go unused |
| helper `_paused_movie` | 207-217 | `c = w.ui.pilMplWidget.canvas; c.draw(); c.draw(); return c` | a settled, paused movie | `_all_of_scan_1(w, qapp); w.pilMoviePlay(False); [qapp.processEvents() for _ in range(3)]; return w.pilFrames` | the two settling draws were for matplotlib's constrained layout: dropped |
| helper `_pixels` | 220-221 | `np.array(c.buffer_rgba(), copy=True)` | the picture | `P.colours(0)` (per data pixel) and `grabs()` (the screen) | |
| test_a_step_redraws_only_the_frame_with_a_full_draws_pixels | 228-232 | steps 1..3; `[d for d in full_draws if d is c] == []  # blitted: no full draw` | a step redraws only what changes with the frame (#415) | `before = P.state(); vb0 = P.viewbox(0)`; steps; `full == []`; `st = P.state()`; `all(st[k] == before[k] for k in ('tiles', 'title', 'aspect', 'interpolation', 'scale'))`; `fb, fa = before['frames'][0], st['frames'][0]`; `(fa['extent'], fa['view'], fa['xlabel'], fa['ylabel']) == (fb['extent'], fb['view'], fb['xlabel'], fb['ylabel'])`; `P.viewbox(0) is vb0` (**G2**) | brief's replacement: a step changes only tile 0's data, title, boxes, overlay, note; scale and view unchanged. Test gains `monkeypatch` |
| same | 233-235 | `ax.get_title() == 'S# 1 pt 3'`; `np.array_equal(np.asarray(ax.images[0].get_array()), w.pilDisplayData(frames)[frames[3]])` | the step shows frame 3's own values | `f0 = P.state()['frames'][0]; f0['title'] == 'S# 1 pt 3' and np.array_equal(f0['data'], w.pilDisplayData(frames)[frames[3]])` | |
| same | 236-238 | `blitted = _pixels(c); c.draw(); np.array_equal(blitted, _pixels(c))` | a step's picture is a full draw's | `stepped, seen = P.colours(0), grabs(); real(); qapp.processEvents(); np.array_equal(stepped, P.colours(0)) and grabs() == seen` | `real` = unspied `pilDrawFrames`; `pilMovieIndex` stays 3 through it (`display.step(k, 0, n)`, 5599) |
| test_a_step_after_anything_else_changed_is_drawn_whole | 249-254 | `ax.set_xlim(20.0, 120.0); w.pilMovieShowFrame(1); [d for d in full_draws if d is c] == [c]; whole = _pixels(c); c.draw(); np.array_equal(whole, _pixels(c))` | a step after a zoom is right (and keeps the zoom) | `P.set_view_range(((20.0, 120.0), P.view_range(0)[1])); w.pilMovieShowFrame(1); assert vr(P)[:2] == approx((20.0, 120.0)); c1, g1 = P.colours(0), grabs(); w.pilDrawFrames(); qapp.processEvents(); assert np.array_equal(c1, P.colours(0)) and grabs() == g1 and vr(P)[:2] == approx((20.0, 120.0))` | removed machinery (blit fallback): "drawn whole" has no meaning without blitting; the picture and the kept zoom stay. User zoom: **G1** |
| same | 255-265 | `ax.tick_params(which='both', direction='in')` ... `== [c]`; out again `== []  # blitted` | blitting falls back to a full draw when ticks point in over the frame | — | **delete** this half (see deletions) unless the Pilatus tab's Plot options reach the panel (**G10**) |
| test_a_saved_figure_of_the_movie_is_unchanged | 277-287 | `c.figure.savefig(buf, format='png')`; `arts = list(c._lss_blit); all(a.get_animated() for a in arts)`; `c.blit_artists([])`; `np.array_equal(blitting, plain)` | a saved figure of the movie has the frame, its title and boxes | as A.0 G7 writes it (`image_save.figure_for(P.state())`, then `save_image`) | removed machinery (`_lss_blit`, animated artists). G7 is closed in A.0; the save check stays |
| same | 288-289 | `w.pilMovieShowFrame(3); _image_axes(w)[0].get_title() == 'S# 1 pt 3'` | the screen goes on after a save | `w.pilMovieShowFrame(3); P.state()['frames'][0]['title'] == 'S# 1 pt 3'` | |
| helpers `_from_values`, `_coloured` | 293-310 | `im._lss_colours`, `w.pilColourCache()['frames']` | colours worked out ahead; idle colouring | — | removed machinery; their checks are replaced in the rows below |
| test_a_movie_frame_is_drawn_from_colours_worked_out_beforehand | 321-322, 325 | `cache = _coloured(w, qapp); sorted(cache['frames']) == sorted(frames)`; `im._lss_colours is cache['frames'][frames[2]]` | each frame coloured once, ahead of its step (speed) | — | removed machinery (no cache: pyqtgraph colours at render). The speed is a `-m bench` matter, not an assertion |
| same | 326, 331 | `np.array_equal(im._lss_colours, im.to_rgba(im.get_array(), bytes=True))`; `np.array_equal(_pixels(c), _from_values(c, im)), log` | a step's frame has the colours its values give, log and linear | for `log` in (on, off): `w.ui.pilLogIntCheckBox.setChecked(log); w.pilMovieShowFrame(2); st = P.state(); sc, f0 = st['scale'], st['frames'][0]`; `sc['log'] == log`; `sc['levels'] == approx((np.log10(sc['vmin']), np.log10(sc['vmax'])) if log else (sc['vmin'], sc['vmax']))`; `np.array_equal(P.colours(0), mapped(sc, f0['data']))` (**G3**); `stepped = P.colours(0); w.pilDrawFrames(); np.array_equal(stepped, P.colours(0))` | the full-draw equality is the brief's replacement; `mapped` keeps "the colours the values give" |
| same | 327 | `np.array_equal(np.asarray(im.get_array()), w.pilDisplayData(frames)[frames[2]])  # values kept` | values kept (the readout reads them) | `np.array_equal(f0['data'], w.pilDisplayData(frames)[frames[2]])` and, at POINTS, `P.value_at(0, x, y) == f0['data'][rc(f0, x, y)]` | on log the panel gives log10 to pyqtgraph; `data` and `value_at` must stay the linear values |
| same | 328 | `im._lss_current() is not None  # made with the norm and map in use` | colours made with the scale in use | covered by the `mapped(sc, ...)` check above | |
| same | 332-337 | white colours -> white frame: `not np.array_equal(white, _from_values(c, im))` | the draw uses the colours (not a dead copy) | `all(panelpix.grab_rgb(P, 0, x, y) == tuple(P.colours(0)[rc(f0, x, y)]) for x, y in POINTS)` | replacement: what `colours()` reports is what the screen shows, which makes the `colours()` checks checks of the screen |
| test_a_new_colour_scale_recolours_the_frames | 347-354 | `im = ...; before = w.pilColourCache()['key']`; slider moved with signals blocked; `w.pilSlidersLive()`; `im._lss_colours is not None and im._lss_current() is None` | a live slider recolours the frame at once | `old = P.colours(0); sc0 = P.state()['scale']`; slider as before; `w.pilSlidersLive(); vmin, vmax = w.pilSliderValues(); st = P.state(); sc = st['scale']`; `(sc['vmin'], sc['vmax']) == approx((vmin, vmax)) and sc['levels'] != sc0['levels']`; `np.array_equal(P.colours(0), mapped(sc, st['frames'][0]['data']))` (**G3**); `not np.array_equal(P.colours(0), old)` | removed machinery (cache key) |
| same | 355-360 | `w.pilMovieShowFrame(3)`; key changed; colours == `to_rgba`; pixels == from values | the next step uses the new limits | `w.pilMovieShowFrame(3); st = P.state(); (st['scale']['vmin'], st['scale']['vmax']) == approx((vmin, vmax)); np.array_equal(P.colours(0), mapped(st['scale'], st['frames'][0]['data']))` | as coded: a step keeps the live limits (the norm was changed in place, 6034); a full draw would take the kept or auto ones |
| same | 361 | `len(_coloured(w, qapp)['frames']) == len(w.selectedPilFramesNums)` | the idle colouring finishes with the new limits | — | removed with the cache (nothing left to finish); covered by the step check |
| test_frame_colours_kept_within_their_budget | 368-377 | `w.PIL_COLOUR_BUDGET = one; w._pilColours = None; w.pilPrecolour(); ...` | the kept colours stay within a memory budget | — | **delete** (see deletions) |
| test_tiles_label_the_outer_tiles | 387-394 | `axs = _image_axes(w); len(axs) == 4`; `shown(ax) = (xlabel, ylabel, x tick label visible, y tick label visible)`; `== [('', 'Pixel Y', False, True), ('', '', False, False), ('Pixel X', 'Pixel Y', True, True), ('Pixel X', '', True, False)]` | shared-axes labelling of same-range tiles | `st = P.state(); st['tiles'] == 4 and [(f['xlabel'], f['ylabel']) + tuple(f['ticklabels']) for f in st['frames']] == [...]` | the name half works with the API; tick-label visibility needs **G4** |
| same | 397-398 | `len({tuple(ax.get_ylim()) for ax in axs}) > 1` | Q: each frame its own range | `len({tuple(np.round(P.view_range(k)[1], 9)) for k in range(P.tiles())}) > 1` | |
| same | 399-400 | `[shown(ax)[2:] for ax in axs] == [(True, True)] * 4`; `[bool(shown(ax)[0]) for ax in axs] == [False, False, True, True]` | different ranges keep every tick label; names still outer only | `[tuple(f['ticklabels']) for f in st['frames']] == [(True, True)] * 4` (**G4**); `[bool(f['xlabel']) for f in st['frames']] == [False, False, True, True]` | |

Not touching frames (unchanged): test_the_movie_waits_for_its_tab, test_end_loop_slider_and_speed,
test_movie_button_leaves_the_axes_and_does_not_block; the `_ticks_by_hand` fixture.

### tests/test_gui_display.py — 9 tests (9 touch the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| helper `_images` | 22-23 | `[ax for ax in w.ui.pilMplWidget.canvas.fig.axes if ax.images]` | the frames on show | `w.pilFrames` | |
| helper `_zoom` | 32-40 | `tb.mode = _Mode.ZOOM if box else _Mode.PAN; ax.set_xlim(x); ax.set_ylim(y); tb.mode = _Mode.NONE; w.pilViewReleased(None)` | a user's zoom box (becomes Home) or pan, then the release (prefs saved) | **G1**: a user-zoom entry that says box or pan and runs the window's handler + the release save | `pilLimitsChanged` read the toolbar mode (`'zoom rect'`, 5952) for Home. Imports `_Mode`, `LogNorm`, `Normalize` go |
| test_defaults_viridis_nearest_and_log_by_kind | 49-50 | `im.get_interpolation() == 'nearest'  # Q-IMG-8` | pixels are data | `st = P.state(); st['interpolation'] == 'nearest'` | |
| same | 53 | `isinstance(im.norm, LogNorm) and im.norm.vmin > 0` | log by default on reflectivity, bottom above 0 | `sc['log'] and sc['vmin'] > 0 and sc['levels'] == approx((np.log10(sc['vmin']), np.log10(sc['vmax'])))` | the levels part: what pyqtgraph got is finite log10 |
| same | 54 | `_images(w)[0].get_title() == 'S# 1 pt 0'` | point number, not list row | `f0['title'] == 'S# 1 pt 0'` | |
| same | 55 | `w.pilView['cbar'].ax.get_ylabel() == display.units()` | colour bar says what is shown | `sc['unit'] == display.units()` | add `sc['cmap'] == 'viridis'` (the drawn map, not only the combo) |
| test_limits_are_robust_and_shared_by_the_selection | 68-70 | `norms = [ax.images[0].norm for ax in _images(w)]`; `len(norms) == 2 and all(n is norms[0] for n in norms)`; `(norms[0].vmin, norms[0].vmax) == approx((lo, hi))` | Q8 robust limits; one norm for every tile (Q-IMG-4) | `st = P.state(); st['tiles'] == 2 and (sc['vmin'], sc['vmax']) == approx((lo, hi))`; `all(np.array_equal(P.colours(k), mapped(sc, st['frames'][k]['data'])) for k in range(2))` | the panel-level `scale` alone cannot show that both tiles use it; `colours(k)` comes from tile k's own LUT and levels, so the `mapped` check does (**G3**) |
| same | 72 | `w.imageMax == pytest.approx(max(f.max() for f in frames))` | sliders' end, per Monc | unchanged | `imageMax` stays (scope note) |
| test_zoom_survives_redraws_scans_and_settings | 79-80 | `ax = _images(w)[0]; _zoom(w, (60.0, 120.0), (80.0, 140.0))` | | `vb0 = P.viewbox(0)` (**G2**); `_zoom(...)` (**G1**) | |
| same | 83, 86 | `_images(w)[0] is ax  # the settings redraw in place` | log, colour map and another frame redraw in place | `P.viewbox(0) is vb0` (**G2**) and `vr(P) == approx((60.0, 120.0, 80.0, 140.0))` | without G2 only the zoom half is left |
| same | 91-92 | `ax2 = _images(w)[0]; ax2.get_xlim() == approx((60.0, 120.0)) and ax2.get_ylim() == approx((80.0, 140.0))` | the zoom goes along to another scan | `vr(P) == approx((60.0, 120.0, 80.0, 140.0))` | |
| same | 95 | `isinstance(ax2.images[0].norm, Normalize) and not isinstance(..., LogNorm)` | linear kept for reflectivity | `not sc['log'] and sc['levels'] == approx((sc['vmin'], sc['vmax']))` | add `sc['cmap'] == 'jet'` |
| test_home_and_fit_all | 102-103 | `ax = _images(w)[0]; full = ax.get_xlim() + ax.get_ylim()` | the whole-frame view | `full = vr(P)` | `fit_all` must use padding 0 so the view is the extent |
| same | 104-109 | zoom box, pan; Fit all `== full`; Home `== zoom box` | Fit all: whole frame; Home: the last zoom box, not the pan | `_zoom(w, (60.0, 120.0), (80.0, 140.0))`; `_zoom(w, (70.0, 130.0), (90.0, 150.0), box=False)` (**G1**); `w.ui.pilFitAllPushButton.click(); vr(P) == approx(full)`; `w.ui.pilHomePushButton.click(); vr(P) == approx((60.0, 120.0, 80.0, 140.0))` | buttons now in `pilViewHost`'s bottom row |
| same | 110-112 | `home = [a for a in w.ui.pilMplWidget.toolbar.actions() if a.text() == 'Home'][0]; home.trigger()` -> `== full` | the widget's own reset-view control is Fit all, never a stale view | pyqtgraph's own controls (auto-range "A" button, ViewBox menu "View All"): either hidden/disabled (checked through `P.viewbox(0)`) or wired to `pilFitAll` -> `vr(P) == approx(full) and w.pilDisplay['zoom'] is None` | **G6** (+ G2 for access). The matplotlib house icon stays on the GID page's toolbar (pilGenericFit) |
| same | 113-114 | tooltips of Home, Fit all, Auto scale | rule 9 | unchanged | |
| test_zoom_follows_a_change_of_axes | 122-127 | `_zoom(...)`; Q: `ax.get_ylim()[1] < 1.0`; Pixels: `ax.get_xlim() == approx((60.0, 120.0)) and ax.get_ylim() == approx((80.0, 140.0))` | the zoom stays on the same pixels across Axes | `_zoom(...)` (**G1**); `P.view_range(0)[1][1] < 1.0`; `vr(P) == approx((60.0, 120.0, 80.0, 140.0))` | |
| test_typed_limits_stick_until_auto_scale | 137-138 | `norm.vmax == approx(5e-3) and 0 < norm.vmin < norm.vmax  # never log10 of -2 (NaN)` | typed limits used; a negative Min made safe | `sc = P.state()['scale']; sc['vmax'] == approx(5e-3) and 0 < sc['vmin'] < sc['vmax'] and np.all(np.isfinite(sc['levels']))` | the levels check is the NaN guard itself |
| same | 140 | `_images(w)[0].images[0].norm.vmax == approx(5e-3)` | kept for the next frame | `P.state()['scale']['vmax'] == approx(5e-3)` | |
| same | 142 | `... .norm.vmax != approx(5e-3)` | Auto scale forgets them | `P.state()['scale']['vmax'] != approx(5e-3)` | |
| test_sliders_run_from_the_smallest_to_the_largest_value | 153, 156 | `float(w.ui.pilMaxLineEdit.text()) == approx(w.imageMax, rel=1e-5)`; `... approx(w.imageMin, rel=1e-5)` | slider ends = smallest/largest value | unchanged | `imageMin/imageMax` stay |
| test_select_all_never_draws_more_than_six_tiles | 166-168 | `axs = _images(w); len(axs) == 6; [ax.get_title() for ax in axs] == [...]` | <= 6 tiles, sampled | `st = P.state(); st['tiles'] == 6 and [f['title'] for f in st['frames']] == ['S# 1 pt %d' % p for p in display.sample(9, 6)]` | |
| same | 169-171 | `title = w.ui.pilMplWidget.canvas.fig._suptitle.get_text()`; `'6 of 9 shown (sampled)' in title`; `title.startswith('sample   S# 1') and os.sep not in title` | figure title: file name not path, scans, sampled note | `title = st['title']`; the same two asserts | |
| test_kept_between_sessions_and_reset_by_another_spec_file | 182 | `_zoom(w, (60.0, 120.0), (80.0, 140.0))` | the zoom is saved (line 185 reads the prefs file) | `_zoom(...)` via **G1**, which must reach `pilSaveDisplay` | |
| same | 193-194 | `ax = _images(w2)[0]; ax.get_xlim() == approx((60.0, 120.0))` | same file next session: zoom kept | `w2.pilFrames.view_range(0)[0] == approx((60.0, 120.0))` | one level of nesting: approx accepts it |
| same | 200-201 | `ax.get_xlim() == approx(tuple(ax.images[0].get_extent()[:2]))` | another file: zoom reset to the whole frame | `f0 = w2.pilFrames.state()['frames'][0]; w2.pilFrames.view_range(0)[0] == approx(f0['extent'][:2])` | |

### tests/test_gui_pilatus_scale.py — 4 tests (4 touch the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_the_default_top_is_about_100x_higher_on_a_bright_spot | 32-33 | `norm = w.pilView['images'][0].norm; norm.vmax == approx(new) and new >= 100 * old` | #300 top at the 99.999th percentile | `w.pilFrames.state()['scale']['vmax'] == approx(new) and new >= 100 * old` | |
| test_view_and_colour_buttons_are_apart_and_full_scale_spans_the_frames | 41, 45-47 | `tb = w.ui.pilMplWidget.toolbar; in_toolbar = [tb.widgetForAction(a) for a in tb.actions()]`; Home and Fit all `in in_toolbar`; Auto scale `not in` | view buttons with the view, apart from the colour scale's (#300) | `host = w.ui.pilViewHost; host.isAncestorOf(w.ui.pilHomePushButton) and host.isAncestorOf(w.ui.pilFitAllPushButton)`; `not host.isAncestorOf(w.ui.pilAutoScalePushButton) and not host.isAncestorOf(w.ui.pilFullScalePushButton)`; `row.indexOf(w.ui.pilHomePushButton) < 0`; `w.ui.pilHomePushButton not in [tb.widgetForAction(a) for a in tb.actions()]` | the last line checks the removal from the matplotlib toolbar (brief) |
| same | 49-50 | `norm = w.pilView['images'][0].norm; (norm.vmin, norm.vmax) == approx(display.safe_limits(w.imageMin, w.imageMax, True))` | Full scale spans the frames | `sc = w.pilFrames.state()['scale']; (sc['vmin'], sc['vmax']) == approx(display.safe_limits(w.imageMin, w.imageMax, True))` | `imageMin/imageMax` unchanged |
| same | 51 | `w.pilDisplay['limits'][w.pilKind] == approx([norm.vmin, norm.vmax])` | kept like typed limits | `... == approx([sc['vmin'], sc['vmax']])` | |
| test_the_sliders_redraw_live_and_keep_on_release | 69-70 | `norm = w.pilView['images'][0].norm; (norm.vmin, norm.vmax) == approx((vmin, vmax)) and full == []` | the image follows the drag, no whole redraw | `sc = w.pilFrames.state()['scale']; (sc['vmin'], sc['vmax']) == approx((vmin, vmax)) and sc['levels'] == approx((np.log10(vmin), np.log10(vmax)) if sc['log'] else (vmin, vmax)) and full == []` | levels: pyqtgraph was given them |
| same | 72 | `w.ui.pilMplWidget.canvas.fig.get_layout_engine() is not None` | the layout paused, not broken, while dragging | `vr(P) == view_before and P.tiles() == tiles_before` (taken before the drag) | removed machinery (constrained-layout pause); replacement: a drag changes only the colours |
| same | 76 | `type(w.ui.pilMplWidget.canvas.fig.get_layout_engine()).__name__ == 'ConstrainedLayoutEngine'` | after the release the figure is laid out as a full draw | `after, c = P.state(), P.colours(0); w.pilDrawFrames(); same(after, P.state()) and np.array_equal(c, P.colours(0))` | removed machinery (`pilResumeLayout`); replacement: release leaves the panel as a full draw would |
| test_pixel_labels_and_the_real_space_axes | 83-84 | `ax = w.pilView['axes'][0]; (ax.get_xlabel(), ax.get_ylabel()) == ('Pixel X', 'Pixel Y')` | #300 pixel labels | `f0 = w.pilFrames.state()['frames'][0]; (f0['xlabel'], f0['ylabel']) == ('Pixel X', 'Pixel Y')` | |
| same | 89-95 | `x0, x1, y0, y1 = w.pilView['images'][0].get_extent()` ... `'mm' in ax.get_xlabel() and 'mm' in ax.get_ylabel()` | real space: mm from the direct beam | `f0 = w.pilFrames.state()['frames'][0]; x0, x1, y0, y1 = f0['extent']`; same two extent asserts; `'mm' in f0['xlabel'] and 'mm' in f0['ylabel']` | optional cross-check `(w.pilExt.x0[0], w.pilExt.x1[0]) == approx((x0, x1))` |

### tests/test_saturation_cue.py — 6 tests (4 GUI tests touch the frames; 2 pure `display` tests unchanged)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_a_frame_above_the_limit_is_marked_and_explained | 49-52 | `sat = w.pilView['sats'][0]; sat.get_visible(); rgba = sat.get_array(); np.any(np.all(np.isclose(rgba, display.HARD_RGBA), axis=-1))` | red over the pixels above the hard limit | `f0 = w.pilFrames.state()['frames'][0]; sat = f0['saturated']; sat is not None and np.any(np.all(np.isclose(sat, display.HARD_RGBA), axis=-1))` | `saturated` must be the float RGBA of `display.saturation_rgba`, not a uint8 copy. Optional: `w.pilSaturationCue([i])[0]` equals it |
| same | 53-54 | `note = w.pilView['satnotes'][0]; note.get_visible() and 'absorber needed' in note.get_text()` | the note explains it | `'absorber needed' in f0['note']` | non-empty `note` = shown |
| same | 55 | `w.pilView['axes'][0].get_title() == 'S# 1 pt 0'` | the title stays the frame's name | `f0['title'] == 'S# 1 pt 0'` | |
| same | 56 | `'counts per second' in w.ui.pilMplWidget.toolTip()` | the cue explained in a tooltip over the frames (rule 9) | `'counts per second' in w.ui.pilFramesPanel.toolTip()` | **G5** (host widget unspecified) |
| test_a_frame_below_the_limits_has_no_cue | 69-70 | `not w.pilView['sats'][0].get_visible()`; `not w.pilView['satnotes'][0].get_visible()` | no cue below the limits | `f0 = w.pilFrames.state()['frames'][0]; f0['saturated'] is None and f0['note'] == ''` | |
| same | 71 | `w.ui.pilMplWidget.toolTip() == ''` | no tooltip without a cue | `w.ui.pilFramesPanel.toolTip() == ''` | **G5** |
| test_the_reduced_frame_is_unchanged_by_the_cue | 82, 85 | `shown = np.asarray(w.pilView['images'][0].get_array()).copy()` ... `np.array_equal(np.asarray(w.pilView['images'][0].get_array()), shown)` | display only: the drawn values unchanged | `shown = w.pilFrames.state()['frames'][0]['data'].copy()` ... `np.array_equal(w.pilFrames.state()['frames'][0]['data'], shown)` | |
| test_a_frame_with_a_camserver_header_gets_its_own_limits | 101-104 | `note = w.pilView['satnotes'][0]; note.get_visible(); text = note.get_text(); 'absorber needed' not in text and '> 1.5e5 cps' in text and ': red)' in text` | #389 per-frame limits in the note | `text = w.pilFrames.state()['frames'][0]['note']; text and 'absorber needed' not in text and '> 1.5e5 cps' in text and ': red)' in text` | |
| same | 105 | `'Count_cutoff' in w.ui.pilMplWidget.toolTip()` | the tooltip names the header limit | `'Count_cutoff' in w.ui.pilFramesPanel.toolTip()` | **G5** |

### tests/test_gui_roi_panel.py — 8 tests (3 touch the frame's outlines; 5 use the close-up's own canvases)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_the_pilatus_panel_follows_the_movie_with_ref_patchs_sums | 63-70 | `ax = w.pilView['axes'][0]; x0, x1, y0, y1 = ax.images[0].get_extent()`; `for (name, b), patch in zip(v['boxes'], w.pilView['rois'][0]): patch.get_visible() and patch.axes is ax; patch.get_x() == approx(x0 + b[2]*(x1-x0)/shape[1]); get_y ...; get_width ...` | R2: the boxes summed outlined on the frame, in its coordinates | `f0 = w.pilFrames.state()['frames'][0]; x0, x1, y0, y1 = f0['extent']; dx, dy = (x1 - x0) / shape[1], (y1 - y0) / shape[0]`; `len(f0['boxes']) == len(v['boxes'])`; for `(name, b), box in zip(v['boxes'], f0['boxes'])`: `box['role'] == ('signal' if name == 'signal' else 'bg') and not box['dashed']`; `bx, by, bw, bh = box['rect']`; `bx == approx(x0 + b[2]*dx) and by == approx(y0 + b[0]*dy) and bw == approx((b[3] - b[2])*dx) and bh == approx((b[1] - b[0])*dy)` | `boxes` lists visible ones only, so the length check keeps "every one visible"; tile 0's entry = `patch.axes is ax`; height added (same formula). `dashed` False: as coded the frame has no dashed boxes (the dashed ones are on the close-up). Optional: `f0['boxes'] == w.pilRoiBoxes(roi, f0['extent'], shape)` |
| test_typed_roi_fields_move_the_boxes_at_once | 115 | `w.pilRoi.view is None and not any(p.get_visible() for p in w.pilView['rois'][0])` | a bad field: no box outlined | `w.pilRoi.view is None and w.pilFrames.state()['frames'][0]['boxes'] == []` | |
| test_the_panel_is_hidden_for_frames_without_a_roi | 127 | `not any(p.get_visible() for p in w.pilView['rois'][0])` | GID kind: no outline | `w.pilFrames.state()['frames'][0]['boxes'] == []` | |
| same | 135 | same | Sum All: no outline | `w.pilFrames.state()['frames'][0]['boxes'] == []` | |

Not frame drawing (unchanged): test_the_panel_numbers_are_ref_patchs_rows; test_boxes_moved_by_the_peak_search_leave_dashed_ones
(the dashed boxes are `w.pilRoi.art['old']`, on the close-up's canvas); test_log_is_one_setting_for_both_panels;
test_the_reflectivity_tab_shows_the_same_panel_and_analyzes_r; test_the_close_ups_cursor_reads_the_pixel_under_it.

### tests/test_gui_draw_hidden.py — 4 tests (2 touch the frames; 2 unchanged)

New fixture for the frames (the `draws` spy stays for the matplotlib canvases):

```python
@pytest.fixture
def renders(monkeypatch):            # every pyqtgraph image render (frame, overlay, colour bar), in order
    import pyqtgraph as pg
    seen, orig = [], pg.ImageItem.render
    monkeypatch.setattr(pg.ImageItem, 'render', lambda self, *a, **k: (seen.append(self), orig(self, *a, **k))[1])
    return seen

def _mine(renders, P):
    return [it for it in renders if it.getViewWidget() is P.glw]
```

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_a_hidden_tab_is_drawn_when_shown | 47 | `pil = w.ui.pilMplWidget.canvas` | | `P = w.pilFrames` (test takes `renders`) | |
| same | 53 | `not _of(draws, pil) and pil._lss_draw_waiting  # set up, not drawn` | a hidden tab is not drawn (#415) | `_mine(renders, P) == [] and not P.glw.isVisible()` | relies on pyqtgraph rendering lazily at paint: **G9** |
| same | 54 | `w.pilView['images'][0].get_array().shape[0] > 2  # the frame is in its image already` | set up while hidden | `P.state()['frames'][0]['data'].shape[0] > 2` | |
| same | 58 | `_once(_of(draws, pil)) and not pil._lss_draw_waiting` | drawn when shown, never twice | `m = _mine(renders, P); m and len(m) == len({id(i) for i in m})` | each image item rendered once; a resize repaints the cached image (no render), so this is at least as strict as `_once` (unless autoDownsample is on: G9) |
| same | 63 | `not _of(draws, pil)` | shown again, nothing changed: not drawn again | `_mine(renders, P) == []` | |
| test_a_tab_shown_then_drawn_is_drawn_once | 69, 78-79 | `pil = w.ui.pilMplWidget.canvas`; `sizes = _of(draws, pil); _once(sizes)` | shown and drawn by code at once: one picture, not the old then the new | `m = _mine(renders, P); m and len(m) == len({id(i) for i in m})` | |

### tests/test_gui_map_preferences.py — 2 tests (1 line touches the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_fast_on_screen_smooth_when_saved | 46-47 | `w.pilView is None or all(i.get_interpolation() == display.INTERPOLATION for i in w.pilView['images'])` | the frames stay pixel by pixel whatever the map preference (Q-IMG-8) | `st = w.pilFrames.state(); not st['frames'] or st['interpolation'] == display.INTERPOLATION` | **G8** (empty panel's state). The rest of the test is the map page: below |

### tests/test_gui_pilatus_monitor_labels.py — 2 tests (1 touches the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| helper `_shown` (used 32, 38, 42, 47) | 15-16 | `np.ma.getdata(w.pilView['images'][0].get_array()).astype(float).copy()` | the values drawn follow the monitor mode | `np.ma.getdata(w.pilFrames.state()['frames'][0]['data']).astype(float).copy()` | |
| helper `_label` (used 33, 36, 41, 47) | 19-20 | `w.pilView['cbar'].ax.get_ylabel()` | the colour bar label follows the monitor mode (#433) | `w.pilFrames.state()['scale']['unit']` | |

Unchanged: test_a_line_cut_on_show_is_made_again (cut plot).

### tests/test_gui_sum_reject.py — 1 test (touches the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_reject_outliers_leaves_the_spike_out | 68 | `w.pilView['axes'][0].get_title() == 'Sum of 5 frames, 1 pixel left out'` | the summed frame's title says what was left out | `w.pilFrames.state()['frames'][0]['title'] == 'Sum of 5 frames, 1 pixel left out'` | |

### tests/test_gui_workflows.py — 13 tests (1 touches the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_movie_of_a_sub_selection_uses_each_frames_own_axes | 192-194 | `ax = loaded.ui.pilMplWidget.canvas.fig.axes[0]; ax.get_title() == 'S# 1 pt 7'; lo, hi = ax.get_ylim()` | frame 7 drawn against its own Qz axis | `f0 = loaded.pilFrames.state()['frames'][0]; f0['title'] == 'S# 1 pt 7'; lo, hi = loaded.pilFrames.view_range(0)[1]` | 195-197 unchanged |

### tests/test_guards_2dplot.py — 3 tests (1 touches the frames)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_pilatus_axes_combo_still_redraws_with_data | 169 | `len(w.ui.pilMplWidget.canvas.fig.axes) > 0` | the Axes combo redraws the frame (not a blank canvas) | `f0 = w.pilFrames.state()['frames'][0]; w.pilFrames.tiles() >= 1 and f0['data'].size > 4 and f0['extent'][3] < 1.0` | stricter: the old one passed with a colour bar alone; `size > 4` excludes a placeholder, `extent[3] < 1` shows it is in Q |

### tests/test_monc_normalised.py — 7 tests (1 touches the frames; found by the grep)

| file::test | line | old assertion or access | protects | new assertion | note |
|---|---|---|---|---|---|
| test_the_image_display_is_per_monc | 140 | `np.allclose(w.Zdata, expect, rtol=1e-12)` | the frame drawn per Monc and absorber | unchanged | `Zdata` stays; the new drawing must still set it from tile 0 (as 5753). Optional: `np.array_equal(w.Zdata, w.pilFrames.state()['frames'][0]['data'])` so the value read is the value drawn |
| same | 141-142 | `w.imageMax == approx(np.max(expect))`; `not np.isclose(w.imageMax, np.max(w.pilData[0]))` | the sliders' end per Monc, not raw counts | unchanged | `imageMax` stays |

---

### Unchanged (matplotlib page)

- test_gui_map_preferences::test_fast_on_screen_smooth_when_saved (all but 46-47): the GID map `w.gid_p` on `pilMplWidget` and its saved figure. Add to `_map`: `w.ui.pilStack.currentWidget() is w.ui.pilMplWidget` (the map page is shown after GID Patch).
- test_gui_map_preferences::test_the_preferences_apply_at_once_and_are_kept: GID map interpolation and saved figures. Same `pilStack` check in `_map`.
- test_gui_gid_background::test_the_patch_is_made_in_the_background_and_shown_at_once: map data and `pilGIDshow` only. Suggest the `pilStack` check after the click.
- test_gui_gid_background::test_pressed_while_patching_it_shows_how_far_and_then_the_map: the wait text on `pilMplWidget.canvas`. **Needs `pilStack` on the map page when GID Patch is pressed**: the instance spy records the text before `MplCanvas.draw` defers a hidden canvas, so the test would pass while the user sees nothing. Add `w.ui.pilStack.currentWidget() is w.ui.pilMplWidget` inside the spy or right after the click.
- test_gui_gid_background::test_the_patched_map_fills_the_canvas_registered_and_clear: map layout on `pilMplWidget.canvas`. **Needs the map page current**: QStackedLayout sizes only the current page, so a hidden page keeps a stale size and `m.width > 0.5 * W` would measure the wrong canvas.
- test_gui_plot_options::test_one_entry_matplotlibs_editor_from_inside (line 104): `pilMplWidget`'s toolbar stays with the map/GISAXS page. `QAction.isVisible()` is the action's own property, so the page shown does not matter.
- test_gui_draw_hidden::test_an_idle_draw_asked_before_an_explicit_draw_is_not_made: a standalone `MplCanvas`.
- test_gui_draw_hidden::test_drawn_at_once_when_asked_or_not_in_a_shown_window: uses `pilMplWidget.canvas` as an `MplCanvas` (`defer_hidden`). Still meaningful: that canvas holds the map and GISAXS, and with the frames page current it is exactly "hidden in a shown window".
- test_guards_2dplot::test_control_does_not_raise and ::test_update_plot_button_with_nothing_loaded_says_so: no drawing is read.
- Outside the list, checked: test_gid_redraw.py (map regridding, no canvas read), test_gui_per_second.py:111 (`pilMovieShowFrame`, then reads `pilRoi` only), tests/sweep.py, conftest.py, tests/tools/ (no hits for any of the names).

### Notes for the API text (spec points, not missing pieces)

- `view_range` must report the range asked for. With aspect 'equal', pyqtgraph's `lockAspect` widens the range shown, while matplotlib (`adjustable='box'`) kept the limits. `fit_all` needs padding 0 so the view equals `extent`.
- `frames[k]['data']` and `value_at` must stay the linear values when log10 is given to pyqtgraph.
- `colours(k)`: (H, W, 3) in data order, row 0 at `y0` (origin lower; ImageItem needs `imageAxisOrder='row-major'`).
- Values <= 0 on a log scale: the old code drew them in the lowest colour (`with_extremes(bad=cm(0.0))`, 5628), but pyqtgraph draws NaN as transparent. The panel must map them to `lut[0]`.
- `saturated` is the float RGBA that `display.saturation_rgba` gives.
- Labels are plain text: old Angles/Q labels were mathtext. The tests only check 'Pixel X/Y' and 'mm'.
- Tiles are ordered row-major from the top left, as `add_subplot` was.
- `state()` holds ndarrays, so tests compare it with an array-aware `same()`, never `==` on the whole dict.
- No old test covers the frames' cursor readout (`pilCoordFormatter`: before it, every tile read the last tile's data). Suggest a new one with `value_at(k, ...)` per tile and `pilCursorLabel`.

### API gaps, as the agent found them (all closed: see A.0)

- **G1, user zoom.** There is no way to make a *user* zoom box or pan that runs the window's handler: remember `pilDisplay['zoom']`, make a box the Home view, move the other tiles, save on release. `set_view_range(r)` is not said to be the user's, nor to tell box from pan. Needed by `_zoom` (5 tests in test_gui_display) and 2 movie tests.
- **G2, tile identity.** There is no handle on tile k's pyqtgraph object (`panel.viewbox(k)` or PlotItem), or a rebuild counter. "Redrawn in place" (`_images(w)[0] is ax`, `ax.images[0] is im`) can't be checked without it; G6 needs it too.
- **G3, `scale['lut']`.** The LUT given to pyqtgraph, plus the stated index rule, so a test can compute exactly the colours a scale gives. Needed for "one scale for every tile", "a live slider recolours at once" and "the colours the values give" (log and linear).
- **G4, `frames[k]['ticklabels']`.** `(x_shown, y_shown)` per tile, to replace `tick.label1.get_visible()` in test_tiles_label_the_outer_tiles.
- **G5, saturation tooltip host.** Which widget carries the "counts per second" / "Count_cutoff" tooltip ('' without a cue): `pilFramesPanel`, `glw` or its viewport?
- **G6, pyqtgraph's own view controls.** The "A" auto-range button and the ViewBox menu's "View All" replace matplotlib's house icon, which was rewired to Fit all. The API should say they are hidden, or that they are Fit all.
- **G7, Save image.** What `pilSaveImagePushButton` writes (scene export? size? title, colour bar, boxes, overlay?) and an entry point without the dialog. Needed so that "a saved figure of the movie has the frame, its title and boxes" is kept, not dropped.
- **G8, empty panel.** What `tiles()` and `state()` return before anything is drawn (old `pilView is None`). `tiles()` is documented as 1-6 only.
- **G9, render visibility.** For "not drawn while hidden": either state that the panel never renders eagerly (no `render()`/`makeARGB` on `setImage`, no autoDownsample re-render on resize), or add a per-tile render counter.
- **G10, Plot options.** The Pilatus tab's Plot options (F112: font, tick direction, grid) applied to the frames through `MplCanvas.draw`. The API is silent on whether they reach the panel, and `state()` has no field for them.

### Tests to delete outright (with why)

1. **test_gui_movie::test_frame_colours_kept_within_their_budget** (365-378). It bounded the memory held by the colour cache (`PIL_COLOUR_BUDGET`). The cache is gone and nothing is kept per frame, so there is no memory to bound. Its other side, that a frame beyond the budget was still drawn right, is covered by the step == full-draw and `mapped` checks for any frame.
2. **test_gui_movie::test_a_step_after_anything_else_changed_is_drawn_whole, lines 255-265 only** (ticks pointing in). This half checked blitting's exactness rule: an inward tick would be drawn over the frame and lost by a blit, so a full draw was forced. With no blitting there is no rule to check. If G10 brings the Plot options to the panel, replace it with "ticks in are shown on the frames and survive a step". The zoom half (249-254) stays, as replaced above.

Not deleted, only replaced:
- the idle-colouring and cache-identity lines (321-325, 328, 361);
- the layout-engine lines in test_gui_pilatus_scale (72, 76);
- the hidden-draw flags (`_lss_draw_waiting`).

test_a_saved_figure_of_the_movie_is_unchanged keeps its save check (A.0, G7).
