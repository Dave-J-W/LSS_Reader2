"""The owner, 2026-11-28: "default fits should not be allowed timescales that
overfit noise", and "display multiple fits of dynamic data and let the user
decide which is correct" (#219). An exponential's time constant must span
MIN_TAU_FRAMES point spacings; a fit pressed against that bound is kept and
shown but not used by default; the user can choose any fitted model."""
import numpy as np
import pytest

from lss_core import trends

T = np.arange(21) * 10.0 + 5.0          # 21 frames of 10 s


def _one_high_frame(seed, jump=0.12):
    """A slow 10 % rise with 1.5 % noise and the first frame 12 % high: P4- and NX 15-like."""
    rng = np.random.default_rng(seed)
    mu = 1.0 + 0.10 * T / T[-1]
    y = mu * (1 + 0.015 * rng.standard_normal(T.size))
    y[0] = mu[0] * (1 + jump)
    return y, np.full(T.size, 0.015)


def test_a_fit_at_the_bound_is_shown_but_not_the_default():
    chased, held = 0, 0
    for seed in range(20):
        y, s = _one_high_frame(seed)
        free = trends.compare(T, y, s, errors='scatter', min_tau=0)
        default = trends.compare(T, y, s, errors='scatter')
        assert default.min_tau == pytest.approx(30.0)
        assert 'double exponential' in default.fits and default.fits['double exponential'].ok   # still fitted, drawn
        if free.change is not None and free.change.confident < 20:              # the unbounded fit chased the frame
            chased += 1
            held += default.change.confident >= 20
    assert chased >= 1 and held == chased      # the default never rests a 5 % change on one frame


def test_the_bound_follows_the_spacing_and_can_be_lifted():
    y, s = _one_high_frame(0)
    assert trends.compare(T * 3, y, s).min_tau == pytest.approx(90.0)
    assert trends.compare(T, y, s, min_tau=0).min_tau == 0
    assert trends.compare(T, y, s, min_tau=50).min_tau == 50
    c = trends.compare(T, y, s)
    for m in ('exponential', 'double exponential'):
        f = c.fits[m]
        if f.ok:
            assert np.all(np.abs(f.params[1::2]) <= 1 / c.min_tau * (1 + 1e-6))
            assert ('τ at its lower bound' in f.describe()) == f.at_bound


def test_the_user_chooses_the_model_behind_the_change_time():
    y, s = _one_high_frame(1)
    c = trends.compare(T, y, s, errors='scatter')
    auto = c.change
    lin = c.choose('linear')
    assert c.chosen == 'linear' and lin.model == 'linear'
    assert c.choose(None) is auto and c.chosen == ''
    with pytest.raises(ValueError):
        c.choose('quadratic')


def test_a_burn_takes_the_users_choice_and_nx15_separated_no_longer_chases():
    from lss_core.experiment import Experiment
    exp = Experiment('sample_data/NX_school/2026sep/20260923')
    r = exp.burn(15, estimator='separated', companion=False)
    assert r.trends['fwhm'].fits['double exponential'].at_bound
    assert r.safe_time()[0] > 30                       # 39 s; 0.8 s before the bound
    c = exp.burn(15, estimator='separated', companion=False, choose={'fwhm': 'linear'})
    assert c.choices() == {'fwhm': 'linear'} and c.trends['fwhm'].change.model == 'linear'
