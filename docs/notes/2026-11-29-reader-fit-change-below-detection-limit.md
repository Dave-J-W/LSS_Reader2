# Why the older XRF runs' reader numbers no longer remake: the error-model default, below the detection limit

- **Date:** 2026-11-29
- **Topic:** fitbench phase 2b (#257): the reproduction check of the older XRF study runs.
- **How it is known:** measured by rerunning, at old commits in temporary worktrees, on public real blanks with
  synthetic lines and on synthetic spectra. A git bisect over every commit since 2026-11-25 that touched the
  reader's fit or the tools.

## Finding

1. **The old code remakes the committed numbers exactly.**
   - At 45d82d4 (2026-11-25), in the fitting environment, the shootout run's slice (clean, smooth, hard × window
     sum and Poisson fit) equals the committed rows in all 84 fields.
   - The blanks run's slice (blank E10-k × the same methods) equals them in all 608 fields, and in all 80 of its
     false-signal fields.
   - In the reader's environment (same numpy and scipy versions, a different build) a few fields differ, all of
     them in conditions below the detection limit; see point 3.
2. **One commit makes the reader's numbers move: 15dd29c** (2026-11-28, "Budget errors … are the reduction's
   default").
   - The F110 commits of 2026-11-26 change nothing on these conditions.
   - 15dd29c made the budget error model the default. The shootout tools call `normalise_spectrum` without an
     error model, so each channel's error moved from √(N + N²/M) to √(N + N²u²) (times the time over the
     monitor), with M = 10⁷ and u = 4·10⁻⁴: a change of a few parts in 10⁵.
   - The window sum moves in its sixth digit; stable line fits don't move at all.
3. **Large moves happen only below the detection limit, and they are not a fault of that commit.**
   - Where the line is about a tenth of the background in its box, 64–98 % of the reader's line fits fail.
   - A condition's mean and SD then rest on 3–10 surviving fits that are degenerate: an area pinned near 0 with
     a far-too-small error, or many times the truth.
   - Those few appear or vanish with any change in the inputs' last digits. Running the same old code in another
     build of the same libraries is enough.
   - The typical fit is the same in every version: median relative error about −0.69, median pull about −2.7.

   | condition (line photons; method) | before 15dd29c | after |
   |---|---|---|
   | 10 keV blank k, Zn K, line 0.1 × 1000 background counts (Poisson fit) | bias −2.09, SD 11.9, 330 of 500 failed | bias 8.78, SD 51.2, 320 failed |
   | the same blank as modelled excitation scatter (generator model), line 0.1 × 3000 | pull SD 0.69 (10 surviving estimates) | pull SD 20.8 (a second, degenerate series survives) |

4. **The weakness this exposes is older, and it is the reader's: issue #259.** Near the detection limit the
   reader's line fit accepts degenerate fits, and its survivors are biased low with pull SD about 3. This has
   been so since at least 45d82d4.

## What follows

- **The fitbench run entries** cite 15dd29c as the reason the reader's numbers in the ten older runs are not
  expected to remake (`fitbench/runs.py`, `READER_CHANGED`). The reproduction check counts those differences
  apart and lists every one above 50 %.
- **Compare unstable conditions by medians.** A condition below the detection limit is better compared by its
  median relative error, median pull and failed count than by its mean and SD. That is a backlog item for the
  runner.
- **An aside, not checked further:** in the budget mode, `normalise_spectrum` does not apply the counting scale
  of 1.12, so on the MCA path the new default changes only the monitor term.
