"""Fit lines' plan takes the points' beams through the reader's gate (after #809) on the owner's real seven-element
energy scans (rule 16; private data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Under Model 'per-element' Fit lines fits the sum alone (no element given: a one-element detector, or the per-element
fits off) with the plan's elements' options (``Plan.engine_options``). These are now the per-element fit's own,
behind the gate (``mcaelements_fit.gated_options``), so on these scans, which cross the line's edge:

- the plan holds the scatter, with the points' beams, and its words carry no "beam energies are not known";
- the sum alone has the Sum of the same plan with the scan's elements given (whose options were always gated): every
  point within 0.05 of that Sum's area error (card s103, in the private trail: under 0.007 after, a median 1.6 to 13.7
  before), each with a finite area and an error above 0. That holds with #773's tail law taken out: with it (the
  default since the owner's answer of 2026-12-19) the sum alone has no dead-time factors to put its law on, so its law
  is a constant, where the Sum with the elements puts it on theirs; the two Sums then differ (0.20 of the error at
  most on these scans), each saying which law it took;
- under 'two-models' (every built-in) the sum alone does not depend on the beams: the same to the bit with none.
"""
import copy
from dataclasses import replace

import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]
WITHIN = 0.05             # of the referee's area error (card s103: under 0.007 on both scans)


def _plan(k, model, beams=True, law=True):
    from lss_core import fitlines, mcaelements_fit as F, mcapresets
    each, total, options, b, window = tpe._whole(k)
    line = F.edge_crossed(b, F.centre_of(options['options']), window)[2]
    fo = replace(options['options'], centres=(float(line),))
    pre = copy.deepcopy(mcapresets.built_in(mcapresets.DEFAULT))
    pre['fit'] = {'model': model, 'main': 'sum'}
    if not law:                                              # #773's tail law taken out: the tail as #640 held it
        pre['line'].update(free_length=False, pull_length_ev=0.0, pull_target='held')
    pars = [{'Energy': float(v)} for v in b]
    plan = fitlines.plan(list(total), pars, fo, line_opts=fitlines.line_options({}), preset=pre,
                         elements_extra=mcapresets.to_legacy(pre)[2], beam=(float(b[0]), '#Energy'),
                         beams=[float(v) for v in b] if beams else [float('nan')] * len(pars))
    return plan, each, options['dt_factors']


def _areas(both):
    j = both.get('j', 0)
    return [None if r is None or not r.peaks else (r.peaks[j].area, r.peaks[j].area_err) for r in both['each']]


@pytest.mark.parametrize('law', [False, True], ids=['held', 'law'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_sum_alone_under_per_element_is_the_sum_with_the_elements_given(k, law):
    from lss_core import fitlines
    plan, each, dt = _plan(k, 'per-element', law=law)
    po = plan.engine_options()
    assert po.elements.scatter == 'model' and po.elements.beam_kev is not None
    assert not any('beam energies are not known' in w for w in po.words)
    got = fitlines.run(plan)
    alone = _areas(got)
    P = len(plan.data)
    spectra = {e: (list(each[e]) + [None] * P)[:P] for e in sorted(each)}
    both = fitlines.run(plan, None, spectra, fitlines.elements_options(plan, dt, plan.beams))
    ref = _areas(both)
    assert len(alone) == len(ref) == P
    worst = 0.0
    for a, r in zip(alone, ref):
        assert a is not None and r is not None
        assert np.isfinite(a[0]) and np.isfinite(a[1]) and a[1] > 0 and r[1] > 0
        worst = max(worst, abs(a[0] - r[0]) / r[1])
    if not law:
        assert worst < WITHIN, worst
        return
    # the law: a constant for the sum alone (no dead-time factors), the elements' factors with them (the module docs)
    assert 'shape pull: toward each law over none: a constant' in got['elements'].notes, got['elements'].notes
    assert 'shape pull: toward each law over the dead-time factor' in both['elements'].notes, both['elements'].notes
    assert worst < 1.0, worst              # a different law, not a different fit: well within one error


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_under_two_models_the_sum_alone_does_not_depend_on_the_beams(k):
    from lss_core import fitlines
    got = [_areas(fitlines.run(_plan(k, 'two-models', beams)[0])) for beams in (True, False)]
    assert got[0] == got[1] and all(a is not None for a in got[0])
