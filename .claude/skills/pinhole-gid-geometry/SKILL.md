---
name: pinhole-gid-geometry
description: Use when working on LSS_Reader2's pinhole GID maps - the S4-detector distance and its calibration from single frames, a calibrated distance that comes out short with a small error, a peak that drifts with Det_Th, the column responses 'fit', 'beam' and 'physical', the light a narrow beam puts on the footprint, where a column looks on the beam axis, the error of a sum of GID map cells, or a synthetic GID set with a known distance or beam (tests/synthetic/gid_pinhole.py).
---

# Pinhole GID geometry

## Overview

The S4 slit, 271 mm before the detector on NX, acts as a pinhole. So each detector column sees **its own
point of the footprint**, at **its own 2θ**, and both move with Det_Th. Most GID surprises come from forgetting
one of these. Start with the figures (`docs/figures/pinhole/README.md`, cases 1–11); every number in them is
the reader's own.

## Definitions

| term | meaning (NX school values) | code |
|---|---|---|
| D_s, D_p | sample→detector 551 mm; S4→detector 271 mm (4th number of `#B1`) | `FrameGeometry.d_sample`, `.d_pinhole` |
| c0, r0 | direct-beam column 47, row 53 | `FrameGeometry.c0`, `.r0` |
| usable columns | S5 passes them and they see the footprint through all of S4 (28–100 at Det_Th 16°) | `frame_columns` |
| Qz level | the frames of one arm height (β0); a map joins levels by one factor each | `gid.pinhole_frames`, `join_levels` |
| source position x | the point on the beam axis (mm) a column sees through S4 | `source_positions` |
| response | per-column light model: 'fit' one factor per column; 'beam' one profile R(x) on the beam axis (default since #483); 'physical' a Gaussian beam; 'none' | `level_map(response=)` |
| light | R(x) at each (frame, column)'s x: what the beam put there | `level_light` |

## Formulas

- **2θ of column c:** 2θ_c = Det_Th + atan((c − c0)·p / D_p), p = 0.172 mm (`column_two_theta`; the exact
  per-pixel transform is `pixel_angles`, IMG_COO_CONV, checked against `ray_geometry`).
- **A wrong distance** stretches every offset from c0 by D_true / D_assumed. A fixed peak then drifts with Det_Th,
  by about 1 − D_true / D_assumed degrees per degree. If D_assumed is too short, columns above c0 read too high.
  Worked number: column 90 on NX (43 px = 7.396 mm from c0) reads 66 m° higher at 260 mm than at 271 mm.
- **The calibration** (`calibrate_distance`) fits the peak in every frame that holds it (`single_frame_peaks`).
  It scans D from 0.90 to 1.06 × the header in 1 mm steps and takes the vertex of the χ²/dof parabola. The ±
  is where χ², scaled to 1 per dof, rises by 1. It is reliable if χ²/dof ≤ 25, |drift| ≤ 0.01 °/°, the vertex
  is inside the range and the error < 5 mm.

## Diagnosing a calibrated distance

1. **Divide the light out before believing it.** Run `ph.calibrate_distance(level)` (the frames as they are)
   against `gid.calibrate_level(level, params)` (the light divided out). The light is fitted on `params`'
   row_min..row_max; the peaks use the rows of β −0.1° to 2°. The light is refitted at the calibrated distance
   only when the result is reliable and more than `gid.REFIT_LIGHT_MM` (0.5 mm) from the header. A narrow beam
   slopes its light across a peak's few columns, and Det_Th changes that slope. The frames then agree at a
   wrong distance, with a small error: 3 mm short on `NX_BEAM` (case 11).
2. **Calibrate each peak and level on its own** (`peak_deg=`). A real header error gives one distance for all of
   them.
3. **Check the range.** A true distance outside 0.90–1.06 × the header can't be found.
4. **What the patch used** is in `result.info['join']['distance']`: source, level, light, tried. In the
   window it is `self.gidJoinInfo['distance']`: the Levels label shows the distance, and its tooltip the level,
   frames, χ²/dof, light and the levels tried (`MainWindow.gidWorksheetResults`).

## Code map

| what | where |
|---|---|
| the set's distance (the default since #483) | `gid.patch_distance` → `set_distance` → `calibrate_level` |
| the worksheet's Fit (same path) | `gid.calibrate_frames`; `MainWindow.gidFitPinholeDistance` |
| the window's patch | `MainWindow.pilGIDpatchData` → `gidbackground.GidPatchJob` or `gid.pinhole_patch` |
| settings from before #483 | `gid.BEFORE_483` = {'response': 'fit', 'distance': 'header'}, injected by `live.py` and the workbook restore |
| a sum of map cells' σ | whole-map profiles: `r.products('Angles')['h']`/`['v']`; a cut: `r.cut(...)`; any block: `gid.summed_error(err[blk], parts=tuple(p[blk] for p in gid.error_parts(r.info['join'], r.data.shape)), axis=...)` (cut the parts like `err`), or `gid.cut_parts`; the budget: `error_budget.gid(r)` |
| figures | `tests/tools/pinhole_figures.py` (cases 1–8), `pinhole_figures_distance.py` (9–11) |
| the #483 study, its tests | `tests/tools/gid_defaults_483.py`, `docs/studies/gid_defaults_483/`; `tests/test_gid_defaults_483.py` |
| the survey (private sets) | `tests/tools/gid_method_survey.py`; `docs/studies/gid_method_survey` |

## Synthetic sets with a known truth

```python
import sys; sys.path.insert(0, 'tests')                      # run from the repository root
from synthetic import gid_pinhole as gp
from lss_core import gid as gm, pinhole as ph
from lss_core.experiment import Experiment
spec, truth = gp.make_set(root, levels=1, points=41, seed=1, header_dp=276.0, beam=gp.NX_BEAM)
frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
level = gm.pinhole_frames(frames, gm.GIDParams.for_detector((487, 195)))[0]
```

Frames are always drawn at `gp.DP` = 271 mm; `header_dp` only changes `#B1`.
`beam=None` gives uniform light, the control. `truth.binned_map(r.x, r.y)` is the truth binned as the reader
bins it. The beam's light uses the generator's own mapping (`beam_axis_points`); keep it independent of the
reader's `source_positions`.

## Traps (each one met)

| symptom | cause | instead |
|---|---|---|
| calibrated about 3 mm short, error 0.2–0.4 mm | a narrow beam's light pulls each frame's peak | `calibrate_level`, which divides the light out |
| a code change does not change the patch's distance | a source edit needs a reload first; then `gid._DISTANCE_CACHE` is keyed on the data and settings, not the code | a new process; or `importlib.reload`, then `gid._DISTANCE_CACHE.clear()`; or call `calibrate_level` directly |
| χ²/dof huge, nothing calibrates | `seed=None` writes expected counts: no scatter for χ² | Poisson seeds, about 10 per condition |
| a profile's pull SD of 0.67 when nothing is wrong | the cells' σ in quadrature adds one count per faint cell (#448) | `summed_error` with `error_parts`: pull SD about 1.0 |
| 'fit' distorts the map under a narrow beam | a factor per column can't follow light that moves across the columns | 'beam' |
| peak against single frames looks perfect for 'beam' | frames divided by the light share 'beam''s R(x), and so does the default calibrated distance | also compare the frames as they are (the survey's `single_centre_raw`), both maps at one distance, the frames-agree χ²/dof (`consistency_chi2`), and a truth control (`NX_BEAM` against `beam=None`) |
| Fit and the patch give different distances | they share one path and one cache (`calibrate_frames` is `patch_distance`), so the selection or settings differ, or the Fit label is stale | press Fit again. The key holds the rows, qz_decimals, normalise/absfac, footprint and arm correction, not the response or the distance mode. A reliable Fit fills the distance box, and the patch then says "as typed"; Defaults zeroes the box but leaves the Fit label |
| a remade old recipe changes its map | recipes before 2026-12-06 meant 'fit' and the header, before 2026-12-07 each level's own light | `BEFORE_483` and `BEFORE_500` are injected; the window's recipe names all three settings |
| a level's light R(x) differs in shape from another's, the join depends on the stretch it is matched over | a short level (a scan that stopped early: NX's 12 has 4 frames) cannot tell its light from its scattering | one light for the set (`beam_levels` 'shared', the default since #500); draw such a set with `make_set(stopped=gp.NX_STOPPED)` |
| a synthetic study called "as NX 11 + 12" | NX's level 2 is 4 frames over 0.3°, not 41 over 4° | `stopped=gp.NX_STOPPED` for NX's layout |

## Expected numbers (public NX 11 + 12, a regression check)

- **Header and calibration:** header 271 mm; calibrated on the low Qz level, 265.9 ± 1.2 mm. Dividing the light
  out moves it by 0.1 mm.
- **Single frames of scan 11's peak at 16.63°:** χ²/dof 3.69 at the header, 1.41 at the calibrated distance.
- **Join (middle / low Qz):** 1.0864 ± 0.0136 with 'fit' and the header; 1.1569 ± 0.0146 at the defaults,
  one light for the set (#500). With each level's own light it reads 1.2038 ± 0.0151 (1.1623 before #489).
  NX's scan 12 stopped after 4 of its 41 frames (Det_Th 14.0–14.3°): too few for a level's own light.
- **Synthetic** (the recipe above: header 276 mm, `NX_BEAM`, seed 1): the frames as they are give 267.7 ±
  0.3 mm, with the light divided out 270.9 ± 0.3 mm.
- **The calibration's error is honest:** its pull SD is 0.67–1.14 over 30 sets per condition (#490). Ten
  sets read 1.49 in one condition: judge a pull SD on 30 sets or more.
- **Cells on their bins' centres (#501):** a cell's ΣN/ΣW is the intensity at its pixels' mean 2θ, which sits
  about 0.07 bin (median on NX) off the bin's centre. `join_levels` moves each interior cell to the centre
  from its neighbours (`info['two_theta_offset']`); the first and last bins keep theirs. Before this, a rod's
  centre read about 0.0023° low at the exact distance (within 2σ 0–18 % of sets; now 90–97 %,
  `centres_498_summary.csv`).
- **The distance's error in a centre (#498):** `gid.centre_distance_error(join_info, centre, ...)` gives
  |∂2θ/∂D|·σ_D from `info['two_theta_per_mm']`; `GIDResult.distance_error` and the window's Fit peaks on an
  H cut add it. Only for a calibrated distance (a typed or header one has no σ) and only in-plane.
- **Known limits:** the join of a level of 4 frames is about 1 % low with one light (−0.8 to −1.5 %; noise-free −0.8 to
  −1.0 %, inside its stated 1.2 %; `shared_light_500_summary.csv`). The workbook's Fits sheet keeps the fit's
  σ alone (#503).

## Related skills

- `synthetic-truth-calibration`: before a study trusts the generator.
- `fit-statistics-pitfalls`: χ² and interval traps.
- `known-truth-study` (paused with rule 12): the study layout.
