"""The detector response of the synthetic spectra (``tests/synthetic/mca.py`` ``_response``) makes its Gaussian bins only
within ``GAUSS_BAND_SIGMA`` σ of each line (xrf-fitbench#6). Every committed run's draws come from these spectra,
so the response must give the bits of the full computation.

- It is checked against ``_reference_response``, a copy of ``_response`` as it was before, on random detectors,
  lines and calibrations.
- It is also checked on the shootout's own spectra, with the reference put in its place. The same check on an EXAFS
  scan's scatter (xrf-fitbench's ``xrf_exafs``) stays in xrf-fitbench, which imports these generators from the reader
  (#648).
- The fallback for inputs outside the band's reasoning (bin edges not increasing, a zero width) is checked too."""
import math

import numpy as np
import pytest
from scipy.special import erf, erfc, erfcx

from synthetic import mca, mca_more


def _reference_response(edges, e, n, det, out, kinds=('peak', 'tail', 'shelf', 'escape')):
    """``synthetic.mca._response`` before the band (xrf-fitbench#6), unchanged."""
    e = np.atleast_1d(np.asarray(e, float))[:, None]
    n = np.atleast_1d(np.asarray(n, float))[:, None]
    lo, hi = edges[None, :-1], edges[None, 1:]
    mid, width = 0.5 * (lo + hi), hi - lo
    sig = np.array([det.fwhm(v) for v in e[:, 0]])[:, None] / (2.0 * math.sqrt(2.0 * math.log(2.0)))
    esc = np.array([det.escape_fraction(v) for v in e[:, 0]])[:, None]
    p_peak = np.clip(1.0 - det.tail - det.shelf - esc, 0.0, 1.0)
    r2 = math.sqrt(2.0)

    def gauss(c, s):
        return 0.5 * (erf((hi - c) / (r2 * s)) - erf((lo - c) / (r2 * s)))
    out['peak'] += np.sum(n * p_peak * gauss(e, sig), axis=0)
    if det.tail > 0:
        b = det.tail_slope
        z = ((mid - e) / sig + sig / b) / r2
        a = (mid - e) / b + sig ** 2 / (2 * b ** 2)
        with np.errstate(over='ignore', invalid='ignore'):
            t = np.where(z > 0, np.exp(a - z ** 2) * erfcx(np.maximum(z, 0)), np.exp(np.minimum(a, 700)) * erfc(z))
        out['tail'] += np.sum(n * det.tail * t / (2 * b) * width, axis=0)
    if det.shelf > 0:
        sh = np.where(mid > 0, erfc((mid - e) / (r2 * sig)) / (2.0 * e), 0.0)
        out['shelf'] += np.sum(n * det.shelf * sh * width, axis=0)
    if np.any(esc > 0):
        ee = e - mca.SI_KA_KEV
        se = np.array([det.fwhm(v) for v in ee[:, 0]])[:, None] / (2.0 * math.sqrt(2.0 * math.log(2.0)))
        out['escape'] += np.sum(n * esc * gauss(ee, se), axis=0)


def _both(edges, e, n, det):
    new = {k: np.zeros(len(edges) - 1) for k in ('peak', 'tail', 'shelf', 'escape')}
    ref = {k: np.zeros(len(edges) - 1) for k in ('peak', 'tail', 'shelf', 'escape')}
    with np.errstate(all='ignore'):
        mca._response(edges, e, n, det, new)
        _reference_response(edges, e, n, det, ref)
    return new, ref


def _same(new, ref):
    for k in ref:
        assert new[k].dtype == ref[k].dtype and np.array_equal(new[k], ref[k], equal_nan=True), k
        assert np.array_equal(np.signbit(new[k]), np.signbit(ref[k])), k


@pytest.fixture
def banded(monkeypatch):
    """What each ``_gauss_rows`` call gave: True for the band, False for the full computation's fallback."""
    seen = []
    real = mca._gauss_rows

    def spy(*a):
        g = real(*a)
        seen.append(g is not None)
        return g
    monkeypatch.setattr(mca, '_gauss_rows', spy)
    return seen


def test_the_band_is_wider_than_where_erf_reaches_one():
    """Outside the band both of a bin's erf are ±1.0 exactly, so leaving the bin out changes no bit."""
    assert erf(mca.GAUSS_BAND_SIGMA / math.sqrt(2)) == 1.0 and erf(-mca.GAUSS_BAND_SIGMA / math.sqrt(2)) == -1.0
    x = np.linspace(5.0, 7.0, 20001)
    first = x[np.argmax(erf(x) == 1.0)]
    assert np.all(erf(x[x >= first]) == 1.0) and first * math.sqrt(2) < mca.GAUSS_BAND_SIGMA - 1


@pytest.mark.parametrize('seed', range(12))
def test_random_detectors_lines_and_calibrations_give_the_reference_bits(seed, banded):
    rng = np.random.default_rng([20261203, seed])
    channels = int(rng.choice([256, 660, 2048]))
    a, b = rng.uniform(-0.2, 0.2), rng.uniform(0.005, 0.02)
    q = rng.choice([0.0, rng.uniform(-2e-7, 2e-7)])
    ch = np.arange(0.5, channels + 1.0, 1.0)
    edges = (a + rng.uniform(-0.05, 0.05)) + b * (1 + rng.uniform(-0.01, 0.01)) * ch + q * ch ** 2
    det = mca.Detector(noise=rng.uniform(0.04, 0.2), tail=rng.choice([0.0, rng.uniform(0, 0.05)]),
                       tail_slope=rng.uniform(0.1, 1.0), shelf=rng.choice([0.0, rng.uniform(0, 0.01)]),
                       escape=rng.choice([0.0, 1.0, rng.uniform(0, 3)]))
    top = edges[-1]
    kind = seed % 3
    if kind == 0:                                     # one line, anywhere: below, inside or above the channels
        e = [rng.uniform(-1.0, top + 1.0)]
    elif kind == 1:                                   # a few lines, one sitting on a bin edge
        e = list(rng.uniform(0.5, top, 4)) + [edges[channels // 2]]
    else:                                             # a Compton-like grid of many sub-energies
        e0 = rng.uniform(2.0, top)
        e = list(np.arange(e0 - 3.0, e0 + 0.5, 0.004))
    n = np.exp(rng.normal(np.log(1e4), 3.0, len(e)))
    _same(*_both(edges, e, n, det))
    assert banded and all(banded)                     # the band made these, not the fallback


@pytest.mark.parametrize('tail_slope', [0.05, 0.64, 3.0])
def test_the_tail_takes_one_branch_a_channel_and_gives_the_reference_bits(tail_slope):
    """The tail's two branches (z > 0: exp · erfcx; z <= 0: exp · erfc) are now made only where each is used. Lines
    below, inside, on the edges of and above the channels, a strong tail and a shelf."""
    ch = np.arange(0.5, 2049.0, 1.0)
    edges = -0.01 + 0.01 * ch
    det = mca.Detector(noise=0.12, tail=0.05, tail_slope=tail_slope, shelf=5e-3, escape=2.0)
    lines = [-0.5, 0.0, 0.004, edges[0], edges[700], 7.0, 9.6, edges[-1], 25.0]
    _same(*_both(edges, lines, np.full(len(lines), 1e5), det))
    _same(*_both(edges, list(np.arange(5.0, 10.0, 0.004)), np.full(1250, 3.0), det))


def test_inputs_outside_the_band_reasoning_take_the_full_computation(banded):
    ch = np.arange(0.5, 101.0, 1.0)
    edges = 0.01 * ch
    det = mca.Detector(noise=0.1, tail=0.01, shelf=1e-3)
    for args in ((edges[::-1].copy(), [0.5], [1e3], det),                               # edges decreasing
                 (edges, [0.0], [1e3], mca.Detector(noise=0.0, tail=0.0, shelf=0.0)),   # zero width at 0 keV
                 (edges, [np.nan, 0.5], [1e3, 1e3], det)):                              # a line that is not a number
        banded.clear()
        _same(*_both(*args))
        assert banded and not any(banded)
    _same(*_both(edges, [5.0], [0.0], det))                                    # no photons: the band, all 0


@pytest.fixture
def reference(monkeypatch):
    def use():
        monkeypatch.setattr(mca, '_response', _reference_response)
    return use


def _spectra():
    """Spectra made afresh (none from a cache): shootout conditions of every detector feature and a Compton grid of
    Biggs' profile."""
    from fitstudies import xrf_shootout as xs
    conds = xs.conditions()
    out = [conds[k].spectrum() for k in ('hard', 'zn_cu_1', 'tail_3pc', 'shelf_0.5pc', 'escape_x3', 'hard_shells')]
    out.append(mca_more.spectrum({'Zn K': 1e4}, 1e6, mca.Beam(energy=10.0), mca.Detector(tail=0.02, shelf=2e-3)))
    return out


def test_the_shootouts_own_spectra_are_the_same_with_the_reference(reference):
    new = _spectra()
    reference()
    ref = _spectra()
    assert len(new) == len(ref)
    for s, r in zip(new, ref):
        assert s.parts.keys() == r.parts.keys()
        assert np.array_equal(s.expected, r.expected)
        for k in r.parts:
            assert np.array_equal(s.parts[k], r.parts[k]), k
