"""The calibration dialogs (absorber ratio, g_l2, g_l3) and the reflectivity atlas's Join dialog drawn through the
shared toolkit (#465 plan 4, views.plot, batch 2): the red points are toolkit-sized circles, the blue fit line
FIT_LW wide; g_l2 and g_l3 draw with one method; in the Join dialog the kept points have their scans' colours, the
left-out points are red crosses (their old size) and the joint fit is FIT_LW wide. Drawing only: the numbers drawn
and printed are unchanged."""
import numpy as np
import pytest
from matplotlib.colors import to_hex
from PyQt5.QtWidgets import QDialog

import atlasplot as P
import sweep
from views import plot as V

from test_expgui_atlas import light_edge, needs_nx, page  # noqa: F401

pytestmark = pytest.mark.gui


def _red_points_blue_fit(ax):
    pts, fit = ax.lines[:2]                       # points, then the curve (test_gui_absorber_ratio reads them so)
    assert pts.get_marker() == 'o' and to_hex(pts.get_color()) == to_hex('r')
    assert pts.get_markersize() == pytest.approx(V.MARKER_MS)
    assert pts.get_markeredgewidth() == pytest.approx(V.MARKER_MEW)
    assert pts.get_linestyle() == 'None'
    assert fit.get_linestyle() == '-' and to_hex(fit.get_color()) == to_hex('b')
    assert fit.get_linewidth() == pytest.approx(V.FIT_LW)
    assert fit.get_marker() == 'None'


def test_the_absorber_ratio_dialog_in_the_toolkits_roles(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0])
    k = w.selectedScanNums[0]
    x = np.arange(8, dtype=float)
    ycol = str(w.ui.spYComboBox.currentText())
    rate = 2.0e9 / 1.6**x
    w.specData[k] = dict(w.specData[k], ScanVar=['Absorber'], Absorber=x, Monc=np.full(8, 1.0e5),
                         Seconds=np.full(8, 2.0), **{ycol: rate * 2.0})
    w.selectedScanNums = [k]
    w.calabsrat()
    qapp.processEvents()
    d = [c for c in w.findChildren(QDialog) if hasattr(c, 'absRatplotWidget')][-1]
    _red_points_blue_fit(d.absRatplotWidget.canvas.ax)
    assert recorder.exceptions == []


@pytest.fixture
def two_scans(loaded, qapp):
    w = loaded
    sweep._select_scans(w, qapp, [0, 1])
    w.scanCenter = {i: 0.1 * n for n, i in enumerate(w.selectedScanNums)}
    for i in w.selectedScanNums:
        w.specPar[i]['Q'] = list(w.specPar[i]['Q'][:2]) + [0.05 * (1 + i)]
        w.specPar[i]['Wavelength'] = 1.0
    return w


@pytest.mark.parametrize('which', ['g_l2', 'g_l3'])
def test_the_g_l_dialogs_in_the_toolkits_roles(two_scans, qapp, recorder, which):
    w = two_scans
    getattr(w, 'cal' + which)()
    getattr(w, 'uig_' + which[2:]).__getattribute__(which + 'CalPushButton').click()
    ui = getattr(w, 'uig_' + which[2:])
    ax = getattr(ui, which + 'plotWidget').canvas.ax
    _red_points_blue_fit(ax)
    assert ax.get_legend() is not None and not ax.get_legend().get_frame_on()
    assert recorder.exceptions == []


def test_g_l2_and_g_l3_draw_through_one_method(two_scans, qapp, monkeypatch):
    w = two_scans
    seen = []
    orig = type(w)._gl_plot
    monkeypatch.setattr(type(w), '_gl_plot', lambda self, *a, **k: (seen.append(a), orig(self, *a, **k))[1])
    w.calg_l2()
    w.g_l2plot()
    w.calg_l3()
    w.g_l3plot()
    assert len(seen) == 2


@needs_nx
def test_the_join_close_up_and_the_patched_curve_in_the_toolkits_roles(page, qapp, recorder):
    """The join dialog went (#882, the owner: "Replace"): its close-up is drawn on Patching by atlas.draw_join, and
    the patched curve by atlas.draw_patched. Both keep the toolkit's roles: each scan in its colour, the markers and
    error bars of views.plot, the joint fit's width; a point left out is a hollow, faded ghost in its place."""
    from matplotlib.figure import Figure
    from expgui import atlas as A
    atlas = page.model.atlas
    J = atlas.joins[0]
    order = atlas.order
    fig = Figure()
    A.draw_join(fig, atlas, J, out={('b', 0)})
    ax = fig.axes[0]
    kept = [c for c in ax.containers if c.get_label().startswith('S#')]
    assert len(kept) == 2
    for c, scan in zip(kept, (J.scan_a, J.scan_b)):
        want = P.SCAN_COLOURS[order.index(scan) % 8] if scan in order else None
        if want:
            assert to_hex(c.lines[0].get_color()) == to_hex(want)
        assert c.lines[0].get_marker() == 'o' and c.lines[0].get_markersize() == pytest.approx(V.MARKER_MS)
        assert c.lines[2][0].get_linewidth()[0] == pytest.approx(V.ERROR_LW) and not any(c.lines[1])
    ghosts = [ln for ln in ax.lines if ln.get_label() == A.GHOST_LABEL]
    assert len(ghosts) == 1 and ghosts[0].get_marker() == 'o' and ghosts[0].get_markerfacecolor() == 'none'
    assert ghosts[0].get_alpha() == A.GHOST_ALPHA
    fit = [ln for ln in ax.lines if ln.get_label().startswith('joint fit')]
    assert fit and fit[0].get_linewidth() == pytest.approx(V.FIT_LW)
    fig = Figure()
    ref = np.column_stack([atlas.qz, atlas.r, atlas.sigma])
    A.draw_patched(fig, atlas, ref, 0)
    ax = fig.axes[0]
    curves = [c for c in ax.containers if c.get_label().startswith('S#')]
    assert [c.get_label() for c in curves] == ['S# %s' % n for n in order]
    for c, n in zip(curves, order):
        assert to_hex(c.lines[0].get_color()) == to_hex(P.SCAN_COLOURS[order.index(n) % 8])
        assert c.lines[0].get_markersize() == pytest.approx(V.MARKER_MS)
    assert recorder.exceptions == []
