# One reading of the SPEC file for the window's timeline, burn path and remakes (#414, part 2)

- **Date, who:** 2026-12-03 (Central), perf session. The owner scheduled #414 for 5:35 pm. Part 1 (a faster
  reader) is `2026-12-03-spec-parse-faster.md`.
- **Answer:**
  - **`Experiment.refreshed()`** gives the Experiment brought up to date with its SPEC file, as a new object.
    - When the file has only grown (a live run), it reads only the last scan it had read and what follows. That
      is how the window's live updates read the file.
    - When the lines above that scan changed, or the file shrank, it reads the file again in full.
    - The Experiment it was called on is left as it was. So a burn being measured, or a remake on a worker
      thread, is not disturbed.
  - **The window keeps one Experiment** (`specExperiment`) for the timeline, the burn path (`burnExperiment`)
    and live remakes. It is read in full once, then refreshed when the file's time or size changes.
    - Before, the timeline read the file in full at every refresh, which meant every live tick while it was
      shown. The burn path did so after every change to the file, and each remake once more on its worker.
    - A remake now brings the window's Experiment up to date in its worker, so it still reads the file as it is
      when the remake runs. When none is at hand, it reads the file itself, as before.
  - **Why the window's own parse is not used**, which is what the issue first proposed:
    - the window adds its own columns to it (`Time_s`, `Time_from_start_s`, for the plot's x axis);
    - each live update changes it in place.

    An Experiment on it would change under whoever holds it.
- **Measured** (this 4-CPU cloud container, best of 3; the last scan arrives in files made from NX's scans):

  | Scans | A new `Experiment` | `refreshed()` |
  |---|---|---|
  | 500 | 0.145 s | 0.017 s |
  | 2,000 | 0.605 s | 0.066 s |
  | 5,000 | 1.528 s | 0.177 s |

  - **Identical to a new reading:** a file was grown cut by cut, and at each cut the chained `refreshed()` was
    compared with a new `Experiment` of the same bytes. Compared: every scan (its columns, bit for bit and laid out
    the same, and its parameters), the scan list, and each scan's Data and Par. They matched at every cut. The cuts
    fell before each scan, after its `#S` line, after its lines, and in the middle of a line.
    - The files: NX; NX renumbered from 5 with a gap and a number twice; the 12 SPEC files of the synthetic
      beamtime; the 500-scan file; and synthetic files with MCA scans whose absorber and monitor gain come from
      the scans above them, a scan number twice, absorbers changing between scans, and a burn.
  - **One difference, which nothing reads:** in a file not numbered 1, 2, 3…, the reader's own "identical scans"
    flag (`Data['Error']`, `Data['Message']`) comes out otherwise when the file is read live than when it is read
    in full. Nothing in the window or in `lss_core` reads it.
    - This holds for the window's own live updates as well, since before this change.
  - The refresh's own time at 5,000 scans (17.7 million characters): rebuilding the scans 0.05 s, the two
    digests of the lines above the last scan 0.07 s, the reading 0.06 s.
- **How it is known:**
  - Run: the cut-by-cut comparison above, on all those files.
  - Tests: `tests/test_experiment_refresh.py` (NX, the renumbered NX, four synthetic files, only the new part
    read, a file changed above or shrunk), and `tests/test_gui_spec_experiment.py` (one Experiment for the
    timeline and the burn path, not read again in full; a remake brings it up to date in its worker).
  - Invariant I49 in `docs/physics_notes.md`.
- **Numbers that changed:** none.
