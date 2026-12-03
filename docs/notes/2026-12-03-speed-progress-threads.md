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
