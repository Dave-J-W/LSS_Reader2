# The experiments' own formulas in the derivation (2027-01-01, #960 item 5)

## The request

#960 item 5: "One experiment at a time, each with a test tying its formula to its numbers." The first wave is four
experiments, in this order: Line cuts, GIXOS and the diffuse track, GISAXS, Reflectivity. The owner's words for
#960: "auto-generated latex and other provenance metadata that fully explain the mathematical operations performed on
the data". Nothing here changes a number: the formulas are written down, and no reduction changes.

## How it is built

- **Registered as the chains' steps are.** Each step is keyed (experiment, step name) in `lss_core.derivation.MATH`
  and is a function of a `Context`. `_own` uses it, and the experiments not written yet (`DONE` lists those that
  are) keep "formula to come".
- **`Context` carries what the steps need:**
  - the recipe's call that made the result (`call_of`: the first of `Provenance.recipe`'s calls whose method makes
    the reduction). Its arguments are read by name (`_arg`), the method's default standing in for one left out;
  - the background part's factor and rows;
  - the error model's name and terms.

  Where a value is not recorded (a script's own result has no recipe), the formula stays general and its `why`
  says so.
- **A record of parts** (the frames and their background, #961 row 4) now has the experiment's own steps once,
  after both parts, where they act on what both chains gave. Before, the frames' part and the whole each had them.
  `tests/test_derivation.py`'s background-part test was changed for this (an "as coded" test, changed on purpose).
- **`Math.refs`** names a formula's source, only where the formula is that source's: Bevington and Robinson for
  the least squares and its error matrix. The LaTeX prints it as "Source:". The derivation's JSON is version 2.

## Line cuts (`Experiment.cut`)

- **Background subtracted:** B is the mean of the Background frames' counts, each over its n. The counts form
  (budget model, no clip) takes f B off each frame, N_k/n_k − f B, or off the frames' sum, ΣN/Σn − f B. For the
  sum, B's counting variance enters at f² Σn²/(Σn)² (`CountSum.result`). B's monitor amplitudes enter at −f. The
  per-pixel form (the legacy model, the legacy mean, ignore negative) takes f B off each normalised frame and then
  clips.
- **Sum All:** Σ N / Σ n (the counts form). With `sum_mode='mean'`, the normalised frames' mean. In the per-pixel
  form, the normalised frames weighted by their n. With reject, the frames Poisson can explain, pixel by pixel.
- **Cut:** the band's pixels summed, both ends included (their int, clipped to the detector). A Q cut's band comes
  from the Q range through the frame's geometry. The x axis is written for each direction and axis. In the budget
  model, σ² is the counting part plus each frame's monitor amplitudes, summed over the band and then squared.
- **Peak fits:** χ² weighted by s_i (the cut's σ where positive, else the median of the positive ones) is
  minimised. The errors are √diag((Jᵀ S⁻² J)⁻¹), never scaled by √(χ²/ν). The area's error is
  |A| √((σ_h/h)² + (σ_w/w)²).

**Checked on NX (measured):**

- **A cut with its background (I61).** NX scan 6, 'Pix V' over columns 40–52, frames 0, 3 and 5, with frames 1 and
  2 as the background at f = 0.7. A point times n is its band's counts less f n times B's, per frame and summed.
  Its σ is the three steps' error formulas. Both agree to 1e-12 of the size of their terms (measured 4e-16).
- **A peak fit (I62).** A Gaussian on a linear background through scan 6's specular spot (χ²/ν 3.2e3). The errors
  are the covariance's own, to 1e-12 (measured 1e-15); scaled by √(χ²/ν) they would be 57 times larger.

**Where the code differs from its words (read):**

- The area's error leaves out the covariance of h and w. The peaks module's docstring says "errors from the fit's
  covariance"; the area's error takes only the two diagonal terms, in quadrature.
- A point whose σ is 0 or not finite is weighted by the median of the positive σ's, not left out
  (`peaks.noise_sigma`). A cut point with no counts has σ 0 with the flat field as stored, so it counts in the fit
  at a typical point's weight.

## GIXOS and the diffuse track (`Experiment.gioxs`, `gioxs_frame`, `diffuse_track`)

Each reduction takes its own steps. The profiles take the first three. The Raw data's frame takes the mean alone
(every frame in one group, the whole frame). The track takes the last: each frame's cut, with the background, summed.

- **Mean frame of each group:** the equal-weight mean of the frames over their n, (1/m) Σ N_k/n_k. In the budget
  model each frame's monitor amplitude is kept apart, at 1/m.
- **Qz profile of the band:** the band's columns summed on every row, both ends included (their int). The default
  band is the direct beam's column ± 4. Qz comes from the first frame's geometry, with D the header's S2D_Dist.
- **Background and neighbours:** the background's profile (B, taken at factor 1) is taken off row by row, then
  avepoint rows are averaged. σ² is the counting parts over |G|², plus each frame's and each background frame's
  amplitudes averaged over G, then squared (#448's exact errors).
- **Diffuse track:** y_k is frame k's cut (Line cuts: that frame alone, the background off it) summed over its
  points. Each key's monitor amplitudes are summed linearly over the points. σ_frame leaves out s, the part the one
  background gives every frame. The times are the middle of each exposure on the clock, or the counting time
  accumulated.

**Checked on NX (measured):**

- **A GIXOS profile (I63).** NX scan 6: frames 0, 3, 5, 7 and 8 in groups of 3, columns 40–52, frames 1 and 2 as
  the background. Each point and its Qz and σ are the formulas, with avepoint 1 and 3, to 1e-12 of the terms' size
  (measured 2.5e-15). The Raw data's frame is the mean of the counts over n (measured: equal).
- **A diffuse track (I64).** Frames 0, 3 and 5, with the background at f = 0.7. Each frame's y times n is its
  band's counts less f n times B's. Its σ_frame, the shared s and σ are the formulas, to 1e-12 (measured 3e-16).

**Found (read and measured):**

- The background's profile is taken off through a cubic interpolation at its own rows (`gioxs.subtract`), since
  both profiles have the same Qz. In value this is the identity to rounding, but the rounding spreads between rows:
  an empty row reads about 1e-20, not 0. In σ the interpolation is exactly the identity. The test counts the
  background profile's largest value in a point's size for this reason.
- GIXOS's groups are equal-weight means of the normalised frames. Line cuts and GISAXS sum frames as Σ N / Σ n.
  The chain's words say so ("Σ / n", n the frames); the two differ where the frames' n differ.

## GISAXS (`Experiment.gisaxs_frame`, `gisaxs`, `gisaxs_cut`, `gisaxs_track`)

Each result takes its own steps. The frame takes the frames summed alone. The map takes the q map, and a cut where
its recipe is a cut's. The track takes each frame alone, that frame's map, its band and the track.

- **Frames summed:** Σ N / Σ n less f B. B's counting variance enters at f² Σn²/(Σn)². One frame is N/n − f B. The
  legacy model and ignore negative normalise pixel by pixel and weight by n. The raw counts are the frames' mean as
  read, with no background. There is no monitor term: the map carries the counting part only.
- **q map:** each pixel's (Qxy, Qz) from its β and 2θ, at the first frame's geometry (each frame's own in a track).
  The grid is n_xy Qxy bins and the rows' Qz. A cell is Σ_p W_cp D_p, W the barycentric coordinates of its Delaunay
  triangle, and 1e-10 outside the data. The map's own σ is Σ_p W_cp σ_p.
- **Cuts:** a band's cells summed, both ends included. σ² = Σ_p a_xp² σ_p², with a_xp = Σ_band W_cp.
- **Track:** y = Σ_x I_x, its centroid Σ x I / y, both errors through a, and s, the background's part, kept apart.

**Checked on NX (measured):**

- **The frame (I65).** NX scan 6, frames 0, 3 and 5 summed, with frames 1 and 2 as the background at f = 0.7. D and
  σ are the formulas, pixel by pixel, to 1e-12 of the terms' size (measured 4e-16).
- **The map (I66).** The grid is exact. The cells and their σ are W's regridding, to 1e-12 of the corners' size
  (measured 2e-16). W's rows sum to 1, and W reproduces each cell's own Qxy and Qz from the pixels' formulas (to
  1.5e-13 of the largest |Q|).
- **The cuts and the track (I67).** A qy and a qz cut, and a track of frames 0 and 3 checked against each frame's
  map made alone, agree to 1e-12 (measured 2e-16).

**Found (read and measured):**

- The map's own σ per cell, Σ_p W_cp σ_p, is the pixels' σ regridded as the values are (the window's). It is not
  the cell's standard deviation, √Σ_p W_cp² σ_p², which is smaller wherever a cell's weights are split. The module
  says so; the cuts and the track take the exact form.
- The module says W @ values is scipy's griddata "to rounding (1e-12)". That holds relative to the size of the
  triangle's corners (measured 2e-16), not the cell's own value. On 3 cells of 131,614 the value is rounding noise
  (about 1e-15) in both, and the two differ by half of it: on an edge, griddata and W may take the neighbouring
  triangle.
- GISAXS's errors carry no monitor term, unlike the line cuts' and GIXOS's (0.04 % of each frame's sum in the budget
  model). A track's σ_frame therefore lacks u_M y_k. The module and the chain's words say so; it is a choice to
  note, not a mismatch.

## Reflectivity (`Experiment.reflectivity`)

- **ROI boxes:** r = (S − (B1 + B2)/2) / M. S is the signal box's counts, about the spot found (the centroid of the
  5 × 5 box about the brightest pixel within ± 3 of the beam pixel). B1 and B2 are the same boxes beside it, at
  columns ∓ Δ (above and below for 'V'). Each box's kept pixels are scaled by n / m. In the budget model,
  σ² = s² (c_S² + (c_B1² + c_B2²)/4) + (u_M r)² + (X r)², with one count more per box where the background is
  dark.
- **Absorbers out:** each scan's rows × A(n_s) at its #A and energy, and the foils' steps moved into those units.
- **Patch:** the joint fit, the stitched output, the foil prior and the between-scan term. At each join, δ and a
  polynomial in ln(R/R_F) maximise the quasi-Poisson likelihood Σ (y ln μ − μ)/κ, κ = σ²/max(|y|, σ) (the score
  solved by Gauss–Newton). δ's error is the covariance's, or the bootstrap's spread, times max(1, √(χ²/ν)). The
  foils' prior is combined with the fitted steps; φ_m = Σ δ_j^post; each point is scaled by e^φ; coincident points
  are averaged. The error column is √(σ_meas² + y² (W Σ_φ Wᵀ)_ii). The legacy patch is described in words only.
- **R and R/R_F:** R = y / ν, ν the highest point below Qc, sorted by Qz. R/R_F = R / R_F(Qz + Qoff), citing Als-Nielsen
  and McMorrow for R_F.

**Checked on NX (measured):**

- **The boxes (I68).** NX scans 6–9, all 96 frames. Each row, over A(n_s) and times M, is S − (B1 + B2)/2 from the
  frame's counts, with the formula's box geometry. Its σ is the budget formula with the default model's s and X.
  Both agree to 1e-12 (measured 4e-16).
- **The joins (I69).** At each join's fitted θ the quasi-likelihood's score is zero (the Gauss–Newton step left is
  1.5e-12 of each parameter's error). δ's counting error is √[(Jᵀ V⁻¹ J)⁻¹]_δδ, and χ² is Pearson's. The error used
  is that times max(1, √(χ²/ν)): one join has χ²/ν 1.17 and is inflated. With the prior and the between-scan term
  off, φ is the joins' δ summed.
- **R and R/R_F (I70).** The stitched curve, R, σ_R and R/R_F with Qoff 0.0003 agree to 1e-12 (measured 3e-16).

**Where the code differs from its words (measured where said):**

- **The boxes are the slit's size.** The reflectivity module says "a signal box of (slit − 2) pixels per side", and
  PHYSICS_ISSUES P12 says the ROI is "2 pixels smaller per dimension than typed". The code sums 2⌊(s − 1)/2⌋ + 1
  pixels: s for an odd slit, s − 1 for an even one. `sumROI` does take 2 off, but its half width is then rounded
  up. Measured: for the default slit (21, 11), `roiParts['boxes']` are 11 rows × 21 columns (frame 10 of scan 9,
  whose outer ring holds about 5 % of the signal box). The test's boxes of that size reproduce every NX row. P12
  may mean the box `setROI` outlines (s + 2 for an odd slit); that is not the slit given.
- **The background offset is 9.5 % short.** The module says the boxes are "offset by bg_offset degrees converted
  to pixels at the sample–detector distance". The code's offset is that times (s_x − 2)/s_x, 19/21 at the default
  slit: `frame_row` divides by s_x and `sumROI` multiplies by s_x − 2. Measured the same way.
- **"Normalised to 1 below Qc."** The code divides by the highest point below Qc, so that point is 1 and the
  others are below 1, and only where the curve's first point lies below Qc. The normalisation's own error is not
  carried (it is multiplied by 0 in `finish`). The covariance sidecar keeps its relative error as a free scale.
- **The patch's errors are scaled by √(χ²/ν) where that is above 1.** This is patching's inflate-only rule
  (hand-off §3.2), in both the sandwich and the bootstrap errors, and `patching`'s docstring says so. It is not the
  peak fits' rule: #739 (the owner, 2026-12-18) removed the scaling from `FitOptions` and the peak fits. The
  derivation writes the code's rule. Whether the patch should keep it is the owner's to decide.
- **The patch's R_F** is at patching's Qc (0.0217) with no Qoff, whatever the reduction's Qc and Qoff
  (`output_curve` says so).
