"""The Line's centre row (#739; the owner's answers of 2026-12-19 and of 2026-12-20, mockup m05a) at 'held (at the
series' fit)' on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped
where absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names
them, and the tests refer to its entries by index.

Built-ins gauss, tail, tail-scatter and tail-scatter-rate with the row at 'held', fitted as the window fits them on
three points of each scan where the line stands (``test_private_mca_elements._three_points``): Fit lines' plan from
the preset with the points' beams (``fitlines.plan``), the one entry's first half (``fitlines.run``), then the
per-element fits after the sum (``fitlines.run_elements``). A fit never refuses (the owner):

- the Sum's area at each point is finite, with a finite error above 0;
- the per-element stage has not failed, and each of the seven elements gives a finite I with a finite dI above 0 at
  each point;
- every element's line sits at one centre at every point: the row reaches the fit, and 'held' holds.

Only those checks are made; no number of the scans is looked at or quoted (main man, 2026-12-20)."""
import numpy as np
import pytest

import test_private_edge_family as tpe
import test_private_mca_elements as pme

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]
BUILT_INS = ('gauss', 'tail', 'tail-scatter', 'tail-scatter-rate')


def _held(k, pid):
    """Entry k's three points fitted as the window fits them under built-in ``pid`` with the Line's centre row at
    'held': (the plan, fit_line_series' dict, the per-element ElementsFit)."""
    import copy
    from dataclasses import replace
    from lss_core import fitlines, mcaelements_fit as F, mcapresets
    from lss_core.fitcore import peaks
    from lss_core.fitcore import presets as P
    each, total, dt, beams, window = pme._three_points(k)
    beams = [float(v) for v in beams]
    fo = peaks.FitOptions(x_range=window)
    # the line asked for, as the window's Fit options carry it: the main line of the edge the whole scan crosses
    # (the three points all stand above it)
    line = F.edge_crossed(tpe._whole(k)[3], F.centre_of(fo), window)[2]
    fo = replace(fo, centres=(float(line),))
    pre = copy.deepcopy(mcapresets.built_in(pid))
    P.set_path(pre, 'line.centre', 'held')
    plan = fitlines.plan(list(total), [{'Energy': v} for v in beams], fo, line_opts=fitlines.line_options({}),
                         preset=pre, elements_extra=mcapresets.to_legacy(pre)[2], beam=(beams[0], '#Energy'),
                         beams=beams)
    eo = fitlines.elements_options(plan, dt, beams)
    both = fitlines.run(plan, spectra=each, element_options=eo)
    efit = both.get('elements')
    if efit is None:
        efit = fitlines.run_elements(each, plan.data, eo, both, po=plan.engine_options())
    return plan, both, efit


@pytest.mark.parametrize('pid', BUILT_INS)
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_held_at_the_series_fit_fits_the_real_scans_and_never_refuses(k, pid):
    plan, both, efit = _held(k, pid)
    assert plan.preset['line']['centre'] == 'held'
    j = both['j']
    assert len(both['each']) == len(plan.data)
    for r in both['each']:
        assert r is not None and r.peaks, pid
        a, e = float(r.peaks[j].area), float(r.peaks[j].area_err)
        assert np.isfinite(a) and np.isfinite(e) and e > 0, pid
    assert not getattr(efit, 'failed', ''), pid
    assert len(efit.each) == 7, pid
    centres = []
    for el, r in efit.each.items():
        I, dI = np.asarray(r['I'], float), np.asarray(r['dI'], float)
        assert len(I) == len(plan.data), (pid, el)
        assert np.all(np.isfinite(I)) and np.all(np.isfinite(dI)) and np.all(dI > 0), (pid, el)
        c = np.asarray(r['centre'], float)
        assert np.all(np.isfinite(c)), (pid, el)
        centres += c.tolist()
    assert max(centres) - min(centres) < 1e-9, pid          # one centre: the series fit's, at every point
