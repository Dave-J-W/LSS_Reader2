"""MCA spectra like a real high-count sum, with a periodic pattern in the channel widths (#419).

``lss_core.fitcore.mca_checks.channel_width_pattern`` passed every synthetic test of #408 and failed on a real spectrum of
1e7 counts or more from a readout whose period-4 width pattern is known. The test spectra of #408 (Gaussian lines
of sigma 2 to 15 channels on an exponential and a Gaussian hump, every channel 1 wide but for the pattern) are
smoother than real ones at the 25 to 100 channel scale, and their channels are otherwise perfect. These are built
like a real 10 keV spectrum instead, every part through the detector, on channels whose widths also scatter:

    from synthetic import mca_widths as mw
    w = mw.make(seed=3)                     # a WidthSpectrum: the same spectrum with and without the pattern
    c = w.draw(rng, 1e8)                    # Poisson counts, 1e8 expected in all
    t = w.draw(rng, 1e8, twin=True)         # the pattern-free twin: the same photons, the same random widths
    w.truth.amplitude()                     # the class amplitudes a counts-weighted fit finds (zero mean)
    w.truth.amplitude(weights)              # the same over the channels a test used

What is in it (``make``'s defaults; each seed draws its own strengths, tails and calibration):

* **Channels.** 4096 channels of 3 eV (12.3 keV in all), each spanning its own interval of the nominal axis:
  channel i is ``1 + pattern[(i + first) mod p] * drift(i) + e_i`` wide, so its edges are the running sum of
  the widths.
  - The pattern has zero mean (the calibration holds on average). ``drift(i)`` makes its amplitude change slowly
    along the spectrum: linear from ``1 - drift`` at the first channel to ``1 + drift`` at the last (the default
    ``drift=0.3``).
  - ``e_i`` is a random width error of each channel, independent from channel to channel, of standard deviation
    ``scatter`` (0.3 % by default; 0: none): an ADC's differential non-linearity has such a part beside any
    periodic one. It is fixed by the seed, as a readout's widths are, so the twin has the same.
  Every part's counts are integrated over these true edges (``mca._response``: erf differences for the Gaussian
  photopeaks, the density at the channel's middle times its width for tails, shelves and the continuum), so a
  part carries the widths only as far as the channels do.
* **Detector.** ``mca.Detector`` with noise 0.09 keV FWHM: sigma 16 channels at 2 keV, 21 at 6.4 keV and 25 at
  10 keV (Si, Fano 0.115). Every photon has a low-energy exponential tail (5 to 25 % of it, decay 0.08 to
  0.3 keV), a flat shelf (0.2 to 1 %) and Si escape peaks (Reed's fraction): the 2 to 12 % low tail over
  0.3 to 0.65 keV and the 23 to 81 % short tail of real readouts (``docs/SYNTHETIC_DATA.md``, C52) lie within
  or near this range.
* **Lines.** The K families of Ca, Fe, Ni, Cu and Zn at xraylib's energies and intensities (``mca_more``), each
  with 10**U(-2, -0.3) of the elastic photons; Cu with 10**U(-1, 0.3), as in a Cu K XFNTR run. Then single
  lines at U(1, 9.7) keV: ``medium`` (12) with 10**U(-2.5, -1.3) of the elastic photons and ``weak`` (20) with
  10**U(-4, -2.5): other elements (Ar in air, Cl, K), escape and sum peaks, what a real spectrum of 1e7 counts or
  more shows nearly everywhere. All have the detector's width; none is narrow.
* **Scatter.** A Rayleigh peak at 10 keV and water's Compton scatter at 90 degrees from the tabulated profiles
  (``mca_more.biggs_compton``), U(1, 3) times the Rayleigh photons, the O 1s part at 0.8 of its free-atom size
  (C52's single-element readout). The O 1s part stops at E0 - 0.543 keV: the hump has an edge there, 180
  channels below the elastic, as wide as the detector makes it.
* **Continuum.** A falling low-energy background, 10**U(-1.3, -0.7) of the elastic photons with a decay of
  U(0.8, 2) keV, plus a flat floor of 1e-4 of the elastic per channel; all of it behind a noise threshold at
  0.35 keV (a logistic of 0.012 keV).
* **Calibration.** Offset U(-0.03, 0.03) keV and gain error U(-0.5, 0.5) % per seed, so that the lines fall
  differently on the classes from seed to seed.

Assumptions (an invented spectrum, not a measured one): the strengths, tails, weak lines and continuum above; a
periodic pattern fixed in channel number, with an amplitude that changes linearly; a random width scatter of
0.3 % (the size was chosen so that the check of #408 fails on these spectra as it did on the real one; it was not
measured); no pile-up, no dead time (raw Poisson counts). The truth is the widths (``truth.widths``): the pattern
a full spectral model fits is their excess over 1.
"""
from dataclasses import dataclass, field, replace

import numpy as np

from . import mca, mca_more

CHANNELS = 4096
CALIB = (0.0, 0.003, 0.0)           # keV = a + b * channel: 3 eV channels
PATTERN = (0.02, -0.01, -0.02, 0.01)  # width excess of the classes 0, 1, 2, 3 (no period-2 part)
FAMILIES = ('Ca K', 'Fe K', 'Ni K', 'Cu K', 'Zn K')
DETECTOR_NOISE = 0.09               # keV FWHM
THRESHOLD = (0.35, 0.012)           # keV: the noise threshold's position and logistic width
COMPTON_STEP = 0.005                # keV between the scattered energies that make the Compton hump


@dataclass
class WidthTruth:
    """The channels' widths and what they make. ``pattern``: the class amplitudes (zero mean) where ``drift`` is
    1; ``drift``: the factor on them per channel; ``scatter``: the random width error of each channel;
    ``widths``: 1 + pattern[(i + first) mod period] * drift[i] + scatter[i]; ``twin``: the expected counts per
    channel without the pattern (sum 1; the same random widths), the weights of ``amplitude``."""
    pattern: np.ndarray
    period: int
    first: int
    drift: np.ndarray
    scatter: np.ndarray
    widths: np.ndarray
    twin: np.ndarray

    def amplitude(self, weights=None, widths=None):
        """Each class's fractional excess of counts over the classes' mean, as a fit of a constant pattern finds it
        on these channels: sum of u (width - 1) over the class / sum of u, with u the pattern-free counts times
        ``weights`` (None: every channel), less the mean over the classes. ``widths``: other widths than the
        truth's (``periodic`` for the pattern alone)."""
        u = self.twin if weights is None else self.twin * np.asarray(weights, float)
        w = self.widths if widths is None else np.asarray(widths, float)
        k = (np.arange(len(u)) + self.first) % self.period
        x = np.array([np.sum(u[k == j] * (w[k == j] - 1.0)) / np.sum(u[k == j]) for j in range(self.period)])
        return x - x.mean()

    @property
    def periodic(self):
        """The widths the periodic pattern alone makes (no random part)."""
        return self.widths - self.scatter


@dataclass
class WidthSpectrum:
    """Expected counts (sum 1) with the pattern (``expected``) and without (``truth.twin``), and what made them."""
    expected: np.ndarray
    truth: WidthTruth
    energy: np.ndarray                  # nominal keV of each channel
    sigma_channels: dict                # main line or peak: the detector's sigma there, in channels
    photons: dict = field(default_factory=dict)

    def draw(self, rng, total, twin=False):
        """Poisson counts (float array) with ``total`` expected in all; ``twin``: the pattern-free spectrum."""
        s = self.truth.twin if twin else self.expected
        return rng.poisson(s * float(total)).astype(float)


def widths(channels=CHANNELS, pattern=PATTERN, drift=0.3, first=0):
    """(widths, drift factor, zero-mean pattern) per channel: 1 + pattern[(i + first) mod p] * g(i), g linear from
    1 - drift to 1 + drift. ``pattern`` None: every width 1 (and the pattern (0,))."""
    i = np.arange(channels, dtype=float)
    g = 1.0 + drift * (2.0 * i / max(channels - 1, 1) - 1.0)
    if pattern is None:
        return np.ones(channels), g, np.zeros(1)
    a = np.asarray(pattern, float)
    a = a - a.mean()
    return 1.0 + a[(np.arange(channels) + first) % len(a)] * g, g, a


def _parts(edges, beam, det, families, elastic, continuum, weak):
    """Expected counts per channel of everything, on channels with true edges ``edges`` (keV)."""
    n = len(edges) - 1
    acc = {k: np.zeros(n) for k in ('peak', 'tail', 'shelf', 'escape')}
    photons, es, ns = {}, [], []
    for key, ph in families.items():
        for name, e, f in mca_more.family_lines(key, beam.energy):
            es.append(e)
            ns.append(ph * f)
        photons[key] = ph
    es, ns = es + list(weak[0]) + [beam.energy], ns + list(weak[1]) + [elastic]
    photons['single lines'] = float(np.sum(weak[1]))
    photons['Rayleigh'] = elastic
    mca._response(edges, es, ns, det, acc)               # every line at once: one detector
    nc = elastic * beam.compton_ratio
    e1 = np.arange(beam.compton - 3.0, beam.energy, COMPTON_STEP)
    val, core = mca_more.biggs_compton(beam, e1)
    mca._response(edges, e1, nc * (val + core) * COMPTON_STEP, det, acc)
    photons['Compton'] = float(np.sum(nc * (val + core) * COMPTON_STEP))
    lo, hi = edges[:-1], edges[1:]
    mid, width = 0.5 * (lo + hi), hi - lo
    b_lo, decay, floor = continuum
    t0, tw = THRESHOLD
    dens = (b_lo / decay * np.exp(-mid / decay) + floor) / (1.0 + np.exp(-(mid - t0) / tw))   # per keV
    cont = dens * width
    photons['continuum'] = float(cont.sum())
    return sum(acc.values()) + cont, photons


def make(seed=0, channels=CHANNELS, pattern=PATTERN, drift=0.3, first=0, scatter=0.003, weak=20, medium=12,
         calib=CALIB, families=FAMILIES, beam_kev=10.0):
    """A ``WidthSpectrum`` drawn from ``seed`` (the module docstring). ``pattern``: the width excess per class
    (made zero-mean; None: no periodic pattern, ``expected`` then equals the twin); ``drift``: its linear change;
    ``first``: the class of array index 0; ``scatter``: the standard deviation of each channel's random width
    error; ``weak``, ``medium``: how many weak and medium single lines. The random widths and everything else
    come from ``seed`` alone, so a pattern or a drift changes nothing else."""
    rng = np.random.default_rng(seed)
    det = mca.Detector(noise=DETECTOR_NOISE, tail=rng.uniform(0.05, 0.25), tail_slope=rng.uniform(0.08, 0.3),
                       shelf=rng.uniform(0.002, 0.01), escape=1.0)
    beam = replace(mca.Beam(energy=beam_kev, angle=90.0), compton_ratio=rng.uniform(1.0, 3.0), core_scale=0.8)
    elastic = 1.0
    fam = {}
    for key in families:
        lo, hi = (-1.0, 0.3) if key == 'Cu K' else (-2.0, -0.3)
        fam[key] = elastic * 10 ** rng.uniform(lo, hi)
    continuum = (elastic * 10 ** rng.uniform(-1.3, -0.7), rng.uniform(0.8, 2.0), 1e-4 * elastic / calib[1])
    offset, gain = rng.uniform(-0.03, 0.03), rng.uniform(-0.005, 0.005)
    weak_lines = (rng.uniform(1.0, beam_kev - 0.3, weak + medium),
                  elastic * 10 ** np.r_[rng.uniform(-4.0, -2.5, weak), rng.uniform(-2.5, -1.3, medium)])
    e = np.random.default_rng([seed, 419]).standard_normal(channels) * scatter
    a, b, q = calib
    w, g, pat = widths(channels, pattern, drift, first)
    w = np.maximum(w + e, 0.5)

    def edges(width):
        u = 0.5 + np.concatenate([[0.0], np.cumsum(width)])          # channel i spans u_i to u_(i+1)
        return (a + offset) + b * (1 + gain) * u + q * u ** 2

    twin, photons = _parts(edges(np.maximum(1.0 + e, 0.5)), beam, det, fam, elastic, continuum, weak_lines)
    if pattern is None:
        expected = twin.copy()
    else:
        expected, _ = _parts(edges(w), beam, det, fam, elastic, continuum, weak_lines)
    u = np.arange(1, channels + 1, dtype=float)
    energy = a + b * u + q * u ** 2
    sig = {}
    for key in list(families) + ['Rayleigh']:
        en = beam_kev if key == 'Rayleigh' else mca_more.main_line(key, beam_kev)[0]
        sig[key] = det.fwhm(en) / 2.354820045 / (b * (1 + gain))
    truth = WidthTruth(pat, len(pat), first, g, e, w, twin / twin.sum())
    return WidthSpectrum(expected / expected.sum(), truth, energy, sig, photons)
