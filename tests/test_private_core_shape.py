"""#739 step 2 (the line's core in the per-element fit) on the owner's real seven-element energy scans (rule 16; private
data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Built-in tail-scatter (the tail, the step and the scatter held) with its Peak shape set to the pseudo-Voigt, on the
whole scan as the window's per-element fit runs it (the scan's own escape scale, as #760's test does; card s96, the
private trail), against the same preset with the Gaussian core:

- it fits: no failure, every area and error finite (the sum's at each point, Combined, each element's), the
  pseudo-Voigt's share held on the series' sum between 0 and 1;
- where the sum's line stands at 20 of its errors, Combined is within 15 % of the Gaussian core's (a bound that
  catches a slip in the core's area, pi / 2 against the Gaussian's 1.06, which would read some 47 % off). Measured on
  card s96: +9.2 to +10.9 % on the first scan, whose series' sum takes a Lorentzian share of 0.28 (4.3 % of the line
  beyond the window, and 5 % more counts inside it than the Gaussian's, taken from the straight background), and +1.6
  to +1.9 % on the second (share 0.06). Which core is right is not decided here: the core is the user's choice, and
  every built-in stays Gaussian."""
from dataclasses import replace

import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]
BOUND = 0.15


def _fit(k, core):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import presets as P
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]

    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    p = P.built_in('tail-scatter')
    P.set_path(p, 'sum.shape', core)
    opts = {kk: v for kk, v in options.items() if kk not in ('shape', 'scatter')}
    opts.update(options=replace(options['options'], shape=core), escape_scale=esc['scale'], preset=p)
    E.fit_elements = keep
    try:
        fit = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
    return fit, got[-1]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_pseudo_voigt_core_with_the_tail_and_the_held_scatter_fits_the_real_scan(k):
    pv, fc = _fit(k, 'pseudo-voigt')
    ga, _ = _fit(k, 'gaussian')
    assert not pv.failed and fc.options.core == 'pseudo-voigt' and fc.options.scatter != 'none'
    assert 0.0 <= fc.line_shape['total']['eta'] <= 1.0
    for arr in (pv.total_I, pv.total_dI, pv.combined['I'], pv.combined['dI']):
        assert np.all(np.isfinite(np.asarray(arr, float)))
    for e in pv.each:
        assert np.all(np.isfinite(np.asarray(pv.each[e]['dI'], float)[np.isfinite(np.asarray(pv.each[e]['I'], float))]))
    t, dt = np.asarray(ga.total_I, float), np.asarray(ga.total_dI, float)
    strong = np.isfinite(t) & (t > 20 * dt)
    assert strong.sum() > 0.3 * len(t)
    a, g = np.asarray(pv.combined['I'], float)[strong], np.asarray(ga.combined['I'], float)[strong]
    assert np.max(np.abs(a / g - 1)) < BOUND, np.max(np.abs(a / g - 1))
