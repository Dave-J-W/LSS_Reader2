# The quick suite's four CI parts, split by each module's measured time

- **Date, who:** 2026-12-18, gui man (lane:gui). Found while doing #673, the issue on balancing the quick suite's
  four CI parts by measured test time instead of every 4th test. The parts themselves came with #511, which first
  ran the quick suite as several CI jobs side by side.
- **Answer:** `tests/conftest.py`'s `shard_of` now keeps each test module whole in one part and fills the four parts
  longest first from `tests/quick_durations.json`, each module's summed test time. On this PC's times the four
  parts come out equal (1634 s each, simulated). Whether CI's slowest part comes down is still to be measured on
  CI's own runs.
- **How it is known:** see the three lists below. Each says whether it was measured or only simulated (rule 6).
- **Numbers that changed** (rule 1): none of the program's. Only which part of CI runs a test changes.

## Measured on CI, before the change

From the GitHub Actions API, the 12 latest green runs of `tests.yml`, read by gui man for #673:
- the slowest part's job time had a median of **15.9 min**, the mean part's **12.3 min**: a ratio of **1.25**;
- in one of these runs (Actions id 50443497408), pytest's own times for the four parts were 865, 714, 565 and 593 s.

## Measured on this PC: every test timed once

The whole quick suite on `main` at 81bedc35, with `-n 4` and a junit file: 5,401 test cases, 6,537 s summed.
`tests/quick_durations.json` is that file's 505 modules, each module's summed time rounded to 0.1 s (6,536 s).

## Simulated from those times, not run

The parts' summed test time, from the one local run above:

| split | the parts' summed test time (s) | slowest / mean |
|---|---|---|
| every 4th test in sorted order (the old `shard_of`) | 1690, 1590, 1483, 1774 | 1.09 |
| longest first, by test | 1634 ×4 | 1.00 |
| longest first, by module kept whole (the new `shard_of`) | 1634 ×4 | 1.00 |

The new `shard_of` on this checkout's collection: `LSS_SHARD=1/4` .. `4/4 pytest --collect-only` collect 1212, 1339,
1229 and 1619 tests, 5399 in all, the same as the collection without `LSS_SHARD`. No module is in two parts, and
each part's modules sum to 1634.0 s in `quick_durations.json`.

What the simulation leaves out:
- **on summed test time alone, the old split was only 9 % off.** CI's 25 % comes on top of that.
- **the runner's CPU differs between the parts of one run.** No split controls that.
- **fixtures.** The old split put each of the modules in all four parts, so each part built every module's
  fixtures again. The summed test times above do not show this saving.

So the real check is CI's own runs after the change, over about a week, as #673 asks. The quick job now keeps
each part's junit file as an artifact, `quick-junit-1` .. `quick-junit-4`, so the times can be refreshed from CI's
runners (`tests/tools/quick_durations.py`, `docs/TESTING.md`).
