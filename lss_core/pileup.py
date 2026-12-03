"""Pulse pile-up in MCA spectra: an optional correction, and the resolving time measured from the sum peaks.

Nothing here is applied by default. The reader normalises an MCA spectrum as counts / monitor × real / live
(``fluorescence.normalise_spectrum``), which corrects the dead time but not the pile-up; a caller that wants
the pile-up correction multiplies a line's area by ``pileup_correction(rate, tau)``.

The model
---------
Dead time and pile-up are two different losses in a digital pulse processor (DPP):

- **Dead time.** While the slow (energy) channel processes a pulse, and when the pile-up rejector throws out a
  pair that its fast channel *resolves* (two pulses farther apart than the fast channel's pulse-pair resolving
  time but close enough to spoil each other's energy), the live-time clock is stopped. Real / live corrects
  this loss, and the reader already applies it.
- **Pile-up proper.** Two photons that arrive within the fast channel's pulse-pair resolving time τ are seen
  as *one* pulse. The processor records one event at (about) the summed energy and the live-time clock counts
  it as one event, so real / live does not restore the lost photon. Both photons leave their lines; one event
  appears at E1 + E2. With a 10 keV beam, elastic + elastic (20 keV), elastic + line and line + line pairs all
  land above the beam energy, where nothing else is.

Take photon arrivals during live time as Poisson at the input rate R (photons per live second), and an
extending window: a photon that arrives within τ of the previous one joins its event (Knoll, *Radiation
Detection and Measurement*, chapter 17, pulse pile-up; Statham, X-Ray Spectrometry 6 (1977), pile-up
rejection and its residual errors in energy-dispersive spectrometers; both cited from memory, not re-read).
The gaps between photons are exponential, P(gap < τ) = 1 − e^(−Rτ), so

- a photon is recorded alone (neither neighbour within τ) with probability  P0 = e^(−2Rτ);
- recorded events per live second:  r = R e^(−Rτ)  (one event starts at each gap ≥ τ);
- the fraction of recorded events that are pile-up events (two or more photons):  1 − e^(−Rτ) = 1 − r/R ≈ Rτ;
- a line's true counts N_true relate to its recorded counts by  N_rec = N_true e^(−2Rτ), so the correction is

      F = e^(2Rτ) ≈ 1 + 2Rτ.

These three are exact for the extending-window model. What one sees is r (the recorded total over the live
time, ``recorded_rate``), not R: R = −W0(−rτ)/τ with W0 the principal Lambert W (R ≈ r(1 + rτ)); this needs
rτ < 1/e. The error of F from σ_τ, with r held fixed (dR/dτ = R²/(1 − Rτ)):

      dF/dτ = 2 R F / (1 − Rτ),   σ_F = |dF/dτ| σ_τ.

σ_F is the same τ for every spectrum of a series, so it is fully correlated between them: it scales the
whole series, and should not be added to each point as if independent when a ratio or a shape is fitted.

**The counts above the beam.** A pile-up event's energy is the sum of its photons'. With q = e^(−Rτ) = r/R, a
recorded event holds k photons with probability (1 − q)^(k−1) q. Its photons are drawn from the spectrum's
own shape s(E) (normalised), so the expected fraction of recorded events in a window [E_cut, E_max) above
the beam is, to the three-photon term,

      A / N = (1 − q) q · p2 + (1 − q)² · p3,
      p2 = Σ_ij s_i s_j [E_cut ≤ E_i + E_j < E_max],   p3 the same for three photons,

with p2, p3 computed from each spectrum below the cut (``sum_fractions``). A/N ≈ rτ·p2: linear in the rate,
the slope τ·p2. The three-photon term matters where the window is cut short by the end of the axis: at a
10 keV beam on a 20 keV axis, triples (≥ 24 keV) land in the overflow bin, and leaving p3 out read τ about
0.3 % low on the synthetic series of ``tests/test_pileup.py``. ``measure_tau`` fits τ to the counts above
the beam over a series by Poisson maximum likelihood with this model, through the origin; optionally with
a constant background rate b above the beam (events per live second, A_i = N_i (…) + b T_i).

**Where it holds.** P0, r and F are exact for the model. The sum-peak fraction stops at three photons (four
or more are a share of about (Rτ)² of the pile-ups, counted with p3) and takes the shape from the recorded
spectrum rather than the true one (second order). Use it for Rτ ≲ 0.05 (5 % pile-up);
on the silicon-drift detector that prompted this (#409) the line loss at the highest rate was about 1 %
(2Rτ ≈ 0.01, Rτ ≈ 0.005). Pairs that overlap only partly can be recorded between the line and the sum
energy; they do not reach the window above the beam, so the τ measured here is the effective one for full
summing, which is the one that removes photons from their lines without a dead-time record. Photons below
the detector's threshold that pile on a line photon shift its energy a little but do not remove it, and are
not counted.
"""
from dataclasses import dataclass, field

import numpy as np

LOW_KEV = 0.5            # channels below this (the noise peak, the threshold) are not counted in the rate
MARGIN_FWHM = 3.0        # the window above the beam starts this many detector FWHM above it
MIN_ABOVE_COUNTS = 50    # fewer counts above the beam over the series: τ is not measured
MIN_RATE_RATIO = 2.0     # a smaller span of rates (max / min) over the series: τ is not measured
MIN_SPECTRA = 3
MAX_RT = 1.0 / np.e      # r·τ above this has no solution R (the extending model's recorded rate peaks there)


def input_rate(rate, tau):
    """The input rate R (photons per live second) from the recorded rate r (events per live second): the
    principal root of R e^(−Rτ) = r. τ = 0 returns r unchanged. Raises ValueError where rτ ≥ 1/e."""
    r = np.asarray(rate, dtype=float)
    tau = float(tau)
    if tau == 0.0:
        return r.copy() if r.ndim else float(r)
    y = r * tau
    if np.any(y >= MAX_RT):
        raise ValueError('pile-up: rate x tau = %.3g is at or above 1/e; the model has no input rate there'
                         % float(np.max(y)))
    from scipy.special import lambertw
    x = -np.real(lambertw(-y, 0))
    out = x / tau
    return out if out.ndim else float(out)


def pileup_correction(rate, tau, sigma_tau=0.0, recorded=True):
    """The factor F = e^(2Rτ) that multiplies a line's area (counts, or normalised counts) to restore the
    photons pile-up took from it, and its error σ_F from ``sigma_tau``.

    ``rate``: the spectrum's rate, per live second (scalar or array). By default the *recorded* rate
    (``recorded_rate``: recorded events / live time), from which the input rate R is solved; ``recorded=False``
    takes it as R itself. ``tau``: the resolving time in seconds (``measure_tau``). τ = 0 gives F = 1 and
    σ_F = 0 exactly. Returns (F, σ_F), arrays shaped like ``rate``."""
    tau = float(tau)
    r = np.asarray(rate, dtype=float)
    if tau == 0.0:
        f = np.ones_like(r)
        s = np.abs(2.0 * r) * float(sigma_tau)          # dF/dτ at τ = 0 is 2R, and R = r there
        return (f if f.ndim else float(f)), (s if s.ndim else float(s))
    R = np.asarray(input_rate(r, tau) if recorded else r, dtype=float)
    f = np.exp(2.0 * R * tau)
    if recorded:
        df = 2.0 * R * f / (1.0 - R * tau)
    else:
        df = 2.0 * R * f
    s = np.abs(df) * float(sigma_tau)
    return (f if f.ndim else float(f)), (s if s.ndim else float(s))


def correct_counts(counts, sigma, rate, tau, sigma_tau=0.0, recorded=True):
    """A line's counts (or normalised area) and error corrected for pile-up: (F·c, √((F σ)² + (c σ_F)²)).
    The σ_F part is common to every spectrum measured with the same τ (see the module docstring)."""
    f, sf = pileup_correction(rate, tau, sigma_tau, recorded)
    c = np.asarray(counts, dtype=float)
    s = np.asarray(sigma, dtype=float)
    return f * c, np.sqrt((f * s) ** 2 + (c * sf) ** 2)


def _axes(spectra, energy):
    y = np.atleast_2d(np.asarray(spectra, dtype=float))
    e = np.asarray(energy, dtype=float)
    e = np.broadcast_to(e, y.shape) if e.ndim == 1 else np.atleast_2d(e)
    if e.shape != y.shape:
        raise ValueError('pile-up: energy %s does not match the spectra %s' % (e.shape, y.shape))
    return y, e


def recorded_rate(spectra, energy, live, low_kev=LOW_KEV):
    """Recorded events per live second of each spectrum: the counts at and above ``low_kev``, without the last
    channel (often an overflow bin), over the live time (s). Use the same rate for ``pileup_correction`` as
    ``measure_tau`` used."""
    y, e = _axes(spectra, energy)
    keep = e >= low_kev
    keep[:, -1] = False
    return (y * keep).sum(axis=1) / np.asarray(live, dtype=float)


def sum_fractions(counts, energy, e_cut, e_max, low_kev=LOW_KEV):
    """(p2, p3): the chances that two, and three, photons drawn from the spectrum's shape (its counts from
    ``low_kev`` up to ``e_cut``) sum to an energy in [e_cut, e_max). The shape is put on a uniform grid of the
    channel width (from the first selected channel's energy) and convolved with itself; sums are taken at the
    grid's points, as an event's channel is the one its energy rounds to."""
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
    """``measure_tau``'s result. ``tau`` and ``sigma_tau`` are None when τ was not measured (``message`` says
    why); the correction then stays off. Per spectrum: ``rate`` (recorded, per live s), ``counts`` (recorded
    total), ``above`` (counts in the window), ``p`` and ``p3`` (two- and three-photon sum fractions), ``predicted`` (the model's counts above at
    the fitted τ, and background)."""
    tau: float = None
    sigma_tau: float = None
    message: str = ''
    background: float = None          # events per live second above the beam (only with background=True)
    sigma_background: float = None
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


def _design(tau, N, r, p2, p3):
    """Counts above per unit τ at the current τ: N [(1 − q) q p2 + (1 − q)² p3] / τ with q = r/R(τ);
    → N r p2 as τ → 0."""
    if tau <= 0:
        return N * r * p2                                # the first order, also for a small negative τ
    q = r / input_rate(r, tau)
    return N * ((1.0 - q) * q * p2 + (1.0 - q) ** 2 * p3) / tau


def _poisson_fit(A, cols, start):
    """Poisson maximum likelihood of A = X·θ (identity link) by iteratively reweighted least squares: at the
    fixed point Σ (A − μ) x_k / μ = 0, the likelihood's score. Returns θ, its covariance (inverse Fisher
    information) and Pearson χ²."""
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
    return theta, np.linalg.inv(fisher), float(np.sum((A - mu) ** 2 / mu))


def measure_tau(spectra, energy, beam_kev, live, rates=None, fwhm_kev=None, margin_fwhm=MARGIN_FWHM,
                background=False, low_kev=LOW_KEV, min_above=MIN_ABOVE_COUNTS, min_rate_ratio=MIN_RATE_RATIO):
    """The pulse-pair resolving time τ ± σ_τ (s) from a series of MCA spectra at different count rates.

    ``spectra``: raw counts, one spectrum per row (not normalised: the counts' Poisson statistics are used).
    ``energy``: the channels' energies in keV (one axis for all, or one row per spectrum). ``beam_kev``: the
    beam energy. ``live``: live times (s). ``rates``: recorded rates per live second, if the caller has better
    ones (e.g. the processor's own output count rate); by default ``recorded_rate``.

    The window above the beam runs from beam + ``margin_fwhm`` × FWHM (``fwhm_kev``; by default the silicon
    detector's at the beam energy, ``fluorescence.detector_fwhm``) to the start of the last channel, which can
    be an overflow bin and is left out. The counts there are fitted, by Poisson likelihood, to the model's
    N_i [(1 − q_i) q_i p2_i + (1 − q_i)² p3_i], q_i = r_i/R_i(τ) (module docstring), through the origin; with ``background=True`` plus b·T_i, a
    constant rate b above the beam, which is reported. Whichever is fitted, the other fit's background is
    checked and the message says if it is significant (over 3σ). σ_τ is the likelihood's, scaled by
    √(χ²/dof) when that is above 1 (never below).

    τ is not measured (``tau`` None, with the reason in ``message``) when the series has fewer than
    ``MIN_SPECTRA`` spectra, fewer than ``min_above`` counts above the beam in all, or a span of rates
    (max / min) under ``min_rate_ratio``. A τ consistent with 0, or below it, is returned as measured, with a
    word in the message: it is an honest number, and the caller decides whether to apply it."""
    y, e = _axes(spectra, energy)
    live = np.asarray(live, dtype=float).reshape(-1)
    n = y.shape[0]
    if live.shape[0] != n:
        raise ValueError('pile-up: %d live times for %d spectra' % (live.shape[0], n))
    if fwhm_kev is None:
        from .fluorescence import detector_fwhm
        fwhm_kev = detector_fwhm(beam_kev)
    e_cut = float(beam_kev) + float(margin_fwhm) * float(fwhm_kev)
    keep = e >= low_kev
    keep[:, -1] = False
    N = (y * keep).sum(axis=1)
    r = N / live if rates is None else np.asarray(rates, dtype=float).reshape(-1)
    e_max = e[:, -1].copy()                       # the last channel is out: the window ends where it starts
    if e.shape[1] > 1:
        e_max -= 0.5 * (e[:, -1] - e[:, -2])
    win = (e >= e_cut) & keep
    A = (y * win).sum(axis=1)
    pp = np.array([sum_fractions(y[i], e[i], e_cut, e_max[i], low_kev) for i in range(n)]).reshape(n, 2)
    p, p3 = pp[:, 0], pp[:, 1]
    res = TauResult(window_kev=(e_cut, float(np.min(e_max))), rate=r, counts=N, above=A, p=p, p3=p3)
    good = (live > 0) & (N > 0)
    if good.sum() < MIN_SPECTRA:
        res.message = 'pile-up: %d usable spectra; at least %d are needed' % (good.sum(), MIN_SPECTRA)
        return res
    if A[good].sum() < min_above:
        res.message = ('pile-up: %d counts above %.2f keV over the series; at least %d are needed'
                       % (A[good].sum(), e_cut, min_above))
        return res
    span = r[good].max() / max(r[good].min(), 1e-300)
    if span < min_rate_ratio:
        res.message = ('pile-up: the rates span %.2fx; at least %.1fx is needed to tell pile-up from a background'
                       % (span, min_rate_ratio))
        return res
    if np.all(p[good] <= 0):
        res.message = 'pile-up: no pair of the spectrum\'s energies sums into the window above the beam'
        return res
    Ag, Ng, rg, pg, p3g, Tg = A[good], N[good], r[good], p[good], p3[good], live[good]

    def fit(with_b):
        tau = 0.0
        for _ in range(20):                       # τ enters the design through R(τ): iterate to its fixed point
            x = _design(tau, Ng, rg, pg, p3g)
            cols = [x, Tg] if with_b else [x]
            start = [max(Ag.sum() / x.sum(), 1e-12)] + ([max(Ag.min(), 0.5) / Tg.mean()] if with_b else [])
            theta, cov, chi2 = _poisson_fit(Ag, cols, start)
            done = abs(theta[0] - tau) <= 1e-9 * max(abs(theta[0]), 1e-15)
            tau = float(theta[0])
            if done:
                break
        dof = len(Ag) - len(theta)
        return theta, cov, chi2, dof, cols

    with_b = bool(background)
    theta, cov, chi2, dof, cols = fit(with_b)
    scale = np.sqrt(chi2 / dof) if dof > 0 and chi2 > dof else 1.0
    res.tau = float(theta[0])
    res.sigma_tau = float(np.sqrt(cov[0, 0]) * scale)
    res.chi2_dof = chi2 / dof if dof > 0 else None
    pred = np.full(n, np.nan)
    pred[good] = np.column_stack(cols) @ theta
    res.predicted = pred
    words = ['pile-up: tau = %.4g +- %.2g s from %d spectra, %d counts above %.2f keV, rates %.3g to %.3g /s'
             % (res.tau, res.sigma_tau, len(Ag), Ag.sum(), e_cut, rg.min(), rg.max())]
    if res.chi2_dof is not None:
        words.append('chi2/dof %.2f%s' % (res.chi2_dof, ' (error scaled)' if scale > 1 else ''))
    if with_b:
        res.background = float(theta[1])
        res.sigma_background = float(np.sqrt(cov[1, 1]) * scale)
        words.append('background above the beam %.3g +- %.2g /s' % (res.background, res.sigma_background))
    elif len(Ag) > 2:
        other = fit(True)
        b, sb = other[0][1], np.sqrt(other[1][1, 1])
        if abs(b) > 3 * sb:
            words.append('a constant background above the beam of %.3g +- %.2g /s is significant: '
                         'consider background=True' % (b, sb))
    if res.tau <= 0:
        words.append('tau is not above 0: no pile-up seen')
    elif res.tau < 2 * res.sigma_tau:
        words.append('tau is consistent with 0')
    if rg.max() * max(res.tau, 0) >= 0.05:
        words.append('r x tau = %.3f at the highest rate: beyond the first-order range (0.05)'
                     % (rg.max() * res.tau))
    res.message = '; '.join(words)
    return res
