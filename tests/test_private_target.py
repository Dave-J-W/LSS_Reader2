"""#738 A2's Target (``lss_core.fitcore.target``) on the owner's real seven-element energy scans (rule 16; private data,
not in the repository, skipped where absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s
list; nothing here names them, and the tests refer to its entries by index.

Where the guesses find the right family, Target pinned to that family changes no number:

- the window's per-element fit (the default preset, rung 3 with 4: the tail, the scatter held; the scan's own escape
  scale, #548) with the preset's Target pinned to the family the scatter gate finds (``edge_crossed``), against the
  same fit from file: every element's I and dI, Combined and the sum's free fit, to the bit;
- the scan's own escape scale with Target: the same dict;
- the sum's Fit lines fit with the line asked for at the family's main line and the beam above the edge, so that
  ``guess_family`` finds the family for the noise mask: the same areas, errors and noise, to the bit.

Card s94 in the private trail."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _same(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.array_equal(a, b, equal_nan=True)


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_target_pinned_to_the_guessed_family_gives_the_same_numbers(k):
    import dataclasses
    from lss_core import fitlines
    from lss_core import mcaelements_fit as F
    from lss_core.fitcore import fluorescence, pinned
    from lss_core.fitcore import presets as P
    from lss_core.fitcore import target as T
    each, total, options, beams, window = tpe._whole(k)
    pars = [{'Energy': float(b)} for b in beams]
    esc = fitlines.scan_escape(total, pars, options['options'], True)
    assert esc is not None and esc['used']
    family = esc['edge'][0]
    assert fitlines.scan_escape(total, pars, options['options'], True, target=family) == esc
    base = dict(options, escape_scale=esc['scale'])
    pre = P.built_in(P.DEFAULT)
    pin = P.built_in(P.DEFAULT)
    P.set_path(pin, 'target.family', pinned.pinned(family))
    guessed = F.fit_elements(each, total, dict(base, preset=pre))
    chosen = F.fit_elements(each, total, dict(base, preset=pin, target=family))
    for fit in (guessed, chosen):
        assert not fit.failed and len(fit.each) == 7
    for el in guessed.each:
        assert _same(guessed.each[el]['I'], chosen.each[el]['I']), el
        assert _same(guessed.each[el]['dI'], chosen.each[el]['dI']), el
    assert _same(guessed.combined['I'], chosen.combined['I']) and _same(guessed.combined['dI'], chosen.combined['dI'])
    assert _same(guessed.total_I, chosen.total_I) and _same(guessed.total_dI, chosen.total_dI)
    # the sum's noise mask, where guess_family finds the family: the line asked for at its main line, the beam above
    # the edge
    line = T.edge(family)[1]
    fo = dataclasses.replace(options['options'], centres=(line,))
    beam = float(np.nanmax(beams))
    assert fluorescence.guess_family(line, beam) == family
    a = fluorescence.fit_line_series(total, fo, beam_kev=beam, escape_scale=esc['scale'])
    b = fluorescence.fit_line_series(total, fo, beam_kev=beam, escape_scale=esc['scale'], target=family)
    assert a['noise']['measured'] is not None
    assert a['noise']['kev'] == b['noise']['kev'] and a['noise']['source'] == b['noise']['source']
    assert [f.peaks[a['j']].area for f in a['each']] == [f.peaks[b['j']].area for f in b['each']]
    assert [f.peaks[a['j']].area_err for f in a['each']] == [f.peaks[b['j']].area_err for f in b['each']]
