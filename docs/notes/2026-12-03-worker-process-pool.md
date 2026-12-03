# The burn test's frame fits on worker processes started with the program (#424)

- **Date, who:** 2026-12-03, perf session. Asked by the owner: "prioritize reader's pool improvement? I'd like to
  test that out with a build soon". It was offered in `2026-12-03-compiled-code-and-processes.md`.
- **What was done:**
  - `lss_core/procpool.py` starts a pool of worker processes in the background when the program opens
    (`LSS_Reader.main`, `start_workers`) and stops it at exit.
  - Each worker imports numpy, scipy and the fit modules once.
  - `burn.measure_gid` sends the frames to the pool in chunks of up to 8 and takes the results back in frame
    order. The live drawing (#302) therefore still gets every frame in turn, and a Cancel still stops the
    run, dropping the frames not yet started.
  - Each frame is fitted by one module-level function, `burn._measure_frame`. The loop and the pool both run it.
  - Where the pool is off, still starting, or broken (a worker killed), the frames are fitted one by one as
    before.
- **Settings:**
  - Preferences, Reduction options, "Burn fits: on worker processes", on by default. Off stops the pool.
  - `$LSS_READER_PROCESSES` sets the number of processes (0: none). The default is the CPUs less one, at most 4,
    because each worker holds its own numpy and scipy, about 60–100 MB.
  - The test suite runs with 0 (`tests/conftest.py`). Only `tests/test_procpool.py` starts a pool, of 2.
- **Numbers that changed:** none.
  - The loop and the pool were checked against `main` (`ebdc54d`), bit for bit, on 24 cases: four synthetic
    burns (fade, shoulder, broaden, shift) with each of the five estimators, and NX scans 14 and 15 with their
    companion readings. The order of the progress calls matched too.
  - Invariant I48; `tests/test_procpool.py`.
- **Measured** (this 4-CPU cloud container, Linux, 3 workers, medians of 3, warm):

  | Case | Off | On | Ratio |
  |---|---|---|---|
  | NX S# 14 burn (`Experiment.burn`, both readings) | 0.65 s | 0.55 s | 1.18× |
  | NX S# 15 burn | 1.27 s | 0.99 s | 1.28× |
  | Synthetic burn of 300 frames, `stretched` | 1.50 s | 0.50 s | 3.0× |
  | Synthetic burn of 300 frames, `separated` | 0.48 s | 0.18 s | 2.7× |

  - NX's burns are short, and most of their time is the cuts and the trends, not the frame fits.
  - A long burn gains about 3× on 3 workers. The more CPUs, the more it gains, up to the 4 workers of the default.
  - The pool was ready 0.7 s after it was started. On Windows each process starts more slowly (1–2 s), but in
    the background.
- **The packaged program:**
  - `multiprocessing.freeze_support()` now runs before Qt is imported, so a worker never loads Qt.
  - `--self-test` starts 2 workers and fits NX scan 14's burn on them and in the loop. It reports "Worker
    processes: … identical to the loop", or FAILED.
  - The build workflow's self-test (Windows, macOS) therefore proves that the frozen program's workers start.
- **How it is known:** measured (the table, a timing script run on this container); the identity checks are
  tests (`tests/test_procpool.py`), and the old-versus-new comparison was a run against a worktree of `main`.
