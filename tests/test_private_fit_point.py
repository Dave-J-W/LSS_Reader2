"""#738 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI): one point of the window's per-element fit (tail, scatter held) refitted alone
(``fitcore.elements.fit_point`` with ``held_from``) equals the series' fit at that point to the bit, at every point of
each whole scan, for the sum, every element and the combined. The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them."""
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe
from test_fit_point import _at, _eq

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_every_point_alone_equals_the_window_fit_at_that_point(k, monkeypatch):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    got = {}
    orig = E.fit_elements

    def spy(*a, **kw):
        got['fc'], got['spectra'], got['total'] = orig(*a, **kw), a[0], a[1]
        return got['fc']
    monkeypatch.setattr(E, 'fit_elements', spy)
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    if esc is not None:
        options = dict(options, escape_scale=esc['scale'])
    F.fit_elements(each, total, dict(options))
    fc, spectra, tot = got['fc'], got['spectra'], got['total']
    assert fc.options.scatter != 'none' and fc.options.shape != 'gauss'     # the window's default model
    held = E.held_from(fc)
    for p in range(len(tot)):
        alone = E.fit_point(tot[p], [sp[p] for sp in spectra], held, p)
        assert _eq(alone, _at(fc, p)), p
