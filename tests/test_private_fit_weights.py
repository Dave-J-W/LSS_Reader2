"""#739 step 6 (the per-element fit takes the Weights row: Poisson or data weights) on the owner's real seven-element
energy scans (rule 16; private data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Built-in tail-scatter (the default: the tail, the step and the scatter held) as the window's per-element fit runs it
on the whole scan (the scan's own escape scale; the line asked for as its centre, as the window gives it), with data
weights (the window's ``poisson=False``, which the per-element fit now takes too) and with Poisson's (the default):

- every point of the sum and each element has a number and a finite error above 0, and the method says the weights;
- Combined with data weights is recorded beside Poisson's, in Poisson's errors (a characterisation, not a bound:
  card s102 found a median +0.18 and +0.03 of an error, the range -4.2 to +2.1, the low end at weak points by the edge).

Card s102 (the private trail) looked at the numbers by beam."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _fit(k, poisson):
    from dataclasses import replace
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import presets as P
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]

    each, total, options, beams, window = tpe._whole(k)
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    options['options'] = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    opts = {kk: v for kk, v in options.items() if kk not in ('shape', 'scatter')}
    opts.update(escape_scale=esc['scale'], preset=P.built_in('tail-scatter'), strip_escapes=True, poisson=poisson)
    E.fit_elements = keep
    try:
        fit = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
    return fit, got[-1]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_data_weights_on_the_real_energy_scans(k):
    fitp, fcp = _fit(k, True)
    fitd, fcd = _fit(k, False)
    assert fitp.failed is None and fitd.failed is None
    assert (fcp.options.weights, fcd.options.weights) == ('poisson', 'data')
    assert "weights: least squares on the spectrum's own sigma" in fcd.method and 'weights' not in fcp.method
    for rs in [fcd.total] + fcd.each:
        for r in rs:
            if r is not None:
                assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
    a_p = np.array([c['area'] for c in fcp.combined])
    e_p = np.array([c['area_err'] for c in fcp.combined])
    a_d = np.array([c['area'] for c in fcd.combined])
    d = (a_d - a_p) / e_p
    print('scan index %d: Combined, data - Poisson, in Poisson\\'s errors: median %+.2f, range %+.2f to %+.2f'
          % (k, np.median(d), d.min(), d.max()))
    assert np.all(np.isfinite(d))
