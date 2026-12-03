# Did #398 consider C, C++ or something between C and Python? No. What it measured instead, and the options

- **Date, who:** 2026-12-03, perf session. Asked by the owner after #398 merged: "Now tell me to what lengths you
  went to for increased performance. I imagine the highest performance is C or c++ code. So did you consider
  using that or something in between C and python?"
- **How it is known:** measured (the profiles below; `tests/tools/bench_pool_vs_threads.py`; the before/after table
  in `2026-12-03-speed-progress-threads.md`). The estimates are marked as such.
- **Numbers that changed:** none.

## Answer

**No compiled code was tried.** The work stayed in Python, numpy and scipy, which are C and Fortran inside. There
were three reasons:

1. **#398 aimed to change no number** (I47; rules 1 and 3, the legacy export fixtures byte for byte). A rewrite in
   C, C++, Cython or Numba usually changes the order of floating-point operations, or the `exp` and `log` used, and
   so the last bits. Every changed number would need its `OUTPUT_DECISIONS` row, and a changed fit a study.
2. **The program is built for Windows with PyInstaller** (`docs/PACKAGING.md`). Compiled extensions need a compiler
   on each platform's build runner, or Numba's LLVM (llvmlite) in the bundle and a compile at first use.
3. **The largest gains were waits and repeated work**, which compiled code does not remove:
   - frames on a network drive overlapped on threads (2.6–3.1 ×);
   - the GID patch's geometry and triangulation done once (1.6–2.7 ×);
   - the escape fractions worked out once per energy axis.

**Where the time is now: the many small fits.** Measured with cProfile on this container, 2026-12-03:

| Share of the profiled time | GID burn, NX scan 14 | Fit lines, 60 spectra (synthetic beamtime) |
|---|---|---|
| our Python (model functions, change times) | 39 % | 13 % |
| scipy's Python layer | 30 % | 35 % |
| numpy's Python layer | 16 % | 33 % |
| compiled kernels (numpy ufuncs, LAPACK, MINPACK) | 15 % | 19 % |

scipy's `least_squares` runs its trust-region method (TRF) in Python and calls numpy and LAPACK once per
iteration. cProfile counts numpy arithmetic written inside a Python function as that function's time, so the
compiled share is larger than the table shows. Even so, these fits spend most of their time in Python, and that
is where compiled code would pay.

**The options, from least to most risky:**

| Option | Gain | Numbers | Cost |
|---|---|---|---|
| A pool of processes started once, when the program opens | **Measured:** 1000 small `least_squares` fits, 2.19 s one by one → 0.58 s on 4 warm processes (3.8 ×); 400 fits, 2.8 ×. Threads made the same fits slower (5.36 s, the GIL) | Identical, bit for bit (measured) | Memory for each process. On Windows each process imports numpy and scipy itself, so the pool must start in the background at launch. PyInstaller needs `multiprocessing.freeze_support()`. `progress.parallel_map(kind='process')` exists already |
| CPython's free-threaded build ([PEP 703](https://peps.python.org/pep-0703/); supported from Python 3.14, [PEP 779](https://peps.python.org/pep-0779/)) | The same gain on threads, without processes | Identical (the same code) | Needs numpy and scipy built for it; not tried with this program |
| Numba or Cython for exact kernels (comparisons, indexing, sums in a fixed order) | **Estimate, not measured:** 1.2–2 × on the fits overall, since their own Python is 13–39 % of the time | Can stay identical where no `exp`, `log` or power is involved; tests must show it | A compiler or llvmlite in the build. Numba compiles at first use (it can cache) |
| A compiled least-squares for the per-frame burn fits and the per-spectrum fits (C++ with Eigen or Ceres, or a Levenberg–Marquardt in Numba) | **Estimate, not measured:** 5–20 × per fit, since the Python layers are most of the time | Change: another algorithm and another order of operations. Needs a known-truth study and `OUTPUT_DECISIONS` rows | The largest build and upkeep cost |

**Recommendation:**
1. Take the pool of processes first: it changes no number and is measured at 3.8 ×. It pays once fit series run
   to hundreds of spectra or frames.
2. Then compile kernels only where tests show identical results.
3. Take a compiled solver only if the owner accepts changed fit numbers after a study.

## References

- Numba: S. K. Lam, A. Pitrou, S. Seibert, "Numba: a LLVM-based Python JIT compiler", *LLVM-HPC 2015*,
  [doi:10.1145/2833157.2833162](https://doi.org/10.1145/2833157.2833162).
- Cython: S. Behnel et al., "Cython: the best of both worlds", *Comput. Sci. Eng.* **13**(2), 31–39 (2011),
  [doi:10.1109/MCSE.2010.118](https://doi.org/10.1109/MCSE.2010.118).
- scipy's [`least_squares`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html)
  and its TRF method: M. A. Branch, T. F. Coleman, Y. Li, *SIAM J. Sci. Comput.* **21**(1), 1–23 (1999),
  [doi:10.1137/S1064827595289108](https://doi.org/10.1137/S1064827595289108).
- The GIL, and why threads did not help these fits: the Python glossary,
  ["global interpreter lock"](https://docs.python.org/3/glossary.html#term-global-interpreter-lock).
