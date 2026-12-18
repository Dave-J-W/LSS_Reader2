"""#738 B3a on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI): each background piece of the window's per-element fit (tail, scatter held) over the wide range
(``fitcore.background_pieces``). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here
names them.

At every point of each whole scan, for the sum and each element present: inside the fit window the pieces in the fit's
model add up to the fit's own background (its polynomial and the held scatter, which ``pieces`` draws again from the
scatter's shape, shift and sizes), to 1e-9 of its largest value; every piece is NaN outside its range and finite
inside it; and the range reaches E0 + 0.8 keV. On the first scan, at the hottest point above the edge, card s88 found
1.9e-16 and the data within 1 to 6 % of the pieces' total between the window and the scatter's sizing window."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_pieces_are_the_fits_background_inside_the_window_at_every_point(k, monkeypatch):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import background_pieces as B
    from lss_core.fitcore import elements as E
    got = {}
    orig = E.fit_elements

    def spy(*a, **kw):
        got['fc'], got['spectra'] = orig(*a, **kw), a[0]
        return got['fc']
    monkeypatch.setattr(E, 'fit_elements', spy)
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    if esc is not None:
        options = dict(options, escape_scale=esc['scale'])
    F.fit_elements(each, total, dict(options))
    fc, spectra = got['fc'], got['spectra']
    held = checked = 0
    for p in range(len(total)):
        for e, spec, r in [(None, total[p], fc.total[p])] + [(i, spectra[i][p], fc.each[i][p])
                                                            for i in range(len(spectra))]:
            if r is None or spec is None:
                continue
            out = B.pieces(fc, spec, p, element=e)
            x = out['x_kev']
            if np.isfinite(beams[p]):
                assert x[-1] >= min(beams[p] + 0.8, np.asarray(spec)[-1, 0]) - 0.011, (p, e)
            for it in out['items']:
                lo, hi = it['defined']
                outside = (x < lo) | (x > hi)
                assert np.all(np.isnan(it['y'][outside])) and np.all(np.isfinite(it['y'][~outside])), (p, e, it['name'])
            lo, hi = out['window']
            inside = (x >= lo) & (x <= hi)
            want = r.background_at(x[inside]) + (r.held_at(x[inside]) if hasattr(r, 'held_at') else 0.0)
            tot = np.nansum([it['y'] for it in out['items'] if it['in_fit']], axis=0)[inside]
            assert np.max(np.abs(tot - want)) <= 1e-9 * np.max(np.abs(want)), (p, e)
            held += any(it['name'] in ('elastic', 'compton') for it in out['items'])
            checked += 1
    assert checked and held >= checked // 2, (held, checked)      # the scatter held at most points of a scan
