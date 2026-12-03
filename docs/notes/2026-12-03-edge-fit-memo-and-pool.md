# The σ_Q edge fit made once per curve, its bootstrap on the worker processes (#411)

- **Date, who:** 2026-12-03, perf session, after the worker-process pool (#424). From the speed survey (#406).
- **Answer:** `fresnel.fit_edge_resolution` is the fit of Qoff and σ_Q at the edge, with its 100-replicate bootstrap.
  - It keeps its last 32 fits, keyed by every input and the module's bounds and starts. The same inputs again
    give a copy of the kept fit.
  - Its replicates are drawn first, in the loop's order, and fitted on the worker processes when they are
    running.
  - The numbers are the same bit for bit: the bootstrap is seeded, and each replicate is fitted alone by
    `_edge_boot_one`.
- **Correction to the survey** (which counted the calls but did not compare their inputs): the contract export's
  two edge fits are on two different curves. One is the result's own patch with total errors; the other is the
  legacy patch with legacy errors. So the memo cannot save one of them; only the pool helps there.
- **Measured** (this 4-CPU cloud container, NX scans 6–9, the first call in a fresh process, medians of 3):

  | Call | `main` | Memo | Memo and 3 workers |
  |---|---|---|---|
  | `r.covariance()` | 0.91 s | 0.98 s | 0.42 s |
  | `r.save(…, covariance='contract')` | 1.98 s | 2.00 s | 0.85 s |
  | `r.covariance()`, then `error_budget.reflectivity(r)` | 1.93 s | 0.92 s | 0.39 s |

  The window makes the fit again for each patch's provenance and twice in Export all. The memo makes the repeats
  on the same curve free.
- **How it is known:**
  - Measured: the table.
  - The comparison with `main` (`9ff6024`): 9 cases (NX 6–9 at three bootstrap sizes and seeds, six synthetic
    edges), bit for bit, in the loop and on the pool.
  - Tests: `tests/test_edge_resolution_memo.py`, and `test_procpool.py::test_the_edge_bootstrap_on_the_pool_is_that_of_the_loop_bit_for_bit`
    (invariant I48).
- **Numbers that changed:** none.
