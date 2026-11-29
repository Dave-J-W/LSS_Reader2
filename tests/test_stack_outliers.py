"""F40 (issue #150): pixels of a stack of frames at the same conditions that
Poisson cannot explain from the other frames are left out before the sum
(lss_core.stack). Invariant: with nothing left out, the sum is
cuts.sum_frames's, bit for bit."""
import numpy as np
import pytest

from lss_core import cuts, stack
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'
SHAPE = (195, 487)
YY, XX = np.mgrid[:SHAPE[0], :SHAPE[1]]
MU = 2.0 + 500.0 * np.exp(-((XX - 240) ** 2 / 200.0 + (YY - 100) ** 2 / 50.0))   # a peak on a background of 2


def _stack(rng, n=5, mu=MU, w=None):
    w = np.ones(n) if w is None else np.asarray(w, float)
    return [rng.poisson(mu * wi).astype(float) for wi in w], w


def test_nothing_left_out_is_sum_frames_exactly():
    rng = np.random.default_rng(0)
    counts, w = _stack(rng, w=[0.9, 1.0, 1.1, 1.2, 0.8])
    d = [c / wi for c, wi in zip(counts, w)]
    e = [np.sqrt(np.maximum(c, 1)) / wi for c, wi in zip(counts, w)]
    for mask in (None, np.zeros((5,) + SHAPE, bool)):
        a, b = stack.masked_sum(d, e, w, mask), cuts.sum_frames(d, e, w)
        assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    mask = np.zeros((5,) + SHAPE, bool)
    mask[2, 7, 9] = True
    a = stack.masked_sum(d, e, w, mask)
    keep = [0, 1, 3, 4]
    assert a[0][7, 9] == pytest.approx(sum(counts[k][7, 9] for k in keep) / sum(w[k] for k in keep))
    assert np.array_equal(a[0][8], cuts.sum_frames(d, e, w)[0][8])


def test_pure_poisson_stacks_keep_every_pixel():
    """The false-alarm budget is 1e-3 per stack: 30 stacks of five frames
    (14 million pixel tests), with uneven monitors, at a background of 2 and
    of 0.05 (where a rate estimate of 0 from the other frames is common)."""
    rng = np.random.default_rng(1)
    lost = 0
    for k in range(30):
        mu = MU if k % 2 else MU - 2.0 + 0.05
        counts, w = _stack(rng, mu=mu, w=rng.uniform(0.8, 1.2, 5))
        r = stack.find(counts, w)
        lost += r.n_rejected
        assert r.alpha == pytest.approx(1e-3 / r.tested) and r.notes == []
    assert lost == 0


def test_spikes_are_found_where_they_stand_6_sigma_out():
    rng = np.random.default_rng(2)
    counts, w = _stack(rng)
    hits = [(1, 50, 60, 30), (3, 100, 240, 200), (0, 10, 10, 12)]     # +30 on 2, +200 on 502, +12 on 2
    for i, y, x, a in hits:
        counts[i][y, x] += a
    r = stack.find(counts, w)
    assert r.mask[1, 50, 60] and r.mask[3, 100, 240]
    assert not r.mask[0, 10, 10]                    # P(≥ 14 of 22 at 1/5) ~ 1e-5: not 6 σ (as measured)
    assert r.n_rejected == 2 and r.per_frame() == [0, 1, 0, 1, 0] and 'left out' in r.summary()
    two, w2 = _stack(rng, n=2)
    two[0][30, 30] += 40
    r2 = stack.find(two, w2)                       # two frames: a hit in one is seen against the other
    assert r2.mask[0, 30, 30] and r2.n_rejected == 1


def test_a_frame_wide_change_is_not_a_spike():
    """30 % over five frames that the monitor missed: the frames' shares take
    it up (scale 0.87 to 1.13); without them two bright pixels go."""
    rng = np.random.default_rng(3)
    counts = [rng.poisson(MU * (1 + 0.3 * i / 4)) for i in range(5)]
    r = stack.find(counts, np.ones(5))
    assert r.n_rejected == 0 and r.scale[0] < 0.9 < 1.1 < r.scale[-1]
    assert stack.find(counts, np.ones(5), scale_frames=False).n_rejected > 0


def test_refusals():
    with pytest.raises(ValueError):
        stack.find([np.ones(3)], [1.0])
    with pytest.raises(ValueError):
        stack.find([np.ones(3), np.ones(3)], [1.0, 0.0])
    with pytest.raises(ValueError):
        Experiment(SPEC).cut([14], 'Pix H', (40, 60), reject=True)          # not summed


def test_nx_stacks():
    """NX school scan 14 (21 frames at fixed geometry): nothing left out, and
    the cut equals the plain summed cut exactly. Scan 15, a GID burn: one
    pixel of the first frame, which fades from 102 to 26 counts over the burn
    (a sample that changes is read as outliers; as coded, 2026-11-29)."""
    exp = Experiment(SPEC)
    plain = exp.cut([14], 'Pix H', (40, 60), summed=True)
    got = exp.cut([14], 'Pix H', (40, 60), summed=True, reject=True)
    assert got.rejection.n_rejected == 0 and np.array_equal(got.cuts[0], plain.cuts[0])
    burn = exp.cut([15], 'Pix H', (40, 60), summed=True, reject=True)
    r = burn.rejection
    assert r.n_rejected == 1 and r.per_frame()[0] == 1 and r.mask[0, 54, 51]
    assert not np.array_equal(burn.cuts[0], exp.cut([15], 'Pix H', (40, 60), summed=True).cuts[0])
