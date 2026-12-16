"""#548 part 2 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped
where absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names
them, and the tests refer to its entries by index.

Each scan crosses a lanthanide L3 edge. Below it the line is not excited, and the Si escape of the scatter stands
alone beside the line's window: there ``fitlines.scan_escape`` fits the scan's own factor on Reed's fraction
(``fluorescence.escape_scale``), and Fit lines strips every spectrum of the scan at that factor, the sum and the
per-element fits alike.

- On each scan the factor is fitted, not refused: about 1.3 to 1.4 (gidder, 2026-12-16: 1.34 +- 0.01 and
  1.39 +- 0.05), its error under 0.06, and the plan Fit lines makes passes it on, with its notice.
- Against Reed's fraction (the strip before #548 part 2), above the edge, the per-element fits move each element's I
  by under 1.5 of its error (measured: under 0.98, 95 % within 0.37), the elements' combined I by under 0.2 %
  (under 0.08 %), and the sum path's I (Fit lines' rows) by under 1 % (under 0.42 %, the most at the scan's top,
  where the escape walks into the line's side band); below the edge, where the line is not excited, 95 % of the
  elements' points move by under a tenth of their element's median error there (measured: under 0.035) and none by
  more than 2.5 of it (one point of one element moves 1.6 of it: its fit's stated error falls ninefold after the
  change, the kind of fit #705 is about).

Until #705 (the per-element fits on the model's floor), two points below the edge of one scan were left out, their
fits degenerate with or without the change (dI near 1e-9). Since #705 no element's dI is under 1e-3 of its median
dI (``test_private_fit_floor.py``), and no point is left out."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _scale(k):
    from lss_core import fitlines
    each, total, options, beams, window = tpe._whole(k)
    pars = [{'Energy': float(b)} for b in beams]
    return fitlines.scan_escape(total, pars, options['options'], True), each, total, options, beams


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_each_real_edge_scan_fits_its_own_escape_scale(k):
    from lss_core import fitlines
    esc, _each, total, options, beams = _scale(k)
    assert esc is not None and esc['used'], esc
    assert 1.2 <= esc['scale'] <= 1.55, esc
    assert 0.0 < esc['error'] <= 0.06, esc
    assert esc['edge'][0] in tpe.NEW
    assert np.all(beams[np.isfinite(beams)] > 0)
    # the plan the window and the Experiment layout fit by passes it on and says so
    pars = [{'Energy': float(b)} for b in beams]
    p = fitlines.plan(total, pars, options['options'])
    assert p.escape is not None and p.escape['used']
    assert p.fit['escape_scale'] == esc['scale']
    assert any(t.startswith('Fit lines: the Si escape: fitted below the edge') for t, _level in p.notices)


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_scan_s_own_escape_moves_the_real_areas_well_inside_their_errors(k):
    from lss_core import mcaelements_fit as F
    from lss_core.fitcore import fluorescence
    esc, each, total, options, beams = _scale(k)
    s, edge = esc['scale'], esc['edge'][1]
    above = beams > edge
    assert above.any() and (~above).any()
    # the sum path: Fit lines' own rows
    kw = dict(noise_kev=0.12, noise_set=False, credible=True)
    a = fluorescence.fit_line_series(total, options['options'], **kw)
    b = fluorescence.fit_line_series(total, options['options'], escape_scale=s, **kw)
    assert a['each'] and b['each'] and b['escape_scale'] == s and a['escape_scale'] == 1.0
    Ia = np.array([r.peaks[a['j']].area for r in a['each']])
    Ib = np.array([r.peaks[b['j']].area for r in b['each']])
    assert np.nanmax(np.abs(Ib / Ia - 1)[above]) < 0.01
    # the per-element fits
    before = F.fit_elements(each, total, dict(options))
    after = F.fit_elements(each, total, dict(options, escape_scale=s))
    for fit in (after, before):
        assert not getattr(fit, 'failed', '')
        assert len(fit.each) == 7
    low = []
    for el in after.each:
        I1, dI1 = np.asarray(after.each[el]['I'], float), np.asarray(after.each[el]['dI'], float)
        I0, dI0 = np.asarray(before.each[el]['I'], float), np.asarray(before.each[el]['dI'], float)
        assert np.all(np.isfinite(I1)) and np.all(dI1 > 0)
        sane = (dI1 > 1e-3 * np.median(dI1)) & (dI0 > 1e-3 * np.median(dI0))
        assert (~sane).sum() == 0, (el, int((~sane).sum()))       # none degenerate since #705
        up = above & sane
        assert np.max(np.abs(I1 - I0)[up] / dI0[up]) < 1.5, el
        down = ~above & sane
        low.append(np.abs(I1 - I0)[down] / np.median(dI0[down]))
    low = np.concatenate(low)                   # every element's points below the edge, pooled
    assert np.percentile(low, 95) < 0.1 and np.max(low) < 2.5, (np.percentile(low, 95), np.max(low))
    C1, C0 = np.asarray(after.combined['I'], float), np.asarray(before.combined['I'], float)
    Ce = np.asarray(before.combined['dI'], float)
    ok = above & np.isfinite(C0) & np.isfinite(C1) & (Ce > 1e-3 * np.nanmedian(Ce))
    assert np.max(np.abs(C1 / C0 - 1)[ok]) < 0.002
