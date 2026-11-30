"""The two knobs the fitbench's phase 3 adds to the tuned tools (tests/tools/xrf_tune.py): PyXRF's ``esc=1`` (Si
escape peaks modelled, scikit-beam's ``si_escape``) and Larch's ``width=free`` (the detector's width refined,
Larch's ``vary_noise``). The defaults must keep the committed tuning runs' numbers, so the default ids are checked
against estimates recorded before the knobs were added, on condition ``clean``, 2 series of 10 drawn with the
committed seed. The engines live in the shootout's own environment (``docs/studies/xrf_shootout/README.md``); in
any other environment these tests skip."""
import importlib
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

# Recorded with the tool as it was before the knobs (same condition, seeds and environment): the sum over the 20
# spectra of the estimates and of their errors, and the first spectrum of each series. Fit results depend on the
# engine's version, so the match is to 1e-9 rather than to the last bit; the scratch comparison at the time matched
# every estimate's repr exactly.
BEFORE = {
    'pyxrf:bgw=0.5/wt=data': (1151.3681641610822, 11.62106259808343, 57.19668360296938, 57.86809943811604),
    'pyxrf:bgw=2/wt=model': (1164.966236274911, 11.64141922890068, 57.772452656543024, 58.5412325068408),
    'larch:scatter=full/each=0': (21.094376394030675, 0.2131341479486255, 1.0472191021419375, 1.0634248152930537),
    'larch:scatter=narrow/each=1': (21.195009307743256, 0.5753979121040395, 1.0606811351327141, 1.0609031670317037),
}
# PyXRF esc=1 on the same draws, recorded before the fit was kept when the escape ratio clamps to 0 (on ``clean``
# the ratio is above 0, so that change must leave these numbers as they were)
ESC1_BEFORE = (1150.7877417631598, 11.642907629199728, 57.110439892957345, 57.86548080225272)
NEW = {'pyxrf': 'pyxrf:bgw=0.5/wt=data/esc=1', 'larch': 'larch:scatter=full/each=0/width=free'}
EXPLICIT = {'pyxrf:bgw=0.5/wt=data': 'pyxrf:bgw=0.5/wt=data/esc=0',
            'larch:scatter=full/each=0': 'larch:scatter=full/each=0/width=fixed'}
ENGINE = {'pyxrf': 'skbeam', 'larch': 'larch'}


@pytest.fixture(scope='module')
def xt():
    import xrf_shootout as xs
    run, avail = xs.run_method, xs.available
    xt = importlib.import_module('xrf_tune')
    xs.run_method, xs.available = run, avail       # importing xrf_tune swaps these in xrf_shootout: put them back
    return xt


def _run(xt, method):
    xs = xt.xs
    cond = xs.conditions()['clean']
    ci = xs.condition_index('clean')
    spec = cond.spectrum()
    out = []
    for rep in range(2):
        rng = np.random.default_rng([xs.COMMITTED_SEED, ci, rep])
        counts = [spec.draw(rng) for _ in range(cond.series)]
        out.append(xt.run_method(method, cond, [spec] * cond.series, counts))
    return out


def _engine(method):
    pytest.importorskip(ENGINE[method.split(':')[0]])


@pytest.mark.parametrize('method', sorted(BEFORE))
def test_the_default_ids_give_the_estimates_of_before(xt, method):
    _engine(method)
    r = _run(xt, method)
    flat = [v for series in r for v in series]
    assert len(flat) == 20 and all(v is not None for v in flat)
    got = (sum(v[0] for v in flat), sum(v[1] for v in flat), r[0][0][0], r[1][0][0])
    assert got == pytest.approx(BEFORE[method], rel=1e-9)
    if method in EXPLICIT:                          # the new key at its default is the same method
        assert _run(xt, EXPLICIT[method]) == r


@pytest.mark.parametrize('lib', sorted(NEW))
def test_the_new_knob_gives_finite_estimates(xt, lib):
    _engine(NEW[lib])
    flat = [v for series in _run(xt, NEW[lib]) for v in series]
    good = [v for v in flat if v is not None and math.isfinite(v[0]) and math.isfinite(v[1]) and v[1] > 0]
    assert len(good) >= 0.8 * len(flat)
    # the knob changes the fit, but on a clean line (no escape peaks, the detector's own width) only a little
    base = [v for series in _run(xt, NEW[lib].rsplit('/', 1)[0]) for v in series]
    assert np.median([v[0] for v in good]) == pytest.approx(np.median([v[0] for v in base]), rel=0.02)


def _sums(r):
    flat = [v for series in r for v in series]
    return sum(v[0] for v in flat), sum(v[1] for v in flat), r[0][0][0], r[1][0][0]


def test_pyxrf_esc1_with_an_escape_ratio_above_0_is_unchanged(xt):
    _engine('pyxrf:')
    assert _sums(_run(xt, NEW['pyxrf'])) == pytest.approx(ESC1_BEFORE, rel=1e-9)


def test_pyxrf_esc1_keeps_the_first_fit_when_the_escape_ratio_clamps_to_0(xt, monkeypatch):
    """No escape at all (a zero shadow, so the ratio fitted on the sum is 0): one ``model_fit`` per series, not
    two, and the estimates are exactly those of esc=0."""
    _engine('pyxrf:')
    from skbeam.core.fitting import xrf_model as xm
    base = _run(xt, 'pyxrf:bgw=0.5/wt=data')
    calls = []
    fit = xm.ModelSpectrum.model_fit

    def counted(self, *a, **k):
        calls.append(1)
        return fit(self, *a, **k)
    monkeypatch.setattr(xm.ModelSpectrum, 'model_fit', counted)
    monkeypatch.setattr(xt, '_sk_escape', lambda xm_, snip, e, y, sel, p, bgw: np.zeros(int(np.sum(sel))))
    got = _run(xt, NEW['pyxrf'])
    assert len(calls) == 2                          # two series, one fit of the sum each
    assert got == base
