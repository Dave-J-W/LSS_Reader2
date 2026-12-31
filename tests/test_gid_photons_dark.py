"""GID per incident photon subtracts Monc's dark rate, as every other per-photon factor does (#936, stage 4 of the
pre-reduction refactor #929, ``PreReduction.photons_dark``): each GID frame carries its scan's Monc rate
(``monitor.scan_rate``, as the cuts take it) and ``gid.frame_scale`` takes the dark off at that rate; the option off
gives the factor without it, as before. GID's background scale (``prereduce.frame_factors``) already took it."""
import os

import pytest

from lss_core import gid as gidmod
from lss_core.experiment import Experiment, _gid_params_of
from lss_core.monitor import scan_rate
from lss_core.prereduce import PreReduction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def test_the_object_gives_gid_its_dark_rate_setting():
    assert 'photons_dark' not in PreReduction(by='photons').gid_params()          # the default: nothing written
    assert PreReduction(by='photons', photons_dark=False).gid_params() == {
        'normalise': 'photons', 'gain': False, 'photons_dark': False}
    got = _gid_params_of(None, PreReduction(by='photons', photons_dark=False))
    assert got['photons_dark'] is False and gidmod.GIDParams(**got).photons_dark is False
    assert _gid_params_of(gidmod.GIDParams(photons_dark=False), PreReduction()).photons_dark is True
    assert 'photons_dark' not in repr(gidmod.GIDParams(photons_dark=False))      # a recipe's params read as before


@pytest.fixture(scope='module')
def nx11():
    exp = Experiment(NX)
    frames, _det = exp.gid_frames([11], pre=PreReduction(by='photons'))
    return exp, frames


def test_each_gid_frame_carries_its_scan_s_monc_rate(nx11):
    exp, frames = nx11
    want = scan_rate(exp.scans[11].columns)
    assert want == pytest.approx(3.155e5, rel=1e-3)                    # NX 11: 3.16e5 Monc counts/s
    assert len(frames) == 41 and all(f.rate == want for f in frames)


def test_per_photon_s_frame_scale_subtracts_the_dark_rate_unless_off(nx11):
    _exp, frames = nx11
    f = frames[0]
    on, note_on = gidmod.frame_scale(f, 'photons', None, True, True)
    off, note_off = gidmod.frame_scale(f, 'photons', None, True, False)
    assert on / off == pytest.approx(f.rate / (f.rate - 50.0), rel=1e-12)        # x1.000158 on NX 11
    assert 'dark subtracted at 3.155e+05 counts/s' in note_on and 'dark not subtracted' in note_off
    import dataclasses
    unknown = dataclasses.replace(f, rate=None)                                  # no rate known: as before
    assert gidmod.frame_scale(unknown, 'photons', None, True, True)[0] == off
    for normalise in ('monitor', 'absorbers'):                                   # per monitor: no dark to take off
        assert gidmod.frame_scale(f, normalise)[0] == gidmod.frame_scale(f, normalise, dark=False)[0]
