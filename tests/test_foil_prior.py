"""The foil prior in the joint patch (#395; owner, 2026-12-02: on by default, still refused across a slit change):
at each fitted join the calibrated foils' ratio is combined with the fitted factor in ln, each weighted by 1/σ²
(``reflectivity.foil_prior``), unless Monc/Monp moved by more than 3 % (or is unknown) or the two disagree by more
than 3σ. The covariance replay carries the combination: the step is w·(fitted) + (1 − w)·(foil step), so two such
joins that change the same foil are correlated through (1 − w) of the foils' shared error.

Invariants: off (``prior`` None or {}, ``foil_prior=False``) changes nothing, bit for bit; the legacy patch refuses
it; the replay equals the patch bit for bit; the window, the script line and ``Experiment`` agree."""
import math
import os

import numpy as np
import pytest

import synth  # noqa: F401  (puts the synthetic package on the path)
from lss_core import covariance_export as ce, patching, reflectivity as refl, stitching
from synthetic import xrr, xrr_images as xi, xrr_scans as xs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
SETTINGS = [41, 31, 24, 18]        # foil 2 toggles at every join (#373's case)


def test_the_combination_and_its_refusals():
    pr = refl.foil_prior((2.0, 0.04), (2.1, 0.02), 1.0)           # both 2 %: equal weights
    assert pr['use'] and pr['why'] == '' and pr['w'] == pytest.approx(0.5)
    assert pr['factor'][0] == pytest.approx(math.sqrt(2.0 * 2.1))
    assert pr['factor'][1] / pr['factor'][0] == pytest.approx(0.02 / math.sqrt(2))
    assert pr['z'] == pytest.approx(math.log(2.0 / 2.1) / math.hypot(0.02, 0.02))
    w = refl.foil_prior((2.0, 0.04), (2.0, 0.01), 1.0)['w']        # a fit twice as noisy: weight 1/5
    assert w == pytest.approx(0.2)
    assert refl.foil_prior((2.0, 0.04), (2.1, 0.02), 1.029)['use']
    for known, mon, why in (((2.1, 0.02), 1.031, 'slits'), ((2.1, 0.02), None, 'no Monp'),
                            (None, 1.0, 'no known ratio'), ((2.6, 0.01), 1.0, 'disagree')):
        pr = refl.foil_prior((2.0, 0.04), known, mon)
        assert not pr['use'] and pr['factor'] == (2.0, 0.04) and pr['w'] == 1.0 and why in pr['why']


def _run(seed=1, steps=None):
    """The NX-like plan with the slits held (so the foils describe every join), settings 41, 31, 24, 18;
    ``steps``: the true foil steps' log deviations from the calibration, one per join."""
    att = np.exp(np.concatenate([[0.0], np.cumsum(steps)])) if steps is not None else np.ones(4)
    plan = xs.nx_like_plan(absorber=SETTINGS, slit_gain=[1.0] * 4, attenuation_error=list(att))
    return xs.measure(xrr.film(25.0, 0.39, 3.5), plan, seed=seed, errors='counting+monitor')


def _prior(r, mon=1.0):
    setting = {k: r.scans[k].absorber for k in r.order}
    first = {k: float(r.per_scan[k][0, 0]) for k in r.order}
    return refl.foil_priors(r.order, r.beamline.foils(), setting, {j: mon for j in range(3)}, first), \
        (r.beamline.foils(), setting)


def _by_hand(r, prior):
    """The patch with the prior, join by join: each join's fit combined with the earlier scan's level x the foil
    step. Returns (patched data, each join's fit weight)."""
    data, level, ws = np.array(r.per_scan[r.order[0]], float), 1.0, []
    for j, k in enumerate(r.order[1:]):
        new = np.array(r.per_scan[k], float)
        f, e, _ = refl.join_factor(data[:, :3], new[:, :3])
        pr = refl.foil_prior((f, e), (level * prior[j][0], prior[j][1]), 1.0)
        assert pr['use'] and 0 < pr['w'] < 1, j
        ws.append(pr['w'])
        level = pr['factor'][0]
        data = stitching.join(data, new, mtype='merge', factor=pr['factor'])
    return data, ws


def test_the_patch_combines_join_by_join_and_off_changes_nothing():
    r = _run()
    prior, _ = _prior(r)
    nom = r.nominal_join_factors()
    cum = 1.0
    for j in range(3):                       # the steps are the window's "Known ratio" steps
        cum *= prior[j][0]
        assert nom[j] == pytest.approx((cum, prior[j][1]), rel=1e-12)
    notes = []
    on = refl.patch(r.per_scan, r.order, prior=prior, notes=notes)
    assert np.array_equal(on, _by_hand(r, prior)[0])
    assert sum('foil prior' in n for _, n in notes) == 3
    off = refl.patch(r.per_scan, r.order)
    assert np.array_equal(refl.patch(r.per_scan, r.order, prior={}), off) and not np.array_equal(on, off)
    # a slit change refuses it everywhere: the patch is the fit's alone
    assert np.array_equal(refl.patch(r.per_scan, r.order, prior=_prior(r, mon=1.2)[0]), off)
    with pytest.raises(ValueError, match='joint patch'):
        refl.patch(r.per_scan, r.order, method='legacy', prior=prior)


def test_the_replay_carries_the_combination():
    r = _run()
    prior, absorbers = _prior(r)
    on = refl.patch(r.per_scan, r.order, prior=prior)
    t = ce.tracked_chain(r.per_scan, r.order, absorbers=absorbers, prior=prior)
    assert np.array_equal(t.data, on[:, :3])
    assert all(j.source.startswith('joint + foil prior') for j in t.joins)
    p = t.provenance()
    assert p['foil_correlated_joins'] == t.labels[1:]
    C = np.array(p['step_covariance'])
    assert C[0, 1] != 0 and C[1, 2] != 0
    # the off-diagonals are (1 - w_p)(1 - w_q) of the foils' own
    ws = _by_hand(r, prior)[1]
    pairs = [(SETTINGS[j], SETTINGS[j + 1]) for j in range(3)]
    Ck = patching.foil_step_covariance(r.beamline.foils(), pairs, [float(r.per_scan[k][:, 0].min()) for k in r.order[1:]])
    assert C[0, 1] == pytest.approx((1 - ws[0]) * (1 - ws[1]) * Ck[0, 1], rel=1e-12)
    assert C[1, 2] == pytest.approx((1 - ws[1]) * (1 - ws[2]) * Ck[1, 2], rel=1e-12)
    with pytest.raises(ValueError, match='joint patch'):
        ce.tracked_chain(r.per_scan, r.order, method='legacy', prior=prior)
    # the stitched export: patching.chain with the foils' correlated prior
    kw = ce.chain_prior(r.order, prior, absorbers)
    assert np.allclose(np.sqrt(np.diag(kw['prior'][1])), [prior[j][1] for j in range(3)], rtol=1e-12)
    cd = ce.joint_covdata(r.per_scan, r.order, **kw)
    assert cd.provenance['method'] == 'joint (joint_factor+prior)'


def test_the_prior_is_honest_and_helps():
    """True foil steps drawn from the calibration's own covariance (``foil_step_covariance``, thickness errors
    shared by the joins that toggle foil 2), 40 draws: the last scan's level error against the truth, with the
    prior and without. With it the pull's SD stays near 1 (Σ carries the shared foil errors) and the RMS error is
    smaller."""
    rng = np.random.default_rng(11)
    r0 = _run()
    pairs = [(SETTINGS[j], SETTINGS[j + 1]) for j in range(3)]
    Cp = patching.foil_step_covariance(r0.beamline.foils(), pairs, [float(r0.per_scan[k][:, 0].min()) for k in r0.order[1:]])
    L = np.linalg.cholesky(Cp)
    pulls, err_on, err_off = [], [], []
    for i in range(40):
        r = _run(seed=100 + i, steps=L @ rng.standard_normal(3))
        truth = math.log(r.true_join_factors()[2])
        prior, absorbers = _prior(r)
        t = ce.tracked_chain(r.per_scan, r.order, absorbers=absorbers, prior=prior)
        off = ce.tracked_chain(r.per_scan, r.order)
        d_on = math.log(t.joins[-1].fac) - truth
        err_on.append(d_on)
        err_off.append(math.log(off.joins[-1].fac) - truth)
        pulls.append(d_on / math.sqrt(t.Sigma[-1, -1]))
    pulls = np.array(pulls)
    assert abs(pulls.mean()) < 0.5 and 0.7 < pulls.std() < 1.35, (pulls.mean(), pulls.std())
    assert np.sqrt(np.mean(np.square(err_on))) < np.sqrt(np.mean(np.square(err_off)))


def _synthetic_spec(tmp_path, seed=4):
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005), (0.10, 0.20, 0.01), (0.17, 0.24, 0.01)],
                         overlap=3, absorber=SETTINGS)
    d = xs.measure(xrr.bare_water(), plan, seed=seed)
    return xi.render(d, tmp_path / 'data', 'xrr'), sorted(d.scans)


def test_experiment_default_and_off(tmp_path):
    from lss_core.experiment import Experiment
    spec, scans = _synthetic_spec(tmp_path)
    exp = Experiment(spec)
    on = exp.reflectivity(scans)
    off = exp.reflectivity(scans, foil_prior=False)
    assert sorted(on.settings['foil_prior']) == [0, 1, 2] and 'foil_prior' not in off.settings
    assert sum('foil prior' in n for _, n in on.notes) >= 1
    assert not np.array_equal(on.ref, off.ref)
    assert np.array_equal(exp.reflectivity(scans, method='legacy').ref, exp.reflectivity(scans, method='legacy',
                                                                                       foil_prior=False).ref)
    ref, _ = on.covariance()
    assert np.array_equal(ref.array(), on.ref[:, :3])         # the replay equals the reduction (T10)


@pytest.mark.gui
def test_window_default_script_and_sidecar(window, qapp, recorder, tmp_path):
    """The window's default Ref Patch uses the prior where the foils apply (join table: 'joint + foils'); its
    sidecar matches the files and carries the foils' shared errors; the Script pane's line makes the same files
    and sidecars; with the preference off the line says foil_prior=False and reproduces that patch."""
    import json
    import sweep
    from lss_core.experiment import Experiment
    from test_gui_covariance_export import _check, _sidecar_arrays
    spec, _ = _synthetic_spec(tmp_path)
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    assert window.prefs['patch_foil_prior'] is True
    window.refCovarianceCheckBox.setChecked(True)
    for on in (True, False):
        window.setPreference('patch_foil_prior', on)
        sweep._select_scans(window, qapp, [0, 1, 2, 3])
        sweep._select_images(window, qapp)
        window.ui.pilRefPatchPushButton.click()
        qapp.processEvents()
        for j in range(3):
            window.uirefpatch.nextPushButton.click()
            qapp.processEvents()
        assert window.ui.PlotWidget.currentWidget() is window.ui.refTab, 'patch did not finish'
        sources = [r['source'] for r in window.refJoins]
        assert (sources.count('joint + foils') >= 1) == on, sources
        window.ui.refRRFCheckBox.setChecked(True)
        qapp.processEvents()
        out = str(tmp_path / ('out_%s' % on))
        recorder.save_name = out
        window.ui.refExportPushButton.click()
        qapp.processEvents()
        assert recorder.exceptions == []
        _check(out + '_ref.txt', out + '_rrf.txt')
        if on:
            with open(out + '_ref.cov.json', encoding='utf-8') as f:
                prov = next(t for t in json.load(f)['terms'] if t['name'] == 'stitch')['provenance']
            # the stitched output (default since #379): each join's prior in the joint fit's provenance
            assert prov['merge'] == 'coincident' and '+prior' in prov['method']
            assert sum(j['prior_used'] for j in prov['joins']) == sources.count('joint + foils')
        script = window.reflectivityScript(str(tmp_path / ('scripted_%s' % on)))
        assert ('foil_prior=False' in script) != on
        exec(compile('exp = Experiment(%r)\n' % window.specFileName + script, 'script', 'exec'),
             {'Experiment': Experiment})
        for kind in ('ref', 'rrf'):
            with open('%s_%s.txt' % (out, kind), 'rb') as f, \
                    open(str(tmp_path / ('scripted_%s_%s.txt' % (on, kind))), 'rb') as g:
                assert f.read() == g.read(), (on, kind)
            a = _sidecar_arrays('%s_%s.cov.json' % (out, kind))
            b = _sidecar_arrays(str(tmp_path / ('scripted_%s_%s.cov.json' % (on, kind))))
            for u, v in zip(a, b):
                assert np.allclose(u, v, rtol=1e-12, atol=0)
    assert recorder.exceptions == []


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX school data not present')
def test_nx_scans_6_to_9():
    """NX school scans 6-9 (public): the prior is used at the first join only; Monc/Monp moves x4.35 and x1.32 at
    the other two (the slits opened), so there the fit is used alone. R moves by at most 0.05 %."""
    from lss_core.experiment import Experiment
    exp = Experiment(NX)
    on, off = exp.reflectivity([6, 7, 8, 9]), exp.reflectivity([6, 7, 8, 9], foil_prior=False)
    assert [n for _, n in on.notes if 'foil prior' in n] == ['foil prior (fit weight 0.91)']
    assert on.settings['foil_prior'][1][2] == pytest.approx(4.35, abs=0.01)
    assert np.max(np.abs(on.ref[:, 1] / off.ref[:, 1] - 1)) == pytest.approx(4.7e-4, abs=0.5e-4)
