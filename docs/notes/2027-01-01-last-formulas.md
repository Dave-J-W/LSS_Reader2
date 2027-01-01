# The last three experiments' formulas, and GID's distance in the record (2027-01-01, #960 item 5, #969 item 24)

## The request

#960 item 5: the mathematics of each experiment's own steps, one experiment at a time, each tied to its numbers. After
seven experiments (Line cuts, GIXOS and the diffuse track, GISAXS, Reflectivity, GID, EXAFS, Fluorescence; the notes
`2027-01-01-experiment-formulas.md`, `-gid-formulas.md`, `-fluorescence-exafs-formulas.md`), this wave writes the last
three of `chains.EXPERIMENTS`: Alignment, Dynamics and burns, and the timeline. First it records one value the record
lacked, #969 item 24: GID's calibrated S4–detector distance. The owner's words for #960: "auto-generated latex and
other provenance metadata that fully explain the mathematical operations performed on the data". No number in any data
file changes: the formulas are written down, and no reduction changes.

## GID's distance in the record (#969 item 24)

- **`Provenance.results`** (new, the record's last field; `PROVENANCE_VERSION` 4): a dict of what the reduction found
  and then used, `{}` where it found nothing the record needs. A record of version 3 reads back with it empty.
  `to_dict` writes it and `from_dict` reads it by keyword, after `background_factor`.
- **A pinhole GID map** keeps `distance_mm`, `distance_error_mm` and `distance_source` (`gid.distance_results` of
  the map's `info['join']['distance']`, passed by `Experiment.gid` to `gid.provenance`): 'calibrated' with
  `set_distance`'s value and error; 'set' for a distance typed (or the worksheet's Fit), no error; 'header' for the
  frames' header value (None where the headers differ), no error. The legacy patch keeps none.
- **The derivation** (`Context.results`, from the record or its frames' part) writes D̂_p = value ± error in the
  Pinhole map's formula, D_p = D_p^hdr = value for the header's, and the value typed even where no recipe says it.
  The step's values show `D_p`. A record without it writes D̂_p as a symbol, as before, and says it was made before.

**Checked on the synthetic pinhole set (measured).** I77's set (one level of 11 frames drawn at 271 mm, header
276 mm, seed 1): calibrated, the record holds 271.44 ± 0.42 mm, equal to the map's `info['join']['distance']`, and
the map's bins are p/D wide at it (1e-12). 'header' keeps 276 mm and a typed 265.9 mm keeps 265.9 mm, both without an
error. The formula shows the value ± error for the record and for its JSON read back (I78).

## Alignment (`Experiment.curve`, `beam_height`, `beam_width`; `lss_core.alignment`, `dose`, `fitcore.peaks`)

- **The record** is the curves, one `Experiment.curve` call a scan (`CALLS['Experiment.curve']`, its positions and
  defaults in `POSITIONAL` and `DEFAULTS`, checked against the signature). The SPEC columns' chain runs whole before
  the own steps. The Scan-shape fits read `fit` from the calls. The beam's size and the calibrations are numbers the
  page makes from the scans on show: their formulas are written, and their `why` says the record keeps the curves,
  not them (g_l2, g_l3 and the absorber ratio are made on request, so whether they were is not recorded).
- **Sources** (`Math.refs`): Bevington and Robinson for the least squares and their error matrix; Burnham and
  Anderson's *Model Selection and Multimodel Inference* (2nd ed., 2002, which `lss_core/trends.py` cites) for the
  Akaike criterion.

The formulas, as the code computes them:

- **Scan-shape fits** (`peaks.fit_scan`): not fitted where x has no range, or where the line alone fits (weighted,
  P(χ²_{n−2} ≥ χ²_B) > 0.05), or, for a sample-height scan, where (max − min)/min of the 3-point mean is below 2.
  Otherwise a Gaussian peak, an error-function edge and a box (two edges), each on a line in u, are fitted by least
  squares, and the one of least AIC is kept: χ² + 2k with σ, n ln(χ²/n) + 2k without (k = 5, 5, 7). A height scan
  drops shapes narrower than 0.020 mm. With σ the errors are (Jᵀ S⁻² J)⁻¹'s own. Without σ (the curve passes none as
  soon as one point's σ is 0), every point takes the neighbours' scatter ŝ, and the covariance is scaled by
  χ²/(n − k): curve_fit's `absolute_sigma` off, #799 item 5, a misfit scaling up or down. The box's centre and width
  errors are ½√(σ_c1² + σ_c2²) and √(σ_c1² + σ_c2²).
- **Beam height** (`Experiment.beam_height`): 1.0645 × the median rising-edge FWHM of the accepted height scans.
  Each scan's y = N/M (no gain) with s = √(max(N, 1) + (0.01 N)²)/M is fitted by the box, weighted. The guards:
  the foot below 25 % of the peak, 2 points on the rise, the edge inside the scan, the edges 3σ apart, χ²/ν ≤ 20.
  No σ is propagated; the spread is sd/median, and the default is 0.040 mm ± 15 % at 10 keV and S1 ≤ 0.04 mm.
- **Beam width** (`Experiment.beam_width`): √(2π) × the median FWHM of the accepted S1 slit profiles over 2√(2 ln 2).
  Each profile is the scan-shape fit of the counts as recorded, s = √(max(C, 1) + (0.01 C)²). A peak's variance
  loses g²/12 for the gap g = S1L + S1R, an edge's FWHM is the beam's, and a box's is its edges' mean (a box narrower
  than its edges is read as its peak). The default is 1 mm.
- **g_l2 and g_l3** (`alignment.fit_g_l2`, `fit_g_l3`): leastsq of c − o + L sin α, the ordinary least-squares line
  of the centres (their fits' to 3 decimals) on sin α, α from the header's Q and wavelength rounded as the dialogs
  round it. L is g_l2 (Sh centres) or g_l2 − g_l3 (Oh centres). No weights and no error.
- **Absorber ratio** (`alignment.fit_absorber_ratio`): y = ln(N M̄ / (M t)) fitted by ln S − x ln r − τ S/r^x
  (a paralysable dead time), unweighted, from a fixed start and from the data; the data's is kept where its sum of
  squares is clearly smaller. No error.

**Checked (measured).** On NX's sample-height scans 4, 5, 10 and 13:

- the curves' fits (I79): scan 4 (15 points) is flat, its line's χ²/ν the fit's and its p-value 0.77. On 5, 10
  and 13 each candidate's χ² is its written model's (2e-15), and the box has the least χ² + 2k. The box is at its
  least χ² (the Gauss–Newton step left is 4e-5 of an error, curve_fit's tolerance). Its errors are the written
  covariance's to 2e-7: curve_fit takes its Jacobian by finite differences. Without σ (a synthetic box, one σ 0) the
  errors are those times √(χ²/(n − k)), 0.54 there;
- the beam height (I86): the guards as written accept 5, 10 and 13 and refuse 4 (its first point 54 % of the peak),
  and the height is 1.0645 × the median, 0.0333 mm. Two synthetic slit scans of a 0.35 mm beam (a 0.1 mm gap: a
  peak; one blade: an edge) give each FWHM as written, and the width √(2π) × their median over 2.3548 exactly; both
  read σ within 0.2 %;
- the calibrations (I87): g_l2 and g_l3 are the closed-form least-squares line to 3.5e-10 (leastsq's tolerance). The
  absorber ratio is at its least sum of squares (the step left 3e-11 of each parameter), started from the data.

**Where the code differs from its words (read):**

- `peaks.fit_scan`'s docstring says the shape is chosen by "the Akaike criterion (χ² + 2 × parameters)". Without σ
  the code takes n ln(χ²/n) + 2k, the least-squares form with the variance unknown.
- `Experiment.curve` fits without σ as soon as one point's σ is 0 (a point with no counts over a monitor). The fit
  then weighs every point alike, its σ from the neighbours' scatter, and its errors are scaled by the residual. Its
  docstring does not say so, and one empty point changes the criterion and the errors of the whole scan.

**Found (read):**

- The box's centre and width errors leave out the covariance of its two edges, and its area h W has no error (NaN).
- The beam's height and width carry no σ: their spread (height) or nothing (width) is all that is said.
- The g_l2, g_l3 and absorber-ratio fits weigh every point alike and report no error.
