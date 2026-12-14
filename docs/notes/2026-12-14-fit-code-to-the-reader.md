# The fit code comes back to the reader; xrf-fitbench keeps only the large benchmarks

- **Date, who:** 2026-12-14, the owner; recorded by the perf session.
- **The owner:** "gidder is using parts from fitbench in reader, as was the law, but i'm beginning to think that the
  two repo split has outlived its purpose. Everything belongs in reader except large benchmarks."
- **By menu, the same day:**
  - "After gidder's open work": switch once gidder's open fitbench pull requests and the scatter speed-up have
    landed there;
  - "Gidder": gidder makes the move.
- **The task:** #648, the switch, with its plan: what moves, what stays, what retires, and the privacy rules. It
  answers #629, the task on fitbench's future. It reverses the owner's decision of 4 December
  (`2026-12-04-fit-code-moves-to-fitbench.md`), which made xrf-fitbench the master of the fit code.
- **Why** (measured on 14 December):
  - **Three copies run in three directions:**
    - fitcore, from fitbench into the reader;
    - `reader_core`, from the reader into fitbench;
    - the bench, frozen in the reader since 1 December.
  - **Each fit change takes two pull requests:** 31 fitcore commits in fitbench since 4 December, each synced into
    the reader afterwards.
  - **Knowledge got stranded:** fitbench's single-spectrum measurements stayed where the reader's EXAFS trail
    found them late (`2026-12-13-fitbench-single-spectra-and-the-exafs-trail.md`).
  - **Nothing is lost by switching:** the two fitcores are identical today, at fitbench's d98c745.
- **What stays in xrf-fitbench:** the bench package, the contender engines and the big result pages (about 80 MB).
  The bench imports the fit code from the reader.
- **How it is known:**
  - the owner's words and menu answers;
  - the copies' state from `tests/tools/sync_fitcore.py --check` and the two repositories' logs.
- **Numbers that changed:** none.
