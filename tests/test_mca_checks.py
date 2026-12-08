"""lss_core.fitcore.mca_checks (#408): SPEC's #@CHANN header against the spectrum, and a periodic pattern in the channel
widths, on synthetic spectra only (lines on a Compton-like background, 4096 channels, Poisson noise)."""
import numpy as np
import pytest
from scipy import stats

import synth
from lss_core.fitcore import mca_checks as mc

N = 4096
CH = np.arange(N, dtype=float)
LINES = [(800, 9, 0.8), (1300, 12, 2.0), (1450, 13, 0.5), (2200, 10, 0.3), (2700, 2.0, 0.4), (3600, 15, 3.0)]
LEVEL = 1e-3 / 4                                    # the default alpha over the four periods (Bonferroni)


def _background():
    s = np.exp(-CH / 900.0) + 0.6 * np.exp(-0.5 * ((CH - 3300) / 250.0) ** 2)
    return s / (1.0 + np.exp(-(CH - 60) / 3.0))


def _shape(rng):
    """Low-energy tail and a Compton hump behind a threshold, six lines (one narrow, sigma 2 channels), each
    moved at random by up to 20 channels."""
    s = _background()
    for mu, sg, a in LINES:
        s += a * np.exp(-0.5 * ((CH - mu - rng.uniform(-20, 20)) / sg) ** 2)
    return s


def _draw(rng, s, total, pattern=None):
    if pattern is not None:                         # channel k is (1 + pattern[k mod p]) times as wide
        s = s * (1 + np.asarray(pattern)[np.arange(N) % len(pattern)])
    return rng.poisson(s / s.sum() * total)


def _spectrum(seed, total, pattern=None):
    rng = np.random.default_rng(seed)
    return _draw(rng, _shape(rng), total, pattern)


def _flat(seed, total):
    """A smooth falling spectrum with counts down to channel 0 (no threshold), for the end channels."""
    s = np.exp(-CH / 2000.0)
    return np.random.default_rng(seed).poisson(s / s.sum() * total).astype(float)


def _narrow_lines(seed, total, pattern=None):
    """Four lines of sigma 1 channel, 0.5 to 1 times the background high, on the test's background."""
    rng = np.random.default_rng(seed)
    s = _background()
    for mu in (1000, 1700, 2400, 3000):
        mu = mu + rng.uniform(-20, 20)
        s = s + rng.uniform(0.5, 1.0) * np.interp(mu, CH, s) * np.exp(-0.5 * ((CH - mu) / 1.0) ** 2)
    return _draw(rng, s, total, pattern)


# ---- #@CHANN -------------------------------------------------------------------------------------------------

def test_chann_right_says_nothing():
    assert mc.chann_mismatch({'Chann': [4096, 0, 4095, 1]}, 4096) == ''


def test_chann_count_wrong():
    m = mc.chann_mismatch({'Chann': [2048, 0, 4095, 1]}, 4096)
    assert 'count is 2048' in m and 'holds 4096' in m and 'first = 0' in m and '#353' in m and 'energ' in m


def test_chann_span_wrong():
    m = mc.chann_mismatch({'Chann': [4096, 1, 4095, 1]}, 4096)
    assert 'first 1 to last 4095 gives 4095' in m and 'count is' not in m and 'first = 1 (#353), 1 to 4096' in m


def test_chann_missing_says_nothing():
    assert mc.chann_mismatch({}, 4096) == '' and mc.chann_mismatch(None, 10) == ''
    assert mc.chann_mismatch({'FirstChannel': 0}, 4096) == ''          # only the first: nothing to compare


def test_chann_reduction():
    assert 'gives 4096' not in mc.chann_mismatch({'Chann': [2048, 0, 4095, 2]}, 2048)
    m = mc.chann_mismatch({'Chann': [2048, 0, 4095, 2]}, 2048)
    assert 'disagrees' not in m and 'reduction of 2' in m
    assert 'unreduced channels 0, 2, ..., 4094' in m and 'one by one (0, 1, ..., 2047)' in m
    m = mc.chann_mismatch({'Chann': [2048, 0, 4095, 2]}, 4096)                # wrong under the reduction
    assert 'gives 2048' in m and '0 to 4095' in m and '0, 2, ..., 8190' in m


def test_chann_reduction_not_positive():
    """A reduction of 0 or below is taken as 1, and the message says so."""
    m = mc.chann_mismatch({'Chann': [4096, 0, 4095, 0]}, 4096)
    assert 'reduction of 0, which is not possible; it is taken as 1' in m and 'disagrees' not in m
    m = mc.chann_mismatch({'Chann': [4096, 0, 4095, -2]}, 4000)
    assert 'taken as 1' in m and 'gives 4096' in m


def test_chann_short_or_partly_unreadable():
    """The count is compared whenever it is there; first to last only when both are."""
    m = mc.chann_mismatch({'Chann': [1000]}, 4096)
    assert 'count is 1000' in m and 'gives' not in m and '#@CHANN 1000 ? ? ?' in m
    assert mc.chann_mismatch({'Chann': [4096]}, 4096) == ''
    assert mc.chann_mismatch({'Chann': [4096, 0, None, 1]}, 4096) == ''
    m = mc.chann_mismatch({'Chann': [4096, 0, 4095, None]}, 2048)
    assert 'count is 4096' in m and 'gives 4096' in m
    assert mc.chann_mismatch({'Chann': [None, None, None, None]}, 10) == ''
    assert mc.chann_mismatch({'Chann': '4096 0 4095 1'}, 10) == ''         # not the reader's list: ignored


def test_chann_series():
    """Over a series: each message once, with how many spectra it concerns when not all."""
    good, bad = {'Chann': [32, 0, 31, 1]}, {'Chann': [30, 0, 29, 1]}
    assert mc.chann_series([good, good, None, {}], [32, 32, 32, 32]) == ''
    m = mc.chann_series([bad, good, bad], [32, 32, 32])
    assert m.count('disagrees') == 1 and m == mc.chann_mismatch(bad, 32) + ' (2 of 3 spectra)'
    assert mc.chann_series([bad, bad], [32, 32]) == mc.chann_mismatch(bad, 32)
    m = mc.chann_series([good, good], [32, 30])                     # the spectrum's own count
    assert m == mc.chann_mismatch(good, 30) + ' (1 of 2 spectra)'
    assert mc.chann_series([], []) == ''


def test_script_reports_the_header(tmp_path):
    """Experiment.fluorescence keeps what the headers say in ``checks`` (#408): the synthetic files have none,
    then the same files with a #@CHANN that disagrees with their 512 channels."""
    import glob
    from lss_core.experiment import Experiment
    scans = range(1, len(synth.XF_QZ) + 1)
    spec, _ = synth.make_xfntr_dataset(tmp_path / 'plain')
    assert Experiment(spec).fluorescence(scans, window=(5.6, 7.2)).checks == ''
    spec, _ = synth.make_xfntr_dataset(tmp_path / 'chann')
    for p in glob.glob(str(tmp_path / 'chann' / 'vortex' / '*_mca')):
        with open(p) as f:
            text = f.read()
        with open(p, 'w') as f:
            f.write(text.replace('#@CALIB', '#@CHANN 500 0 499 1\n#@CALIB'))
    m = Experiment(spec).fluorescence(scans, window=(5.6, 7.2)).checks
    assert m.startswith('#@CHANN 500 0 499 1 disagrees') and 'holds 512' in m and 'spectra)' not in m


WIDTHS = np.array([0.02, -0.01, -0.02, 0.01])         # channel k is (1 + WIDTHS[k mod 4]) times as wide


def _patterned_xfntr(seed):
    """synth.xfntr_spectrum as Poisson counts on a smooth background, the widths repeating every 4 channels."""
    plain = synth.xfntr_spectrum

    def spectrum(qz):
        raw, line = plain(qz)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        mean = (raw + 300.0 * np.exp(-ch / 400.0) + 50.0) * (1 + WIDTHS[ch % 4])
        return np.random.default_rng([seed, int(round(qz * 1e4))]).poisson(mean).astype(float), line
    return spectrum


def test_script_reports_the_widths(tmp_path, monkeypatch):
    """Experiment.fluorescence runs the width test on the raw counts' sum, as Fit lines does (#458): said in
    ``checks`` when it finds a period, the whole result in ``width``; the plain synthetic files say nothing."""
    from lss_core.experiment import Experiment
    scans = range(1, len(synth.XF_QZ) + 1)
    spec, _ = synth.make_xfntr_dataset(tmp_path / 'plain')
    r = Experiment(spec).fluorescence(scans, window=(5.6, 7.2))
    assert r.checks == '' and not r.width['found'] and not r.width['refused']
    monkeypatch.setattr(synth, 'xfntr_spectrum', _patterned_xfntr(458))
    spec, _ = synth.make_xfntr_dataset(tmp_path / 'widths')
    r = Experiment(spec).fluorescence(scans, window=(5.6, 7.2))
    assert r.checks.startswith('The channel widths repeat every 4 channels') and r.width['period'] == 4
    assert np.abs(r.width['amplitude'] - WIDTHS).max() < 0.004              # classes from channel 1, as the energies


def test_width_check_not_made():
    from lss_core.experiment import width_check
    assert width_check([], {}) == ('', None)
    assert width_check([np.ones(600), np.ones(500)], {}) == ('', None)       # spectra of different lengths
    said, r = width_check([np.ones(600) * 1.5], {})
    assert r['refused'] and said.startswith('The channel-width test needs raw counts (whole numbers)')


@pytest.mark.xfail(strict=True, reason='xrf-fitbench #44: the pooled bound of the refusal has no error of its own')
def test_short_raw_spectra_not_refused():
    """Raw Poisson counts of 512 channels (the patterned synthetic XFNTR series' sum) are never refused as scaled.
    Today 5 of these 20 seeds are; remove this xfail with the sync that fixes it."""
    refused = []
    for seed in range(458, 478):
        f = _patterned_xfntr(seed)
        s = np.sum([f(q)[0] for q in synth.XF_QZ], axis=0)
        if mc.channel_width_pattern(s, first=1)['refused']:
            refused.append(seed)
    assert refused == []


def _read_with_header(tmp_path, header):
    from mca_routines import mcaread
    p = tmp_path / 'one_mca'
    synth.write_mca(str(p), [np.arange(1.0, 33.0)])
    p.write_text(p.read_text().replace('#@CALIB', header + '\n#@CALIB'))
    return mcaread(str(p)).Par[0]


def test_reader_keeps_the_header(tmp_path):
    """mca_routines keeps #@CHANN's four numbers as Par['Chann'], not #@CHANNEL (the element)."""
    par = _read_with_header(tmp_path, '#@CHANN 30 0 29 1\n#@CHANNEL 2')
    assert par['Chann'] == [30, 0, 29, 1] and par['FirstChannel'] == 0
    m = mc.chann_mismatch(par, 32)
    assert 'count is 30' in m and 'gives 30' in m


@pytest.mark.parametrize('header, chann, first', [
    ('32 0 inf 1', [32, 0, None, 1], 0),         # int(float('inf')) raises OverflowError, not ValueError
    ('1000', [1000], None),                      # one field: kept, so that the count is compared
    ('32 0 31 x', [32, 0, 31, None], 0),         # a field that is not a number drops only itself
    ('32 inf 31 1', [32, None, 31, 1], None),
])
def test_reader_odd_headers(tmp_path, header, chann, first):
    par = _read_with_header(tmp_path, '#@CHANN ' + header)
    assert par['Chann'] == chann and par.get('FirstChannel') == first
    if header == '1000':
        assert 'count is 1000' in mc.chann_mismatch(par, 32)


# ---- channel widths: no pattern ------------------------------------------------------------------------------

def test_no_pattern_rarely_found():
    """Poisson noise alone, 200 fixed seeds, 1e5 to 1e7 counts: false alarms (measured 0 of 400), and each
    period's p-values below 0.05 within the binomial bound of uniform p-values (measured 6 to 14 of 200)."""
    totals = 10 ** np.random.default_rng(7).uniform(5, 7, 200)
    r = [mc.channel_width_pattern(_spectrum(s, t)) for s, t in enumerate(totals)]
    assert sum(x['found'] for x in r) <= 2                                # at most 1 %
    assert not any(x['refused'] for x in r)
    lo, hi = stats.binom.ppf([1e-4, 1 - 1e-4], len(r), 0.05)              # 1 and 23 of 200
    for p in (2, 3, 4, 8):
        k = sum(x['tests'][p][2] < 0.05 for x in r)
        assert lo <= k <= hi, (p, k)
    d = np.array([x['dispersion'] for x in r])
    assert np.median(d) == pytest.approx(1.0, abs=0.03) and d.min() > 0.7 and d.max() < 1.4


def test_no_pattern_at_very_high_counts():
    """1e8 counts, where a narrow line would leak into period 8 without the curvature mask."""
    r = [mc.channel_width_pattern(_spectrum(100 + s, 1e8)) for s in range(10)]
    assert sum(x['found'] for x in r) <= 1 and all(x['message'] == '' for x in r if not x['found'])


def test_overflowing_last_channel():
    """An overflow in the last channel stays out: the channels whose smooth reaches the ends are dropped
    (false alarms in 100 of 100 before)."""
    found = 0
    for seed in range(20):
        c = _spectrum(seed, 1e7).astype(float)
        c[-1] = 5e6
        found += mc.channel_width_pattern(c)['found']
    assert found <= 1


def test_spike_in_first_channel():
    """A spike in channel 0 of a spectrum with counts there (false alarms in 30 of 30 before)."""
    found = 0
    for seed in range(20):
        c = _flat(seed, 1e7)
        c[0] = 1e7
        found += mc.channel_width_pattern(c)['found']
    assert found <= 1


def test_steep_start():
    """exp(-ch / 15) + 1e-3 at 1e6 counts (false alarms in 7 of 200 before, 0 after)."""
    s = np.exp(-CH / 15.0) + 1e-3
    found = sum(mc.channel_width_pattern(np.random.default_rng(900 + k).poisson(s / s.sum() * 1e6))['found']
                for k in range(200))
    assert found <= 1


def test_narrow_low_lines_masked():
    """Narrow lines low on the background escape the relative-curvature mask; the significance mask catches
    them (period 8 below the Bonferroni level in 28 of 30 at 1e8 before, 0 after). A pattern among them is
    still found."""
    r = [mc.channel_width_pattern(_narrow_lines(700 + k, 1e8)) for k in range(30)]
    assert sum(x['tests'][8][2] < LEVEL for x in r) <= 1 and sum(x['found'] for x in r) <= 1
    truth = [0.02, -0.01, -0.02, 0.01]
    for k in range(3):
        rr = mc.channel_width_pattern(_narrow_lines(800 + k, 1e7, truth))
        assert rr['found'] and rr['period'] == 4, rr['tests']


def test_scaled_counts_refused():
    """Counts that are not raw: not whole numbers, or whole numbers scattering like a spectrum times 2 (false
    alarms in 27 of 200 before), are refused with a message; with ``variance_scale`` they are tested."""
    c = _spectrum(1, 1e6)
    r = mc.channel_width_pattern(c * 1.37)
    assert r['refused'] and not r['found'] and 'raw counts' in r['message'] and 'whole numbers' in r['message']
    r = mc.channel_width_pattern(2 * c)
    assert r['refused'] and not r['found'] and 'look scaled' in r['message'] and r['dispersion'] > 1.4
    assert not mc.channel_width_pattern(c)['refused']
    found = 0
    for seed in range(50):
        r = mc.channel_width_pattern(2 * _spectrum(seed, 1e6), variance_scale=2.0)
        assert not r['refused'] and r['dispersion'] == pytest.approx(2.0, rel=0.3)
        found += r['found']
    assert found <= 1
    r = mc.channel_width_pattern(2 * _spectrum(5, 1e6, [0.02, -0.01, -0.02, 0.01]), variance_scale=2.0)
    assert r['found'] and r['period'] == 4


# ---- channel widths: patterns --------------------------------------------------------------------------------

@pytest.mark.parametrize('total', [1e6, 1e7])
def test_period_4_found(total):
    truth = np.array([0.02, -0.01, -0.02, 0.01])
    for seed in range(10):
        r = mc.channel_width_pattern(_spectrum(200 + seed, total, truth))
        assert r['found'] and r['period'] == 4, r['tests']
        assert np.abs(r['amplitude'] - truth).max() < (0.005 if total < 5e6 else 0.002)
        assert r['significance'] < 1e-6 and 'every 4 channels' in r['message']
        assert 'mod 4 is 0, 1, 2, 3 hold +' in r['message'] and '% counts against' in r['message']
        assert 'more counts' not in r['message']


def test_period_2_reported_as_2():
    """A period-2 pattern is also a period-4 and period-8 one: the fundamental is reported."""
    for seed in range(10):
        r = mc.channel_width_pattern(_spectrum(300 + seed, 1e6, [0.02, -0.02]))
        assert r['found'] and r['period'] == 2, r['tests']
        assert r['amplitude'] == pytest.approx([0.02, -0.02], abs=0.004)


def test_mixed_pattern_keeps_period_4():
    """Widths +3, -1, +1, -3 %: a period-2 part (+2, -2) plus a period-4 one (+1, +1, -1, -1). The smallest
    p-value (0, underflowed) used to report period 2 and lose the rest; now period 4, and p < 1e-300."""
    truth = np.array([0.03, -0.01, 0.01, -0.03])
    for seed in range(10):
        r = mc.channel_width_pattern(_spectrum(1000 + seed, 1e7, truth))
        assert r['found'] and r['period'] == 4, r['tests']
        assert np.abs(r['amplitude'] - truth).max() < 0.003
    assert 'p < 1e-300' in r['message'] and 'p = 0' not in r['message']


def test_period_3_and_4_reported_as_12():
    """Two patterns of periods 3 and 4 together repeat every 12, reported though 12 is not tested alone."""
    a3, a4 = np.array([0.02, -0.01, -0.01]), np.array([0.01, 0.0, -0.01, 0.0])
    truth = np.array([a3[k % 3] + a4[k % 4] for k in range(12)])
    for seed in range(5):
        r = mc.channel_width_pattern(_spectrum(600 + seed, 1e7, truth))
        assert r['period'] == 12 and 12 in r['tests'], r['tests']
        assert np.abs(r['amplitude'] - (truth - truth.mean())).max() < 0.004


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
