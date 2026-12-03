# Where LSS_Reader2 and xrf-fitbench still spend their time, after #398 (the speed survey, #406)

- **Date, who:** 2026-12-03, perf session. Asked by the owner after #398: "Next up is a wider survey of code that
  could be sped up in lss reader2 and in the sister repo fitbench, where the cutting edge fit tech is tested before
  implementation."
- **Where it ran:** a cloud container, 4 CPUs (Xeon 2.1 GHz), 15 GB.
  - The reader: Python 3.13, offscreen Qt, the public NX school file, the synthetic beamtime
    (`synthetic.beamtime.cached('medium')`), and SPEC files of 500–5,000 scans built from NX's scans.
  - fitbench: `Dave-J-W/xrf-fitbench` at `main` (`ede0b76`) and its open branches `series-priors` and
    `reader-ladder`. Python 3.12 in an environment made for this: PyMca5 5.9.7, scikit-beam 0.0.27, xraylarch
    2026.3.1, lmfit 1.3.4.
  - No private data.
- **Answer:**
  - **The reader:** the waits a user feels come from a few repeated or futile computations, and from matplotlib
    drawing; most fixes change no number.
    - A shape fit on every scan plot costs 3 s on a reflectivity scan.
    - A σ_Q bootstrap of 0.9 s is made again by each caller.
    - sympy and lmfit at start cost 0.67 s.
    - git runs once per saved result.
    - The SPEC file is parsed again by several parts of the window.
    - The Tools package's import tracer parses the same files thousands of times.
    - Matplotlib is 63–82 % of every window step.
  - **The test suite:** it needs 2,539 CPU-seconds, so it lasts that divided by 4 workers. 66 % is window tests,
    and 10 % is the frozen copy of fitbench's tests.
  - **fitbench:** most of its time is the third-party engines (PyXRF, Larch) and one synthetic generator.
    - The EXAFS series takes 45–50 s per process, and every worker builds it again.
    - PyXRF makes the same fit of the series' sum for three variants; a memo measured 2.3×, with identical
      estimates.
  - **The new engines are cheap:** `seriesprior` takes 2.4–5 ms a spectrum and `reader_ladder` 6.6–9.5 ms, about
    the reader's own series fit. Their speed does not stand in the way of a port.
- **How it is known:**
  - measured: every number below, unless marked "read";
  - the commands: `tests/tools/speed_survey.py` for the reader; fitbench's profiler is in
    [xrf-fitbench#8](https://github.com/Dave-J-W/xrf-fitbench/issues/8).
- **Numbers that changed:** none (a survey; nothing changed in the code).

## The reader: ranked by what a user waits for

Times are wall seconds here, one run unless a median is given. A Windows PC with a network drive will differ;
the shares hold better than the seconds.

| # | What | Measured | Fix (numbers changed?) | Issue |
|---|---|---|---|---|
| R1 | The scan-shape fit (`peaks.fit_scan`) on every scan plot, on the window's thread, uncached | Selecting NX scan 7 (reflectivity, Pilatus vs L): 3.6–4.1 s, of which the fit is 3.0 s; scan 8: 0.6 s. The box cannot fit a reflectivity curve. Its weighted pre-fit runs to `max_nfev=5000` (2.6 s, 39,930 model calls), the final fit to 2,000 (1.1 s), and the edge wins. | A memo per curve, or the fit on a worker after the plot is drawn (identical numbers). Capping the pre-fit at 2,000 gives 4.95 → 2.53 s with the same result on scan 7; check every public scan first. Whether reflectivity scans get a shape fit at all is the owner's call. | [#410](https://github.com/Dave-J-W/LSS_Reader2/issues/410) |
| R2 | `fresnel.fit_edge_resolution`: 1 fit + 100 bootstrap fits (~0.9 s), made again by every caller | `r.covariance()` 0.94 s; `r.save(covariance='contract')` 2.5 s (it calls `covariance()` twice); `error_budget.reflectivity` 0.94 s (97 % of it is this); once per patch in the window | A memo keyed by the inputs: the bootstrap is seeded, so the result is identical | [#411](https://github.com/Dave-J-W/LSS_Reader2/issues/411) |
| R3 | Program start | `import mainwindow` 1.58 s → 0.91 s with only the `sympy` and `lmfit` imports removed (medians of 5); `MainWindow()` 0.34 s | Import them where they are used (one cubic solve; the peak-fit dialog): identical | [#412](https://github.com/Dave-J-W/LSS_Reader2/issues/412) |
| R4 | The workbook | `program_version()` runs `git` per `add_result`: 28 ms each, 0.55 of 0.76 s for 20 results. Every auto-save rewrites the whole `.xlsx`: 5.5 ms per saved reflectivity to save, ~10 ms to open (200: 1.1 s and 2.0 s); GID maps far more | Version once per process (identical). Save on a worker from a snapshot (identical files); a new layout would be the owner's call | [#413](https://github.com/Dave-J-W/LSS_Reader2/issues/413) |
| R5 | Parsing the SPEC file, and parsing it again | 0.5 ms a scan: 500 scans 0.24 s, 2,000 1.2 s, 5,000 2.7 s. The timeline, the burn path (keyed by mtime) and each live remake build their own `Experiment`, so they parse the file again; in live mode, after every tick. A live tick's own read is 0.09 s at 5,000 scans | A prototype measured 1.3–1.7× faster, with `Data` and `Par` identical on NX, the 12 synthetic-beamtime files and the 2,000- and 5,000-scan files: one array per scan instead of one per column, and one regular expression per data row. An `Experiment` made from the window's parse would remove the repeats (identical) | [#414](https://github.com/Dave-J-W/LSS_Reader2/issues/414) |
| R6 | Drawing | matplotlib is 63–82 % of the window's own time in every step. The Pilatus canvas costs 0.25–0.8 s a draw (tick-label layout, image resampling); a GID map draws it 4 times (1.75 s) | Update artists instead of rebuilding axes; one draw per action; fewer tick labels; 'nearest' maps; blitting. Some of these change how plots look (the GUI manager and the owner) | [#415](https://github.com/Dave-J-W/LSS_Reader2/issues/415) |
| R7 | The Tools package's import tracer | 4,051 calls of `introspect._imports_of` for one `bundle.source_files()`: 27.3 s; `modules()` 27.5 s. The Tools window's freshness work: 3,352 parses, 536 `git` subprocesses | A memo: 1.9 s and 2.0 s (measured); one `git log` for all items (read) | [#416](https://github.com/Dave-J-W/LSS_Reader2/issues/416) |

Fast already, no action: a warm reflectivity with the error budget (0.08 s), the joint patch (0.01 s), join checks
(0.09 s), dose (0.01 s), the timeline's build (0.02 s), a live tick's read (0.09 s at 5,000 scans). Window steps on
NX: open 0.21 s, select a scan of 27 frames 1.2–1.4 s, a frame 0.35 s, 96 frames 1.4 s, the patch 2.2–3.2 s, the GID
map 3.3–4.8 s, a burn test 1.4–1.9 s.

## The test suite and CI

| What | Measured | Issue |
|---|---|---|
| The quick suite | 2,688 tests and 2,539 CPU-seconds: 648 s on 4 workers here, 98 % busy. CI over the last two days: 497–994 s for the suite, plus 67–97 s to install. AGENTS.md still says "~5 min" | [#417](https://github.com/Dave-J-W/LSS_Reader2/issues/417) |
| Where the CPU goes | Window tests 66 %, tests of study tools 18 %, core 16 %. A window fixture costs 0.49 s to set up and 0.11 s to free per GUI test, about 12 %. The frozen copy of fitbench's tests: 656 tests, 249 s (10 %); `xrf-fitbench` is fitbench's master since 2026-12-01 | #417 |
| The longest tests | `test_toolbox_package` (67 s, one test) and `test_toolbox_gui` (96 s): the import tracer of R7. The EXAFS fixture of the frozen `test_xrf_exafs`: 37 s (F1) | #416, xrf-fitbench#6 |
| Nightly | sweep 12–22 min, slow 5–10 min, in parallel jobs: fine | — |

## xrf-fitbench

| # | What | Measured | Fix (numbers changed?) | Issue |
|---|---|---|---|---|
| F1 | The synthetic EXAFS series | The first build in a process takes 43–50 s (80 spectra; then 0.03 s, held in memory). The Compton profile's ~1,250 sub-energies meet all 2,048 channels in `mca._response` (`erf`, `erfc`, `erfcx` over 2.5-million-element arrays). Every worker of every pool builds it again: the series-priors study has two pools a run and three runs. In fitbench's quick tests the fixtures took 179, 162, 41 and 39 s | A disk cache keyed by the inputs and the generator's source, and one pool per run (identical). Then the peak and escape Gaussians only within ±9 σ: exact, since `erf` = 1.0 in double precision from x = 5.92, so a bin is exactly 0 beyond 8.37 σ. Keep the order of the sum | [xrf-fitbench#6](https://github.com/Dave-J-W/xrf-fitbench/issues/6) |
| F2 | PyXRF | ~99 % of `pyxrf_t` is the lmfit fit of the series' sum (~5,900 evaluations; lmfit 36 % and asteval 33 % of the own time, scikit-beam's model 9 %). `wt=data`, `wt=model` and `esc=1` make that same fit on the same draws; in `grid_blanks` they are 54 % of the method time | A memo per worker: 47.3 → 20.7 s for the three on one series (2.3×), every estimate identical | [xrf-fitbench#7](https://github.com/Dave-J-W/xrf-fitbench/issues/7) |
| F3 | The rest | Larch `each=1` rebuilds the same model for every spectrum (~18 % of its 0.7 s a spectrum). The calibration is made again by each run (~80 s). The slow family goes last, so the run ends in a long tail. The 64 committed run logs total 24.8 h of wall time. PyXRF here took ~1.6 s a spectrum, against 0.05–0.2 s in the committed logs, and three "estimates of before" tests fail: the fitting environment's versions are not pinned | Build once per condition; cache the calibration; submit the slow family first; a lock file of the fitting environment | [xrf-fitbench#8](https://github.com/Dave-J-W/xrf-fitbench/issues/8) |

The cost of each method, ms a spectrum on one series here:

| Kind | Methods |
|---|---|
| The reader's series fits | `p1p3` 2.8–3.2 |
| The new engines | `seriesprior` 2.4–5.1, `reader_ladder` 6.6–9.5 |
| The reader's fit one spectrum at a time | `readereach` 24–48 |
| The other libraries | XeRay 8–21, PyMca 9–40, Larch 20–110 (one fit per series) and 210–720 (`each=1`) |

## In what order

1. **Changes no number, small:** R3, the version in R4, R2, R7, the memo or worker in R1, R5, the install cache
   (#417), F1's cache and single pool, F2.
2. **The owner's or the GUI manager's call:** R1's cap or no fit on reflectivity scans; R6; R4's layout; the
   frozen fitbench tests nightly.
3. **Changes numbers, so a study first:** analytic Jacobians, compiled solvers (`2026-12-03-compiled-code-and-processes.md`),
   a linearised bootstrap, a coarser Compton grid.
   - Since the same day, rule 3 checks the legacy exports to 0.18 ppm, with a warning above 1 ppb
     (`2026-12-03-legacy-export-1ppm.md`). So a change that only reorders floating-point arithmetic, such as a
     compiled kernel or a batched sum, no longer fails those fixtures.
   - It still needs an `OUTPUT_DECISIONS` row for every number that moves (rule 1).
   - Invariant I47's tests stay bit for bit.

**The pool of worker processes** offered after #398 would also pay in the reader for R2's 100 bootstrap fits
(identical numbers). fitbench already runs its replicates on processes, so there the gain is less repeated work
per process (F1, F2), not more processes.

**Each fix that keeps the numbers** should come with a test that compares the new path with the old one bit for bit,
as invariant I47's tests do. When it lands, it gets a row in the invariants table.

## How to run it again

    python tests/tools/speed_survey.py core [CASE ...] [--profile]   # --list names the cases
    python tests/tools/speed_survey.py window [--profile]
    pytest --durations=60 --junitxml=quick.xml                         # the suite's own times

fitbench: the profiler in xrf-fitbench#8, run in the fitting environment with `--root` at a checkout.

## References

- **Profiling.** Python's deterministic profiler,
  [`cProfile`](https://docs.python.org/3/library/profile.html), counts time in C code called from Python as the
  caller's own time, so the "own time by place" shares are approximate. Import times:
  [`python -X importtime`](https://docs.python.org/3/using/cmdline.html#cmdoption-X).
- **Finite-difference Jacobians cost one model evaluation per parameter per iteration.** That is why a 7-parameter
  box fit capped at 5,000 iterations makes ~40,000 calls. J. Nocedal and S. J. Wright, *Numerical Optimization*,
  2nd ed., Springer (2006), §8.1, [doi:10.1007/978-0-387-40065-5](https://doi.org/10.1007/978-0-387-40065-5);
  scipy's [`least_squares`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html)
  (`max_nfev`, `jac='2-point'`).
- **The bootstrap of R2.** B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*, Chapman & Hall
  (1993), [doi:10.1201/9780429246593](https://doi.org/10.1201/9780429246593). A seeded resampling is a pure function
  of its inputs, which is what makes a memo exact.
- **erf in double precision** (F1's band). W. J. Cody, "Rational Chebyshev approximations for the error function",
  *Math. Comp.* **23**, 631–637 (1969), [doi:10.1090/S0025-5718-1969-0247736-4](https://doi.org/10.1090/S0025-5718-1969-0247736-4)
  (the method behind common `erf` implementations). The 5.92 threshold was measured here with `scipy.special.erf`.
- **The Compton profile behind F1's sub-energies.** F. Biggs, L. B. Mendelsohn and J. B. Mann, "Hartree-Fock
  Compton profiles for the elements", *At. Data Nucl. Data Tables* **16**, 201–309 (1975),
  [doi:10.1016/0092-640X(75)90030-3](https://doi.org/10.1016/0092-640X(75)90030-3).
- **Larch's line shapes** (F3's 80 %): the hypermet function, G. W. Phillips and K. W. Marlow, *Nucl. Instrum.
  Methods* **137**, 525–536 (1976), [doi:10.1016/0029-554X(76)90472-8](https://doi.org/10.1016/0029-554X(76)90472-8).
- **lmfit and asteval** (F2): M. Newville et al., LMFIT, [doi:10.5281/zenodo.11813](https://doi.org/10.5281/zenodo.11813).
  Its parameters with constraint expressions are evaluated by asteval at every function call.
- **Drawing** (R6): matplotlib's
  [blitting guide](https://matplotlib.org/stable/users/explain/animations/blitting.html).
- **openpyxl** (R4): its [optimised modes](https://openpyxl.readthedocs.io/en/stable/optimized.html) (read-only and
  write-only).
