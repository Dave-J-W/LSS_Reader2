"""#398: the fits made faster give the same numbers (invariant I47: results do not depend on the number of workers,
and the speed-ups are exact: same floats as the plain loops they replace)."""
import numpy as np
import pytest

from lss_core import trends


def _curves():
    rng = np.random.default_rng(11)
    out = []
    for n, span in ((12, 100.0), (21, 600.0), (40, 3600.0)):
        t = np.linspace(0, span, n)
        for y in (100 * np.exp(-t / (span / 8)) + 80 * np.exp(-t / (span / 1.5)),
                  100 * np.exp(-t / (span / 3)), 100 + 0 * t, 100 + 30 * (t / span), 100 * np.exp(t / (span * 2))):
            sg = 1.5 + 0 * t
            out.append((t, y + rng.normal(0, sg), sg))
    return out


@pytest.mark.parametrize('use_kmax', [False, True])
def test_the_grid_of_rate_pairs_screened_at_once_chooses_as_the_loop_did(use_kmax):
    for t, y, s in _curves():
        T = max(t.max() - t.min(), 1e-12)
        kmax = 1.0 / trends._min_spacing_tau(t) if use_kmax else np.inf
        ks = trends._rates(T, 41, kmax)
        w = 1 / s
        assert trends._grid_double(t, y, w, ks) == trends._grid_double_loop(t, y, w, ks)


@pytest.mark.filterwarnings("ignore:overflow")
def test_the_grid_falls_back_to_the_loop_where_the_exponentials_overflow():
    t = np.linspace(0, 1000.0, 20)
    ks = np.array([-1.0, 0.0, 1.0, 2.0])          # exp(2000) is inf
    y, w = 100 + 0 * t, np.ones(20)
    got, ref = trends._grid_double(t, y, w, ks), trends._grid_double_loop(t, y, w, ks)
    assert (got is None) == (ref is None)
    if ref is not None:
        assert got == ref


def test_the_lean_exponential_models_give_the_floats_of_model_value():
    t = np.linspace(0, 500.0, 37)
    for p in ((120.0, -0.01), (3.0, 0.02), (1.0, 5.0), (1.0, -5.0)):
        assert np.array_equal(trends._f('exponential')(t, *p), trends.model_value('exponential', p, t))
    for p in ((120.0, -0.01, 40.0, 0.003), (3.0, 0.5, -2.0, -2.0), (1.0, 5.0, 1.0, -5.0)):
        assert np.array_equal(trends._f('double exponential')(t, *p), trends.model_value('double exponential', p, t))
    P = np.array([[120.0, -0.01], [3.0, 2.0]])
    ref = np.stack([p0 * np.exp(np.clip(k * t, -700, 700)) for p0, k in P])
    assert np.array_equal(trends.model_value('exponential', [P[:, :1], P[:, 1:]], t[None, :]), ref)


def test_the_escape_fractions_kept_per_energy_axis_are_the_scalar_loops():
    from lss_core import fluorescence as fl
    e = np.linspace(2.0, 11.0, 300)
    up = e + fl.SI_KA_KEV
    ref = np.array([fl.si_escape_fraction(v) for v in up])
    assert np.array_equal(fl._escape_fractions(up), ref) and np.array_equal(fl._escape_fractions(up.copy()), ref)
    d = np.column_stack([e, 100 + 0 * e, 10 + 0 * e])
    out = fl.strip_escape(d, 0.8)
    assert np.array_equal(out[:, 1], d[:, 1] - 0.8 * ref * np.interp(up, e, d[:, 1], right=0.0))
    assert not fl._escape_fractions(up).flags.writeable
