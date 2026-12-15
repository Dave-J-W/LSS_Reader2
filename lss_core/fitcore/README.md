# fitcore: the reader's fit code, mastered here

The owner, 2026-12-04: "We need to vendor peak fitting algorithms from fitbench (put our best stuff in there
first, then maintain it in that repo)." This decision is xrf-fitbench#14, and the reader's side is
Dave-J-W/LSS_Reader2#447.

| file | what it is |
|---|---|
| `peaks.py` | Peak finding and fitting: the shapes, `fit`, `fit_series` (the sum's shape, then each spectrum); the background a polynomial of a whole order or any set of its terms (`FitOptions.terms`, from LSS_Reader2 #636, the task that puts the MCA fit's options into presets; `background_name` says which in words; a refused line's limits, the escape's own fit and XeRay keep their own backgrounds, as before). The reader also uses it outside XRF (the burn, pinhole GID, dynamics) |
| `fluorescence.py` | MCA spectra to line areas: Fit lines (`fit_line_series`), the fallback, the width error, the escape, the limits, the rule table's lookup |
| `elements.py` | The 7 MCA elements and their sum, fitted point by point (`fit_elements`, #50; the owner, 2026-12-10): the sum with nothing held, then each element started from it, nothing held, with a soft pull where the line is weak; the line's shape a Gaussian (the default), a Gaussian and a step, a Gaussian and a low-side tail, or all three, the shape fitted on the series' sum and on each element's own sum and held at each point unless `shape_free` frees all or some of it (LSS_Reader2 #632, the task that puts the ladder of per-element line models into the reader); the background's terms any of constant, slope, curvature and cubic (`terms`, from LSS_Reader2 #636, the task that puts the MCA fit's options into presets) |
| `presets.py` | The MCA fit's presets (LSS_Reader2 #636, the task that puts the MCA fit's options into presets): the schema, the six built-ins, the components the reader builds its tick boxes from, `validate`, and `to_options`, which turns a preset and a scan into the options of Fit lines' sum fit and of `fit_elements`, with words for what cannot be fitted as asked |
| `scatter.py` | The scatter peak under a line (rungs 4 and 5 of LSS_Reader2 #632's ladder): xrf-fitbench's scatter model (F90, `engines/mca_scatter.py` with `synthetic/mca.py`'s physics, ported and checked against them), its shape fitted where there is no line, drawn at each point's beam energy, blurred by an optional count-rate law and sized away from the line; `fit_elements` holds it under the line (`ElementsOptions.scatter`; both parts sized, either or both held: `scatter_parts`). A count-rate law saves to and reads from JSON (`RateLaw.to_json`, `from_json`); the detectors' shipped laws are `data/rate_laws.json` (`shipped_rate_laws`, `shipped_default_detector`; since LSS_Reader2 #630, the 15-ID-C seven-element detector's law fitted below the edge, the default, and its law fitted on the model above the edge; `docs/notes/2026-12-14-shipped-rate-laws.md`). Known truth: `docs/studies/scatter_ladder/` |
| `xrf_conditions.py` | Recognising the conditions of a series (the recommender) |
| `xrf_lines.py` | Line energies and the lines in a box |
| `mca_checks.py` | Checks of the spectra (`#@CHANN`, the period-4 pattern) |
| `xrf_pymca.py` | PyMca beside the reader's fit |
| `confidence.py` | Feldman and Cousins's unified intervals |
| `data/fit_rules.json` | The reader's copy of the rule table, written by `python -m fitbench rules` from `docs/studies/fitbench/rules.json` and held equal to it (`tests/test_fitbench_rules.py::test_the_readers_copy_is_the_committed_table`) |
| `data/family_lines.json` | Each line family's lines (energy, relative intensity) by beam energy, xraylib's, for Fit lines' family lines at the box's edge (`fluorescence.edge_lines`); a copy of the synthetic spectra's table, held equal to it (`tests/test_fitcore_edge_lines.py`) |
| `_deps.py` | The names fitcore takes from the reader's `errors`, `absorbers` and `progress` (here from `reader_core/`). **It is not synced**: the reader has its own |

## How a fit change is made

1. **Change it here**, with its test in `tests/`, and the bench's evidence when it changes numbers: the pages
   the change moves, rerun.
2. **Merge it** to this repository's `main`.
3. **Sync it into LSS_Reader2:** `python tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>`.
   That copies every file but `_deps.py` and rewrites `lss_core/fitcore/PINNED.md`.
   - The reader's commit gives the fitbench commit.
   - If output numbers change, it adds a row to the reader's `docs/OUTPUT_DECISIONS.md` (its rule 1).
   - The reader's suite then runs the reader's own tests against the new copy.

The reader's pin test fails when a file in `lss_core/fitcore/` differs from this repository at the pinned commit.
A fit change made in the reader therefore fails its CI.

`errors.py`, `absorbers.py` and `progress.py` stay mastered in the reader. Fitbench carries them as the pinned
`reader_core/` (`reader_core/PINNED.md`, `scripts/sync_reader_core.py`).
