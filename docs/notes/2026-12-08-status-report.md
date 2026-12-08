# Project status on 2026-12-08: what remains, what is moving, where time goes

- **Date, who:** 2026-12-08, reader supervisor (cloud), asked by the owner: "Give me a status report on this
  project. What issues remain, what are in progress, where is time wasted, what is worth working on, what
  isn't". Followed by: "I've never seen the workflow graphics, are there any?"
- **How it is known:** GitHub's REST API on 2026-12-08 (the issues; 708 Actions runs since 2026-11-26; the
  quick job's log of run 48063856083 at 7af93a46; the logs of the 24 latest red runs on `main`), `git log
  --numstat` on `main` at 7429ac65, and `du`. The issues' states and the docs by reading only. No test was run.
- **Numbers that changed:** none.

## State

v2.1.1 is the release, with 182 commits on `main` since. Nightly is green, the crash baseline is empty and no
pull request is open. 42 issues are open besides #55; over the last week about 21 were opened and 18 closed a
day.

- **Moving:** #457 and #374 (reflectivity errors, the owner's rulings of 2026-12-08); #465 (pyqtgraph, 57 of
  the 182 commits); #458.
- **Waiting on the owner:** #413, #460, #486; trying #399 and #449; #457's figures.
- **Waiting on data:** #147, and the PILATUS package (#394; DATA_NEEDS 28–33).
- **Stale or without a lane:** 16 open issues not parked and untouched since before 2026-12-04. #279, #308 and
  #309 look finished. #422, #440 and #443 have no lane. #440 matters: the Ref Patch window's join factors are
  not the exported ones (at most 0.84σ apart in the issue's draws).

## Where time goes (measured)

| What | Measured |
|---|---|
| CI's quick run on `main`, median of green runs | 7.0 min (2026-11-27) → 19.9 min (2026-12-08). 2,849 tests in 994 s on 4 CPUs (2,358 on 2026-12-04); the budget is 10 min (#439) |
| The 40 slowest test phases | 1,248 s of worker time, each over the 10 s at which `docs/TESTING.md` moves a test to `slow`; `test_fluorescence_credible` 220 s |
| Red runs on `main` | 0 of 91 finished push runs from 2026-11-26 to 12-02 (work came by pull request); 30 of 145 (21 %) from 12-03 to 12-08 (PC sessions push to `main`) |
| Causes of the 24 latest reds | 8 bookkeeping (inventory, ngui placement, a figure's catalogue item), 6 GUI layout or timing, 2 runner numerics (#407), 8 real changes caught |
| `mainwindow.py` | 15,938 lines, edited by all three lanes; at least 28 of #55's 271 comments say which lines |
| Lines changed since 2026-11-27 | `docs/studies` 188k (151k of it CSV), code 66k, tests 49k. `docs/` is 135 MB, `.git` 300 MB |

Three quick-suite tests check the inventory on every commit, though rule 11 brings it up to date only before a
release: `test_gui_map.py::test_a_control_missing_from_the_inventory_is_found`, and `test_ngui.py`'s
`test_every_inventory_id_is_placed_once_or_retired` and `test_generated_inventory_text_is_up_to_date`. Their
sibling `test_map_and_inventory_check_against_the_window` is marked `release`.

## Worth it, and not

- **Worth it:** the quick suite under 10 min (#439, and the suite split over parallel jobs); the three inventory
  tests marked `release`; an uncertainty account per reduction flow (below); #457, #374, and a lane for #440;
  the owner's choices on #413, #460 and #486; code moved out of `mainwindow.py` as in #465 plan 3; a CI gate on
  `main` without a per-PR review (the owner's call).
- **Not now:** fit work past the finish line of #484–#486 (#487, #488, #460, #421); research with no output in
  the reader (#281, #284, #285; #279 is answered); two layout prototypes beside the main window (ngui, #149, and
  expgui, #399 and #449: one is enough); #443; #143 while rule 12 is paused.

## The owner's remarks on this report (2026-12-08)

- "The program does 'reduction', and some reduction is fitting." Fits inside reduction (MCA lines, join
  factors, peaks, edges) are in scope; `SCOPE.md` leaves out only the fitting of structural models.
- "The rule that requires studies sometimes bites because the study might not be worth the time; but it often
  is."
- "A fair accounting of all the uncertainty calculations in all of the experiment reduction flows is useful,
  and good to keep updated. It could allow us to forgo some studies until later, and focus on the most
  important issues." The pieces exist but are spread out: `docs/reports/error_propagation.md` (up to
  patching), `docs/reports/downstream_covariance.md` and hand-off 19 (patching), 16 to 49 docs per flow that
  mention its errors, the Errors pane, 51 invariants, and the gaps in #374, #388, #422, #440, #457 and #487. No
  table per flow exists yet. A shape for one: a row per error term, with how it is computed, where in the
  code, the test or invariant that pins it, its share of the final σ on public data, and its status (exact,
  approximate, a gap with its issue, unmeasured).
- Private data: `2026-12-08-private-studies-layout.md`.

## Workflow graphics

Yes: 14 Mermaid flowcharts in `docs/gui/workflows.md`, rendered from `docs/gui/workflows.yaml` by
`tests/tools/gui_map.py` and brought up to date at releases (last 2026-12-05). GitHub draws them; a text editor
shows only their source. They are the GUI's click paths and decisions, not the reduction chain, and each box is
cut to 60 characters. They were not rendered in this session (the check was not permitted), so whether each one
draws is unchecked. No diagram of the reduction chain, or of where each error enters it, exists.
