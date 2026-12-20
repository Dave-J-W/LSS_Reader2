"""#773 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI): the per-element fit's tail length freed at each point, alone and pulled 10 eV toward each series'
own law in rate (``ElementsOptions.shape_pull`` with ``shape_pull_target='law'``, the elements' input rates passed),
by the window's path. Card s92 found on these scans that the law keeps the weak points from wandering (the worst
combined against the sum 1.5 % and -1.0 %, against 15.4 % and 7.2 % free) while the areas stay where the free fit
puts them. The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them."""
import dataclasses

import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _fit(k, monkeypatch, **changes):
    """The window's per-element fit of entry k's whole scan with ``changes`` to its ElementsOptions: (the store's
    ElementsData, the fit code's ElementsFit)."""
    from lss_core import fitlines, mcaelements_fit as F, mcaelements_store, pileup
    from lss_core.fitcore import elements as E
    got = {}
    orig = E.fit_elements

    def changed(spectra, total, options=None, **kw):
        # the elements' fit only: since #739 step 9 the sum's fit (fluorescence.fit_line_series) goes through
        # E.fit_elements too, with no elements and its own Gaussian, where these changes do not apply (#830)
        if not len(spectra):
            return orig(spectra, total, options, **kw)
        got['fc'] = orig(spectra, total, dataclasses.replace(options, **changes), **kw)
        return got['fc']
    monkeypatch.setattr(E, 'fit_elements', changed)
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    if esc is not None:
        options = dict(options, escape_scale=esc['scale'])
    es, blocks = pme._read(k)
    from lss_core.fitcore import fluorescence
    ser = F.series_of(es, None, normalise='Monc', first_channel=fluorescence.first_channel(blocks[0][1]))
    pts = list(ser['points'])
    r = pileup.element_rates(es)
    options = dict(options, rate={e: [float(r[p, es.elements.index(e)]) for p in pts] for e in each})
    res = F.fit_elements(each, total, options)
    monkeypatch.setattr(E, 'fit_elements', orig)
    return mcaelements_store.build(res, [p + 1 for p in pts], es.q[pts], es.energy[pts]), got['fc']


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_law_holds_the_weak_points_and_keeps_the_free_areas(k, monkeypatch):
    free, ffc = _fit(k, monkeypatch, shape_free=('tail_kev',))
    law, lfc = _fit(k, monkeypatch, shape_free=('tail_kev',), shape_pull={'tail_kev': 0.010}, shape_pull_target='law')
    assert "pulled toward each one's own law in rate from a first pass: tail length 10 eV" in law.method
    assert 'over the input rate' in lfc.notes
    strong = free.total_I > 20 * free.total_dI
    assert strong.sum() >= 20
    for d in (free, law):
        assert np.all(np.isfinite(d.combined_I[strong])) and np.all(d.combined_dI[strong] > 0)
    # the weak points: the combined leaves the sum by less with the law than free, at its worst point
    off_free = np.abs(free.combined_I[strong] / free.total_I[strong] - 1)
    off_law = np.abs(law.combined_I[strong] / law.total_I[strong] - 1)
    assert off_law.max() < off_free.max(), (off_law.max(), off_free.max())
    assert off_law.max() < 0.03                                         # s92: 1.5 % and 1.0 %
    # each element's freed length stays nearer its law than free does
    tg = lfc.series['pull_targets']['elements']
    for e in range(len(lfc.each)):
        t = tg[e]['tail_kev']
        ln_law = np.array([np.nan if x is None else x.line_shape['tail_kev'] for x in lfc.each[e]])
        ln_free = np.array([np.nan if x is None else x.line_shape['tail_kev'] for x in ffc.each[e]])
        assert np.nanmax(np.abs(ln_law - t)[strong]) <= np.nanmax(np.abs(ln_free - t)[strong]), e
    # and the areas stay where the free fit puts them (s92: the combined within 0.2 % of free, median)
    assert abs(float(np.median(law.combined_I[strong] / free.combined_I[strong])) - 1) < 0.005
