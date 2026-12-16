# fitcore: the reader's fit code

The reader is its one home (#648; the owner, 2026-12-14: "the two repo split has outlived its purpose. Everything
belongs in reader except large benchmarks"). From 2026-12-04 to then it was mastered in xrf-fitbench (#447,
xrf-fitbench#14) and copied here at a pinned commit; xrf-fitbench now installs the reader (`pyproject.toml`) at the
commit its `READER_REF` names and imports this package from it.

| file | what it is |
|---|---|
| `peaks.py` | Peak finding and fitting: the shapes, `fit`, `fit_series` (the sum's shape, then each spectrum); the background a polynomial of a whole order or any set of its terms (`FitOptions.terms`, from LSS_Reader2 #636, the task that puts the MCA fit's options into presets; `background_name` says which in words; a refused line's limits, the escape's own fit and XeRay keep their own backgrounds, as before). The reader also uses it outside XRF (the burn, pinhole GID, dynamics) |
| `fluorescence.py` | MCA spectra to line areas: Fit lines (`fit_line_series`), the fallback, the width error, the escape, the limits, the rule table's lookup |
| `elements.py` | The 7 MCA elements and their sum, fitted point by point (`fit_elements`, #50; the owner, 2026-12-10): the sum with nothing held, then each element started from it, nothing held, with a soft pull where the line is weak; the line's shape a Gaussian (the default), a Gaussian and a step, a Gaussian and a low-side tail, or all three, the shape fitted on the series' sum and on each element's own sum and held at each point unless `shape_free` frees all or some of it (LSS_Reader2 #632, the task that puts the ladder of per-element line models into the reader); the background's terms any of constant, slope, curvature and cubic (`terms`, from LSS_Reader2 #636, the task that puts the MCA fit's options into presets) |
| `presets.py` | The MCA fit's presets (LSS_Reader2 #636, the task that puts the MCA fit's options into presets): the schema, the six built-ins, the components the reader builds its tick boxes from, `validate`, and `to_options`, which turns a preset and a scan into the options of Fit lines' sum fit and of `fit_elements`, with words for what cannot be fitted as asked |
| `scatter.py` | The scatter peak under a line (rungs 4 and 5 of LSS_Reader2 #632's ladder): the scatter model of the F90 study (`fitstudies/mca_scatter.py` with `tests/synthetic/mca.py`'s physics, ported and checked against them), its shape fitted where there is no line, drawn at each point's beam energy, blurred by an optional count-rate law and sized away from the line; `fit_elements` holds it under the line (`ElementsOptions.scatter`; both parts sized, either or both held: `scatter_parts`). A count-rate law saves to and reads from JSON (`RateLaw.to_json`, `from_json`); the detectors' shipped laws are `data/rate_laws.json` (`shipped_rate_laws`, `shipped_default_detector`; since LSS_Reader2 #630, the 15-ID-C seven-element detector's law fitted below the edge, the default, and its law fitted on the model above the edge; `docs/notes/2026-12-14-shipped-rate-laws.md`). Known truth: `docs/studies/scatter_ladder/` |
| `xrf_conditions.py` | Recognising the conditions of a series (the recommender) |
| `xrf_lines.py` | Line energies and the lines in a box |
| `mca_checks.py` | Checks of the spectra (`#@CHANN`, the period-4 pattern) |
| `xrf_pymca.py` | PyMca beside the reader's fit |
| `confidence.py` | Feldman and Cousins's unified intervals |
| `data/fit_rules.json` | The rule table, made by xrf-fitbench's `python -m fitbench rules` from its `docs/studies/fitbench/rules.json`; the bench checks that this copy is its table, and a new table comes here by a pull request of its own |
| `data/family_lines.json` | Each line family's lines (energy, relative intensity) by beam energy, xraylib's, for Fit lines' family lines at the box's edge (`fluorescence.edge_lines`); a copy of the synthetic spectra's table, held equal to it (`tests/test_fitcore_edge_lines.py`) |
| `_deps.py` | The names fitcore takes from the reader's `errors`, `absorbers` and `progress`: the only file here that names another module of the reader (`tests/test_fitcore.py`) |

## How a fit change is made

1. **Change it here, in one pull request** with its test in `tests/`, its study when it changes numbers (a
   known-truth study in `fitstudies/` and `docs/studies/`, and a test on real data of the experiment type,
   AGENTS.md rule 16), and its `docs/OUTPUT_DECISIONS.md` row when an output number moves (rule 1).
2. **The window's every path passes it on:** the default and the recommended Fit lines, the saved recipe and its
   command text, a tooltip for anything the user sees.
3. **The large benchmark** (xrf-fitbench's grid and its pages) runs the change after a pull request there moves its
   `READER_REF` to the reader's commit.

The package stays closed: its modules import one another, and only `_deps.py` names the reader's `errors`,
`absorbers` and `progress` (`tests/test_fitcore.py`).
