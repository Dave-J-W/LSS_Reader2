# The timeline tab at thousands of scans (#477): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Timeline tab stays quick on a file of thousands of scans (a long live run): a live tick reads the
file on a worker and draws only the new scans' items, an overlay or a resize redraws one lane, and the view draws
less at Fit all. At 3,000 scans (NX school repeated, offscreen), one scan more freezes the window for about 0.1 s
(2.7 s before), a zoom step takes 0.03–0.04 s (0.11 s) and a mouse move 0.001 s (MEASURED, below).

**Architecture:** The window (`mainwindow.py`) reads: `updateTimeline` hands the file's reading and the core build
to a worker (`runInBackground` → module-level `timelineWork`, no Qt in it), with one height-fit cache per SPEC file
(#476's `fit_cache`), and draws what came back. The view (`timelineview.py`) draws: each lane is a group of items
(`_Lane`) whose entries are kept by key (everything an entry is drawn from), so a new timeline makes only the items
whose keys are new; an overlay redraws its own lane; a resize moves the lane groups and places what depends on a
lane's height where it is. Level of detail: the event markers are two rows of dots (`_Marks`), the sx line is drawn
in pieces, the declutter looks at the items in view, and the view draws without antialiasing except for its curves.

**Tech Stack:** Python 3, PyQt5 5.15 (`QGraphicsView`), numpy, pytest offscreen (`QT_QPA_PLATFORM=offscreen`),
`lss_core.progress.BackgroundTask` through `MainWindow.runInBackground` (#398).

**Spec:** `.superpowers/sdd/2026-12-06-timeline-thousands/issue-477.md` (the issue: its "Work" checklist is binding,
and its aim: a live tick under 100 ms and an interaction under 50 ms at 3,000 scans). The project skill
`.claude/skills/progress-and-threads/SKILL.md` holds the rules for the worker (Task 6). #476 (main man, commit
b2d4de6f) gave `lss_core.timeline.build(fit_cache=)`.

**How this plan was checked:** every code block below was applied, task by task and step by step, by a script that
reads this file, to a `git archive` of `gui-local` at d1e31462 (main; the probes and the "before" numbers at cb53f26a, which differs from it only outside the timeline) (public data only), and each task's runs were made
there offscreen: the failing-first run, the passing run, the task's list of timeline tests, and the bench (Task 8).
The final state ran the whole quick suite against an unpatched archive of d1e31462: unpatched, 14 failed and 2,587 passed (13.7 min); with all nine tasks, 21 failed and 2,597 passed (49 min, the PC busy). The 14 fail on this PC at d1e31462 too: eight that need what this PC lacks (two of test_gid_column_groups, interp2d in test_known_defects, test_plot_fonts, test_toolbox_freshness, test_toolbox_gui, two of test_toolbox_package), the screen-size test of test_ngui.py, two worker crashes of the reader-lock tests and three status-progress demo tests. Six of the seven more were status-progress tests: a failed demo test leaves its 'Demo work' task tracked, and the later tests on the same worker see it (its file alone at -n 4: 3 failed unpatched, 4 with the plan, the fourth asserting on that 'Demo work' task, never a timeline one; that test alone passes twice in both). The seventh was this plan's Cancel test, which cancelled the status bar's task, under load another one; it now cancels its own (fails before, passes after, three runs). The numbers marked
MEASURED come from those runs or from the probes made for this plan (scratch scripts outside the repository, the real
MainWindow offscreen); the facts marked READ were read in the code or in Qt's documentation and not measured.

## Global Constraints

- **Push protocol (owner, 2026-12-03):** the implementing agents commit locally only, on `gui-local`. The controller
  pushes:
  - `gh run list --repo Dave-J-W/LSS_Reader2 --workflow tests.yml` first: the last run must show `completed
    success`, and never push over a running run;
  - `git pull --rebase origin main`;
  - the scan gate (no local path, no account name in the diff), then `git push origin HEAD:main`;
  - then a DM with the SHA to main man and to gidder.

  Push points: after Task 1 (#476's cache wired: small, lands first), after Task 5 (the view: Tasks 2–5), after
  Task 7 (the window's worker: Tasks 6–7), after Task 9 (bench, guard and trail).
- **Announce on #55 before each task that edits `mainwindow.py`** (Tasks 1, 6 and 7): name the methods the task
  changes, as listed in the task.
- **Rule 1: never weaken a test.** Every rewritten assertion keeps its meaning; Appendix A is the record (one line).
- **Display only:**
  - no saved or exported number changes (the timeline is not saved; the workbook's notes are written as before);
  - `lss_core/` imports no Qt, and this plan edits no file in `lss_core/`.
- **Not touched** (main man's):
  - `lss_core/series.py`, `point_times` in `lss_core/experiment.py`, `_span_times` in `lss_core/timeline.py`. If the
    view needs something from the core, the plan says so and the controller asks main man (two such needs are
    listed in Appendix B, as follow-ups; this plan does not wait for them);
  - `TwoDDetector.py`, `lss_core/reflectivity.py`, `lss_core/burn.py`, `lss_core/export.py`, the CI workflows;
  - `tests/conftest.py` and `tests/sweep.py` take small additions only (this plan needs none).
- **Threads (#398, the skill):** the work handed to a worker touches no Qt object (`timelineWork`,
  `timelineDoseWork` and `experimentNow` are module-level and Qt-free); a live tick never waits for a worker in its
  middle (`liveRead` asks for the timeline with `QTimer.singleShot(0, …)`); no `QApplication.processEvents()` is
  added to any loop.
- **Tests:**
  - every GUI test takes the `recorder` fixture and ends with `assert recorder.exceptions == []`;
  - public or synthetic data only: NX school (`sample_data/NX_school`) and its repetition
    `tests/test_point_times_once.long_nx`;
  - files are written under `tmp_path` only; after opening a SPEC file a test sets `window.directory = str(tmp_path)`;
  - run with `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest ... -q -n 4` (or `-n0`);
  - never name `tests/test_gui_status_progress.py` or `tests/test_gui_reader_lock.py` in a run command;
  - on this PC, `tests/test_ngui.py::test_window_builds_with_every_placed_control` fails on the screen size
    (`(1908, 900) != (1440, 900)`): environment, not code.
- **Privacy (verbatim):** "never write a local file path (anything like `C:\Users\...`) or a user/account name into
  any committed file, docstring, comment, test, MANUAL_NOTES entry or commit message — the repository is public.
  Refer to the interpreter as `git config lss.python`." Never open `sample_data/` (except `sample_data/NX_school`),
  `Y:\`, network drives or folders named `private`. Stage files by name, never `git add -A`; the privacy guard runs
  on commit; never use `--no-verify`.
- **Trail (rule 11):** MANUAL_NOTES gets an entry and `docs/notes/` a note (Task 9). No new control (the tab's
  controls stay as they are; the labels' column has no object name, so no inventory entry). No `OUTPUT_DECISIONS`
  row: nothing saved changes. `docs/timings.md` is written by the bench (Task 8).
- **Commits** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` (each implementer puts its own
  model's name).
- **Edits are exact.** "Replace" blocks are unique in the file at the moment they are applied, in the order given;
  "Append" adds the block at the end of the file after two blank lines (one for Markdown). The checkout has CRLF
  line ends (`core.autocrlf`); the blocks are the text, whatever the line ends. If a Replace block is not found,
  re-read the file: another session may have changed those lines; stop and report rather than guess.
- **Precondition (baseline):** before Task 1, run the baseline below at your HEAD. At d1e31462 it gave 56 passed and 1 failed: `tests/test_ngui.py::test_window_builds_with_every_placed_control` (`(1908, 900) != (1440, 900)`, the screen size). Note any other failure in your report before starting, and do not count it as yours later.

  ```bash
  QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline.py \
    tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py tests/test_gui_timeline_reduced.py \
    tests/test_gui_spec_experiment.py tests/test_timeline.py tests/test_point_times_once.py tests/test_gui_live.py \
    tests/test_ngui.py tests/test_gui_map.py
  ```

## Measured and read facts this plan rests on

MEASURED (offscreen, the real MainWindow at its least height, NX school's 15 scans repeated by `long_nx`; the CPU
shared with other sessions, so times are inflated and vary by 10–20 %; seconds):

1. **Before and after, the bench of Task 8** (`tests/test_bench_timeline.py`, run at cb53f26a and on the dry run's
   final state, with the system's fonts given to offscreen Qt, see 9). "Freeze": the longest gap between two ticks of
   a 5 ms timer, the longest time the window handled no event.

   | Step | 300, before | 300, after | 3,000, before | 3,000, after | Aim at 3,000 |
   |---|---|---|---|---|---|
   | the tab shown: read and drawn (s; freeze) | 0.37; 0.37 | 0.38; 0.08 | 4.10; 4.10 | 3.60; 0.32–0.35 | |
   | the view drawn again from nothing | 0.046 | 0.031–0.034 | 0.50 | 0.33–0.35 | |
   | a paint at Fit all | 0.007 | 0.005 | 0.099 | 0.027–0.031 | |
   | one scan more: the timeline's update (s; freeze; items made) | 0.27; 0.27; all | 0.04–0.05; 0.02–0.03; 5 | 2.74; 2.74; all | 0.41–0.44; 0.096–0.105; 5 | freeze < 0.1 |
   | one scan more: the whole live tick (s; freeze) | 0.30; 0.28 | 0.05; 0.04 | 2.85; 2.72 | 0.50–0.52; 0.093–0.095 | freeze < 0.1 |
   | a zoom step in from Fit all, painted (worst of 5) | 0.010 | 0.006 | 0.106 | 0.032–0.036 | < 0.05 |
   | a mouse move (average; worst of 60) | 0.000; 0.001 | 0.000; 0.001 | 0.001; 0.002 | 0.001; 0.001 | < 0.05 |
   | the Environment lane on (Monc); off | 0.065; 0.049 | 0.026; 0.009 | 0.73; 0.56 | 0.20–0.21; 0.05 | |
   | the window 80 px taller | 0.052 | 0.020 | 0.53 | 0.10–0.13 | |

   The aims: **met** for a zoom step and a mouse move; **at the edge** for a live tick (0.093–0.105 s freeze, three
   runs: 0.10 s is about what this plan reaches, see 7 and 8); **not met** for the Environment lane on (0.2 s) and a
   resize (0.1 s), which the issue's aim may or may not count as interactions (Appendix B, trade-off 3).
2. **Where the time went at cb53f26a, 3,000 scans** (16,610 items in the scene; probes): a live tick of 5.0 s, of
   which the core build 3.9 s (no fit cache: 800 super-Gaussian fits) and the view 0.64 s; with a warm fit cache the
   tick took 1.09 s. The core build with a warm cache on a refreshed reading: 0.31 s (the series 0.11 s, the `#C`
   lines 0.10 s, the spans' times 0.14 s). The view: `_heights` 0.17 s, `_env` (Monc) 0.10 s, `_events` 0.08 s,
   `_scans` 0.06 s, `scene.clear()` 0.045 s. 11,204 of the items ignored the zoom (`ItemIgnoresTransformations`):
   5,803 markers, 3,601 labels, 1,800 thumbnails.
3. **A paint at Fit all, 3,000 scans, at cb53f26a** (134 ms), by parts (each hidden in turn): one sx path of 4,200
   points 68 ms; the 399 hatched gaps 21–23 ms; 200 dashed "set sh 0" lines (1.6 px) 17 ms; 5,803 ellipse markers
   13–15 ms; 806 other lines 2 ms; 3,000 scan bars 3–5 ms; 611 labels shown 2 ms. Antialiasing off: 134 → 101 ms
   (the issue measured 144 → 101). With the sx path in pieces of 50 points: 66 ms with antialiasing, 41 ms without.
4. **One path of many points is a trap, not a level of detail.** The sx path of 4,200 points: 70 ms; the same in 86
   pieces of 50 points: 8 ms; at 1.0 px instead of 1.5 px: 3 ms. The 399 gaps merged into one hatched path: 392 ms,
   against 23 ms as 399 rectangles. The 5,803 markers as two items that draw one dot per pixel column: 4 ms against
   15 ms. So the plan merges the markers into rows of dots (a level of detail), splits the sx line, and does not
   merge the labels (2 ms of a paint, the declutter hides most of them) nor the gaps.
5. **Hover was not slow:** 1–2 ms a mouse move once the view had painted (the issue's "worst 217 ms" was a paint
   that was pending when the mouse moved). The declutter took 11–12 ms at Fit all and 1–4 ms zoomed in.
6. **The Dose overlay at 3,000 scans** (a stand-in burn scale, as the quick tests use): turned on, 7.8–8.3 s, almost
   all of it `Experiment.beam_width()` and `beam_height()`, which fit every slit and sample-height scan at each call
   (core); `dose_track` itself 0.63 s; drawn from the cache 0.92 s before, 0.18 s after (Task 3: its lane only).
   With Dose ticked, every live tick worked all of it out again in the window's thread.
7. **The window's own part of a live tick**, with another tab shown (no timeline): 0.155–0.162 s at 3,000 scans
   (`specread` of what the file gained 0.044 s, `updateSeries` 0.088 s: `lss_core.series.scan_info` and
   `all_series` again, main man's). It runs before the timeline is asked for, so a whole tick's freeze cannot go
   below it: the "whole live tick" row of 1 is that part. A gen-2 garbage collection (0.03–0.04 s) falls in most
   ticks at 3,000 scans.
8. **After the worker, the timeline's update in the window's thread at 3,000 scans** (profile): the keys and the
   few new items 0.035 s, the Fit all's declutter 0.015–0.030 s, a paint 0.02–0.03 s.
9. **Offscreen Qt on this PC has no fonts** (`QFontDatabase().families()` is empty), so no label is drawn in a test
   and label widths are guesses. With `QT_QPA_FONTDIR` set to the system's font folder it has 304 families; the bench
   writes how many it had. The numbers of 1 were made with fonts; without them they differ by a few per cent.
10. **The lead in the issue (the synthetic beamtime's `mca` files):** no defect in the window. In pytest with the
    recorder and in a plain script without an exception hook, `beamtime.make_beamtime(..., 'medium'|'large',
    kinds=['mca'])` (60 and 400 scans) opened, every scan selected, every tab shown and a live update made: 0
    exceptions, exit code 0. Its scans have no `#D`, `#L` or data lines (`getandsave_mca` blocks), so the timeline
    says "No scan of this file has a time." A measuring script that expected spans would fail by itself (exit 1);
    its traceback would have gone to a stream that was not kept. No task.
11. **The lane labels held the window's height** (found by this plan's dry run): the labels had fixed heights in a
    `QVBoxLayout`; once the lanes had grown with a tall window (#322), the window's next layout made their sum its
    least height, and it could not be made shorter again: 923 px when 700 were asked, at cb53f26a too, as soon as
    the window lays itself out (`QApplication.sendPostedEvents(None, QEvent.LayoutRequest)`). With the reading on a
    worker the window lays itself out during the wait, so
    `tests/test_gui_timeline.py::test_a_taller_tab_gives_taller_lanes_and_bigger_thumbnails` failed in 6 runs of 6
    under load before Task 5's fix and passed after it.
12. **The visible look**, compared on grabs of NX school's timeline before and after: the bars, lines and fills
    crisper without antialiasing; the sx line drawn without it was 1 px on some steps and 2 px on others (1.5 px
    wide), so it keeps it (`_SmoothPath`), as the thumbnails and the dots do; two macro markers on one pixel column
    show as one dot.

READ (the code, Qt's documentation):

- `lss_core.experiment.Experiment.point_times` takes, for an old-format scan, the `#D` of its series' first scan
  (`series_info()[2]`): a scan's times are worked out from the whole file's series. So a cache of
  `timeline.column_track` by (scan, points) could keep a time that a new scan changed; the plan does not cache it
  and runs it on the worker instead (0.065–0.071 s at 3,000 scans, MEASURED).
- `QGraphicsItemGroup` handles its children's events (their tooltips, clicks and cursors would be the group's):
  the lanes' groups are a plain `QGraphicsItem` with no contents (`ItemHasNoContents`) instead.
- `QGraphicsScene.removeItem(child)` takes a child out of its parent and the scene; removing a parent removes its
  children (used by `_sync` and `_drop`).
- `QPainterPath.lineTo` to the point where the path already is adds no element (MEASURED too: a step of an
  unchanged sx gives one point, not two); the sx test compares the points with repeats dropped.
- `QGraphicsPathItem.paint` with no style option crashes the process (MEASURED, access violation): a test that
  calls an item's `paint` passes `QStyleOptionGraphicsItem()`.
- `MainWindow.runInBackground` waits in `waitForTask`, which handles events every 20 ms and raises
  `waitingForTask`, so `liveTick` and `collectRemakes` wait for their next tick; the same label twice is refused
  with a notice (`statusprogress.BUSY`): `updateTimeline` checks `backgroundLabels` itself first, to ask again
  after the running reading instead.
- The status bar shows a tracked task (every `BackgroundTask`) when its 20 ms refresh sees it running: a reading
  shorter than that is never shown.

## Intended visible changes (everything else stays as it is)

Each goes into MANUAL_NOTES (Task 9) and into the report to the owner.

1. **A live tick keeps the zoom.** Before, every tick showed the whole file again. At Fit all the whole file, with
   its new scans, is still shown.
2. **"Timeline" in the status bar** with a Cancel button while a long file is read (at 3,000 scans about 0.4 s a
   tick; with Dose ticked, seconds). Cancel leaves the tab as it was; the next change reads it again.
3. **The re-referencing and macro-file markers are dots**, at most one per pixel column (markers on one pixel show
   as one dot). Their tooltip is the nearest dot's within its radius and 2 px; a dot's tooltip now wins over a
   "set sh 0" line drawn through it (the line was above the marker).
4. **No antialiasing for the bars, lines and hatching** (crisper on whole pixels); the thumbnails, the dots and the
   sx and Environment lines keep it.
5. **Labels and thumbnails are sorted out for the part in view**, and again after a scroll. At the left edge of the
   view a label is shown when it fits there (before, one left of the view, off screen, could take its room).
6. **The Environment list is not emptied and refilled by a live tick**, so it stays open; its tooltips follow the
   counts.
7. **Dose on a live file:** worked out on a worker; a burn test's scale is kept for the file, so a tick analyses only
   the burns that are new or grew; the beam's height is still worked out from every sample-height scan at each
   tick (seconds at thousands of scans, the window answering).
8. **The window can be made shorter again** after the lanes have grown with it (Task 5).

## File structure

| File | Task | What |
|---|---|---|
| `mainwindow.py` | 1, 6, 7 | `timelineFitCache`; `experimentNow`, `timelineWork`, `updateTimeline`, `timelineEnvChoices`, `timelineEnvChanged`, `timelineResults`, `specExperiment`, `liveRead`; `timelineDoseWork`, `updateTimelineDose`, `timelineScaleCache` |
| `timelineview.py` | 2, 3, 4, 5 | `HeightThumb._map`; `_Lane`, the build by key (`_sync`), lane redraws, `fit_lanes`; `_Marks`, `_SmoothPath`, the sx pieces, the declutter in view, antialiasing; `TimelineTab`'s labels |
| `tests/test_gui_timeline_live.py` (new) | 1, 6, 7, 8 | the window on a growing file: the fit cache, the worker, Cancel, another file, Dose, the guard |
| `tests/test_gui_timeline_lanes.py` (new) | 2, 3, 4, 5 | the view: the mapping, incremental drawing against a fresh build, the level of detail, the labels |
| `tests/test_gui_timeline.py` | 4 | one assertion rewritten (Appendix A) |
| `tests/timelinebench.py`, `tests/test_bench_timeline.py` (new) | 8 | the measurements; `-m bench` at 300 and 3,000 scans |
| `docs/timings.md` | 8 | its section `<!-- bench:timeline -->`, written by the bench |
| `docs/MANUAL_NOTES.md`, `docs/notes/2026-12-06-timeline-thousands.md` | 9 | the trail |


### Task 1: #476's fit cache, one per open SPEC file

`lss_core.timeline.build(fit_cache=)` (#476) keeps each height scan's fit under its scan number and a digest of its
columns, so that a live tick refits only the new or changed height scans; the window passed no cache. Here it keeps
one dict per SPEC file and passes it on every build. Before this task, a live tick at 3,000 scans refitted 800 height
scans (3.9 of its 5.0 s, MEASURED).

**Announce on #55 first:** "GUI man → main man: #477 Task 1 edits `mainwindow.py` `updateTimeline` (one line) and
adds `timelineFitCache`."

**Files:**
- Create: `tests/test_gui_timeline_live.py`
- Modify: `mainwindow.py` (`updateTimeline`; new `timelineFitCache` before the F107 comment line)

**Interfaces:**
- Consumes: `lss_core.timeline.build(exp, ..., fit_cache=None)` (#476).
- Produces: `MainWindow.timelineFitCache(spec) -> dict`: the same dict while `os.path.abspath(spec)` is the same
  file, a new one for another file. Tasks 6 and 7 call it. The test file's helpers `_CountedPeaks`, `_open(w, qapp,
  spec, tmp_path)`, `NX`, `needs_nx` are used by the tests later tasks append.

- [ ] **Step 1: Write the failing test**

**Create `tests/test_gui_timeline_live.py`:**

```python
"""The timeline tab on a growing SPEC file (#477): what a live tick does at thousands of scans. Public data only:
NX school's 15 scans repeated (tests/test_point_times_once.long_nx, as #476 measured), files under tmp_path."""
import os

import pytest

from lss_core import timeline as timelinemod
from test_point_times_once import long_nx

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


class _CountedPeaks:
    """lss_core.timeline's ``peaks`` with its super-Gaussian fits counted (and done as before)."""

    def __init__(self, real):
        self.real, self.fitted = real, []

    def __getattr__(self, name):
        return getattr(self.real, name)

    def fit_super_gaussian(self, *a, **k):
        self.fitted.append(1)
        return self.real.fit_super_gaussian(*a, **k)


def _open(w, qapp, spec, tmp_path):
    w.resize(1600, 1000)
    w.show()
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    return w


@needs_nx
def test_a_live_tick_fits_only_the_new_height_scans(window, qapp, recorder, tmp_path, monkeypatch):
    """#476's fit_cache, wired (#477): one dict per open SPEC file, passed on every build; a file that grew is
    rebuilt with only its new height scans fitted; another file opened starts a new dict."""
    counted = _CountedPeaks(timelinemod.peaks)
    monkeypatch.setattr(timelinemod, 'peaks', counted)
    spec = long_nx(tmp_path / 'live', 2)                            # 30 scans, 8 of them height scans
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    assert len(counted.fitted) == 8 and sorted(v.items['heights']) == [4, 5, 10, 13, 19, 20, 25, 28]
    cache = window.timelineFitCache(spec)
    assert len(cache) == 8 and window.timelineFitCache(spec) is cache
    long_nx(tmp_path / 'live', 3)                                    # 15 scans more, as a live run adds them
    window.updateTimeline()
    assert len(counted.fitted) == 8 + 4                              # only the new copy's 4 height scans fitted
    assert sorted(v.items['heights'])[-4:] == [34, 35, 40, 43] and len(v.items['scans']) == 45
    assert window.timelineFitCache(spec) is cache and len(cache) == 12
    _open(window, qapp, NX, tmp_path)                                # another file: a new dict, so NX's 4 height
    window.updateTimeline()                                          # scans (the same columns as the first copy's)
    assert len(counted.fitted) == 12 + 4                             # are fitted again, not taken from the other's
    assert window.timelineFitCache(NX) is not cache and len(window.timelineFitCache(NX)) == 4
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it to see it fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_timeline_live.py`

Expected: 1 failed, `AttributeError: 'MainWindow' object has no attribute 'timelineFitCache'` (the dry run: 1 failed, that `AttributeError`).

- [ ] **Step 3: Wire the cache**

**`mainwindow.py`, edit 1: The build gets the file's fit cache.** Replace:

```python
            exp=self.specExperiment()           # #414: not read again in full at every refresh
            tl=timelinemod.build(exp)
```

with:

```python
            exp=self.specExperiment()           # #414: not read again in full at every refresh
            tl=timelinemod.build(exp,fit_cache=self.timelineFitCache(spec))     # #477: only new height scans fitted
```

**`mainwindow.py`, edit 2: timelineFitCache, one dict per SPEC file.** Replace:

```python
    # ---- F107 (owner, 2026-11-24, Q-TL-7): the sx line coloured by the dose received ----
```

with:

```python
    def timelineFitCache(self,spec):
        """#476/#477: the sample-height fits of SPEC file ``spec``, kept between timeline builds (lss_core.timeline.build's
        ``fit_cache``), so that a live tick fits only the height scans that are new or changed. One dict per file:
        opening another file starts a new one (and lets the last one go)."""
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineFitCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineFitCache=(spec,{})
        return held[1]

    # ---- F107 (owner, 2026-11-24, Q-TL-7): the sx line coloured by the dose received ----
```

- [ ] **Step 4: Run it and the timeline's window tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_live.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py \
  tests/test_gui_timeline_reduced.py tests/test_gui_spec_experiment.py
```

Expected: all passed (the dry run: 27 passed).

- [ ] **Step 5: Commit**

```bash
git add mainwindow.py tests/test_gui_timeline_live.py
git commit -m "Timeline: one height-fit cache per open SPEC file, passed on every build (#476's fit_cache; #477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 2: a thumbnail's mapping worked out once

`HeightThumb._map` worked out `np.ptp(x)` and `x.min()` again for every point (52,400 `np.ptp` calls at 3,000 scans,
MEASURED: 0.22 s of `_map`, 1,800 thumbnails), and `paint` made a `QPointF` per point at every paint. Now the range
once, the points as arrays (the same numbers, bit for bit), the polylines made once.

**Files:**
- Create: `tests/test_gui_timeline_lanes.py`
- Modify: `timelineview.py` (the `QtGui` import, `HeightThumb.__init__`, `_map`, new `_polygons`, `HeightThumb.paint`,
  `ResultThumb.paint`)

**Interfaces:**
- Produces: `HeightThumb._map(x, y, model, size)` as before (lists of `(x, y)` Python floats); `HeightThumb._polys`:
  `(QPolygonF of the points, QPolygonF of the fit)`, made by `HeightThumb._polygons()`. Task 3 adds `set_size`.
  The test file's `_map_before` and `_cases()` are used by Task 4's tests.

- [ ] **Step 1: Write the failing test**

**Create `tests/test_gui_timeline_lanes.py`:**

```python
"""The timeline view at thousands of scans (#477): the thumbnails' mapping, the lanes drawn one at a time, the
items kept between builds, the level of detail. Public or synthetic data only."""
import numpy as np
import pytest

import timelineview

pytestmark = pytest.mark.gui


def _map_before(x, y, model, size):
    """HeightThumb._map as it was before #477 (the range worked out again for every point): the reference."""
    if x is None or y is None or len(x) < 2:
        return [], []
    x, y = np.asarray(x, float), np.asarray(y, float)
    good = np.isfinite(x) & np.isfinite(y)
    x, y = x[good], y[good]
    if len(x) < 2 or np.ptp(x) == 0:
        return [], []
    xf = np.linspace(x.min(), x.max(), 60)
    yf = model(xf) if model is not None else None
    allv = np.r_[y, yf] if yf is not None else y
    lo, hi = float(np.min(allv)), float(np.max(allv))
    span = hi - lo if hi > lo else 1.0
    w, h = size

    def pts(xx, yy):
        return [((xi - x.min()) / np.ptp(x) * (w - 6) + 3, h - 3 - (yi - lo) / span * (h - 6))
                for xi, yi in zip(xx, yy)]
    return pts(x, y), (pts(xf, yf) if yf is not None else [])


def _cases():
    rng = np.random.default_rng(477)
    x = np.linspace(-0.2, 0.3, 41)
    y = 50 + 1000 * np.exp(-(x - 0.05) ** 2 / 0.004) + rng.normal(0, 5, x.size)
    y_nan = y.copy()
    y_nan[[3, 17]] = np.nan

    def model(xf):
        return 50 + 990 * np.exp(-(xf - 0.05) ** 2 / 0.004)
    return [(x, y, model, (64, 34)), (x, y_nan, model, (130, 68)), (x[::-1], y, None, (64, 34)),
            (rng.random(7) * 3, rng.random(7), None, (90, 47)), (np.full(5, 2.0), np.arange(5.0), None, (64, 34)),
            (x[:1], y[:1], None, (64, 34)), (None, None, None, (64, 34)), (np.array([1.0, np.nan]), y[:2], None, (64, 34))]


def test_a_thumbnail_maps_its_points_as_before_with_its_range_worked_out_once(qapp, monkeypatch):
    """#477: HeightThumb._map worked out np.ptp(x) and x.min() again for every point (52,000 np.ptp calls, 0.5 s of
    the view's 1.2 s at 3,000 scans). Now once, as arrays: the same numbers, bit for bit, and np.ptp called at most
    once per thumbnail."""
    real = np.ptp
    calls = []
    for x, y, model, size in _cases():
        want = _map_before(x, y, model, size)
        monkeypatch.setattr(np, 'ptp', lambda *a, **k: calls.append(1) or real(*a, **k))
        calls.clear()
        got = timelineview.HeightThumb._map(x, y, model, size)
        monkeypatch.setattr(np, 'ptp', real)
        assert len(calls) <= 1
        for g, w in zip(got, want):
            assert len(g) == len(w)
            assert all(float(a) == float(c) and float(b) == float(d) for (a, b), (c, d) in zip(g, w))
    x, y, model, size = _cases()[0]
    thumb = timelineview.HeightThumb(x, y, model, True, size)      # the polylines are made once, from the points
    assert thumb._polys[0].count() == len(thumb.points) == 41 and thumb._polys[1].count() == len(thumb.fit) == 60
    assert [(p.x(), p.y()) for p in thumb._polys[1]] == thumb.fit
```

- [ ] **Step 2: Run it to see it fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_timeline_lanes.py`

Expected: 1 failed, `assert 102 <= 1` (the old mapping called `np.ptp` 102 times for 41 points and a 60-point fit;
the dry run: 1 failed, `assert 102 <= 1`).

- [ ] **Step 3: Map once**

**`timelineview.py`, edit 1: Import QPolygonF.** Replace:

```python
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QTransform
```

with:

```python
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF, QTransform
```

**`timelineview.py`, edit 2: The mapping: the range worked out once, the points as arrays; the polylines made once.** Replace:

```python
    def __init__(self, x, y, model=None, ok=True, size=(THUMB_W, THUMB_H)):
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.size = (int(size[0]), int(size[1]))
        self.points, self.fit = self._map(x, y, model, self.size)
        self.ok = ok

    @staticmethod
    def _map(x, y, model, size=(THUMB_W, THUMB_H)):
        import numpy as np
        if x is None or y is None or len(x) < 2:
            return [], []
        x, y = np.asarray(x, float), np.asarray(y, float)
        good = np.isfinite(x) & np.isfinite(y)
        x, y = x[good], y[good]
        if len(x) < 2 or np.ptp(x) == 0:
            return [], []
        xf = np.linspace(x.min(), x.max(), 60)
        yf = model(xf) if model is not None else None
        allv = np.r_[y, yf] if yf is not None else y
        lo, hi = float(np.min(allv)), float(np.max(allv))
        span = hi - lo if hi > lo else 1.0

        w, h = size

        def pts(xx, yy):
            return [((xi - x.min()) / np.ptp(x) * (w - 6) + 3, h - 3 - (yi - lo) / span * (h - 6))
                    for xi, yi in zip(xx, yy)]
        return pts(x, y), (pts(xf, yf) if yf is not None else [])
```

with:

```python
    def __init__(self, x, y, model=None, ok=True, size=(THUMB_W, THUMB_H)):
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.size = (int(size[0]), int(size[1]))
        self.points, self.fit = self._map(x, y, model, self.size)
        self._polys = self._polygons()
        self.ok = ok

    @staticmethod
    def _map(x, y, model, size=(THUMB_W, THUMB_H)):
        """The points and the fit in the thumbnail's pixels: (data, fit) as lists of (x, y). #477: the x range is
        worked out once, and the points mapped as arrays (the range was worked out again for every point: 52,000
        np.ptp calls, 0.5 s of the view's 1.2 s at 3,000 scans); the same numbers as before, bit for bit."""
        import numpy as np
        if x is None or y is None or len(x) < 2:
            return [], []
        x, y = np.asarray(x, float), np.asarray(y, float)
        good = np.isfinite(x) & np.isfinite(y)
        x, y = x[good], y[good]
        if len(x) < 2:
            return [], []
        x0, x1 = x.min(), x.max()
        width = x1 - x0                                       # np.ptp(x)
        if width == 0:
            return [], []
        xf = np.linspace(x0, x1, 60)
        yf = model(xf) if model is not None else None
        allv = np.r_[y, yf] if yf is not None else y
        lo, hi = float(np.min(allv)), float(np.max(allv))
        span = hi - lo if hi > lo else 1.0

        w, h = size

        def pts(xx, yy):
            return list(zip(((xx - x0) / width * (w - 6) + 3).tolist(), (h - 3 - (yy - lo) / span * (h - 6)).tolist()))
        return pts(x, y), (pts(xf, yf) if yf is not None else [])

    def _polygons(self):
        """The data and the fit as QPolygonF, made once (#477: paint made a QPointF per point at every paint)."""
        from PyQt5.QtCore import QPointF
        return tuple(QPolygonF([QPointF(px, py) for px, py in pts]) for pts in (self.points, self.fit))
```

**`timelineview.py`, edit 3: HeightThumb.paint draws the polylines made once.** Replace:

```python
        if self.points:
            painter.setPen(QPen(QColor('#555555'), 1.0))
            painter.drawPolyline(*[QPointF(px, py) for px, py in self.points])
        if self.fit:
            painter.setPen(QPen(QColor(KIND_COLOURS['height']), 1.4))
            painter.drawPolyline(*[QPointF(px, py) for px, py in self.fit])
```

with:

```python
        if self.points:
            painter.setPen(QPen(QColor('#555555'), 1.0))
            painter.drawPolyline(self._polys[0])
        if self.fit:
            painter.setPen(QPen(QColor(KIND_COLOURS['height']), 1.4))
            painter.drawPolyline(self._polys[1])
```

**`timelineview.py`, edit 4: ResultThumb.paint too.** Replace:

```python
        if self.points:
            painter.setPen(QPen(QColor(colour), 1.0))
            painter.drawPolyline(*[QPointF(px, py) for px, py in self.points])
```

with:

```python
        if self.points:
            painter.setPen(QPen(QColor(colour), 1.0))
            painter.drawPolyline(self._polys[0])
```

**`timelineview.py`, edit 5: HeightThumb.paint makes no QPointF any more.** Replace:

```python
    def paint(self, painter, option, widget=None):
        from PyQt5.QtCore import QPointF
        painter.setBrush(QBrush(QColor('white')))
```

with:

```python
    def paint(self, painter, option, widget=None):
        painter.setBrush(QBrush(QColor('white')))
```

**`timelineview.py`, edit 6: Nor ResultThumb.paint.** Replace:

```python
    def paint(self, painter, option, widget=None):
        from PyQt5.QtCore import QPointF
        it = self.item
```

with:

```python
    def paint(self, painter, option, widget=None):
        it = self.item
```

- [ ] **Step 4: Run it and the timeline's tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_reduced.py
```

Expected: all passed (the dry run: 21 passed).

- [ ] **Step 5: Commit**

```bash
git add timelineview.py tests/test_gui_timeline_lanes.py
git commit -m "Timeline: a sample-height thumbnail's mapping worked out once, its polylines made once (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 3: each lane a group of items kept by key

Every `set_timeline` cleared the scene and made every item again (`sc.clear()`; 0.46–0.51 s at 3,000 scans,
MEASURED), and so did each overlay (`set_env`, `set_dose`, `set_reduced`) and each lane resize (`fit_lanes`, through
`_rebuild`). Now:

- each lane is a `_Lane` (a `QGraphicsItem` with no contents) at its lane's top, holding its items as children; the
  gaps, and the "set sh 0" and session lines, which cross every lane, have their groups ('gaps', 'lines') below the
  axis, and the separators theirs ('grid');
- each lane is drawn by `_sync(name, pairs)`: `pairs` is `[(key, make)]` in drawing order, the key holding everything
  the entry is drawn from; an entry already drawn under its key is kept as it is, the others are made
  (`make(lane)` returns their items), and those no longer wanted are removed. A key never holds NaN (`_v`: NaN equals
  nothing, so its entry would be made at every update);
- a new timeline is drawn incrementally: a live tick makes only the new scans' items (and those of a scan that grew);
  another file, or a file whose first time moved (every x moves), is drawn anew (`_drop`);
- `set_env`, `set_dose` and `set_reduced` redraw their own lane (`_redraw`);
- a lane resize moves the groups, and what depends on a lane's height is placed where it is: the thumbnails resized
  (`HeightThumb.set_size`), the sx labels and the dose lines moved to the lane's scale, the gaps and the lines across
  the lanes made as tall as they are; only the sx line's paths and the environment's (their scale) are made again;
- the zoom and the scroll are kept unless the whole file was shown (`is_fitted`) or the file is another one.

`self.items` keeps its form (the tests read it), rebuilt from the lanes after each update. The `set_zero` data is
now `('set-zero', t, after_scan)` (an index would change when an event is inserted); the right-click menu finds its
event by those.

**Files:**
- Modify: `timelineview.py` (everything from `fit_lanes` to before `contextMenuEvent`; new class `_Lane`;
  `HeightThumb.__init__` and new `set_size`; `TimelineView.__init__`; `contextMenuEvent`; `resizeEvent`;
  `TimelineTab.show_message`)
- Modify: `tests/test_gui_timeline_lanes.py` (its imports; four tests appended)

**Interfaces:**
- Consumes: Task 2's `HeightThumb` (`_map`, `_polygons`, `_polys`).
- Produces (later tasks rely on these names):
  - `class _Lane(QGraphicsItem)`: `name`, `entries` (`{(key, n): [items]}`);
  - `TimelineView`: `groups` (`{name: _Lane}`), `made` (items made so far), `clear()`, `_drop()`, `is_fitted()`,
    `fit_lanes(declutter=True)`, `set_timeline(tl, notes=())` (incremental), `_draw(tl)`, `_redraw(name)`,
    `_gather()`, `_crowds` (`{lane: [crowd items]}`), `_extra_crowd`, `_sync(name, pairs)`, `_lane(name)`,
    `_group_y(name)`, `GROUP_Z`, `_v(x)`, `_label(text, x, y, ..., crowd=False, parent=None)`, `_marker(...,
    parent=None)`, `_crowd_of(name, entries)`, `_sx_y` (the sx lane's y of a value, in the lane), and the lane
    functions `_grid`, `_gaps`, `_scans`, `_reduced`, `_env`, `_heights`, `_steps`, `_dose`, `_events`, `_notes`
    with their makers `_make_gap`, `_make_scan`, `_make_height`, `_make_sx_path`, `_make_step`, `_make_result`,
    `_make_env`, `_make_dose`, `_make_event`, `_make_note`;
  - `items['sx_path']`: the sx line's items (a list); `items['set_zero']`: `(event, line, label)`, data
    `('set-zero', t, after_scan)`;
  - `HeightThumb.set_size(size)` (also `ResultThumb`'s).
  - In the test file: `_host(qapp, size)`, `_drawing(v)`, `_timelines(tmp_path, copies)`, used by Tasks 4 and 5.

- [ ] **Step 1: Write the failing tests**

**`tests/test_gui_timeline_lanes.py`, edit 1: The imports the new tests need.** Replace:

```python
import numpy as np
import pytest

import timelineview

pytestmark = pytest.mark.gui
```

with:

```python
import os

import numpy as np
import pytest
from PyQt5.QtWidgets import (QGraphicsLineItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsSimpleTextItem,
                             QVBoxLayout, QWidget)

import timelineview
from lss_core import timeline as timelinemod
from lss_core.experiment import Experiment
from test_point_times_once import long_nx

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
```

**Append to `tests/test_gui_timeline_lanes.py`:**

```python
# ---- #477: each lane a group of items kept by key (Task 3)


def _host(qapp, size=(1500, 700)):
    """A TimelineView in a shown window of ``size``, laid out."""
    w = QWidget()
    lay = QVBoxLayout(w)
    v = timelineview.TimelineView(w)
    lay.addWidget(v)
    w.resize(*size)
    w.show()
    for _ in range(5):
        qapp.processEvents()
    return w, v


def _drawing(v):
    """What the view draws, item by item, whatever made it: kind, box in the scene, stacking, colours, tooltip,
    visibility, and a label's text, a path's points, a thumbnail's points, a row of dots' times and tooltips."""
    out = []
    for it in v.scene().items():
        if isinstance(it, timelineview._Lane):
            continue
        r = it.sceneBoundingRect()
        z = it.zValue() + (it.parentItem().zValue() if it.parentItem() is not None else 0.0)
        extra = ()
        if isinstance(it, QGraphicsSimpleTextItem):
            extra = (it.text(), it.brush().color().name(), it.font().pointSize(), it.font().bold())
        elif isinstance(it, timelineview.HeightThumb):
            extra = (it.size, tuple(it.points), tuple(it.fit), it.ok)
        elif isinstance(it, QGraphicsPathItem):
            p = it.path()
            extra = (tuple((p.elementAt(k).x, p.elementAt(k).y) for k in range(p.elementCount())),
                     it.pen().color().name(), it.pen().widthF())
        elif isinstance(it, (QGraphicsRectItem, QGraphicsLineItem)):
            extra = (it.pen().color().name(), it.pen().widthF(), int(it.pen().style()))
            if isinstance(it, QGraphicsRectItem):
                extra += (it.brush().color().name(), it.brush().color().alpha(), int(it.brush().style()))
        elif hasattr(it, 'xs'):                                          # a row of event dots (Task 4)
            extra = (tuple(it.xs), tuple(it.tip_of(e) for e in it.events), it.y, it.r)
        out.append((type(it).__name__, round(r.x(), 6), round(r.y(), 6), round(r.width(), 6), round(r.height(), 6),
                    z, it.toolTip(), it.isVisible(), it.data(0), extra))
    return sorted(out, key=repr)


def _timelines(tmp_path, copies=(2, 3)):
    """Timelines of NX school repeated, the file growing as in a live run (one fit cache, as the window keeps)."""
    path, cache, out, exp = str(tmp_path / 'live'), {}, [], None
    for c in copies:
        long_nx(tmp_path / 'live', c)
        exp = exp.refreshed() if exp is not None else Experiment(path)
        out.append((exp, timelinemod.build(exp, fit_cache=cache)))
    return out


@needs_nx
def test_a_grown_file_is_drawn_as_a_fresh_build_and_only_its_new_items_are_made(qapp, recorder, tmp_path):
    """#477: a live tick drew the whole scene again (sc.clear(), then every item: 1.6 s at 3,000 scans). Now each
    lane keeps its items by key: the scans already drawn keep their items (the same objects), only the new scans'
    are made, and what is drawn is what a fresh build draws."""
    (_e2, tl2), (_e3, tl3) = _timelines(tmp_path)
    host, v = _host(qapp)
    v.set_timeline(tl2)
    bars = dict(v.items['scans'])
    thumbs = dict(v.items['heights'])
    made = v.made
    v.set_timeline(tl3)
    assert all(v.items['scans'][n] is bars[n] for n in bars)               # kept, not made again
    assert all(v.items['heights'][n] is thumbs[n] for n in thumbs)
    assert sorted(v.items['scans']) == list(range(1, 46))
    assert 0 < v.made - made < 200                                           # about 14 items a copy's scan
    other, fresh = _host(qapp)
    fresh.set_timeline(tl3)
    assert _drawing(v) == _drawing(fresh)
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_an_overlay_redraws_its_own_lane_only(qapp, recorder, tmp_path):
    """#477: turning the Environment lane, the dose or the reduced lane on or off drew the whole scene again; now
    only that lane, and the drawing is a fresh build's."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    bars = dict(v.items['scans'])
    made = v.made
    v.set_env(timelinemod.column_track(exp, 'Monc'))
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    assert len(v.items['env']) == 30 and v.made - made == 30 + 1                 # a path per scan, and its label

    def scale(n):
        return timelinemod.DoseScale(n, 1.0e13, 'intensity'), 'photons/mm2'
    track = timelinemod.dose_track(exp, tl, (1.0, 0.02), scale_of=scale)
    made = v.made
    v.set_dose(track)
    assert v.made - made == len(track.rows) == len(v.items['dose']) > 0
    v.set_reduced(timelinemod.reduced_items(tl, []))                         # the series not reduced yet
    made = v.made
    v.set_reduced(v.reduced)                                                 # the same items: nothing made
    assert v.made == made
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    other, fresh = _host(qapp)
    fresh.env, fresh.dose, fresh.reduced = v.env, v.dose, v.reduced
    fresh.set_timeline(tl)
    assert _drawing(v) == _drawing(fresh)
    v.set_env(None)
    v.set_dose(None)
    assert v.items['env'] == [] and v.items['dose'] == []
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_lane_resize_moves_the_lanes_and_draws_as_a_fresh_build(qapp, recorder, tmp_path):
    """#477: a taller tab gives taller lanes (#322); the lanes now move as groups and what depends on a lane's
    height is placed again where it is (the thumbnails resized), as a fresh build at that size draws it."""
    ((exp, tl),) = _timelines(tmp_path, (2,))
    host, v = _host(qapp, (1500, 520))
    v.env = timelinemod.column_track(exp, 'Monc')
    v.set_timeline(tl)
    bars, thumbs, lanes = dict(v.items['scans']), dict(v.items['heights']), v.lanes
    host.resize(1500, 700)
    for _ in range(5):
        qapp.processEvents()
    assert v.lanes != lanes and v.is_fitted()
    assert all(v.items['scans'][n] is bars[n] for n in bars)
    assert all(v.items['heights'][n] is thumbs[n] and thumbs[n].size == v.thumb for n in thumbs)
    other, fresh = _host(qapp, (1500, 700))
    fresh.env = v.env
    fresh.set_timeline(tl)
    assert fresh.lanes == v.lanes and _drawing(v) == _drawing(fresh)
    host.close()
    other.close()
    assert recorder.exceptions == []


@needs_nx
def test_an_update_keeps_the_zoom_unless_the_whole_file_was_shown(qapp, recorder, tmp_path):
    """#477: every live tick showed the whole file again (Fit all), so a zoom to look closer was lost at the next
    tick. Now the zoom and the scroll are kept; at Fit all, the whole file is shown again, its new scans too."""
    (_e2, tl2), (_e3, tl3), (_e4, tl4) = _timelines(tmp_path, (2, 3, 4))
    host, v = _host(qapp)
    v.set_timeline(tl2)
    assert v.is_fitted()
    v.zoom(8.0)
    keep = v.transform().m11(), v.horizontalScrollBar().value()
    v.set_timeline(tl3)
    assert (v.transform().m11(), v.horizontalScrollBar().value()) == keep and not v.is_fitted()
    v.fit_all()
    v.set_timeline(tl4)
    assert v.is_fitted() and v.visible_span() == pytest.approx(1.04 * v.span, rel=1e-6)
    host.close()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py`

Expected: 4 failed, 1 passed: `AttributeError: 'TimelineView' object has no attribute 'made'` (two) and
`... 'is_fitted'` (two) (the dry run: 4 failed, 1 passed, those four `AttributeError`s).

- [ ] **Step 3: The lanes as groups**

**`timelineview.py`, edit 1: The building: each lane a group of entries kept by key.** Replace everything from the line `    def fit_lanes(self):` up to, not including, the line `    def contextMenuEvent(self, ev):`, with:

```python
    def fit_lanes(self, declutter=True):
        """Share the view's height out among the lanes (lane_heights); the thumbnails follow their lanes. True
        when the lanes changed: then each lane's group moves to its new top, and what depends on a lane's height
        is placed again where it is (#477: nothing is made again but the sx line's and the environment's paths,
        whose scale follows the height). ``declutter``: False when a fit follows (resizeEvent)."""
        bar = self.horizontalScrollBar().sizeHint().height()     # kept free whether or not the bar shows
        avail = self.height() - 2 * self.frameWidth() - bar
        lanes = lane_heights(avail - total_height())
        if lanes == self.lanes:
            return False
        self.lanes = lanes
        hh = {k: h for k, _l, h in lanes}
        th, rh = hh['height'] - HEIGHT_PAD, hh['reduced'] - REDUCED_PAD
        self.thumb = (int(round(th * THUMB_ASPECT)), th)
        self.rthumb = (int(round(rh * THUMB_ASPECT)), rh)
        self.lanesChanged.emit()
        if self.timeline is not None and self._frame is not None:
            for name, lane in self.groups.items():
                lane.setPos(0, self._group_y(name))
            self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
            self._draw(self.timeline)
            if declutter:
                self.declutter()
            self.viewport().update()
        return True

    def is_fitted(self):
        """True while the whole file is shown (Fit all, and not zoomed since)."""
        return abs(self.visible_span() - 1.04 * self.span) < 1e-6 * self.span + 1

    # ---- building (#477: each lane is a group of items kept by key, so that a live tick makes only the new
    # scans' items, an overlay turned on or off redraws its own lane, and a lane resized moves as one)

    def clear(self):
        """Nothing drawn: the scene emptied, the lanes and what they held forgotten."""
        self.scene().clear()
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self._band = self._drag = None
        self.timeline = None
        self._order, self._starts = [], []
        self.crowd = []
        self.items = self._no_items()

    @staticmethod
    def _no_items():
        return {'scans': {}, 'heights': {}, 'events': [], 'steps': [], 'gaps': [], 'notes': [], 'set_zero': [],
                'dose': [], 'reduced': [], 'env': [], 'sx_path': []}

    def _drop(self):
        """Every lane's items removed (another file, or a file that now starts earlier: every x moves)."""
        sc = self.scene()
        for lane in self.groups.values():
            sc.removeItem(lane)
        for item in self._extra_crowd:
            if item.scene() is sc:
                sc.removeItem(item)
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self.crowd = []
        self.items = self._no_items()

    def set_timeline(self, tl, notes=()):
        """Draw ``tl``. #477: what is drawn already and is the same is kept, so that a live tick makes only the new
        scans' items (and those of a scan that grew). The zoom and the scroll are kept, unless the whole file was
        shown (then the whole file is shown again, its new scans too) or the file is another one."""
        from lss_core import timeline as timelinemod
        fitted = self.timeline is None or self._frame is None or self.is_fitted()
        keep = self.transform(), self.horizontalScrollBar().value()
        self.timeline = tl
        self.notes = list(notes)
        self.answer_of = timelinemod.answers(self.notes)
        order = sorted(tl.spans, key=lambda s: s.t0)
        self._order, self._starts = order, [s.t0 for s in order]
        t0, t1 = tl.range()
        if t0 is None:
            self._drop()
            self.t0, self.span = 0.0, 1.0
            return
        times = [e.t for e in tl.events if e.t == e.t]           # events after the last scan too (macro loads)
        t0, t1 = min([t0] + times), max([t1] + times)
        self.offset = tl.utc_offset
        frame = (t0, self.offset)                                # every x and every tooltip's clock depend on it
        if frame != self._frame:
            self._drop()
            self._frame, fitted = frame, True
        self.t0, self.span = t0, max(t1 - t0, 1.0)
        self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
        self._draw(tl)
        if fitted:
            self.fit_all()
        else:
            self.setTransform(keep[0])
            self.horizontalScrollBar().setValue(keep[1])
            self.declutter()
            self.viewport().update()

    def _draw(self, tl):
        """Every lane of ``tl`` drawn by key (_sync); ``items`` and ``crowd`` from what is drawn."""
        self.items = self._no_items()
        self._crowds = {}
        self._grid()
        self._gaps(tl)
        self._scans(tl)
        self._reduced()
        self._env()
        self._heights(tl)
        self._steps(tl)
        self._dose(tl)
        self._events(tl)
        self._notes()
        self._gather()

    def _redraw(self, name):
        """Lane ``name`` alone drawn again (an overlay turned on or off: 'env', 'dose', 'reduced'), the rest kept."""
        {'env': self._env, 'dose': lambda: self._dose(self.timeline), 'reduced': self._reduced}[name]()
        self._gather()
        self.declutter()
        self.viewport().update()

    def _gather(self):
        self.crowd = [it for name in sorted(self._crowds) for it in self._crowds[name]] + list(self._extra_crowd)

    # the groups' stacking (the lane separators lowest, the gaps' hatching under the lanes, the dose over the sx line,
    # the "set sh 0" and session lines over everything), and where each group's origin is
    GROUP_Z = {'grid': -10, 'gaps': -5, 'dose': 2, 'lines': 5}

    def _group_y(self, name):
        if name == 'grid':
            return 0.0
        if name in ('gaps', 'lines'):
            return float(AXIS_H)                                # across every lane, from the axis down
        return float(self.lane_top('sx' if name == 'dose' else name)[0])

    def _lane(self, name):
        lane = self.groups.get(name)
        if lane is None:
            lane = self.groups[name] = _Lane(name)
            lane.setZValue(self.GROUP_Z.get(name, 0))
            lane.setPos(0, self._group_y(name))
            self.scene().addItem(lane)
        return lane

    def _sync(self, name, pairs):
        """Lane ``name`` holds the entries of ``pairs`` ([(key, make)], in drawing order): an entry already drawn
        under its key is kept as it is, the others are made (``make(lane)`` returns their items, made with the
        lane's group as parent), and entries no longer wanted are removed. A key holds everything its entry is
        drawn from. Returns the entries' items, in the order of ``pairs``."""
        lane = self._lane(name)
        seen, keyed = {}, []
        for key, make in pairs:
            n = seen[key] = seen.get(key, -1) + 1                # the same key twice: two entries
            keyed.append(((key, n), make))
        wanted = dict(keyed)
        sc = self.scene()
        for key in [k for k in lane.entries if k not in wanted]:
            for item in lane.entries.pop(key):
                sc.removeItem(item)
        out = []
        for key, make in keyed:
            got = lane.entries.get(key)
            if got is None:
                got = lane.entries[key] = list(make(lane))
                self.made += len(got)
            out.append(got)
        return out

    @staticmethod
    def _v(x):
        """A number in a key: NaN as None (NaN equals nothing, so its entry would be made again every time)."""
        return None if isinstance(x, float) and x != x else x

    @staticmethod
    def _pen(colour, width=1.0, style=Qt.SolidLine):
        p = QPen(QColor(colour), width, style)
        p.setCosmetic(True)                                     # the same width at every zoom
        return p

    def _x(self, t):
        return t - self.t0

    _fonts = {}

    def _label(self, text, x, y, colour='#333333', tip='', size=8, bold=False, crowd=False, parent=None):
        """A label of fixed size at (x, y) of ``parent`` (a lane's group; None: the scene); ``crowd``: one of many
        along a row, shown only where it clears the one before it at the current zoom (#306)."""
        item = QGraphicsSimpleTextItem(text, parent)
        f = self._fonts.get((size, bold))
        if f is None:
            f = self._fonts[(size, bold)] = QFont()
            f.setPointSize(size)
            f.setBold(bold)
        item.setFont(f)
        item.setBrush(QBrush(QColor(colour)))
        item.setPos(x, y)
        item.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        if tip:
            item.setToolTip(tip)
        if parent is None:
            self.scene().addItem(item)
        if crowd:
            item._crowd = True
            if parent is None:
                self._extra_crowd.append(item)
                self.crowd.append(item)
        return item

    def _crowd_of(self, name, entries):
        self._crowds[name] = [it for items in entries for it in items if getattr(it, '_crowd', False)]

    def declutter(self):
        """#306: from left to right, an item is shown only if its box (in pixels) clears, by CROWD_GAP, every item
        already shown that it could reach: labels at different heights (the sx values sit at their own height)
        are compared too. The items keep their pixel size, so only the zoom changes their spacing: called after
        every zoom and resize."""
        m = self.transform().m11()
        boxes = []
        for item in self.crowd:
            try:
                p = item.scenePos()
                r = item.boundingRect()
            except RuntimeError:                       # the scene was cleared
                continue
            boxes.append((p.x() * m, p.y(), r.width(), r.height(), item))
        boxes.sort(key=lambda b: b[0])
        shown = []                                     # (left, top, right, bottom) of the items shown, in reach
        g = CROWD_GAP
        for x, y, w, h, item in boxes:
            shown = [b for b in shown if b[2] + g > x]   # the ones ending before x can no longer overlap
            free = all(not (y < b[3] and b[1] < y + h) for b in shown)
            item.setVisible(free)
            if free:
                shown.append((x, y, x + w, y + h))

    def _marker(self, x, y, r, colour, tip, data=None, outline=None, parent=None):
        item = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r, parent)
        item.setPos(x, y)
        item.setBrush(QBrush(QColor(colour)))
        item.setPen(self._pen(outline or colour))
        item.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        item.setToolTip(tip)
        if data is not None:
            item.setData(0, data)
            item.setCursor(Qt.PointingHandCursor)
        if parent is None:
            self.scene().addItem(item)
        return item

    def _grid(self):
        pairs = []
        for key, _label, _lh in self.lanes[1:]:                 # lane separators
            y, _ = self.lane_top(key)
            pairs.append((('separator', y), lambda lane, y=y: [QGraphicsLineItem(-1e9, y, 1e9, y, lane)]))
        for (line,) in self._sync('grid', pairs):
            line.setPen(self._pen('#e0e0e0'))

    def _gaps(self, tl):
        tall = self.total_height() - AXIS_H
        gaps = tl.of_kind('gap')
        pairs = [(('gap', e.t, e.duration, e.text, e.after_scan), lambda lane, e=e: self._make_gap(e, tall, lane))
                 for e in gaps]
        self.items['gaps'] = [items[0] for items in self._sync('gaps', pairs)]
        for e, r in zip(gaps, self.items['gaps']):              # across every lane: as tall as they are now
            if r.rect().height() != tall:
                r.setRect(self._x(e.t), 0, e.duration or 0.0, tall)

    def _make_gap(self, e, tall, lane):
        r = QGraphicsRectItem(self._x(e.t), 0, e.duration or 0.0, tall, lane)
        r.setPen(QPen(Qt.NoPen))
        r.setBrush(QBrush(QColor(0, 0, 0, 18), Qt.BDiagPattern))
        r.setToolTip('%s (after scan %d): the chamber opened, the hutch entered or the session paused; a gap '
                     'alone does not mean a new sample' % (e.text, e.after_scan))
        return [r]

    def _scans(self, tl):
        _y, h = self.lane_top('scans')
        pairs = [(('scan', s.scan, s.command, s.t0, s.t1, s.points, s.aborted, s.kind, h),
                  lambda lane, s=s: self._make_scan(s, h, lane)) for s in tl.spans]
        self.items['scans'] = {s.scan: items[0] for s, items in zip(tl.spans, self._sync('scans', pairs))}

    def _make_scan(self, s, h, lane):
        c = QColor(KIND_COLOURS.get(s.kind, KIND_COLOURS['other']))
        if s.aborted:
            c.setAlpha(90)
        r = QGraphicsRectItem(self._x(s.t0), 6, max(s.t1 - s.t0, 1.0), h - 12, lane)
        r.setBrush(QBrush(c))
        r.setPen(self._pen(c.darker(130).name()))
        r.setToolTip('S# %d  %s\n%d points, %s%s, %s to %s (local clock). Click: select the scan.'
                     % (s.scan, s.command, s.points, s.kind, ', aborted' if s.aborted else '', self.when(s.t0),
                        self.clock(s.t1, True) if self.day(s.t1) == self.day(s.t0) else self.when(s.t1)))
        r.setData(0, ('scan', s.scan))
        r.setCursor(Qt.PointingHandCursor)
        return [r]

    def _heights(self, tl):
        tw, th = self.thumb
        v = self._v
        pairs = []
        for hs in tl.heights:
            f = hs.fit
            params = None if f.params is None else tuple(float(p) for p in f.params)
            key = ('height', hs.scan, hs.t, f.ok, f.message, v(f.fwhm), v(f.fwhm_err), v(f.p), v(f.p_err),
                   v(f.chi2_dof), v(f.gaussian_chi2_dof), params, v(hs.sx), 0 if hs.x is None else len(hs.x))
            pairs.append((key, lambda lane, hs=hs: self._make_height(hs, lane)))
        got = self._sync('height', pairs)
        for hs, (tick, item, label) in zip(tl.heights, got):     # at the lane's height: resized where they are
            if item.size != (tw, th):
                x = self._x(hs.t)
                item.set_size((tw, th))
                tick.setLine(x, 4, x, 4 + th)
                label.setPos(x, 4 + th + 2)
            self.items['heights'][hs.scan] = item
        self._crowd_of('height', got)

    def _make_height(self, hs, lane):
        tw, th = self.thumb
        f = hs.fit
        x = self._x(hs.t)
        if f.ok:
            tip = ('S# %d, sample-height scan (sx %s mm): %s. Grey: Pilatus/Monc; purple: the super-Gaussian. '
                   'A usable scan is wide (about 65 µm or more) and flatter than a Gaussian, p > 2 (owner, F78); '
                   'no verdict is drawn: the thresholds are the owner\'s to give. Click: open the scan with its fit.'
                   % (hs.scan, hs.sx, f.summary('µm', 1000.0)))
            text = '%.0f µm · p %.1f' % (f.fwhm * 1000.0, f.p)
        else:
            tip = 'S# %d, sample-height scan: %s. Click: open the scan.' % (hs.scan, f.message)
            text = 'no beam'
        data = ('scan', hs.scan)
        tick = QGraphicsLineItem(x, 4, x, 4 + th, lane)
        tick.setPen(self._pen('#c5b0e0' if f.ok else '#d0d0d0', 1.0))
        tick.setToolTip(tip)                       # #306: every scan marked, whether or not its thumbnail fits
        tick.setData(0, data)
        tick.setZValue(-1)
        item = HeightThumb(hs.x, hs.y, f.model if f.ok else None, f.ok, (tw, th))
        item.setParentItem(lane)
        item.setPos(x, 4)
        item.setToolTip(tip)
        item.setData(0, data)
        item.setCursor(Qt.PointingHandCursor)
        item._crowd = True
        label = self._label(text, x, 4 + th + 2, colour='#333333' if f.ok else '#8c8c8c', tip=tip, size=7,
                            crowd=True, parent=lane)
        return [tick, item, label]

    def _steps(self, tl, motor='Sample_X'):
        _y, h = self.lane_top('sx')
        track = tl.positions.get(motor, [])
        self._sx_y = None
        if not track:
            self._sync('sx', [(('no sx', h), lambda lane: [self._label('no sx in this file', 4, 14, colour='#8c8c8c',
                                                                         parent=lane)])])
            self._crowds['sx'] = []
            return
        lo, hi = min(v for _n, _t, v in track), max(v for _n, _t, v in track)
        scale = (h - 18) / (hi - lo) if hi > lo else 0.0

        def ypos(v):                                            # in the lane (its group's origin is its top)
            return h - 8 - (v - lo) * scale if scale else h / 2.0
        self._sx_y = ypos
        geometry = (lo, hi, h)                                  # what the path's corners depend on
        end = max(s.t1 for s in tl.spans)
        pairs = [(('path', tuple(track), end, geometry), lambda lane: self._make_sx_path(track, end, ypos, lo, hi, lane)),
                 (('first', track[0]), lambda lane: [self._label(self.mm(track[0][2]), self._x(track[0][1]),
                                                                           ypos(track[0][2]) - 14, colour='#666666',
                                                                           crowd=True, parent=lane)])]
        pairs += [(('step', st.scan, st.old, st.new, st.t_before, st.t_after),
                   lambda lane, st=st: [self._make_step(st, ypos, lane)]) for st in tl.steps]
        got = self._sync('sx', pairs)
        self.items['sx_path'] = got[0]
        self.items['steps'] = [items[0] for items in got[2:]]
        for value, (label,) in zip([track[0][2]] + [st.new for st in tl.steps], got[1:]):   # at the lane's scale
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
        self._crowd_of('sx', got[1:])

    def _make_sx_path(self, track, end, ypos, lo, hi, lane):
        path = QPainterPath()
        path.moveTo(self._x(track[0][1]), ypos(track[0][2]))
        for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
            path.lineTo(self._x(tb), ypos(va))
            path.lineTo(self._x(tb), ypos(vb))
        path.lineTo(self._x(end), ypos(track[-1][2]))
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#444444', 1.5))
        item.setToolTip('sx (Sample_X) at the start of each scan, from its #P line, %g to %g mm: a move between '
                        'scans is dated only to the interval between them (research §3)' % (lo, hi))
        return [item]

    def _make_step(self, st, ypos, lane):
        tip = ('sx %g → %g mm before S# %d, between %s and %s (local clock); a large sx move calls for a new '
               'sample-height scan (owner, F78)' % (st.old, st.new, st.scan, self.clock(st.t_before, True),
                                                   self.clock(st.t_after, True)))
        return self._label(self.mm(st.new), self._x(st.t_after), ypos(st.new) - 14, tip=tip, crowd=True, parent=lane)

    @staticmethod
    def mm(v):
        """An sx label: millimetres to 10 µm (24.0001 → 24.00; the tooltip keeps every digit)."""
        return '%.2f' % float(v)

    def set_reduced(self, items):
        """The reduced lane's items (lss_core.timeline.reduced_items), redrawn (that lane alone, #477)."""
        self.reduced = list(items or [])
        if self.timeline is not None and self._frame is not None:
            self._redraw('reduced')

    def _reduced(self):
        """Each saved result as a thumbnail at its scans' start, a bar under it
        to their end; placeholders for series not reduced (research §4)."""
        _y, h = self.lane_top('reduced')
        self.items['reduced'] = []
        if not self.reduced:
            self._sync('reduced', [(('nothing saved', h), lambda lane: [self._label('nothing saved yet', 4, 14,
                                                                                     colour='#8c8c8c', parent=lane)])])
            self._crowds['reduced'] = []
            return
        pairs = [(('result', it.rid, it.kind, it.label, it.version, tuple(it.scans), it.t0, it.t1, it.stale, it.origin,
                   it.note, it.saved, it.series, it.placeholder),
                  lambda lane, it=it: self._make_result(it, h, lane)) for it in self.reduced]
        got = self._sync('reduced', pairs)
        for bar, thumb in got:                                  # at the lane's height: resized where they are
            thumb.set_size(self.rthumb)
            if bar.rect().y() != h - 6:
                r = bar.rect()
                bar.setRect(r.x(), h - 6, r.width(), 3)
        self.items['reduced'] = [items[1] for items in got]
        self._crowd_of('reduced', got)

    def _make_result(self, it, h, lane):
        scans = ', '.join(str(n) for n in it.scans)
        if it.placeholder:
            tip = ('%s series %s (S# %s): %s. Click: select its first scan.'
                   % (it.kind, it.series, scans, it.placeholder))
            data = ('scan', it.scans[0])
        else:
            tip = ('%s %s v%d (%s), S# %s, saved %s%s%s%s. Click: open it%s.'
                   % (it.rid, it.kind, it.version, it.label or '-', scans, it.saved,
                      ', automatically' if it.origin == 'auto' else '',
                      '; out of date: its scans have grown since' if it.stale else '',
                      '\nNote: ' + it.note if it.note else '',
                      ' on the Compare tab' if it.kind == 'reflectivity' else ' (its scans are selected)'))
            data = ('result', it.rid)
        bar = QGraphicsRectItem(self._x(it.t0), h - 6, max(self._x(it.t1) - self._x(it.t0), 1e-9), 3, lane)
        bar.setBrush(QBrush(QColor('#bdbdbd')))
        bar.setPen(QPen(Qt.NoPen))
        bar.setToolTip(tip)
        thumb = ResultThumb(it, self.rthumb)
        thumb.setParentItem(lane)
        thumb.setPos(self._x(it.t0), 4)
        thumb.setToolTip(tip)
        thumb.setData(0, data)
        thumb.setCursor(Qt.PointingHandCursor)
        thumb._crowd = True
        return [bar, thumb]

    def set_env(self, track):
        """The environment lane's column (lss_core.timeline.column_track), or None: that lane alone redrawn (#477)."""
        self.env = track
        if self.timeline is not None and self._frame is not None:
            self._redraw('env')

    def _env(self):
        """The chosen column as a strip chart, one line per scan (no line drawn
        across the time between scans), scaled to the lane."""
        import numpy as np
        _y, h = self.lane_top('env')
        tr = self.env
        self.items['env'] = []
        if tr is None:
            self._sync('env', [(('none', h), lambda lane: [self._label(
                'choose a column above (F75: tensiometer, barrier, O₂ when the macros write them)', 4, 18,
                colour='#8c8c8c', parent=lane)])])
            return
        good = np.isfinite(tr.y) & np.isfinite(tr.t)
        if not good.any():
            self._sync('env', [(('empty', tr.name, h), lambda lane: [self._label(
                '%s: no values with a time' % tr.name, 4, 18, colour='#8c8c8c', parent=lane)])])
            return
        lo, hi = float(np.min(tr.y[good])), float(np.max(tr.y[good]))
        scale = (h - 14) / (hi - lo) if hi > lo else 0.0
        unit = ' %s' % tr.unit if tr.unit else ''
        tip = ('%s%s, %.4g to %.4g, at the middle of each point\'s count, from the SPEC columns (%d points); '
               'one line per scan' % (tr.name, unit, lo, hi, int(good.sum()))) + (
               '\n' + '; '.join(tr.notes) if tr.notes else '')
        ts, vs, ns = tr.t[good], tr.y[good], tr.scans[good]
        order = np.argsort(ns, kind='stable')                   # each scan's points together, in their order
        ts, vs, ns = ts[order], vs[order], ns[order]
        cut = np.flatnonzero(np.diff(ns)) + 1
        geometry = (tr.name, unit, lo, hi, h)
        pairs = [(('label', geometry, tip), lambda lane: [self._label('%s%s  %.4g – %.4g' % (tr.name, unit, lo, hi), 4,
                                                                      1, colour='#00838f', tip=tip, size=7,
                                                                      parent=lane)])]
        runs = list(zip(np.split(ts, cut), np.split(vs, cut), np.split(ns, cut)))
        for t, v, n in runs:
            key = ('scan', int(n[0]), len(t), float(t[0]), float(t[-1]), float(np.sum(v)), geometry)
            pairs.append((key, lambda lane, t=t, v=v: [self._make_env(t, v, lo, scale, h, lane)]))
        got = self._sync('env', pairs)
        for (t, v, n), (item,) in zip(runs, got[1:]):           # the tooltip says how many points: kept up to date
            text = 'S# %d · %s' % (int(n[0]), tip)
            if item.toolTip() != text:
                item.setToolTip(text)
            self.items['env'].append(item)

    def _make_env(self, ts, vs, lo, scale, h, lane):
        path = QPainterPath()
        for k, (t, v) in enumerate(zip(ts.tolist(), vs.tolist())):
            py = h - 7 - (v - lo) * scale if scale else h / 2.0
            (path.moveTo if k == 0 else path.lineTo)(self._x(t), py)
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#00838f', 1.4))
        return item

    def set_dose(self, track):
        """Colour the sx line by the dose each spot has received (F107), or
        not (None): that overlay alone redrawn (#477)."""
        self.dose = track
        if self.timeline is not None and self._frame is not None:
            self._redraw('dose')

    def _dose(self, tl):
        """Each scan's span over the sx line, coloured by its spot's dose so far
        as a fraction of the burn test's dose to a 5 % change
        (lss_core.timeline.dose_colour: teal 0, yellow 50 %, red 100 %, dark red
        200 % and above; grey without a scale)."""
        pairs = []
        tr = self.dose
        rows = tr.rows if tr is not None and self._sx_y is not None else []
        v = self._v
        for r in rows:
            sc = tr.scales.get(r.burn) if r.burn is not None else None
            scale = None if sc is None else (sc.dose, sc.quantity, sc.lower_bound, sc.note)
            key = ('dose', r.scan, r.t0, r.t1, r.sx, r.spot, r.dose, r.cumulative, v(r.fraction), r.burn, r.own,
                   scale, tr.unit)
            pairs.append((key, lambda lane, r=r: [self._make_dose(r, tr, lane)]))
        self.items['dose'] = [items[0] for items in self._sync('dose', pairs)]
        for r, line in zip(rows, self.items['dose']):          # on the sx line, at its scale
            y = self._sx_y(r.sx)
            if line.line().y1() != y:
                line.setLine(self._x(r.t0), y, self._x(r.t1), y)

    def _make_dose(self, r, tr, lane):
        from lss_core import timeline as timelinemod
        y = self._sx_y(r.sx)
        line = QGraphicsLineItem(self._x(r.t0), y, self._x(r.t1), y, lane)
        line.setPen(self._pen(QColor(*timelinemod.dose_colour(r.fraction)), 5.0))
        sc = tr.scales.get(r.burn) if r.burn is not None else None
        line.setToolTip('S# %d at sx %g mm (spot %d): %.3g %s during the scan, %.3g at this spot so far%s'
                        % (r.scan, r.sx, r.spot + 1, r.dose, tr.unit, r.cumulative,
                           ('\n= %s%.0f %% of %s%s' % ('≤ ' if sc.lower_bound else '', 100 * r.fraction,
                                                      sc.describe(tr.unit),
                                                      '' if r.own else ' (the nearest burn in time: this sample '
                                                                       'has none of its own)'))
                           if sc is not None and r.fraction is not None else '\nno burn test to scale it by'))
        line.setData(0, r.scan)
        return line

    def _events(self, tl):
        tall = self.total_height() - AXIS_H
        v = self._v
        pairs, shown = [], []
        for e in tl.events:
            if e.kind == 'gap':
                continue
            answer = self.answer_of(e) if e.kind == 'set-zero' else ''
            key = ('event', e.kind, v(e.t), e.after_scan, e.text, e.motor, v(e.old), v(e.new), answer)
            pairs.append((key, lambda lane, e=e, answer=answer: self._make_event(e, answer, tall, lane)))
            shown.append(e)
        got = self._sync('events', pairs)
        for e, items in zip(shown, got):
            if e.kind in ('set-zero', 'session') and items[0].line().y2() != tall:    # across every lane
                x = self._x(e.t)
                items[0].setLine(x, 0, x, tall)
            self.items['events'].append(items[0])
            if e.kind == 'set-zero':
                self.items['set_zero'].append((e, items[0], items[1]))
        self._crowd_of('events', got)

    def _make_event(self, e, answer, tall, lane):
        """The items of event ``e``: the first is its line, marker or "×"; a set-zero's and a re-reference's label
        next. The lines across every lane belong to the 'lines' group (its origin is below the axis)."""
        y = 0                                                  # the events lane is the first: its top is the axis
        x = self._x(e.t)
        colour = EVENT_COLOURS.get(e.kind, '#555555')
        local = self.clock(e.t, True)
        if e.kind == 'set-zero':
            if answer == 'same sample':
                colour = '#8c8c8c'
            style = Qt.DashLine if not answer else Qt.SolidLine
            line = QGraphicsLineItem(x, 0, x, tall, self._lane('lines'))
            line.setPen(self._pen(colour, 1.6, style))
            tip = ('%s: %s reset from %g to 0 at %s (after scan %d). "set sh 0" is almost always a new sample, '
                   'occasionally the same one after conditions changed (owner, F83). %s Right-click to answer; '
                   'the answer is kept in the workbook as a note.' %
                   (e.text, e.motor, e.old, local, e.after_scan,
                    ('Answered: %s.' % answer) if answer else 'Not answered yet: a guess to confirm.'))
            line.setToolTip(tip)
            line.setData(0, ('set-zero', e.t, e.after_scan))
            lab = self._label(answer or 'new sample?', x + 0, y + 2, colour=colour, tip=tip, bold=True, crowd=True,
                              parent=lane)
            lab.setData(0, ('set-zero', e.t, e.after_scan))
            return [line, lab]
        if e.kind == 'reset':
            tip = ('%s at %s (after scan %d): re-referenced by %+.1f µm' %
                   (e.text, local, e.after_scan, 1000.0 * (e.shift or 0.0)))
            return [self._marker(x, y + 26, 3.5, colour, tip, parent=lane),
                    self._label('%+.1f µm' % (1000.0 * (e.shift or 0.0)), x, y + 30, colour=colour, tip=tip, size=7,
                                crowd=True, parent=lane)]
        if e.kind == 'abort':
            tip = '%s at %s (scan %d)' % (e.text, local, e.after_scan)
            return [self._label('×', x, y + 16, colour=colour, tip=tip, size=10, bold=True, crowd=True, parent=lane)]
        if e.kind == 'session':
            line = QGraphicsLineItem(x, 0, x, tall, self._lane('lines'))
            line.setPen(self._pen(colour, 1.0, Qt.DotLine))
            line.setToolTip('%s before scan %d' % (e.text, e.after_scan + 1))
            return [line]
        tip = '%s at %s (%s)' % (e.text, local, 'file header' if e.after_scan == 0 else       # a macro file loaded
                                  'after scan %d' % e.after_scan)
        return [self._marker(x, y + 40, 2.0, colour, tip, parent=lane)]

    def _notes(self):
        _y, h = self.lane_top('notes')
        pairs = [(('note', n.rid, n.version, n.t0, n.t1, n.label, n.text, h), lambda lane, n=n: self._make_note(n, h, lane))
                 for n in self.notes if not n.event]               # an answer: shown on its event
        got = self._sync('notes', pairs)
        self.items['notes'] = [items[-1] for items in got]
        self._crowd_of('notes', got)

    def _make_note(self, n, h, lane):
        x = self._x(n.t0)
        tip = '%s\n%s\n(note %s v%d in the workbook, at %s)' % (n.label, n.text, n.rid, n.version,
                                                                 self.clock(n.t0, True))
        out = []
        if n.t1 is not None and n.t1 > n.t0:
            r = QGraphicsRectItem(QRectF(x, 4, n.t1 - n.t0, h - 8), lane)
            r.setPen(QPen(Qt.NoPen))
            r.setBrush(QBrush(QColor(255, 230, 120, 120)))
            r.setToolTip(tip)
            out.append(r)
        box = self._label(n.label[:40], x, 8, colour='#5a4500', tip=tip, crowd=True, parent=lane)
        box.setData(0, ('note', n.rid))
        return out + [box]

```

**`timelineview.py`, edit 2: The lane group, before HeightThumb.** Replace:

```python
class HeightThumb(QGraphicsItem):
```

with:

```python
class _Lane(QGraphicsItem):
    """A lane's items, as its children (#477), at the lane's top: a lane resized moves as one, and an overlay turned
    on or off redraws its own lane. Draws nothing itself. ``entries``: {key: [items]}, each entry made once and kept
    while its key (everything it is drawn from) is wanted (TimelineView._sync)."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.entries = {}
        self.setFlag(QGraphicsItem.ItemHasNoContents)

    def boundingRect(self):
        return QRectF()

    def paint(self, painter, option, widget=None):
        pass


class HeightThumb(QGraphicsItem):
```

**`timelineview.py`, edit 3: HeightThumb keeps what it is drawn from, and is resized where it is.** Replace:

```python
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.size = (int(size[0]), int(size[1]))
        self.points, self.fit = self._map(x, y, model, self.size)
        self._polys = self._polygons()
        self.ok = ok
```

with:

```python
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self._source = (x, y, model)
        self.size = (int(size[0]), int(size[1]))
        self.points, self.fit = self._map(x, y, model, self.size)
        self._polys = self._polygons()
        self.ok = ok

    def set_size(self, size):
        """Drawn at ``size`` (px) where it is (#477: the lanes' heights changed; the thumbnail is not made again)."""
        size = (int(size[0]), int(size[1]))
        if size == self.size:
            return
        self.prepareGeometryChange()
        self.size = size
        self.points, self.fit = self._map(*self._source, size)
        self._polys = self._polygons()
        self.update()
```

**`timelineview.py`, edit 4: The view's new state.** Replace:

```python
        self.items = {'scans': {}, 'heights': {}, 'events': [], 'steps': [], 'gaps': [], 'notes': [], 'set_zero': []}
        self.notes = []
```

with:

```python
        self.items = self._no_items()
        self.groups = {}                 # #477: name -> _Lane: the lanes, and 'grid', 'gaps', 'lines' across them
        self._frame = None               # #477: (t0, UTC offset) the items were drawn for; another: drawn anew
        self._crowds, self._extra_crowd = {}, []
        self.made = 0                    # #477: items made so far (a live tick makes only the new scans')
        self.notes = []
```

**`timelineview.py`, edit 5: The right-click menu finds its "set sh 0" by its time.** Replace:

```python
        if isinstance(data, tuple) and data[:1] == ('set-zero',):
            e = self.items['set_zero'][data[1]][0]
```

with:

```python
        if isinstance(data, tuple) and data[:1] == ('set-zero',):
            e = next(ev for ev, _line, _lab in self.items['set_zero'] if (ev.t, ev.after_scan) == tuple(data[1:]))
```

**`timelineview.py`, edit 6: The tab empties the view through it.** Replace:

```python
    def show_message(self, text):
        self.view.scene().clear()
        self.view.timeline = None
        self.view._order, self.view._starts = [], []
        self.view._drag = self.view._band = None
        self.set_legend(None)
```

with:

```python
    def show_message(self, text):
        self.view.clear()
        self.set_legend(None)
```

**`timelineview.py`, edit 7: A resize that a fit follows declutters once.** Replace:

```python
    def resizeEvent(self, ev):
        refit = self.timeline is not None and abs(self.visible_span() - 1.04 * self.span) < 1e-6 * self.span + 1
        super().resizeEvent(ev)
        self.fit_lanes()
```

with:

```python
    def resizeEvent(self, ev):
        refit = self.timeline is not None and self.is_fitted()
        super().resizeEvent(ev)
        self.fit_lanes(declutter=not refit)                     # a fit follows: it declutters (#477)
```

- [ ] **Step 4: Run them and the timeline's tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py \
  tests/test_gui_timeline_reduced.py tests/test_gui_timeline_live.py tests/test_gui_spec_experiment.py
```

Expected: all passed (the dry run: 32 passed). The existing timeline tests pass unchanged: `items` keeps its
form.

- [ ] **Step 5: Commit**

```bash
git add timelineview.py tests/test_gui_timeline_lanes.py
git commit -m "Timeline: each lane a group of items kept by key; a live tick makes only the new scans' items, an overlay redraws its lane, a resize moves the lanes (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 4: the level of detail

At Fit all on 3,000 scans a paint took 0.13 s (MEASURED, 3 and 4 above). Here:

- the re-referencing and macro-file markers become two rows of dots (`_Marks`, one item per row): a dot per pixel
  column, only those in view, the tooltip of the nearest within its radius and `MARK_SLOP` px (`mark_at`, shown by
  `viewportEvent`);
- the sx line is drawn in pieces of `SX_PIECE` points, each kept by key, so a live tick remakes the last piece;
- the declutter looks at the items in view and those just left of it that could reach into it, from boxes kept
  with the sorted crowd (made again when the crowd changes, a lane resize, or an sx label moving); a scroll by the
  user declutters what comes into view (`_scrolled`); a zoom, a fit and a redraw declutter once (`_still`);
- antialiasing: off for the view (bars, lines, hatching), on for the thumbnails, the dots and the sx and environment
  lines (`_SmoothPath`), decided by the look and the numbers (MEASURED 3, 12): the sx line without it was 1 px on some
  steps and 2 px on others;
- the now unused `_marker` goes, and with it the `QGraphicsEllipseItem` import.

The labels are not merged into a path: they cost 2 ms of a paint once decluttered, and a merged path is slower, not
faster (MEASURED 4).

**Files:**
- Modify: `timelineview.py` (imports, constants, new classes `_Marks` and `_SmoothPath`, `HeightThumb.paint`,
  `ResultThumb.paint`, `TimelineView.__init__`, `_gather`, `_label`, `declutter`, new `_scrolled`, `_still`,
  `mark_at`, `_marks`, `mark_tips`, `_mark_tip`, `_sx_pieces`, `_make_sx_piece`; `_events`, `_make_event`, `_steps`,
  `set_timeline`, `fit_all`, `zoom`, `fit_lanes`, `viewportEvent`, `clear`, `_drop`, `_make_env`)
- Modify: `tests/test_gui_timeline_lanes.py` (four tests appended), `tests/test_gui_timeline.py` (one line, Appendix A)

**Interfaces:**
- Consumes: Task 3's names (above).
- Produces: `SX_PIECE = 50`, `MARK_SLOP = 2`; `class _Marks(QGraphicsItem)`: `_Marks(y, r, colour, parent=None)`,
  `xs` (sorted scene x), `events`, `tip_of(event)`, `set_marks(xs, events, tip_of)`; `class
  _SmoothPath(QGraphicsPathItem)`; `TimelineView.mark_at(pos) -> (row, event) | None`, `_marks() -> [_Marks]`,
  `mark_tips() -> [str]`, `_mark_tip(event)`, `_still()` (a context manager), `_scrolled(value)`, `_crowd_x`
  (`None` or `(xs, boxes, widest)`); `items['sx_path']`: the pieces; `items['events']` no longer holds the
  re-referencing and macro markers (they are in the rows: `mark_tips()`).

- [ ] **Step 1: Write the failing tests**

**Append to `tests/test_gui_timeline_lanes.py`:**

```python
# ---- #477: the level of detail (Task 4)


def _tip_at(v, qapp, pos):
    """The tooltip a real help event at viewport point ``pos`` shows ('' for none)."""
    from PyQt5.QtCore import QEvent
    from PyQt5.QtGui import QHelpEvent
    from PyQt5.QtWidgets import QToolTip
    QToolTip.hideText()
    qapp.sendEvent(v.viewport(), QHelpEvent(QEvent.ToolTip, pos, v.viewport().mapToGlobal(pos)))
    return QToolTip.text() if QToolTip.isVisible() else ''


@needs_nx
def test_the_event_markers_are_rows_of_dots_with_their_tooltips(qapp, recorder):
    """#477: 5,800 markers (the macro files loaded, the re-references) were an item each, piled on a few hundred
    pixel columns at Fit all (15 ms of a paint, 3,000 scans). Now a row of dots each, one dot per pixel column,
    and the tooltip of the nearest dot under the cursor."""
    from PyQt5.QtCore import QPoint
    from PyQt5.QtWidgets import QGraphicsEllipseItem
    host, v = _host(qapp)
    v.set_timeline(timelinemod.build(Experiment(NX)))
    rows = v._marks()
    assert [(row.y, row.r) for row in rows] == [(26.0, 3.5), (40.0, 2.0)]
    tips = v.mark_tips()
    resets = [e for e in v.timeline.events if e.kind == 'reset']
    assert sum('re-referenced by' in t for t in tips) == len(resets) == 3
    assert len(tips) == len(resets) + len([e for e in v.timeline.events if e.kind == 'macro'])
    assert not any(isinstance(it, QGraphicsEllipseItem) for it in v.scene().items())
    e = resets[0]
    at = v.mapFromScene(e.t - v.t0, rows[0].scenePos().y() + rows[0].y)
    assert 're-referenced by' in _tip_at(v, qapp, at)
    assert v.mark_at(at)[1] is e and v.mark_at(at + QPoint(0, 8)) is None
    v.zoom(50.0)
    v.centerOn(e.t - v.t0, 50)
    at = v.mapFromScene(e.t - v.t0, rows[0].scenePos().y() + rows[0].y)
    assert v.mark_at(at + QPoint(5, 0))[1] is e and v.mark_at(at + QPoint(9, 0)) is None   # radius 3.5 + 2 px
    host.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_sx_line_is_drawn_in_pieces_that_join_up(qapp, recorder, tmp_path):
    """#477: one sx path of 4,200 points took 70 ms to paint at Fit all (3,000 scans), the same in pieces of 50
    points 8 ms. The pieces join end to start and together are the step line."""
    ((exp, tl),) = _timelines(tmp_path, (3,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    pieces = [[(p.elementAt(k).x, p.elementAt(k).y) for k in range(p.elementCount())]
              for p in (it.path() for it in v.items['sx_path'])]
    assert len(pieces) > 1 and all(len(p) <= timelineview.SX_PIECE + 1 for p in pieces)
    assert all(a[-1] == b[0] for a, b in zip(pieces, pieces[1:]))
    track, y = tl.positions['Sample_X'], v._sx_y                            # the steps, as one path drew them
    want = [(track[0][1] - v.t0, y(track[0][2]))]
    for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
        want += [(tb - v.t0, y(va)), (tb - v.t0, y(vb))]
    want.append((max(s.t1 for s in tl.spans) - v.t0, y(track[-1][2])))

    def once(points):                                                        # a path keeps no point twice running
        return [xy for k, xy in enumerate(points) if k == 0 or xy != points[k - 1]]
    assert once([pieces[0][0]] + [xy for p in pieces for xy in p[1:]]) == once(want)
    assert all(it.toolTip().startswith('sx (Sample_X)') for it in v.items['sx_path'])
    host.close()
    assert recorder.exceptions == []


def _overlaps(v, items):
    """Pairs of the shown ``items`` whose boxes (px) come closer than CROWD_GAP."""
    m = v.transform().m11()
    shown = [(it.scenePos().x() * m, it.scenePos().y(), it.boundingRect().width(), it.boundingRect().height())
             for it in items if it.isVisible()]
    g = timelineview.CROWD_GAP
    return [(a, b) for i, a in enumerate(shown) for b in shown[i + 1:]
            if not (a[0] + a[2] + g <= b[0] + 1e-6 or b[0] + b[2] + g <= a[0] + 1e-6 or a[1] + a[3] <= b[1]
                    or b[1] + b[3] <= a[1])]


@needs_nx
def test_declutter_looks_at_the_view_and_a_scroll_at_what_comes_into_it(qapp, recorder, tmp_path):
    """#477: the declutter looked at every label and thumbnail at every zoom; now at those in view (and those just
    left of it that could reach into it): the others are not drawn, and a scroll by the user declutters what comes
    into view."""
    ((exp, tl),) = _timelines(tmp_path, (4,))
    host, v = _host(qapp)
    v.set_timeline(tl)
    v.zoom(20.0)
    v.horizontalScrollBar().setValue(v.horizontalScrollBar().minimum())     # a scroll: the left end in view
    vw = v.viewport().width()

    def in_view():
        left, right = v.mapToScene(0, 0).x(), v.mapToScene(vw, 0).x()
        return [it for it in v.crowd if left <= it.scenePos().x() <= right]
    looked = []
    for it in v.crowd:                                                        # which items the declutter looks at
        it.setVisible = (lambda real, item: lambda on: (looked.append(item), real(on)))(it.setVisible, it)
    v.declutter()
    assert in_view() and set(in_view()) <= set(looked) and len(set(looked)) < len(v.crowd) / 2
    assert _overlaps(v, in_view()) == []
    looked.clear()
    v.horizontalScrollBar().setValue(v.horizontalScrollBar().maximum())     # the right end, by a scroll
    assert in_view() and set(in_view()) <= set(looked)
    assert _overlaps(v, in_view()) == []
    host.close()
    assert recorder.exceptions == []


def test_the_view_draws_without_antialiasing_and_its_curves_with_it(qapp, recorder):
    """#477: antialiasing off for the bars, lines and fills (a paint at Fit all: 41 ms without, 66 ms with it, at
    3,000 scans; on whole pixels they are crisper); the thumbnails, the dots and the sx and environment lines (1.4
    or 1.5 px wide: 1 px here and 2 px there without it) turn it on for themselves."""
    from PyQt5.QtGui import QImage, QPainter, QPainterPath
    from PyQt5.QtWidgets import QStyleOptionGraphicsItem
    host, v = _host(qapp)
    assert not v.renderHints() & QPainter.Antialiasing

    class Painter(QPainter):
        def __init__(self, device):
            super().__init__(device)
            self.hints = []

        def setRenderHint(self, hint, on=True):
            self.hints.append((hint, on))
            super().setRenderHint(hint, on)
    image = QImage(200, 100, QImage.Format_RGB32)
    path = QPainterPath()
    path.lineTo(10, 10)
    rows = timelineview._Marks(5, 2, '#9a9a9a')
    rows.set_marks([1.0, 2.0], ['a', 'b'], str)
    x, y, model, size = _cases()[0]
    for item in (timelineview.HeightThumb(x, y, model, True, size), timelineview._SmoothPath(path), rows):
        p = Painter(image)
        item.paint(p, QStyleOptionGraphicsItem())
        p.end()
        assert (QPainter.Antialiasing, True) in p.hints
    host.close()
    assert recorder.exceptions == []
```

**`tests/test_gui_timeline.py`, edit 1: The markers' tooltips are the rows' (Appendix A).** Replace:

```python
    tips = [i.toolTip() for i in v.items['events']]
```

with:

```python
    tips = [i.toolTip() for i in v.items['events']] + v.mark_tips()     # #477: the markers, rows of dots
```

- [ ] **Step 2: Run them to see them fail**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py \
  tests/test_gui_timeline.py
```

Expected: 5 failed: the four new tests (`'TimelineView' object has no attribute '_marks'`, `assert (1 > 1)` for the
pieces, the declutter looking at every item, `Antialiasing` on) and
`test_the_nx_timeline_is_drawn_when_the_tab_is_shown` (`'TimelineView' object has no attribute 'mark_tips'`)
(the dry run: 5 failed, 21 passed, those five).

- [ ] **Step 3: The level of detail**

**`timelineview.py`, edit 1: Import contextlib, numpy and QPointF.** Replace:

```python
import bisect
import time

from PyQt5.QtCore import Qt, QEvent, QRectF, pyqtSignal
```

with:

```python
import bisect
import contextlib
import time

import numpy as np
from PyQt5.QtCore import Qt, QEvent, QPointF, QRectF, pyqtSignal
```

**`timelineview.py`, edit 2: SX_PIECE and MARK_SLOP.** Replace:

```python
CROWD_GAP = 4                                 # px kept between two labels or thumbnails of one row (#306)
```

with:

```python
CROWD_GAP = 4                                 # px kept between two labels or thumbnails of one row (#306)
# #477, measured at 3,000 scans (NX school repeated, Fit all): one sx path of 4,200 points took 70 ms to paint, the
# same in pieces of 50 points 8 ms; 5,800 event markers took 15 ms as items, 4 ms as two rows of dots
SX_PIECE = 50                                 # points of the sx line per path
MARK_SLOP = 2                                 # px around an event marker that still show its tooltip
```

**`timelineview.py`, edit 3: _Marks: a row of event dots.** Replace:

```python
class HeightThumb(QGraphicsItem):
```

with:

```python
class _Marks(QGraphicsItem):
    """One row of event markers (#477: the re-references, the macro files loaded), drawn as one item: a dot of
    ``r`` px at each event's time, one per pixel column (thousands of them share a few hundred columns at Fit all),
    only those in view. ``events`` and ``tip_of(event)``: what each one says; the view shows the nearest one's
    tooltip (TimelineView.mark_at). Its box spans the whole row, so any repaint of the row draws it."""

    def __init__(self, y, r, colour, parent=None):
        super().__init__(parent)
        self.y, self.r, self.colour = float(y), float(r), QColor(colour)
        self.xs = np.zeros(0)
        self.events = []
        self.tip_of = lambda e: ''

    def set_marks(self, xs, events, tip_of):
        order = np.argsort(np.asarray(xs, float), kind='stable')
        self.xs = np.asarray(xs, float)[order]
        self.events = [events[k] for k in order]
        self.tip_of = tip_of
        self.update()

    def boundingRect(self):
        return QRectF(-1e9, self.y - self.r - 1, 2e9, 2 * self.r + 2)

    def paint(self, painter, option, widget=None):
        if not len(self.xs):
            return
        t = painter.worldTransform()
        m, dx = t.m11(), t.dx()
        reach = self.r + 1
        a = np.searchsorted(self.xs, (-reach - dx) / m)
        b = np.searchsorted(self.xs, (painter.device().width() + reach - dx) / m, 'right')
        px = np.unique(np.rint(self.xs[a:b] * m + dx))
        y = t.map(QPointF(0.0, self.y)).y()
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(self.colour, 1.0))
        painter.setBrush(QBrush(self.colour))
        for x in px.tolist():
            painter.drawEllipse(QPointF(x, y), self.r, self.r)
        painter.restore()


class HeightThumb(QGraphicsItem):
```

**`timelineview.py`, edit 4: HeightThumb draws its curves with antialiasing.** Replace:

```python
    def paint(self, painter, option, widget=None):
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor(KIND_COLOURS['height'] if self.ok else '#bdbdbd'), 1.2))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor('#555555'), 1.0))
            painter.drawPolyline(self._polys[0])
        if self.fit:
            painter.setPen(QPen(QColor(KIND_COLOURS['height']), 1.4))
            painter.drawPolyline(self._polys[1])
```

with:

```python
    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)        # curves (#477: the view draws without it)
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor(KIND_COLOURS['height'] if self.ok else '#bdbdbd'), 1.2))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor('#555555'), 1.0))
            painter.drawPolyline(self._polys[0])
        if self.fit:
            painter.setPen(QPen(QColor(KIND_COLOURS['height']), 1.4))
            painter.drawPolyline(self._polys[1])
        painter.restore()
```

**`timelineview.py`, edit 5: ResultThumb too.** Replace:

```python
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor('#e08000' if it.stale else colour), 1.4, Qt.DashLine if it.stale else Qt.SolidLine))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor(colour), 1.0))
            painter.drawPolyline(self._polys[0])
```

with:

```python
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)        # curves (#477: the view draws without it)
        painter.setBrush(QBrush(QColor('white')))
        painter.setPen(QPen(QColor('#e08000' if it.stale else colour), 1.4, Qt.DashLine if it.stale else Qt.SolidLine))
        painter.drawRect(self.boundingRect())
        if self.points:
            painter.setPen(QPen(QColor(colour), 1.0))
            painter.drawPolyline(self._polys[0])
        painter.restore()
```

**`timelineview.py`, edit 6: The view draws without antialiasing.** Replace:

```python
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
```

with:

```python
        self.setScene(QGraphicsScene(self))
        # #477: no antialiasing for the bars, lines and fills (straight, on whole pixels: crisper, and a paint at Fit
        # all took 41 ms without it against 66 ms with it, 3,000 scans); the thumbnails and the event dots keep it
        self.setRenderHint(QPainter.Antialiasing, False)
```

**`timelineview.py`, edit 7: The declutter's state, and the scroll hook.** Replace:

```python
        self.made = 0                    # #477: items made so far (a live tick makes only the new scans')
```

with:

```python
        self.made = 0                    # #477: items made so far (a live tick makes only the new scans')
        self._quiet = 0                  # #477: inside a zoom or a fit, which declutter once at their end
        self._crowd_x = None             # #477: the crowd sorted by scene x, and its widest item (px); None: to sort
        self.horizontalScrollBar().valueChanged.connect(self._scrolled)
```

**`timelineview.py`, edit 8: The crowd sorted again only when other items are in it.** Replace:

```python
    def _gather(self):
        self.crowd = [it for name in sorted(self._crowds) for it in self._crowds[name]] + list(self._extra_crowd)
```

with:

```python
    def _gather(self):
        crowd = [it for name in sorted(self._crowds) for it in self._crowds[name]] + list(self._extra_crowd)
        if crowd != self.crowd:                                 # sorted again only when other items are in it
            self.crowd, self._crowd_x = crowd, None
```

**`timelineview.py`, edit 9: A label put in the scene by hand: the crowd to sort again.** Replace:

```python
            if parent is None:
                self._extra_crowd.append(item)
                self.crowd.append(item)
        return item
```

with:

```python
            if parent is None:
                self._extra_crowd.append(item)
                self.crowd.append(item)
                self._crowd_x = None
        return item
```

**`timelineview.py`, edit 10: The declutter looks at the items in view, from boxes kept.** Replace:

```python
    def declutter(self):
        """#306: from left to right, an item is shown only if its box (in pixels) clears, by CROWD_GAP, every item
        already shown that it could reach: labels at different heights (the sx values sit at their own height)
        are compared too. The items keep their pixel size, so only the zoom changes their spacing: called after
        every zoom and resize."""
        m = self.transform().m11()
        boxes = []
        for item in self.crowd:
            try:
                p = item.scenePos()
                r = item.boundingRect()
            except RuntimeError:                       # the scene was cleared
                continue
            boxes.append((p.x() * m, p.y(), r.width(), r.height(), item))
        boxes.sort(key=lambda b: b[0])
```

with:

```python
    def declutter(self):
        """#306: from left to right, an item is shown only if its box (in pixels) clears, by CROWD_GAP, every item
        already shown that it could reach: labels at different heights (the sx values sit at their own height)
        are compared too. The items keep their pixel size, so only the zoom changes their spacing: called after
        every zoom and resize, and after a scroll. #477: only the items in view (and those just left of it that
        could reach into it) are looked at; the others are not drawn, and are looked at when they come into view."""
        m = self.transform().m11()
        if self._crowd_x is None:                      # their boxes (scene x, y, px wide, high), by x
            placed = []
            for item in self.crowd:
                try:
                    p, r = item.scenePos(), item.boundingRect()
                except RuntimeError:                   # the scene was cleared
                    continue
                placed.append((p.x(), p.y(), r.width(), r.height(), item))
            placed.sort(key=lambda b: b[0])
            self._crowd_x = ([b[0] for b in placed], placed, max([b[2] for b in placed] or [0.0]))
        xs, placed, widest = self._crowd_x
        vw = self.viewport().width()
        left, right = self.mapToScene(0, 0).x(), self.mapToScene(vw, 0).x()
        a = bisect.bisect_left(xs, left - (widest + CROWD_GAP) / m)
        b = bisect.bisect_right(xs, right)
        boxes = [(x * m, y, w, h, item) for x, y, w, h, item in placed[a:b]]
```

**`timelineview.py`, edit 11: The scroll hook, the quiet context and the dots' tooltips; _marker goes.** Replace:

```python
    def _marker(self, x, y, r, colour, tip, data=None, outline=None, parent=None):
        item = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r, parent)
        item.setPos(x, y)
        item.setBrush(QBrush(QColor(colour)))
        item.setPen(self._pen(outline or colour))
        item.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        item.setToolTip(tip)
        if data is not None:
            item.setData(0, data)
            item.setCursor(Qt.PointingHandCursor)
        if parent is None:
            self.scene().addItem(item)
        return item
```

with:

```python
    def _scrolled(self, _value):
        """A scroll by the user (a drag, the scroll bar): what came into view is decluttered (#477)."""
        if not self._quiet and self.timeline is not None:
            self.declutter()

    @contextlib.contextmanager
    def _still(self):
        """No declutter on each scroll inside (a zoom, a fit, a redraw): the caller declutters once at its end."""
        self._quiet += 1
        try:
            yield
        finally:
            self._quiet -= 1

    def mark_at(self, pos):
        """The event marker (_Marks) nearest the viewport point ``pos`` within its radius and MARK_SLOP px: (its row,
        its event), or None."""
        sc = self.mapToScene(pos)
        m = self.transform().m11()
        best = None
        for row in self._marks():
            if abs(sc.y() - row.scenePos().y() - row.y) > row.r + MARK_SLOP or not len(row.xs):
                continue
            k = int(np.searchsorted(row.xs, sc.x()))
            for j in (k - 1, k):
                if 0 <= j < len(row.xs):
                    d = abs(row.xs[j] - sc.x()) * m
                    if d <= row.r + MARK_SLOP and (best is None or d < best[0]):
                        best = (d, row, row.events[j])
        return None if best is None else best[1:]

    def _marks(self):
        lane = self.groups.get('events')
        return [] if lane is None else [items[0] for key, items in lane.entries.items() if key[0][0] == 'marks']

    def mark_tips(self):
        """Every event marker's tooltip, row by row, in time order."""
        return [row.tip_of(e) for row in self._marks() for e in row.events]
```

**`timelineview.py`, edit 12: The events gather the dots' rows.** Replace:

```python
        pairs, shown = [], []
        for e in tl.events:
            if e.kind == 'gap':
                continue
```

with:

```python
        pairs, shown = [], []
        rows = {'reset': ([], []), 'macro': ([], [])}
        for e in tl.events:
            if e.kind in rows:                                   # a dot in its row (#477)
                rows[e.kind][0].append(self._x(e.t))
                rows[e.kind][1].append(e)
            if e.kind in ('gap', 'macro'):
                continue
```

**`timelineview.py`, edit 13: The rows of dots in the events lane.** Replace:

```python
        got = self._sync('events', pairs)
        for e, items in zip(shown, got):
            if e.kind in ('set-zero', 'session') and items[0].line().y2() != tall:    # across every lane
                x = self._x(e.t)
                items[0].setLine(x, 0, x, tall)
            self.items['events'].append(items[0])
            if e.kind == 'set-zero':
                self.items['set_zero'].append((e, items[0], items[1]))
        self._crowd_of('events', got)
```

with:

```python
        marks = [(('marks', kind), lambda lane, y=y, r=r, kind=kind: [_Marks(y, r, EVENT_COLOURS[kind], lane)])
                 for kind, y, r in (('reset', 26, 3.5), ('macro', 40, 2.0))]
        got = self._sync('events', marks + pairs)
        for kind, (row,) in zip(('reset', 'macro'), got[:2]):
            row.set_marks(rows[kind][0], rows[kind][1], self._mark_tip)
        got = got[2:]
        for e, items in zip(shown, got):
            if e.kind in ('set-zero', 'session') and items[0].line().y2() != tall:    # across every lane
                x = self._x(e.t)
                items[0].setLine(x, 0, x, tall)
            if e.kind != 'reset':                                # a re-reference's marker is in its row
                self.items['events'].append(items[0])
            if e.kind == 'set-zero':
                self.items['set_zero'].append((e, items[0], items[1]))
        self._crowd_of('events', got)

    def _mark_tip(self, e):
        local = self.clock(e.t, True)
        if e.kind == 'reset':
            return ('%s at %s (after scan %d): re-referenced by %+.1f µm' %
                    (e.text, local, e.after_scan, 1000.0 * (e.shift or 0.0)))
        return '%s at %s (%s)' % (e.text, local, 'file header' if e.after_scan == 0 else 'after scan %d' % e.after_scan)
```

**`timelineview.py`, edit 14: A re-reference's item is its label.** Replace:

```python
        if e.kind == 'reset':
            tip = ('%s at %s (after scan %d): re-referenced by %+.1f µm' %
                   (e.text, local, e.after_scan, 1000.0 * (e.shift or 0.0)))
            return [self._marker(x, y + 26, 3.5, colour, tip, parent=lane),
                    self._label('%+.1f µm' % (1000.0 * (e.shift or 0.0)), x, y + 30, colour=colour, tip=tip, size=7,
                                crowd=True, parent=lane)]
```

with:

```python
        if e.kind == 'reset':                                    # its marker: a dot in the row (_Marks)
            return [self._label('%+.1f µm' % (1000.0 * (e.shift or 0.0)), x, y + 30, colour=colour,
                                tip=self._mark_tip(e), size=7, crowd=True, parent=lane)]
```

**`timelineview.py`, edit 15: A macro file loaded has no item of its own.** Replace:

```python
            line.setToolTip('%s before scan %d' % (e.text, e.after_scan + 1))
            return [line]
        tip = '%s at %s (%s)' % (e.text, local, 'file header' if e.after_scan == 0 else       # a macro file loaded
                                  'after scan %d' % e.after_scan)
        return [self._marker(x, y + 40, 2.0, colour, tip, parent=lane)]
```

with:

```python
            line.setToolTip('%s before scan %d' % (e.text, e.after_scan + 1))
            return [line]
        raise ValueError(e.kind)                                 # a macro file loaded: a dot in its row
```

**`timelineview.py`, edit 16: The sx line in pieces, each kept by key.** Replace:

```python
        geometry = (lo, hi, h)                                  # what the path's corners depend on
        end = max(s.t1 for s in tl.spans)
        pairs = [(('path', tuple(track), end, geometry), lambda lane: self._make_sx_path(track, end, ypos, lo, hi, lane)),
                 (('first', track[0]), lambda lane: [self._label(self.mm(track[0][2]), self._x(track[0][1]),
                                                                           ypos(track[0][2]) - 14, colour='#666666',
                                                                           crowd=True, parent=lane)])]
        pairs += [(('step', st.scan, st.old, st.new, st.t_before, st.t_after),
                   lambda lane, st=st: [self._make_step(st, ypos, lane)]) for st in tl.steps]
        got = self._sync('sx', pairs)
        self.items['sx_path'] = got[0]
        self.items['steps'] = [items[0] for items in got[2:]]
        for value, (label,) in zip([track[0][2]] + [st.new for st in tl.steps], got[1:]):   # at the lane's scale
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
        self._crowd_of('sx', got[1:])
```

with:

```python
        end = max(s.t1 for s in tl.spans)
        tip = ('sx (Sample_X) at the start of each scan, from its #P line, %g to %g mm: a move between '
               'scans is dated only to the interval between them (research §3)' % (lo, hi))
        pairs = [(('piece', piece, tip), lambda lane, piece=piece: [self._make_sx_piece(piece, tip, lane)])
                 for piece in self._sx_pieces(track, end, ypos)]       # a live tick remakes the last piece only
        n = len(pairs)
        pairs.append((('first', track[0]), lambda lane: [self._label(
            self.mm(track[0][2]), self._x(track[0][1]), ypos(track[0][2]) - 14, colour='#666666', crowd=True,
            parent=lane)]))
        pairs += [(('step', st.scan, st.old, st.new, st.t_before, st.t_after),
                   lambda lane, st=st: [self._make_step(st, ypos, lane)]) for st in tl.steps]
        got = self._sync('sx', pairs)
        self.items['sx_path'] = [items[0] for items in got[:n]]
        self.items['steps'] = [items[0] for items in got[n + 1:]]
        for value, (label,) in zip([track[0][2]] + [st.new for st in tl.steps], got[n:]):   # at the lane's scale
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
        self._crowd_of('sx', got[n:])
```

**`timelineview.py`, edit 17: The pieces made.** Replace:

```python
    def _make_sx_path(self, track, end, ypos, lo, hi, lane):
        path = QPainterPath()
        path.moveTo(self._x(track[0][1]), ypos(track[0][2]))
        for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
            path.lineTo(self._x(tb), ypos(va))
            path.lineTo(self._x(tb), ypos(vb))
        path.lineTo(self._x(end), ypos(track[-1][2]))
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#444444', 1.5))
        item.setToolTip('sx (Sample_X) at the start of each scan, from its #P line, %g to %g mm: a move between '
                        'scans is dated only to the interval between them (research §3)' % (lo, hi))
        return [item]
```

with:

```python
    def _sx_pieces(self, track, end, ypos):
        """The sx line's corners as steps, in pieces of SX_PIECE + 1 points, each starting where the last ended (#477:
        one path of 4,200 points took 70 ms to paint at Fit all, the same in pieces of 50 took 8 ms)."""
        points = [(self._x(track[0][1]), ypos(track[0][2]))]
        for (_na, _ta, va), (_nb, tb, vb) in zip(track, track[1:]):
            points += [(self._x(tb), ypos(va)), (self._x(tb), ypos(vb))]
        points.append((self._x(end), ypos(track[-1][2])))
        return [tuple(points[k:k + SX_PIECE + 1]) for k in range(0, max(len(points) - 1, 1), SX_PIECE)]

    def _make_sx_piece(self, piece, tip, lane):
        path = QPainterPath()
        path.moveTo(*piece[0])
        for xy in piece[1:]:
            path.lineTo(*xy)
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#444444', 1.5))
        item.setToolTip(tip)
        return item
```

**`timelineview.py`, edit 18: A redraw declutters once.** Replace:

```python
        self._draw(tl)
        if fitted:
            self.fit_all()
        else:
            self.setTransform(keep[0])
            self.horizontalScrollBar().setValue(keep[1])
            self.declutter()
            self.viewport().update()
```

with:

```python
        with self._still():
            self._draw(tl)
            if fitted:
                self.fit_all()
            else:
                self.setTransform(keep[0])
                self.horizontalScrollBar().setValue(keep[1])
                self.declutter()
                self.viewport().update()
```

**`timelineview.py`, edit 19: A fit and a zoom declutter once.** Replace:

```python
    def fit_all(self):
        w = max(self.viewport().width(), 100)
        self.setTransform(QTransform.fromScale(w / (1.04 * self.span), 1.0))
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().minimum())
        self.centerOn(self.span / 2.0, self.total_height() / 2.0)
        self.declutter()
        self.viewport().update()

    def zoom(self, factor):
        m = self.transform().m11()
        factor = max(min(factor, 2000.0 / m), 1e-4 / m)             # 1 px per 2 ms down to 1 px per 3 h
        self.scale(factor, 1.0)
        self.declutter()
        self.viewport().update()
```

with:

```python
    def fit_all(self):
        with self._still():
            w = max(self.viewport().width(), 100)
            self.setTransform(QTransform.fromScale(w / (1.04 * self.span), 1.0))
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().minimum())
            self.centerOn(self.span / 2.0, self.total_height() / 2.0)
        self.declutter()
        self.viewport().update()

    def zoom(self, factor):
        m = self.transform().m11()
        factor = max(min(factor, 2000.0 / m), 1e-4 / m)             # 1 px per 2 ms down to 1 px per 3 h
        with self._still():
            self.scale(factor, 1.0)
        self.declutter()
        self.viewport().update()
```

**`timelineview.py`, edit 20: A lane resize declutters once.** Replace:

```python
        if self.timeline is not None and self._frame is not None:
            for name, lane in self.groups.items():
                lane.setPos(0, self._group_y(name))
            self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
            self._draw(self.timeline)
            if declutter:
                self.declutter()
```

with:

```python
        if self.timeline is not None and self._frame is not None:
            with self._still():
                for name, lane in self.groups.items():
                    lane.setPos(0, self._group_y(name))
                self.scene().setSceneRect(QRectF(-0.02 * self.span, 0, 1.04 * self.span, self.total_height()))
                self._draw(self.timeline)
            if declutter:
                self.declutter()
```

**`timelineview.py`, edit 21: The dots' tooltips.** Replace:

```python
    def viewportEvent(self, ev):
        if ev.type() == QEvent.ToolTip and ev.pos().y() < AXIS_H and self.timeline is not None:
            QToolTip.showText(ev.globalPos(), AXIS_TIP, self.viewport())
            return True
        return super().viewportEvent(ev)
```

with:

```python
    def viewportEvent(self, ev):
        if ev.type() == QEvent.ToolTip and ev.pos().y() < AXIS_H and self.timeline is not None:
            QToolTip.showText(ev.globalPos(), AXIS_TIP, self.viewport())
            return True
        if ev.type() == QEvent.ToolTip and self.timeline is not None:
            hit = self.mark_at(ev.pos())                       # an event marker's (#477: drawn in rows of dots)
            if hit is not None:
                QToolTip.showText(ev.globalPos(), hit[0].tip_of(hit[1]), self.viewport())
                return True
        return super().viewportEvent(ev)
```

**`timelineview.py`, edit 22: clear() forgets the declutter's boxes.** Replace:

```python
        self._order, self._starts = [], []
        self.crowd = []
```

with:

```python
        self._order, self._starts = [], []
        self.crowd, self._crowd_x = [], None
```

**`timelineview.py`, edit 23: _drop() too.** Replace:

```python
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self.crowd = []
```

with:

```python
        self.groups, self._frame, self._extra_crowd = {}, None, []
        self.crowd, self._crowd_x = [], None
```

**`timelineview.py`, edit 24: _SmoothPath, before HeightThumb.** Replace:

```python
class HeightThumb(QGraphicsItem):
```

with:

```python
class _SmoothPath(QGraphicsPathItem):
    """A path drawn with antialiasing (#477: the view draws without it; a line 1.4 or 1.5 px wide drawn without it
    is 1 px here and 2 px there): the sx line and the environment's."""

    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        super().paint(painter, option, widget)
        painter.restore()


class HeightThumb(QGraphicsItem):
```

**`timelineview.py`, edit 25: The sx pieces drawn smooth.** Replace:

```python
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#444444', 1.5))
```

with:

```python
        item = _SmoothPath(path, lane)
        item.setPen(self._pen('#444444', 1.5))
```

**`timelineview.py`, edit 26: The environment's paths drawn smooth.** Replace:

```python
        item = QGraphicsPathItem(path, lane)
        item.setPen(self._pen('#00838f', 1.4))
```

with:

```python
        item = _SmoothPath(path, lane)
        item.setPen(self._pen('#00838f', 1.4))
```

**`timelineview.py`, edit 27: An sx label moved: the declutter's boxes made again.** Replace:

```python
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
```

with:

```python
            if label.y() != ypos(value) - 14:
                label.setY(ypos(value) - 14)
                self._crowd_x = None                             # the declutter's boxes: made again
```

**`timelineview.py`, edit 28: A lane resize: the declutter's boxes made again.** Replace:

```python
        if self.timeline is not None and self._frame is not None:
            with self._still():
                for name, lane in self.groups.items():
```

with:

```python
        if self.timeline is not None and self._frame is not None:
            self._crowd_x = None                                # the declutter's boxes move and grow: made again
            with self._still():
                for name, lane in self.groups.items():
```

**`timelineview.py`, edit 29: QGraphicsEllipseItem no longer imported.** Replace:

```python
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsRectItem,
```

with:

```python
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsRectItem,
```

- [ ] **Step 4: Run them and the timeline's tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py \
  tests/test_gui_timeline_reduced.py tests/test_gui_timeline_live.py tests/test_gui_spec_experiment.py
```

Expected: all passed (the dry run: 36 passed).

- [ ] **Step 5: Commit**

```bash
git add timelineview.py tests/test_gui_timeline_lanes.py tests/test_gui_timeline.py
git commit -m "Timeline at Fit all: the event markers in rows of dots, the sx line in pieces, the declutter in view, no antialiasing but for the curves (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 5: the lane labels no longer hold the window's height

Found by this plan's dry run (MEASURED 11): the labels beside the lanes had fixed heights in a `QVBoxLayout`, so once
the lanes had grown with a tall window (#322), the window's next layout made their sum its least height and the
window could not be made shorter again. It is so at cb53f26a too; Task 6's worker lets the window lay itself out
while it waits, which made `test_a_taller_tab_gives_taller_lanes_and_bigger_thumbnails` fail. Now the labels are
placed by hand in a column of their own, which asks no height.

**Files:**
- Modify: `timelineview.py` (`TimelineTab.__init__`, `TimelineTab._lanes`)
- Modify: `tests/test_gui_timeline_lanes.py` (one test appended)

**Interfaces:**
- Produces: `TimelineTab.labelColumn` (a `QWidget` with no object name, fixed width); `TimelineTab._lanes()` places
  each `laneLabels[key]` at `(0, lane top, column width, lane height)`.

- [ ] **Step 1: Write the failing test**

**Append to `tests/test_gui_timeline_lanes.py`:**

```python
@needs_nx
def test_the_lane_labels_do_not_hold_the_window_at_its_height(window, qapp, recorder, tmp_path):
    """#477 (found by its dry run): the lanes' labels had fixed heights in a layout, so once the lanes had grown with
    a tall window (#322), the window's next layout made their sum its least height, and it could not be made shorter
    again (offscreen, before: 923 px when 700 were asked). The labels are now placed by hand beside their lanes. The
    reading on a worker (#477) lets the window lay itself out during it, which made test_gui_timeline's
    test_a_taller_tab_gives_taller_lanes_and_bigger_thumbnails fail now and then."""
    from PyQt5.QtCore import QEvent
    from PyQt5.QtWidgets import QApplication
    window.resize(1600, 1000)
    window.show()
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    tab = window.timelineTab
    QApplication.sendPostedEvents(None, QEvent.LayoutRequest)            # what any later layout of the window does
    window.layout().activate()
    window.resize(1600, 700)
    qapp.processEvents()
    assert window.height() == 700
    for key, _text, h in tab.view.lanes:                                 # each label beside its lane, as high
        assert tab.laneLabels[key].height() == h and tab.laneLabels[key].y() == tab.view.lane_top(key)[0]
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it to see it fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_timeline_lanes.py -k hold`

Expected: 1 failed, `assert 923 == 700` (the least height on this PC's offscreen window; yours may differ, the
point is that it is above 700) (the dry run: 1 failed, `assert 923 == 700`).

- [ ] **Step 3: Place the labels by hand**

**`timelineview.py`, edit 1: The labels in a column of their own.** Replace:

```python
        body = QHBoxLayout()
        labels = QVBoxLayout()
        labels.setSpacing(0)
        labels.addSpacing(AXIS_H)
        self.laneLabels = {}
        for key, text, h in LANES:
            lab = QLabel(text, self)
            lab.setFixedHeight(h)
            lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lab.setStyleSheet('color: #444; padding-right: 4px;')
            labels.addWidget(lab)
            self.laneLabels[key] = lab
        labels.addStretch(1)
        body.addLayout(labels)
        self.view = TimelineView(self)
```

with:

```python
        body = QHBoxLayout()
        # #477: the lanes' labels placed by hand beside their lanes (_lanes): in a layout, their fixed heights made
        # the window's least height the grown lanes' (#322), so that it could not be made shorter again
        self.labelColumn = QWidget(self)                            # no name: not a control (docs/gui inventory)
        self.laneLabels = {}
        for key, text, h in LANES:
            lab = QLabel(text, self.labelColumn)
            lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lab.setStyleSheet('color: #444; padding-right: 4px;')
            self.laneLabels[key] = lab
        self.labelColumn.setFixedWidth(max(lab.sizeHint().width() for lab in self.laneLabels.values()))
        body.addWidget(self.labelColumn)
        self.view = TimelineView(self)
```

**`timelineview.py`, edit 2: _lanes places them beside their lanes.** Replace:

```python
        self.view.lanesChanged.connect(self._lanes)
        self.view.hovered.connect(self.cursorLabel.setText)

    def _lanes(self):
        for key, _text, h in self.view.lanes:
            self.laneLabels[key].setFixedHeight(h)
```

with:

```python
        self.view.lanesChanged.connect(self._lanes)
        self.view.hovered.connect(self.cursorLabel.setText)
        self._lanes()

    def _lanes(self):
        """Each lane's label beside its lane, as high as it (#322 b), placed by hand (#477)."""
        y = AXIS_H
        for key, _text, h in self.view.lanes:
            self.laneLabels[key].setGeometry(0, y, self.labelColumn.width(), h)
            y += h
```

- [ ] **Step 4: Run it and the timeline's tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_lanes.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py \
  tests/test_gui_timeline_reduced.py tests/test_gui_timeline_live.py tests/test_ngui.py tests/test_gui_map.py
```

Expected: all passed but `test_ngui.py::test_window_builds_with_every_placed_control` (the screen size, as in the
baseline) (the dry run: 44 passed, 1 failed: that `test_ngui` test).

- [ ] **Step 5: Commit**

```bash
git add timelineview.py tests/test_gui_timeline_lanes.py
git commit -m "Timeline: the lane labels placed by hand, so that they no longer hold the window at the grown lanes' height (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 6: the reading on a worker

`updateTimeline` read the file and built the timeline in the window's thread, inside the live tick (2.7 s of
freeze at 3,000 scans before this plan; 0.47 s with Tasks 1–4, MEASURED). Now (the `progress-and-threads` skill):

- module-level, Qt-free `experimentNow(spec, held)` (the window's one Experiment brought up to date, #414; used by
  `specExperiment` too) and `timelineWork(progress, spec, held, fit_cache, want, rows, data)`: the reading, the build
  with the file's fit cache, the environment's columns and the chosen column's track, the reduced lane's items;
  Cancel stops it between its four steps;
- `updateTimeline` reads the workbook in the window's thread (`timelineResults`, `timelineNotes`), runs
  `timelineWork` by `runInBackground(TIMELINE_TASK, ...)`, and draws what came back, unless another file was opened
  meanwhile; asked again while a reading runs, it reads once more after it (`timelineAgain`);
- `liveRead` asks for the timeline with `QTimer.singleShot(0, self.updateTimeline)`, so that the rest of the tick
  does not run inside the wait for the worker;
- the Environment list is made again only when its columns are others (`timelineEnvNames`); a column chosen is read
  on a worker too.

**Announce on #55 first:** "GUI man → main man: #477 Task 6 edits `mainwindow.py`: new module-level
`experimentNow`, `timelineWork`; `specExperiment` (through `experimentNow`, same behaviour), `liveRead` (the timeline
after the tick), `updateTimeline`, `timelineEnvChoices`, `timelineEnvChanged`; `timelineReduced` becomes
`timelineResults`."

**Files:**
- Modify: `mainwindow.py` (as announced)
- Modify: `tests/test_gui_timeline_live.py` (four tests appended)

**Interfaces:**
- Consumes: `MainWindow.timelineFitCache(spec)` (Task 1); `TimelineTab.show_timeline` drawing incrementally (Task 3);
  `MainWindow.runInBackground(label, fn, *args)`, `backgroundLabels`, `lss_core.progress.tracked()` (#398).
- Produces: `experimentNow(spec, held=None) -> (key, Experiment)`; `timelineWork(...) -> dict(held, tl, columns,
  pick, env, reduced)`; `MainWindow.TIMELINE_TASK = 'Timeline'`; `MainWindow.timelineResults() -> (rows, data)`;
  `MainWindow.timelineEnvChoices(exp, cols, pick, track) -> track`; attributes `timelineAgain` (None, or the `force`
  of the reading asked for meanwhile), `timelineDrawn` (the SPEC file drawn), `timelineEnvNames`. Task 7 uses
  `experimentNow`, `TIMELINE_TASK` and the same structure.

- [ ] **Step 1: Write the failing tests**

**Append to `tests/test_gui_timeline_live.py`:**

```python
def _blocking_build(monkeypatch, release=None, seconds=0.25):
    """lss_core.timeline.build, recording the thread it ran on and waiting ``seconds`` (or until ``release`` is set)
    first, as a long file's build takes (the recorder makes time.sleep do nothing: an Event's wait is used)."""
    import threading
    threads = []
    real = timelinemod.build

    def build(exp, *a, **k):
        threads.append(threading.current_thread())
        (release or threading.Event()).wait(seconds)
        return real(exp, *a, **k)
    monkeypatch.setattr(timelinemod, 'build', build)
    return threads


@needs_nx
def test_the_reading_runs_on_a_worker_while_the_window_handles_events(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: the core build runs on a worker (runInBackground); the window's thread keeps handling events (a 5 ms
    timer ticks all along) and draws what the worker read once it is done."""
    import threading
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    threads = _blocking_build(monkeypatch)
    ticks = []
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start()
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)          # shown: read and drawn
    timer.stop()
    assert threads and all(t is not threading.main_thread() for t in threads)
    assert len(ticks) >= 10                                             # 0.25 s of waiting: about 50 ticks
    assert len(window.timelineTab.view.items['scans']) == 30 and window.timelineKey is not None
    assert window.TIMELINE_TASK not in window.backgroundLabels
    assert recorder.exceptions == []


@needs_nx
def test_a_live_tick_asks_for_the_timeline_after_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: a live tick does not read the timeline in its middle (the rest of the tick would run inside the wait
    for the worker); it asks for it, and the timeline follows once the tick is over. The Environment list is not
    made again by a tick (it would close it while open); its tooltips say the new counts."""
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v, box = window.timelineTab.view, window.timelineTab.envComboBox
    cleared = []
    real_clear = box.clear
    monkeypatch.setattr(box, 'clear', lambda: cleared.append(1) or real_clear())
    k = box.findData('Monc')
    assert 'in 30 scans' in box.itemData(k, 3)                          # 3: Qt.ToolTipRole
    threads = _blocking_build(monkeypatch, seconds=0.0)
    long_nx(tmp_path / 'live', 3)                                        # 15 scans more
    window.liveUpdate()
    assert threads == [] and len(v.items['scans']) == 30                 # not in the middle of the tick
    for _ in range(50):
        qapp.processEvents()
        if len(v.items['scans']) == 45:
            break
    assert len(threads) == 1 and len(v.items['scans']) == 45            # once it is over
    assert cleared == [] and 'in 45 scans' in box.itemData(box.findData('Monc'), 3)
    assert recorder.exceptions == []


@needs_nx
def test_another_file_opened_during_a_reading_is_not_drawn_over(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: the window handles events while the worker reads, so another file can be opened meanwhile: what was
    read of the first one is then dropped, not drawn over the second."""
    import threading
    from PyQt5.QtCore import QTimer
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    key = window.timelineKey
    long_nx(tmp_path / 'live', 3)
    release = threading.Event()
    _blocking_build(monkeypatch, release=release, seconds=20.0)

    def other():
        window.openSpecFile(fname=NX)
        window.directory = str(tmp_path)
        release.set()
    QTimer.singleShot(50, other)
    window.updateTimeline()
    assert window.specFileName == NX
    assert len(v.items['scans']) == 30 and window.timelineKey == key    # the long file's 45 scans: not drawn
    window.updateTimeline()
    assert sorted(v.items['scans']) == list(range(1, 16)) and window.timelineKey[0] == NX
    assert recorder.exceptions == []


@needs_nx
def test_cancel_leaves_the_timeline_as_it_was(window, qapp, recorder, tmp_path, monkeypatch):
    """#477: Cancel during a reading (the status bar's button cancels the task's Progress; here that Progress
    itself, so that a task another test left tracked cannot take the click) stops it after its step: the timeline
    stays as it was drawn, and the next update reads the file again."""
    from PyQt5.QtCore import QTimer
    from lss_core import progress as progressmod
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    key = window.timelineKey
    long_nx(tmp_path / 'live', 3)
    _blocking_build(monkeypatch, seconds=0.5)
    QTimer.singleShot(100, lambda: [p.cancel() for p in progressmod.tracked()
                                     if p.label == window.TIMELINE_TASK and not p.finished])
    window.updateTimeline()
    assert len(v.items['scans']) == 30 and window.timelineKey == key
    window.updateTimeline()
    assert len(v.items['scans']) == 45 and window.timelineKey != key
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_live.py`

Expected: 4 failed, 1 passed: the build ran on the main thread; the timeline was read in the middle of the tick (45
scans at once); the file opened meanwhile could not be opened during the reading (none ran); Cancel did not reach
the build (the dry run: 4 failed, 1 passed (Task 1's test)).

- [ ] **Step 3: The worker**

**`mainwindow.py`, edit 1: experimentNow and timelineWork, beside runRemake.** Replace:

```python
def scanRanges(values):
    """'6-9, 11' for scan numbers: consecutive runs written as ranges."""
```

with:

```python
def experimentNow(spec,held=None):
    """(key, Experiment) of SPEC file ``spec`` as it is now (#414): ``held``, the last such pair, when the file has
    not changed since; else its Experiment brought up to date (Experiment.refreshed: only what the file gained is
    read, as a new object) or, for another file, a new reading. No Qt (#477: the timeline's worker calls it)."""
    from lss_core.experiment import Experiment
    spec=os.path.abspath(spec)
    st=os.stat(spec)
    key=(spec,st.st_mtime_ns,st.st_size)
    if held is not None and held[0]==key:
        return held
    exp=held[1].refreshed() if held is not None and held[0][0]==spec else Experiment(spec)
    return key,exp


def timelineWork(progress,spec,held,fit_cache,want,rows,data):
    """The timeline tab's reading (#477), on a worker: no Qt object is touched. ``held``: the window's (key,
    Experiment) of ``spec`` (experimentNow); ``fit_cache``: its sample-height fits (lss_core.timeline.build); ``want``:
    the remembered environment column; ``rows``, ``data``: the workbook's saved results. Returns a dict: ``held``
    (the Experiment as it is now), ``tl``, ``columns`` (environment_columns), ``pick`` (the column drawn, '' for
    none: ``want`` if the file has it, else the first environment-like one), ``env`` (its ColumnTrack, or None) and
    ``reduced`` (reduced_items). Cancel stops it between its steps."""
    from lss_core import timeline as timelinemod
    p=progressmod.ensure(progress)
    p.start(4,'reading the file')
    held=experimentNow(spec,held)
    exp=held[1]
    p.step(text='scans, events and sample heights')
    tl=timelinemod.build(exp,fit_cache=fit_cache)
    p.step(text='the environment column')
    cols=timelinemod.environment_columns(exp)
    names=[c for c,_k,_e in cols]
    pick=want if want in names else next((c for c,_k,env in cols if env),'')
    env=timelinemod.column_track(exp,pick) if pick else None
    p.step(text='saved results')
    reduced=timelinemod.reduced_items(tl,rows,data)
    p.step()
    return dict(held=held,tl=tl,columns=cols,pick=pick,env=env,reduced=reduced)


def scanRanges(values):
    """'6-9, 11' for scan numbers: consecutive runs written as ranges."""
```

**`mainwindow.py`, edit 2: specExperiment through experimentNow.** Replace:

```python
        a new reading). Each update is a new object: whoever still holds the
        last one (a burn being measured, a remake) is not disturbed."""
        from lss_core.experiment import Experiment
        spec=os.path.abspath(self.specFileName)
        st=os.stat(spec)
        key=(spec,st.st_mtime_ns,st.st_size)
        held=getattr(self,'_specExperiment',None)
        if held is not None and held[0]==key:
            return held[1]
        exp=held[1].refreshed() if held is not None and held[0][0]==spec else Experiment(spec)
        self._specExperiment=(key,exp)
        return exp
```

with:

```python
        a new reading). Each update is a new object: whoever still holds the
        last one (a burn being measured, a remake) is not disturbed."""
        self._specExperiment=experimentNow(self.specFileName,getattr(self,'_specExperiment',None))
        return self._specExperiment[1]
```

**`mainwindow.py`, edit 3: A live tick asks for the timeline once it is over.** Replace:

```python
        if (new or grown) and self.ui.PlotWidget.currentWidget() is getattr(self,'timelineTab',None):
            self.updateTimeline()       # F83: the timeline on show follows the growing file
        return new,grown
```

with:

```python
        if (new or grown) and self.ui.PlotWidget.currentWidget() is getattr(self,'timelineTab',None):
            # F83: the timeline on show follows the growing file; #477: once this tick is over (its reading runs on a
            # worker, and the window handles events meanwhile: not in the middle of this update)
            QTimer.singleShot(0,self.updateTimeline)
        return new,grown
```

**`mainwindow.py`, edit 4: updateTimeline: the reading on a worker.** Replace:

```python
    def updateTimeline(self,force=False):
        """Read the timeline of the open SPEC file again if it changed."""
        tab=getattr(self,'timelineTab',None)
        spec=getattr(self,'specFileName',None)
        if tab is None:
            return
        if not spec or not os.path.exists(spec):
            self.timelineKey=None
            tab.show_message('Open a SPEC file: its timeline is drawn here.')
            return
        book=self.workbookPath()
        key=(spec,os.path.getmtime(spec),os.path.getsize(spec),os.path.getmtime(book) if os.path.exists(book) else None)
        if key==self.timelineKey and not force:
            return
        from lss_core import timeline as timelinemod
        try:
            exp=self.specExperiment()           # #414: not read again in full at every refresh
            tl=timelinemod.build(exp,fit_cache=self.timelineFitCache(spec))     # #477: only new height scans fitted
        except Exception as e:
            self.log.info('timeline of %s not drawn: %s',spec,e,exc_info=True)
            tab.show_message('The timeline could not be read: %s (detail in the log).' % e)
            self.timelineKey=None
            return
        tab.view.dose=None
        tab.view.reduced=self.timelineReduced(tl)
        tab.view.env=self.timelineEnvChoices(exp)
        tab.show_timeline(tl,os.path.basename(spec),self.timelineNotes())
        self.timelineKey=key
        if tab.doseCheckBox.isChecked():
            self.updateTimelineDose()
```

with:

```python
    TIMELINE_TASK='Timeline'                   # #477: the label of its readings on a worker (status bar, Cancel)

    def updateTimeline(self,force=False):
        """Read the timeline of the open SPEC file again if it changed. #477: the reading runs on a worker
        (timelineWork, by runInBackground: the window keeps handling events, the status bar shows it with Cancel),
        then the view draws only what changed. Asked again while a reading runs: once more after it."""
        tab=getattr(self,'timelineTab',None)
        spec=getattr(self,'specFileName',None)
        if tab is None:
            return
        if not spec or not os.path.exists(spec):
            self.timelineKey=None
            tab.show_message('Open a SPEC file: its timeline is drawn here.')
            return
        book=self.workbookPath()
        key=(spec,os.path.getmtime(spec),os.path.getsize(spec),os.path.getmtime(book) if os.path.exists(book) else None)
        if key==self.timelineKey and not force:
            return
        if self.TIMELINE_TASK in self.backgroundLabels:      # one is being read: this one follows it
            self.timelineAgain=bool(force or getattr(self,'timelineAgain',False))
            return
        held=getattr(self,'_specExperiment',None)
        rows,data=self.timelineResults()
        notes=self.timelineNotes()
        out=None
        try:
            out=self.runInBackground(self.TIMELINE_TASK,timelineWork,spec,held,self.timelineFitCache(spec),
                                     str(self.prefs.get('timeline_env') or ''),rows,data)
        except progressmod.Cancelled:
            pass                                             # left as it was; the next change reads it again
        except Exception as e:
            self.log.info('timeline of %s not drawn: %s',spec,e,exc_info=True)
            tab.show_message('The timeline could not be read: %s (detail in the log).' % e)
            self.timelineKey=None
        if isinstance(out,dict) and getattr(self,'specFileName',None)==spec:   # not another file opened meanwhile
            if getattr(self,'_specExperiment',None) is held:
                self._specExperiment=out['held']             # #414: one Experiment for the window
            if getattr(self,'timelineDrawn',None)!=spec:
                tab.view.dose=None                           # another file's: not drawn on this one
            tab.view.reduced=out['reduced']
            tab.view.env=self.timelineEnvChoices(out['held'][1],out['columns'],out['pick'],out['env'])
            tab.show_timeline(out['tl'],os.path.basename(spec),notes)
            self.timelineKey,self.timelineDrawn=key,spec
            if tab.doseCheckBox.isChecked():
                self.updateTimelineDose()
        again=getattr(self,'timelineAgain',None)
        self.timelineAgain=None
        if again is not None:
            QTimer.singleShot(0,lambda: self.updateTimeline(force=again))
```

**`mainwindow.py`, edit 5: The Environment list made again only when its columns change.** Replace:

```python
    def timelineEnvChoices(self,exp):
        """Fill the Environment choice with the file's columns (environment-like
        names first) and return the chosen one's track: the remembered column
        if the file has it, else the first environment-like one, else none."""
        from lss_core import timeline as timelinemod
        box=self.timelineTab.envComboBox
        cols=timelinemod.environment_columns(exp)
        want=str(self.prefs.get('timeline_env') or '')
        names=[c for c,_k,_e in cols]
        pick=want if want in names else next((c for c,_k,env in cols if env),'')
        box.blockSignals(True)
        box.clear()
        box.addItem('Environment: none','')
        for c,k,env in cols:
            box.addItem('Environment: %s%s' % (c,' (environment?)' if env else ''),c)
            box.setItemData(box.count()-1,'%s: in %d scan%s%s' % (c,k,'s' if k!=1 else '',
                            '; its name looks like an environment reading' if env else ''),Qt.ToolTipRole)
        box.setCurrentIndex(max(0,box.findData(pick)))
        box.blockSignals(False)
        self.timelineExperiment=exp
        return timelinemod.column_track(exp,pick) if pick else None
```

with:

```python
    def timelineEnvChoices(self,exp,cols,pick,track):
        """Fill the Environment choice with the file's columns ``cols`` (environment_columns: environment-like names
        first), choose ``pick`` and return its ``track`` (timelineWork chose and read them: the remembered column if
        the file has it, else the first environment-like one, else none). #477: the list is made again only when
        its columns are others (a live tick changes only how many scans have them, in the tooltips), so that a tick
        does not close the list while it is open."""
        box=self.timelineTab.envComboBox
        names=[(c,env) for c,_k,env in cols]
        box.blockSignals(True)
        if names!=getattr(self,'timelineEnvNames',None) or box.count()!=len(cols)+1:
            box.clear()
            box.addItem('Environment: none','')
            for c,_k,env in cols:
                box.addItem('Environment: %s%s' % (c,' (environment?)' if env else ''),c)
            self.timelineEnvNames=names
        for i,(c,k,env) in enumerate(cols,1):
            box.setItemData(i,'%s: in %d scan%s%s' % (c,k,'s' if k!=1 else '',
                            '; its name looks like an environment reading' if env else ''),Qt.ToolTipRole)
        box.setCurrentIndex(max(0,box.findData(pick)))
        box.blockSignals(False)
        self.timelineExperiment=exp
        return track
```

**`mainwindow.py`, edit 6: A column chosen is read on a worker too.** Replace:

```python
        name=str(tab.envComboBox.currentData() or '')
        self.setPreference('timeline_env',name)
        tab.view.set_env(timelinemod.column_track(exp,name) if name else None)
```

with:

```python
        name=str(tab.envComboBox.currentData() or '')
        self.setPreference('timeline_env',name)
        if not name:
            tab.view.set_env(None)
            return
        if self.TIMELINE_TASK in self.backgroundLabels:      # a reading runs: one more after it, with this column
            self.timelineAgain=True
            return
        try:
            track=self.runInBackground(self.TIMELINE_TASK,lambda progress: timelinemod.column_track(exp,name))
        except progressmod.Cancelled:
            return
        if track is not statusprogress.BUSY and str(tab.envComboBox.currentData() or '')==name:
            tab.view.set_env(track)                          # #477: the environment lane alone drawn again
```

**`mainwindow.py`, edit 7: timelineResults takes timelineReduced's place.** Replace:

```python
    def timelineReduced(self,tl):
        """The reduced lane's items (phase 1d): the workbook's saved results at
        their scans' times, read in one pass; placeholders only when there is
        no workbook yet (it is not created to look)."""
        from lss_core import timeline as timelinemod
        rows,data=[],{}
        if os.path.exists(self.workbookPath()):
            try:
                wb=self.openWorkbook()
                rows,data=wb.results(),wb.all_data()
            except Exception as e:
                self.log.info('timeline: the workbook was not read: %s',e,exc_info=True)
        return timelinemod.reduced_items(tl,rows,data)
```

with:

```python
    def timelineResults(self):
        """The workbook's saved results and their data, read in one pass, for the reduced lane (phase 1d; #477: read
        here, placed on the timeline by timelineWork); none when there is no workbook yet (it is not created to
        look)."""
        rows,data=[],{}
        if os.path.exists(self.workbookPath()):
            try:
                wb=self.openWorkbook()
                rows,data=wb.results(),wb.all_data()
            except Exception as e:
                self.log.info('timeline: the workbook was not read: %s',e,exc_info=True)
        return rows,data
```

- [ ] **Step 4: Run them and the window's timeline and live tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_live.py \
  tests/test_gui_timeline.py tests/test_gui_timeline_dose.py tests/test_gui_timeline_env.py \
  tests/test_gui_timeline_reduced.py tests/test_gui_timeline_lanes.py tests/test_gui_spec_experiment.py \
  tests/test_experiment_refresh.py tests/test_gui_live.py
```

Expected: all passed (the dry run: 59 passed).

- [ ] **Step 5: Commit**

```bash
git add mainwindow.py tests/test_gui_timeline_live.py
git commit -m "Timeline: the file read and the timeline built on a worker, after the live tick, the window answering meanwhile (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 7: Dose worked out on a worker, the burns' scales kept

With Dose ticked, every live tick worked the dose out again in the window's thread: the beam's width and height
(every slit and sample-height scan fitted: about 7 s at 3,000 scans, MEASURED 6) and every burn test analysed
again. Now `timelineDoseWork` does it on a worker, and a burn's scale is kept for the file under (scan, points, beam,
unit), the error it raised too, so that a tick analyses only the burns that are new or grew. The beam's width and
height are still worked out at each tick (core: Appendix B, follow-up 2).

**Announce on #55 first:** "GUI man → main man: #477 Task 7 edits `mainwindow.py`: new module-level
`timelineDoseWork`; `updateTimelineDose` (on a worker); new `timelineScaleCache`."

**Files:**
- Modify: `mainwindow.py` (as announced)
- Modify: `tests/test_gui_timeline_live.py` (one test appended)

**Interfaces:**
- Consumes: `experimentNow`, `MainWindow.TIMELINE_TASK` (Task 6); `lss_core.timeline.dose_track(..., scale_of=)`,
  `burn_scale(exp, n, beam_mm, unit)`.
- Produces: `timelineDoseWork(progress, spec, held, tl, width, notes, scales) -> (held, track, width, height,
  source)`; `MainWindow.timelineScaleCache(spec) -> dict` (one per SPEC file, as `timelineFitCache`).

- [ ] **Step 1: Write the failing test**

**Append to `tests/test_gui_timeline_live.py`:**

```python
@needs_nx
def test_the_dose_is_worked_out_on_a_worker_and_only_new_burns_are_analysed(window, qapp, recorder, tmp_path,
                                                                           monkeypatch):
    """#477: with Dose ticked, a live tick worked the dose out in the window's thread, the burn tests analysed again
    every time (seconds: the beam's height alone fits every sample-height scan). Now on a worker, with the burns'
    scales kept for the file: a tick analyses only the burns that are new. A stand-in scale, as
    tests/test_gui_timeline_dose.py uses."""
    import threading
    asked = []

    def scale(exp, n, beam_mm, unit='photons', **kw):
        asked.append((n, threading.current_thread() is threading.main_thread()))
        return timelinemod.DoseScale(n, 1.0e13, 'intensity'), 'photons/mm2'
    monkeypatch.setattr(timelinemod, 'burn_scale', scale)
    spec = long_nx(tmp_path / 'live', 2)
    _open(window, qapp, spec, tmp_path)
    tab = window.timelineTab
    window.ui.PlotWidget.setCurrentWidget(tab)
    qapp.processEvents()
    tab.doseCheckBox.setChecked(True)
    qapp.processEvents()
    first = sorted({n for n, _main in asked})
    assert first and set(first) <= {14, 15, 29, 30} and not any(main for _n, main in asked)
    rows = len(tab.view.items['dose'])
    assert rows == len(tab.view.dose.rows) > 0
    long_nx(tmp_path / 'live', 3)                                        # 15 scans more: burns 44 and 45
    window.updateTimeline()
    again = [n for n, _main in asked[len(first):]]
    assert again and set(again) <= {44, 45} and not any(main for _n, main in asked)
    assert len(tab.view.items['dose']) == len(tab.view.dose.rows) > rows
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it to see it fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_timeline_live.py -k dose`

Expected: 1 failed: the burns' scales asked for in the window's thread (`... and not True`) (the dry run: 1 failed, `... and not True`).

- [ ] **Step 3: The dose on a worker**

**`mainwindow.py`, edit 1: timelineDoseWork, beside runRemake.** Replace:

```python
def scanRanges(values):
    """'6-9, 11' for scan numbers: consecutive runs written as ranges."""
```

with:

```python
def timelineDoseWork(progress,spec,held,tl,width,notes,scales):
    """F107's dose on the timeline (lss_core.timeline.dose_track) on a worker (#477): no Qt object is touched.
    ``held``: the window's (key, Experiment) of ``spec`` (experimentNow); ``width``: the beam's width typed in the
    Burn tab (mm), else from the slit scans (F109); the height from the sample-height scans. ``scales``: {(burn scan,
    its points, beam, unit): (DoseScale, unit), or the error it raised}, kept by the window for its file, so that a
    live tick analyses only the burns that are new or grew. Returns (held, track, width, height, the height's
    source)."""
    from lss_core import dose as dosemod
    from lss_core import timeline as timelinemod
    p=progressmod.ensure(progress)
    p.start(3,'the beam')
    held=experimentNow(spec,held)
    exp=held[1]
    width=float(width or exp.beam_width().width_mm or 1.0)
    bh=exp.beam_height()
    height=bh.height_mm if bh.height_mm else dosemod.DEFAULT_HEIGHT_MM
    p.step(text='the dose of every scan and the burn tests')
    points={sp.scan: sp.points for sp in tl.spans}

    def scale_of(n,unit='photons'):
        key=(n,points.get(n),(width,height),unit)
        if key not in scales:
            try:
                scales[key]=timelinemod.burn_scale(exp,n,(width,height),unit)
            except Exception as e:                  # kept too: not analysed again at every tick
                scales[key]=e
        if isinstance(scales[key],Exception):
            raise scales[key]
        return scales[key]
    track=timelinemod.dose_track(exp,tl,(width,height),notes=notes,scale_of=scale_of)
    p.step()
    return held,track,width,height,bh.source


def scanRanges(values):
    """'6-9, 11' for scan numbers: consecutive runs written as ranges."""
```

**`mainwindow.py`, edit 2: updateTimelineDose's docstring, its imports gone.** Replace:

```python
    def updateTimelineDose(self):
        """Work out the dose each spot has received (lss_core.timeline.dose_track)
        and colour the sx line by it; kept while the file is unchanged."""
        from lss_core import timeline as timelinemod
        from lss_core import dose as dosemod
        tab=getattr(self,'timelineTab',None)
```

with:

```python
    def updateTimelineDose(self):
        """Work out the dose each spot has received (lss_core.timeline.dose_track)
        and colour the sx line by it; kept while the file is unchanged. #477: worked out on a worker
        (timelineDoseWork), the burn tests' scales kept for the file (timelineScaleCache)."""
        tab=getattr(self,'timelineTab',None)
```

**`mainwindow.py`, edit 3: The dose on a worker.** Replace:

```python
        try:
            exp=self.burnExperiment()
            width=float((self.prefs.get('burn') or {}).get('beam_width') or exp.beam_width().width_mm or 1.0)   # F109
            bh=exp.beam_height()
            height=bh.height_mm if bh.height_mm else dosemod.DEFAULT_HEIGHT_MM
            self.ui.statusBar.showMessage('Timeline: working out the dose of every scan and the burn tests...',5000)
            track=timelinemod.dose_track(exp,tab.view.timeline,(width,height),notes=self.timelineNotes())
        except Exception as e:
            self.log.info('timeline dose not worked out: %s',e,exc_info=True)
            self.notify('The dose could not be worked out for the timeline: %s' % e,title='Timeline')
            tab.view.set_dose(None)
            return
        self.timelineDoseCache=(self.timelineKey,track)
```

with:

```python
        if self.TIMELINE_TASK in self.backgroundLabels:      # a reading runs: it works the dose out after it
            return
        spec=self.specFileName
        held=getattr(self,'_specExperiment',None)
        key=self.timelineKey
        try:
            self.ui.statusBar.showMessage('Timeline: working out the dose of every scan and the burn tests...',5000)
            out=self.runInBackground(self.TIMELINE_TASK,timelineDoseWork,spec,held,tab.view.timeline,
                                     (self.prefs.get('burn') or {}).get('beam_width'),self.timelineNotes(),
                                     self.timelineScaleCache(spec))
        except progressmod.Cancelled:
            return                                           # as it was; Dose stays ticked, asked again next time
        except Exception as e:
            self.log.info('timeline dose not worked out: %s',e,exc_info=True)
            self.notify('The dose could not be worked out for the timeline: %s' % e,title='Timeline')
            tab.view.set_dose(None)
            return
        if out is statusprogress.BUSY or self.specFileName!=spec or self.timelineKey!=key:
            return                                           # another file or reading meanwhile: not this one's
        held2,track,width,height,source=out
        if getattr(self,'_specExperiment',None) is held:
            self._specExperiment=held2
        if not tab.doseCheckBox.isChecked():                 # unticked meanwhile
            return
        self.timelineDoseCache=(self.timelineKey,track)
```

**`mainwindow.py`, edit 4: The Dose box's tooltip says the height's source.** Replace:

```python
            ['%d scans, %s; beam %g x %.3g mm (%s).' % (len(track.rows),track.unit or 'no dose',width,height,
                                                      bh.source or 'default')]
```

with:

```python
            ['%d scans, %s; beam %g x %.3g mm (%s).' % (len(track.rows),track.unit or 'no dose',width,height,
                                                      source or 'default')]
```

**`mainwindow.py`, edit 5: timelineScaleCache, one dict per SPEC file.** Replace:

```python
    def timelineFitCache(self,spec):
```

with:

```python
    def timelineScaleCache(self,spec):
        """#477: the burn tests' dose scales of SPEC file ``spec`` (timelineDoseWork), kept between ticks; one dict
        per file, as timelineFitCache."""
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineScaleCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineScaleCache=(spec,{})
        return held[1]

    def timelineFitCache(self,spec):
```

- [ ] **Step 4: Run it and the dose tests**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n 4 -q tests/test_gui_timeline_live.py \
  tests/test_gui_timeline_dose.py tests/test_gui_timeline.py tests/test_gui_spec_experiment.py
```

Expected: all passed (the dry run: 27 passed). `tests/test_gui_timeline_dose.py::test_nx_burns_set_the_scale`
is slow (`-m slow`) and runs nightly; to run it now: add `-m slow -k nx_burns`.

- [ ] **Step 5: Commit**

```bash
git add mainwindow.py tests/test_gui_timeline_live.py
git commit -m "Timeline: the dose worked out on a worker, a burn test's scale kept for the file (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 8: the bench, and the quick suite's guard

`tests/timelinebench.py` measures the timeline in the real window (each step until painted once; the longest
freeze by a 5 ms timer). The bench writes its section of `docs/timings.md` at 300 and 3,000 scans (`benchout` of
#475 keeps the other benches' sections); the guard runs in the quick suite at 300 scans. Its limits are about ten
times what the dry run measured, for CI's slower runners, and its structural check (a handful of items made by one
scan more) does not depend on the machine.

**Files:**
- Create: `tests/timelinebench.py`, `tests/test_bench_timeline.py`
- Modify: `tests/test_gui_timeline_live.py` (the guard appended)
- Modify: `docs/timings.md` (written by the bench in Step 4)

**Interfaces:**
- Consumes: everything above (`TimelineView.made`, `updateTimeline`, `liveUpdate`, `zoom`, `fit_all`).
- Produces: `timelinebench.measure(window, qapp, folder, copies, steps=STEPS) -> dict`, `timelinebench.Beat`,
  `timelinebench.growing(folder, copies)`, `timelinebench.fonts()`.

- [ ] **Step 1: Write the measurements and the guard**

**Create `tests/timelinebench.py`:**

```python
"""Timing the timeline tab at thousands of scans (#477), for its bench (test_bench_timeline.py) and the quick suite's
guard (test_gui_timeline_live.py): NX school's 15 scans repeated (test_point_times_once.long_nx, as #476 and #477
measured), in the real window, offscreen. Public data only; every file under the caller's folder.

Each step is timed from the call until the view has painted once (``repaint`` of the viewport; the update the
step asked for is let through after the timing, as the event loop would paint it instead). A step that may hand
work to a thread is also timed by its longest freeze: the longest gap between two ticks of a 5 ms timer while it
runs, that is, the longest time the window could not handle an event (Beat)."""
import time

import numpy as np
from PyQt5.QtCore import QEvent, QPointF, QTimer, Qt
from PyQt5.QtGui import QFontDatabase, QMouseEvent
from PyQt5.QtWidgets import QApplication

from test_point_times_once import long_nx

STEPS = ('first', 'fresh', 'paint', 'live', 'tick', 'zoom', 'hover', 'env', 'resize')


class Beat:
    """(seconds, longest freeze) of a call: the freeze is the longest gap between two ticks of a 5 ms timer."""

    def __init__(self):
        self.last, self.gap = None, 0.0
        self.timer = QTimer()
        self.timer.setInterval(5)
        self.timer.timeout.connect(self._tick)

    def _tick(self):
        now = time.perf_counter()
        self.gap = max(self.gap, now - self.last)
        self.last = now

    def run(self, fn):
        self.last, self.gap = time.perf_counter(), 0.0
        self.timer.start()
        t = time.perf_counter()
        try:
            fn()
        finally:
            total = time.perf_counter() - t
            self._tick()
            self.timer.stop()
            QApplication.processEvents()                       # the update the step asked for: not timed
        return total, self.gap


def growing(folder, copies):
    """(the path of a SPEC file of ``copies`` × 15 scans, a function that adds the next scan to it as a live run
    writes it)."""
    full = long_nx(folder / 'full', copies + 1)
    lines = open(full, encoding='utf-8').read().splitlines(True)
    starts = [k for k, line in enumerate(lines) if line.startswith('#S ')] + [len(lines)]
    path = str(folder / 'live')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(lines[:starts[copies * 15]])
    at = [copies * 15]

    def add():
        k = at[0]
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.writelines(lines[starts[k]:starts[k + 1]])
        at[0] += 1
    return path, add


def _move(view, x, y):
    ev = QMouseEvent(QEvent.MouseMove, QPointF(x, y), Qt.NoButton, Qt.NoButton, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), ev)
    QApplication.processEvents()


def fonts():
    """How many font families Qt has: offscreen on some PCs none, and then no label is drawn (the times are less)."""
    return len(QFontDatabase().families())


def measure(window, qapp, folder, copies, steps=STEPS):
    """{step: value} of the timeline at ``copies`` × 15 scans, for the ``steps`` asked (STEPS):
    'first': (s, freeze) of the tab shown, the file read and drawn; 'fresh': s, the view drawn again from nothing;
    'paint': s, a paint at Fit all; 'live': (s, freeze, items made) of the timeline's update after one scan more;
    'tick': (s, freeze) of a whole live tick (liveUpdate, until the timeline has the new scan); 'zoom': s, the worst
    of 5 zoom steps in from Fit all, painted; 'hover': (s, s) average and worst of 60 mouse moves over the lanes;
    'env': (s, s) the Environment lane on (Monc) and off, painted; 'resize': s, the window 80 px taller (the lanes
    grow), painted."""
    path, add = growing(folder, copies)
    w = window
    w.resize(1600, 1000)
    w.show()
    qapp.processEvents()
    w.resize(1600, 1)                                          # its least height: the lanes below their most, so that a
    #                                                            resize changes them
    w.ui.PlotWidget.setCurrentIndex(0)                         # another tab: 'first' shows the timeline's
    w.openSpecFile(fname=path)
    w.directory = str(folder)
    qapp.processEvents()
    tab = w.timelineTab
    v = tab.view
    paint = v.viewport().repaint
    beat = Beat()
    out = {}
    out['first'] = beat.run(lambda: (w.ui.PlotWidget.setCurrentWidget(tab), paint()))
    if 'fresh' in steps:
        tl, notes = v.timeline, v.notes

        def fresh():
            if hasattr(v, '_drop'):
                v._drop()
            else:                                               # before #477
                v.scene().clear()
            v.set_timeline(tl, notes)
            paint()
        out['fresh'] = min(beat.run(fresh)[0] for _ in range(2))
    if 'paint' in steps:
        v.fit_all()
        paint()
        out['paint'] = min(beat.run(paint)[0] for _ in range(3))
    if 'live' in steps:
        add()
        made = getattr(v, 'made', 0)
        total, freeze = beat.run(lambda: (w.updateTimeline(), paint()))
        out['live'] = (total, freeze, getattr(v, 'made', 0) - made)
    if 'tick' in steps:
        add()
        n = len(v.items['scans'])

        def tick():
            w.liveUpdate()
            for _ in range(200):
                qapp.processEvents()                            # the timeline follows the tick, and is painted
                if len(v.items['scans']) > n:
                    break
        out['tick'] = beat.run(tick)
    if 'zoom' in steps:
        v.fit_all()
        paint()
        out['zoom'] = max(beat.run(lambda: (v.zoom(1.25), paint()))[0] for _ in range(5))
        v.fit_all()
        paint()
    if 'hover' in steps:
        qapp.processEvents()
        vw = v.viewport().width()
        rows = [v.lane_top(k)[0] + 20 for k in ('events', 'height', 'scans')]
        times = [beat.run(lambda x=int(vw * (k + 0.5) / 20), y=y: _move(v, x, y))[0] for k in range(20) for y in rows]
        out['hover'] = (float(np.mean(times)), max(times))
    if 'env' in steps:
        box = tab.envComboBox
        on = beat.run(lambda: (box.setCurrentIndex(box.findData('Monc')), paint()))[0]
        off = beat.run(lambda: (box.setCurrentIndex(0), paint()))[0]
        out['env'] = (on, off)
    if 'resize' in steps:
        h = w.height()
        out['resize'] = beat.run(lambda: (w.resize(1600, h + 80), paint()))[0]
        w.resize(1600, h)
        qapp.processEvents()
    return out
```

**Append to `tests/test_gui_timeline_live.py`:**

```python
@needs_nx
def test_a_live_tick_at_300_scans_stays_quick_and_makes_only_the_new_scans_items(window, qapp, recorder, tmp_path):
    """The quick suite's guard (#477), at 300 scans (NX school repeated; tests/timelinebench.py): one scan more makes a
    handful of items, and its update, its longest freeze, a zoom step and a mouse move stay quick. MEASURED in the
    plan's dry run (the CPU shared with other sessions): the update 0.04-0.05 s, its longest freeze 0.02-0.03 s, 5
    items made; a zoom step 0.006-0.009 s; a mouse move 0.001 s. Before #477: the update 0.27 s, all of it a freeze,
    and every item made again. The limits are about ten times what was measured, for CI's slower runners."""
    import timelinebench as tb
    got = tb.measure(window, qapp, tmp_path, 20, steps=('live', 'zoom', 'hover'))
    total, freeze, made = got['live']
    assert 0 < made <= 20, made
    assert total < 0.5 and freeze < 0.25, got['live']
    assert got['zoom'] < 0.1 and got['hover'][0] < 0.05, got
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run the guard**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -n0 -q tests/test_gui_timeline_live.py -k 300`

Expected: 1 passed in about 3 s (the dry run: 1 passed in 2.9 s). It guards Tasks 1–7, so it has no failing-first
run; if its update takes more than 0.1 s or its freeze more than 0.05 s on your machine, say so in your report (CI
runners are slower), but do not raise the limits.

- [ ] **Step 3: Write the bench**

**Create `tests/test_bench_timeline.py`:**

```python
"""Wall-clock timing of the timeline tab (#477) at 300 and 3,000 scans: NX school's 15 scans repeated, the real
window, offscreen (tests/timelinebench.py says how each step is timed).

Not a pass/fail test: it writes its section of docs/timings.md (or of the file in LSS_BENCH_OUT), between the
marks ``<!-- bench:timeline -->`` (tests/benchout.py). Run with

    pytest -m bench -n0 -s tests/test_bench_timeline.py

The aims are #477's: a live tick under 100 ms and an interaction under 50 ms at 3,000 scans."""
import os
import platform

import pytest

import benchout
import timelinebench as tb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('LSS_BENCH_OUT', os.path.join(ROOT, 'docs', 'timings.md'))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

pytestmark = [pytest.mark.gui, pytest.mark.bench,
              pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]

ROWS = (('first', 'the tab shown: the file read and drawn (s; longest freeze)', ''),
        ('fresh', 'the view drawn again from nothing', ''),
        ('paint', 'a paint at Fit all', ''),
        ('live', 'one scan more: the timeline\'s update (s; longest freeze; items made)', 'freeze < 0.1'),
        ('tick', 'one scan more: the whole live tick (s; longest freeze)', 'freeze < 0.1'),
        ('zoom', 'a zoom step in from Fit all, painted (worst of 5)', '< 0.05'),
        ('hover', 'a mouse move over the lanes (average; worst of 60)', '< 0.05'),
        ('env', 'the Environment lane on (Monc); off', ''),
        ('resize', 'the window 80 px taller: the lanes grow', ''))


def _cell(v):
    if isinstance(v, tuple):
        return '; '.join(('%d' % x) if isinstance(x, int) else ('%.3f' % x) for x in v)
    return '%.3f' % v


def test_timeline_timings(window, qapp, recorder, tmp_path):
    got = {}
    for copies in (20, 200):
        folder = tmp_path / ('n%d' % copies)
        folder.mkdir()
        got[copies] = tb.measure(window, qapp, folder, copies)
    lines = ['## The timeline tab at thousands of scans (#477)', '',
             'Written by `pytest -m bench -n0 tests/test_bench_timeline.py`. NX school\'s 15 scans repeated (public '
             'data), the real window at its least height, offscreen Qt (%d font families: with none, no label is '
             'drawn), %s, Python %s. Seconds; single run. "Longest freeze": the longest time the window handled no '
             'event. The aims are #477\'s, at 3,000 scans.' % (tb.fonts(), platform.machine(),
                                                                platform.python_version()), '',
             '| Step | 300 scans | 3,000 scans | Aim at 3,000 |', '|---|---|---|---|']
    lines += ['| %s | %s | %s | %s |' % (text, _cell(got[20][k]), _cell(got[200][k]), aim) for k, text, aim in ROWS]
    benchout.write_section(OUT, 'timeline', lines)
    print('\n'.join(lines))
    assert recorder.exceptions == []
```

- [ ] **Step 4: Run the bench and keep its table**

```bash
QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest -m bench -n0 -s -q tests/test_bench_timeline.py
```

Expected: 1 passed in about 15 s; `docs/timings.md` ends with the section `<!-- bench:timeline -->` …
`<!-- /bench:timeline -->`, 9 rows (the dry run: 1 passed in 11 s; at 3,000 scans one scan more froze the window for 0.083 s and made 5 items, a zoom step took 0.028 s, offscreen without fonts). Read the 3,000-scan column: the zoom step should be
under 0.05 s and one scan more should make a handful of items. If it is far from the plan's table (MEASURED 1), stop
and report: do not commit a table that contradicts the guard. The header line says how many font families offscreen
Qt had (none on some PCs: then no label is drawn).

- [ ] **Step 5: Commit**

```bash
git add tests/timelinebench.py tests/test_bench_timeline.py tests/test_gui_timeline_live.py docs/timings.md
git commit -m "Timeline: bench at 300 and 3,000 scans, and a 300-scan guard in the quick suite (#477)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```


### Task 9: the trail

**Files:**
- Modify: `docs/MANUAL_NOTES.md` (a new entry at the end)
- Create: `docs/notes/2026-12-06-timeline-thousands.md`

No `OUTPUT_DECISIONS` row: nothing saved or exported changes. No `COMPARISONS` row: no method changed. The manual
and the GUI map are not regenerated (main man does those at a release).

- [ ] **Step 1: The manual's notes**

**Append to `docs/MANUAL_NOTES.md`:**

```markdown
## The timeline tab stays quick at thousands of scans (#477, 2026-12-06)

- **Control:** the Timeline tab (its lanes, Fit all, Dose, the Environment list).
- **What it does:** a file of thousands of scans (a long live run) no longer makes the tab slow. A live tick reads
  the file on a worker while the window keeps answering, and draws only the new scans' items; turning Dose or an
  Environment column on or off redraws that lane alone; a taller or shorter window moves the lanes and resizes the
  thumbnails where they are. In one benchmark run on the GUI manager's PC (offscreen, other sessions running), at
  3,000 scans: a zoom step 0.03–0.04 s (0.11 s before), a paint at Fit all 0.03 s (0.10 s), one scan more 0.10 s
  of the window not answering (2.7 s before), the Environment lane on 0.2 s (0.7 s), a window resize 0.1 s (0.5 s)
  (`docs/timings.md`, section "The timeline tab at thousands of scans").
- **When to use it:** as before; with a long file, zoom in and keep looking while it grows.
- **Caveat:** a zoom is now kept when the file grows (before, every tick showed the whole file again); at Fit
  all the whole file, with its new scans, is still shown. While a long file is read the status bar shows
  "Timeline" with a Cancel button for a moment; Cancel leaves the tab as it was, and the next change reads it again.
  The re-referencing and macro-file markers are drawn as dots, at most one per pixel: markers that fall on the same
  pixel show as one dot, and the tooltip is the nearest dot's (within 2 px of its edge); a dot's tooltip now wins
  over a "set sh 0" line drawn through it. Bars, lines and hatching are drawn without antialiasing (crisper on
  whole pixels); the thumbnails, the dots and the sx and Environment lines keep it. Labels are sorted out for the
  part of the file in view, and again after a scroll: at the left edge of the view a label is shown when it fits
  there. The Environment list is no longer emptied and refilled by a live tick, so it stays open. With Dose ticked
  the dose is worked out on a worker; a burn test's scale is kept for the file, so a tick analyses only new burns,
  but the beam's height is still worked out from every sample-height scan at each tick (seconds at thousands of
  scans; the window keeps answering). The window can again be made shorter after the lanes have grown with it.
  Saved numbers and files are unchanged.
- **Where:** `timelineview.py`; `mainwindow.py` `updateTimeline`, `timelineWork`, `updateTimelineDose`,
  `timelineDoseWork`; note `docs/notes/2026-12-06-timeline-thousands.md`.
```

- [ ] **Step 2: The note**

**Create `docs/notes/2026-12-06-timeline-thousands.md`:**

```markdown
# The timeline tab at thousands of scans: where the time went, and what was done (#477)

- **Date, who:** 2026-12-06, GUI manager (the owner, 2026-12-05: "the timeline (it's unfinished but looks busy, is it
  slow when loaded with data and scans?")
- **Answer:** it was slow, in the view and in the window: every live tick read the file and built the timeline in
  the window's thread (#476 made the core's part linear), then cleared the scene and drew all of it again; every
  overlay and every resize drew it all again too. Now the reading runs on a worker, each lane is a group of items
  kept by key (a tick makes only the new scans' items; an overlay redraws its lane; a resize moves the lanes), the
  markers are rows of dots, the sx line is drawn in pieces, and the view draws without antialiasing but for its
  curves.
- **How it is known:** `pytest -m bench -n0 tests/test_bench_timeline.py` (NX school's 15 scans repeated, the real
  window, offscreen; `docs/timings.md`); the quick suite's guard
  `tests/test_gui_timeline_live.py::test_a_live_tick_at_300_scans_stays_quick_and_makes_only_the_new_scans_items`;
  the drawing of every incremental path is compared with a fresh build's (`tests/test_gui_timeline_lanes.py`).
- **Before → after at 3,000 scans** (one bench run each on the GUI manager's PC, other sessions running; seconds):

  | Step | Before | After |
  |---|---|---|
  | one scan more: the timeline's update, longest freeze | 2.74 | 0.10 |
  | a zoom step from Fit all, painted | 0.11 | 0.03–0.04 |
  | a paint at Fit all | 0.10 | 0.03 |
  | a mouse move | 0.001 | 0.001 |
  | the Environment lane on (Monc) | 0.73 | 0.21 |
  | the window 80 px taller | 0.53 | 0.10–0.14 |
  | the tab shown, longest freeze | 4.10 | 0.33 |

- **Found on the way** (measured, offscreen):
  - one path of many points is a trap: the sx line as one path of 4,200 points took 70 ms to paint at Fit all, in
    pieces of 50 points 8 ms; the 399 gaps merged into one hatched path 392 ms, as 399 rectangles 23 ms;
  - offscreen Qt on this PC has no fonts (0 families), so no label is drawn and the times are a little less; with
    `QT_QPA_FONTDIR` pointed at the system's font folder it has 304, and the bench table says which;
  - a gen-2 garbage collection of the window's process (30–40 ms) falls in most ticks at 3,000 scans;
  - the window's own part of a live tick, without the timeline (the SPEC read and `updateSeries`), is 0.14–0.16 s
    at 3,000 scans: the next step for a live tick under 0.1 s is there, in `lss_core.series` (main man's);
  - with Dose ticked, `Experiment.beam_height()` fits every sample-height scan at every call (about 7 s at 3,000
    scans, now on the worker): a cache per reading of the file, as `series_info` (#476), would let the dose follow
    a live file;
  - the synthetic beamtime's `mca` files (#477's lead): the window opens them (medium 60 scans, large 400), selects
    every scan, shows every tab and takes a live update without an exception, in pytest and in a plain script;
    their scans have no `#D`, `#L` or data lines, so the timeline says "No scan of this file has a time." A script
    that expected scans on the timeline would fail by itself;
  - the lane labels' fixed heights in a layout held the window at the grown lanes' height after its next layout
    (923 px when 700 were asked); they are now placed by hand.
- **Numbers that changed:** none (display only).
```

If your bench numbers (Task 8) differ from those in the two texts by more than 20 %, put yours in both, and say so
in your report.

- [ ] **Step 3: Check the privacy of what is added, and commit**

```bash
git diff --cached --stat
git add docs/MANUAL_NOTES.md docs/notes/2026-12-06-timeline-thousands.md
git diff --cached | grep -n -i -e users -e appdata -e "$USERNAME" && echo 'STOP: a local path or a name' || echo clean
git commit -m "Trail for the timeline at thousands of scans (#477): manual notes, a note" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

Expected: `clean`.


## Appendix A: old assertions and their new form (rule 1)

### tests/test_gui_timeline.py — 1 line rewritten

| Test | Old | New | Meaning kept |
|---|---|---|---|
| `test_the_nx_timeline_is_drawn_when_the_tab_is_shown` | `tips = [i.toolTip() for i in v.items['events']]`, then 1 "new sample?", 3 "re-referenced by", 4 "aborted" | `tips = [...the same...] + v.mark_tips()`, then the same three counts | NX's set-zero line, its three re-references and its four aborts are drawn with their tooltips. The re-references' markers are now a row of dots (Task 4): their tooltips are the row's, `mark_tips()`; `items['events']` keeps the lines and the "×" labels. Task 4's `test_the_event_markers_are_rows_of_dots_with_their_tooltips` checks that a real help event on a dot shows that tooltip |

### Tests added

- `tests/test_gui_timeline_live.py`: Task 1 (the fit cache), Task 6 (four: the worker, after the tick, another file,
  Cancel), Task 7 (Dose), Task 8 (the guard).
- `tests/test_gui_timeline_lanes.py`: Task 2 (the mapping), Task 3 (four: a grown file, an overlay, a resize, the
  zoom kept, each against a fresh build where it draws), Task 4 (four: the dots, the sx pieces, the declutter in view,
  antialiasing), Task 5 (the labels).

### Tests deleted

None.


## Appendix B: choices taken, and the trade-offs left to the owner

**Better but more work, taken unasked (owner's rule, 2026-12-05):**

1. **Keys hold what an entry is drawn from**, not only (scan, points): a scan's kind, times and fit, an event's
   answer, a result's version. The issue said "keyed by (scan, points)"; with only that, a scan whose series was
   found by a later scan, or a "set sh 0" answered, would keep its old drawing. Every incremental path is tested
   against a fresh build's drawing, item for item (`_drawing`).
2. **A lane resize places items where they are** (the thumbnails resized, the labels and lines moved) instead of
   making them again: 0.10–0.13 s at 3,000 scans for the whole window's resize, against 0.53 s.
3. **The zoom is kept on a live tick** (visible change 1): watching a growing file zoomed in was not possible.
4. **The Dose overlay moved to a worker too, with the burns' scales kept** (Task 7): a live tick with Dose ticked
   took seconds of freeze.
5. **The Environment list is not refilled by a tick**, and a column chosen is read on a worker.
6. **The lane labels' defect fixed** (Task 5), found by this plan's dry run, with its own test.
7. **`column_track` not cached** by (scan, points), against the issue's text: a scan's times depend on its series'
   first scan (READ), so such a cache could keep a wrong time; it runs on the worker (0.07 s at 3,000 scans).

**Trade-offs, with the plan's default:**

1. **The labels are not merged into one path per lane** (default), against the issue's "merge the markers and labels
   into one path per lane". MEASURED: the labels shown cost 2 ms of a paint at Fit all, and a merged path is slower
   (392 ms for the merged gaps against 23 ms). Only the markers are merged, into rows of dots. The other choice
   would draw labels that cannot be told apart by their tooltips or the declutter.
2. **Antialiasing off for the view, on for its curves** (default), against all on (as before: a paint at Fit all
   66 ms instead of 41 at 3,000 scans, softer edges) or all off (the sx and Environment lines uneven, 1 or 2 px).
3. **The aims at 3,000 scans:** a zoom step (0.03–0.04 s) and a mouse move (0.001 s) meet "an interaction under 50
   ms"; a live tick is at 0.09–0.10 s of freeze, at the edge of "under 100 ms", and cannot go lower than the
   window's own reading of the tick (0.155 s with another tab shown; MEASURED 7) without main man's
   `updateSeries` work (follow-up 1). Turning the Environment lane on (0.2 s: 3,000 paths) and a window resize (0.1
   s) are not under 50 ms. Default: as planned; a level of detail for the Environment lane (its points reduced to
   a minimum and a maximum per pixel column at Fit all) is a follow-up issue if the owner counts a toggle as an
   interaction (a probe drew the 3,000 paths in 60 pieces: 0.021 s instead of 0.090 s, but the paint stayed at
   0.055–0.066 s).

**Follow-ups for main man (core; this plan does not wait for them):**

1. `MainWindow.updateSeries` runs `lss_core.series.scan_info` and `all_series` on the whole file at every live tick
   (0.088 s of the window's 0.155 s at 3,000 scans): `Experiment.series_info()` (#476) already has them once per
   reading.
2. `Experiment.beam_height()` and `beam_width()` fit every sample-height and slit scan at each call (about 7 s at
   3,000 scans): a cache per reading, as `series_info`, would let Dose follow a live file.


## Appendix C: self-review

- **Spec coverage (the issue's "Work"):**
  - Incremental live update: the height fits kept (Task 1, #476's cache); the view makes only the new scans' items
    (Task 3, `_sync`); the core build on a worker, touching no Qt (Task 6, `timelineWork`); a live tick never blocks:
    it asks for the timeline after itself (Task 6), the Dose too (Task 7).
  - One lane redrawn: `_Lane` groups; `set_env`, `set_dose`, `set_reduced` → `_redraw` (Task 3); a lane resize moves
    the groups and places what depends on the height (Task 3).
  - Level of detail: markers merged into rows of dots, declutter on the items in view, antialiasing decided by look
    and numbers (Task 4); labels not merged (Appendix B, trade-off 1).
  - `HeightThumb._map`: the range once (Task 2).
  - A bench at 300 and 3,000 scans (rebuild, live +1, zoom, hover, and the toggle and resize) in `docs/timings.md`
    and a quick-suite guard (Task 8).
  - The lead (the `mca` files): investigated, no defect (MEASURED 10).
- **No task leaves the suite red:** Task 4 rewrites the one test that read the markers as items in the same commit;
  Task 5 lands before Task 6, whose nested event loop made the labels' defect show.
- **Placeholders:** none. Every code block is the text the dry run applied; every command was run there.
- **Names used across tasks:** `timelineFitCache`, `timelineScaleCache`, `experimentNow`, `timelineWork`,
  `timelineDoseWork`, `TIMELINE_TASK`, `timelineResults`, `_Lane`, `_Marks`, `_SmoothPath`, `_sync`, `_draw`,
  `_redraw`, `_drop`, `is_fitted`, `made`, `mark_at`, `mark_tips`, `_crowd_x`, `SX_PIECE`, `MARK_SLOP`: checked
  against the code blocks by the dry run.
- **Privacy:** the plan, its code and its commit messages hold no local path and no account name (checked by a grep
  for `Users`, `AppData` and the account before handing over).
- **Risks:** the guard's limits on a slow CI runner (measured ten times under them here); other sessions' edits in
  `mainwindow.py` near `updateTimeline` or `liveRead` (the Replace blocks are exact: re-read before Tasks 1, 6, 7);
  offscreen has no fonts on this PC (MEASURED 9), so label widths in the tests are not the screen's; GC pauses make
  the 3,000-scan freeze vary by about 0.04 s.
