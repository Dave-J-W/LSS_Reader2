"""#739 step 7 (the linear solver) on the owner's real seven-element energy scans (rule 16; private data, not in the
repository, skipped where absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list;
nothing here names them, and the tests refer to its entries by index.

Rung 0's model (the line held at the series' shape, its heights and the background free) through the per-element
engine, handed Fit lines' shape only (``HeldShape``), is Fit lines' fit of the whole scan at every point, bit for bit:
every peak's area, height and their errors, chi2/dof and the background, under both weights, with the scan's own
escape scale and the line asked for as its centre (as the window gives it). No number of the scans is looked at: the
test asks only that the two are the same."""
import math

import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _same(a, b):
    return a == b or (math.isnan(a) and math.isnan(b))


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_rung_0_through_the_engine_is_fit_lines_on_the_real_energy_scans(k, poisson):
    from dataclasses import replace
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import fluorescence
    each, total, options, beams, window = tpe._whole(k)
    lists = [(list(each[e]) + [None] * len(total))[:len(total)] for e in sorted(each)]   # as the window gives them
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    fo = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], fo, True)['scale']
    fl = fluorescence.fit_line_series(total, fo, poisson=poisson, escape_scale=esc)
    assert fl['each']
    hs = E.HeldShape.of(fl['ref'], fl['j'], fallback=fl['fallback_kind'] or '')
    eo = E.ElementsOptions(line_options=fo, centre='held', width='sum', peaks='series',
                           weights='poisson' if poisson else 'data', escape_scale=esc)
    fe = E.fit_elements(lists, list(total), eo, held_shape=hs)
    assert fe.series['linear']
    j = fl['j']
    order = [j] + [i for i in range(len(fl['ref'].peaks)) if i != j]
    assert len(fe.total) == len(fl['each'])
    compared = 0
    for a, b in zip(fe.total, fl['each']):
        assert (a is None) == (b is None)
        if b is None:
            continue
        compared += 1
        for pa, i in zip(a.peaks, order):
            pb = b.peaks[i]
            assert (pa.area, pa.area_err, pa.height, pa.height_err, pa.centre, pa.fwhm) == \
                (pb.area, pb.area_err, pb.height, pb.height_err, pb.centre, pb.fwhm)
            assert _same(pa.centre_err, pb.centre_err) and _same(pa.fwhm_err, pb.fwhm_err)
        assert a.chi2_dof == b.chi2_dof and np.array_equal(a.background, b.background)
    assert compared > 0
    for rs in fe.each:
        for r in rs:
            if r is not None:
                assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
