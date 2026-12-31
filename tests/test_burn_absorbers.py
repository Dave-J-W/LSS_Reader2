"""The burn test follows the absorbers switch in both its geometries (the stage-1 note's finding 2, #929): the GID
page's burn passed the frame keywords alone, so a scan the burn test takes in reflectivity geometry kept its absorbers
in while the absorbers badge said out. Dividing by T(n) rescales a burn's intensities and errors by one constant per
scan, and its change times should not move (an invariant, docs/physics_notes.md I58). On NX scan 7 they did, through
the trend fit's own scale dependence, until #944 made the fit scale-invariant."""
import os

import numpy as np
import pytest

from lss_core import absorbers
from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def test_the_burn_keywords_follow_the_absorbers_switch_in_both_geometries():
    # the frame keywords for the GID geometry (absfac) and absorbers_out for the reflectivity geometry
    assert PreReduction().call_kw('burn') == {'absorbers_out': True}
    assert PreReduction(absorbers=False).call_kw('burn') == {'absfac': 1.0}         # both keep them in
    assert PreReduction(by='Monp').call_kw('burn') == {'divide_by': 'Monp', 'absorbers_out': True}
    assert PreReduction(by='photons').call_kw('burn') == {'per_photon': True, 'absorbers_out': True}
    assert PreReduction(gain=False, absorbers=False).call_kw('burn') == {'monitor_gain': False, 'absfac': 1.0}
    assert PreReduction(flat_field='stored').call_kw('burn') == {'pre': PreReduction(flat_field='stored')}


@pytest.fixture(scope='module')
def nx():
    return Experiment(NX)


def _change(res):
    t = res.trends['intensity']
    return t.best, t.change.best


@pytest.mark.parametrize('scan', [8, 9])
def test_a_burn_divided_by_its_absorbers_is_one_constant_per_scan(nx, scan):
    """NX scans 8 and 9, which the burn test takes in reflectivity geometry with absorbers in: the values and errors
    divided by T(n) are the values kept per monitor times 1/T(n) of the scan's setting, one constant (the frames'
    own factor, absorbers.attenuation of the scan's model); the model chosen and the 5 % change time do not move."""
    kept = nx.burn(scan)
    out = nx.burn(scan, absorbers_out=True)
    assert kept.kind == out.kind == 'reflectivity'
    frame = nx.frames([scan])[0]
    want = absorbers.attenuation(nx._frame_absfac(scan, PreReduction()), frame.absorber)
    assert want > 100                                                 # absorbers in: 9571 and 994 on NX
    (v0, e0), (v1, e1) = kept.values['intensity'], out.values['intensity']
    ok = v0 != 0
    assert ok.sum() >= 20
    assert np.allclose(v1[ok] / v0[ok], want, rtol=1e-12, atol=0)
    assert np.allclose(e1[ok] / e0[ok], want, rtol=1e-12, atol=0)
    (m0, c0), (m1, c1) = _change(kept), _change(out)
    assert m0 == m1 and c1 == pytest.approx(c0, rel=1e-6)


def test_a_burn_s_change_times_do_not_follow_the_scale(nx):
    """NX scan 7 divided by its absorbers' transmission (x1.46e5) chose another model until #944, the double
    exponential's bounded fit converging differently at that scale; the trend fitters now work on y / 2^k
    (trends._y_rescaled), so the model and the change time are the same (I58)."""
    kept, out = nx.burn(7), nx.burn(7, absorbers_out=True)
    (m0, c0), (m1, c1) = _change(kept), _change(out)
    assert m0 == m1 and c1 == pytest.approx(c0, rel=1e-6)
