"""Ref Patch's output (#379, #341; owner, 2026-12-02): the stitched curve by default (every factor fitted, then
the measured points merged where Qz coincide), every point as measured, or the averaged chain the patch steps
through. The window and the script give the same numbers, and the sidecar describes the curve on show.

Invariants: the window's Export and the script line it writes give the same files, byte for byte, for each
output; the covariance on show is the output's own (its error column √diag C, so the sidecar is written)."""
import json
import os

import numpy as np
import pytest

from lss_core import experiment as expmod, gls
from lss_core.experiment import Experiment

pytestmark = pytest.mark.gui


def _patch(w, qapp, recorder, dataset, tmp_path, output):
    from test_ref_export_golden import reduce_and_save
    w.openSpecFile(fname=dataset)
    qapp.processEvents()
    w.directory = str(tmp_path)
    if output is not None:
        w.setPreference('ref_patch_output', output)
    w.refCovarianceCheckBox.setChecked(True)
    out = str(tmp_path / ('win_%s' % output))
    reduce_and_save(w, qapp, recorder, out, [0, 1], method=None, errors=None, ff=None)
    assert recorder.exceptions == []
    return out


@pytest.mark.parametrize('output', [None, 'points', 'averaged'])
def test_the_window_and_its_script_give_the_same_curve(output, window, qapp, recorder, dataset, tmp_path):
    w = window
    out = _patch(w, qapp, recorder, dataset, tmp_path, output)
    want = output or expmod.DEFAULT_REF_OUTPUT
    assert w.refOutputUsed == want
    assert (w.refOutputCD is None) == (want == 'averaged')
    line = w.reflectivityScript(str(tmp_path / 'scripted'))
    assert ('output=' in line) == (want != expmod.DEFAULT_REF_OUTPUT), line
    ns = {}
    exec(compile('from lss_core.experiment import Experiment\nexp = Experiment(%r)\n' % dataset + line,
                 'script', 'exec'), ns)
    ref = ns['ref']
    assert ref.settings['output'] == want
    for kind in ('ref', 'rrf'):
        with open(out + '_%s.txt' % kind, 'rb') as a, open(str(tmp_path / 'scripted') + '_%s.txt' % kind, 'rb') as b:
            assert a.read() == b.read(), kind
    # the sidecar was written and describes the file on show
    with open(out + '_ref.cov.json', encoding='utf-8') as f:
        sc = json.load(f)
    d = np.atleast_2d(np.loadtxt(out + '_ref.txt'))
    assert not gls.load(out + '_ref.cov.json').match_problems(d[:, 0], d[:, 1])
    stitch = next(t for t in sc['terms'] if t['name'] == 'stitch')['provenance']
    if want == 'averaged':
        assert 'merge' not in stitch
    else:
        assert stitch['merge'] == {'stitched': 'coincident', 'points': 'none'}[want]
        assert sc['error_column'].startswith('sqrt of the covariance diagonal')
    # the chain the patch window stepped through is the script's chain whatever the output
    chain = Experiment(dataset).reflectivity([1, 2], output='averaged')
    assert np.array_equal(ref.chain, chain.patched)
    if want == 'points':
        assert len(ref.ref) > len(chain.ref)      # both scans' points in the overlap
    if want == 'averaged':
        assert np.array_equal(ref.ref, chain.ref)
    # the provenance line under the plot says which
    prov = ' '.join(w.refCorrections())
    assert ('stitched' in prov) == (want == 'stitched') and ('every point' in prov) == (want == 'points')


def test_a_known_ratio_gives_the_averaged_chain_and_says_so():
    assert expmod.output_used(None, 'joint', {0: (0.02, 0.001)}) == 'averaged'
    assert expmod.output_used(None, 'legacy') == 'averaged'
    assert expmod.output_used('points', 'joint') == 'points'
    assert expmod.output_used(None, 'joint') == expmod.DEFAULT_REF_OUTPUT == 'stitched'
    with pytest.raises(ValueError):
        expmod.output_used('merged', 'joint')


def test_the_preference_is_in_reduction_options(window, qapp, recorder):
    window.ui.actionPreferences.trigger()
    qapp.processEvents()
    box = window.preferencesDialog.prefPatchOutputComboBox
    assert box.objectName() == 'prefPatchOutputComboBox' and box.toolTip()
    assert box.currentData() == 'stitched'
    box.setCurrentIndex(box.findData('points'))
    assert window.prefs['ref_patch_output'] == 'points' and window.refPatchOutput() == 'points'
    assert recorder.exceptions == []
