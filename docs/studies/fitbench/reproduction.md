# Fitbench: the quick reproduction check

Written by `python -m fitbench check-quick`. Each public run was remade on a small slice through the tool and arguments recorded in its run entry, and the new score files were compared with the committed ones, row by row and field by field. The slice: the run's first and third conditions (the third, not at the head of the list, checks that a condition's draws are seeded by its place in the full design), and its first XFNTR curve where it has curves; with every replicate of those. A run that numbers its draws by place in the asked-for list (`--seed-index filtered`) keeps a leading slice. A stage of xrf_tune.py takes no method list, so all its methods are rerun; on the real blanks it is remade on one blank. Methods: in a run made before a change to some engines' code, up to two methods of engines that did not change, then at most one changed method (where the reader changed, its line fit, which holds its large known moves; window only when the run has no line fit); otherwise up to three of the cheapest. A private run whose files are here and whose tool takes no slice of conditions is remade whole; elsewhere it is not checked.

Timing fields are left out. "Equal" counts fields that are the same text; "last digit" counts fields one unit apart in the last printed digit (the tools print six significant digits); "differ" counts every other field that is not the same; "last digit, unchanged engine" counts the fields one unit apart in the last digit in an engine whose code did not change (or that was compared against a baseline); it is not run-to-run randomness, since two fresh reruns agree. A run made before a change to an engine's code says so in its entry (`changed_since`: the engine, the commit and why): its differences in that engine's methods are expected and counted apart ("explained"), unless the run has a post-change baseline of that engine, which those methods are then compared with instead (see Baselines).

The exit rule: `python -m fitbench check-quick` (and `check`) exits with 1 when it finds any of these, and with 0 otherwise: a difference that no `changed_since` entry explains; a difference from a post-change baseline (never explained); a row missing on either side (a missing row is never explained); a field one unit apart in the last digit in an engine that `changed_since` does not list or that was compared against a baseline (the same code and the same draws should print the same text); a tool that fails to run.

| run | slice | files compared | rows | fields | equal | last digit | last digit, unchanged engine | differ (explained) | differ (unexplained) | rows missing |
|---|---|---|---|---|---|---|---|---|---|---|
| shootout_run | conditions clean, hard, xfntr_smooth; methods xeray, pymca, p1 | scores, XFNTR curves | 9 | 87 | 87 | 0 | 0 | 0 | 0 | 0 |
| shootout_measured_run | conditions measured, measured_strong, xfntr_measured; methods xeray, pymca, p1 | scores, XFNTR curves | 9 | 87 | 87 | 0 | 0 | 0 | 0 | 0 |
| shootout_pymca_run | conditions clean, hard, xfntr_smooth; methods pymca_snip60 | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 | 0 |
| larch_kev_run | conditions clean, hard, xfntr_smooth; methods larch | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 | 0 |
| blanks_run | blanks E10-k, E9.2-a; methods xeray, pymca, p1 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| blanks_options_run | blanks E10-k, E9.2-a; methods p1p3 | scores, false signal | 40 | 608 | 608 | 0 | 0 | 0 | 0 | 0 |
| scatter_models_generator | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| scatter_models_gaussian | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| scatter_models_full | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| scatter_models_full_redraw | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| line_shapes_gaussian | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| line_shapes_line | blanks E10-k, E9.2-a; methods xeray, pymca, p1p3 | scores, false signal | 120 | 1824 | 1821 | 2 | 2 | 0 | 1 | 0 |
| tuning_tune | conditions clean, hard; every method | scores | 76 | 912 | 912 | 0 | 0 | 0 | 0 | 0 |
| tuning_test | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 36 | 348 | 348 | 0 | 0 | 0 | 0 | 0 |
| tuning_cross | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 9 | 87 | 87 | 0 | 0 | 0 | 0 | 0 |
| tuning_blanks_tune | blanks E10-k; every method | scores, false signal | 760 | 11552 | 11552 | 0 | 0 | 0 | 0 | 0 |
| tuning_blanks_test | blanks E9.2-a; every method | scores, false signal | 300 | 4560 | 4560 | 0 | 0 | 0 | 0 | 0 |
| tuning_blanks_line | blanks E9.2-a; every method | scores, false signal | 260 | 3952 | 3952 | 0 | 0 | 0 | 0 | 0 |
| probes_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 18 | 174 | 174 | 0 | 0 | 0 | 0 | 0 |
| probes_blanks | blanks E9.2-a; every method | scores, false signal | 120 | 1824 | 1824 | 0 | 0 | 0 | 0 | 0 |
| probe2_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 3 | 29 | 29 | 0 | 0 | 0 | 0 | 0 |
| probe2_blanks | blanks E9.2-a; every method | scores, false signal | 20 | 304 | 304 | 0 | 0 | 0 | 0 | 0 |
| series_synthetic | conditions clean, hard, xfntr_smooth; every method | scores, XFNTR curves | 24 | 232 | 232 | 0 | 0 | 0 | 0 | 0 |
| series_blanks | blanks E9.2-a; every method | scores, false signal | 160 | 2432 | 2432 | 0 | 0 | 0 | 0 | 0 |
| series_blanks_line | blanks E9.2-a; every method | scores, false signal | 160 | 2432 | 2432 | 0 | 0 | 0 | 0 | 0 |

Not reproduced: line_shapes_line. Every other run checked gave the committed numbers (where it has a post-change baseline, it matches its baseline in those methods), or differs only where its `changed_since` explains it. shootout_run, shootout_measured_run, blanks_run, blanks_options_run, scatter_models_generator, scatter_models_gaussian, scatter_models_full, scatter_models_full_redraw, line_shapes_gaussian each match its baseline in the methods of its changed engines.

## Why a run fails

Every unexplained difference, missing row and field one unit apart in the last digit in an unchanged engine, at most 20 per run. "differs": a difference no `changed_since` entry explains; "differs from the baseline": a difference from the run's post-change baseline, whose value stands in the committed column; "last digit, unchanged engine": one unit apart in the last digit in an engine that did not change (or that was compared against a baseline); "row missing": a row on one side only.

| run | file | condition | method | field | committed | new | why |
|---|---|---|---|---|---|---|---|
| line_shapes_line | scores | E9.2-a\|Cu K\|3000\|1 | pymca | pull_mean | -8.25745 | -8.25743 | differs |
| line_shapes_line | scores | E9.2-a\|Cu K\|3000\|1 | pymca | bias_se | 0.00134235 | 0.00134234 | last digit, unchanged engine |
| line_shapes_line | scores | E9.2-a\|Cu K\|3000\|1 | pymca | pull_sd | 1.42557 | 1.42558 | last digit, unchanged engine |

## Baselines

A run made before a change to some engines' code is compared, in those engines' methods, with a post-change baseline where one exists (`python -m fitbench baseline RUN` remakes those methods on the whole run and keeps them under `docs/studies/fitbench/baselines/<run>/`). A difference from the baseline is not explained. An engine without a baseline is compared with the committed numbers, and its differences are explained.

- shootout_run: larch, reader compared against the baseline made at commit acc0890.
- shootout_measured_run: larch, reader compared against the baseline made at commit acc0890.
- blanks_run: larch, reader compared against the baseline made at commit acc0890.
- blanks_options_run: reader compared against the baseline made at commit acc0890.
- scatter_models_generator: reader compared against the baseline made at commit acc0890.
- scatter_models_gaussian: reader compared against the baseline made at commit acc0890.
- scatter_models_full: reader compared against the baseline made at commit acc0890.
- scatter_models_full_redraw: reader compared against the baseline made at commit acc0890.
- line_shapes_gaussian: reader compared against the baseline made at commit acc0890.
- line_shapes_line: reader compared against the baseline made at commit acc0890.

## Not compared

Runs not checked:

- real_series_run: needs private files that are not here.

Only each run's slice was compared: its other conditions, curves and methods were not. No whole run has been checked.
