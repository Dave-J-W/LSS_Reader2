"""#213: a reflectivity point's error split into its contributions (counting
in the signal and background boxes, the counting scale's excess, the
monitor, the patch's scale factors), for the error-contributions window.
The parts come from the reduction's own arithmetic and add up exactly."""
import numpy as np
import pytest

from lss_core import error_budget as eb, errors as errmod
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx():
    exp = Experiment(SPEC)
    return {e: exp.reflectivity([6, 7, 8, 9], errors=e) for e in (None, 'legacy', 'budget')}


@pytest.mark.parametrize('errors', [None, 'legacy', 'budget'])
def test_each_frames_parts_add_to_its_error(nx, errors):
    r = nx[errors]
    for scan, rows in r.per_scan.items():
        for k, row in enumerate(rows):
            p = np.array(r.frame_parts[(scan, r.points[scan][k])][1:])
            assert np.sqrt(np.sum(p ** 2)) == pytest.approx(row[2], rel=1e-12)


@pytest.mark.parametrize('errors', [None, 'legacy'])
def test_the_parts_add_to_the_points_errors(nx, errors):
    b = eb.reflectivity(nx[errors])
    assert b.notes == [] and len(b.qz) == len(nx[errors].ref)
    meas = np.sqrt(sum(b.parts[p] ** 2 for p in eb.MEASUREMENT))
    tot = np.sqrt(sum(b.parts[p] ** 2 for p in eb.PARTS))
    assert np.allclose(meas, b.sigma_meas, rtol=1e-12) and np.allclose(tot, b.sigma_total, rtol=1e-12)
    assert np.allclose(sum(b.shares(p) for p in eb.PARTS), 1.0)
    assert np.allclose(b.qz, nx[errors].ref[:, 0]) and np.allclose(b.r, nx[errors].ref[:, 1])
    assert b.table().shape == (len(b.qz), 5 + len(eb.PARTS))


def test_the_excess_is_the_counting_scale_and_the_fraction_and_only_under_budget(nx):
    s, x, u = errmod.DEFAULT_COUNTING_SCALE, errmod.DEFAULT_EXCESS_FRACTION, errmod.DEFAULT.monitor.sigma
    for (scan, point), p in nx[None].frame_parts.items():         # the default: counting x 1.08, + X 0.135 % (#457)
        counting2 = p[1] ** 2 + p[2] ** 2
        net = p[4] / u                                              # one frame a point: the monitor is u_M x net
        assert p[3] ** 2 == pytest.approx((s * s - 1) * counting2 + (x * net) ** 2, rel=1e-9)
    assert all(p[3] == 0 for p in nx['legacy'].frame_parts.values())
    assert all(p[3] == 0 for p in nx['budget'].frame_parts.values())   # 'budget' alone: scale 1
    d, b = eb.reflectivity(nx[None]), eb.reflectivity(nx['budget'])
    # the excess is extra: the counting part is the same (to the patch factors, which the weights move by 2.4e-4
    # at most) on points of one scan; where the stitched output (#379) merges two scans' points at one Qz, their
    # inverse variance weights follow the error model, so those few points move: up to 1 % with s alone, 11-31 %
    # with X (#457, 2026-12-08), which weights the brighter scan's frame down and so the other frame's share up
    one = (nx[None].covariance()[0].W > 0).sum(axis=1) == 1
    assert np.allclose(d.parts['counting_signal'][one], b.parts['counting_signal'][one], rtol=5e-4, atol=0)
    assert np.allclose(d.parts['counting_signal'], b.parts['counting_signal'], rtol=0.35, atol=0)


def test_the_monitor_part_follows_the_model(nx):
    b = eb.reflectivity(nx[None])
    one = np.isclose(b.relative('monitor'), errmod.DEFAULT.monitor.sigma, rtol=1e-6)
    assert one.mean() > 0.8                     # 0.04 % of R on every point made of one frame
    leg = eb.reflectivity(nx['legacy'])
    assert np.median(leg.relative('monitor')) != pytest.approx(errmod.DEFAULT.monitor.sigma, rel=0.05)


def test_the_patch_part_is_zero_on_the_reference_scan_only(nx):
    r = nx[None]
    b = eb.reflectivity(r)
    first = r.order[0]
    q_first = r.per_scan[first][:, 0]
    on_first = np.isin(np.round(b.qz, 9), np.round(q_first, 9)) & (b.qz < np.min(r.per_scan[r.order[1]][:, 0]))
    assert on_first.any() and np.all(b.parts['patch'][on_first] == 0)
    assert np.all(b.parts['patch'][b.qz > 0.05] > 0)


def test_a_result_without_frame_parts_is_refused(nx):
    import dataclasses
    with pytest.raises(ValueError):
        eb.reflectivity(dataclasses.replace(nx[None], frame_parts={}))


def test_the_between_scan_step_error_is_its_own_part():
    """#218's step error (reflectivity(between_scans=...)): Σ is linear in the
    joins' variances, so the step terms' own chain splits off exactly. NX's
    joins are under a minute apart, so the measured 17c table adds nothing
    there (all zero); a flat 2 % table on every join: a point measured only
    in the second scan carries exactly 2 %, the parts still add to the total,
    and the fit's share is the chain of the fit errors alone."""
    from lss_core import covariance_export as ce, uncertainty as unc
    exp = Experiment(SPEC)
    measured = exp.reflectivity([6, 7, 8, 9], between_scans=True)
    assert measured.settings['step_terms'] == {}
    assert np.all(eb.reflectivity(measured).parts['between_scans'] == 0)
    x = 0.02
    flat = ((0.0, np.inf, x, None),)
    # the stitched output (#379, the default) splits too (#425): the step terms' one-hot chain, exactly
    s = exp.reflectivity([6, 7, 8, 9], between_scans=flat)
    assert s.settings['output'] == 'stitched' and s.settings['step_terms'] == {0: x, 1: x, 2: x}
    bs = eb.reflectivity(s)
    assert np.allclose(np.sqrt(sum(bs.parts[p] ** 2 for p in eb.PARTS)), bs.sigma_total, rtol=1e-12)
    assert bs.notes == []
    cds = s.covariance(error_column='total')[0]
    assert np.allclose(bs.sigma_total, cds.sigma_total(), rtol=1e-12)
    second = np.all(cds.W == np.eye(cds.W.shape[1])[1], axis=1)          # a point of the second scan alone
    assert second.any() and np.allclose(bs.relative('between_scans')[second], x, rtol=1e-9)
    last = np.all(cds.W == np.eye(cds.W.shape[1])[3], axis=1)            # the fourth: three joins' X in its scale
    assert last.any() and np.allclose(bs.relative('between_scans')[last], x * np.sqrt(3), rtol=1e-9)
    from lss_core.experiment import output_curve       # the fit's share: the output made without the terms
    bare = output_curve(s.per_scan, s.order, s.settings.get('drops'), 'stitched', None,
                        s.settings.get('foil_prior') or None, s.absorbers)
    assert np.allclose(np.abs(bs.r) * np.sqrt(np.einsum('ik,kl,il->i', cds.W, bare.Sigma, cds.W)),
                       bs.parts['patch'], rtol=1e-9, atol=1e-30)
    r = exp.reflectivity([6, 7, 8, 9], between_scans=flat, output='averaged')
    assert r.settings['step_terms'] == {0: x, 1: x, 2: x}
    b = eb.reflectivity(r)
    tot = np.sqrt(sum(b.parts[p] ** 2 for p in eb.PARTS))
    assert np.allclose(tot, b.sigma_total, rtol=1e-12) and b.notes == []
    cd = r.covariance(error_column='total')[0]
    only_second = np.all(cd.W == np.eye(cd.W.shape[1])[1], axis=1)
    assert only_second.any() and np.allclose(b.relative('between_scans')[only_second], x, rtol=1e-9)
    chain = ce.tracked_chain(r.per_scan, r.order, None, None, 'joint', r.settings['step_terms'], r.absorbers,
                             r.settings.get('foil_prior'))      # the foil prior as reduced (#395)
    fit = [np.sqrt((j.facerr / j.fac) ** 2 - x ** 2) for j in chain.joins]
    sigma_fit = unc.chain_covariance([j.a for j in chain.joins], fit)
    patch = np.abs(b.r) * np.sqrt(np.einsum('ik,kl,il->i', cd.W, sigma_fit, cd.W))
    assert np.allclose(patch, b.parts['patch'], rtol=1e-9, atol=1e-30)
    assert np.all(b.parts['between_scans'][b.qz > 0.05] > 0)
