# Speed, percent complete and threads: where the time went, what threads buy, before and after (#398)

- **Date, who:** 2026-12-03, perf session (asked by the owner: "performance improvement on the data reduction
  and fitting, functional status bar (percent complete displays) generation for that same task, and better
  multi threading utilization"; and, asked where this session runs and whether there is enough data to test
  on: "figure out how to make fake data of the most popular varieties and include that in a way that everyone
  can use again").
- **Where it ran:** a cloud container, 4 CPUs, 15 GB, Linux, numpy 2.5.3. The public NX school set alone is
  small (96 reflectivity frames, two GID scans), so the measurements also use a **synthetic beamtime**
  (`tests/synthetic/beamtime.py`, `beamtime.cached('medium')`: 529 frames and 229 spectra of every common kind,
  `SYNTHETIC_DATA.md` §1). The private sets were used for nothing here.
- **Answer:**
  - **Threads pay where the time is a wait.** Frames on a network drive: each file is a round trip, and read
    one after another they add up; read on several threads the waits overlap (C95). The GID patch's Qz levels
    are large numpy arrays and gain a little on threads (C97).
  - **Threads do not pay for many small fits.** A burn trend, a XeRay fit or a spectrum's line fit is a small
    scipy fit whose time is the Python interpreter's, and Python runs one thread at a time (the GIL): 500 XeRay
    fits took 1.5 s on one thread and 2.4–3.2 s on 2 or 4. Processes avoid that but cost ~1.5 s each to start
    (scipy's imports), more than these fits take. Decoding TIFFs from a local disk is not a wait either:
    threads were 1.5–2 × slower. These stay serial, made faster by doing the same arithmetic with less
    overhead (C96, C97), and the long ones run off the window's thread with a percent bar and Cancel.
  - **No number changed.** Every output is the same bit for bit (NaN equal) with 1 or several threads, with or
    without the frames read beforehand (invariant I47, its tests listed in the invariants table).
- **How it is known:** run (the table below: each case a fresh process, before and after interleaved, the
  median of 5); tests (`test_progress.py`, `test_prefetch.py`, `test_fit_speed.py`, `test_gid_speed.py`,
  `test_gui_status_progress.py`).
- **Numbers that changed:** none.

## Before and after

"Before" is the code at adba1b0 (main of 2026-12-03 with `lss_core.progress` only), "after" is this branch;
`LSS_READER_DISK_CACHE=off`, cold = the reader's memory cache emptied (the system's file cache stays warm),
warm = the call made once beforehand, latency = 20 ms added to every frame file read (a network drive,
simulated by a sleep, which waits as the network does). Threads: the default, 4 here (the CPUs, at most 8).

| What | Data | Before (s) | After (s) | Faster |
|---|---|---|---|---|
| Reflectivity, cold, local disk | NX 6–9, 96 frames | 0.273 | 0.262 | the same |
| the same, 20 ms per file (a network drive) | NX 6–9 | 2.252 | 0.719 | 3.1 × |
| Reflectivity, warm | NX 6–9 | 0.081 | 0.082 | the same |
| GID patch (`exp.gid`), warm | NX 11–12 | 1.925 | 1.193 | 1.6 × |
| Burn test | NX scan 15 | 1.469 | 1.097 | 1.3 × |
| Burn test | NX scan 14 | 1.020 | 0.664 | 1.5 × |
| MCA line fits, escapes not stripped | 50 spectra (`xrf_blanks`, Zn K) | 0.191 | 0.187 | the same |
| Reflectivity, cold, local disk | beamtime `xrr_water`, 42 frames | 0.167 | 0.169 | the same |
| the same, 20 ms per file | beamtime `xrr_water` | 1.061 | 0.403 | 2.6 × |
| GID patch, cold | beamtime `gid`: 3 Qz levels × 2 scans, 102 frames | 6.451 | 2.735 | 2.4 × |
| GID patch, warm | beamtime `gid` | 6.121 | 2.285 | 2.7 × |
| GID burn | beamtime `burn_gid`, 50 frames | 1.136 | 0.816 | 1.4 × |
| Reflectivity burn | beamtime `burn_xrr`, 50 frames | 0.287 | 0.266 | 1.1 × |
| Interleaved run (`dynamics.run`) | beamtime `dynamics`, 90 frames, 25 spectra | 0.701 | 0.670 | 1.05 × |
| Pilatus 1M reflectivity, cold, local disk | beamtime `p1m`, 27 frames of 1M | 0.738 | 0.750 | the same (medians of 10; single runs 0.55–0.96 s either way) |
| the same, 20 ms per file | beamtime `p1m` | 1.510 | 0.997 | 1.5 × |
| MCA series read and Fit lines (escapes stripped, the default) | beamtime `mca`, 60 spectra | 0.374 | 0.275 | 1.4 × |
| Energy scan (`exafs.exafs`) | beamtime `escan`, 120 spectra | 0.116 | 0.117 | the same |
| Sample height (`beam_height`) | beamtime `sh`, 4 scans | 0.028 | 0.027 | the same |

The first full run found the local reflectivity 13 % slower (0.150 → 0.172 s): one slow first read (the
process's first, 3.3–3.9 ms with PIL's one-time costs, against 0.5–1 ms after) had sent a local disk to the
threads. A slow first read is now checked against a second (`images._prefetch_uncached`; test
`test_prefetch.py::test_a_slow_first_read_alone_does_not_send_a_local_disk_to_the_threads`); the reading rows
above, the cold GID and the interleaved run were measured again after that change, the rest are the first run.
The line fits gain only where escapes are stripped (their fractions are now worked out once per energy axis).

A simple model accounts for the reading rows with a wait. n files, a wait L per file and w threads cost about
n·L/w plus the local time, against n·L plus the local time read one by one. Checked against the table (w = 4):

| Data | Model after (s) | Measured after (s) | Model before (s) | Measured before (s) |
|---|---|---|---|---|
| NX | 96 × 0.02 / 4 + 0.26 = 0.74 | 0.72 | 2.19 | 2.25 |
| `xrr_water` | 0.38 | 0.40 | 1.01 | 1.06 |
| `p1m` | 0.89 | 1.00 | 1.28 | 1.51 |

The Pilatus 1M frames sit furthest from the model, because decoding each one is CPU work that the threads
share.

How to run it again: `git worktree add ../before adba1b0`, then
`python tests/tools/bench_compare.py --before ../before --repeats 5` (every case above; name some to run only
those, `--list` lists them; it builds the medium beamtime once and caches it). `pytest -m bench -s
tests/test_prefetch_bench.py` and `LSS_BENCH_SIZE=medium pytest -m bench -s -n0 tests/test_bench_beamtime.py`
time the current code alone.

## What each part does (the commits of #398)

- `lss_core.progress`: `Progress` (fraction, stages, cancel from any thread), `parallel_map` (results in item
  order), `BackgroundTask`; `statusprogress.py` shows the oldest running task in the status bar, with Cancel.
- Frames: `images.prefetch` (a cache that two threads asking for one file read once), the window's
  `prefetchFrames`, `workers=` on `Experiment.reflectivity`, `cut`, `gid_frames`, `mean_frame`.
- GID: `pinhole.area_fractions`, the bins found once per level, one triangulation for the map in Q, its
  errors and their parts, the Qz levels on threads (`pinhole_patch(workers=)`).
- Fits: the double exponential's grid screened in one batched SVD and fitted again one at a time near its
  least χ² (`trends.GRID_TIE`, with the measured margin), the model without per-call checks inside
  `curve_fit`, the Si escape fractions once per energy axis; progress and Cancel in `fit_line_series`,
  `fit_series`, `line_limits` and `Experiment.fit_lines`.
- Left as they are, measured: the per-frame `curve_fit` of a GID burn (`burn._stretch_fit`, ~9 ms each) and
  XeRay's `least_squares` per spectrum, which cannot be made faster without changing their floats; an analytic
  Jacobian for the exponentials was tried and dropped (no faster, and values moved by up to 0.97 relative on
  poorly determined fits).

## References

- **Why threads don't speed up many small fits.** CPython's global interpreter lock lets one thread run Python
  code at a time. numpy's large array operations and file reads release it while they work. See the Python
  glossary, ["global interpreter lock"](https://docs.python.org/3/glossary.html#term-global-interpreter-lock).
- **The double exponential is a separable least-squares problem.** For fixed rates, the amplitudes enter
  linearly and are the linear least-squares solution, so the fit reduces to a search over the rates alone
  (variable projection). The grid of rate pairs is that search by brute force, with all 820 pairs' linear
  problems now solved in one stacked SVD ([`numpy.linalg.svd`](https://numpy.org/doc/stable/reference/generated/numpy.linalg.svd.html)
  takes a stack of matrices).
  - G. H. Golub and V. Pereyra, "The differentiation of pseudo-inverses and nonlinear least squares problems
    whose variables separate", *SIAM J. Numer. Anal.* **10**, 413–432 (1973),
    [doi:10.1137/0710036](https://doi.org/10.1137/0710036).
  - Their review, "Separable nonlinear least squares: the variable projection method and its applications",
    *Inverse Problems* **19**, R1–R26 (2003),
    [doi:10.1088/0266-5611/19/2/201](https://doi.org/10.1088/0266-5611/19/2/201).
- **Why the batched χ² can differ from the loop's at all, and why near-twin rates are the test.** Rounding
  in a least-squares solution and in its residual grows with the condition number of the design matrix
  (G. H. Golub and C. F. Van Loan, *Matrix Computations*, 4th ed., Johns Hopkins, 2013, §5.3). Measured here:
  4.6e-11 of χ² at condition numbers up to 1e10. `GRID_TIE` (1e-6) refits every pair within that margin one
  at a time, so the choice is the loop's.
- **One triangulation for the map in Q, its errors and their parts.** `griddata(method='linear')` makes a
  Delaunay triangulation of the points (Qhull), then interpolates linearly within each triangle. The
  triangulation depends only on the points, so arrays with the same points can share it
  ([`LinearNDInterpolator`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.interpolate.LinearNDInterpolator.html)
  takes a `Delaunay` object).
  - C. B. Barber, D. P. Dobkin and H. Huhdanpaa, "The Quickhull algorithm for convex hulls", *ACM Trans.
    Math. Softw.* **22**, 469–483 (1996), [doi:10.1145/235815.235821](https://doi.org/10.1145/235815.235821).

## Found by CI: events handled inside the window's own loops

The first version of the status bar redrew it with `QApplication.processEvents()` every 100 ms inside the
window's loops (reading frames, spectra, the SPEC file, Analyze All). That let every timer run in the middle of
a loop: a live tick inside the frame read of a live tick, and the remake collection at a moment when the burn
tab was hidden, so a remade burn went unshown. `test_gui_live.py` failed on GitHub's runner and, here, in 3 of
6 runs with every CPU busy. On `main`, the same loop handles no events, so the remake is collected after the
live update ends (traced, 4 of 4 runs under load passed).

The window now redraws the status bar in those loops without handling events (`repaintProgress`, as `main`
behaved). Only a wait for a worker thread handles events (`waitForTask`: Fit lines, frames read ahead), and a
live tick or a remake collection waits for its next tick meanwhile. After the change: 8 of 8 runs under load
passed. Test: `test_gui_status_progress.py::test_no_live_update_or_remake_runs_in_the_middle_of_a_frame_read`
(it failed before the change: live and remake ran inside the read).

Two more findings from the same CI runs:

- **The window's minimum height.** Showing or hiding a widget in the status bar makes the whole window lay itself
  out again, and that applies its minimum height: 930 px here with the timeline tab shown. On `main` nothing does
  this after a file is opened, so the window can still be made 700 px high, and `test_gui_timeline.py`'s shrink
  relies on that. The progress widget now keeps a fixed size in the status bar and shows or hides only its
  parts, so it never lays the window out again. Test: `test_showing_the_progress_never_lays_the_window_out_again`
  (the old show and hide sent layout requests to the status bar and the window).
- **An older defect the crash sweep reached anew.** With a monitor that the MCA data lacks, a new selection of
  spectra is refused but kept, and Export Spectrum then looked for spectra never read (`KeyError` in
  `saveMcaData`). The new Cancel button changed the random walk's sequence, which found it. Export now writes
  nothing and says why. Test: `test_xfntr.py::test_export_after_a_refused_selection_writes_nothing_and_says_why`.
- **A caveat of threads: warnings.** `warnings.catch_warnings()` changes the process's filters, so it is not
  thread-safe ([Python docs](https://docs.python.org/3/library/warnings.html#warnings.catch_warnings)). With the
  Qz levels on threads, a RuntimeWarning that one level's code suppresses can still be printed while another
  level runs: once in the second crash sweep's log ("Mean of empty slice", `pinhole.py`, code of 2026-11-21).
  This is cosmetic. No code in `lss_core` or the window decides anything from warnings (read: no `record=True`
  or `'error'` filters), and `np.errstate` is per thread, so the numbers do not depend on it (I47's tests).
