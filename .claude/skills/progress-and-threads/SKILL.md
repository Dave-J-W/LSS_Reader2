---
name: progress-and-threads
description: Add percent complete, Cancel or worker threads to a new long-running action in LSS_Reader2 the way #398 does, and avoid the traps it hit - measure before threading (the GIL makes small scipy fits slower on threads), lss_core functions take progress=/workers= and stay Qt-free, results identical for any number of workers (invariant I47), the window's startProgress/stepProgress (repaint only, never processEvents in a loop), runInBackground/waitForTask for core calls, prefetchFrames before frame loops, MirroredDialog for loops a reader drives, a fixed-size status bar, warnings and shared caches under threads, and the tests that catch each. Use when making anything slow faster, when adding a progress bar or Cancel, when touching lss_core/progress.py, statusprogress.py or the window's loops, and when a GUI test fails only on GitHub's runner.
---

# Progress, Cancel and threads (#398)

The write-up with the measurements is `docs/notes/2026-12-03-speed-progress-threads.md`. The script-facing API is
in `docs/SCRIPTING.md`, "Progress, Cancel and threads".

## 1. Measure before threading

- **Where the time goes:** `LSS_BENCH_SIZE=medium pytest -m bench -s -n0 tests/test_bench_beamtime.py` times every
  call of the synthetic beamtime.
- **Before against after:** `python tests/tools/bench_compare.py --before <a worktree of the old commit> <cases>`.
  Each run is a fresh process and the two checkouts alternate; `--list` gives the cases.
- **Threads pay only where the time is a wait** (frames on a network drive) or in large numpy operations, which
  release the GIL.
  - Many small scipy fits get **slower** on threads: 500 XeRay fits took 1.5 s on 1 thread and 2.4–3.2 s on 2–4.
  - Processes cost about 1.5 s each to start (scipy's imports), more than such fits take.
  - Decoding TIFFs from a local disk was 1.5–2 × slower on threads.
- **Faster without threads** is often the better win: the same arithmetic with less overhead.
  - One batched SVD screens the double exponential's rate pairs. The pairs near the least χ² are refitted one at
    a time, so the choice stays the loop's; the margin is measured (`trends.GRID_TIE`).
  - One Delaunay triangulation is shared by arrays with the same points (`gid.griddata(..., triangulation=)`).
  - The escape fractions are worked out once per energy axis.
  - Never change a float to gain speed (rule 1). An analytic Jacobian was dropped because values moved.
- **Compiled code (C, C++, Cython, Numba) was not tried in #398.** The measured options and their costs are in
  `docs/notes/2026-12-03-compiled-code-and-processes.md`. A pool of processes started once ran 1000 small fits
  3.8 × faster with identical results (`tests/tools/bench_pool_vs_threads.py`); threads made them slower.

## 2. In `lss_core` (no Qt, ever)

- **Arguments:** take `progress=None` and `workers=None`. Start with `p = progressmod.ensure(progress)`, then
  `p.start(total, text)` and `p.step()` once per unit. `step` raises `Cancelled` once the user cancelled. For
  parts of the whole, use `p.stage(weight, total, text)`.
- **Independent items:** `parallel_map(fn, items, workers=workers, progress=p.stage(...))`.
  - Results come back in item order, and the first error by item order is raised.
  - A `parallel_map` inside another one's worker runs as a plain loop.
- **Many small fits (pure Python under the GIL): the worker processes, #424.** Use
  `with closing(procpool.ordered_map(fn, items)) as it:` and take the results in item order. It runs on the pool
  started with the program when the pool is ready, and on the calling thread otherwise.
  - `fn` must be module-level in a module without Qt, and the items must pickle.
  - Make the loop and the pool run the same function, as `burn._measure_frame` does.
  - Prove that the numbers are the same bit for bit (I48, `tests/test_procpool.py`). For the loop, monkeypatch
    `procpool._usable` to return None.
- **Same numbers, any number of workers (I47):** each item is computed alone, by the same code. Prove it in a test:
  `workers=1` against several, `np.array_equal(a, b, equal_nan=True)` and the same dtype. Add the test to I47's
  row in `docs/physics_notes.md`.
- **Shared state under threads needs a lock:**
  - `fluorescence._escape_fractions` keeps a small cache under `_FRACTIONS_LOCK`;
  - `images.CACHE.get_or_load` loads a file once when two threads ask for it;
  - `diskcache` names its temporary files with the process and thread ids.
- **Warnings:** `warnings.catch_warnings()` changes process-wide state, so it is not thread-safe. Never decide
  anything from recorded warnings in threaded code; a suppressed one may still print. `np.errstate` is per thread.

## 3. In the window (`mainwindow.py`)

- **A loop in the window's thread:**

      p=self.startProgress('Reading MCA spectra',n)
      try:
          for ...:
              ...
              if self.stepProgress(p,text='spectrum #%d' % i): break    # Cancel
      finally:
          self.finishProgress(p)

  `stepProgress` and `repaintProgress` **only repaint** the status bar. Never add `QApplication.processEvents()`
  inside such a loop. Every timer then runs in the middle of it: a live tick inside a frame read, or a remake
  collected while the burn tab was hidden. The window's other `processEvents` calls are deliberate:
  - the waits for a worker (`waitForTask`, `gidWaitForJob`);
  - the burn test's live drawing every 150 ms (#302);
  - one each when the burn tab and the GID burn are shown.
- **A long core call:** `result=self.runInBackground(label, fn, *args)`, with `fn(progress, ...)` touching no Qt.
  - It returns `statusprogress.BUSY` when the same label is already running.
  - It raises `progressmod.Cancelled` after Cancel: catch it and leave the window as it was (`mcaFitLines` shows how).
  - It waits with `waitForTask`, which handles events and makes `liveTick` and `collectRemakes` wait for their
    next tick.
- **Frames about to be read in a loop:** call `self.prefetchFrames(paths, self.progressDialog)` first. On a local
  disk it stops at the first fast read among the first two (`images.FAST_READ_S`), so the loop reads the rest.
- **A loop that a reader drives through a `QProgressDialog`** (`specread`): wrap the dialog with
  `statusprogress.MirroredDialog(dialog, self.startProgress(label), self.repaintProgress)`, and `finish()` it in a
  `finally`.
- **The #295 loading windows stay** (the owner, 2026-12-03). Mirror them; do not remove them.
- **The status bar:** showing or hiding a widget there lays the whole window out again and applies its minimum
  height. `StatusProgress` therefore has a fixed size and toggles only its parts (`isShowing()`).
- **A new control** needs:
  - a tooltip (rule 9) and a `docs/MANUAL_NOTES.md` line;
  - an entry in `docs/gui/inventory/*.yaml`;
  - a place or a `RETIRED` reason in `ngui/layout.py`, then `python tests/tools/ngui_inventory.py`.

  The quick suite checks the last two (`test_gui_map`, `test_ngui`).

## 4. Tests that catch these (`tests/test_gui_status_progress.py`, `test_prefetch.py`, `test_progress.py`)

- **Waiting:** the `recorder` fixture makes `time.sleep` do nothing. Wait with `threading.Event().wait(s)`.
- **Progress moves:** spy on `stepProgress` or `images.prefetch`, as
  `test_reading_pilatus_frames_moves_the_bar_and_leaves_nothing_tracked` does.
- **Abort:** `QTimer.singleShot(150, dialog.cancel)` needs a wait that handles events (`waitForTask`).
- **Re-entrancy:** a `QTimer` calls `liveTick` and `collectRemakes` every 5 ms during a read, and the test asserts
  that none ran inside it (`test_no_live_update_or_remake_runs_in_the_middle_of_a_frame_read`).
- **The window's layout:** an event filter counts `LayoutRequest` on the window and the status bar
  (`test_showing_the_progress_never_lays_the_window_out_again`). Let the window settle about 0.6 s after `show()`
  first.
- **A failure only on GitHub's runner:** rerun here with every CPU busy (a few `python -c "while True: pass"`).
  `test_gui_live`'s remakes failed in 3 runs of 6 that way, and passed 16 of 16 after the fix.
- **The crash sweep's random walk** follows the list of controls, so a new control changes its sequence and can
  reach an older defect. Fix it; never grow the baselines (rule 4).

## 5. Records (rule 11)

- a `docs/COMPARISONS.md` row for a new or faster method (C95–C97 are examples), with
  `tests/tools/bench_compare.py` as its regenerate column;
- the I47 test list;
- `docs/MANUAL_NOTES.md` for what the user sees;
- a `docs/notes/` entry with the before and after;
- `docs/SCRIPTING.md` for new `progress=` / `workers=` arguments.
