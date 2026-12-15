"""GISAXS in the core (#399 part 5, Task 1): the main window's q map (``MainWindow.showPilGISAXS``) moved into
lss_core.gisaxs, ``Experiment.gisaxs`` reading the frames from disk, and the window calling the core.

The golden (``tests/reference/gisaxs_golden.npz``) holds the window's numbers before the move, on the synthetic
beamtime: its q map (Qxy and Qz axes, data and error), an H and a V cut of the map (the GISAXS view's cuts, as they
were, ``exact=False``) and the exported ``_gisaxs.txt`` (its length, its first lines and a hash of the whole text) for
one frame and Sum All over three frames, with the pinhole box ticked and unticked, with the SPEC geometry and a typed
one (the beam left of, at and right of the image's centre). ``LSS_UPDATE_GISAXS_GOLDEN=1`` rewrote it once, on the
code before the move; it is never rewritten after."""
import hashlib
import os

import numpy as np
import pytest

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'gisaxs_golden.npz')
UPDATE = os.environ.get('LSS_UPDATE_GISAXS_GOLDEN', '') == '1'

# (name, frames selected, Sum All, pinhole box, typed geometry (distance, DBPos column, row) or None for SPEC's)
CASES = [
    ('one_pin_spec', [0], False, True, None),
    ('one_nopin_spec', [0], False, False, None),
    ('sum3_pin_spec', [0, 1, 2], True, True, None),
    ('sum3_nopin_spec', [0, 1, 2], True, False, None),
    ('one_pin_typed_left', [0], False, True, (600.0, 60.0, 90.0)),
    ('one_nopin_typed_centre', [0], False, False, (550.0, 97.0, 100.0)),
    ('sum3_pin_typed_right', [0, 1, 2], True, True, (600.0, 150.0, 90.0)),
]
HEAD_LINES = 5


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def _window_case(w, qapp, recorder, tmp_path, k, case):
    """What the window shows and exports for one case: the map, an H and a V cut, the export text's summary."""
    import sweep
    _name, frames, summed, pinhole, typed = case
    sweep._select_scans(w, qapp, [1])
    sweep._select_images(w, qapp, frames)
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    w.ui.gixSumCheckBox.setChecked(summed)
    w.ui.pilPinholeCheckBox.setChecked(pinhole)
    w.ui.pilSpecCheckBox.setChecked(typed is None)
    if typed is not None:
        w.ui.pilSDDistLineEdit.setText(repr(typed[0]))
        w.ui.pilDBPosLineEdit.setText('%r,%r' % (typed[1], typed[2]))
    qapp.processEvents()
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()
    assert w.pilGISAXSshow == 1
    out = {'data': np.array(w.pilDataBin), 'error': np.array(w.pilErrorDataBin),
           'qxy': np.array(w.pilXbin), 'qz': np.array(w.pilYbin)}
    qz = w.pilYbin[:, 0]
    qxy = w.pilXbin[0, :]
    for tag, index, axis in (('H', 0, qz), ('V', 1, qxy)):
        lo, hi = np.quantile(axis, [0.3, 0.6])
        w.ui.pilCutDirComboBox.setCurrentIndex(index)
        w.ui.pilIntRangeLineEdit.setText('%.6f:%.6f' % (lo, hi))
        w.updateCutData()
        out['cut_' + tag] = np.array(w.cutData)
        out['range_' + tag] = np.array([lo, hi])
    recorder.save_name = str(tmp_path / ('export_%d' % k))
    w.savePilGISAXS()
    with open(str(tmp_path / ('export_%d_gisaxs.txt' % k)), 'rb') as f:
        raw = f.read()
    lines = raw.decode().split('\n')
    out['export_head'] = np.array(lines[:HEAD_LINES])
    out['export_lines'] = np.array(len(lines))
    out['export_sha'] = np.array(hashlib.sha256(raw).hexdigest())
    return out


def test_window_gisaxs_golden(loaded, qapp, recorder, tmp_path):
    """The window's GISAXS q map, its H and V cuts and its export equal the golden written before the map moved into
    lss_core (1e-12 relative; the export text exactly)."""
    w = loaded
    got = {}
    for k, case in enumerate(CASES):
        for key, v in _window_case(w, qapp, recorder, tmp_path, k, case).items():
            got['%s_%s' % (case[0], key)] = v
    assert recorder.exceptions == []
    if UPDATE:
        os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
        np.savez_compressed(GOLDEN, **got)
    with np.load(GOLDEN) as ref:
        assert sorted(ref.files) == sorted(got)
        for key in got:
            if key.endswith(('_export_head', '_export_lines', '_export_sha')):
                assert np.array_equal(ref[key], got[key]), key
            else:
                assert _close(got[key], ref[key]), key
