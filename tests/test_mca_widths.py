"""The channel-width test on spectra like a real high-count sum (#419), from ``synthetic.mca_widths``:
lines of sigma 15 to 25 channels with low-energy tails, a Compton hump with an edge, 1e7 to 1e9 counts, a period-4
width pattern whose size drifts, and a random width scatter of 0.3 % beside it.

Before: ``fitstudies/mca_checks_before_419.py``, the check as it was at ad0c255, fails on them as it failed on the
real spectrum. Its curvature-significance mask eats more channels the more counts there are; with that mask off,
its dispersion check refuses the raw counts; with the refusal bypassed as well, it reports period 8 for the
period-4 pattern and finds periods 2 and 3 significant.

After: ``lss_core.fitcore.mca_checks`` finds period 4 with the right amplitude at 1e7 to 1e9 counts, never 8, refuses
none, and reports nothing on the pattern-free twins. ``python -m fitstudies.mca_width_study`` measures it on 200
seeds per count level; the slow test here repeats its false-alarm count.
"""
import os
import re

import numpy as np
import pytest

from fitstudies import mca_checks_before_419 as old
from lss_core.fitcore import mca_checks as mc
from synthetic import mca_widths as mw

LEVELS = (1e7, 1e8, 1e9)
LEVEL = 1e-3 / 4                                    # the test's Bonferroni level over its four periods


@pytest.fixture(scope='module')
def spectra():
    return {s: mw.make(s) for s in range(4)}


@pytest.fixture(scope='module')
def plain():
    """The same seeds without the random width scatter."""
    return {s: mw.make(s, scatter=0.0) for s in range(4)}


def _draw(w, seed, j, kind):
    return w.draw(np.random.default_rng([seed, j, kind]), LEVELS[j], twin=kind > 0)


def _old_kept(c, z=5.0):
    return int(old._mask(c, old._smooth(c, old._LCM), 20.0, 0.3, z, 1.0).sum())


# ---- before -----------------------------------------------------------------------------------------------------

def test_before_the_mask_eats_the_channels(spectra):
    """The old mask keeps under half the channels at 1e7 and fewer at every tenfold (200 seeds: 39 %, 30 %, 22 %
    median); the new one keeps over 90 % at every level."""
    for s, w in spectra.items():
        kept = [_old_kept(_draw(w, s, j, 0)) for j in range(3)]
        assert kept[0] < 0.55 * mw.CHANNELS and kept[0] > kept[1] > kept[2], kept
        assert kept[2] < 0.4 * mw.CHANNELS
        for j in range(3):
            r = mc.channel_width_pattern(_draw(w, s, j, 0))
            assert np.sum(r['weights'] > 0) > 0.9 * mw.CHANNELS


def test_before_without_the_mask_it_refuses(spectra):
    """Mask off: the old dispersion (a lag-24 fourth difference) sees the spectrum's structure and the random
    widths, 3 to 900 times Poisson's (200 seeds), and the raw counts are refused as scaled."""
    for s, w in spectra.items():
        for j in range(3):
            r = old.channel_width_pattern(_draw(w, s, j, 0), max_curvature_z=np.inf)
            assert r['refused'] and 'look scaled' in r['message'] and r['dispersion'] > 3.0


def test_before_bypassed_it_reports_8_and_spurious_periods(spectra):
    """Mask off and refusal bypassed (variance_scale=1) at 1e9: period 8 for the period-4 pattern (177 of 200
    seeds), and periods 2 and 3 below the Bonferroni level (86 and 137 of 200), the real spectrum's symptoms."""
    rs = [old.channel_width_pattern(_draw(w, s, 2, 0), max_curvature_z=np.inf, variance_scale=1.0)
          for s, w in spectra.items()]
    assert sum(r['period'] == 8 for r in rs) >= 3
    assert any(r['tests'][2][2] < LEVEL for r in rs) and sum(r['tests'][3][2] < LEVEL for r in rs) >= 3


# ---- after ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('j', range(3))
def test_period_4_found_with_its_amplitude(spectra, j):
    """Period 4 at every level, never 8, with the amplitude a fit of a constant pattern finds over the channels
    used (200 seeds: largest class error 0.0025, 0.0011, 0.0008 at 1e7, 1e8, 1e9)."""
    tol = (0.003, 0.0015, 0.001)[j]
    for s, w in spectra.items():
        r = mc.channel_width_pattern(_draw(w, s, j, 0))
        assert r['found'] and r['period'] == 4 and not r['refused'], r['tests']
        want = w.truth.amplitude(r['weights'], widths=w.truth.periodic)
        assert np.abs(r['amplitude'] - want).max() < tol
        assert r['significance'] < 1e-12 and 'every 4 channels' in r['message']


@pytest.mark.parametrize('j', range(3))
def test_twins_are_quiet(spectra, plain, j):
    """The pattern-free twins (the same random widths) and twins without width scatter: nothing found, nothing
    refused, the dispersion near 1."""
    for s, w in spectra.items():
        for kind, spec in ((1, w), (2, plain[s])):
            r = mc.channel_width_pattern(_draw(spec, s, j, kind))
            assert not r['found'] and not r['refused'] and r['message'] == '', (s, kind, r['tests'])
            assert 0.5 < r['dispersion'] < 1.5


def test_width_scatter_measured_at_high_counts(spectra, plain):
    """At 1e9 the random width scatter (0.3 %) is measured (200 seeds: 0.22 to 0.37 %), and said; without it, 0."""
    for s, w in spectra.items():
        r = mc.channel_width_pattern(_draw(w, s, 2, 0))
        assert r['width_scatter'] == pytest.approx(0.003, rel=0.3)
        assert 'scatter at random by about 0.' in r['message']
        r0 = mc.channel_width_pattern(_draw(plain[s], s, 2, 2))
        assert r0['width_scatter'] == 0.0


def test_scaled_counts_still_refused(spectra):
    """Twice the counts are refused at 1e7 and 1e8 (30 of 30 seeds each; 21 of 30 at 1e9, where no channel has
    few counts and the low-count scale is an extrapolation); with variance_scale=2 the pattern is found."""
    for s, w in spectra.items():
        for j in range(2):
            r = mc.channel_width_pattern(2 * _draw(w, s, j, 1))
            assert r['refused'] and 'look scaled' in r['message'] and r['dispersion'] > 1.4
        r = mc.channel_width_pattern(2 * _draw(w, s, 1, 0), variance_scale=2.0)
        assert r['found'] and r['period'] == 4 and not r['refused']


def test_first_channel_numbers_the_classes():
    w = mw.make(7, first=1)                         # array index 0 is channel 1
    r = mc.channel_width_pattern(_draw(w, 7, 1, 0), first=1)
    assert r['period'] == 4
    assert np.abs(r['amplitude'] - w.truth.amplitude(r['weights'], widths=w.truth.periodic)).max() < 0.0015


def test_fit_lines_does_not_call_the_width_test():
    """Fit lines (``lss_core.fitcore.fluorescence``) and the other fit modules do not call it; turning it on is not part of
    #419."""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lss_core', 'fitcore')
    for name in os.listdir(root):
        if name.endswith('.py') and name != 'mca_checks.py':
            with open(os.path.join(root, name), encoding='utf-8') as f:
                assert not re.search(r'channel_width_pattern', f.read()), name


@pytest.mark.slow
@pytest.mark.parametrize('j', range(3))
def test_false_alarms_on_200_twins(j):
    """200 twins at each level (with the random widths; fitstudies.mca_width_study: 0 of 200 at each): at most 2,
    so that a rate of 1e-3 (the test's nominal level) passes 99.9 % of the time."""
    found = 0
    for s in range(200):
        w = mw.make(s)
        found += mc.channel_width_pattern(w.draw(np.random.default_rng([s, j, 1]), LEVELS[j], twin=True))['found']
    assert found <= 2
