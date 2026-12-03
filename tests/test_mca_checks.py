"""lss_core.mca_checks (#408): SPEC's #@CHANN header against the spectrum, and a periodic pattern in the channel
widths, on synthetic spectra only (lines on a Compton-like background, 4096 channels, Poisson noise)."""
import numpy as np
import pytest

import synth
from lss_core import mca_checks as mc

N = 4096
CH = np.arange(N, dtype=float)
LINES = [(800, 9, 0.8), (1300, 12, 2.0), (1450, 13, 0.5), (2200, 10, 0.3), (2700, 2.0, 0.4), (3600, 15, 3.0)]


def _shape(rng):
    """Low-energy tail and a Compton hump behind a threshold, six lines (one narrow, sigma 2 channels), each
    moved at random by up to 20 channels."""
    s = np.exp(-CH / 900.0) + 0.6 * np.exp(-0.5 * ((CH - 3300) / 250.0) ** 2)
    s /= 1.0 + np.exp(-(CH - 60) / 3.0)
    for mu, sg, a in LINES:
        s += a * np.exp(-0.5 * ((CH - mu - rng.uniform(-20, 20)) / sg) ** 2)
    return s


def _spectrum(seed, total, pattern=None):
    rng = np.random.default_rng(seed)
    s = _shape(rng)
    if pattern is not None:                         # channel k is (1 + pattern[k mod p]) times as wide
        s = s * (1 + np.asarray(pattern)[np.arange(N) % len(pattern)])
    return rng.poisson(s / s.sum() * total)


# ---- #@CHANN -------------------------------------------------------------------------------------------------

def test_chann_right_says_nothing():
    assert mc.chann_mismatch({'Chann': [4096, 0, 4095, 1]}, 4096) == ''


def test_chann_count_wrong():
    m = mc.chann_mismatch({'Chann': [2048, 0, 4095, 1]}, 4096)
    assert 'count is 2048' in m and 'holds 4096' in m and 'first = 0' in m and '#353' in m and 'energ' in m


def test_chann_span_wrong():
    m = mc.chann_mismatch({'Chann': [4096, 1, 4095, 1]}, 4096)
    assert 'first 1 to last 4095 gives 4095' in m and 'count is' not in m and 'channel 1 to 4096' in m


def test_chann_missing_says_nothing():
    assert mc.chann_mismatch({}, 4096) == '' and mc.chann_mismatch(None, 10) == ''
    assert mc.chann_mismatch({'FirstChannel': 0}, 4096) == ''          # only the first: nothing to compare


def test_chann_reduction():
    assert 'gives 4096' not in mc.chann_mismatch({'Chann': [2048, 0, 4095, 2]}, 2048)
    m = mc.chann_mismatch({'Chann': [2048, 0, 4095, 2]}, 2048)
    assert 'disagrees' not in m and 'reduction of 2' in m


def test_reader_keeps_the_header(tmp_path):
    """mca_routines keeps #@CHANN's four numbers as Par['Chann'], not #@CHANNEL (the element)."""
    from mca_routines import mcaread
    p = tmp_path / 'one_mca'
    synth.write_mca(str(p), [np.arange(1.0, 33.0)])
    p.write_text(p.read_text().replace('#@CALIB', '#@CHANN 30 0 29 1\n#@CHANNEL 2\n#@CALIB'))
    par = mcaread(str(p)).Par[0]
    assert par['Chann'] == [30, 0, 29, 1] and par['FirstChannel'] == 0
    m = mc.chann_mismatch(par, 32)
    assert 'count is 30' in m and 'gives 30' in m


# ---- channel widths ------------------------------------------------------------------------------------------

def test_no_pattern_rarely_found():
    """Poisson noise alone: false alarms over 200 fixed seeds, 1e5 to 1e7 counts (measured 0 of 400)."""
    totals = 10 ** np.random.default_rng(7).uniform(5, 7, 200)
    found = [mc.channel_width_pattern(_spectrum(s, t))['found'] for s, t in enumerate(totals)]
    assert sum(found) <= 2                                                # at most 1 %


def test_no_pattern_at_very_high_counts():
    """1e8 counts, where a narrow line would leak into period 8 without the curvature mask."""
    r = [mc.channel_width_pattern(_spectrum(100 + s, 1e8)) for s in range(10)]
    assert sum(x['found'] for x in r) <= 1 and all(x['message'] == '' for x in r if not x['found'])


@pytest.mark.parametrize('total', [1e6, 1e7])
def test_period_4_found(total):
    truth = np.array([0.02, -0.01, -0.02, 0.01])
    for seed in range(10):
        r = mc.channel_width_pattern(_spectrum(200 + seed, total, truth))
        assert r['found'] and r['period'] == 4, r['tests']
        assert np.abs(r['amplitude'] - truth).max() < (0.005 if total < 5e6 else 0.002)
        assert r['significance'] < 1e-6 and 'every 4 channels' in r['message']


def test_period_2_reported_as_2():
    """A period-2 pattern is also a period-4 and period-8 one: the fundamental is reported."""
    for seed in range(10):
        r = mc.channel_width_pattern(_spectrum(300 + seed, 1e6, [0.02, -0.02]))
        assert r['found'] and r['period'] == 2, r['tests']
        assert r['amplitude'] == pytest.approx([0.02, -0.02], abs=0.004)


def test_series_and_first_channel():
    """A 2-D series is summed; ``first`` numbers the classes by channel number."""
    truth = [0.02, -0.01, -0.02, 0.01]
    series = np.array([_spectrum(400 + k, 2e5, truth) for k in range(10)])
    r = mc.channel_width_pattern(series)
    assert r['period'] == 4 and np.argmax(r['amplitude']) == 0
    r1 = mc.channel_width_pattern(series, first=1)                       # array index 0 is channel 1
    assert r1['period'] == 4 and np.argmax(r1['amplitude']) == 1


def test_short_or_empty_spectrum():
    assert not mc.channel_width_pattern(np.zeros(4096))['found']
    assert not mc.channel_width_pattern(np.ones(50) * 1e4)['found']
