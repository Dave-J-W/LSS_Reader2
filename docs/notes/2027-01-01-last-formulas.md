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

## Dynamics and burns (`Experiment.burn`, `burn_fluorescence`, `dynamics`; `lss_core.burn`, `trends`, `dynamics`, `dose`)

- **Three records.** A burn (`Experiment.burn`: its frames' record, Reflectivity's in reflectivity geometry, whose
  `gain_applied` is False, or a cut's in GID geometry), a fluorescence burn (`Experiment.burn_fluorescence`: the
  run's spectra) and a run (`Experiment.dynamics`: a record of parts, the cut's and the spectra's). Each step says
  whether it applies to the record: Burn frames and Frame readings to a burn (the readings to a GID burn only), One
  clock to a run and a fluorescence burn, Fluorescence burn to that one, Trends to the burns (a run fits none), Dose
  to a burn, and to a run where its recipe asks for one. The recipes' calls `burn`, `burn_fluorescence` and
  `dynamics` are read (`Experiment.dynamics` hands its keywords to `dynamics.run`, whose defaults the "as coded"
  defaults test now reads as it reads `exafs.exafs`'s).
- **Sources:** Burnham and Anderson (AIC, AICc, QAICc, Akaike weights; §6.2 for QAICc) and Hurvich and Tsai
  (Biometrika 76, 297, 1989) for AICc, both cited by `lss_core/trends.py`; Bevington and Robinson for the least squares.

The formulas, as the code computes them:

- **Burn frames:** reflectivity geometry (Det_Th ≤ 2°): each frame's ROI boxes over its monitor (I68), the scan
  alone. GID geometry: the Line cuts' Pix H cut over the signal rows of the mean frame Σ N/M / K. t = T − T₀ + s/2
  on the clock, Σ_before s + s/2 on the exposure.
- **Frame readings** (`burn.measure_gid`; 'separated' by default): T = the mean profile less its chord through the
  window's first and last 3 points; the shoulder S, a Gaussian fitted with a line to T outside ±1.5 FWHM, and the
  peak P = T − S − line; each frame A P(c + (x − c − δ)/w) + B S + b₀ + b₁(x − c) by weighted least squares (A ≥ 0,
  |δ| ≤ 20 steps, 0.3 ≤ w ≤ 3), I = A w Δx Σ P, x̄ = c + δ, FWHM = w FWHM(P), the shoulder B Δx Σ S. σ_I comes from
  the covariance with Cov_Aw. Faint frames are reweighted by the model, and held (δ = 0, w = 1) below 3σ. 'stretched',
  'moments' and 'fit' are written too.
- **One clock** (`dynamics.run`): a GID frame at (T + s/2 − t₀)/60 min, a spectrum at (#D − ρ/2 − t₀)/60 (#D read as
  saved after counting); the tracks the frame fit's peak nearest each reference centre within the larger FWHM;
  d = 2π/Q and L = 0.9 · 2π/w with their errors; the dose at each exposure's middle, in time order.
- **Fluorescence burn** (`burn.from_line`): t = 60 t_mca, the line's area and error, three spectra or more.
- **Trends** (`burn.analyse`, `trends.compare`): the constant, the line, one and two exponentials (|k| ≤ 1/(3 median
  Δt)), by weighted least squares; AICc = χ²/ĉ + 2k′ + 2k′(k′ + 1)/(n − k′ − 1), weights e^(−Δ/2)/Σ, stable where
  AICc(constant) − AICc(line) ≤ 2; the change time where |f(t) − f(0)| reaches 5 % of the scale, its confident value
  the 5 % quantile over 2000 draws from the covariance.
- **Dose** (`dose.scan_dose`): photons M/(φ A), φ Monc's counts per photon with its dark rate subtracted at M/t, A
  the calibrated foils at the scan's #A; or Monc counts at 5 µA/V; per mm² × sin α/(W H); cumulative at each
  exposure's middle.

**Checked (measured).**

- NX scan 14, a GID burn with the defaults (I88): t and the rows exact, the profiles the cut's, the reference (T, P,
  c, Δx Σ P) to 1e-12, each frame's readings to 1e-12 and σ_I to 3e-14 of the written covariance. Each frame is at
  its least χ²: fitted again from there, its parameters move by 4.3e-4 of their errors and χ² falls by 1.6e-6.
- NX 14's trends (I89): the constant's and the line's χ² and AICc as written after the scatter's scaling (1e-10),
  the weights, the stable rule and the best model; the intensity's change time from the line is 0.05 |c/s| (2e-16).
- A synthetic interleaved run and a synthetic fluorescence burn (I90): the clock, the tracks, d, L and the
  cumulative dose exact; the burn's t and values the run's line exactly.
- NX 14's dose (I91): M/(φ A) exactly, per mm² and cumulative to 1e-12.

**Where the code differs from its words (read):**

- `burn`'s module docstring says "Reflectivity keeps the counting errors". With `overdispersion` on (the default)
  the trends of the errors as given use QAICc and multiply every covariance by ĉ = χ²/ν of the most general model
  where that is above 1. The change time's draws then come from the inflated covariance.
- `measure_gid`'s docstring writes each frame as "A × that shape shifted by δ and stretched by w". The shape is a
  natural cubic spline of the reference that is read as 0 outside the window (not extrapolated). The model therefore
  jumps where an end point's stretched position leaves the window (1 to 6 points a frame on NX 14). The fits still
  reach their least χ², but a Gauss–Newton step is no test of it there (0.44 of an error on frame 12, against 4e-4
  fitted again).

**Found (read):**

- Two misfit scalings in the trends, neither in #799's inventory: the 'scatter' errors (a GID burn's default, the
  owner's rule of 2026-11-21) scale every σ and covariance by χ²/ν of the most general model, up or down; and QAICc's
  ĉ inflation with the errors as given, up only.
- The shoulder is kept where its height's relative error is at most 50 %. That error comes from an unweighted fit
  whose covariance is scaled by its residual, so the guard is misfit-driven.
- A run's GID frames are fitted without σ as soon as one point's σ is 0 (as the curves: #799 item 5).
