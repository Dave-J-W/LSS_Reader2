# The first run of the tests on private data: two hash tests broken unnoticed, and one window crash

- **Date, who:** 2026-12-08, perf session (#541, under the owner's rule 16)
- **What ran:** `pytest -m private` in a cloud container that holds the private `bu` set: eight SPEC files, 63
  tests. The seven-element energy scans are not in it; they are on the owner's PC only. 3 tests failed. Nobody had
  run these tests, since they skip on GitHub.
- **The two `_flu.txt` hash tests** (`test_api.py`, `test_xfntr.py`):
  - **The stored hash was of the file written on Windows,** with CRLF newlines. The file written here has LF
    newlines and is otherwise the same: its CRLF form hashes to the stored value. Both tests now hash with LF
    newlines, so one hash holds on every platform. The stored value went from f8cff326… to 17c9cd2f…; no output
    changed.
  - **`test_xfntr.py` looked up a key that no longer existed.** The privacy audit of 2026-12-05 (86fb83d) renamed
    the hash's key to an anonymous label in the JSON file and in `test_api.py`, but not here. So this test has
    failed on every platform since then, unnoticed. It now reads the anonymous label.
- **The window:** on one private SPEC file, scans without the chosen X or Y column raise in
  `updateSpecPlotData` (#543, lane:gui).
- **After the fixes:** 62 passed, 1 failed (#543).
- **How it is known:** a run, in this container, at the commit that holds this note.
- **Numbers that changed:** none; only a test's stored hash, for the same file.
