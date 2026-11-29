"""F32 (issue #150): Det_Th positions for a patched GID scan, from a template
frame's pinhole geometry (lss_core.gid_design). Checked on NX school scan 11,
whose own scan the designer reproduces."""
import math

import numpy as np
import pytest

from lss_core import gid, gid_design as gd, pinhole
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx11():
    exp = Experiment(SPEC)
    frames, _ = exp.gid_frames([11])
    level = gid.pinhole_frames(frames, gid.GIDParams.for_detector(np.shape(frames[0].data)))[0]
    return gd.from_experiment(exp, 11), level


def test_the_band_is_the_frames_own(nx11):
    t, level = nx11
    n = t.counts.shape[1]
    for f in (level[0], level[20], level[-1]):
        assert gd.band(t, math.degrees(f.geom.dth)) == pytest.approx(pinhole.frame_range(f, n), abs=1e-9)
    lo, hi = gd.band(t, 14.0)
    assert 2.3 < hi - lo < 2.5 and gd.band(t, 18.0)[1] - gd.band(t, 18.0)[0] > 2.8   # the footprint window widens


def test_nx11_is_its_own_design(nx11):
    """NX 11 steps Det_Th 14–18° by 0.1° (ascan dth 14 18 40): about 24 looks
    per bin. Asked for 24 looks over what NX 11 covers, from end to end, the
    designer gives the same 41 positions."""
    t, level = nx11
    n = t.counts.shape[1]
    real = np.array([pinhole.frame_range(f, n) for f in level])
    d = gd.design(t, (real[:, 0].min(), real[:, 1].max()), looks=24, ends='inside')
    assert d.frames == 41 and d.step == pytest.approx(0.1, abs=2e-4)
    assert d.dth[0] == pytest.approx(14.0, abs=1e-3) and d.dth[-1] == pytest.approx(18.0, abs=1e-2)
    assert d.spec_line() == 'ascan dth 14.000 18.000 40 <time>'
    col = math.degrees(pinhole.PIXEL_MM / t.geom.d_pinhole)
    grid = np.arange(real.min() + col / 2, real.max(), col)
    lk = gd.looks_per_bin(real, grid)
    mid = (grid >= 15.71) & (grid <= 17.21)
    assert lk[mid].min() == 24 and lk[mid].max() <= 26


@pytest.mark.parametrize('looks', [1, 3, 24])
def test_every_bin_gets_its_looks(nx11, looks):
    t, _ = nx11
    d = gd.design(t, (15.0, 19.0), looks=looks)
    assert d.looks_in_target().min() >= looks and d.notes == []
    assert np.allclose(np.diff(d.dth), d.step)
    assert d.ranges[0, 1] >= 15.0 and d.ranges[-1, 0] <= 19.0 and d.ranges[0, 0] < 15.0
    assert np.all(np.diff(d.qxy[:, 0]) > 0) and d.table().shape == (d.frames, 5)
    assert 'frames' in d.summary() and d.qxy[0, 0] == pytest.approx(
        gd.qxy(d.ranges[0, 0], t.geom.alpha, t.geom.beta0, t.geom.wavelength))


def test_qxy_and_refusals(nx11):
    t, _ = nx11
    wl = t.geom.wavelength
    assert gd.qxy(10.0, 0.0, 0.0, wl) == pytest.approx(4 * math.pi / wl * math.sin(math.radians(5.0)))
    for bad in (dict(two_theta=(17, 15)), dict(two_theta=(15, 17), looks=0), dict(two_theta=(15, 17), ends='both')):
        with pytest.raises(ValueError):
            gd.design(t, **bad)
