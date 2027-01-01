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
