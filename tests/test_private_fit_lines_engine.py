"""#739 step 9b (Fit lines through the engine) on the owner's real seven-element energy scans (rule 16; private data,
not in the repository, skipped where absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s
list; nothing here names them, and the tests refer to its entries by index.

``fluorescence.fit_line_series``, now the engine's rung 0, is Fit lines' chain as it ran before 9b
(``tests/fit_lines_chain.py``) in every field of its result on the whole scan's sum, as the window fits it: each
point's peaks and errors, chi2/dof, background, words and options, the series fit, the options as used, the fallback,
the escape, the limits, the width's error, the noise and XeRay (``test_fit_lines_engine.assert_same``). Under both
weights, with the scan's own escape scale and the line asked for as its centre, without the beam energy and with it
(the noise then measured from the run), and with the check off. No number of the scans is looked at: the test asks
only that the two are the same."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


@pytest.mark.parametrize('credible', [True, False], ids=['checked', 'unchecked'])
@pytest.mark.parametrize('beam', [False, True], ids=['no beam', 'beam'])
@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_fit_lines_is_its_chain_before_9b_on_the_real_scans(k, poisson, beam, credible):
    from dataclasses import replace
    from fit_lines_chain import fit_line_series_before_9b
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import fluorescence
    from test_fit_lines_engine import assert_same
    _each, total, options, beams, window = tpe._whole(k)
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    fo = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], fo, True)['scale']
    kw = dict(poisson=poisson, escape_scale=esc, credible=credible)
    if beam:
        kw['beam_kev'] = float(np.nanmedian(beams))
    new = fluorescence.fit_line_series(list(total), fo, **kw)
    old = fit_line_series_before_9b(list(total), fo, **kw)
    assert new['each']
    assert_same(new, old)
