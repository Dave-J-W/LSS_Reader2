"""#641 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them, and
the tests refer to its entries by index.

#641 gives the scatter peak's shape fits (``scatter._Scatter.fit``) their Jacobian in closed form where the model is
linear or exponential in a parameter, and steps only the six others; before, scipy stepped every parameter
(``least_squares``' '2-point'). The fit takes a slightly different path to its optimum, so the numbers move a little.
On each whole scan, the window's per-element fit (rung 3 with 4, the scatter held, the scan's own escape scale, #548)
with the closed-form columns against the same fit with scipy's steps (main's fit, rebuilt here by dropping the
Jacobian):

- above the edge, every element's I moves by under 0.2 of its error and its dI by under 0.1 % (gidder, 2026-12-16:
  under 0.011 and 0.051 of the error on the two scans, dI under 7e-5 relative);
- below the edge, where the line is not excited and the held scatter is most of the window, 95 % of the points move
  by under 0.05 of their error and none by more than 0.5 (measured: 95 % within 0.013, the largest 0.16 at one point);
- neither fit refuses.

#705 left out: at a few points below the edge of one scan, the per-element fit is degenerate either way (dI near
1e-9; there an area moves with any change to the model). Points where either fit's dI is under 1e-3 of the element's
median dI are left out, at most two per element."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_closed_form_jacobian_moves_the_real_areas_far_inside_their_errors(k, monkeypatch):
    from scipy.optimize import least_squares
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import scatter as S
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    assert esc is not None and esc['used']
    options = dict(options, escape_scale=esc['scale'])           # the window's default since #548 part 2
    above = beams > esc['edge'][1]
    after = F.fit_elements(each, total, dict(options))
    monkeypatch.setattr(S, 'least_squares', lambda *a, jac=None, **kw: least_squares(*a, **kw))   # scipy's steps
    before = F.fit_elements(each, total, dict(options))
    for fit in (after, before):
        assert not getattr(fit, 'failed', '')
        assert len(fit.each) == 7
    low = []
    for el in after.each:
        I1, dI1 = np.asarray(after.each[el]['I'], float), np.asarray(after.each[el]['dI'], float)
        I0, dI0 = np.asarray(before.each[el]['I'], float), np.asarray(before.each[el]['dI'], float)
        assert np.all(np.isfinite(I1)) and np.all(dI1 > 0)
        sane = (dI1 > 1e-3 * np.median(dI1)) & (dI0 > 1e-3 * np.median(dI0))
        assert (~sane).sum() <= 2, (el, int((~sane).sum()))       # #705's degenerate points, no more
        up = sane & above
        assert np.max(np.abs(I1 - I0)[up] / dI0[up]) < 0.2, el
        assert np.max(np.abs(dI1 / dI0 - 1)[up]) < 1e-3, el
        low.append((np.abs(I1 - I0) / dI0)[sane & ~above])
    low = np.concatenate(low)
    assert np.percentile(low, 95) < 0.05 and np.max(low) < 0.5, (np.percentile(low, 95), np.max(low))
