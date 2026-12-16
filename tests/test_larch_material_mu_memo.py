"""xraydb's material_mu kept per process for Larch's fits (xrf-fitbench#8: ``fitstudies/xrf_shootout.py``
``larch_keep_mu``). A kept result must be exactly what material_mu would compute again.

- The memo's logic runs everywhere, on a stand-in function.
- A Larch method's estimates, to the last bit, with and without the memo: that comparison runs a tuned method
  (``xrf_tune.run_method``), so it stays in xrf-fitbench beside them (#648)."""
import importlib

import numpy as np
import pytest

from fitstudies import xrf_shootout as xs


@pytest.fixture
def kept(monkeypatch):
    monkeypatch.setattr(xs, '_MU', xs.collections.OrderedDict())
    calls = []

    def mu(material, energy, density=None, kind='total'):
        calls.append((material, kind))
        return np.asarray(energy, float) * (2.0 if kind == 'photo' else 1.0) + (density or 0.0)
    return xs._kept_material_mu(mu), calls


def test_the_same_arguments_compute_once_and_hand_out_copies(kept):
    mu, calls = kept
    e = np.linspace(1000.0, 20000.0, 2048)
    a = mu('Si', e, density=None, kind='total')
    a[0] = -1.0                                      # a caller changing what it got
    b = mu('Si', e.copy(), density=None, kind='total')
    assert len(calls) == 1 and b[0] == 1000.0 and np.array_equal(b, e)


@pytest.mark.parametrize('change', ['material', 'kind', 'density', 'one ulp', 'dtype', 'positional'])
def test_any_changed_argument_computes_again(kept, change):
    mu, calls = kept
    e = np.linspace(1000.0, 20000.0, 16)
    mu('Si', e, density=None, kind='total')
    if change == 'material':
        mu('Ge', e, density=None, kind='total')
    elif change == 'kind':
        mu('Si', e, density=None, kind='photo')
    elif change == 'density':
        mu('Si', e, density=2.33, kind='total')
    elif change == 'one ulp':
        e2 = e.copy()
        e2[3] = np.nextafter(e2[3], np.inf)
        mu('Si', e2, density=None, kind='total')
    elif change == 'dtype':
        mu('Si', e.astype(np.float32), density=None, kind='total')
    elif change == 'positional':                     # the same call written otherwise: kept apart, never mixed up
        mu('Si', e, None, 'total')
    assert len(calls) == 2


def test_scalars_pass_through_and_the_kept_are_bounded(kept, monkeypatch):
    mu, calls = kept
    monkeypatch.setattr(xs, 'MU_KEPT', 3)
    assert mu('Si', 1740.0) == 1740.0 and mu('Si', 1740.0) == 1740.0 and len(calls) == 1
    for k in range(4):
        mu('Si', float(k))
    assert len(xs._MU) == 3


def test_larch_keep_mu_wraps_once():
    pytest.importorskip('larch')
    lx = importlib.import_module('larch.xrf.xrf_model')
    xs.larch_keep_mu()
    first = lx.material_mu
    xs.larch_keep_mu()
    assert lx.material_mu is first and hasattr(first, 'kept_from')

