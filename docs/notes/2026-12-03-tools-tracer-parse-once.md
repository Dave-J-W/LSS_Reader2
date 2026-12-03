# The Tools' import tracer parses each file once (#416)

- **Date, who:** 2026-12-03, perf session. From the speed survey (#406).
- **Answer:** `lss_toolbox.introspect` keeps each file's syntax tree and import statements per version of the
  file (path, modification time, size).
  - Which module files exist is still looked up at every call, so a module made since is found.
  - A file that does not parse is kept as nothing, and is read again next time.
- **Measured** (this 4-CPU cloud container):
  - every catalogue script's imports (repository and direct), `bundle.source_files()`, `modules()`,
    `data_files()` and `pyinstaller_datas()`: 122.8 s on `main` (`cfcb62f`), 7.6 s now. The lists are identical
    (`pyinstaller_datas` once the checkout's root is stripped from its absolute paths);
  - `test_toolbox_package.py::test_the_build_carries_the_tools_the_sample_and_their_inputs`: 72.8 s → 10.4 s;
  - `test_toolbox_package.py` and `test_toolbox_gui.py` together: 75 s → 39 s of wall time on 4 workers.
- **Left for #436:** the git subprocesses of the staleness check. One pass over the 111 catalogue
  items now takes 13.2 s, of which 334 git calls take 5.3 s. Most of that is 69 `git log --name-only sha..HEAD`
  calls (3.3 s): one log for all items would need git's own path and merge semantics reproduced, so it is a
  change of its own.
- **How it is known:**
  - Measured: the timings, and a run against a `main` worktree comparing every list.
  - Tests: `tests/test_toolbox_parse_once.py` (the statements give what the walk of before gives on every file
    the catalogue reaches; parsed once per version; a module made since is found).
- **Numbers that changed:** none (file lists only).
