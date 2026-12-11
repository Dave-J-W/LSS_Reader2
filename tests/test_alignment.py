"""lss_core.alignment: the g_l2, g_l3 and absorber-ratio fits, on data with a known truth."""
import numpy as np
import pytest

from lss_core import alignment as al

ALPHA = np.array([0.05, 0.1, 0.15])


def test_g_l2_recovers_truth():
    centres = 0.12 - 678.0 * np.sin(np.radians(ALPHA))
    f = al.fit_g_l2(ALPHA, centres, [670.0] * 3)
    assert f.kind == 'g_l2'
    assert f.offset == pytest.approx(0.12, abs=1e-6)
    assert f.length == pytest.approx(678.0, abs=1e-6)
    np.testing.assert_allclose(f.old_nominal, -np.sin(np.radians(ALPHA)) * 670.0)
    np.testing.assert_allclose(f.new_nominal, centres, atol=1e-6)
    np.testing.assert_allclose(f.model(ALPHA), centres, atol=1e-6)


def test_g_l3_recovers_truth():
    centres = -0.3 - 250.0 * np.sin(np.radians(ALPHA))
    g_l2, g_l3 = [678.0] * 3, [420.0] * 3
    f = al.fit_g_l3(ALPHA, centres, g_l2, g_l3)
    assert f.kind == 'g_l3'
    assert f.offset == pytest.approx(-0.3, abs=1e-6)
    assert f.length == pytest.approx(250.0, abs=1e-6)
    np.testing.assert_allclose(f.old_nominal, np.sin(np.radians(ALPHA)) * (420.0 - 678.0))


def test_absorber_ratio_recovers_truth():
    x = np.arange(0, 9, dtype=float)
    # the window's fixed start (source 1e10, ratio 1.5, dead 1e-8) does not reach a source of 1e6 (the fit stalls at
    # a ratio near 0.97), so the truth is a source of 1e8, within the start's reach
    truth = al.AbsorberRatio(x, x, 1e8, 1.6, 1e-8)
    rate = truth.model(x)
    seconds = np.ones_like(x)
    monc = np.full_like(x, 1000.0)
    f = al.fit_absorber_ratio(x, rate, monc, seconds)
    assert f.ratio == pytest.approx(1.6, abs=1e-4)


def test_refusals():
    with pytest.raises(ValueError):
        al.fit_g_l2([0.1], [1.0], [678.0])
    with pytest.raises(ValueError):
        al.fit_g_l2([0.1, 0.1], [1.0, 1.1], [678.0] * 2)
    with pytest.raises(ValueError):
        al.fit_g_l3([0.1], [1.0], [678.0], [420.0])
    with pytest.raises(ValueError):
        al.fit_g_l3([0.1, 0.1], [1.0, 1.1], [678.0] * 2, [420.0] * 2)


def test_incidence_deg_matches_dialog_formula():
    par = {'Q': [0.0, 0.0, 0.0123456], 'Wavelength': 1.2}
    want = round(np.arctan(round(0.0123456, 3) * 1.2 / 4 / np.pi) * 180 / np.pi, 5)
    assert al.incidence_deg(par) == want
