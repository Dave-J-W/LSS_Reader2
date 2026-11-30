"""The template fit and its measured blank (tests/tools/xrf_template.py, xrf_template_source.py; fitbench phase 4,
task 1). numpy and scipy only."""
import os
import shutil
import sys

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
    e, t = ts.template_for(c)
    ci = xs.condition_index('hard')
    want = np.random.default_rng([xs.SEED, ts.TEMPLATE_OFFSET + ci, 0]).poisson(
        mm.spectrum({}, c.elastic, c.beam, c.detector, c.background, c.slope, calib=c.calib, channels=c.channels,
                    offset=c.offset, gain=c.gain, compton=c.compton).expected)
    assert np.array_equal(t, want)                                 # its own, documented seed stream
    for series in draws:
        for y in series:
            assert not np.array_equal(t, y)
    # the scatter alone: no line where the data have one
    box = (e > c.line - c.fwhm) & (e < c.line + c.fwhm)
    assert np.sum(t[box]) < np.sum(np.mean(draws[0], axis=0)[box]) - 3 * np.sqrt(np.sum(t[box]))
    assert ts.template_for(c)[1] is ts.template_for(c)[1]         # one blank for every replicate


def test_an_xfntr_series_gets_one_blank_row_per_point(committed_seed):
    sc = xs.series_conditions()['xfntr_hard']
    e, t = ts.template_for(sc.cond)
    assert t.shape == (len(sc.qz), len(e))
    got = xT.template_t(sc.cond, sc.spectra()[0], list(t))         # any counts: the shape is what is checked
    assert len(got) == len(sc.qz)


@pytest.mark.parametrize('bid', xb.CLEAN)
def test_a_blank_gets_another_blank_of_its_beam_energy(bid):
    target = xb.TARGETS[xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv'))['beam']][0]
    bc = _blank_cond(bid, target)
    partner, why = ts.blank_partner(bc.cond)
    assert why is None and partner == ts.PARTNER[bid] and partner != bid
    other = xb.load_blank(os.path.join(xb.BLANKS, partner + '.csv'))
    assert other['beam'] == bc.blank['beam'] and other['readout'] == bc.blank['readout']
    e, t = ts.template_for(bc.cond)
    scale = float(bc.blank['header']['live_time_s']) / float(other['header']['live_time_s'])
    assert np.array_equal(e, other['energy']) and np.allclose(t, other['counts'] * scale)
    on_own = xT.resample(e, t, bc.blank['energy'])                  # not the data's own blank
    assert not np.allclose(on_own / on_own.sum(), bc.blank['counts'] / bc.blank['counts'].sum())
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
RECORDED_BLANK = [884.8378258868773, 39.476450709522105, 884.476350612133, 39.32258440532581]


# ---- the settings for the blank's own noise ----------------------------------------------------------------------

def test_exp_draws_a_longer_blank_on_the_same_seed_stream(committed_seed):
    c, s, draws = _draws('smooth', [0])
    e, raw, scale, noisy = ts.template_parts(c, {'exposure': 10.0})
    ci = xs.condition_index('smooth')
    mu = ts._scatter(c).expected
    assert noisy and scale == pytest.approx(0.1)
    assert np.array_equal(raw, np.random.default_rng([xs.SEED, ts.TEMPLATE_OFFSET + ci, 0]).poisson(mu * 10.0))
    assert np.allclose(ts.template_for(c, {'exposure': 10.0})[1], raw / 10.0)
    base = xT.template_t(c, [s] * c.series, draws[0])
    longer = xT.template_t(c, [s] * c.series, draws[0], exp='10')
    assert [g[0] for g in longer] != pytest.approx([g[0] for g in base], rel=1e-6)
    assert xT.template_t(c, [s] * c.series, draws[0], exp='1') == base


def test_exp_on_the_real_blanks_gives_no_number_and_says_why():
    bc = _blank_cond('E10-k', 'Zn K')
    spec = bc.spectra()
    assert 'no longer blank measured' in ts.template_reason(bc.cond, {'exposure': 10.0})
    assert ts.template_for(bc.cond, {'exposure': 10.0}) is None
    assert xT.template_t(bc.cond, [spec] * 3, [spec.expected] * 3, exp='10') == [None] * 3
    assert ts.template_reason(bc.cond.twin(), {'exposure': 10.0}) is None      # the twin is noise-free anyway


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
