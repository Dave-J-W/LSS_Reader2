"""The window's "Between-scan error" (Reduction options; #375 ask 4): the joint patch adds the between-scan step
error (DATA_NEEDS 17c) to each join's factor error, as ``Experiment.reflectivity(between_scans=True)``; the Script
pane says so, and the window's and the script's sidecars agree, the optional term 'between_scan' included. Off
(the default), the files are as before and the term is only offered."""
import json

import numpy as np
import pytest

import sweep
from lss_core import gls
from lss_core.experiment import Experiment


@pytest.fixture
def three_scans(window, qapp, tmp_path):
    from synthetic import xrr, xrr_images as xi, xrr_scans as xs
    plan = xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)], overlap=3)
    spec = xi.render(xs.measure(xrr.bare_water(), plan, seed=5), tmp_path / 'data', 'xrr')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    window.refCovarianceCheckBox.setChecked(True)
    return window


def _patch_and_export(w, qapp, recorder, out):
    sweep._select_scans(w, qapp, [0, 1, 2])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    for _ in range(2):
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'
    w.ui.refRRFCheckBox.setChecked(True)
    qapp.processEvents()
    recorder.save_name = out
    w.ui.refExportPushButton.click()
    qapp.processEvents()


def _side(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _arrays(path):
    d = _side(path)
    stitch = next(t for t in d['terms'] if t['name'] == 'stitch')
    opt = d['optional_terms'][0]
    return (np.asarray(d['x']), np.asarray(d['y']), np.asarray(d['sigma_meas']), np.asarray(stitch['weights']),
            np.asarray(stitch['cov']), np.asarray(opt['cov']))


@pytest.mark.gui
def test_on_the_window_and_the_script_agree(three_scans, qapp, recorder, tmp_path):
    w = three_scans
    w.setPreference('patch_between_scans', True)
    out = str(tmp_path / 'on')
    _patch_and_export(w, qapp, recorder, out)
    assert w.refBetweenScansUsed and w.refStepTerms, 'no join got the step error'
    assert recorder.exceptions == []
    script = w.reflectivityScript(str(tmp_path / 'scripted'))
    assert 'between_scans=True' in script
    exec(compile('exp = Experiment(%r)\n' % w.specFileName + script, 'script', 'exec'), {'Experiment': Experiment})
    for kind in ('ref', 'rrf'):
        with open('%s_%s.txt' % (out, kind), 'rb') as f, open(str(tmp_path / ('scripted_%s.txt' % kind)), 'rb') as g:
            assert f.read() == g.read()                   # the error column carries the same step errors
        mine, theirs = '%s_%s.cov.json' % (out, kind), str(tmp_path / ('scripted_%s.cov.json' % kind))
        assert _side(mine)['optional_terms'][0]['applied'] is True
        pm, pt = (_side(p)['optional_terms'][0]['provenance'] for p in (mine, theirs))
        assert pm['slope_changed'] == pt['slope_changed'] and len(pm['slope_changed']) == 2   # judged alike
        assert pm['steps'] == pt['steps']
        for u, v in zip(_arrays(mine), _arrays(theirs)):
            assert np.allclose(u, v, rtol=1e-12, atol=0)
        gls.load(mine, optional=('between_scan',))
    w.refCovCache = None
    ref, _ = w.refCovData()                               # stitch + the term = the patch's Σ
    assert np.allclose(ref.Sigma, np.asarray(_arrays(out + '_ref.cov.json')[4]) + ref.optional_terms[0]['cov'],
                       rtol=1e-9, atol=1e-15)


@pytest.mark.gui
def test_off_offers_the_term(three_scans, qapp, recorder, tmp_path):
    w = three_scans
    assert w.prefs['patch_between_scans'] is True             # on by default since 2026-12-08 (owner, #520)
    w.setPreference('patch_between_scans', False)
    out = str(tmp_path / 'off')
    _patch_and_export(w, qapp, recorder, out)
    assert not w.refBetweenScansUsed and not w.refStepTerms
    assert 'between_scans=False' in w.reflectivityScript('x')   # always said, so the recipe remakes as it was
    opt = _side(out + '_ref.cov.json')['optional_terms'][0]
    assert opt['applied'] is False and any(opt['provenance']['steps'])
    assert recorder.exceptions == []


@pytest.mark.gui
def test_back_forgets_the_step(three_scans, qapp, recorder):
    w = three_scans
    w.setPreference('patch_between_scans', True)
    sweep._select_scans(w, qapp, [0, 1, 2])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    first = dict(w.refStepTerms)
    w.uirefpatch.backPushButton.click()          # undoes the first join, its step error with it
    qapp.processEvents()
    assert w.refStepTerms == {}
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    assert w.refStepTerms == first
    w.uirefpatch.nextPushButton.click()          # the second join (Qz > 0.25)
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab
    assert w.refJoinMoved(w.refPatchOrder[1], w.refPatchOrder[2]) is None     # synthetic headers: no Sample_X
    assert w.refStepTerms.get(1) == pytest.approx(0.056)                      # above 0.25, slope unchanged
    assert w.refStepTerms.get(0) == pytest.approx(0.008)                      # not known counts as moved (#375)
    assert recorder.exceptions == []
