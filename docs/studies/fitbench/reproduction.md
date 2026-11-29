# Fitbench: the quick reproduction check

Written by `python -m fitbench check-quick`. Each public run was remade on a small slice through the tool and arguments recorded in its run entry, and the new score files were compared with the committed ones, row by row and field by field. The slice: the run's first and third conditions (the third, not at the head of the list, checks that a condition's draws are seeded by its place in the full design), and its first XFNTR curve where it has curves; with every replicate of those. A run that numbers its draws by place in the asked-for list (`--seed-index filtered`) keeps a leading slice. A stage of xrf_tune.py takes no method list, so all its methods are rerun; on the real blanks it is remade on one blank. Methods: in a run made before a change to some engines' code, up to two methods of engines that did not change, then at most one changed method; otherwise up to three of the cheapest.

Timing fields are left out. "Equal" counts fields that are the same text; "last digit" counts fields one unit apart in the last printed digit (the tools print six significant digits); "differ" counts every other field that is not the same. A run made before a change to an engine's code says so in its entry (`changed_since`: the engine, the commit and why): its differences in that engine's methods are expected and counted apart ("explained").

The exit rule: `python -m fitbench check-quick` (and `check`) exits with 1 when it finds any of these, and with 0 otherwise: a difference that no `changed_since` entry explains; a row missing on either side (a missing row is never explained); a field one unit apart in the last digit in an engine that `changed_since` does not list (the same code and the same draws should print the same text, so this would be a result that is not deterministic); a tool that fails to run.

| run | slice | files compared | rows | fields | equal | last digit | differ (explained) | differ (unexplained) | rows missing |
|---|---|---|---|---|---|---|---|---|---|
| shootout_run | conditions clean, hard, xfntr_smooth; methods xeray, pymca, window | scores, XFNTR curves | 9 | 87 | 81 | 1 | 5 | 0 | 0 |
| shootout_measured_run | conditions measured, measured_strong, xfntr_measured; methods xeray, pymca, window | scores, XFNTR curves | 9 | 87 | 81 | 2 | 4 | 0 | 0 |
| shootout_pymca_run | conditions clean, hard, xfntr_smooth; methods pymca_snip60 | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 |
| larch_kev_run | conditions clean, hard, xfntr_smooth; methods larch | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 |
| blanks_run | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1774 | 26 | 24 | 0 | 0 |
| blanks_options_run | blanks E10-k, E9.2-a; methods p1p2 | scores, false signal | 40 | 608 | 561 | 39 | 8 | 0 | 0 |
| scatter_models_generator | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1767 | 35 | 22 | 0 | 0 |
| scatter_models_gaussian | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1774 | 29 | 21 | 0 | 0 |
| scatter_models_full | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1767 | 34 | 23 | 0 | 0 |
| scatter_models_full_redraw | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1770 | 32 | 22 | 0 | 0 |
| line_shapes_gaussian | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1766 | 34 | 24 | 0 | 0 |
| line_shapes_line | blanks E10-k, E9.2-a; methods xeray, pymca, window | scores, false signal | 120 | 1824 | 1765 | 39 | 19 | 1 | 0 |
| tuning_tune | conditions clean, hard; every method | scores | 76 | 912 | 912 | 0 | 0 | 0 | 0 |
| tuning_test | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 36 | 348 | 348 | 0 | 0 | 0 | 0 |
| tuning_cross | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 9 | 87 | 87 | 0 | 0 | 0 | 0 |
| tuning_blanks_tune | blanks E10-k; every method | scores, false signal | 760 | 11552 | 11552 | 0 | 0 | 0 | 0 |
| tuning_blanks_test | blanks E9.2-a; every method | scores, false signal | 300 | 4560 | 4560 | 0 | 0 | 0 | 0 |
| tuning_blanks_line | blanks E9.2-a; every method | scores, false signal | 260 | 3952 | 3952 | 0 | 0 | 0 | 0 |
| probes_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 18 | 174 | 174 | 0 | 0 | 0 | 0 |
| probes_blanks | blanks E9.2-a; every method | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 |
| probe2_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 |
| probe2_blanks | blanks E9.2-a; every method | scores, false signal | 20 | 304 | 304 | 0 | 0 | 0 | 0 |
| series_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 24 | 232 | 232 | 0 | 0 | 0 | 0 |
| series_blanks | blanks E9.2-a; every method | scores, false signal | 160 | 2432 | 2432 | 0 | 0 | 0 | 0 |
| series_blanks_line | blanks E9.2-a; every method | scores, false signal | 160 | 2432 | 2432 | 0 | 0 | 0 | 0 |

Not reproduced: line_shapes_line. Every other run checked gave the committed numbers, or differs only where its `changed_since` explains it.

## The largest explained changes

Per run, the largest relative change among its explained differences, |new - committed| / |committed|. An explained change above 50 % may still be a fault, not only the code change named; each one is listed by name below the largest, marked large, to look at.

- shootout_run: pull_sd of hard, window (scores): committed 0.572063, new 0.572056, a change of 0 %.
- shootout_measured_run: pull_sd of measured, window (scores): committed 0.528921, new 0.528906, a change of 0 %.
- blanks_run: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.82433, new 0.82432, a change of 0 %.
- blanks_options_run: err_ratio of E9.2-a|Cu K|3000|3, p1p2 (scores): committed 0.994827, new 0.99483, a change of 0 %.
- scatter_models_generator: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.851472, new 0.851462, a change of 0 %.
- scatter_models_gaussian: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.832357, new 0.832348, a change of 0 %.
- scatter_models_full: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.850847, new 0.850837, a change of 0 %.
- scatter_models_full_redraw: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.822747, new 0.822737, a change of 0 %.
- line_shapes_gaussian: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.8478, new 0.84779, a change of 0 %.
- line_shapes_line: pull_sd of E9.2-a|Ni K|3000|3, window (scores): committed 0.841543, new 0.841533, a change of 0 %.

No explained change is above 50 %.

## What explains them

- reader (15dd29c): the reduction's default error model became the budget model (2026-11-28), which moves each channel's error by a few parts in 1e5. The window sum moves in the sixth digit; the line fits move a lot only below the detection limit, where most fits fail and a condition's mean rests on a few surviving fits (issue 259)

## Not compared

Runs not checked:

- real_series_run: needs private files that are not in the repository.

Only each run's slice was compared: its other conditions, curves and methods were not. No whole run has been checked.
