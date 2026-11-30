# Sherpa runs in its own environment, built from source on Windows

- **Date, who:** 2026-11-30, fitbench phase 4 task 2 (`docs/superpowers/plans/2026-11-30-fitbench-phase4-contenders.md`)
- **Answer:** Sherpa 4.19.0 runs beside the fitting environment in a conda environment of its own, `xrf-sherpa`,
  with the fitting environment's numpy 2.5.5 and scipy 1.18.1 (the same conda-forge builds, and the same
  OpenBLAS). No pin had to move. Nothing was installed into the fitting environment or the reader's.
  `tests/tools/xrf_sherpa.py` (`sherpa_t`) runs there, and `tests/test_xrf_sherpa.py` skips where Sherpa does
  not import.
- **Why it is built:** Sherpa has no Windows package. PyPI has only its source (no wheel for any platform), its
  conda channel is for Linux and macOS, and conda-forge's `sherpa` is another program (a particle-physics event
  generator). Its install guide says "Linux or OS-X (patches to add Windows support are welcome)". It does build
  with conda-forge's MinGW-w64 compilers, once three optional parts are left out and one C macro is set.
- **What is left out, and what that costs:** the region library (it needs `bison` or `byacc`; it filters images
  by region), the WCS library and the stack module (`glob.h` and `pipe` are POSIX-only). The bench uses none of
  them. Python's multiprocessing has no `fork` on Windows, so Sherpa runs on one core: `conf` is serial, and
  the multi-core optimisers do not work. `sherpa_t` uses neither.
- **The environment** (the fitting environment is a conda environment, made with the same conda, so this one
  is too; `<conda>` is that conda, `<envs>` the folder beside the fitting environment):

      <conda> create -y -p <envs>\xrf-sherpa -c conda-forge --override-channels ^
          python=3.12.16 numpy=2.5.5 scipy=1.18.1 "libblas=*=*openblas" pillow pytest pytest-xdist ^
          meson-python meson ninja pkg-config fftw gcc_win-64 gxx_win-64

  numpy and pillow are what `xrf_shootout`, `xrf_tune` and `xrf_blanks` import when loaded (`lss_core`, and
  `tests/synthetic` through `tests/synth.py`); scipy is what the reader's fits import. The last row is for
  building Sherpa: its build (meson) needs a C11 and C++20 compiler and FFTW 3. Then, in a prompt where
  `xrf-sherpa` is active (`<conda> activate <envs>\xrf-sherpa`: that sets the MinGW compilers as `CC` and
  `CXX`):

      set "CFLAGS=%CFLAGS% -D_USE_MATH_DEFINES"
      set "CXXFLAGS=%CXXFLAGS% -D_USE_MATH_DEFINES"
      python -m pip install --no-build-isolation --no-deps --no-binary sherpa ^
          -Csetup-args=-Dbuild-region=false -Csetup-args=-Dbuild-wcssubs=false -Csetup-args=-Dbuild-stk=false ^
          sherpa==4.19.0

  `_USE_MATH_DEFINES` makes the MinGW headers define `M_PI`, which one of Sherpa's C++ test modules uses.
- **Versions:** Python 3.12.16, numpy 2.5.5, scipy 1.18.1, OpenBLAS 3.11.0 (all the fitting environment's
  builds), pillow 13.0.0, pytest 9.2.0, pytest-xdist 3.8.0; Sherpa 4.19.0 built with gcc 16.2.0, FFTW 3.3.11,
  meson 1.12.1, meson-python 0.22.1.
- **Run the tests there:** `<envs>\xrf-sherpa\python.exe -m pytest tests/test_xrf_sherpa.py -q -n0 -p no:cacheprovider`
  from the repository root: 7 passed. In the reader's environment the same command gives 1 passed (the id
  check, which needs no Sherpa) and 6 skipped.
- **How it is known:** run, 2026-11-30. Sherpa's own tests of its statistics, error estimates, optimisers, models
  and utilities, run in this build: 2154 passed, 28 failed. 24 of the 28 are the multi-core optimisers and the
  parallel map (no `fork`), 3 are tests of POSIX paths and the pager, and 1 is the `minim` optimiser on one test
  function. None is used here. Its Cash and W tests (`-k "wstat or cash"`): 41 passed.
