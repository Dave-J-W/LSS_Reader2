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
  and these. The first commit wrote the map's steps and the Raw data view.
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
- `level_map`'s docstring says "I is per monitor count times the level's mean monitor". With a frame scale s ≠ 1 it
  is the counts times s per monitor count, times M̄.

**Found (read):**

- The map's counting variance is the counts as read, V = N: the flat field applied (FF × round(stored/q) with the
  exact flat field). The chain's pixel errors (camserver's, FF √n and the roundings) are computed for GID's frames,
  but the pinhole map does not read them; only the background image's σ_B does. For a pixel of flat field FF, the
  variance of FF·n is FF²·n, not FF·n. This is noted here, not changed.
- The layout's Raw data page lists its frames at the header's distance (`gid_views` without params), whatever
  distance the map was made at.
- The record holds the distance mode, not the calibrated distance. Its value is in the result's
  `info['join']['distance']`, so the derivation writes D̂_p as a symbol.
