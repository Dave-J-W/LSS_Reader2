"""The template fit and its measured blank (tests/tools/xrf_template.py, xrf_template_source.py; fitbench phase 4,
task 1). numpy and scipy only."""
import os
import shutil
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blanks as xb                  # noqa: E402
import xrf_shootout as xs                # noqa: E402
import xrf_template as xT                # noqa: E402
import xrf_template_source as ts         # noqa: E402
from synthetic import mca_more as mm     # noqa: E402


@pytest.fixture
def committed_seed(monkeypatch):
    monkeypatch.setattr(xs, 'SEED', xs.COMMITTED_SEED)
    ts._CACHE.clear()
    yield
    ts._CACHE.clear()


def _draws(name, reps):
    c = xs.conditions()[name]
    s = c.spectrum()
    ci = xs.condition_index(name)
    out = []
    for rep in reps:
        rng = np.random.default_rng([xs.SEED, ci, rep])
        out.append([s.draw(rng) for _ in range(c.series)])
    return c, s, out


def _blank_cond(bid, target, background=1000, ratio=1.0):
    return xb.BlankCond(xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv')), target, background, ratio)


def test_recovers_a_line_noise_free():
    """Noise-free data on the hard scatter, its exact scatter as the template: the line, calibrated on the
    clean twin as every method is, comes back to 0.5 %."""
    c = xs.conditions()['hard']
    s = c.spectrum()
    e, t = ts.template_for(c, {'exact': True})
    tw = c.twin()
    st = tw.spectrum()
    et, tt = ts.template_for(tw)
    assert np.allclose(tt, 1.0)                                    # the twin's blank: a flat 1 count, noise-free
    for series in ('1', '0'):
        k = xT.fit(tw, st.energy, [st.expected] * 3, tt, series=series)[0][0] / xs.TWIN_PHOTONS
        got = xT.fit(c, s.energy, [s.expected] * 3, xT.resample(e, t, s.energy), series=series)
        assert got[0][0] / k == pytest.approx(mm.family_photons(s, c.target), rel=5e-3), series
        assert np.isfinite(got[0][1]) and got[0][1] > 0


def test_the_synthetic_template_is_never_a_draw_of_the_data(committed_seed):
    c, s, draws = _draws('hard', range(5))
    ci = xs.condition_index('hard')
    mu = mm.spectrum({}, c.elastic, c.beam, c.detector, c.background, c.slope, calib=c.calib, channels=c.channels,
                     offset=c.offset, gain=c.gain, compton=c.compton).expected
    blanks = []
    for rep in range(5):
        with ts.replicate(rep):
            e, t = ts.template_for(c)
        # its own, documented seed stream, one per replicate series
        assert np.array_equal(t, np.random.default_rng([xs.SEED, ts.TEMPLATE_OFFSET + ci, rep]).poisson(mu))
        # not the data's stream: the same scatter drawn on the data's seed is a different spectrum
        assert not np.array_equal(t, np.random.default_rng([xs.SEED, ci, rep]).poisson(mu))
        assert np.array_equal(ts.template_for(c, {'rep': rep})[1], t)
        blanks.append(t)
    for i in range(5):                                             # the stream differs from replicate to replicate
        for j in range(i):
            assert not np.array_equal(blanks[i], blanks[j])
    assert np.array_equal(ts.template_for(c)[1], blanks[0])       # outside any replicate: replicate 0's
    # the scatter alone: no line where the data have one
    box = (e > c.line - c.fwhm) & (e < c.line + c.fwhm)
    t = blanks[0]
    assert np.sum(t[box]) < np.sum(np.mean(draws[0], axis=0)[box]) - 3 * np.sqrt(np.sum(t[box]))


def _wrapped(which):
    """(xrf_tune's wrapper, the original, its args without the methods) of run_block, run_series or run_blank."""
    import xrf_tune
    if which == 'block':
        return (xrf_tune.run_block, xrf_tune._ORIGINAL_BLOCK,
                lambda ms: ('hard', xs.conditions()['hard'], ms, range(2, 5), xs.condition_index('hard')))
    if which == 'series':
        # a series of three points of the hard condition's spectrum (an XFNTR curve's spectra take minutes to
        # build, and the wrapper rebuilds them per replicate): run_series reads only these three attributes
        c = xs.conditions()['hard']
        spec = c.spectrum()
        sc = SimpleNamespace(cond=c, qz=[0.01, 0.02, 0.03], spectra=lambda: ([spec] * 3, None))
        return (xrf_tune.run_series, xrf_tune._ORIGINAL_SERIES,
                lambda ms: ('xfntr_hard', sc, ms, range(2, 5), xs.series_index('xfntr_hard')))
    name = 'E9.2-a|Ni K|1000|1'
    bc = _blank_cond('E9.2-a', 'Ni K')
    original = xrf_tune._ORIGINAL_BLANK[0] if xrf_tune._ORIGINAL_BLANK else xb.run_blank
    return xrf_tune.run_blank, original, lambda ms: (name, bc, ms, range(2, 5), xb.condition_index(name))


@pytest.mark.parametrize('which', ['block', 'series', 'blank'])
def test_xrf_tune_runs_each_replicate_inside_its_own_blank(committed_seed, monkeypatch, which):
    """xrf_tune's wrapped run_block, run_series and run_blank tell the blank the replicate where a method of the
    call reads it (a template or Sherpa id), and draw exactly the original's spectra; with no such method they call
    the original once with every replicate (no replicate told), and the rows are the same."""
    wrapper, original, args = _wrapped(which)
    seen = []

    def record(method, cond, spectra, counts):
        seen.append((method, ts._REP[0], float(np.sum(counts[0]))))
        return [(float(np.sum(y)), 1.0) for y in counts]
    monkeypatch.setattr(xs, 'run_method', record)
    tm = 'template:win=2/series=1'
    plain = original(args(['p1', tm]))
    assert [r for m, r, _ in seen if m == tm] == [None] * 3          # the original knows no replicate
    for methods, told in ((['p1', tm], [2, 3, 4]), (['sherpa:stat=cash/bkg=template'], [2, 3, 4]),
                          (['p1'], [None] * 3)):
        seen.clear()
        rows = wrapper(args(methods))
        assert [r for m, r, _ in seen if m == methods[-1]] == told, methods
        ref = [r for r in plain if r[3] in methods] if methods != ['sherpa:stat=cash/bkg=template'] else None
        if ref is not None:
            assert [r[:7] for r in rows] == [r[:7] for r in ref]     # the same draws, the same numbers
    assert ts._REP[0] is None                                        # and it is left as it was


def test_an_xfntr_series_gets_one_blank_row_per_point(committed_seed):
    sc = xs.series_conditions()['xfntr_hard']
    e, t = ts.template_for(sc.cond)
    assert t.shape == (len(sc.qz), len(e))
    _, mu = ts._series_scatter(sc)
    ci = [n for k, n, cc, _ in ts._design() if k == 'series'].index('xfntr_hard')
    assert np.array_equal(t, np.random.default_rng([ts.SERIES_SEED, ts.TEMPLATE_OFFSET + ci, 0]).poisson(mu))
    tot = mu.sum(axis=1)
    assert np.ptp(tot) > 10 * np.sqrt(tot.max())                   # the scatter changes from point to point
    assert np.all(np.abs(t.sum(axis=1) - tot) < 5 * np.sqrt(tot))  # and each row follows its own point
    spectra, _ = sc.spectra()
    rng = np.random.default_rng([20261126, xs.series_index('xfntr_hard'), 0])
    got = xT.template_t(sc.cond, spectra, [x.draw(rng) for x in spectra])
    assert len(got) == len(sc.qz) and all(g is not None and np.isfinite(g[0]) and g[1] > 0 for g in got)


@pytest.mark.parametrize('bid', xb.CLEAN)
def test_a_blank_gets_another_blank_of_its_beam_energy(bid):
    target = xb.TARGETS[xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv'))['beam']][0]
    bc = _blank_cond(bid, target)
    partner, why = ts.blank_partner(bc.cond)
    assert why is None and partner == ts.PARTNER[bid] and partner != bid
    other = xb.load_blank(os.path.join(xb.BLANKS, partner + '.csv'))
    assert other['beam'] == bc.blank['beam'] and other['readout'] == bc.blank['readout']
    assert partner != bc.cond.factor
    e, raw, scale, noisy = ts.template_parts(bc.cond)
    lt = float(bc.blank['header']['live_time_s']) / float(other['header']['live_time_s'])
    q = bc.p * lt
    assert np.array_equal(e, other['energy']) and noisy and scale == 1.0
    assert ts.stated_ratio(bc.cond) == 1.0
    # the documented thinning of the partner's counts, on the template's own stream
    tag = ts.zlib.crc32(('%s|%s|%s|%r' % (bid, partner, target, bc.p)).encode())
    rng = [xb.SEED, ts.TEMPLATE_OFFSET, tag, 0]
    assert np.array_equal(raw, np.random.default_rng(rng).binomial(other['counts'].astype(np.int64), q))
    assert np.all(raw <= other['counts'])
    # not a thinning of the own blank: the same draw of the own blank's counts is another spectrum
    assert not np.array_equal(raw[:len(bc.blank['counts'])], np.random.default_rng(rng).binomial(
        bc.blank['counts'].astype(np.int64), q)[:len(raw)])
    # the data's exposure: in the line's box it holds about the data's background counts (1000), not the whole
    # partner's (some 1 / q times more). Measured 2026-11-30: 0.81-1.18 x at 9.2 and 6.1 keV; the 10 keV pair
    # differ in scatter per live second, E10-f's box holding 1.87 x E10-k's at the same live time
    lo, hi = bc.cond.box_range()
    box_t = float(raw[(e >= lo) & (e <= hi)].sum())
    if bid.startswith('E10'):
        assert 0.45 * bc.background < box_t < 2.2 * bc.background
    else:
        assert 0.75 * bc.background < box_t < 1.33 * bc.background
    with ts.replicate(1):                                          # a fresh thinning per replicate
        assert not np.array_equal(ts.template_parts(bc.cond)[1], raw)
    tw = bc.cond.twin()                                            # its clean twin: flat, not the partner
    assert ts.bench_of(tw) == 'twin' and np.allclose(ts.template_for(tw)[1], 1.0)


def test_one_blank_at_a_beam_energy_gives_no_number_and_says_why(tmp_path, monkeypatch):
    shutil.copy(os.path.join(xb.BLANKS, 'E6.1-a.csv'), tmp_path / 'E6.1-a.csv')
    bc = _blank_cond('E6.1-a', 'Ti K')
    ctx = {'folder': str(tmp_path)}
    assert ts.template_for(bc.cond, ctx) is None
    why = ts.template_reason(bc.cond, ctx)
    assert why.startswith('no template') and 'only clean blank at 6.1 keV' in why
    # the blanks with traces of Cu and Zn are never a template
    assert ts.template_reason(bc.cond, {'blanks': ('E6.1-a', 'E10-d')}) == why
    real = ts.template_parts

    def only_this(cond, context=None):
        return real(cond, ctx)
    monkeypatch.setattr(xT.ts, 'template_parts', only_this)
    spec = bc.spectra()
    assert xT.template_t(bc.cond, [spec] * 3, [spec.expected] * 3) == [None] * 3
    # a synthetic condition not in the design: no seed, no number
    odd = xs.XCond('not in the design', 'core', elastic=12345.0)
    assert 'not one of the shootout' in ts.template_reason(odd)


def test_the_defaults_reproduce_recorded_values(committed_seed):
    """Recorded 2026-11-30 (numpy 2.5.5, scipy 1.18.1): the first replicate's first two spectra."""
    c, s, draws = _draws('hard', [0])
    got = xT.template_t(c, [s] * c.series, draws[0])
    assert [v for g in got[:2] for v in g] == pytest.approx(RECORDED_HARD, rel=1e-6)
    bc = _blank_cond('E10-k', 'Zn K')
    spec = bc.spectra()
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index('E10-k|Zn K|1000|1'), 0])
    counts = [bc.draw(spec, rng) for _ in range(bc.cond.series)]
    got = xT.template_t(bc.cond, [spec] * bc.cond.series, counts)
    assert [v for g in got[:2] for v in g] == pytest.approx(RECORDED_BLANK, rel=1e-6)


RECORDED_HARD = [922.6132866684792, 60.96514084670158, 982.7711374943196, 61.007282546827426]
# 2026-11-30, after the partner blank was thinned to the data's exposure (it was the partner whole: 884.84, 39.48,
# 884.48, 39.32)
RECORDED_BLANK = [960.7857953514359, 40.014349427888774, 969.9354610032063, 39.681493619641124]


# ---- the settings for the blank's own noise ----------------------------------------------------------------------

def test_exp_draws_a_longer_blank_on_the_same_seed_stream(committed_seed):
    """exp=10 is ten unit blanks summed, drawn in turn on the replicate's stream: the first is the default."""
    c, s, draws = _draws('smooth', [0])
    e, raw, scale, noisy = ts.template_parts(c, {'exposure': 10.0})
    ci = xs.condition_index('smooth')
    mu = ts._scatter(c).expected
    assert noisy and scale == pytest.approx(0.1)
    for rep in (0, 3):
        rng = np.random.default_rng([xs.SEED, ts.TEMPLATE_OFFSET + ci, rep])
        units = [rng.poisson(mu) for _ in range(10)]
        assert np.array_equal(ts.template_parts(c, {'exposure': 10.0, 'rep': rep})[1], np.sum(units, axis=0))
        assert np.array_equal(ts.template_parts(c, {'rep': rep})[1], units[0])        # nested: the default first
    assert np.allclose(ts.template_for(c, {'exposure': 10.0})[1], raw / 10.0)
    assert 'whole number' in ts.template_reason(c, {'exposure': 2.5})
    base = xT.template_t(c, [s] * c.series, draws[0])
    longer = xT.template_t(c, [s] * c.series, draws[0], exp='10')
    assert [g[0] for g in longer] != pytest.approx([g[0] for g in base], rel=1e-6)
    assert xT.template_t(c, [s] * c.series, draws[0], exp='1') == base


def test_exp_on_the_real_blanks_thins_ten_times_less_where_the_partner_allows():
    bc = _blank_cond('E10-k', 'Zn K')                              # p about 0.02: a thinning of 0.19 for exp=10
    e, one, _, _ = ts.template_parts(bc.cond)
    e, ten, scale, noisy = ts.template_parts(bc.cond, {'exposure': 10.0})
    other = xb.load_blank(os.path.join(xb.BLANKS, 'E10-f.csv'))['counts']
    assert scale == pytest.approx(0.1) and ts.stated_ratio(bc.cond, {'exposure': 10.0}) == pytest.approx(0.1)
    assert np.all(ten >= one) and np.all(ten <= other)            # nested: the default thinning, then more
    assert ten.sum() == pytest.approx(10 * one.sum(), rel=0.05)
    spec = bc.spectra()
    rng = np.random.default_rng(5)
    counts = [bc.draw(spec, rng) for _ in range(3)]
    assert all(g is not None for g in xT.template_t(bc.cond, [spec] * 3, counts, exp='10'))
    far = _blank_cond('E10-k', 'Cu K', background=3000)            # p about 0.15: 10 p > 1
    why = ts.template_reason(far.cond, {'exposure': 10.0})
    assert why.startswith('no template') and 'too few counts' in why and 'E10-f' in why
    assert ts.template_for(far.cond, {'exposure': 10.0}) is None
    fs = far.spectra()
    assert xT.template_t(far.cond, [fs] * 3, [fs.expected] * 3, exp='10') == [None] * 3
    assert ts.template_reason(bc.cond.twin(), {'exposure': 10.0}) is None      # the twin is noise-free anyway
    # an exposure below 1 is refused with a reason, as on the synthetic bench (it crashed: a negative thinning)
    for exp in (0.5, 0.0, -1.0):
        why = ts.template_reason(bc.cond, {'exposure': exp})
        assert why.startswith('no template') and 'at least 1' in why, exp
        assert ts.template_parts(bc.cond, {'exposure': exp}) is None
    assert xT.template_t(bc.cond, [spec] * 3, counts, exp='0.5') == [None] * 3


def test_a_blank_without_a_stated_thinning_takes_the_partner_whole():
    """A real-blanks condition whose data's exposure is not stated: the partner whole, scaled by the live times,
    and no stated exposure ratio (a fit must find it)."""
    from dataclasses import replace
    bc = _blank_cond('E10-k', 'Zn K')
    cond = replace(bc.cond, thinning=None)
    other = xb.load_blank(os.path.join(xb.BLANKS, 'E10-f.csv'))
    e, raw, scale, noisy = ts.template_parts(cond)
    assert np.array_equal(raw, other['counts']) and scale == pytest.approx(220 / 228)
    assert ts.stated_ratio(cond) is None
    assert 'not stated' in ts.template_reason(cond, {'exposure': 10.0})


def test_smooth_is_a_centred_moving_average(committed_seed):
    v = np.zeros(41)
    v[20] = 10.0
    sm = xT.smoothed(v, 5)
    assert np.allclose(sm[18:23], 2.0) and sm.sum() == pytest.approx(10.0) and np.count_nonzero(sm) == 5
    assert np.array_equal(xT.smoothed(v, 4), sm)                   # an even width is taken one wider
    assert np.array_equal(xT.smoothed(v, 0), v) and np.array_equal(xT.smoothed(v, 1), v)
    flat = np.full(30, 3.0)
    assert np.allclose(xT.smoothed(flat, 7), 3.0)                  # the edges are not pulled down
    c, s, draws = _draws('hard', [0])
    base = xT.template_t(c, [s] * c.series, draws[0])
    assert xT.template_t(c, [s] * c.series, draws[0], smooth='1') == base
    assert [g[0] for g in xT.template_t(c, [s] * c.series, draws[0], smooth='5')] != pytest.approx(
        [g[0] for g in base], rel=1e-6)


def test_terr_adds_the_blanks_noise_and_only_to_the_error(committed_seed):
    c, s, draws = _draws('smooth', [0])
    base = xT.template_t(c, [s] * c.series, draws[0])
    more = xT.template_t(c, [s] * c.series, draws[0], terr='1')
    assert [g[0] for g in more] == [g[0] for g in base]
    assert all(m[1] > b[1] for m, b in zip(more, base))
    tw = c.twin()                                                  # a noise-free blank adds nothing
    st = tw.spectrum()
    assert xT.template_t(tw, [st] * 3, [st.expected] * 3, terr='1') == xT.template_t(tw, [st] * 3, [st.expected] * 3)


def test_terr_matches_the_spread_over_blank_draws(committed_seed, monkeypatch):
    """The first-order term against Monte Carlo: one series of data on the hard scatter, the blank redrawn 100
    times, the series step (the sum's centre and width move with the blank too). Measured 2026-11-30: 69.7
    (spread) and 69.7 (first order) with 150 draws; on the smooth case's sparse box the first order is 0.73 x the
    spread at one exposure, 1.0 x at ten."""
    c, s, draws = _draws('hard', [0])
    e, raw0, scale, noisy = ts.template_parts(c)
    mu = ts._scatter(c).expected
    rng = np.random.default_rng(7)
    est, extra = [], []
    for _ in range(100):
        raw = rng.poisson(mu).astype(float)
        monkeypatch.setattr(xT.ts, 'template_parts', lambda cond, ctx=None, raw=raw: (e, raw, 1.0, True))
        a = xT.template_t(c, [s] * c.series, draws[0])[0]
        b = xT.template_t(c, [s] * c.series, draws[0], terr='1')[0]
        est.append(a[0])
        extra.append(b[1] ** 2 - a[1] ** 2)
    assert np.std(est) == pytest.approx(np.sqrt(np.mean(extra)), rel=0.2)
