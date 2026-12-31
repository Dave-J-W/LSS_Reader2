# 2026-12-31: pre-reduction stage 6 item 4, every result's provenance (#938)

Item 4 of stage 6 ([#938](https://github.com/Dave-J-W/LSS_Reader2/issues/938), the chains as data) of the
pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)). The owner, 2026-12-31: "Every
result records the settings and the factors it was made with (per frame, spectrum or point). Exports and recipes carry
them, as Mantid's NormaliseToMonitor can return its normalisation factors."

## What changed
- **`lss_core.prereduce.Provenance`:** the resolved `PreReduction`, the kind of data, and a `Factors` row per frame,
  spectrum or point: scan, point, divisor, gain, per-photon factor, absorber setting and factor, a Vortex spectrum's
  real/live, and `n`, the counts per unit of the value (Mantid's normalisation factor). `describe()`, `to_dict()`
  (JSON, NaN as null), `save(name)` (`<name>.provenance.json`), `select`, `combined` (one kind: rows joined; several:
  parts).
- **Every reduction sets `result.provenance`:** Reflectivity, the cuts, GIOXS (and its Raw frame), GISAXS (frame and
  map), GID, the curves, Fluorescence, EXAFS (summed, fitted and merged), the burns and Dynamics (a part for the
  frames, one for the spectra). The factors come from what each reduction uses: `frame_factors` for a frame,
  `gid.frame_parts` (`frame_scale` split, its products unchanged) for a GID map, and for spectra, curves and EXAFS
  the numbers each loop works out (`_normalised` returns its rows).
- **Reshaped without a number moving:** `cut` has one exit, its per-pixel arithmetic moved into `_cut_pixels`;
  `exafs._divisor` gives the divisor and its gain apart; `GIDFrame` carries its `point`; the result dataclasses gain a
  `provenance` field left out of their repr and equality; `gisaxs.remap` names none, as it names no labels.
- **File › Export… writes `<stem>.provenance.json` beside each run on show** (`ExperimentWindow.provenance_beside`,
  each page's `export_provenance`). The data files are untouched, and a result's own `save` writes no sidecar, so
  the legacy fixtures and `test_cut_script.py`'s files cannot move. Recipes already carry the settings
  (`pre=PreReduction(...)` where their keywords cannot), and a remake works the factors out again.

## Choices made here
- **Per photon:** the factor goes in `photons` and the row's `gain` is 1, since Monc's counts per incident photon take
  its gain in (`flux.photon_factor`); the factor applied is gain × photons either way.
- **Reflectivity** applies no gain or per-photon factor (its patch takes each scan's level out): its rows say 1 and
  `gain_applied` is False, whatever the settings say.
- **A GID map's settings are its `params`'** where no `pre` is given (`gid.pre_of`): a script's default map is per
  monitor as collected, the absorbers in, whatever the background's keywords say.
- **Nothing applied, nothing recorded:** a Fluorescence call without a monitor and GISAXS's raw counts have rows with
  no divisor, A(n) 1 and no real/live, as their spectra and frames are.

## How it is known
- **Test:** `tests/test_provenance.py`; invariant I59 in `docs/physics_notes.md`. Measured: on NX scans 6-9 (gain 2.5
  set on a copy of the header, absorbers in) a cut's values times n are the cut over nothing with the absorbers in to
  2e-16, Reflectivity's rows to 4.6e-16; on the synthetic energy scan of `test_exafs.py`, Fluorescence's and EXAFS's
  window sums give back the raw window counts to 1e-12.
- **Cost, measured:** `frame_factors` takes 10 µs a frame (67 µs per photon) on NX, so a reduction's provenance adds
  under 0.1 s per 1000 frames.
- **Numbers that changed:** none; no `OUTPUT_DECISIONS` row.
