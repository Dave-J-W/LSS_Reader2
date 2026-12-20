"""#705 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them, and
the tests refer to its entries by index.

On one scan, at points below the edge, the per-element fit (the window's default: rung 3 with 4, the scatter held,
the scan's own escape scale) went to the model's floor:
- where an element's start lay below the floor in every channel with counts, the fit never moved and stated an error
  near 1e-9, some 2e4 times below its neighbours';
- where a negative line dug into channels with no counts, the error came out up to 9 times too small (one area read
  -17 errors where the profile likelihood puts it under 2 from 0).

Since #705 (``elements._poisson_map``: a start from the data, a cost below the floor, the information of the channels
above it and the profile likelihood where the model touched it), no fit ends on the floor where there are counts,
every element's error below the edge is at least a fifth of its median there (gidder, 2026-12-16: at least 0.45 of it;
before, 3.7e-5), and more than 40 eV below the tabulated edge, where no line is excited yet, every area lies within 5
errors of 0 (measured: within 4.1; before, up to 4.8e4). Nearer the edge the line already rises (more than 5 errors
from about 30 eV below it on both scans), so those points are not held to 0."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_no_real_per_element_fit_states_an_error_from_the_floor(k, monkeypatch):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    options = dict(options, escape_scale=esc['scale'])           # the window's default since #548 part 2
    below, deep = beams <= esc['edge'][1], beams <= esc['edge'][1] - 0.04
    assert below.sum() > 10 and deep.sum() > 10
    ends = []
    pm = E._poisson_map

    # every argument of E._poisson_map, passed on: #773 added the shape's pulls (#789 found this patch stale), and
    # #739 step 6 the weights' sig (stale again until this patch took it, as test_private_shape_pull's was, #830)
    def watched(m, n, th0, lo, hi, prior, shape_prior=None, sig=None):
        out = pm(m, n, th0, lo, hi, prior, shape_prior, sig=sig)
        ends.append(E._floored(m, n, out[0]))
        return out
    monkeypatch.setattr(E, '_poisson_map', watched)
    fit = F.fit_elements(each, total, dict(options))
    assert not getattr(fit, 'failed', '') and len(fit.each) == 7
    assert ends and not any(ends)                                 # no fit left on the floor where there are counts
    for el in fit.each:
        I, dI = np.asarray(fit.each[el]['I'], float), np.asarray(fit.each[el]['dI'], float)
        assert np.all(np.isfinite(I)) and np.all(dI > 0)
        med = np.median(dI[below])
        assert np.min(dI[below]) > 0.2 * med, (el, float(np.min(dI[below]) / med))
        z = np.abs(I[deep]) / dI[deep]
        assert np.max(z) < 5, (el, float(np.max(z)))              # no line yet: areas near 0
