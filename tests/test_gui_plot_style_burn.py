"""The burn plots drawn through the shared toolkit (#465 plan 4, batch 2, task 8): colours that mean something kept
(by quantity: lss_core.burn.COLOURS, by model: burncompare.MODEL_COLOURS), widths by role (data points toolkit-sized,
error bars ERROR_LW, model lines FIT_LW with the best one thicker than the others, the change time and the thresholds
REF_LW), the legacy reflectivity and GID burns' red dashed fit at FIT_LW. Drawing only: line counts and orders that
the other burn tests read are unchanged (they still pass)."""
import matplotlib.colors as mcolors
import matplotlib.lines as mlines
import numpy as np
import pytest
from matplotlib.figure import Figure

import burncompare
import burnview
import sweep
import synth
from lss_core import burn as burnmod
from lss_core import plotstyle as S
from test_burn import _open_burn_dialog, _plotted
from test_gui_burn_dose import _open as _open_refs, _two_burns
from test_gui_gid_burn_tabs import _open

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _weight_restored():
    yield
    S.set_weight(2.0)


@pytest.fixture
def gid(window, qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_GID_AUTO_BURN', '1')
    _open(window, qapp, tmp_path)
    for _ in range(5):
        qapp.processEvents()
    assert recorder.exceptions == []
    return window


def _bars(c):
    return c.lines[2][0]


def _same(a, b):
    return mcolors.same_color(a, b)


def _ls(ls):
    return mlines.Line2D([], [], ls=ls).get_linestyle()


def _models(ax):
    return [l for l in ax.lines if len(l.get_xdata()) == 300]


def test_trend_panels_keep_their_quantity_colours_and_take_the_toolkit_widths(gid):
    res = gid.burnResult
    fig = gid.uipdburn.burnTrendPlotWidget.canvas.fig
    panels = [a for a in fig.axes if a.containers]
    assert len(panels) == len(res.trends) >= 2
    for ax, q in zip(panels, res.trends):
        col = burnmod.COLOURS[q]
        c = ax.containers[0]
        assert _same(c.lines[0].get_color(), col)
        assert c.lines[0].get_markersize() == pytest.approx(S.MARKER_MS)
        assert c.lines[0].get_markeredgewidth() == pytest.approx(S.MARKER_MEW)
        assert c.lines[0].get_marker() == 'o' and c.lines[0].get_linestyle() == 'None'
        assert _bars(c).get_linewidth()[0] == pytest.approx(S.ERROR_LW)
        assert _bars(c).get_colors()[0][3] == pytest.approx(S.ERROR_ALPHA)
        assert not any(c.lines[1])                                              # no caps
        cmp_ = res.trends[q]
        best = cmp_.chosen or cmp_.best
        ok = [m for m, f in cmp_.fits.items() if f.ok]
        lines = _models(ax)
        assert len(lines) == len(ok) and best in ok
        for m in ok:
            ln = next(l for l in lines if l.get_linestyle() == _ls(burnmod.STYLES[m]))
            assert _same(ln.get_color(), col)
            # the best model FIT_LW and opaque, the others thinner (0.6 FIT_LW) and faint: the contrast is information
            if m == best:
                assert ln.get_linewidth() == pytest.approx(S.FIT_LW) and ln.get_alpha() == 1.0
            else:
                assert ln.get_linewidth() == pytest.approx(0.6 * S.FIT_LW) and ln.get_alpha() == pytest.approx(0.45)


def test_the_thresholds_and_the_change_time_are_reference_lines(gid):
    res = gid.burnResult
    fig = gid.uipdburn.burnTrendPlotWidget.canvas.fig
    panels = [a for a in fig.axes if a.containers]
    seen_h = seen_v = 0
    for ax, q in zip(panels, res.trends):
        for ln in ax.lines:
            xs, ys = np.asarray(ln.get_xdata()), np.asarray(ln.get_ydata())
            if len(xs) == 2 and xs[0] == xs[1] and _same(ln.get_color(), burnmod.COLOURS[q]):
                assert ln.get_linewidth() == pytest.approx(S.REF_LW)
                seen_v += 1
            if len(ys) == 2 and ys[0] == ys[1] and _same(ln.get_color(), '0.6'):
                assert ln.get_linewidth() == pytest.approx(S.REF_LW)
                seen_h += 1
    assert seen_h == 2 * len(panels)                              # two thresholds on every panel's normalised axis
    ch = [res.trends[q].change for q in res.trends]
    assert seen_v == sum(1 for c in ch if c is not None and np.isfinite(c.confident) and c.confident <= res.span())


def test_the_legend_handles_are_fit_wide(gid):
    fig = gid.uipdburn.burnTrendPlotWidget.canvas.fig
    leg = next(a for a in fig.axes if a.get_legend() is not None).get_legend()
    assert leg.get_lines() and all(l.get_linewidth() == pytest.approx(S.FIT_LW) for l in leg.get_lines())


def test_the_burn_plot_follows_the_line_weight(gid):
    res = gid.burnResult
    S.set_weight(3.0)
    axes = burnmod.plot(res, Figure(), residuals=True)
    c = axes[0].containers[0]
    assert _bars(c).get_linewidth()[0] == pytest.approx(0.8 * 3.0)
    assert c.lines[0].get_markeredgewidth() == pytest.approx(0.4 * 3.0)
    best = [l for l in _models(axes[0]) if l.get_alpha() == 1.0]
    assert best and best[0].get_linewidth() == pytest.approx(3.0)


def test_the_first_frame_ring_keeps_its_size_and_scales_its_edge(gid):
    res = gid.burnResult
    q = next(iter(res.trends))
    res.first_frame = dict(res.first_frame or {}, **{q: True})
    axes = burnmod.plot(res, Figure())
    ring = [l for l in axes[0].lines if l.get_markerfacecolor() == 'none' and l.get_markersize() == 9]
    assert ring and ring[0].get_markeredgewidth() == pytest.approx(2 * S.MARKER_MEW)


def test_compare_page_keeps_model_colours_and_marks_the_used_model_thicker(gid):
    page = gid.uipdburn.burnComparePage
    fig = page.plotWidget.canvas.figure
    res = gid.burnResult
    qs = page.quantities(res)
    assert qs
    for k, q in enumerate(qs):
        ax = fig.axes[2 * k]
        c = ax.containers[0]
        assert _same(c.lines[0].get_color(), '0.15')
        assert c.lines[0].get_markersize() == pytest.approx(S.MARKER_MS)
        assert _bars(c).get_linewidth()[0] == pytest.approx(S.ERROR_LW)
        used = res.trends[q].chosen or res.trends[q].best
        by = {}
        for l in _models(ax):
            for m, col in burncompare.MODEL_COLOURS.items():
                if _same(l.get_color(), col):
                    by[m] = l
        assert used in by
        for m, l in by.items():
            want = S.FIT_LW if m == used else 0.6 * S.FIT_LW
            assert l.get_linewidth() == pytest.approx(want)
        rax = fig.axes[2 * k + 1]
        zero = next(l for l in rax.lines if _same(l.get_color(), '0.5') and l.get_linestyle() == '-')
        assert zero.get_linewidth() == pytest.approx(S.REF_LW)
        for l in rax.lines:
            if l.get_marker() == 'o':
                assert l.get_markersize() == pytest.approx(S.MARKER_MS)
                assert l.get_linewidth() == pytest.approx(S.LINE_LW)
    handles = fig.legends[0].get_lines()
    models = [h for h in handles if h.get_marker() == 'o']
    assert models and all(h.get_linewidth() == pytest.approx(S.FIT_LW) for h in models)
    assert all(h.get_markersize() == pytest.approx(S.MARKER_MS) for h in models)
    assert [h for h in handles if h.get_marker() != 'o'][0].get_linewidth() == pytest.approx(S.REF_LW)


def test_frame_fit_points_and_curves_take_the_toolkit(gid):
    page = gid.uipdburn.burnFramesPage
    page.slider.setValue(page.slider.maximum())
    ax = page.plot.canvas.fig.axes[0]
    cut = ax.containers[0]
    assert cut.get_label() == 'line cut' and _same(cut.lines[0].get_color(), '0.25')
    assert cut.lines[0].get_markersize() == pytest.approx(S.MARKER_MS)
    assert _bars(cut).get_linewidth()[0] == pytest.approx(S.ERROR_LW)
    by = {l.get_label(): l for l in ax.lines}
    assert by['fit'].get_linewidth() == pytest.approx(S.FIT_LW) and _same(by['fit'].get_color(), '#d62728')
    comps = [n for n in ('peak', 'shoulder', 'background') if n in by]
    assert comps
    for name in comps:                                      # a component, thinner than the total
        assert by[name].get_linewidth() == pytest.approx(0.6 * S.FIT_LW)


def test_live_trends_points_and_best_model(window, qapp, recorder, tmp_path, monkeypatch):
    got = {'points': [], 'trend': []}          # read as drawn: the final plot clears the live figure afterwards
    real_points, real_trend = burnview.LiveTrends.points, burnview.LiveTrends.trend

    def points(self, v):
        real_points(self, v)
        for q, ax in self.axes.items():
            if ax.containers:
                c = ax.containers[-1]
                got['points'].append((q, c.lines[0].get_markersize(), c.lines[0].get_color(),
                                      _bars(c).get_linewidth()[0]))

    def trend(self, q, comparison):
        n = len(self.axes[q].lines)
        real_trend(self, q, comparison)
        if len(self.axes[q].lines) > n:
            ln = self.axes[q].lines[-1]
            got['trend'].append((q, ln.get_linewidth(), ln.get_color()))

    monkeypatch.setattr(burnview.LiveTrends, 'points', points)
    monkeypatch.setattr(burnview.LiveTrends, 'trend', trend)
    monkeypatch.setenv('LSS_READER_GID_AUTO_BURN', '1')
    _open(window, qapp, tmp_path)
    for _ in range(5):
        qapp.processEvents()
    assert got['points'] and got['trend']
    for q, ms, col, elw in got['points']:
        assert ms == pytest.approx(S.MARKER_MS) and _same(col, burnmod.COLOURS[q])
        assert elw == pytest.approx(S.ERROR_LW)
    for q, lw, col in got['trend']:
        assert lw == pytest.approx(S.FIT_LW) and _same(col, burnmod.COLOURS[q])
    assert recorder.exceptions == []


def test_the_verdict_plot_draws_each_burn_in_a_toolkit_colour(window, qapp, recorder, tmp_path):
    from views import plot as V
    d = _open_refs(window, qapp, _two_burns(tmp_path / 'b', 1.0), tmp_path, [0, 1])
    axes = d.burnVerdictPlotWidget.canvas.fig.axes
    assert len(axes) == 2 and all(len(a.lines) == 2 for a in axes)
    for ax in axes:
        for k, l in enumerate(ax.lines):
            assert _same(l.get_color(), V.colour(k))
            assert l.get_linewidth() == pytest.approx(S.LINE_LW) and l.get_markersize() == pytest.approx(S.MARKER_MS)
            assert l.get_marker() == 'o' and l.get_linestyle() == '-'
    assert [t.get_text() for t in axes[0].get_legend().get_texts()] == ['S# 1', 'S# 2']
    assert recorder.exceptions == []


def test_the_legacy_reflectivity_burn_is_toolkit_sized_with_a_red_dashed_fit(window, qapp, recorder, tmp_path):
    window.openSpecFile(fname=synth.make_burn_dataset(tmp_path / 'burn'))
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    d = _open_burn_dialog(window, qapp)
    d.refPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    ax = d.plotWidget.canvas.ax
    c = ax.containers[0]
    assert c.lines[0].get_markersize() == pytest.approx(S.MARKER_MS)
    assert c.lines[0].get_linewidth() == pytest.approx(S.LINE_LW)
    assert _bars(c).get_linewidth()[0] == pytest.approx(S.ERROR_LW) and not any(c.lines[1])
    assert _plotted(d)[3] is not None
    line = next(l for l in ax.lines if l.get_linestyle() == '--')
    assert _same(line.get_color(), 'r') and line.get_linewidth() == pytest.approx(S.FIT_LW)
    assert ax.get_legend().get_texts()[0].get_text().startswith('$\\tau$')


def test_the_legacy_gid_burn_is_toolkit_sized_with_a_red_dashed_fit(window, qapp, recorder, tmp_path):
    w = window
    w.openSpecFile(fname=synth.make_gid_burn_dataset(tmp_path / 'gb', seed=3))
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    d = _open_burn_dialog(w, qapp)
    lam, dth = w.pilSelected_Wavelength[0], w.pilSelected_Dth[0]
    q = 4.0 * np.pi * np.sin(dth / 2.0) / lam
    d.rangeLineEdit.setText('%.4f:%.4f' % (0.9 * q, 1.1 * q))
    i = d.gidComboBox.findText('Intensity')
    d.gidComboBox.setCurrentIndex(i)
    d.gidComboBox.activated.emit(i)
    qapp.processEvents()
    assert recorder.exceptions == []
    ax = d.plotWidget.canvas.ax
    c = ax.containers[0]
    assert c.lines[0].get_markersize() == pytest.approx(S.MARKER_MS)
    assert c.lines[0].get_linewidth() == pytest.approx(S.LINE_LW)
    assert _bars(c).get_linewidth()[0] == pytest.approx(S.ERROR_LW)
    line = next(l for l in ax.lines if l.get_linestyle() == '--')
    assert _same(line.get_color(), 'r') and line.get_linewidth() == pytest.approx(S.FIT_LW)
