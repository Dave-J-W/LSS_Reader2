# Fitbench: the quick reproduction check

Written by `python -m fitbench check-quick`. Each public run was remade on a small slice (its first two conditions and at most three of its cheapest methods, with every replicate of those conditions) through the tool and arguments recorded in its run entry, and the new score files were compared with the committed ones, row by row and field by field. Timing fields are left out. "Equal" counts fields that are the same text; "last digit" counts fields one unit apart in the last printed digit (the tools print six significant digits), which are reported but not counted as equal; "differ" counts every other field that is not the same. A run whose tool takes no slice of conditions is rerun whole and is left out of the quick check; a run whose tool takes no method list is rerun with every method, and all of them are compared.

A run made before a change to one engine's code says so in its entry (`changed_since`): its differences in that engine's methods are expected and counted apart ("explained"), and only the others count against the check.

| run | slice | rows | fields | equal | last digit | differ (explained) | differ (unexplained) | rows missing |
|---|---|---|---|---|---|---|---|---|
| shootout_run | conditions clean, smooth; methods window, p1, xeray | 6 | 72 | 62 | 6 | 4 | 0 | 0 |
| shootout_measured_run | conditions measured, measured_strong; methods window, p1, xeray | 6 | 72 | 56 | 4 | 12 | 0 | 0 |
| shootout_pymca_run | conditions clean, smooth; methods pymca_snip60 | 2 | 24 | 24 | 0 | 0 | 0 | 0 |
| larch_kev_run | conditions clean, smooth; methods larch | 2 | 24 | 24 | 0 | 0 | 0 | 0 |
| blanks_run | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1677 | 79 | 68 | 0 | 0 |
| blanks_options_run | blanks E10-k, E10-f; methods p1p2 | 40 | 608 | 569 | 32 | 7 | 0 | 0 |
| scatter_models_generator | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1668 | 74 | 82 | 0 | 0 |
| scatter_models_gaussian | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1670 | 79 | 75 | 0 | 0 |
| scatter_models_full | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1664 | 90 | 70 | 0 | 0 |
| scatter_models_full_redraw | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1684 | 78 | 62 | 0 | 0 |
| line_shapes_gaussian | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1677 | 71 | 76 | 0 | 0 |
| line_shapes_line | blanks E10-k, E10-f; methods window, p1, xeray | 120 | 1824 | 1673 | 78 | 73 | 0 | 0 |
| tuning_tune | conditions clean, smooth; every method | 76 | 912 | 912 | 0 | 0 | 0 | 0 |
| tuning_test | conditions clean, smooth; every method | 24 | 288 | 288 | 0 | 0 | 0 | 0 |
| tuning_cross | conditions clean, smooth; every method | 6 | 72 | 72 | 0 | 0 | 0 | 0 |
| probes_synthetic | conditions clean, smooth; every method | 12 | 144 | 144 | 0 | 0 | 0 | 0 |
| probe2_synthetic | conditions clean, smooth; every method | 2 | 24 | 24 | 0 | 0 | 0 | 0 |
| series_synthetic | conditions clean, smooth; every method | 16 | 192 | 192 | 0 | 0 | 0 | 0 |

Not checked here:

- real_series_run: needs private files that are not in the repository.
- tuning_blanks_tune: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check tuning_blanks_tune`).
- tuning_blanks_test: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check tuning_blanks_test`).
- tuning_blanks_line: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check tuning_blanks_line`).
- probes_blanks: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check probes_blanks`).
- probe2_blanks: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check probe2_blanks`).
- series_blanks: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check series_blanks`).
- series_blanks_line: its tool takes no slice of conditions, so it can only be checked whole (`python -m fitbench check series_blanks_line`).

No unexplained difference. Exactly the committed numbers: shootout_pymca_run, larch_kev_run, tuning_tune, tuning_test, tuning_cross, probes_synthetic, probe2_synthetic, series_synthetic. Explained differences (and fields one unit apart in the last digit) only: blanks_options_run, blanks_run, line_shapes_gaussian, line_shapes_line, scatter_models_full, scatter_models_full_redraw, scatter_models_gaussian, scatter_models_generator, shootout_measured_run, shootout_run.

Explained differences: the reader's own fits (the window sum and the line fits) changed after this run was made (the MCA fit changes of 2026-11-26 and 27), so their numbers are not expected to be remade; the other libraries are.
