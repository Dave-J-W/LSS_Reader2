# A staleness pass runs its items side by side; each keeps its own git log (#436)

- **Date, who:** 2026-12-03 (Central), perf session. The owner scheduled #436 for 5:35 pm, after #414.
- **Answer:**
  - `staleness.product_statuses(tools)` gives every item the Status `product_status` gives it alone. The record
    (`verified.json`) is read once, and the items run side by side in 4 threads, so one item's git calls overlap
    the others' work. `python -m lss_toolbox --stale` uses it.
  - Git is asked once per root whether it answers. A yes is kept for the process; a no is asked again.
  - The code fingerprint and the import tracer change the warnings filters only while they hold one lock,
    `lss_toolbox.WARNINGS`. `warnings.catch_warnings` is not thread-safe: under `-W error` a race could turn a
    SyntaxWarning into an error, and a module would then count as data.
  - **One log over every item's files** (what #436 first asked for) **would answer otherwise.** Git simplifies an
    item's history by that item's own files. At a merge it follows the first parent whose files are the merge's,
    so a log over more files can follow another parent and meet other commits
    ([git log, "History Simplification"](https://git-scm.com/docs/git-log#_history_simplification)).
    - Shown by `test_each_item_keeps_its_own_log`: the same figure was remade on `main` and on a side branch, and
      the side changed another file too. The figure's own log gives `main`'s commit as its last. A log over the
      figure and the other file gives the side's commit.
    - The same goes for each item's range (`P..HEAD`, a different P per item), for the order of commits with
      equal dates, and for renames, which git pairs only within the files asked about. Answering all of these
      from one log would mean writing git's walk again in Python.
- **Measured** (this 4-CPU cloud container; old code serial against new code, on a clean checkout of `main`
  `63d9f4c`, best of 3):

  | All 111 catalogue items | Old | New |
  |---|---|---|
  | One pass | 12.9 s | 10.3 s |

  - **Identical item by item:** the state, the products' commit, the commits listed with their files in order,
    the files modified, the dependencies, the record, the prose-only files, `line()` and `details()`. That is
    3,283 listed changes, and 43 items decided by the record.
  - **Where the time goes**, one serial pass of 13.2 s:
    - git, 5.4 s;
    - code fingerprints, 4.5 s (927 contents, 300 of them Python parsed and written out);
    - the import tracer, 2.3 s.

    The Python parts take turns on one interpreter, so the threads overlap only git with them. In a first trial
    (serial 13.5 s), 4 threads took 9.3 s and 8 threads 11.0 s.
  - **Expected, not measured:** on Windows a process starts more slowly, so git takes a larger share and the gain
    should be larger. The 85 `rev-parse` calls saved count there too.
- **How it is known:**
  - Run: the comparison above, with the old and new code against one checkout.
  - Tests: `tests/test_toolbox_stale_pass.py` (synthetic items in every state and 12 catalogue items; git asked
    once per root; the lock; the one-log counterexample).
- **Left:** the Python side of a pass (fingerprints, tracer): #443.
- **Numbers that changed:** none.
