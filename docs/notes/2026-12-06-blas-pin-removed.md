# CI no longer pins OpenBLAS's kernels

- **Date, who:** 2026-12-06, main man (#482)
- **Answer:** CI's workflows run OpenBLAS unpinned, as users do. #407's pin (`OPENBLAS_CORETYPE=Haswell`) is
  gone from `tests.yml`, `nightly.yml` and `figures-on-runner.yml`; `build.yml` never had it. The pin was added
  when AVX-512 runners took other fit minima. Since #441 (a grid of starts, and a line test), the fits no longer
  depend on the kernel. Under the pin, AMD Zen 4/5 runners segfaulted in matrix products (`mca_checks`, then
  `gioxs`). A dispatch with `blas_pin=Haswell` still runs the old pin, to compare.
- **How it is known:** runs on main, unpinned:
  - the quick suite, 8 of 8 green (47746289215 … 47746353338; 2647 passed each). Four of them ran on AVX-512
    runners: EPYC 9V74, EPYC 9V45, Xeon 8573C and Xeon 6975P-C;
  - nightly's slow, sweep and fitbench suites, 12 of 12 jobs green (47749843294 … 47749870900). Each suite had at
    least two AVX-512 runners among them;
  - no segfault and no "Fatal Python error" in any of them.
- **Numbers that changed:** none. CI only; users were never pinned.
