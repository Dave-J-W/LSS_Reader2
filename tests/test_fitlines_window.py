"""Before/after test of moving Fit lines' orchestration out of the main window into lss_core.fitlines (#399, the
experiment layout's part 2): the window's rows, command, recipe settings, limits, notices, list tooltip, per-element
rows and Fit check numbers on synthetic series are those it gave before the move, written once by the unmodified
window into tests/reference/fitlines_window/ (LSS_UPDATE_FITLINES_GOLDEN=1, by hand, as LSS_UPDATE_CRASHES=1
writes the crash baselines). rtol 1e-8; strings exact."""
import json
import math
import os

import numpy as np
import pytest

import sweep
import synth
from synthetic import mca_elements as me

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'fitlines_window')
UPDATE = os.environ.get('LSS_UPDATE_FITLINES_GOLDEN') == '1'
XF_RANGE = '5600:7200'                    # eV, the synthetic XFNTR line's (test_gui_mca_fit_check's WINDOW)
EL_RANGE = '4600:5400'                    # eV, the seven-element file's (test_gui_mca_elements)


def _plain(v):
    """JSON-ready: arrays and tuples to lists, numpy scalars to Python ones, other objects to their repr."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.ndarray):
        return _plain(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v)
    if v is None or isinstance(v, str):
        return v
    return repr(v)


def _same(got, want, where):
    if isinstance(want, dict):
        assert isinstance(got, dict) and sorted(got) == sorted(want), where
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k))
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for i, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, i))
    elif isinstance(want, float) and not isinstance(want, bool):
        assert isinstance(got, (int, float)), where
        assert (math.isnan(got) and math.isnan(want)) or math.isclose(got, want, rel_tol=1e-8, abs_tol=1e-300), \
            '%s: %r != %r' % (where, got, want)
    else:
        assert got == want, '%s: %r != %r' % (where, got, want)


def _check(name, got):
    got = json.loads(json.dumps(_plain(got)))
    path = os.path.join(GOLDEN, name + '.json')
    if UPDATE:
        os.makedirs(GOLDEN, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path, encoding='utf-8') as f:
        want = json.load(f)
    _same(got, want, name)


def _state(w, recorder):
    lf = dict(getattr(w, 'mcaLinesFit', None) or {})
    if 'options' in lf:
        lf['options'] = repr(lf['options'])
    return dict(rows=w.mcaIntData, command=w.command, lines_fit=lf, limits=w.mcaLineLimits,
                width_err=w.mcaLineWidthErr, fallback=w.mcaLineFallback,
                tooltip=w.ui.mcaDataListWidget.toolTip(), script=w.fluorescenceScript('golden'),
                messages=[str(m) for m in recorder.messages if 'Fit lines' in str(m)])


def _check_state(w):
    st = w.mcaCheckState()
    out = {k: st.get(k) for k in ('k', 'xlabel', 'labels', 'qz', 'markers', 'windows', 'qc', 'partner_why', 'view',
                                  'sum', 'e')}
    rows = st.get('rows')
    out['rows'] = {k: rows[k] for k in ('x', 'y', 'dy', 'xeray', 'net', 'xname', 'xlabel')} if rows else None
    p = st.get('partner')
    out['partner'] = {k: p[k] for k in ('ratio', 'ratio_err', 'table', 'partner', 'partner_kev', 'element')} \
        if p else None
    return out


def _open_xf(w, qapp, tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(XF_RANGE)
    return w


def _elements_spec(root, npts=3, name='m'):
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts,
                          share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name)
    return spec


def test_default_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('default', _state(w, recorder))
    _check('default_check', _check_state(w))


def test_recommended_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_xf(window, qapp, tmp_path)
    w.setPreference('mca_fit_recommended', True)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('recommended', _state(w, recorder))


def _point(p):
    """The Elements page's numbers of one point (MainWindow.mcaElementsPoint), the fit objects left out."""
    if p is None:
        return None
    return dict(series=p['series'], combined=p['combined'],
                each={e: {k: v for k, v in g.items() if k != 'result'} for e, g in p['each'].items()})


def _open_elements(w, qapp, tmp_path):
    spec = _elements_spec(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    return w


def _elements_state(w, recorder):
    from lss_core import mcaelements_store
    d = w.mcaElementsData
    assert d is not None
    arr, cols = mcaelements_store.long_rows(d)
    return dict(_state(w, recorder), elements=dict(rows=arr, cols=cols, command=w.mcaElementsCommand()),
                point=_point(w.mcaElementsPoint(w.selectedMcaScanNums[0])))


def test_elements_fit_lines_unchanged(window, qapp, tmp_path, recorder):
    w = _open_elements(window, qapp, tmp_path)
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('elements', _elements_state(w, recorder))
    _check('elements_check', _check_state(w))


def test_elements_with_a_typed_calibration_unchanged(window, qapp, tmp_path, recorder):
    """The Calib box unticked: every element's spectra on the typed calibration (mcaElementsSeries' other branch,
    moved into fitlines.elements_series), here the file's own scaled by 1.001 so that the branch shows."""
    w = _open_elements(window, qapp, tmp_path)
    cal = (list(w.mcaPar[w.selectedMcaScanNums[0]]['Calib']) + [0.0, 0.0, 0.0])[:3]
    for edit, c in zip((w.ui.mcaCalibConLineEdit, w.ui.mcaCalibLinLineEdit, w.ui.mcaCalibQuaLineEdit), cal):
        edit.setText(repr(float(c) * 1.001))
    w.ui.mcaCalibCheckBox.setChecked(False)
    qapp.processEvents()
    recorder.messages.clear()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    _check('elements_typed', _elements_state(w, recorder))
