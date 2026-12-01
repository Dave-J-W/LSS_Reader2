# LSS_Reader

Software to reduce and visualize the x-ray scattering data from liquid surfaces and interfaces at NSF's ChemMatCARS.

The reader ("reader") parses a SPEC file and loads the raw detector data beside it: Pilatus TIFF frames and MCA
spectra. It reduces them by dividing counts by the beam monitor and propagating the Poisson errors, and shows and
saves the results for reflectivity, grazing-incidence diffraction (GID), fluorescence (XFNTR) and beam-damage
("burn") tests. It is not a fitting program: fitting is done downstream, in xmodfit. In the owner's words:
[`docs/PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md).

This repository, LSS_Reader2, is a fork of [chemmatcars/LSS_Reader](https://github.com/chemmatcars/LSS_Reader),
rebuilt since 2026-11-14.
- **Released:** **Reader 2.0** (tag `v2.0.0`, 2026-11-27, Windows and macOS builds on the
  [Releases](https://github.com/Dave-J-W/LSS_Reader2/releases) page).
- **In preparation:** 2.1 ([#309](https://github.com/Dave-J-W/LSS_Reader2/issues/309); draft notes in
  [`docs/release_notes/2.1-draft.md`](docs/release_notes/2.1-draft.md)).

## Running it

```bash
pip install -r requirements.txt
```

```bash
python LSS_Reader.py
```

- Run from the repository root: the window loads its `.ui` files and icons from there.
- Or use a packaged build from the Releases page ([`docs/PACKAGING.md`](docs/PACKAGING.md)).
- Every reduction can also be scripted without the window ([`docs/SCRIPTING.md`](docs/SCRIPTING.md)); a script gives
  the window's numbers, byte for byte for reflectivity:

```python
from lss_core.experiment import Experiment

exp = Experiment('sample_data/NX_school/2026sep/20260923')    # the public NX school data set
exp.reflectivity([6, 7, 8, 9]).save('dppc')                  # dppc_ref.txt and dppc_rrf.txt
```

## What has been built since the fork

The full record, area by area, is [`docs/ACCOMPLISHMENTS.md`](docs/ACCOMPLISHMENTS.md). In short:

**A program that doesn't fall over.**
- Every failing action is logged and reported in a Messages pane and never closes the window. There is a durable log
  per session and per SPEC file.
- A crash sweep drives every control in every state: it found 420 failing combinations on 2026-11-14, and none since
  2026-11-17.
- The defects found by the first assessment ([`docs/ASSESSMENT.md`](docs/ASSESSMENT.md)) are fixed or tracked.

**A GUI-free core, shared by the window and by scripts** (`lss_core/`).
- SPEC and MCA readers without `eval` (the MCA reader 20 × faster), cached image reading, and a disk cache for network
  drives.
- Reflectivity, line and area cuts, fluorescence, GID maps, burn tests, fits and series, all usable from Python.
- The Script pane shows the Python for what the window just did.

**Normalisation and errors that can be traced.**
- Cuts and every view of the detector are normalised by the monitor; Sum All divides summed counts by summed
  monitors (ΣN/ΣM).
- The monitor's own uncertainty is propagated, and reflectivity errors default to a budget model whose counting part
  is scaled ×1.12, calibrated on real data.
- Each point's error can be split into its contributions (Help → Error contributions).
- Absorber factors come from calibrated foils, chosen by the scan's energy. The Monc gain is corrected.

**Reflectivity.**
- Overlapping scans are joined by a joint fit (one smooth curve in ln R/R_F) instead of interpolated stitching. It
  removes a stitching bias, and its factors are 20–30 % more precise on synthetic data, with the full covariance
  of the stitched curve.
- Join checks flag a slope change across a join.
- Qz offset and resolution are fitted at the critical edge.
- Export to ORSO `.ort` files, with the resolution from each curve's own edge.

**GID in pinhole geometry.**
- Exact per-pixel angles (a port of IMG_COO_CONV), the exact footprint, and column responses fitted or computed
  from the geometry.
- Qz levels are joined on a shared 2θ grid without interpolation. A worksheet holds the patch's numbers, with a
  table of joins. The patch runs in the background on selection.
- The join factors' errors are carried into every bin and every integral.
- Optionally, every scan and level factor can be fitted at once instead of joined pair by pair
  (`GIDParams(join_method='joint')`, C88).
- The pinhole distance can be calibrated from single frames. There is a GID scan designer.

**Fitting and burn tests.**
- One peak module for line cuts, GID profiles and MCA spectra, with misfits flagged.
- MCA line fits that refuse a line that cannot be the element's, with PyMca available beside them as an option.
- Burn tests read each frame's change over time and dose:
  - the GID shoulder is separated from the peak;
  - trend models are compared side by side, with no default timescale that fits the noise;
  - an anomalous first frame is flagged;
  - several burns can be compared against dose as well as time.

**Series, saving and live data.**
- Scan series are read from `#U Series` lines, or guessed in older files.
- Every reduction is saved automatically into a per-SPEC Excel workbook, with the recipe that remakes it.
- Reopening a file restores its settings.
- A Live mode follows a running measurement and remakes the results whose series grew.

**The window** (the GUI manager's work, [`docs/gui/`](docs/gui/)):
- GID and Burn test tabs, a timeline of the beamtime, and a Dynamics tab for interleaved GID and MCA runs;
- Pilatus 1M support, and normalisation controls;
- a workflow map checked against the window by the tests, and an inventory of every control. Tooltips explain;
  labels stay short.

**Tools and studies.**
- The Tools menu (also `python -m lss_toolbox`) holds every demonstration and figure generator
  ([`docs/TOOLS.md`](docs/TOOLS.md)). An audit reruns each one and compares its committed figures pixel for pixel.
- Each change to a method or a default comes with:
  - known-truth studies on synthetic data;
  - a row in [`docs/COMPARISONS.md`](docs/COMPARISONS.md), old method against new;
  - a row in [`docs/OUTPUT_DECISIONS.md`](docs/OUTPUT_DECISIONS.md), for any number it changes.

### In numbers (measured 2026-12-01)

| | |
|---|---|
| Commits since the fork (2026-11-14) | about 1,230 |
| GUI-free core (`lss_core/`) | 55 modules, about 19,700 lines |
| Tests | 2,208 quick, 440 slow (real data), 194 crash-sweep, 3 release |
| Tools collection | 100 items, 173 documented variations |
| Records | 88 method comparisons, 105 output decisions, 66 notes (`docs/notes/`) |

## Testing

```bash
pip install -r requirements-dev.txt
```

```bash
pytest
```

- `pytest` runs the quick suite, about 5 minutes, in parallel. GitHub runs it on every pull request and every push to
  `main`.
- `pytest -m slow` (real data) and `pytest -m sweep` (the crash inventory) run nightly on GitHub.
- `pytest -m release` checks that the generated files are current, before a release.
- No display is needed. Details: [`docs/TESTING.md`](docs/TESTING.md).

## Where things are

| | |
|---|---|
| [`docs/PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md) | What the program is for |
| [`docs/ACCOMPLISHMENTS.md`](docs/ACCOMPLISHMENTS.md) | What has been built, by area |
| [`docs/SCOPE.md`](docs/SCOPE.md), [`docs/FEATURE_REQUESTS.md`](docs/FEATURE_REQUESTS.md) | The plan and the requests |
| [`docs/manual/`](docs/manual/) | The user manual |
| [`docs/SCRIPTING.md`](docs/SCRIPTING.md) | Reducing data from Python |
| [`docs/PHYSICS_ISSUES.md`](docs/PHYSICS_ISSUES.md), [`docs/physics_notes.md`](docs/physics_notes.md) | Physics issues and invariants |
| [`docs/studies/`](docs/studies/) | The studies behind the methods |
| [GitHub issues labelled `task`](https://github.com/Dave-J-W/LSS_Reader2/issues?q=is%3Aissue+label%3Atask) | The work list |
| [`AGENTS.md`](AGENTS.md) | How work is done here, for contributors and coding agents |

## Licence

MIT ([`LICENSE`](LICENSE)), © 2021 NSF's ChemMatCARS.
