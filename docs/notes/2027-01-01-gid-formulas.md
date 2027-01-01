# GID's own formulas in the derivation (2027-01-01, #960 item 5)

## The request

#960 item 5, "GID's map and distance calibration": the mathematics of GID's own steps (`chains.EXPERIMENTS['GID']`:
Frame scale, Background in counts, Per-frame weights, Pinhole map, Cuts and rods, Raw data view), with the distance
calibration where it sets the map, each tied to its numbers. The owner's words for #960: "auto-generated latex and
other provenance metadata that fully explain the mathematical operations performed on the data". Nothing here changes
a number: the formulas are written down, and no reduction changes. The pattern is the first wave's
(`docs/notes/2027-01-01-experiment-formulas.md`).

## How it is built

- **Written in steps.** `derivation.PARTLY` holds an experiment being written, step by step: the steps that have
  their formulas so far. The others keep "formula to come". `tests/test_derivation.py` keeps `MATH` to `DONE`'s steps
  and these. The first commit wrote the map's steps and the Raw data view; the second the cuts and rods, and GID
  moved to `DONE` (`PARTLY` is empty again).
- **Every recorded call.** The layout's export records three recipes for a map: the map's, its Qxy cut with the peaks
  fitted, and its rod, each the map's call with its `gid_cut`. `Context.calls` holds all of them (`calls_of`); the
  map's steps read the first, `call_of`'s.
- **The recipe's map call.** `CALLS['Experiment.gid']` is `('gid',)`. Its `params` are read, never executed: a
  GIDParams' text through `lss_core.live.value`, or a dict of settings on GIDParams' defaults, as `Experiment.gid` takes
  one. The record's `pre` says the frame scale. Where no recipe is recorded, the defaults are written, and the map's
  `why` says so.
- **`Math.refs`.** The map cites Cowan's *Statistical Data Analysis* (ch. 6, maximum likelihood), which
  `docs/physics_notes.md` already cites for ΣN/ΣW: the cells are a Poisson rate's estimate, and the joins'
  factors are likelihood roots with errors from the curvature.

## The map (`Experiment.gid`; `lss_core.gid`, `lss_core.pinhole`)

- **Frame scale:** s_k = 1 or g_k per monitor, A(n_k) g_k with the absorbers out, A(n_k) π_k per photon. The frame's
  counts are not divided. n_k = M_k / s_k, the record row's n, enters the weights only.
- **Background in counts:** Ñ = max(N, 0) and V = Ñ without a background. With one, Ñ = N − κB and V = N + κ²σ_B² on
  the pixels counted (not clipped), with κ = f M / (A(n) g).
- **Per-frame weights:** W = n_k A_k(2θ_c) P(2θ, β) on the rows used and the usable columns. 2θ_c is the column's
  2θ through the pinhole at D_p. A_k is the footprint's fraction inside the strip of rays through S4 and the pixel.
  P = 1 − (sin 2θ cos β)². (2θ, β) come from IMG_COO_CONV's exact transform, written out.
- **Pinhole map:** the response R ('fit': 20 alternations of one factor per column; 'beam': one light R(x) along the
  beam axis, for the set or per level; 'physical': a Gaussian beam's light fitted by a Poisson χ²; 'none'). Then the
  scans' factors (the binomial likelihood's root over the shared 2θ bins, rows summed) and the cells ΣÑ, ΣW, ΣV. The
  levels' factors are the same likelihood over the β bins of the overlap, each the equal-weight mean of its common
  cells. I = M̄ Σ_ℓ ΣÑ / Σ_ℓ (ΣW/λ_ℓ), moved to the bins' centres. σ² = counting² + one count (where ΣV < 3.5) + the
  joins' part. D_p is the header's, typed, or calibrated.
- **Raw data view:** one frame over its divisor, times its gain and A(n), on its pixels' corners' exact 2θ and β. It
  is written with the map, but it is no step of the map, so it shows as not applied there.

**Checked on NX (measured):**

- **The map (I71).** NX 11 + 12 is two Qz levels with one scan each; the absorbers are out, A(12) = 99.7. The map
  was rebuilt from its frames' pixels, once with 'fit' at the header's 271 mm and once with 'beam' (one light for the
  set) at a typed 265.9 mm:
  - the angles agree to 1e-13 rad (measured equal), and the footprint fraction agrees with its clip form to 1e-12
    (measured 1.1e-16);
  - the response re-fitted by the written alternation is the map's, and so are the cells (measured equal);
  - the map and its σ at the recorded λ agree to 1e-12 of their terms (measured 4.7e-16 and 4.4e-16).
- **The joins (I72).** NX's level join, 1.0864 ± 0.0136 with 'fit' at the header: the score at λ̂ is 2e-17 of its
  terms, and σ_λ is the curvature's (measured equal). A synthetic level of two scans, the second at 0.8 of the
  first's scale (seed 1): the score, σ_f, the weights and the scans' part of a cell's error agree to 1e-12. The
  factor is 1.15 to 1.35, around the truth of 1.25.
- **The scale and the background (I73).** NX 11 + 12 with scan 12's frames 0 and 1 as the background at f = 0.5:
  s = A g and n = M / s to 1e-12; the cells to 6.9e-16 and the map to 1.5e-15 of their terms. Per monitor and per
  photon were read, not measured.
- **The Raw data view (I74).** NX scan 11, frames 0 and 20: the image and the corners' angles, measured equal.

## The cuts and rods (`GIDResult.cut`, `fit_cut`, `cut_distance_errors`; `gid.products`, `cut_map`)

- **The Q map:** each cell at Q_xy = k0 √(cos²α_t + cos²β − 2 cos α_t cos β cos 2θ) and Q_z = k0 (sin α_t + sin β),
  α_t the first frame's true incidence. The grid is the first row's Q_xy inside the last row's range and the rows'
  Q_z; with relax it is the largest rectangle, filled with 1e-10. The map, its σ and σ's parts are interpolated
  linearly in the Delaunay triangles of the cells' Q (scipy's griddata): σ is regridded, not the variance.
- **A cut:** a Qz band summed along Qxy ('Q H'), or a Qxy band along Qz ('Q V'), from the first row at or above the
  band's start up to, not including, the last at or below its end (the window's arithmetic). σ² = Σ c² + (Σ j)² +
  φ²: the join part adds linearly, and one count φ is added once where the band's counting variance is below 3.5.
- **Its peaks:** the Line cuts' weighted least squares, the errors the covariance's own, not scaled by √(χ²/ν).
  Along Q_xy, a centre also takes the calibrated distance's σ: |∂Q_xy/∂2θ| |∂2θ/∂D_p| σ_D at the band's middle β,
  where ∂2θ/∂D_p is each bin's W-weighted central difference (± 0.5 mm). It is added to the fit's in quadrature. A
  header or typed distance gives none.

**Checked on NX (measured):**

- **The cuts (I75).** NX 11 + 12, 'fit' at the header. The grid agrees to 1e-12 (measured 2e-15). The regridding
  agrees to 1e-11 of the neighbouring cells' size (measured 1.2e-12): the nodes' Q, about 1 Å⁻¹, are some 500 times
  the triangles' size, and their barycentric coordinates keep that rounding. On an edge, scipy may take the
  neighbouring triangle. A Qz band of 200 rows, a band of one row, and a Qxy band of 10 columns: the sums and σ were
  measured equal.
- **The fits (I76).** NX scan 11's map: a Gaussian on a line through its Qxy peak at 1.467 Å⁻¹ (χ²/ν 15). Its errors
  are √ of the diagonal of (Jᵀ S⁻² J)⁻¹ to 1e-12; scaled they would be √15 ≈ 3.9 times larger. Each bin's ∂2θ/∂D_p
  agrees to 1e-10 of itself (measured 8e-12: a difference of two angles 1e-5 rad apart keeps their rounding). A
  centre's distance σ at σ_D = 1.2 mm was measured equal. With the header's distance there is none.

## The distance calibration (`gid.set_distance`, `calibrate_level`; `pinhole.calibrate_distance`)

It sets the map with distance 'calibrate' (the default since #483) and no distance typed; it is written in the
Pinhole map step, where D_p is set.

- **What is minimised:** χ²_ν(D) = Σ_k (c_k − c̄)² / σ_k² / (K − 1), the single frames' fitted centres about their
  weighted mean, on a grid of D from 0.90 to 1.06 × the header's, 1 mm apart. D̂ is the vertex of the least-squares
  parabola through the five grid points about the least. Where no parabola opens upwards inside them, the least grid
  point is taken, with σ 1 mm.
- **Each frame's centre:** a Gaussian on a line through its usable columns at D, each at its own mean 2θ over the rows
  of β −0.1° to 2°. y is the counts over M n_r L, where L is the light the column received: the level's own response
  'beam' at the header's distance, fitted again at D̂ where that lies more than 0.5 mm away, and the level
  calibrated once more. Columns lit below 0.05 are left out, and so are frames whose fit is implausible.
- **The errors, and two misfit scalings (both the code's):**
  - each frame's centre error is the covariance's times √(χ²/ν) of its own fit, up or down (#799:
    `scale_by_misfit`, kept "until an independent statistics review decides");
  - σ_D = √(χ²_ν,min / (b₂ (K − 1))) is where the χ², scaled to 1 per dof at the least, rises by 1, that is the
    plain Δχ² = 1 error times √χ²_ν,min.

  The owner ruled √(χ²/dof) scaling out of the peak fits (#739). The calibration keeps both, and the derivation
  writes them. Whether it should keep them is the owner's to decide.
- **The set:** the first Qz level that calibrates reliably (K ≥ 5, χ²_ν ≤ 25, drift ≤ 0.01°/°, D̂ inside the range,
  σ < 5 mm), on the frames as measured (a background left out). The header's distance is used where no level does.
  #937's two options change the monitor (per Monc) and the peak's scale (per monitor alone).

**Checked on a synthetic set with a known distance (I77, measured).** One level of 11 frames over Det_Th 14.6–16.4°,
drawn at 271 mm under NX's beam, with the header saying 276 mm (seed 1):

- the map is made at the calibration's distance: its bins are p/D̂ wide, to 1e-12;
- the vertex agrees to 1e-14 and σ_D to 5e-13; the least grid point's χ²_ν and centre are the single frames' (equal);
- each kept frame's centre is the fit of the written (x, y, e), measured equal. Its error is the covariance's times
  √(χ²/ν) of its fit, to 2.4e-12; curve_fit's Jacobian at its last step differs from the model's at the reported θ;
- the distance found is 271.44 ± 0.42 mm, 1.0σ from the truth, and the header is ten σ off.

The light had to be fitted again once: the first calibration, with the header's light, gave 271.49 mm. The response
'physical' (and 'physical+fit') is written from the code and not tied to numbers here.

**Where the code differs from its words (read):**

- `pinhole`'s module docstring writes W = M · A(2θ_c) · P(2θ_c, β_r) · R(c) and σ = √ΣN/ΣW on one 2θ grid. The code
  takes P at each pixel's exact (2θ, β). R is per column only for 'fit'; 'beam' takes R at each frame's column's
  point on the beam axis. The cells are (2θ, β); σ takes ΣV with a background, one count and the joins' part.
- `join_levels`' docstring says a level's factor is "the weighted mean of their ratios". That is the 'ivw'
  estimator. The default since P46, 'ml', is the binomial likelihood's root (`level_factor_ml`).
- `gid.py`'s comment over `NORMALISE` says per photon's monitor dark rate "is not subtracted". Since #936 it is,
  at the scan's Monc rate, where `photons_dark` is on (the default; `frame_parts`).
- GIDParams' docstring puts `hard_slit_offset_mm` in the area correction. The pinhole map's footprint fraction does
  not use it (S4 at D_s − D_p, one pixel at D_s). Only the legacy patch's `cal_area` does.
- `strongest_peak`'s docstring finds the calibration's peak in "the frames' counts per monitor". The code weighs each
  frame by M / s, the frame's scale in. Only #937's `distance_peak_per_monitor` makes it per monitor alone.
- `calibrate_distance`'s docstring says "the vertex of a parabola through the χ² minimum". The parabola is fitted to
  χ²/dof, whose dof changes along the grid with the frames kept.
- `level_map`'s docstring says "I is per monitor count times the level's mean monitor". With a frame scale s ≠ 1 it
  is the counts times s per monitor count, times M̄.

**Found (read):**

- The map's counting variance is the counts as read, V = N: the flat field applied (FF × round(stored/q) with the
  exact flat field). The chain's pixel errors (camserver's, FF √n and the roundings) are computed for GID's frames,
  but the pinhole map does not read them; only the background image's σ_B does. For a pixel of flat field FF, the
  variance of FF·n is FF²·n, not FF·n. This is noted here, not changed.
- The layout's Raw data page lists its frames at the header's distance (`gid_views` without params), whatever
  distance the map was made at.
- A cut's grid takes its Q_xy from the map's first row. The cells' own Q_xy move with β along each 2θ bin, so a node
  sits between cells, and its value is interpolated. Only the first row's nodes are cells.
- The record holds the distance mode, not the calibrated distance. Its value is in the result's
  `info['join']['distance']`, so the derivation writes D̂_p as a symbol.
