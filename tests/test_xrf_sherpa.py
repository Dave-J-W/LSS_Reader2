"""Sherpa on the bench (fitbench phase 4, tests/tools/xrf_sherpa.py). Sherpa lives in its own environment
(docs/notes/2026-11-30-sherpa-environment.md): every test that fits skips where it does not import."""
import importlib.util
import math
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))

import xrf_sherpa as XS  # noqa: E402

needs_sherpa = pytest.mark.skipif(importlib.util.find_spec('sherpa') is None,
                                  reason='Sherpa is not installed here (it runs in its own environment)')


@pytest.fixture(autouse=True)
def _at_root(monkeypatch):
    monkeypatch.chdir(ROOT)            # the blanks' folder and the tools' paths are relative to the root


def _clean():
    """The shootout's clean twin of the 'clean' condition: Zn K 1e5 photons on a flat 1 count per channel,
    ideal detector, noise-free; and the Zn Ka counts in the window (the expected counts less the flat)."""
    import xrf_shootout as xs
    t = xs.conditions()['clean'].twin()
    s = t.spectrum()
    lo, hi = t.line - 2 * t.fwhm, t.line + 2 * t.fwhm
    box = (s.energy >= lo) & (s.energy <= hi)
    return t, s, float(np.sum(s.expected[box] - 1.0))


def test_the_module_loads_and_refuses_a_w_statistic_without_the_blank():
    """No Sherpa needed: the id is checked first. W profiles a measured background, so it takes the blank."""
    with pytest.raises(ValueError):
        XS.sherpa_t(None, [], [], stat='wstat', bkg='poly')
    with pytest.raises(ValueError):
        XS.sherpa_t(None, [], [], stat='chi2')


@needs_sherpa
@pytest.mark.parametrize('settings', [dict(), dict(series='0'), dict(bkg='template'),
                                      dict(stat='wstat', bkg='template')])
def test_a_noise_free_line_is_recovered(settings):
    """On noise-free counts each setting gives the line's counts in the window to 0.5 %."""
    t, s, line = _clean()
    r = XS.sherpa_t(t, [s] * 2, [s.expected.copy(), s.expected.copy()], **settings)
    for est, err in r:
        assert est == pytest.approx(line, rel=5e-3)
        assert math.isfinite(err) and err > 0


@needs_sherpa
def test_conf_gives_the_poisson_error():
    """conf's 1-sigma error on a noise-free line of 1e5 counts on a flat 1 count per channel is about the square
    root of the counts (within 20 %), and the same on both sides to 10 %."""
    S = XS.sherpa_modules()
    t, s, line = _clean()
    r = XS.sherpa_t(t, [s], [s.expected.copy()], series='0')         # every parameter free, as below
    assert r[0][1] == pytest.approx(math.sqrt(line), rel=0.2)
    # both sides found: the interval itself, from a fit set up as sherpa_t does
    e = s.energy
    box = (e >= t.line - 2 * t.fwhm) & (e <= t.line + 2 * t.fwhm)
    x = np.arange(len(e), dtype=float)[box]
    step = float(np.median(np.diff(e)))
    m = XS._Model(S, float(np.interp(t.line, e, np.arange(len(e)))), t.fwhm / step, 'poly')
    m.start(s.expected[box])
    conf = S['Confidence']()
    conf.config.update(sigma=1, parallel=False, numcores=1)
    f = S['Fit'](S['Data1D']('y', x, s.expected[box]), m.model(), S['Cash'](), S['NelderMead'](), conf)
    f.fit()
    f.fit()                         # as sherpa_t: the simplex restarted once
    ci =f.est_errors(parlist=(m.line.ampl,))
    lo, hi = abs(ci.parmins[0]), abs(ci.parmaxes[0])
    assert lo == pytest.approx(hi, rel=0.1) and 0.5 * (lo + hi) == pytest.approx(r[0][1], rel=1e-6)


@needs_sherpa
def test_cash_and_wstat_give_finite_results_on_a_synthetic_condition():
    """The shootout's 'hard' condition (Zn 1e3 on 1e6 elastic, water's Compton, escapes, tail and shelf), four
    spectra of its committed seed: every setting gives a finite estimate and a finite, positive error for each."""
    pytest.importorskip('xrf_template_source')
    import xrf_shootout as xs
    c = xs.conditions()['hard']
    spec = c.spectrum()
    rng = np.random.default_rng([xs.COMMITTED_SEED, xs.condition_index('hard'), 0])
    counts = [spec.draw(rng) for _ in range(4)]
    for settings in (dict(), dict(bkg='template'), dict(stat='wstat', bkg='template'),
                     dict(stat='wstat', bkg='template', series='0')):
        r = XS.sherpa_t(c, [spec] * 4, counts, **settings)
        assert len(r) == 4
        for v in r:
            assert v is not None, settings
            assert math.isfinite(v[0]) and math.isfinite(v[1]) and v[1] > 0, settings


def test_raw_on_maps_whole_channels_by_nearest_energy():
    """No Sherpa needed: W's background keeps the blank's own counts, never interpolated."""
    te = np.arange(10, dtype=float)
    raw = np.arange(10, dtype=float) * 3 + 1
    assert np.array_equal(XS.raw_on(te, raw, te), raw)
    got = XS.raw_on(te, raw, te + 0.3)                   # each data channel takes the nearest blank channel
    assert np.array_equal(got[:9], raw[:9]) and got[9] == raw[9]
    got = XS.raw_on(te, raw, te[:-1] + 0.6)
    assert np.array_equal(got, raw[1:])
    assert set(got) <= set(raw)                          # whole counts of the blank, nothing between
    far = XS.raw_on(te, raw, np.array([-2.0, 4.0, 12.0]))
    assert np.isnan(far[0]) and far[1] == raw[4] and np.isnan(far[2])
    two = XS.raw_on(te, np.vstack([raw, 2 * raw]), te + 0.6)
    assert two.shape == (2, 10) and np.array_equal(two[1], 2 * two[0], equal_nan=True) and np.isnan(two[0, 9])


@needs_sherpa
def test_w_gets_the_blanks_raw_counts_and_the_stated_ratio(monkeypatch):
    """W is given the blank's raw integer counts and the exposure ratio the design states (1: the blank has the
    data's exposure), not a fitted one."""
    import xrf_shootout as xs
    import xrf_template_source as ts
    c = xs.conditions()['hard']
    spec = c.spectrum()
    rng = np.random.default_rng([xs.COMMITTED_SEED, xs.condition_index('hard'), 0])
    counts = [spec.draw(rng) for _ in range(3)]
    seen = []
    real = XS._wstat

    def spy(S, x, y, B, ratio, mdl):
        seen.append((np.asarray(B).copy(), ratio))
        return real(S, x, y, B, ratio, mdl)
    monkeypatch.setattr(XS, '_wstat', spy)
    ts._CACHE.clear()
    monkeypatch.setattr(xs, 'SEED', xs.COMMITTED_SEED)
    raw = ts.template_parts(c)[1]
    assert ts.stated_ratio(c) == 1.0
    for series in ('1', '0'):
        seen.clear()
        r = XS.sherpa_t(c, [spec] * 3, counts, stat='wstat', bkg='template', series=series)
        assert all(v is not None for v in r) and len(seen) == 3
        e = spec.energy
        box = (e >= c.line - 2 * c.fwhm) & (e <= c.line + 2 * c.fwhm)
        for B, ratio in seen:
            assert ratio == 1.0 and np.array_equal(B, raw[box]) and np.array_equal(B, np.round(B))
    ts._CACHE.clear()
