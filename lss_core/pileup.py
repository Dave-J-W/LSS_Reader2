"""Pulse pile-up in MCA spectra: an optional correction, and the resolving time measured from the sum peaks.

Nothing here is applied by default. The clock-model correction below (``pileup_correction``) should stay off until
the clock model has been checked on the processor's own data; Fit lines' option uses the measured correction at the
end of this module instead (#421). The reader normalises an MCA spectrum as counts / monitor ×
real / live (``fluorescence.normalise_spectrum``), which corrects the dead time but not the pile-up; a caller
that wants the pile-up correction multiplies a line's area by ``pileup_correction(rate, tau, clock=...)``.

The model
---------
Dead time and pile-up are two different losses in a digital pulse processor (DPP):

- **Dead time.** While the slow (energy) channel processes a pulse, and when the pile-up rejector throws out a
  pair that its fast channel *resolves* (two pulses farther apart than the fast channel's pulse-pair resolving
  time but close enough to spoil each other's energy), the live-time clock is stopped. Real / live corrects
  this loss, and the reader already applies it.
- **Pile-up proper.** Two photons that arrive within the fast channel's pulse-pair resolving time τ are seen
  as *one* pulse. The processor records one event at (about) the summed energy and counts it as one event.
  With a 10 keV beam, elastic + elastic (20 keV), elastic + line and line + line pairs all land above the beam
  energy, where (from the sample) nothing else is; the region above the beam is not empty in general, though
  (below).

Photons arrive as a Poisson process at the input rate R, and the window extends: a photon that arrives within
τ of the previous photon of an event joins it. The gaps are exponential, P(gap < τ) = 1 − e^(−Rτ). References,
cited from memory and not checked: Knoll, *Radiation Detection and Measurement*, 4th ed. (Wiley, 2010),
ch. 4 (dead time: the paralysable and non-paralysable models) and ch. 17 (pulse processing, pile-up);
Statham, X-Ray Spectrometry 6 (1977), pile-up rejection and its residual errors in energy-dispersive
spectrometers.

**Two clock models** (``clock``). How much of the pile-up loss real / live already restores depends on how the
processor defines its live time (and its input count rate, ICR):

- ``'free'``: the live clock runs through the pile-up window (no dead period after a trigger, or live = real,
  as in the synthetic truth of ``tests/test_pileup.py``). A photon is recorded alone when neither neighbour is
  within τ, P0 = e^(−2Rτ); recorded events per live second r = R e^(−Rτ) (one event starts at each gap ≥ τ),
  so R = −W0(−rτ)/τ with W0 the principal Lambert W (R ≈ r(1 + rτ); needs rτ < 1/e). Line loss exponent k = 2.
- ``'stops_at_trigger'``: the live clock stops at each trigger for a dead period longer than the pile-up
  window (a few µs). A photon within τ after the trigger falls in that dead time, which real / live already
  compensates statistically (the triggers are Poisson at R in live time, so r = R: recorded events per live
  second are the input rate). The one loss real / live does not see is the trigger photon's own: it leaves its
  line when a follower comes within τ, so line counts per live second are R s e^(−Rτ), k = 1. Checked by a
  brute-force event loop (R = 2.5e4 /s, τ = 200 ns, 2 µs dead after each trigger, 40 s): the line's survival
  0.99506 and 0.99518 (two seeds) against e^(−Rτ) 0.99501 and e^(−2Rτ) 0.99005; events per live second / R
  0.998 and 0.999 (Poisson noise of 1e-3).

So F = e^(kRτ) ≈ 1 + kRτ multiplies a line's area. **The right k must be checked on the processor's own data
before the correction is turned on**: at a fixed sample, step the rate (attenuators) and fit the line's
normalised counts (counts / monitor × real / live) against the recorded rate; the slope of ln(counts) is
−kτ (``clock_exponent``). The two models differ by a factor 2 in the correction, so applying the wrong one
over- or under-corrects by Rτ (0.5 % at the top rate of #409). The error of F from σ_τ, with r held fixed:

      free:              dF/dτ = k R F / (1 − Rτ)     (dR/dτ = R²/(1 − Rτ))
      stops_at_trigger:  dF/dτ = k r F                (R = r)
      σ_F = |dF/dτ| σ_τ.

σ_F comes from the same τ for every spectrum of a series, so it is fully correlated between them: it scales
the whole series, and must not be added to each point as if independent when a ratio or a shape is fitted
(``correct_counts`` returns it apart from the statistical part).

**The counts above the beam.** A pile-up event's energy is the sum of its photons'. With q = e^(−Rτ), an
event holds j photons with probability (1 − q)^(j−1) q under both clock models (the chain after its first
photon is the same). Its photons are drawn from the spectrum's own shape s(E) (normalised), so the expected
fraction of recorded events in a window [E_cut, E_max) above the beam is

      A / N = (1 − q) q · p2 + (1 − q)² · p3,
      p2 = Σ_ij s_i s_j [E_cut ≤ E_i + E_j < E_max],   p3 the same for three photons,

with three or more photons lumped into the p3 term (four or more are a share of about Rτ of those). p2, p3
are computed from each spectrum below the cut (``sum_fractions``). A/N ≈ Rτ·p2: linear in the rate, the slope
τ·p2. In terms of the recorded rate the clocks differ only at second order: q = r/R(r) = e^(−rτ − (rτ)² − …)
for ``'free'``, q = e^(−rτ) for ``'stops_at_trigger'`` (r = R); τ from the counts above the beam is the same to
about rτ relative (0.5 % at the top rate of #409). The three-photon term matters where the window is cut short
by the end of the axis: at a 10 keV beam on a 20 keV axis, triples (≥ 24 keV) land in the overflow bin, and
leaving p3 out read τ about 0.3 % low on the synthetic series of ``tests/test_pileup.py``.

``measure_tau`` fits τ to the counts above the beam over a series by Poisson maximum likelihood with this
model, through the origin, optionally with two other sources of counts above the beam, which are not empty
in general: a constant rate b (events per live second: cosmic rays, a source's tail, A_i += b T_i) and a
constant fraction h of the recorded events (``harmonic``: harmonics of the beam that pass the monochromator,
scattered at 2E or 3E, A_i += h N_i). Pile-up goes as N r (∝ r² T), the fraction as N (∝ r T) and the
background as T: a span of rates tells them apart, a narrow one does not.

**Where it holds.** P0, r and F are exact for each clock model. The sum-peak fraction takes the shape from the
recorded spectrum rather than the true one (second order). The convolved shape has the electronic noise
twice (a sum peak √2 × the noise width of a single peak), while a real piled pulse is shaped once and has
the noise once (width √(noise² + Fano·(E1 + E2))). This matters only for the share of a sum peak that falls
across an edge of the window: the cut at beam + 3 FWHM or the end of the axis (the elastic + elastic peak at
20 keV on a 20.47 keV axis); in the middle of the window it does not. Use the model for Rτ ≲ 0.05 (5 %
pile-up); on the silicon-drift detector that prompted this (#409) the line loss at the highest rate was about
1 % (Rτ ≈ 0.005).

Pairs resolved neither by the fast channel (which would split them) nor by the rejector (which would throw
them out) can be recorded with an energy between max(E1, E2) and E1 + E2, not only at the full sum. For
elastic + elastic and elastic + Cu pairs most of that range is above beam + 3 FWHM, so many partial pairs do
reach the window; the τ measured here is then an *effective* τ, calibrated against the full-sum geometry of
p2 and p3. It removes the right number of photons from the lines only insofar as the partial pairs' share in
the window is the same as the full sums'. Photons below the detector's threshold that pile on a line photon
shift its energy a little but do not remove it, and are not counted.

**Several detector elements.** An effective τ from a summed-element spectrum corrects a line in the sum only
while the elements' rate ratios stay fixed over the series; each element's pile-up goes with its own rate.

**The window's note (#656).** ``high_rate_note`` says, without changing any number, how low a line reads
uncorrected on a busy scan: 1 − e^(−τ r) at the scan's busiest point, r the elements' rate there, with the τ the
correction uses, ``TAU_XSPRESS3X_S`` ± ``SIGMA_TAU_XSPRESS3X_S`` (the owner's answer on #421, 2026-12-14), and points
at the correction. ``note_for_spectra`` and ``note_for_points`` take the rates from ``mcaelements.ElementSpectra``.

**The correction, an option of Fit lines (#421; on by default for the seven-element Xspress3X's files since the
owner's answer of 2026-12-14, ``PILEUP_DEFAULT``).** ``correction`` makes a factor e^(τ r) per element
and point from each element's own rate r, with τ the loss per event *measured* against the recorded rate on real scans,
so neither clock model above is assumed. ``TAU_XSPRESS3X_S`` = 0.85 ± 0.12 µs holds for the beamline's seven-element
Xspress3X only (#631's private step cards s60 and s61, the elements' line shares parting, 0.75 to 0.98 µs; s66, the
scatter peak's step at the edge, 0.89 ± 0.10 µs). Its error is s68's spread of τ between scans and beamtimes beyond
their own errors, about 0.12 µs (the owner's answer on #421, 2026-12-16; s66's 0.10 before). Other detectors get no τ
unless one is typed (``measured_detector``). It is applied after the fits, to the numbers: a loss the same for every photon scales an
element's spectrum, so it scales the element's fitted area by exactly its factor (``correct_elements_fit``); a line in the elements' sum takes their factors
weighted by their rates (``correct_rows``, a second-order approximation). The factor's error, from τ's alone, is the
same for every point at once, and is kept apart from the statistical errors (``save_factors``).
"""
import math
from dataclasses import dataclass, field

import numpy as np

LOW_KEV = 0.5            # channels below this (the noise peak, the threshold) are not counted in the rate
MARGIN_FWHM = 3.0        # the window above the beam starts this many detector FWHM above it
MIN_ABOVE_COUNTS = 50    # fewer counts above the beam over the series: τ is measured, with a warning
MIN_RATE_RATIO = 2.0     # a smaller span of rates (max / min) over the series: τ is measured, with a warning
MIN_SPECTRA = 3          # fewer spectra: τ is measured, with a warning
MAX_RT = 1.0 / np.e      # r·τ above this has no solution R (the free clock's recorded rate peaks there)
CAP_RT = 0.3             # τ is capped at CAP_RT / r_max (a window on a line, not pile-up, gives larger τ)
HIGH_CHI2 = 5.0          # χ²/dof above this: the window may hold a line
EV_AXIS_ABOVE = 200.0    # an energy axis reaching beyond this is taken to be in eV
CLOCKS = {'free': 2, 'stops_at_trigger': 1}     # clock model -> the line loss exponent k


def _k(clock):
    if clock not in CLOCKS:
        raise ValueError('pile-up: clock must be one of %s, not %r' % (sorted(CLOCKS), clock))
    return CLOCKS[clock]


def input_rate(rate, tau, clock='free'):
    """The input rate R (photons per live second) from the recorded rate r (events per live second).
    ``'free'``: the principal root of R e^(−Rτ) = r; raises ValueError where rτ ≥ 1/e.
    ``'stops_at_trigger'``: R = r. τ = 0 returns r unchanged."""
    _k(clock)
    r = np.asarray(rate, dtype=float)
    tau = float(tau)
    if tau == 0.0 or clock == 'stops_at_trigger':
        return r.copy() if r.ndim else float(r)
    y = r * tau
    if np.any(y >= MAX_RT):
        raise ValueError('pile-up: rate x tau = %.3g is at or above 1/e; the model has no input rate there'
                         % float(np.max(y)))
    from scipy.special import lambertw
    x = -np.real(lambertw(-y, 0))
    out = x / tau
    return out if out.ndim else float(out)


def _q(r, tau, clock):
    """q = e^(−Rτ), the chance that an event's chain stops after a photon, from the recorded rate."""
    if clock == 'stops_at_trigger':
        return np.exp(-r * tau)
    return r / input_rate(r, tau, clock)


def pileup_correction(rate, tau, sigma_tau=0.0, *, clock, recorded=True):
    """The factor F = e^(kRτ) that multiplies a line's area (counts, or normalised counts) to restore the
    photons pile-up took from it, and its error σ_F from ``sigma_tau``.

    ``clock``: ``'free'`` (k = 2) or ``'stops_at_trigger'`` (k = 1), the processor's live-clock model (module
    docstring); there is no default, as it must be checked on the processor's data (``clock_exponent``).
    ``rate``: the spectrum's rate, per live second (scalar or array). By default the *recorded* rate
    (``recorded_rate``: recorded events / live time), from which R is solved; ``recorded=False`` takes it as
    R itself (e.g. the processor's input count rate, if it is known to be R). ``tau``: the resolving time in
    seconds (``measure_tau``). τ = 0 gives F = 1 exactly, and σ_F = k R σ_τ (0 only when σ_τ = 0).
    Returns (F, σ_F), arrays shaped like ``rate``."""
    k = _k(clock)
    tau = float(tau)
    r = np.asarray(rate, dtype=float)
    if tau == 0.0:
        f = np.ones_like(r)
        s = np.abs(k * r) * float(sigma_tau)            # dF/dτ at τ = 0 is kR, and R = r there
        return (f if f.ndim else float(f)), (s if s.ndim else float(s))
    R = np.asarray(input_rate(r, tau, clock) if recorded else r, dtype=float)
    f = np.exp(k * R * tau)
    if recorded and clock == 'free':
        df = k * R * f / (1.0 - R * tau)
    else:
        df = k * R * f
    s = np.abs(df) * float(sigma_tau)
    return (f if f.ndim else float(f)), (s if s.ndim else float(s))


def correct_counts(counts, sigma, rate, tau, sigma_tau=0.0, *, clock, recorded=True):
    """A line's counts (or normalised area) corrected for pile-up, with the two parts of its error kept apart:
    (F·c, F·σ, c·σ_F). F·σ is the statistical part, independent from spectrum to spectrum; c·σ_F comes from
    τ's error and is common to (fully correlated over) every spectrum corrected with the same τ. Add them in
    quadrature only for a single value; a series fit should take the common part as one scale parameter."""
    f, sf = pileup_correction(rate, tau, sigma_tau, clock=clock, recorded=recorded)
    c = np.asarray(counts, dtype=float)
    s = np.asarray(sigma, dtype=float)
    return f * c, f * s, np.abs(c * sf)


def clock_exponent(line, sigma, rate, tau, sigma_tau=0.0):
    """Check the clock model on the processor's own data: k from a series at one sample and different rates.

    ``line``: the line's normalised counts per spectrum (counts / monitor × real / live, which would be flat
    without pile-up), ``sigma`` their errors, ``rate`` the recorded rates per live second, ``tau`` the
    resolving time (``measure_tau``). A weighted straight line through ln(line) against the rate has slope
    −kτ; R ≈ r is used, which reads k high by about rτ relative for the free clock. Returns
    (k, σ_k, message): k near 2 is the ``'free'`` clock, near 1 ``'stops_at_trigger'``. σ_k includes
    ``sigma_tau``. The sample must not change over the series (beam damage, height): that would read as k."""
    y = np.asarray(line, dtype=float)
    s = np.asarray(sigma, dtype=float)
    r = np.asarray(rate, dtype=float)
    ok = (y > 0) & (s > 0) & np.isfinite(y) & np.isfinite(r)
    if ok.sum() < 2 or float(tau) <= 0:
        return None, None, 'pile-up clock: need 2 or more positive lines and tau > 0'
    w = (y[ok] / s[ok]) ** 2                              # 1 / var(ln y)
    X = np.column_stack([np.ones(ok.sum()), r[ok]])
    cov = np.linalg.inv(X.T @ (X * w[:, None]))
    beta = cov @ (X.T @ (w * np.log(y[ok])))
    dof = ok.sum() - 2
    chi2 = float(np.sum(w * (np.log(y[ok]) - X @ beta) ** 2))
    scale = np.sqrt(chi2 / dof) if dof > 0 and chi2 > dof else 1.0
    k = -beta[1] / tau
    sk = float(np.hypot(np.sqrt(cov[1, 1]) * scale / tau, k * float(sigma_tau) / tau))
    near = min(CLOCKS, key=lambda c: (abs(k - CLOCKS[c]), c))
    msg = ('pile-up clock: k = %.3g +- %.2g from %d spectra (2 = free, 1 = stops_at_trigger); nearest %s'
           % (k, sk, ok.sum(), near))
    if sk > 0.5:
        msg += '; too uncertain to choose: longer counts or a wider span of rates'
    return float(k), sk, msg


def _axes(spectra, energy):
    y = np.asarray(spectra, dtype=float)
    if y.ndim == 1:
        y = y[None, :]
    e = np.asarray(energy, dtype=float)
    e = np.broadcast_to(e, y.shape) if e.ndim == 1 else np.atleast_2d(e)
    if e.shape != y.shape:
        raise ValueError('pile-up: energy %s does not match the spectra %s' % (e.shape, y.shape))
    return y, e


def recorded_rate(spectra, energy, live, low_kev=LOW_KEV):
    """Recorded events per live second of each spectrum: the counts at and above ``low_kev`` (keV; the axis in
    keV), without the last channel (often an overflow bin), over the live time (s). Use the same rate for
    ``pileup_correction`` as ``measure_tau`` used."""
    y, e = _axes(spectra, energy)
    keep = e >= low_kev
    keep[:, -1] = False
    return (y * keep).sum(axis=1) / np.asarray(live, dtype=float)


def sum_fractions(counts, energy, e_cut, e_max, low_kev=LOW_KEV):
    """(p2, p3): the chances that two, and three, photons drawn from the spectrum's shape (its counts from
    ``low_kev`` up to ``e_cut``) sum to an energy in [e_cut, e_max). Assumes a uniform channel width: the
    shape is put on a grid of the median channel width from the first selected channel's energy, and
    convolved with itself; sums are taken at the grid's points, as an event's channel is the one its energy
    rounds to. A non-linear axis (a quadratic calibration) would put sums at the wrong energies."""
    c = np.asarray(counts, dtype=float)
    e = np.asarray(energy, dtype=float)
    sel = (e >= low_kev) & (e < e_cut)
    c, e = c[sel], e[sel]
    tot = c.sum()
    if tot <= 0 or len(e) < 2:
        return 0.0, 0.0
    e0 = float(e.min())
    d = float(np.median(np.diff(np.sort(e))))
    if d <= 0:
        return 0.0, 0.0
    s = np.bincount(np.rint((e - e0) / d).astype(int), weights=c / tot)
    s2 = np.convolve(s, s)
    s3 = np.convolve(s2, s)

    def mass(dist, k):
        en = k * e0 + d * np.arange(len(dist))
        return float(dist[(en >= e_cut) & (en < e_max)].sum())
    return mass(s2, 2), mass(s3, 3)


def sum_fraction(counts, energy, e_cut, e_max, low_kev=LOW_KEV):
    """p2 alone (``sum_fractions``): the chance that two photons of the spectrum sum into [e_cut, e_max)."""
    return sum_fractions(counts, energy, e_cut, e_max, low_kev)[0]


@dataclass
class TauResult:
    """``measure_tau``'s result. ``tau`` and ``sigma_tau`` are None only when nothing could be computed (no
    spectra, an empty window, no pair sums into it); otherwise a number with its error, and ``flags`` lists
    the warnings that ``message`` spells out: 'few_spectra', 'narrow_span', 'few_counts', 'no_counts',
    'capped', 'window_on_line', 'high_chi2', 'ev_axis', 'background', 'harmonic' (an unfitted term is
    significant), 'dropped' (a term was not fitted: too few spectra or collinear columns), 'zero'
    (τ not above 0 or consistent with 0), 'high_rate' (rτ ≥ 0.05). Per spectrum: ``rate`` (recorded, per
    live s), ``counts`` (recorded total), ``above`` (counts in the window), ``p`` and ``p3`` (two- and
    three-photon sum fractions), ``predicted`` (the model's counts above at the fitted values)."""
    tau: float = None
    sigma_tau: float = None
    message: str = ''
    flags: list = field(default_factory=list)
    clock: str = 'free'
    background: float = None          # events per live second above the beam (only with background=True)
    sigma_background: float = None
    harmonic: float = None            # share of the recorded events above the beam (only with harmonic=True)
    sigma_harmonic: float = None
    chi2_dof: float = None
    window_kev: tuple = None
    rate: np.ndarray = field(default=None, repr=False)
    counts: np.ndarray = field(default=None, repr=False)
    above: np.ndarray = field(default=None, repr=False)
    p: np.ndarray = field(default=None, repr=False)
    p3: np.ndarray = field(default=None, repr=False)
    predicted: np.ndarray = field(default=None, repr=False)

    @property
    def ok(self):
        return self.tau is not None


def _design(tau, N, r, p2, p3, clock):
    """Counts above per unit τ at the current τ: N [(1 − q) q p2 + (1 − q)² p3] / τ; → N r p2 as τ → 0."""
    if tau <= 0:
        return N * r * p2                                # the first order, also for a small negative τ
    q = _q(r, tau, clock)
    return N * ((1.0 - q) * q * p2 + (1.0 - q) ** 2 * p3) / tau


def _poisson_fit(A, cols, start):
    """Poisson maximum likelihood of A = X·θ (identity link) by iteratively reweighted least squares: at the
    fixed point Σ (A − μ) x_k / μ = 0, the likelihood's score. Returns θ, its covariance (inverse Fisher
    information) and Pearson χ². Raises numpy.linalg.LinAlgError for collinear columns."""
    X = np.column_stack(cols)
    theta = np.asarray(start, dtype=float)
    for _ in range(50):
        mu = np.maximum(X @ theta, 0.5)
        w = 1.0 / mu
        fisher = X.T @ (X * w[:, None])
        new = np.linalg.solve(fisher, X.T @ (A * w))
        if np.allclose(new, theta, rtol=1e-10, atol=0):
            theta = new
            break
        theta = new
    mu = np.maximum(X @ theta, 0.5)
    fisher = X.T @ (X / mu[:, None])
    cov = np.linalg.inv(fisher)
    if not np.all(np.isfinite(cov)) or np.any(np.diag(cov) < 0):
        raise np.linalg.LinAlgError('singular Fisher information')
    return theta, cov, float(np.sum((A - mu) ** 2 / mu))


def measure_tau(spectra, energy, beam_kev, live, rates=None, fwhm_kev=None, margin_fwhm=MARGIN_FWHM,
                background=False, harmonic=False, clock='free', low_kev=LOW_KEV, min_above=MIN_ABOVE_COUNTS,
                min_rate_ratio=MIN_RATE_RATIO):
    """The pulse-pair resolving time τ ± σ_τ (s) from a series of MCA spectra at different count rates.

    ``spectra``: raw counts, one spectrum per row (not normalised: the counts' Poisson statistics are used).
    ``energy``: the channels' energies in keV (one axis for all, or one row per spectrum); an axis reaching
    beyond 200 is taken to be in eV and converted (flag 'ev_axis'). ``beam_kev``: the beam energy in keV; it
    must lie on the axis. ``live``: live times (s). ``rates``: recorded rates per live second, if the caller
    has better ones (e.g. the processor's own output count rate); by default ``recorded_rate``. ``clock``:
    the live-clock model (module docstring); it changes τ only at second order (about rτ relative).

    The window above the beam runs from beam + ``margin_fwhm`` × FWHM (``fwhm_kev``; by default the silicon
    detector's at the beam energy, ``fluorescence.detector_fwhm``) to the start of the last channel, which can
    be an overflow bin and is left out. The counts there are fitted, by Poisson likelihood, to the model's
    N_i [(1 − q_i) q_i p2_i + (1 − q_i)² p3_i] (module docstring), through the origin; ``background=True``
    adds b·T_i (a constant rate above the beam), ``harmonic=True`` adds h·N_i (a constant share of the
    recorded events, e.g. beam harmonics). A term not fitted is checked by a fit with it, and the message says
    if it is significant (over 3σ). σ_τ is the likelihood's, scaled by √(χ²/dof) when that is above 1.

    The fit never refuses where a number can be computed: with 1 or 2 spectra, a span of rates under
    ``min_rate_ratio``, fewer than ``min_above`` counts above the beam (none: τ = 0 with σ_τ the 68 % upper
    limit), it returns τ ± σ_τ with a flag and a word in the message. τ is capped at 0.3 / r_max, where a
    window on a line (a wrong ``beam_kev``) would take it; χ²/dof above 5, or the highest peak near the beam
    (from beam − 2 FWHM up) lying above beam + 1 FWHM, is flagged as "the window may hold a line; check beam_kev". ``tau`` is None
    only with no usable spectrum, an empty window or no pair summing into it. A τ consistent with 0, or below
    it, is returned as measured: it is an honest number, and the caller decides whether to apply it."""
    _k(clock)
    y, e = _axes(spectra, energy)
    n = y.shape[0]
    res = TauResult(clock=clock)
    words = []
    if n == 0 or y.shape[1] < 2:
        res.message = 'pile-up: no spectra'
        return res
    live = np.asarray(live, dtype=float).reshape(-1)
    if live.shape[0] != n:
        raise ValueError('pile-up: %d live times for %d spectra' % (live.shape[0], n))
    if np.nanmax(e) > EV_AXIS_ABOVE:
        words.append('energy axis read as eV (it reaches %.4g) and converted to keV' % np.nanmax(e))
        res.flags.append('ev_axis')
        e = e / 1000.0
    beam_kev = float(beam_kev)
    lo, hi = float(np.nanmin(e)), float(np.nanmax(e))
    if not lo <= beam_kev <= hi:
        res.message = ('pile-up: beam_kev = %.4g keV is outside the energy axis, %.4g to %.4g keV%s; '
                       'give beam_kev in keV' % (beam_kev, lo, hi,
                                                 ' (converted from eV)' if 'ev_axis' in res.flags else ''))
        res.flags.append('beam_off_axis')
        return res
    if fwhm_kev is None:
        from .fitcore.fluorescence import detector_fwhm
        fwhm_kev = detector_fwhm(beam_kev)
    fwhm_kev = float(fwhm_kev)
    e_cut = beam_kev + float(margin_fwhm) * fwhm_kev
    keep = e >= low_kev
    keep[:, -1] = False
    N = (y * keep).sum(axis=1)
    r = N / np.where(live > 0, live, np.inf) if rates is None else np.asarray(rates, dtype=float).reshape(-1)
    e_max = e[:, -1].copy()                       # the last channel is out: the window ends where it starts
    e_max -= 0.5 * (e[:, -1] - e[:, -2])
    win = (e >= e_cut) & keep
    A = (y * win).sum(axis=1)
    res.window_kev = (e_cut, float(np.min(e_max)))
    res.rate, res.counts, res.above = r, N, A
    if not win.any():
        res.message = ('pile-up: the window above the beam (from %.3g keV) holds no channel: the axis ends at '
                       '%.3g keV' % (e_cut, float(np.max(e_max))))
        return res
    good = (live > 0) & (N > 0) & (r > 0)
    if not good.any():
        res.message = 'pile-up: no spectrum with counts and a live time'
        return res
    pp = np.array([sum_fractions(y[i], e[i], e_cut, e_max[i], low_kev) for i in range(n)]).reshape(n, 2)
    p, p3 = pp[:, 0], pp[:, 1]
    res.p, res.p3 = p, p3
    if np.all(p[good] <= 0):
        res.message = 'pile-up: no pair of the spectrum\'s energies sums into the window above the beam'
        return res
    Ag, Ng, rg, pg, p3g, Tg = A[good], N[good], r[good], p[good], p3[good], live[good]
    ng = len(Ag)

    # -- warnings that do not stop the fit
    if ng < MIN_SPECTRA:
        res.flags.append('few_spectra')
        words.append('only %d spectra (%d or more advised)' % (ng, MIN_SPECTRA))
    span = rg.max() / rg.min()
    if span < min_rate_ratio:
        res.flags.append('narrow_span')
        words.append('the rates span %.3gx (%.3gx or more advised): pile-up and a background are hard to '
                     'tell apart' % (span, min_rate_ratio))
    if Ag.sum() < min_above:
        res.flags.append('few_counts' if Ag.sum() > 0 else 'no_counts')
        words.append('%d counts above %.3g keV over the series (%d or more advised)'
                     % (Ag.sum(), e_cut, min_above))
    best = int(np.argmax(N * good))               # the window check, on the spectrum with most counts
    near = (e[best] >= beam_kev - 2 * fwhm_kev) & keep[best]
    if near.any():
        e_pk = float(e[best][near][np.argmax(y[best][near])])
        if e_pk > beam_kev + fwhm_kev:
            res.flags.append('window_on_line')
            words.append('the highest peak near the beam is at %.4g keV, above beam_kev %.4g keV + 1 FWHM: '
                         'the window may hold a line; check beam_kev' % (e_pk, beam_kev))

    cap = CAP_RT / rg.max()

    def fit(extra):
        tau, capped = 0.0, False
        for _ in range(30):                       # τ enters the design through q(τ): iterate to its fixed point
            x = _design(tau, Ng, rg, pg, p3g, clock)
            cols = [x] + [Tg if t == 'b' else Ng for t in extra]
            start = [max(Ag.sum() / max(x.sum(), 1e-300), 1e-12)] + [0.0] * len(extra)
            theta, cov, chi2 = _poisson_fit(Ag, cols, start)
            new = float(theta[0])
            capped = new > cap
            new = min(new, cap)
            done = abs(new - tau) <= 1e-9 * max(abs(new), 1e-15)
            tau = new
            if done:
                break
        X = np.column_stack(cols)
        if capped:
            theta = theta.copy()
            theta[0] = cap
            mu = np.maximum(X @ theta, 0.5)
            chi2 = float(np.sum((Ag - mu) ** 2 / mu))
        return theta, cov, chi2, ng - len(theta), X, capped

    want = (['b'] if background else []) + (['h'] if harmonic else [])
    names = {'b': 'background', 'h': 'harmonic'}
    while True:
        if len(want) + 1 > ng:
            dropped, want = want[-1], want[:-1]
        else:
            try:
                theta, cov, chi2, dof, X, capped = fit(want)
                break
            except np.linalg.LinAlgError:
                if not want:
                    raise
                dropped, want = want[-1], want[:-1]
        res.flags.append('dropped')
        words.append('the %s term was not fitted: too few spectra or rates to tell it from pile-up'
                     % names[dropped])
    scale = np.sqrt(chi2 / dof) if dof > 0 and chi2 > dof else 1.0
    res.tau = float(theta[0])
    res.sigma_tau = float(np.sqrt(cov[0, 0]) * scale)
    if Ag.sum() == 0 and not want:
        res.sigma_tau = float(-np.log(0.32) / X[:, 0].sum())   # zero counts: the 68 % one-sided upper limit
        words.append('no counts above the beam: sigma is the 68 % upper limit')
    res.chi2_dof = chi2 / dof if dof > 0 else None
    pred = np.full(n, np.nan)
    pred[good] = X @ theta
    res.predicted = pred
    for i, t in enumerate(want, start=1):
        val, sd = float(theta[i]), float(np.sqrt(cov[i, i]) * scale)
        if t == 'b':
            res.background, res.sigma_background = val, sd
            words.append('background above the beam %.3g +- %.2g /s' % (val, sd))
        else:
            res.harmonic, res.sigma_harmonic = val, sd
            words.append('a share of the events above the beam %.3g +- %.2g' % (val, sd))
    head = ('pile-up: tau = %.4g +- %.2g s (%s clock) from %d spectra, %d counts above %.3g keV, '
            'rates %.3g to %.3g /s' % (res.tau, res.sigma_tau, clock, ng, Ag.sum(), e_cut, rg.min(), rg.max()))
    if res.chi2_dof is not None:
        words.append('chi2/dof %.3g%s' % (res.chi2_dof, ' (error scaled)' if scale > 1 else ''))
        if res.chi2_dof > HIGH_CHI2:
            res.flags.append('high_chi2')
            words.append('chi2/dof above %.3g: the window may hold a line; check beam_kev' % HIGH_CHI2)
    if capped:
        res.flags.append('capped')
        words.append('tau capped at %.3g / r_max = %.3g s: the counts above the beam are far more than pile-up '
                     'gives; the window may hold a line; check beam_kev' % (CAP_RT, cap))
    for t in ('b', 'h'):
        if t in want or ng <= len(want) + 2:
            continue
        try:
            other = fit(want + [t])
        except np.linalg.LinAlgError:
            continue
        j = len(want) + 1
        v, sv = other[0][j], np.sqrt(other[1][j, j])
        if abs(v) > 3 * sv:
            res.flags.append(names[t])
            if t == 'b':
                words.append('a constant background above the beam of %.3g +- %.2g /s is significant: '
                             'consider background=True' % (v, sv))
            else:
                words.append('a share of the events above the beam proportional to the counts (harmonics?) of '
                             '%.3g +- %.2g is significant: consider harmonic=True' % (v, sv))
    if res.tau <= 0:
        res.flags.append('zero')
        words.append('tau is not above 0: no pile-up seen')
    elif res.tau < 2 * res.sigma_tau and not capped:
        res.flags.append('zero')
        words.append('tau is consistent with 0')
    if rg.max() * max(res.tau, 0) >= 0.05:
        res.flags.append('high_rate')
        words.append('r x tau = %.3f at the highest rate: beyond the range checked (0.05)' % (rg.max() * res.tau))
    res.message = '; '.join([head] + words)
    return res


# ---- The window's note on busy scans (#656) ---------------------------------------------------------------------
# #656 is the task "a note in the window when a scan's rate is high enough for pile-up to matter"; #631 is the study
# that measured the loss on real 10 keV scans of the beamline's seven-element Xspress3X (step cards s60 to s68, in the
# private studies repository); #421 is the pile-up correction, which the note points to. The note quotes the one
# figure the correction uses, TAU_XSPRESS3X_S +- SIGMA_TAU_XSPRESS3X_S (the owner's answer on #421, 2026-12-14: the
# note's range narrowed to the correction's tau and its error alone, pointing at the check box). Before, it gave a range from the pile-up
# seen above the beam (0.41 us, card s62, a lower bound) to the whole loss (0.8 us, cards s60 and s61).

NOTE_RATE_CPS = 1e5          # the note starts where the elements' mean rate at a point reaches 0.1 Mcps (#656, from
#                              #631's numbers): the estimated loss there is about 8 %
NOTE_TAU_SEEN_S = 0.41e-6    # the pile-up seen as events above the beam (card s62): part of the whole loss, named in
#                              the note's tooltip only
NOTE_STEADY = 0.01           # the loss varies less than this along the scan: its trend keeps its shape
NOTE_RATE_MEASURED_CPS = 1.3e6   # #631 measured the sizes at element rates up to about this (99 % of card s62's
#                                  element-points): beyond it the note says the estimate is extrapolated


@dataclass
class RateNote:
    """What ``high_rate_note`` found: a busy scan's rate and the share of a line that pile-up takes away.
    Fractions (0.12 = 12 %), rates in counts per second. τ is ``TAU_XSPRESS3X_S`` ± ``SIGMA_TAU_XSPRESS3X_S``."""
    rate_cps: float          # the busiest point's rate per element (the mean of the elements in use)
    low: float               # 1 − e^(−(τ − σ_τ) r) there
    high: float              # 1 − e^(−(τ + σ_τ) r) there
    quiet_cps: float         # the quietest point's rate per element
    spread_low: float        # the loss's change from the quietest to the busiest point, with τ − σ_τ and τ + σ_τ:
    spread_high: float       # how much a trend over the scan is bent
    n_above: int             # points at or above the threshold
    n_points: int            # points with a rate
    same_detector: bool      # False: τ was measured on another detector, and may differ here
    text: str                # one line for the result area or the Messages pane
    tooltip: str             # the why, the provenance and the caveats (rule 9)
    point_rates: np.ndarray = field(default=None, repr=False)   # (P,) each point's rate per element, NaN unknown
    loss: float = math.nan   # 1 − e^(−τ r) at the busiest point: the loss the correction takes out there
    spread: float = math.nan  # its change from the quietest to the busiest point, with τ
    single_element: bool = False   # a single-element detector's scan: no pile-up correction is made for it yet


def _loss(tau, r):
    return -np.expm1(-tau * r)


def high_rate_note(rates_cps, threshold_cps=NOTE_RATE_CPS, same_detector=True, single_element=False):
    """The window's note for a scan whose rate per detector element reaches ``threshold_cps`` at some point, or
    None (#656). The note changes no number: it says how low a line reads uncorrected, and points at Fit lines'
    pile-up correction (#421), on by default for the seven-element Xspress3X's files.

    ``rates_cps``: (P, E) each point's rate in each element (counts over the preset count time, as
    ``element_rates`` gives them; NaN where an element is absent), or (P,) one rate per point. A point's rate is
    the mean over its elements, so one hot element among quiet ones does not raise the note. The loss
    1 − e^(−τ r) is given at the busiest point with τ = ``TAU_XSPRESS3X_S`` ± ``SIGMA_TAU_XSPRESS3X_S`` (the figure
    the correction uses), and its change from the quietest point to the busiest, which bends a trend over the scan.
    ``same_detector`` False: the scan was not taken on the detector τ was measured on, and the words say it may
    differ and is corrected there only with a τ typed. ``single_element`` True (one element in every file): the
    words say plainly that no pile-up correction is made for such a scan yet (#890: its loss beyond the processor's
    own dead time is measured for one borrowed set-up only, card s129), and give the size as the seven-element
    detector's; the numbers are the same."""
    r = np.asarray(rates_cps, float)
    if r.ndim == 1:
        r = r[:, None]
    if r.size == 0:
        return None
    point = _row_means(r)
    has = np.isfinite(point)
    if not has.any() or np.nanmax(point) < threshold_cps:
        return None
    tau, sig = TAU_XSPRESS3X_S, SIGMA_TAU_XSPRESS3X_S
    top, quiet = float(np.nanmax(point)), float(np.nanmin(point))
    loss, low, high = (float(_loss(t, top)) for t in (tau, tau - sig, tau + sig))
    spread = loss - float(_loss(tau, quiet))
    s_low = low - float(_loss(tau - sig, quiet))
    s_high = high - float(_loss(tau + sig, quiet))
    n_above, n_pts = int(np.sum(point[has] >= threshold_cps)), int(has.sum())
    pct = lambda v: '%.0f' % (100 * v)
    pm = lambda a, b: '%.0f' % max(100 * (b - a) / 2, 1)
    if single_element:
        text = ('Pile-up: up to %.2f Mcps per element in this scan, and no pile-up correction is made for a '
                "single-element detector's scans yet: its loss per event is not measured for these set-ups and may "
                "differ. At the seven-element Xspress3X's, a line would read %s ± %s %% low"
                % (top / 1e6, pct(loss), pm(low, high)))
        if n_pts == 1:
            text += '.'
        elif s_high < NOTE_STEADY:
            text += ', about equally at every point.'
        else:
            text += ' at the busiest point, the loss varying by %s %% along the scan.' % pct(spread)
    else:
        text = 'Pile-up: up to %.2f Mcps per element in this scan: a line reads %s ± %s %% low' % (
            top / 1e6, pct(loss), pm(low, high))
        if n_pts == 1:
            text += ' uncorrected.'
        elif s_high < NOTE_STEADY:
            text += ' uncorrected, about equally at every point (a steady rate), so its trend keeps its shape.'
        else:
            text += (' there uncorrected, and the loss varies by %s %% along the scan, which bends its trend.'
                     % pct(spread))
    if top > NOTE_RATE_MEASURED_CPS:
        text += ' This rate is beyond those the loss was measured at.'
    if same_detector and not single_element:
        text += ' Fit options\' pile-up correction (on by default for this detector) takes it out.'
    elif not single_element:
        text += (' The loss was measured on another detector: here it may differ, and Fit options\' pile-up '
                 'correction needs a τ typed.')
    tip = [
        'Why: two photons that reach a detector element within its pulse-pair time are counted as one event, at '
        'their summed energy, and an event can be lost before the histogram. The line loses those photons, and the '
        "dead-time correction (real / live, and the Xspress3's #@DCT factor) does not give them back. The loss grows "
        "with the element's whole count rate r, the scatter peak included: 1 - exp(-tau r).",
        'Size: tau = %.2f +- %.2f us, the figure the pile-up correction uses. It was measured on real 10 keV scans of '
        "the beamline's seven-element Xspress3X in issue #631, the study of how a line's share falls with the "
        "element's rate: from how the seven elements' shares part as their own rates differ (step cards s60, s61 "
        'and s68, 0.75 to 0.98 us) and, absolutely, from the scatter peak stepping down at the edge as every rate '
        'jumps (s66, 0.89 +- 0.10 us). %.2f us of it is seen as pile-up events above the beam energy (s62). '
        'Measured at element rates up to about %.1f Mcps.'
        % (tau * 1e6, sig * 1e6, NOTE_TAU_SEEN_S * 1e6, NOTE_RATE_MEASURED_CPS / 1e6),
        "This scan: %.2f Mcps per element at its busiest point and %.2f at its quietest (the mean of the elements "
        'in use; counts over the preset count time, as the dead-time factor leaves them). %d of %d points are at '
        'or above %.2f Mcps, where the note starts (a loss of %s %% there).'
        % (top / 1e6, quiet / 1e6, n_above, n_pts, threshold_cps / 1e6, pct(_loss(tau, threshold_cps))),
        "The note changes no number. The correction is Fit options' pile-up check box (issue #421): on by default "
        "for the seven-element Xspress3X's files, it multiplies each element's line by exp(tau r) and keeps the "
        "factor's error, from tau's, apart in _flu_pileup.txt."]
    if single_element:
        tip.append("Caveat: this is a single-element detector's file. Its processor's own dead time is corrected "
                   '(real / live); the pile-up loss beyond it is not corrected by default, in either window. That '
                   'loss has been measured on one borrowed single-element set-up only (issue #890), so the size '
                   "above is the seven-element Xspress3X's, not this detector's.")
    elif not same_detector:
        tip.append("Caveat: this file is not from the seven-element detector (one element, or no #@DCT lines). "
                   "Another processor's pulse-pair time differs, and its counts may not carry the dead-time "
                   'factor, so the rate here may read low too. Its files are corrected only with a tau typed in '
                   'Fit options, until a busy scan of that detector is measured.')
    return RateNote(top, low, high, quiet, s_low, s_high, n_above, n_pts, bool(same_detector), text,
                    '\n\n'.join(tip), point, loss=loss, spread=spread, single_element=bool(single_element))


def _chosen(es, elements):
    return [i for i, e in enumerate(es.elements) if not elements or e in elements]


def element_rates(es, elements=None):
    """(P, E) each point's rate in each element of ``es`` (an ``mcaelements.ElementSpectra``), counts per second:
    the counts over all channels over the preset count time (``#@CTIME``). The counts are left as the file holds
    them, already times the dead-time factor where ``#@DCT`` is on: the rate #631 measured the loss against
    (``ElementSpectra.rate`` takes the factor out, about 1 % lower at these rates). NaN where an element is absent
    or has no count time. ``elements``: those in use (None: all)."""
    idx = _chosen(es, elements)
    c = np.asarray(es.counts, float)[:, idx, :].sum(axis=2)
    t = np.asarray(es.ctime, float)[:, idx]
    use = np.asarray(es.present, bool)[:, idx] & np.isfinite(t) & (t > 0)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(use, c / np.where(use, t, 1.0), np.nan)


def element_rate_noise(es, elements=None):
    """(P, E) the counting noise of each ``element_rates`` rate, per unit rate: kappa = f / t (1/s), with f the
    dead-time factor the counts were multiplied by (``#@DCT``; 1 without) and t the preset count time. Counts drawn
    as Poisson events times f have a variance f times their mean, so the rate's variance is kappa r; and an element's
    fitted line area, which scales with that element's counts, has a covariance kappa with its rate in ln(area)
    (cov(area, counts) = f area). The per-scan check takes both out (``scan_tau``, #421). NaN where an element is
    absent or has no count time. ``elements``: those in use (None: all)."""
    idx = _chosen(es, elements)
    f = np.asarray(es.dt_factor, float)[:, idx]
    t = np.asarray(es.ctime, float)[:, idx]
    use = np.asarray(es.present, bool)[:, idx] & np.isfinite(t) & (t > 0) & np.isfinite(f) & (f > 0)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(use, f / np.where(use, t, 1.0), np.nan)


def _same_detector(es, elements):
    """The scan is from the detector the sizes were measured on: several elements, with ``#@DCT`` lines."""
    idx = _chosen(es, elements)
    pres = np.asarray(es.present, bool)[:, idx]
    dtc = np.asarray(es.dtc)[:, idx]
    return len(es.elements) > 1 and bool(pres.any()) and bool(np.all(dtc[pres] != ''))


def note_for_spectra(spectra, elements=None, threshold_cps=NOTE_RATE_CPS):
    """``high_rate_note`` for every point of one ``ElementSpectra`` or of a sequence of them (one per scan, the
    points in turn, as the Experiment layout's Fluorescence reads them with ``mcaelements.read``). ``elements``:
    the elements in use (None: all)."""
    many = spectra if isinstance(spectra, (list, tuple)) else [spectra]
    if not many:
        return None
    rates = np.concatenate([_row_means(element_rates(es, elements)) for es in many])
    return high_rate_note(rates, threshold_cps, all(_same_detector(es, elements) for es in many),
                          single_element=all(len(es.elements) == 1 for es in many))


def note_for_points(ents, elements=None, threshold_cps=NOTE_RATE_CPS):
    """``high_rate_note`` for the spectra on show in the main window's MCA tab: ``ents``, per spectrum its
    (ElementSpectra, point), as ``MainWindow.mcaElementSpectra`` keeps them; None entries are skipped.
    ``elements``: the elements in use (None: all)."""
    ents = [e for e in ents if e is not None]
    if not ents:
        return None
    files = {}
    for es, _ in ents:
        if id(es) not in files:
            files[id(es)] = (es, _row_means(element_rates(es, elements)))
    rates = np.array([files[id(es)][1][p] for es, p in ents])
    same = all(_same_detector(es, elements) for es, _ in files.values())
    return high_rate_note(rates, threshold_cps, same,
                          single_element=all(len(es.elements) == 1 for es, _ in files.values()))


def _row_means(r):
    """(P,) the mean of each row of (P, E) ``r`` over its finite values, NaN where it has none."""
    ok = np.isfinite(r)
    n = ok.sum(axis=1)
    return np.where(n > 0, np.where(ok, r, 0.0).sum(axis=1) / np.maximum(n, 1), np.nan)


# ---- The correction, an option of Fit lines (#421) ----------------------------------------------------------------
# #421 is the task "offer the pile-up correction in Fit lines"; #631 is the study that measured the loss on real 10 keV
# scans of the beamline's seven-element Xspress3X (step cards in the private studies repository). The loss is
# absolute and every photon's, the scatter peak's too: ln(counts) falls as -tau r with r the element's own rate,
# measured three ways that agree: how the seven elements' line shares part as their rates differ (cards s60, s61:
# 0.75 to 0.98 µs), and the scatter peak's step per monitor at the edge, where every element's rate jumps (card s66:
# 0.89 +- 0.10 µs). About 0.41 µs of it is seen as pile-up events above the beam (s62); the rest is lost before the
# histogram, where the files cannot tell rejected events from other losses (s64).
#
# So the correction is measured, not modelled: F = e^(tau r) against the recorded rate r (counts, already times the
# files' dead-time factor, over the preset count time: ``element_rates``), the form the loss was measured in. Neither
# of the clock models above is assumed, and pileup_correction's free-clock limit (r tau < 1/e) does not apply.

TAU_XSPRESS3X_S = 0.85e-6        # the seven-element Xspress3X's loss per event: s60/s61's 0.75 to 0.98 µs and s66's
SIGMA_TAU_XSPRESS3X_S = 0.12e-6  # 0.89 +- 0.10 µs. Its error: s68's spread of tau between scans and beamtimes beyond
#                                  their own errors (the owner's answer on #421, 2026-12-16: "0.12"; s66's 0.10 before)
# The Fit options' pile-up switch ('pileup' of the preference 'mca_line_options'): 'auto', the default (the owner's
# answer on #421, 2026-12-14: "on for the seven-element Xspress3X's files"), corrects the files of the detector tau
# was measured on (``measured_detector``) and leaves any other detector's uncorrected, silently, unless a tau is typed;
# True corrects every file (another detector's with a typed tau, else it says ``NO_TAU``); False corrects none.
PILEUP_DEFAULT = 'auto'
PILEUP_MODES = ('auto', True, False)
NO_TAU = ("the pile-up correction needs the detector's loss per event (tau), and it has been measured only on the "
          "beamline's seven-element Xspress3X; these spectra are from another detector. Type the detector's tau in "
          "the Fit options to correct them; until then they are not corrected.")
NO_RATES = ("the pile-up correction needs each element's count rate, read from the MCA file's per-element blocks; "
            "%d of %d spectra have none (a single-element file, or one not read per element), and their factor is 1.")


@dataclass
class Correction:
    """The pile-up correction of a series (``correction``): factors per point and element, to multiply a line's area
    by. Rates in counts per second, tau in seconds. The factor's error comes from tau's alone, so it is the same
    error for every point and element at once (fully correlated): it scales the series and bends its trend, and is
    kept apart from each point's statistical error (as Fit lines keeps the width's, #420)."""
    tau_s: float
    sigma_tau_s: float
    tau_from: str              # where tau came from, in words
    elements: list             # the detector element numbers of the columns
    rates: np.ndarray          # (P, E) each element's rate, NaN where absent or unknown
    factor: np.ndarray         # (P, E) e^(tau r); 1 where the rate is unknown
    factor_err: np.ndarray     # (P, E) r F sigma_tau; 0 where the rate is unknown
    sum_factor: np.ndarray     # (P,) the elements' factors weighted by their rates: for a line in the elements' sum
    sum_err: np.ndarray        # (P,) its error, from tau's
    n_unknown: int = 0         # points with no rate at all (factor 1)
    n_beyond: int = 0          # points with an element's rate beyond NOTE_RATE_MEASURED_CPS, where tau was not measured
    rate_noise: np.ndarray = None   # (P, E) the rates' counting noise per unit rate (element_rate_noise), as read with
                                    # them, for the per-scan check (scan_tau_for_fit, #421); None where not read
    times_s: np.ndarray = None      # (P,) the points' clock times (s), for the per-scan check's drift term (#728);
                                    # None where not read

    def settings(self):
        """What a recipe or a workbook keeps to make the correction again: tau and its error, in µs."""
        return dict(tau_us=round(self.tau_s * 1e6, 6), sigma_tau_us=round(self.sigma_tau_s * 1e6, 6))

    def span(self):
        """(lowest, highest) sum factor over the points with a rate, or (1, 1)."""
        ok = np.isfinite(self.sum_factor) & (self.sum_factor > 0)
        if not ok.any():
            return 1.0, 1.0
        return float(np.min(self.sum_factor[ok])), float(np.max(self.sum_factor[ok]))

    def words(self):
        """The command's words: ', pile-up corrected (tau 0.85 +- 0.12 us, factors 1.02 to 1.25)'."""
        lo, hi = self.span()
        return ', pile-up corrected (tau %.3g +- %.2g us, factors %.3f to %.3f)' % (
            self.tau_s * 1e6, self.sigma_tau_s * 1e6, lo, hi)

    def notice(self):
        """One line for the Messages pane: what was corrected, by how much, and the caveats."""
        lo, hi = self.span()
        ok = np.isfinite(self.sum_factor) & (self.sum_factor > 0)
        rel = self.sum_err[ok] / self.sum_factor[ok] if ok.any() else np.zeros(1)
        text = ('Fit lines, pile-up: every line multiplied by e^(tau r) per element, tau %.3g +- %.2g us (%s): '
                'factors %.3f to %.3f over the spectra. The factor\'s own error (%.1f to %.1f %%, from tau\'s, the '
                'same for every spectrum) is not in the error bars; _flu_pileup.txt gives it per spectrum.'
                % (self.tau_s * 1e6, self.sigma_tau_s * 1e6, self.tau_from, lo, hi, 100 * float(np.min(rel)),
                   100 * float(np.max(rel))))
        if self.n_unknown:
            text += ' ' + NO_RATES % (self.n_unknown, len(self.sum_factor))
        if self.n_beyond:
            text += (' %d spectra have an element above %.1f Mcps, beyond the rates tau was measured at: their factor '
                     'is extrapolated.' % (self.n_beyond, NOTE_RATE_MEASURED_CPS / 1e6))
        return text

    def rows(self):
        """[(F, sigma_F)] per point, for the sum's rows (``sum_factor``, ``sum_err``)."""
        return [(float(f), float(s)) for f, s in zip(self.sum_factor, self.sum_err)]

    def columns(self, elements):
        """A copy whose per-element columns are ``elements``, in that order (an element it lacks: rate NaN, factor 1,
        error 0). The sum's factor is kept as it was made."""
        import dataclasses
        P = len(self.sum_factor)
        idx = [self.elements.index(e) if e in self.elements else None for e in elements]

        def pick(a, fill):
            return np.array([a[:, j] if j is not None else np.full(P, fill) for j in idx], float).T.reshape(P, len(idx))
        return dataclasses.replace(self, elements=list(elements), rates=pick(self.rates, np.nan),
                                   factor=pick(self.factor, 1.0), factor_err=pick(self.factor_err, 0.0),
                                   rate_noise=None if self.rate_noise is None else pick(self.rate_noise, np.nan))


def correction(rates_cps, tau_s=None, sigma_tau_s=None, elements=None, tau_from=None, rate_noise=None, times_s=None):
    """The pile-up correction of a series whose elements count at ``rates_cps`` ((P, E) counts per second as
    ``element_rates`` gives them, NaN where an element is absent or its rate unknown; (P,) for one element).

    ``tau_s`` None: the seven-element Xspress3X's measured loss (``TAU_XSPRESS3X_S`` +- ``SIGMA_TAU_XSPRESS3X_S``);
    a number: the user's, with ``sigma_tau_s`` its error (None: 0). Each element's factor is e^(tau r), its error
    r F sigma_tau. The sum's factor is the elements' factors weighted by their rates: a line in the elements' sum is
    the sum of the elements' lines, each low by its own factor, and the rates stand in for the line's shares (a
    second-order approximation: the share of the line in each element's counts differs a little from element to
    element; the per-element fits use each element's own factor and need none). Never refuses: a point with no rate
    gets the factor 1, and is counted (``n_unknown``). ``rate_noise`` (P, E) and ``times_s`` (P,), the rates'
    counting noise and the points' clock times, are kept for the per-scan check (``scan_tau_for_fit``)."""
    r = np.asarray(rates_cps, float)
    if r.ndim == 1:
        r = r[:, None]
    if tau_s is None:
        tau, sig = TAU_XSPRESS3X_S, SIGMA_TAU_XSPRESS3X_S
        tau_from = tau_from or "measured on the beamline's seven-element Xspress3X, #631"
    else:
        tau, sig = float(tau_s), float(sigma_tau_s or 0.0)
        tau_from = tau_from or 'as set'
    ok = np.isfinite(r) & (r >= 0)
    rr = np.where(ok, r, 0.0)
    F = np.where(ok, np.exp(tau * rr), 1.0)
    dF = np.where(ok, rr * F * sig, 0.0)
    w = rr.sum(axis=1)
    has = ok.any(axis=1) & (w > 0)
    with np.errstate(invalid='ignore', divide='ignore'):
        sF = np.where(has, (rr * F).sum(axis=1) / np.where(has, w, 1.0), 1.0)
        sE = np.where(has, (rr * dF).sum(axis=1) / np.where(has, w, 1.0), 0.0)
    els = list(elements) if elements is not None else list(range(1, r.shape[1] + 1))
    beyond = int(np.sum(np.any(ok & (rr > NOTE_RATE_MEASURED_CPS), axis=1)))
    return Correction(float(tau), float(sig), tau_from, els, np.where(ok, r, np.nan), F, dF, sF, sE,
                      n_unknown=int(np.sum(~has)), n_beyond=beyond,
                      rate_noise=None if rate_noise is None else np.asarray(rate_noise, float).reshape(r.shape),
                      times_s=None if times_s is None else np.asarray(times_s, float).reshape(r.shape[0]))


MEASURED_ELEMENTS = 7     # the beamline's own Xspress3X (#U Epics mca: XSP3_7Chan) has seven elements, and its
#                           macro turns the vendor's correction on, so every block's #@DCT flag reads 'Enable' (#612,
#                           the detector session, 2026-12-14). The borrowed four-element Xspress3 writes another #@DCT
#                           layout with no flag, and the earlier one-channel set-up has one element: tau differs there
#                           (#631, card s65), and neither gets this tau by default


def _measured_file(es):
    pres = np.asarray(es.present, bool)
    dtc = np.asarray(es.dtc)
    return len(es.elements) == MEASURED_ELEMENTS and bool(pres.any()) and bool(np.all(dtc[pres] == 'Enable'))


def measured_detector(ents, elements=None):
    """True when every spectrum of ``ents`` (per spectrum its (ElementSpectra, point), None entries skipped) is from
    the detector tau was measured on: ``MEASURED_ELEMENTS`` elements, every present block's ``#@DCT`` flag 'Enable'.
    Stricter than the window's note (#656), which only says its sizes may differ on another detector. ``elements``
    is accepted for symmetry and not used: the test is of the file."""
    files = {id(e[0]): e[0] for e in ents if e is not None}
    return bool(files) and all(_measured_file(es) for es in files.values())


def correction_for_points(ents, elements=None, tau_s=None, sigma_tau_s=None, times_s=None):
    """``correction`` for the spectra on show in the main window's MCA tab: ``ents``, per spectrum its
    (ElementSpectra, point) as ``MainWindow.mcaElementSpectra`` keeps them (None where a spectrum has no per-element
    data: its factor is 1, ``n_unknown``). ``elements``: the elements in use (None: every element any spectrum has),
    in the column order of the result. Returns None when ``tau_s`` is None and the spectra are not all from the
    detector tau was measured on (``measured_detector``; ``NO_TAU`` says why). ``times_s``: per spectrum when its
    point began counting (s), kept for the per-scan check's drift term (#728)."""
    if tau_s is None and not measured_detector(ents, elements):
        return None
    use = sorted(elements) if elements else sorted({e for x in ents if x is not None for e in x[0].elements})
    rates = np.full((len(ents), len(use)), np.nan)
    noise = np.full((len(ents), len(use)), np.nan)      # #421: the rates' counting noise, for the per-scan check
    cache = {}
    for i, x in enumerate(ents):
        if x is None:
            continue
        es, p = x
        if id(es) not in cache:
            cache[id(es)] = (element_rates(es), element_rate_noise(es))
        row, krow = (a[p] for a in cache[id(es)])
        for j, e in enumerate(use):
            if e in es.elements:
                rates[i, j] = row[es.elements.index(e)]
                noise[i, j] = krow[es.elements.index(e)]
    return correction(rates, tau_s, sigma_tau_s, elements=use, rate_noise=noise, times_s=times_s)


def correct_rows(rows, corr, columns=(3, 4, 5, 6)):
    """Fit lines' rows ([frame, qz, energy, I, dI, ...] per spectrum, in ``corr``'s points' order) with the
    intensity columns ``columns`` (those a row has) times the sum's factor of their spectrum. New lists; the rows
    given are not changed."""
    out = []
    for row, f in zip(rows, corr.sum_factor):
        r = list(row)
        for c in columns:
            if c < len(r):
                r[c] = float(r[c]) * float(f)
        out.append(r)
    return out


def correct_elements_fit(fit, corr):
    """A copy of the per-element fits ``fit`` (``mcaelements_fit.ElementsFit``) with every element's line times its
    own factor at each point (``corr``, whose ``elements`` name its columns; an element it lacks keeps factor 1):

    - each element's ``area``, ``area_err``, ``height``, ``height_err``, ``I``, ``dI`` and ``background`` times F
      (a uniform loss scales the element's whole spectrum, so the fitted line's area and its statistical error scale
      exactly with it); the centre, the width and chi2 stay;
    - the combined I is the corrected elements' I added; its error the old one times the elements' factors' rms
      weighted by their errors squared;
    - the fit code's free fit of the sum (``total_I``, ``total_dI``, the ratio's denominator) times the sum's factor;
    - each element's notes gain one saying so. ``fit.total`` (the window's sum, whose rows ``correct_rows``
      corrects) and the fit results kept for the views are left as they are."""
    import copy
    import dataclasses
    if not fit.each:
        return fit
    P = len(fit.combined['I'])
    col = {e: j for j, e in enumerate(corr.elements)}
    each, flags = {}, {}
    num, den = np.zeros(P), np.zeros(P)
    for e, nums in fit.each.items():
        F = corr.factor[:P, col[e]] if e in col else np.ones(P)
        new = dict(nums)
        for k in ('area', 'area_err', 'height', 'height_err', 'I', 'dI', 'background'):
            if k in new and new[k] is not None:
                new[k] = np.asarray(new[k], float) * F
        each[e] = new
        dI = np.asarray(nums['dI'], float)
        good = np.isfinite(dI) & np.isfinite(np.asarray(nums['I'], float))
        num += np.where(good, (F * dI) ** 2, 0.0)
        den += np.where(good, dI ** 2, 0.0)
        fl = copy.copy(fit.flags.get(e, {}))
        lo, hi = float(np.nanmin(F)), float(np.nanmax(F))
        fl['notes'] = list(fl.get('notes', [])) + [
            'pile-up corrected: factor %.3f to %.3f (tau %.3g us)' % (lo, hi, corr.tau_s * 1e6)]
        flags[e] = fl
    I = np.array([each[e]['I'] for e in sorted(each)], float)
    comb_I = np.where(np.isfinite(I).any(axis=0), np.nansum(I, axis=0), np.nan)
    with np.errstate(invalid='ignore', divide='ignore'):
        scale = np.where(den > 0, np.sqrt(num / np.where(den > 0, den, 1.0)), 1.0)
    combined = dict(fit.combined, I=comb_I, dI=np.asarray(fit.combined['dI'], float) * scale)
    sF = corr.sum_factor[:P]
    tI = None if fit.total_I is None else np.asarray(fit.total_I, float) * sF
    tdI = None if fit.total_dI is None else np.asarray(fit.total_dI, float) * sF
    return dataclasses.replace(fit, each=each, flags=flags, combined=combined, total_I=tI, total_dI=tdI)


def correct_combined_areas(each, combined, corr):
    """The per-point combined area and its error of the fit code's own per-element fit (``fitcore.elements.ElementsFit``:
    ``each`` [element][point] fit results or None, in ``corr.elements``' order; ``combined`` [point] dicts with 'area'
    and 'area_err'), with each element's line times its own factor: [(area, area_err)] per point. The error is the
    old one times the factors' rms weighted by the elements' errors squared, as ``correct_elements_fit``'s."""
    out = []
    for k, c in enumerate(combined):
        area, num, den, any_ = 0.0, 0.0, 0.0, False
        for i, per in enumerate(each):
            r = per[k] if k < len(per) else None
            if r is None or not getattr(r, 'peaks', None):
                continue
            pk = r.peaks[0]
            f = float(corr.factor[k, i]) if i < corr.factor.shape[1] else 1.0
            area += f * float(pk.area)
            any_ = True
            if np.isfinite(pk.area_err):
                num += (f * float(pk.area_err)) ** 2
                den += float(pk.area_err) ** 2
        scale = np.sqrt(num / den) if den > 0 else 1.0
        out.append((area if any_ else float('nan'), float(c.get('area_err', float('nan'))) * scale))
    return out


def save_factors(name, rows, corr, header, x='qz'):
    """Write ``<name>_flu_pileup.txt`` beside ``<name>_flu.txt`` (``name`` without the suffix, as the other
    ``save_flu_*`` take it): per spectrum its x (qz, or the energy with ``x='energy'``), the sum's factor F and its
    error sigma_F, and I sigma_F / F, the intensity's error from tau (corrected rows ``rows``: [frame, qz, energy, I,
    dI, ...]). That error is the same for every spectrum at once (fully correlated), so it is kept apart from dI."""
    path = name + '_flu_pileup.txt'
    xi = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    lines = ['#' + header,
             '#pile-up factor per spectrum: tau %.4g +- %.3g us (%s); I is already multiplied by F'
             % (corr.tau_s * 1e6, corr.sigma_tau_s * 1e6, corr.tau_from),
             '#%s\tF\tsigma_F\tI_err_from_tau' % x]
    for row, (f, s) in zip(rows, corr.rows()):
        I = float(row[3])
        lines.append('%.8g\t%.8g\t%.6g\t%.6g' % (float(row[xi]), f, s, I * s / f if f else float('nan')))
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return path


# ---- Each busy scan's own tau, a check beside the correction (#421) -----------------------------------------------
# The owner's answer on #421 (2026-12-16, "0.12 + per-scan check"): each busy scan reads its own tau from its elements'
# shares, as #631's private card s68 did, and the window shows it beside the correction, flagged where the shipped tau
# does not hold for the scan. A check, not a new default: the correction keeps TAU_XSPRESS3X_S.
#
# At each point, with A_e an element's fitted line area and r_e its rate, y_e = ln A_e - mean(ln A) and x_e = r_e -
# mean(r): the beam, the sample, the monitor and the fluorescence yield are common to the elements and cancel. A loss
# e^(-tau r) at each element's own rate gives y_e = c_e - tau x_e, c_e the element's geometric share. c_e drifts over
# a scan (s68: 0.61 % against 0.18 % from noise, a beam or sample move), so it is taken constant only within blocks of
# a few consecutive busy points, and tau is the weighted slope pooled over the blocks with each block's c_e taken out.
# On #631's ten busy scans this reading (blocks of 3) gave 914 +- 10 ns pooled, and scan by scan agreed with the
# scatter peak's absolute step at the edge (s66; their difference 61 +- 92 ns, chi2/dof 1.0 over 9 scans).
#
# The rates are measured from the same counts as the lines (#727, gui man's busy synthetic scan of
# 2026-12-16): each r_e carries its counting noise, variance kappa r_e with kappa = f / t (``element_rate_noise``),
# and that noise is shared with ln A_e (covariance kappa: the line's counts are in the rate). Within a block of 3 the
# elements' rates move apart by little, so both bias the slope: the shared noise pulls it up (tau reads low by about
# kappa over the spread of x within the blocks) and the rates' own noise dilutes it. Where the rates' noise is given,
# its expected part of both sums of the slope (cross products and squares, after the same centring) is taken out
# (a method-of-moments errors-in-variables correction); without it the rates are taken as exact. On that busy scan
# (24 points of 1 s, rates 0.1 to 0.7 Mcps per element, through FluorescenceResult.fit_elements and scan_tau, 40 seeds
# per tau) a true 0.40, 0.85 and 1.30 us read at medians of 0.18, 0.40 and 0.50 us before and 0.40, 0.85 and 1.30
# us after, the pulls' SD 1.11, 0.98 and 0.92. On #631's ten busy scans (points of 10 to 26 s) the noise is 0.0 to
# 0.2 % of the rates' spread within the blocks and each scan's tau moves by 0 to +14 ns (card s75; pooled 914 -> 915
# +- 10 ns). A share drift that moves an element's whole rate within a block biases tau low with exact rates too
# (#728): the drift term below.
#
# Its error is the larger of two: the slope's (scaled by sqrt(chi2/dof) over 1) and a jackknife over the blocks (each
# left out in turn), which also carries what the slope's misses when a share drifts within a block. On 300 synthetic
# scans with a known loss each (seeds 2000 to 2299, the generator of tests/test_pileup_scan_tau.py), the pulls'
# SD was 1.10 with the slope's error alone at a realistic drift and 1.22 at ten times the drift (the error 10 to 22 %
# small), 1.06 and 0.98 with the jackknife alone, which itself fails with few blocks (2.54 with three); with the
# larger of the two, 1.00 and 0.97, and 0.94 and 1.06 on short scans of 15 and 9 points. The owner prefers an error
# that errs large to one that errs small (2026-12-04), and the larger of the two is that without a guessed factor.

SCAN_TAU_BLOCK = 3       # consecutive busy points per block (s68's "local 3")
SCAN_TAU_FLAG_Z = 2.0    # flagged where |tau_scan - tau| > 2 x hypot(its error, the correction's)

# The ring-drift term (#728; the owner's answer of 2026-12-16, "known truth first, then code"; private cards s76 to
# s80). The elements' shares drift smoothly around the seven-element Xspress3X ring during a scan (the surface falling
# or the energy sweep, #710: private cards s83 and s84 could not tell which, since both climb with time): along
# one axis across the ring, the elements on one side gain share and those opposite lose it, at up to 55 % of a share
# per hour, and the centre hardly moves. Within a block that trend moves each element's ln(area) with time while
# its rate moves with it, and the check above read tau as much as 15 of its errors off (s78). Where the scan's points
# have clock times and the columns are the seven elements, the check fits within each block a linear trend in time
# shaped as a cos around the ring, (c1 cos phi_e + c2 sin phi_e)(t - tbar), D1 zero, its axis free and its rate one
# per scan, jointly with tau; its error is the sandwich max(chi2/dof, 1) M_c^-1 M M_c^-1 of that fit (in one
# dimension exactly the error above) or the blocks' jackknife if larger. On known truth with each of s68's ten real
# busy scans' rates, clock times and errors (tau 0.85 us, 100 seeds; card s80) it reads 0.85 back with no drift and
# with each scan's measured drift (0.6 to 54 %/h), whatever its axis (pulls' means -0.15 to +0.09, SDs 0.86 to 0.97),
# where the check without it read 0.7 us low to 0.55 us high (pulls' means down to -14.8); a drift whose rate curves
# leaves at most +1.6 pulls (on the scan drifting 54 %/h), a part off the cos (one element alone, +5 %/h) at most
# -0.40. It costs precision where the drift's pattern is like the rates' (tau and the drift correlate at up to
# 0.88): the stated error 1.45 times on known truth, 1.0 to 3.9 times on the real scans. There the pooled reading
# moved from 0.915 +- 0.010 to 0.957 +- 0.017 us and the scans agree better with each other (their spread's
# chi2/dof 6.5 -> 2.1), inside the correction's 0.85 +- 0.12 us; the scatter's step at the edge (card s79, 0.84 to
# 0.88 us) and s66 (0.89 +- 0.10 us) agree. Without times, or with other columns, the check is as above.

# The Xspress3X's elements (#710's card s76: the file's channel c is the drawing's D(c)): D1 at the centre, D2 to D7
# around it 60 degrees apart. Only the differences matter (the drift's axis is fitted), so the sense does not.
XSPRESS3X_RING_DEG = {1: None, 2: 0.0, 3: 60.0, 4: 120.0, 5: 180.0, 6: 240.0, 7: 300.0}


@dataclass
class ScanTau:
    """``scan_tau``'s result. ``tau_s`` and ``sigma_tau_s`` are None only when the scan has no block to read (no two
    busy points with every element fitted); ``text`` then says why."""
    tau_s: float = None
    sigma_tau_s: float = None    # the larger of the slope's error (times sqrt(chi2/dof) over 1) and the blocks' jackknife
    sigma_from: str = ''         # which of the two it is: 'slope' or 'jackknife'
    chi2_dof: float = None
    n_points: int = 0            # busy points used (every element's area, error and rate finite, area > 0)
    n_blocks: int = 0
    n_elements: int = 0
    rate_cps: float = None       # the elements' mean rate at the busiest point used
    rate_noise_share: float = None   # the share of the rates' spread within the blocks that is their counting noise
                                     # (taken out of the slope; None where the rates' noise was not given)
    ref_tau_s: float = None      # what the correction uses, and its error
    ref_sigma_s: float = None
    z: float = None              # (tau_s - ref_tau_s) / hypot(sigma_tau_s, ref_sigma_s)
    flagged: bool = False
    drift_fitted: bool = False   # the ring-drift term was fitted with tau (#728): the seven elements and point times
    drift_per_h: float = None    # its amplitude, the cos's change of an element's share per hour (0.1: 10 %/h)
    drift_err_per_h: float = None
    drift_axis_deg: float = None     # the direction the shares grow toward (D2 at 0, D3 at 60, ...)
    text: str = ''
    tooltip: str = ''


def _centred_var(u, n):
    """The variance of each of n independent terms of variance ``u`` after their mean is taken out (and, as
    cov(y, x) of pairs, their covariance)."""
    return u * (1 - 2.0 / n) + u.sum() / n ** 2


def _yx(a, s, r, k=None):
    """One point's y, x and var(y) over its n elements (#631, s68), and the rates' counting noise's part of
    cov(y, x) and of var(x) after the same centring (``k``: kappa, ``element_rate_noise``; zeros without)."""
    n = len(a)
    la = np.log(a)
    v = (s / a) ** 2
    if k is None:
        c = vx = np.zeros(n)
    else:
        c, vx = _centred_var(k, n), _centred_var(k * r, n)
    return la - la.mean(), r - r.mean(), _centred_var(v, n), c, vx


def _pooled_slope(groups):
    """The weighted slope of y on x pooled over groups (y, x, w, c, vx), each group's weighted means taken out, with
    the expected part of the counting noise in both sums taken out: c (cov(y, x)) from the cross products and vx
    (var(x)) from the squares, each as the group's centring leaves it (sum w c - sum w^2 c / sum w). Returns (slope,
    its error, chi2/dof, the share of the squares that is noise), the error sqrt(max(chi2/dof, 1) / D) sqrt(S / D)
    with S the squares and D the squares less their noise (without noise, S = D: the slope's usual error, bit for
    bit); None without leverage, or where the noise is all of the squares."""
    num = den = raw = 0.0
    kept = []
    for y, x, w, c, vx in groups:
        sw = np.sum(w)
        ym, xm = np.sum(w * y) / sw, np.sum(w * x) / sw
        kept.append((y - ym, x - xm, w))
        sxx = np.sum(w * (x - xm) ** 2)
        num += np.sum(w * (x - xm) * (y - ym)) - (np.sum(w * c) - np.sum(w ** 2 * c) / sw)
        den += sxx - (np.sum(w * vx) - np.sum(w ** 2 * vx) / sw)
        raw += sxx
    if not raw > 0 or not den > 0:
        return None
    b = num / den
    chi = sum(np.sum(w * (yc - b * xc) ** 2) for yc, xc, w in kept)
    dof = max(sum(len(yc) for yc, _, _ in kept) - len(kept) - 1, 1)
    c2 = chi / dof
    return b, float(np.sqrt(max(c2, 1.0) / den) * np.sqrt(raw / den)), float(c2), float(1.0 - den / raw)


def _pooled_drift(groups):
    """``_pooled_slope`` with the ring-drift term (#728): groups (y, x, w, c, vx, u1, u2), u1 and u2 the element's
    cos and sin around the ring times the point's time (hours), each group's weighted means taken out of all four;
    the slope b of y on x fitted jointly with the drift's c1, c2 (per hour), #727's noise taken out of the x-x and
    x-y sums. Returns (b, its error, chi2/dof, the noise share of the x squares, c1, c2, the covariance of (b, c1,
    c2)), the covariance max(chi2/dof, 1) M_c^-1 M M_c^-1 (M the sums, M_c less the noise; in one dimension
    ``_pooled_slope``'s error); None without leverage on x or on the drift."""
    M = np.zeros((3, 3))
    rhs = np.zeros(3)
    noise_xx = unc = 0.0
    kept = []
    n = 0
    for y, x, w, c, vx, u1, u2 in groups:
        sw = np.sum(w)
        unc += np.sum(w * (u1 ** 2 + u2 ** 2))
        Z = np.column_stack([v - np.sum(w * v) / sw for v in (x, u1, u2)])
        yc = y - np.sum(w * y) / sw
        M += Z.T @ (Z * w[:, None])
        rhs += Z.T @ (w * yc)
        rhs[0] -= np.sum(w * c) - np.sum(w ** 2 * c) / sw
        noise_xx += np.sum(w * vx) - np.sum(w ** 2 * vx) / sw
        kept.append((yc, Z, w))
        n += len(y)
    Mc = M.copy()
    Mc[0, 0] -= noise_xx
    tr = M[1, 1] + M[2, 2]          # the drift's leverage: the times' spread within the blocks, not their rounding
    if not M[0, 0] > 0 or not Mc[0, 0] > 0 or not tr > 1e-9 * unc or not np.linalg.det(M[1:, 1:]) > 1e-9 * tr ** 2:
        return None
    try:
        Mi = np.linalg.inv(Mc)
    except np.linalg.LinAlgError:
        return None
    beta = Mi @ rhs
    chi = sum(np.sum(w * (yc - Z @ beta) ** 2) for yc, Z, w in kept)
    c2 = chi / max(n - len(kept) - 3, 1)
    cov = max(c2, 1.0) * Mi @ M @ Mi
    if not cov[0, 0] > 0:
        return None
    return (float(beta[0]), float(np.sqrt(cov[0, 0])), float(c2), float(1.0 - Mc[0, 0] / M[0, 0]), float(beta[1]),
            float(beta[2]), cov)


def _block_jackknife(per_block, fit=_pooled_slope):
    """The jackknife error of the pooled slope over blocks (``per_block``: each block's groups), each block left out
    in turn (``fit``: ``_pooled_slope``, or ``_pooled_drift`` with the drift term); None with fewer than three blocks
    or where a leave-one-out has no leverage."""
    n = len(per_block)
    if n < 3:
        return None
    th = []
    for i in range(n):
        f = fit([g for j, blk in enumerate(per_block) if j != i for g in blk])
        if f is None:
            return None
        th.append(f[0])
    th = np.asarray(th)
    return float(np.sqrt((n - 1) / n * np.sum((th - th.mean()) ** 2)))


def scan_tau(areas, area_errs, rates_cps, block=SCAN_TAU_BLOCK, rate_min_cps=NOTE_RATE_CPS, tau_s=None,
             sigma_tau_s=None, rate_noise=None, times_s=None, ring_deg=None):
    """A scan's own tau from its elements' shares (#421's per-scan check; #631's card s68, "local 3").

    ``areas``, ``area_errs``: (P, E) each element's fitted line area and its error at each point (any common scale:
    counts, or counts over the monitor, cancel); ``rates_cps``: (P, E) each element's rate, as the correction takes
    it (``element_rates``); ``rate_noise``: (P, E) their counting noise per unit rate (``element_rate_noise``), whose
    part of the slope is taken out (module notes above), or None to take the rates as exact (rates made without
    noise, as a synthetic scan's). A point is used where the elements' mean rate reaches ``rate_min_cps`` (0.1 Mcps,
    the high-rate note's threshold, s60's busy points) and every element has a finite area above 0, a finite error
    above 0, a finite rate and (where given) a finite noise. The used points, in scan order, are cut into blocks of ``block``; a short last block of 2
    counts, of 1 does not. Each element's share is taken constant within a block only.

    ``times_s``: (P,) each point's clock time (s; any origin), and ``ring_deg``: (E,) each column's angle around the
    detector's ring (degrees; None for the centre; ``XSPRESS3X_RING_DEG``): with both, and three or more columns on
    the ring, each element's share may also drift linearly in time within the blocks as a cos around the ring, its
    axis free and its rate one per scan, fitted with tau (#728, module notes above). Without them, or where a busy
    point has no finite time, as before (the same points either way).

    Compared with ``tau_s`` +- ``sigma_tau_s`` (None: ``TAU_XSPRESS3X_S`` +- ``SIGMA_TAU_XSPRESS3X_S``), the
    correction's: flagged where they differ by more than ``SCAN_TAU_FLAG_Z`` of their errors combined. The result
    never refuses where a block can be read: a scan with little rate spread between its elements gets a large error,
    not a refusal."""
    ref = TAU_XSPRESS3X_S if tau_s is None else float(tau_s)
    ref_sig = SIGMA_TAU_XSPRESS3X_S if sigma_tau_s is None else float(sigma_tau_s)
    a = np.asarray(areas, float)
    s = np.asarray(area_errs, float)
    r = np.asarray(rates_cps, float)
    k = None if rate_noise is None else np.asarray(rate_noise, float)
    if a.ndim != 2 or a.shape != s.shape or a.shape != r.shape or (k is not None and k.shape != a.shape):
        raise ValueError('areas, errors, rates (and their noise) must be (points, elements) arrays of one shape')
    P, E = a.shape
    t = None if times_s is None else np.asarray(times_s, float)
    ring = None if ring_deg is None else np.array([np.nan if v is None else float(v) for v in ring_deg])
    if t is not None and t.shape != (P,):
        raise ValueError('times_s must have one time per point (%d), not %s' % (P, t.shape))
    if ring is not None and ring.shape != (E,):
        raise ValueError('ring_deg must have one angle per element (%d), not %s' % (E, ring.shape))
    drift = t is not None and ring is not None and int(np.isfinite(ring).sum()) >= 3
    out = ScanTau(n_elements=E, ref_tau_s=ref, ref_sigma_s=ref_sig)
    with np.errstate(invalid='ignore'):
        good = np.isfinite(a).all(axis=1) & (a > 0).all(axis=1) & np.isfinite(s).all(axis=1) & \
            (s > 0).all(axis=1) & np.isfinite(r).all(axis=1)
        if k is not None:
            good &= np.isfinite(k).all(axis=1) & (k >= 0).all(axis=1)
        mean_r = np.where(good, np.nanmean(np.where(np.isfinite(r), r, np.nan), axis=1), np.nan)
    idx = np.flatnonzero(good & (mean_r >= rate_min_cps)) if E >= 2 else np.array([], int)
    drift = drift and bool(np.all(np.isfinite(t[idx])))
    blocks = [idx[i:i + block] for i in range(0, len(idx), block)]
    blocks = [b for b in blocks if len(b) >= 2]
    if not blocks:
        why = ('fewer than two elements' if E < 2 else
               'no two busy points (elements\' mean rate %.2f Mcps or more) with every element fitted'
               % (rate_min_cps / 1e6))
        out.text = "This scan's own tau: not read (%s)." % why
        out.tooltip = _scan_tau_tooltip(out, block, rate_min_cps)
        return out
    Y, X, V, C, VX = (np.empty((P, E)) for _ in range(5))
    for p in np.concatenate(blocks):
        Y[p], X[p], V[p], C[p], VX[p] = _yx(a[p], s[p], r[p], None if k is None else k[p])
    groups = [(Y[b, e], X[b, e], 1.0 / V[b, e], C[b, e], VX[b, e]) for b in blocks for e in range(E)]
    used = np.concatenate(blocks)
    out.n_points, out.n_blocks = int(len(used)), len(blocks)
    out.rate_cps = float(np.max(mean_r[used]))
    if drift:
        cs, sn = np.where(np.isfinite(ring), np.cos(np.radians(ring)), 0.0), \
            np.where(np.isfinite(ring), np.sin(np.radians(ring)), 0.0)
        th = (t - t[used].min()) / 3600.0
        dgroups = [g + (cs[e] * th[b], sn[e] * th[b]) for g, (b, e) in
                   zip(groups, [(b, e) for b in blocks for e in range(E)])]
        dfit = _pooled_drift(dgroups)
        if dfit is not None:
            b, err, c2, share, c1, cc2, cov = dfit
            out.drift_fitted = True
            out.rate_noise_share = None if k is None else share
            jack = _block_jackknife([dgroups[i * E:(i + 1) * E] for i in range(len(blocks))], _pooled_drift)
            out.sigma_from = 'jackknife' if jack is not None and jack > err else 'slope'
            err = max(err, jack) if jack is not None else err
            amp = float(np.hypot(c1, cc2))
            g = np.array([0.0, c1, cc2]) / max(amp, 1e-300)
            out.drift_per_h = amp
            out.drift_err_per_h = float(np.sqrt(max(g @ cov @ g, 0.0)))
            out.drift_axis_deg = float(np.degrees(np.arctan2(cc2, c1)) % 360.0)
            return _scan_tau_said(out, -b, err, c2, ref, ref_sig, block, rate_min_cps)
    fit = _pooled_slope(groups)
    if fit is None:
        moved = _pooled_slope([g[:3] + (0.0 * g[3], 0.0 * g[4]) for g in groups]) is not None
        why = ('the elements\' rates differ within its busy blocks by no more than their counting noise' if moved
               else 'the elements\' rates do not differ within its busy blocks')
        out.text = "This scan's own tau: not read (%s)." % why
        out.tooltip = _scan_tau_tooltip(out, block, rate_min_cps)
        return out
    b, err, c2, share = fit
    out.rate_noise_share = None if k is None else share
    jack = _block_jackknife([groups[i * E:(i + 1) * E] for i in range(len(blocks))])
    out.sigma_from = 'jackknife' if jack is not None and jack > err else 'slope'
    err = max(err, jack) if jack is not None else err
    return _scan_tau_said(out, -b, err, c2, ref, ref_sig, block, rate_min_cps)


def _scan_tau_said(out, tau, err, c2, ref, ref_sig, block, rate_min_cps):
    """``scan_tau``'s result with its reading: tau, error, chi2/dof, the comparison with the correction and the
    words."""
    out.tau_s, out.sigma_tau_s, out.chi2_dof = float(tau), float(err), c2
    out.z = float((out.tau_s - ref) / np.hypot(err, ref_sig))
    out.flagged = bool(abs(out.z) > SCAN_TAU_FLAG_Z)
    verdict = ('differs from the correction\'s %.2f +- %.2f us by %.1f of their errors: check it' % (
        ref * 1e6, ref_sig * 1e6, abs(out.z)) if out.flagged else
        'consistent with the correction\'s %.2f +- %.2f us' % (ref * 1e6, ref_sig * 1e6))
    drift = (' with its share drift fitted (%.0f +- %.0f %%/h)' % (100 * out.drift_per_h, 100 * out.drift_err_per_h)
             if out.drift_fitted else '')
    out.text = "This scan's own tau: %.2f +- %.2f us%s, %s." % (out.tau_s * 1e6, err * 1e6, drift, verdict)
    out.tooltip = _scan_tau_tooltip(out, block, rate_min_cps)
    return out


def _scan_tau_tooltip(res, block, rate_min_cps):
    lines = [
        "This scan's own pulse-pair loss tau, read from how its detector elements' lines part as their own count "
        "rates differ (issue #421's per-scan check; issue #631's study, step card s68). At each point, each "
        "element's ln(line area) minus the elements' mean, against its rate minus theirs: a loss e^(-tau r) at each "
        "element's own rate makes that a line of slope -tau. Each element's share of the photons drifts over a scan "
        "(the beam or the sample moving), so it is taken constant only within blocks of %d consecutive busy points, "
        "and tau is the slope pooled over the blocks. The rates are counted from the same photons as the lines, so "
        "their counting noise (shared with the lines, and the rates' own) is taken out of the slope (issue #727)"
        % block + (": here it was not given, and the rates are taken as exact." if res.rate_noise_share is None else
                   '; it was %.0f %% of the rates\' spread within the blocks here.' % (100 * res.rate_noise_share)),
        "Busy: the elements' mean rate %.2f Mcps or more, every element fitted. Its error is the larger of the "
        "slope's (scaled by sqrt(chi2/dof) where that is over 1) and a jackknife over the blocks, which also carries "
        "a share drifting within a block; on synthetic scans with a known loss that error is about right (its pulls' "
        "spread 0.94 to 1.06; 0.92 to 1.11 where the rates are counted from the lines' photons)." % (
            rate_min_cps / 1e6),
        "A check, not the correction: the correction uses %.2f +- %.2f us, measured on real scans of this detector "
        "(its error the spread between scans and beamtimes). Flagged where the two differ by more than %.0f of "
        "their errors combined: the scan, or the detector's set-up, may lose photons differently. s68 found the loss "
        "steeper above about 0.6 Mcps per element (1.02 +- 0.03 us there)." % (
            res.ref_tau_s * 1e6, res.ref_sigma_s * 1e6, SCAN_TAU_FLAG_Z),
    ]
    lines.append(
        "The elements' shares drift smoothly around the seven-element ring during a scan (the surface falling or "
        "the energy sweep; issue #710): the elements on one side gain share and those opposite lose it, at up to "
        "55 %% per hour. Where the points' clock times are known and the columns are the seven elements, each "
        "element's share may also drift "
        "linearly in time within the blocks, as a cos around the ring with its axis free and one rate per scan, "
        "fitted with tau (issue #728). On known truth with ten real busy scans' rates and times that reads tau back "
        "with or without a drift, where the check without it read up to 15 of its errors off; it costs precision "
        "where the drift's pattern is like the rates' (the error 1.0 to 3.9 times on those scans), and a drift whose "
        "rate changes within the scan is taken out only in part." + (
            ' Here: fitted, %.0f +- %.0f %% of a share per hour toward %.0f degrees (D2 at 0, D3 at 60).' % (
                100 * res.drift_per_h, 100 * res.drift_err_per_h, res.drift_axis_deg) if res.drift_fitted else
            ' Here: not fitted (no clock times, other columns than the seven, or no time spread within the blocks).'))
    if res.tau_s is not None:
        lines.append('This scan: %d busy points in %d blocks, %d elements, up to %.2f Mcps per element; chi2/dof %.1f.'
                     % (res.n_points, res.n_blocks, res.n_elements, res.rate_cps / 1e6, res.chi2_dof))
    return '\n\n'.join(lines)


def _fit_area(res):
    """A per-point fit result's line area and its error (NaN where it is absent or has no line)."""
    if res is None or not getattr(res, 'peaks', None):
        return np.nan, np.nan
    pk = res.peaks[0]
    return float(pk.area), float(pk.area_err)


def ring_of(elements):
    """Each column's angle around the Xspress3X's ring (``XSPRESS3X_RING_DEG``) where the columns ``elements`` are
    its seven elements, in any order; else None (the drift term then off, #728)."""
    try:
        nums = [int(e) for e in elements]
    except (TypeError, ValueError):
        return None
    if len(nums) != 7 or sorted(nums) != list(range(1, 8)):
        return None
    return [XSPRESS3X_RING_DEG[n] for n in nums]


def scan_tau_for_fit(fit, rates_cps, elements=None, rate_noise=None, times_s=None, **kw):
    """``scan_tau`` on per-element fits, their points in the order of ``rates_cps``' rows (P, E), and
    ``rate_noise`` (the rates' counting noise, ``element_rate_noise``: give it for rates read from the files, whose
    counts are the lines'; None takes the rates as exact), with the columns of ``rates_cps``:

    - the window's (``mcaelements_fit.ElementsFit``: ``each`` element -> arrays): ``rates_cps``' columns are
      ``elements`` (as ``correction`` takes them), and an element ``fit`` lacks leaves its column out;
    - the fit code's (``fitcore.elements.ElementsFit``: ``each`` [element][point] results or None, in the columns'
      order, ``Experiment``'s ``elements['numbers']``): a missing or failed result is a NaN area, leaving its point
      out.

    ``times_s``: (P,) the points' clock times (``Correction.times_s``): with them, and the columns the Xspress3X's
    seven elements (``ring_of``), the check fits the ring-drift term (#728).

    No fits gives the result's words and no tau."""
    if not fit.each:
        return ScanTau(text="This scan's own tau: not read (no per-element fits).")
    r = np.asarray(rates_cps, float)
    if isinstance(fit.each, dict):
        P = len(fit.combined['I'])
        use = [j for j, e in enumerate(elements) if e in fit.each]
        a = np.column_stack([np.asarray(fit.each[elements[j]]['area'], float)[:P] for j in use])
        s = np.column_stack([np.asarray(fit.each[elements[j]]['area_err'], float)[:P] for j in use])
        k = None if rate_noise is None else np.asarray(rate_noise, float)[:P, use]
        t = None if times_s is None else np.asarray(times_s, float)[:P]
        return scan_tau(a, s, r[:P, use], rate_noise=k, times_s=t,
                        ring_deg=None if t is None else ring_of([elements[j] for j in use]), **kw)
    P, E = len(fit.combined), len(fit.each)
    a, s = np.full((P, E), np.nan), np.full((P, E), np.nan)
    for i, per in enumerate(fit.each):
        for k in range(min(P, len(per))):
            a[k, i], s[k, i] = _fit_area(per[k])
    k = None if rate_noise is None else np.asarray(rate_noise, float)[:P, :E]
    t = None if times_s is None else np.asarray(times_s, float)[:P]
    ring = None if t is None or elements is None else ring_of(list(elements)[:E])
    return scan_tau(a, s, r[:P, :E], rate_noise=k, times_s=t, ring_deg=ring, **kw)
