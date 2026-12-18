"""#780 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them, and
the tests refer to its entries by index.

#780 anchors the scatter model's Compton grid at the beam, so the model no longer jumps where a grid point crossed a
water shell's cutoff. On each whole scan, the window's per-element fit (rung 3 with 4, the scatter held, the scan's
own escape scale, #548), as #760's test runs it (card s95, the private trail):

- along the angle through the sum's scatter shape optimum, with every other parameter held, the deviance has no step:
  its largest change between angles 1e-5 degrees apart, over +-0.01 degrees, is under 0.1 (measured: 0.002 and 5e-5;
  on the grid before #780, 1363 on the first scan, whose optimum sat on a step's edge);
- the closed-form Jacobian (#641) and scipy's own steps give the same fit: the sum's areas agree to 1e-5 relative
  at the strong points, where the sum's line stands at 20 of its errors (measured: 1e-6; before #780, 0.32 % on the
  first scan, #760's move)."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_real_sum_s_scatter_shape_is_smooth_in_the_angle_and_either_jacobian_finds_it(k, monkeypatch):
    from scipy.optimize import least_squares
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import scatter as S
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    options = dict(options, escape_scale=esc['scale'])
    shapes = []
    real_fit = S._Scatter.fit

    def kept(self, p0=None, angles=(70.0, 95.0, 120.0)):
        out = real_fit(self, p0, angles)
        shapes.append((self, out))
        return out

    monkeypatch.setattr(S._Scatter, 'fit', kept)
    closed = F.fit_elements(each, total, dict(options))
    sm, (p, _perr, _dev, _dof) = shapes[0]                      # the sum's shape, fitted first
    ia = sm.names.index('angle')

    def dev_at(angle):
        q = np.array(p, float)
        q[ia] = angle
        return float(np.sum(sm.resid(q) ** 2))

    devs = np.array([dev_at(p[ia] + d) for d in np.linspace(-0.01, 0.01, 2001)])
    assert np.max(np.abs(np.diff(devs))) < 0.1, np.max(np.abs(np.diff(devs)))
    monkeypatch.setattr(S, 'least_squares', lambda *a, jac=None, **kw: least_squares(*a, **kw))   # scipy's steps
    steps = F.fit_elements(each, total, dict(options))
    for fit in (closed, steps):
        assert not getattr(fit, 'failed', '')
    t1, t0 = np.asarray(closed.total_I, float), np.asarray(steps.total_I, float)
    strong = np.isfinite(t0) & (t0 > 20 * np.asarray(steps.total_dI, float))     # the sum's line at 20 of its errors
    assert strong.sum() > 0.5 * len(t0)
    assert np.max(np.abs(t1[strong] / t0[strong] - 1)) < 1e-5, np.max(np.abs(t1[strong] / t0[strong] - 1))
