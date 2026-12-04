"""What the reflectivity atlas (owner, 2026-12-04) reads from the core, kept without changing a number:

- ``ReflectivityResult.joins``: each join of the averaged chain as the patch made it (the two curves after the
  drops, the factor and its source), from ``reflectivity.patch(..., joins=[])``;
- ``Experiment.join_checks`` leaves out the points the result's drops removed (before: every point refitted);
- ``fresnel.Proposal.curve``: the edge fit's model, kept so that it can be drawn (before: its parameters were
  discarded).

NX school scans 6-9 (public) and the synthetic reflectivity of test_qoff."""
import os

import numpy as np
import pytest

from lss_core import fresnel as F, patching, reflectivity as refl
from lss_core.experiment import Experiment
from synthetic import xrr
from test_qoff import _curve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


@pytest.fixture(scope='module')
def exp():
    return Experiment(NX)


@needs_nx
def test_the_joins_are_kept_and_change_nothing(exp):
    r = exp.reflectivity([6, 7, 8, 9])
    assert len(r.joins) == len(r.order) - 1
    for j, rec in enumerate(r.joins):
        assert rec['join'] == j and rec['scan'] == r.order[j + 1]
        assert rec['a'].shape[1] == 3 and rec['b'].shape[1] == 3
        assert rec['source'] in ('fit', 'fit + foil prior') and np.all(np.isfinite(rec['factor']))
        assert np.allclose(rec['b'], np.atleast_2d(r.per_scan[rec['scan']])[:, :3])     # no drops: the scan
    again = refl.patch(r.per_scan, r.order, method=r.settings['method'], prior=r.settings.get('foil_prior'))
    assert np.array_equal(again, r.chain)                                # the same curve without the records


@needs_nx
def test_a_drop_reaches_the_joins_and_the_checks(exp):
    r = exp.reflectivity([6, 7, 8, 9])
    d = exp.reflectivity([6, 7, 8, 9], drops={0: [0]})                   # the new scan's first point at join 0
    assert len(d.joins[0]['b']) == len(r.joins[0]['b']) - 1
    assert np.allclose(d.joins[0]['b'], r.joins[0]['b'][1:])
    plain, dropped = exp.join_checks([6, 7, 8, 9], result=r), exp.join_checks([6, 7, 8, 9], result=d)
    assert plain[0].delta != dropped[0].delta                            # the check fits what the patch fitted
    a = patching.scans_from_reflectivity(d, d.order)[0]
    bb = np.atleast_2d(d.per_scan[d.order[1]])[1:]
    f = patching.joint_factor(a, patching.Scan(bb[:, 0], bb[:, 1], bb[:, 2]))
    assert dropped[0].delta == pytest.approx(float(f.delta), rel=1e-12)
    assert [c.delta for c in plain[1:]] == pytest.approx([c.delta for c in dropped[1:]], rel=1e-12)


def test_the_edge_fit_keeps_its_curve():
    q, r, s = _curve()
    qc = xrr.qc(xrr.RHO_WATER)
    p = F.propose_qoff(q, r, s, qc=qc, bootstrap=0)
    assert p.ok and p.params is not None and p.params[3] == pytest.approx(p.qoff)
    near = (q > 0.5 * qc) & (q <= p.points.max())
    model = p.curve(q[near])
    assert np.all(np.isfinite(model)) and np.all(model > 0)
    assert np.median(np.abs(np.log(model / r[near]))) < 0.05             # it follows the data it was fitted to
    assert F.propose_qoff(q, r, s, qc=qc, method='smooth', bootstrap=0).curve(q) is None
