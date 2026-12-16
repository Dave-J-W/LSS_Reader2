"""PyXRF's fit of a series' sum, made once for the methods that make the same fit on the same draws
(xrf-fitbench#7: ``fitstudies/xrf_shootout.py`` ``sk_sum_fit``). A kept fit must hand out exactly what the fit would
give again.

- The memo's logic runs everywhere, on a stand-in for scikit-beam's ModelSpectrum.
- Every PyXRF method's estimates, to the last bit, against fits each made afresh: that comparison runs the tuned
  methods (``xrf_tune.run_method``), so it stays in xrf-fitbench beside them (#648)."""
import collections
from types import SimpleNamespace

import numpy as np
import pytest

from fitstudies import xrf_shootout as xs


class FakeModelSpectrum:
    """Records what is built and fitted; its "fit" is a plain function of the inputs."""
    built = []
    fits = []

    def __init__(self, p, names):
        FakeModelSpectrum.built.append((p, list(names)))
        self.scale = p['a']['value']

    def assemble_models(self):
        pass

    def model_fit(self, ch, y, weights=None):
        FakeModelSpectrum.fits.append(1)
        return SimpleNamespace(values={'amp': float(np.sum(y * weights)) * self.scale, 'x': float(ch[0])})


@pytest.fixture
def fake_xm(monkeypatch):
    FakeModelSpectrum.built, FakeModelSpectrum.fits = [], []
    monkeypatch.setattr(xs, '_SK_FITS', collections.OrderedDict())
    return SimpleNamespace(ModelSpectrum=FakeModelSpectrum)


def _inputs():
    p = {'a': {'value': 2.0, 'bound_type': 'fixed'}, 'non_fitting_values': {'background_width': 0.5}}
    ch = np.arange(1.0, 11.0)
    y = np.linspace(0.0, 9.0, 10)
    return p, ['Zn_K', 'Cu_K'], ch, y, 1.0 / np.sqrt(np.maximum(y, 1))


def test_the_same_inputs_make_one_fit(fake_xm):
    p, names, ch, y, w = _inputs()
    a = xs.sk_sum_fit(fake_xm, p, names, ch, y, w)
    b = xs.sk_sum_fit(fake_xm, p, names, ch.copy(), y.copy(), w.copy())
    assert len(FakeModelSpectrum.fits) == 1 and a.values == b.values


@pytest.mark.parametrize('change', ['value', 'nested', 'new key', 'names', 'channels', 'counts', 'one ulp',
                                    'weights', 'dtype'])
def test_any_changed_input_makes_a_new_fit(fake_xm, change):
    p, names, ch, y, w = _inputs()
    xs.sk_sum_fit(fake_xm, p, names, ch, y, w)
    p2, names2, ch2, y2, w2 = _inputs()
    if change == 'value':
        p2['a']['value'] = 2.0000000000000004
    elif change == 'nested':
        p2['non_fitting_values']['background_width'] = 1.0
    elif change == 'new key':
        p2['si_escape'] = {'value': 0.1}
    elif change == 'names':
        names2 = ['Cu_K', 'Zn_K']
    elif change == 'channels':
        ch2 = ch2 + 1
    elif change == 'counts':
        y2[3] += 1
    elif change == 'one ulp':
        y2[3] = np.nextafter(y2[3], np.inf)
    elif change == 'weights':
        w2 = w2 * 2
    elif change == 'dtype':
        y2 = y2.astype(np.float32)
    xs.sk_sum_fit(fake_xm, p2, names2, ch2, y2, w2)
    assert len(FakeModelSpectrum.fits) == 2


def test_the_values_handed_out_are_copies(fake_xm):
    p, names, ch, y, w = _inputs()
    a = xs.sk_sum_fit(fake_xm, p, names, ch, y, w)
    want = dict(a.values)
    a.values['amp'] = -1.0
    assert xs.sk_sum_fit(fake_xm, p, names, ch, y, w).values == want


def test_only_the_latest_fits_are_kept(fake_xm, monkeypatch):
    monkeypatch.setattr(xs, 'SK_FITS_KEPT', 2)
    p, names, ch, y, w = _inputs()
    for k in range(3):
        xs.sk_sum_fit(fake_xm, p, names, ch, y + k, w)
    assert len(xs._SK_FITS) == 2 and len(FakeModelSpectrum.fits) == 3
    xs.sk_sum_fit(fake_xm, p, names, ch, y + 2, w)           # kept
    assert len(FakeModelSpectrum.fits) == 3
    xs.sk_sum_fit(fake_xm, p, names, ch, y + 0, w)           # the oldest, dropped: fitted again
    assert len(FakeModelSpectrum.fits) == 4

