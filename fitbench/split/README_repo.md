# xrf-fitbench

A bench for fluorescence-line fitting methods. It scores every method on the same data, under the same
conditions, for each kind of experiment, and keeps the results as a versioned table with the pages made from it:
- the **data sources**: synthetic spectra with known truth, and clean real blanks (excitation scatter only) with
  a synthetic line added;
- the **conditions**: counts, backgrounds, neighbouring lines, beam energies, detector faults;
- the **experiment types**: a single spectrum, a series in time, an XFNTR curve, a detection limit, an EXAFS scan;
- the **methods**: the reader's own fits (LSS_Reader2), XeRay, PyMca, scikit-beam (PyXRF), Larch, Sherpa, a
  template fit, a Bayesian fit, and a recommender that picks among them from the recognised conditions.

The design is in `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`; the plans and notes of each phase
are in `docs/superpowers/plans/` and `docs/notes/`.

## Layout

| folder | what it holds |
|---|---|
| `fitbench/` | the library: the registries, the runner, the grid, the paired tables, the rule table, the pages |
| `engines/` | the tools that run each method over the data (`python -m engines.xrf_tune ...`) |
| `synthetic/` | the generators of synthetic spectra with known truth |
| `reader_core/` | a pinned copy of the reader's modules (`reader_core/PINNED.md`); LSS_Reader2 is their master |
| `data/` | public data: the clean real blanks |
| `docs/` | the spec, plans, notes, and the studies' results and pages (the record) |
| `tests/` | the quick tests |
| `scripts/` | `sync_reader_core.py`: refreshes `reader_core/` from LSS_Reader2 |

## Running

Python 3.11 or newer. The quick tests need only numpy and scipy (and pytest); the tests of an engine whose
library is not installed are skipped.

    pip install -e ".[test]"
    pytest tests -q -n 4

Without installing, run from the repository root: pytest finds the packages there, and a tool runs as a module,
`python -m engines.xrf_tune --help`. The engines' libraries are extras (`pip install -e ".[pymca,skbeam,larch]"`;
Sherpa in its own environment, `docs/notes/2026-11-30-sherpa-environment.md`).

The runner remakes a committed run, or a slice of it, and compares it with the committed scores:

    python -m fitbench check-quick

The fitting environment is the interpreter named by `FITBENCH_PYTHON` (unset: the current one).

## Data are private first

The repository holds public data only: the synthetic generators, the clean real blanks, and summary numbers
under anonymous labels. **Private data are never committed**, not even while the repository is private. A
contribution is a manifest that points to data held by the contributor; the runner reads the data where they
are. Every commit passes a private-name scan before it is pushed.
