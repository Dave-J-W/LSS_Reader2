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
