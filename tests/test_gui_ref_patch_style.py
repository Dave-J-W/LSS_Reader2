"""The Ref Patch dialogs drawn through the shared toolkit (#465 plan 4, views.plot): the old curve takes the scan
colour of its position in the patch order and the new one the next, so a scan has the same colour here as later in the
Reflectivity tab; thin joined lines, a legend without a frame; the same drawing for the first join and the later ones.
Drawing only: the numbers drawn are unchanged."""
import numpy as np
import pytest
from matplotlib.colors import to_hex

import sweep
import synth
from views import plot as V

pytestmark = pytest.mark.gui


def _open(w, qapp, scans):
    sweep._select_scans(w, qapp, scans)
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    return w


def _check_join(w):
    ax = w.uirefpatch.plotWidget.canvas.ax
    p = w.pilreforder
    cs = [c for c in ax.containers if c.get_label().startswith('#')]
    assert len(cs) == 2
    assert cs[0].get_label() == '#' + str(w.pilrefsort[p])
    assert cs[1].get_label() == '#' + str(w.pilrefsort[p + 1])
    for k, c in zip((p, p + 1), cs):
        line = c.lines[0]
        assert to_hex(line.get_color()) == V.colour(k)
        assert line.get_linestyle() == '-' and line.get_marker() == 'o'
        assert line.get_linewidth() == pytest.approx(V.LINE_LW)
    texts = [t for t in ax.texts if getattr(t, '_lss_index', False)]
    assert texts
    assert ax.get_legend() is not None and not ax.get_legend().get_frame_on()
    xmin, xmax = ax.get_xlim()
    assert xmin < xmax


def test_first_join_in_the_toolkits_colours(loaded, qapp, recorder):
    w = _open(loaded, qapp, [0, 1])
    assert w.pilreforder == 0
    _check_join(w)
    assert recorder.exceptions == []


def _three_scans(root):
    """Three reflectivity scans with overlapping Qz ranges, each through one more foil."""
    import os
    os.makedirs(os.path.join(root, 'pilatus'))
    qzs = [np.linspace(0.01, 0.05, 9), np.linspace(0.04, 0.10, 7), np.linspace(0.09, 0.2, 7)]
    scans = [synth.spec_scan(i + 1, 'tri', synth.REF_COLUMNS, synth.ref_rows(q), absorber=i) for i, q in enumerate(qzs)]
    spec = synth.write_spec(os.path.join(root, 'tri'), scans)
    peak = (synth.PIL_H - synth.DB_X - 1, synth.DB_Y)
    for num, q in enumerate(qzs, 1):
        for j, qq in enumerate(q):
            amp = synth.PEAK_AMPLITUDE * synth.reflectivity(qq) / synth.ABSFAC ** (num - 1)
            synth.write_pilatus_tif(os.path.join(root, 'pilatus', 'tri_SCAN-%d_%04d.tif' % (num, j)),
                                    synth.pilatus_image(peak=peak, amplitude=amp))
    return spec


def test_later_join_in_the_toolkits_colours(window, qapp, tmp_path, recorder):
    window.openSpecFile(fname=_three_scans(str(tmp_path / 'tri')))
    window.directory = str(tmp_path)
    w = _open(window, qapp, [0, 1, 2])
    assert len(w.pilrefsort) >= 3
    _check_join(w)
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    assert w.pilreforder == 1
    _check_join(w)
    assert recorder.exceptions == []


def test_same_scan_dialog_one_curve_per_repeat(window, qapp, tmp_path, recorder):
    spec = synth.make_identical_scans_dataset(tmp_path / 'same')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    _open(window, qapp, [0, 1, 2])
    ax = window.uirefpatchsamescan.plotWidget.canvas.ax
    group = window.pilrefsamescannum[window.pilrefsamescanorder]
    assert len(ax.containers) == len(group)
    for k, c in enumerate(ax.containers):
        assert to_hex(c.lines[0].get_color()) == V.colour(k)
        assert c.lines[0].get_linestyle() == '-'
        assert c.lines[0].get_linewidth() == pytest.approx(V.LINE_LW)
    assert not ax.get_legend().get_frame_on()
    assert recorder.exceptions == []


def test_joint_fit_line_has_the_fit_width(loaded, qapp, recorder):
    w = _open(loaded, qapp, [0, 1])
    w.fitResidualsAction.setChecked(True)
    qapp.processEvents()
    ax = w.uirefpatch.plotWidget.canvas.ax
    fit = [l for l in ax.lines if l.get_gid() == 'joint fit']
    assert len(fit) == 1
    assert fit[0].get_linewidth() == pytest.approx(V.FIT_LW)
    assert recorder.exceptions == []
