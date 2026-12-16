"""The Ref Patch export's "+ covariance" option: the text files stay
byte-identical to the legacy fixtures, and the sidecars beside them load,
match their files point for point (hand-off 19 §2.3) and describe the patch
that was made (drops included)."""
import os

import numpy as np
import pytest

from lss_core import gls
from test_ref_export_golden import GOLDEN, NX, reduce_and_save

pytestmark = pytest.mark.gui


def _check(ref, rrf, case=None, rrf_written=True):
    for path in ((ref, rrf) if rrf_written else (ref,)):
        side = path[:-4] + '.cov.json'
        assert os.path.exists(side), side
        sc = gls.load(side)
        d = np.atleast_2d(np.loadtxt(path))
        assert not sc.match_problems(d[:, 0], d[:, 1])
        assert np.all(sc.sigma_meas > 0)
        t = sc.term('stitch')
        assert np.allclose(t.weights.sum(axis=1), 1.0)
        assert np.all(t.cov[0] == 0) and t.cov[-1, -1] > 0
        if case is not None:
            kind = 'ref' if path.endswith('_ref.txt') else 'rrf'
            with open(path, 'rb') as f, open(os.path.join(GOLDEN, '%s_%s.txt' % (case, kind)), 'rb') as g:
                assert f.read() == g.read(), 'the text file changed'


def test_option_is_on_by_default_and_unticked_writes_nothing(loaded, qapp, recorder, tmp_path):
    assert loaded.refCovarianceCheckBox.isChecked()       # owner, 2026-12-01 (#340)
    # the words moved to the control's Addendum entry (#647); the tooltip is short and names it
    from lss_core import addendum
    from views import addendumtip
    box = loaded.refCovarianceCheckBox
    assert box.toolTip().count(addendumtip.SEP) == 1 and box.property('addendum') == 'ref.covariance'
    assert addendum.cached().entries['ref.covariance'].text.startswith('On by default')
    loaded.refCovarianceCheckBox.setChecked(False)
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'), [0, 1])
    assert not os.path.exists(ref[:-4] + '.cov.json') and not os.path.exists(rrf[:-4] + '.cov.json')


@pytest.mark.parametrize('case,kw', [('plain', {}), ('drops', {'drops': ['-1']}), ('qoff', {'qoff': 0.0005}),
                                     ('norm_factor', {'norm': 2.5}), ('qz2', {'qz2': True})])
def test_sidecars_beside_unchanged_files(case, kw, loaded, qapp, recorder, tmp_path):
    loaded.refCovarianceCheckBox.setChecked(True)
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'), [0, 1], **kw)
    assert recorder.exceptions == []
    _check(ref, rrf, case)
    assert any('Covariance written' in t for _, _, t in loaded.messages)


@pytest.mark.parametrize('kw', [{}, {'drops': ['-1']}, {'qoff': 0.0005, 'norm': 2.5}])
def test_default_joint_patch_gets_its_own_sidecar(kw, loaded, qapp, recorder, tmp_path):
    """The default patch (joint fit, since 2026-11-22): the replay follows
    the method used, so the sidecars match the files written (T10), and
    their Σ comes from the joint factors."""
    loaded.refCovarianceCheckBox.setChecked(True)
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'), [0, 1], method=None, **kw)
    assert recorder.exceptions == []
    assert loaded.refMethodUsed == 'joint'
    _check(ref, rrf)
    t = gls.load(ref[:-4] + '.cov.json').term('stitch')
    if loaded.refOutputUsed == 'averaged':       # a join the joint fit cannot make: the chain (#379)
        assert t.provenance['method'] == 'joint'
    else:                                        # the stitched output, the default since #379: its own Σ
        assert t.provenance['method'].startswith('joint (') and t.provenance['merge'] == 'coincident'
    assert any('Covariance written' in m for _, _, m in loaded.messages)


def test_rrf_sidecar_also_with_rrf_unticked(loaded, qapp, recorder, tmp_path):
    """Before 2026-11-26: no _rrf.cov.json with R/RF unticked, as no _rrf.txt
    was written then. The owner (2026-11-26): Export always writes both
    _ref.txt and _rrf.txt; the hand-off: "Next to every <name>_rrf.txt, write
    <name>_rrf.cov.json". So both sidecars, ticked or not (deliberate change)."""
    loaded.refCovarianceCheckBox.setChecked(True)
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'), [0, 1], rrf=False)
    assert recorder.exceptions == []
    assert os.path.exists(ref[:-4] + '.cov.json')
    assert os.path.exists(rrf) and os.path.exists(rrf[:-4] + '.cov.json')


def test_stale_patch_is_refused(loaded, qapp, recorder, tmp_path):
    """Hand-off T10: a sidecar is never written from another reduction's state."""
    loaded.refCovarianceCheckBox.setChecked(True)
    reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'a'), [0, 1])
    loaded.refData = list(np.asarray(loaded.refData, float)[:-1])     # the patch on show is not the replayed one
    loaded.updateRefPlotData()
    recorder.save_name = str(tmp_path / 'b')
    loaded.ui.refExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert not os.path.exists(str(tmp_path / 'b_ref.cov.json'))
    assert any('No covariance written' in t for _, _, t in loaded.messages)


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('case,kw', [('nx_scans_6-9', {}), ('nx_scans_6-9_drops', {'drops': ['0', '-1', '0,-1']}),
                                     (None, {'method': None})])
def test_real_sidecars(case, kw, window, qapp, recorder, tmp_path):
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    window.refCovarianceCheckBox.setChecked(True)
    ref, rrf = reduce_and_save(window, qapp, recorder, str(tmp_path / 'out'), [5, 6, 7, 8], **kw)
    _check(ref, rrf, case)
    sc = gls.load(ref[:-4] + '.cov.json')
    assert sc.term('stitch').labels == ['S6', 'S7', 'S8', 'S9']


def _sidecar_arrays(path):
    sc = gls.load(path)
    t = sc.term('stitch')
    return sc.x, sc.y, sc.sigma_meas, t.weights, t.cov


@pytest.mark.parametrize('method', [None, 'legacy'])
def test_script_line_reproduces_the_sidecars(method, loaded, qapp, recorder, tmp_path):
    """The Script pane's line for an Export with "+ covariance" writes the
    same sidecars (review 2026-11-24: the line said ref.save(name) only, so
    a script gave the text files but no covariance)."""
    from lss_core.experiment import Experiment
    loaded.refCovarianceCheckBox.setChecked(True)
    out = str(tmp_path / 'out')
    reduce_and_save(loaded, qapp, recorder, out, [0, 1], drops=['-1'], method=method)
    script = loaded.reflectivityScript(str(tmp_path / 'scripted'))
    assert "covariance='sidecar'" in script
    exec(compile('exp = Experiment(%r)\n' % loaded.specFileName + script, 'script', 'exec'), {'Experiment': Experiment})
    for kind in ('ref', 'rrf'):
        with open('%s_%s.txt' % (out, kind), 'rb') as f, open(str(tmp_path / ('scripted_%s.txt' % kind)), 'rb') as g:
            assert f.read() == g.read()
        a = _sidecar_arrays('%s_%s.cov.json' % (out, kind))
        b = _sidecar_arrays(str(tmp_path / ('scripted_%s.cov.json' % kind)))
        for u, v in zip(a, b):
            assert np.array_equal(u, v)
    loaded.refCovarianceCheckBox.setChecked(False)
    assert 'covariance=' not in loaded.reflectivityScript('x')
    assert recorder.exceptions == []


def test_back_and_drop_keep_the_sidecar_in_step(loaded, qapp, recorder, tmp_path):
    """F96's Back undoes a Drop; the replay must follow what is left, so the
    sidecar still matches the files (trap T10)."""
    import sweep
    w = loaded
    w.refCovarianceCheckBox.setChecked(True)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.dropLineEdit.setText('-1')
    w.uirefpatch.dropPushButton.click()
    qapp.processEvents()
    w.uirefpatch.backPushButton.click()          # undoes the Drop
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'
    assert not w.refDrops
    w.ui.refRRFCheckBox.setChecked(True)
    qapp.processEvents()
    recorder.save_name = str(tmp_path / 'out')
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check(str(tmp_path / 'out_ref.txt'), str(tmp_path / 'out_rrf.txt'))


def test_known_foil_ratios_correlated_in_window_and_script(window, qapp, recorder, tmp_path):
    """#373: four synthetic scans at settings 41, 31, 24, 18 (foil 2 toggles at every join), each join on the
    known ratio. The window's sidecar carries the foils' step covariance (off-diagonal terms), and the Script
    pane's line writes the same sidecar."""
    import json
    import sweep
    from lss_core.experiment import Experiment
    from synthetic import xrr, xrr_images as xi, xrr_scans as xs
    plan = xs.chain_plan([(0.015, 0.045, 0.0025), (0.04, 0.12, 0.005), (0.10, 0.20, 0.01), (0.17, 0.24, 0.01)],
                         overlap=3, absorber=[41, 31, 24, 18])
    spec = xi.render(xs.measure(xrr.bare_water(), plan, seed=4), tmp_path / 'data', 'xrr')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    window.setPreference('patch_auto_known_ratio', False)
    window.refCovarianceCheckBox.setChecked(True)
    sweep._select_scans(window, qapp, [0, 1, 2, 3])
    sweep._select_images(window, qapp)
    window.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    for j in range(3):
        assert window.refInfoShown['known'] is not None, j
        window.uirefpatch.knownRatioCheckBox.setChecked(True)
        qapp.processEvents()
        window.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert sorted(window.refFactors) == [0, 1, 2]
    out = str(tmp_path / 'out')
    recorder.save_name = out
    window.ui.refExportPushButton.click()
    qapp.processEvents()
    with open(out + '_ref.cov.json', encoding='utf-8') as f:
        prov = next(t for t in json.load(f)['terms'] if t['name'] == 'stitch')['provenance']
    C = np.array(prov['step_covariance'])
    assert C.shape == (3, 3) and C[0, 1] != 0 and C[1, 2] != 0 and len(prov['foil_correlated_joins']) == 3
    script = window.reflectivityScript(str(tmp_path / 'scripted'))
    assert "covariance='sidecar'" in script and 'factors={0: (' in script
    exec(compile('exp = Experiment(%r)\n' % window.specFileName + script, 'script', 'exec'), {'Experiment': Experiment})
    for kind in ('ref', 'rrf'):
        a = _sidecar_arrays('%s_%s.cov.json' % (out, kind))
        b = _sidecar_arrays(str(tmp_path / ('scripted_%s.cov.json' % kind)))
        for u, v in zip(a, b):
            assert np.allclose(u, v, rtol=1e-12, atol=0)
    assert recorder.exceptions == []
