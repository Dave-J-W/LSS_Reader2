"""The Reflectivity tab drawn through the shared toolkit (#465 plan 4, views.plot): the result's points in the colour
of the scan they came from (the position of the scan in the patch order, as in the Ref Patch window), a point two
scans share half in each colour; a loaded _ref.txt file after them; the single-detector result one curve '#0'.
Drawing only: normRefData, RrfData and refData are the same with or without it."""
import numpy as np
import pytest
from matplotlib.colors import to_hex

import sweep
from test_gui_ref_patch_style import _three_scans
from views import plot as V

pytestmark = pytest.mark.gui


def _patched(w, qapp, tmp_path, scans, nexts):
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, scans)
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    for _ in range(nexts):
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    qapp.processEvents()
    return w


def _three(window, qapp, tmp_path):
    window.openSpecFile(fname=_three_scans(str(tmp_path / 'tri')))
    return _patched(window, qapp, tmp_path, [0, 1, 2], 2)


def _groups(w):
    ax = w.ui.refRefDataPlotwidget.canvas.ax
    return [c for c in ax.containers if c.get_label().lstrip('_').startswith('#0')]


def test_result_coloured_by_scan_in_patch_order(window, qapp, tmp_path, recorder):
    w = _three(window, qapp, tmp_path)
    order = [s for s in w.pilrefsort if s in w.scanqzframe]
    cs = _groups(w)
    assert len(cs) >= 3
    pure = [c for c in cs if c.get_label().count(',') == 0]
    assert [c.get_label() for c in pure[:3]] == ['#0 S# %s' % s for s in order[:3]]
    for k, c in enumerate(pure[:3]):
        assert to_hex(c.lines[0].get_color()) == V.colour(k)
    shared = [c for c in cs if ',' in c.get_label()]
    assert shared and all(c.lines[0].get_fillstyle() == 'left' for c in shared)
    assert recorder.exceptions == []


def test_numbers_do_not_depend_on_the_drawing(window, qapp, tmp_path, recorder, monkeypatch):
    w = _three(window, qapp, tmp_path)
    ref, rrf, data = np.array(w.normRefData), np.array(w.RrfData), np.array(w.refData)
    monkeypatch.setattr(V, 'by_scan', lambda *a, **k: [])
    w.updateRefPlotData()
    assert np.array_equal(ref, np.array(w.normRefData))
    assert np.array_equal(rrf, np.array(w.RrfData))
    assert np.array_equal(data, np.array(w.refData))
    assert recorder.exceptions == []


def test_colouring_holds_with_rrf_and_qz_squared(window, qapp, tmp_path, recorder):
    w = _three(window, qapp, tmp_path)
    before = [c.get_label() for c in _groups(w)]
    w.ui.refRRFCheckBox.setChecked(True)
    w.ui.refQzSqrCheckBox.setChecked(True)
    w.updateRefPlotData()
    cs = _groups(w)
    assert [c.get_label() for c in cs] == before
    assert to_hex(cs[0].lines[0].get_color()) == V.colour(0)
    assert recorder.exceptions == []


def test_refPointScans_matches_on_qz(window, qapp, tmp_path, recorder):
    w = _three(window, qapp, tmp_path)
    q = np.array(w.refData)[:, 0]
    sc = w.refPointScans(q)
    assert len(sc) == len(q) and all(sc)
    assert w.refPointScans(q + 1.0) == [()] * len(q)
    w.refpatchindex = 0
    assert w.refPointScans(q) == [()] * len(q)


def test_loaded_file_takes_the_colour_after_the_scans(window, qapp, tmp_path, recorder):
    w = _three(window, qapp, tmp_path)
    f = tmp_path / 'one_ref.txt'
    f.write_text('# Qz R dR\n0.02 1.0 0.1\n0.04 0.5 0.05\n0.08 0.1 0.01\n')
    w.reffiles = [str(f)]
    w.selectedreffiles_rows = [0]
    w.updateRefPlotData()
    ax = w.ui.refRefDataPlotwidget.canvas.ax
    c = [c for c in ax.containers if c.get_label() == '#1']
    n = ax.containers.index(c[0]) if c else None       # every curve the result drew comes first, overlaps included
    assert len(c) == 1 and to_hex(c[0].lines[0].get_color()) == V.colour(n)
    assert n >= len([s for s in w.pilrefsort if s in w.scanqzframe])
    assert recorder.exceptions == []


def test_without_scans_one_curve(loaded, qapp, tmp_path, recorder):
    w = _patched(loaded, qapp, tmp_path, [0, 1], 1)
    w.scanqzframe = {}
    w.updateRefPlotData()
    cs = _groups(w)
    assert len(cs) == 1 and cs[0].get_label() == '#0'
    assert to_hex(cs[0].lines[0].get_color()) == V.colour(0)
    assert recorder.exceptions == []


def test_loaded_file_beside_a_result_without_scans_has_its_own_colour(loaded, qapp, tmp_path, recorder):
    w = _patched(loaded, qapp, tmp_path, [0, 1], 1)
    w.scanqzframe = {}
    f = tmp_path / 'one_ref.txt'
    f.write_text('# Qz R dR\n0.02 1.0 0.1\n0.04 0.5 0.05\n0.08 0.1 0.01\n')
    w.reffiles = [str(f)]
    w.selectedreffiles_rows = [0]
    w.updateRefPlotData()
    ax = w.ui.refRefDataPlotwidget.canvas.ax
    result = _groups(w)
    assert len(result) == 1
    c = [c for c in ax.containers if c.get_label() == '#1']
    assert len(c) == 1
    assert to_hex(c[0].lines[0].get_color()) != to_hex(result[0].lines[0].get_color())
    assert to_hex(c[0].lines[0].get_color()) == V.colour(1)
    assert recorder.exceptions == []
