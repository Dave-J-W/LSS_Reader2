"""Physics invariants of ``synthetic.mca_widths`` (#419): the channels' widths, the twin, and what the
counts carry of them."""
import numpy as np
import pytest

from synthetic import mca_widths as mw


@pytest.fixture(scope='module')
def spec():
    return mw.make(3)


@pytest.fixture(scope='module')
def plain():
    """The same seed without the periodic pattern."""
    return mw.make(3, pattern=None)


def test_sums_are_normalised(spec):
    assert spec.expected.sum() == pytest.approx(1.0, abs=1e-12)
    assert spec.truth.twin.sum() == pytest.approx(1.0, abs=1e-12)
    assert np.all(spec.expected > 0) and np.all(spec.truth.twin > 0)


def test_the_widths(spec):
    """1 + pattern * drift + scatter: a zero-mean pattern whose size changes linearly, a random part of the stated
    size, independent from channel to channel."""
    t = spec.truth
    a = np.asarray(mw.PATTERN) - np.mean(mw.PATTERN)
    assert np.allclose(t.pattern, a) and t.period == 4
    assert t.drift[0] == pytest.approx(0.7) and t.drift[-1] == pytest.approx(1.3)
    assert np.allclose(np.diff(t.drift, 2), 0.0, atol=1e-12)
    i = np.arange(mw.CHANNELS)
    assert np.allclose(t.periodic, 1.0 + a[i % 4] * t.drift, atol=1e-12)
    assert abs(np.mean(t.periodic - 1.0)) < 1e-5
    assert np.std(t.scatter) == pytest.approx(0.003, rel=0.05)
    assert abs(np.corrcoef(t.scatter[1:], t.scatter[:-1])[0, 1]) < 0.05
    assert np.allclose(t.widths, t.periodic + t.scatter)


def test_first_shifts_the_classes():
    w, _, a = mw.widths(pattern=mw.PATTERN, drift=0.0, first=1)
    assert np.allclose(w[:4] - 1.0, a[[1, 2, 3, 0]])


def test_twin_is_the_spectrum_without_the_pattern(spec, plain):
    """The same seed: the same photons, the same random widths; pattern None gives the twin itself."""
    assert np.allclose(plain.expected, plain.truth.twin)
    assert np.allclose(spec.truth.twin, plain.expected, rtol=1e-12, atol=0)
    assert np.allclose(spec.truth.scatter, plain.truth.scatter)
    assert spec.photons == plain.photons


def test_counts_carry_the_widths(spec):
    """Each channel's counts are its width times the density there: expected / twin is the widths' ratio, to
    the shift of the edges the pattern's running sum makes (at most a few hundredths of a channel)."""
    t = spec.truth
    ratio = spec.expected / t.twin
    want = t.widths / (1.0 + t.scatter)
    inner = slice(200, mw.CHANNELS - 200)
    assert np.median(np.abs(ratio[inner] / want[inner] - 1.0)) < 3e-4
    assert np.corrcoef(ratio[inner], want[inner])[0, 1] > 0.99


def test_random_widths_are_in_the_twin():
    """The twin with width scatter over the one without: 1 + e, normalised, but for a smooth part. The random
    widths' running sum moves the edges (by up to 0.17 channel here), which changes the counts on a line's
    flanks slowly along the spectrum; channel to channel, the ratio is 1 + e."""
    with_e, without = mw.make(5), mw.make(5, scatter=0.0)
    r = with_e.truth.twin / without.truth.twin
    e = with_e.truth.scatter
    inner = slice(200, mw.CHANNELS - 200)
    d = r / np.mean(r[inner]) - 1.0 - e
    assert np.median(np.abs(d[inner])) < 2e-4
    rough = d - np.convolve(d, np.ones(25) / 25, mode='same')     # what changes from channel to channel
    assert np.std(rough[inner]) < 2e-4
    assert np.all(without.truth.scatter == 0.0)


def test_lines_are_wide(spec):
    """No line narrower than the detector makes it: sigma 15 to 26 channels from Ca K to the elastic."""
    s = spec.sigma_channels
    assert set(s) == set(mw.FAMILIES) | {'Rayleigh'}
    assert all(15.0 < v < 26.0 for v in s.values())
    assert s['Ca K'] < s['Cu K'] < s['Rayleigh']


def test_amplitude_is_the_drift_weighted_pattern(spec):
    """A fit of a constant pattern finds each class's amplitude times the counts-weighted mean drift."""
    t = spec.truth
    amp = t.amplitude(widths=t.periodic)
    gbar = np.sum(t.twin * t.drift) / np.sum(t.twin)
    assert np.allclose(amp, t.pattern * gbar, atol=2e-5)
    w = np.zeros(mw.CHANNELS)
    w[:1000] = 1.0                                  # the low channels only: a smaller drift there
    low = t.amplitude(w, widths=t.periodic)
    assert np.all(np.abs(low) < np.abs(amp))
    assert np.allclose(np.sum(low), 0.0, atol=1e-12)


def test_draw_is_poisson(spec):
    rng = np.random.default_rng(0)
    c = spec.draw(rng, 1e7)
    assert np.all(c == np.round(c)) and abs(c.sum() - 1e7) < 5 * np.sqrt(1e7)
    t = spec.draw(rng, 1e7, twin=True)
    assert abs(t.sum() - 1e7) < 5 * np.sqrt(1e7)
    z = (c - 1e7 * spec.expected) / np.sqrt(1e7 * spec.expected)
    assert np.std(z) == pytest.approx(1.0, abs=0.05)
