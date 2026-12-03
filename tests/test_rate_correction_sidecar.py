"""#388: the PILATUS3 rate correction's own error as the sidecar's optional term 'rate_correction'.

Camserver's rate correction adds back the counts the counter lost; how well it does so is not known better
than about 15 % of what it adds (``pilatus3.K_RATE``, an assumption: DATA_NEEDS 28). That error is the same
sign at every rate, so it is kept out of the error column and offered to a fitter as one fully correlated,
multiplicative term: one label, weights sigma_rate / value per point (N x 1), cov [[1]], never applied. The
data come from tests/synthetic/camserver.py (frames as camserver writes them, rates up to the amber band).
"""
import numpy as np
import pytest

from lss_core import covariance_export as ce, gls, images
from lss_core.experiment import Experiment
from synthetic import xrr
from synthetic import xrr_images as xi
from synthetic import xrr_scans as xs


@pytest.fixture(scope='module')
def cam(tmp_path_factory):
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005), (0.10, 0.30, 0.01)], overlap=3)
    d = xs.measure(xrr.dppc(), plan, seed=4)
    return xi.render(d, tmp_path_factory.mktemp('cam'), 'xrr', camserver=True), sorted(d.scans)


@pytest.fixture(scope='module')
def result(cam):
    return Experiment(cam[0]).reflectivity(cam[1])


def _term(cd, name=ce.RATE_CORRECTION):
    return [t for t in (cd.optional_terms or []) if t['name'] == name]


def test_each_row_has_its_relative_rate_error(result):
    assert set(result.rate_rel) == set(result.per_scan)
    for k, rel in result.rate_rel.items():
        assert len(rel) == len(result.per_scan[k])
        assert np.all(np.isfinite(rel)) and np.all(rel >= 0)
    allrel = np.concatenate(list(result.rate_rel.values()))
    assert allrel.max() > 1e-4 and allrel.max() < 0.05      # 15 % of the loss: below 3 % even in the red band


@pytest.mark.parametrize('method', [None, 'legacy', 'stitched'])
def test_the_term_is_offered_with_each_points_own_weight(result, method):
    ref, rrf = result.covariance(method)
    for cd in (ref, rrf):
        (t,) = _term(cd)
        w = np.asarray(t['weights'], float)
        assert w.shape == (len(cd.x), 1) and not t['applied'] and t['labels'] == [ce.RATE_CORRECTION]
        assert np.array_equal(t['cov'], np.ones((1, 1))) and np.all(w >= 0) and (w > 0).mean() > 0.9
    # a point at a Qz only one scan measured carries that row's own value
    rows = [(k, r[0], v) for k in result.per_scan for r, v in zip(result.per_scan[k], result.rate_rel[k])]
    qs = np.array([r[1] for r in rows])
    w = np.asarray(_term(ref)[0]['weights'], float)[:, 0]
    n = 0
    for i, x in enumerate(ref.x):
        hit = np.flatnonzero(np.abs(qs - x) < 1e-12)
        if len(hit) == 1:
            assert w[i] == rows[hit[0]][2]
            n += 1
    assert n > len(ref.x) // 2


def test_the_sidecar_carries_it_and_a_fitter_can_switch_it_on(result):
    ref, _ = result.covariance()
    d = ce.sidecar_dict(ref)
    names = [t['name'] for t in d['optional_terms']]
    assert ce.RATE_CORRECTION in names
    off, on = gls.load(d), gls.load(d, optional=(ce.RATE_CORRECTION,))
    assert len(on.terms) == len(off.terms) + 1
    # offered, never applied: 'stitch' is the same with or without the term
    bare = ce.sidecar_dict(type(ref)(**{**ref.__dict__, 'optional_terms': [t for t in ref.optional_terms
                                                                           if t['name'] != ce.RATE_CORRECTION]}))
    assert bare['terms'] == d['terms']


def test_the_between_scan_term_and_this_one_do_not_wipe_each_other_out(result):
    ref, rrf = result.covariance()
    steps = {j: 0.01 for j in range(ref.k - 1)}
    a, _ = ce.with_between_scans(ref, rrf, steps, False)
    assert {t['name'] for t in a.optional_terms} == {ce.BETWEEN_SCAN, ce.RATE_CORRECTION}
    b, _ = ce.with_rate_correction(a, None, type(ref)(**{**ref.__dict__, 'x': np.sort(ref.x)}),
                                   np.asarray(_term(a)[0]['weights'], float)[:, 0])
    assert [t['name'] for t in b.optional_terms].count(ce.RATE_CORRECTION) == 1     # replaced, not doubled
    assert _term(b, ce.BETWEEN_SCAN)


def test_a_single_scan_offers_it_too(cam):
    one = Experiment(cam[0]).reflectivity(cam[1][:1])
    ref, _ = one.covariance()
    d = ce.sidecar_dict(ref)
    assert d['terms'] == [] and [t['name'] for t in d['optional_terms']] == [ce.RATE_CORRECTION]
    assert len(gls.load(d, optional=True).terms) == 1


def test_an_applied_term_with_its_own_weights_is_refused(result):
    ref, _ = result.covariance()
    bad = [dict(t, applied=True) if t['name'] == ce.RATE_CORRECTION else t for t in ref.optional_terms]
    with pytest.raises(ValueError):
        ce.sidecar_dict(type(ref)(**{**ref.__dict__, 'optional_terms': bad}))


def test_the_legacy_reading_offers_nothing(cam, monkeypatch):
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    out = Experiment(cam[0]).reflectivity(cam[1])
    assert out.rate_rel is None
    ref, _ = out.covariance()
    assert not _term(ref)


def test_the_window_writes_the_same_term(cam, tmp_path, window, qapp, recorder):
    import sweep
    spec, scans = cam
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [s - 1 for s in scans])
    sweep._select_images(window, qapp)
    window.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    for _ in range(len(scans) - 1):
        window.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert window.ui.PlotWidget.currentWidget() is window.ui.refTab, 'patch did not finish'
    assert recorder.exceptions == []
    ref, rrf = window.refCovData()
    (t,) = _term(ref)
    w = np.asarray(t['weights'], float)[:, 0]
    mine, _ = Experiment(spec).reflectivity(scans).covariance()
    assert len(w) == len(ref.x) and (w > 0).mean() > 0.9
    assert np.allclose(np.sort(w), np.sort(np.asarray(_term(mine)[0]['weights'], float)[:, 0]), rtol=1e-6)
