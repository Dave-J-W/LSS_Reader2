"""Dynamics, the Error window, the GID profiles, the GID tab's burn cuts and the ROI close-up profiles drawn through the
shared toolkit (#465 plan 4, views.plot, batch 2): colours that mean something kept (time, peak and method,
contribution, first and last), widths by role (LINE_LW, ERROR_LW, FIT_LW, EMPHASIS_LW, REF_LW), markerless curves
still markerless. Drawing only: the numbers drawn are unchanged (the existing guards of each plot read them)."""
import types

import matplotlib
import numpy as np
import pytest
from matplotlib.colors import to_hex, to_rgba
from matplotlib.figure import Figure

import burnview
import errorwindow
import mplwidget
import sweep
from synthetic import dynamics as sd
from views import gid_result
from views import plot as V

from test_gui_dynamics import _open, _run
from test_gui_roi_panel import _all_of
from test_views_gid_result import _data, view  # noqa: F401

pytestmark = pytest.mark.gui


def _bars_ok(c):
    """A toolkit container's bars: ERROR_LW wide, no caps, the colour a little transparent."""
    assert c.lines[2][0].get_linewidth()[0] == pytest.approx(V.ERROR_LW)
    assert not any(c.lines[1])
    assert c.lines[2][0].get_colors()[0][3] == pytest.approx(V.ERROR_ALPHA)


# ---- mplwidget.errorbars: the width arguments, and the picture unchanged without them
def test_errorbars_without_arguments_draws_as_before(qapp):
    ax = Figure().subplots()
    line, bars = mplwidget.errorbars(ax, [1, 2, 3], [4.0, 5, 6], 0.5)
    assert line.get_linewidth() == pytest.approx(matplotlib.rcParams['lines.linewidth'])
    assert bars.get_linewidth() == pytest.approx(line.get_linewidth()) and bars.get_alpha() is None
    assert line.get_markersize() == pytest.approx(matplotlib.rcParams['lines.markersize'])


def test_errorbars_takes_widths_and_keeps_its_one_line_structure(qapp):
    ax = Figure().subplots()
    line, bars = mplwidget.errorbars(ax, [1, 2, 3], [4.0, 5, 6], 0.5, lw=1.2, elw=1.6, ealpha=0.75, ms=3.4, mew=0.8)
    assert len(ax.lines) == 2 and ax.lines[0] is line and ax.lines[1] is bars
    assert line.get_linewidth() == pytest.approx(1.2) and bars.get_linewidth() == pytest.approx(1.6)
    assert bars.get_alpha() == pytest.approx(0.75)
    assert line.get_markersize() == pytest.approx(3.4) and line.get_markeredgewidth() == pytest.approx(0.8)


# ---- Dynamics
def test_dynamics_cuts_keep_time_colours_and_take_the_data_width(window, qapp, recorder, tmp_path):
    spec, truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    res = w.dynamicsResult
    ax = tab.cutsWidget.canvas.ax
    assert len(ax.lines) == 5
    t = np.asarray(res.t_gid, float)
    cmap = matplotlib.colormaps['viridis']
    for line, k in zip(ax.lines, tab.selected_frames()):
        assert to_hex(line.get_color()) == to_hex(cmap(0.9 * (t[k] - t.min()) / (t.max() - t.min())))   # time
        assert line.get_linewidth() == pytest.approx(V.LINE_LW) and line.get_marker() in ('None', '', None)
    leg = ax.get_legend()
    assert leg is not None and not leg.get_frame_on()
    assert all(tx.get_fontsize() == pytest.approx(FontSize('small')) for tx in leg.get_texts())
    assert recorder.exceptions == []


def FontSize(name):
    from matplotlib.font_manager import FontProperties
    return FontProperties(size=name).get_size_in_points()


def test_dynamics_panels_keep_peak_colours_and_method_shapes_in_toolkit_widths(window, qapp, recorder, tmp_path):
    spec, truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    axes = tab.plotWidget.canvas.figure.axes
    area, bars = axes[1].lines[0], axes[1].lines[1]
    assert to_hex(area.get_color()) == to_hex('C0') and to_hex(bars.get_color()) == to_hex('C0')   # the peak's colour
    assert area.get_marker() == 'o' and area.get_markersize() == pytest.approx(V.MARKER_MS)
    assert area.get_linewidth() == pytest.approx(V.LINE_LW)
    assert bars.get_linewidth() == pytest.approx(V.ERROR_LW) and bars.get_alpha() == pytest.approx(V.ERROR_ALPHA)
    height = axes[5].lines[0]                                        # the hollow square keeps its size
    assert height.get_marker() == 's' and height.get_markerfacecolor() == 'none'
    assert height.get_markersize() == pytest.approx(6.0) and height.get_linewidth() == pytest.approx(V.LINE_LW)
    for k in (2, 3):
        assert axes[k].lines[0].get_markersize() == pytest.approx(V.MARKER_MS)
    line = axes[4].lines[0]                                          # the reader's line: a filled square
    assert line.get_marker() == 's' and line.get_markersize() == pytest.approx(V.MARKER_MS)
    assert line.get_linewidth() == pytest.approx(V.LINE_LW)
    assert axes[4].lines[1].get_linewidth() == pytest.approx(V.ERROR_LW)
    leg = axes[2].get_legend()
    assert leg is not None and not leg.get_frame_on()
    assert recorder.exceptions == []


def test_dynamics_panels_follow_the_line_weight(window, qapp, recorder, tmp_path):
    spec, truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    before = V.weight()
    try:
        V.set_weight(3.0)
        tab.redraw()
        qapp.processEvents()
        axes = tab.plotWidget.canvas.figure.axes
        assert axes[1].lines[0].get_linewidth() == pytest.approx(0.6 * 3.0)
        assert axes[1].lines[1].get_linewidth() == pytest.approx(0.8 * 3.0)
        assert tab.cutsWidget.canvas.ax.lines[0].get_linewidth() == pytest.approx(0.6 * 3.0)
    finally:
        V.set_weight(before)


# ---- the Error window
def _gid_page_parts():
    from lss_core import error_budget as eb
    x = np.linspace(2.0, 30.0, 80)
    I = 1e4 * np.exp(-x / 15.0) + 50.0
    h = dict(x=x, sum=I, total=0.05 * I, counting=0.03 * I, level_joins=0.04 * I, level_joins_quadrature=0.03 * I)
    return eb, types.SimpleNamespace(h=h), types.SimpleNamespace()


def test_the_gid_error_page_keeps_contribution_colours_with_emphasised_total(qapp, recorder):
    eb, b, res = _gid_page_parts()
    page = types.SimpleNamespace(partsWidget=mplwidget.MplWidget())
    errorwindow.GidPage.draw_parts(page, b, res, 'synthetic')
    ax0, ax, ax2 = page.partsWidget.canvas.figure.axes[:3]
    integral = ax0.lines[0]
    assert integral.get_linewidth() == pytest.approx(V.LINE_LW) and integral.get_marker() in ('None', '', None)
    by = {l.get_label(): l for l in ax.lines}
    for k in ('counting', 'level_joins'):
        line = next(l for lab, l in by.items() if lab.startswith(eb.GID_LABELS[k]))
        assert to_hex(line.get_color()) == to_hex(errorwindow.GID_STYLE[k]['colour'])        # the contribution
        assert line.get_linewidth() == pytest.approx(V.FIT_LW) and line.get_markersize() == pytest.approx(V.MARKER_MS)
    quad = next(l for lab, l in by.items() if lab.startswith('Qz-level joins in quadrature'))
    assert quad.get_linewidth() == pytest.approx(V.FIT_LW) and quad.get_linestyle() == ':'
    assert by['total error bar'].get_linewidth() == pytest.approx(V.EMPHASIS_LW)
    assert V.EMPHASIS_LW > V.FIT_LW and ax.get_yscale() == 'log'
    for a in (ax0, ax):
        leg = a.get_legend()
        assert leg is not None and not leg.get_frame_on()
        assert all(t.get_fontsize() == pytest.approx(FontSize('small')) for t in leg.get_texts())
    assert recorder.exceptions == []


@pytest.mark.skipif(not __import__('os').path.exists(errorwindow.NX), reason='NX_school data not present')
def test_the_reflectivity_error_page_keeps_contribution_styles_with_emphasised_total(window, qapp, recorder):
    from lss_core import error_budget as eb
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    ax = page.partsWidget.canvas.figure.axes[0]
    by = {l.get_label(): l for l in ax.lines}
    assert by['total error bar'].get_linewidth() == pytest.approx(V.EMPHASIS_LW)
    assert by['the _ref.txt error column'].get_linewidth() == pytest.approx(V.FIT_LW)
    assert by['the _ref.txt error column'].get_linestyle() == '--'
    for n in eb.PARTS:
        if eb.LABELS[n] in by:
            line = by[eb.LABELS[n]]
            st = errorwindow.STYLE[n]
            assert to_hex(line.get_color()) == to_hex(st['colour'])               # the contribution
            assert line.get_marker() == st['marker'] and line.get_linestyle() == st['ls'] or st['ls'] != '-'
            assert line.get_linewidth() == pytest.approx(V.FIT_LW) and line.get_markersize() == pytest.approx(V.MARKER_MS)
    joins = [l for l in ax.lines if l.get_linestyle() == ':' and l.get_color() == '0.35']
    assert joins and all(l.get_linewidth() == pytest.approx(V.REF_LW) for l in joins)
    assert recorder.exceptions == []


def test_the_replicate_figure_draws_the_scans_as_toolkit_curves(qapp):
    fig = Figure()
    errorwindow.JoinMissPage.draw(fig)
    ax = fig.axes[0]
    first, moved = ax.containers[0], ax.containers[1]
    assert to_hex(first.lines[0].get_color()) == to_hex(errorwindow.STILL_COLOUR)
    assert to_hex(moved.lines[0].get_color()) == to_hex(errorwindow.MOVED_COLOUR)
    assert first.lines[0].get_markersize() == pytest.approx(5) and moved.lines[0].get_marker() == '^'   # white-edged: as before
    assert moved.lines[0].get_markersize() == pytest.approx(6)
    _bars_ok(first)
    _bars_ok(moved)


# ---- the GID profiles
@pytest.mark.parametrize('log', [False, True])
def test_the_gid_profiles_are_markerless_toolkit_curves_with_error_bars(view, qapp, log):
    data, h, v, vc = _data()
    view.set_profiles(h, v, vc, log, gid_result.labels_for('Q'))
    for ax in (view.qz.ax, view.qxy.ax):
        c = ax.containers[0]
        line = c.lines[0]
        assert to_hex(line.get_color()) == to_hex(V.colour(0)) and line.get_marker() in ('None', '', None)
        assert line.get_linewidth() == pytest.approx(V.LINE_LW)
        _bars_ok(c)
        assert len(ax.lines) == 1
    cuts = view.cuts.ax
    assert len(cuts.containers) == 4
    for k, c in enumerate(cuts.containers):
        assert to_hex(c.lines[0].get_color()) == to_hex(V.colour(k))
        assert c.lines[0].get_linewidth() == pytest.approx(V.LINE_LW) and c.lines[0].get_marker() in ('None', '')
        _bars_ok(c)
    seps = [l for l in cuts.lines if to_hex(l.get_color()) == to_hex('r')]
    assert len(seps) == 3
    assert all(l.get_linestyle() == '--' and l.get_linewidth() == pytest.approx(V.REF_LW) for l in seps)


def test_the_qz_profile_bars_run_across_and_stop_short_of_zero_on_a_log_axis(qapp):
    fig = Figure()
    ax = fig.subplots()
    gid_v = np.column_stack([np.linspace(0.0, 1.0, 5), [1.0, 2.0, 3.0, 4.0, 5.0], [0.5, 5.0, 0.5, 0.5, 0.5]])
    gid_result.draw_qz_profile(ax, gid_v, True, gid_result.labels_for('Q'))
    seg = ax.containers[0].lines[2][0].get_segments()
    x1 = [s[0][0] for s in seg]
    assert min(x1) > 0                                              # the 5.0 bar on the point 2.0 stops short of zero
    assert all(s[0][1] == s[1][1] for s in seg)                     # horizontal bars


# ---- the burn cuts (first and last)
def test_the_burn_cuts_keep_first_and_last_colours_in_toolkit_widths(qapp):
    fig = Figure()
    ax = fig.subplots()
    p = np.column_stack([np.linspace(0, 1, 20), np.linspace(10, 20, 20), np.full(20, 1.0)])
    profiles = [p, p * 2]
    reference = dict(x=np.linspace(0, 1, 20), window=(0.2, 0.6))
    details = [dict(chi2_dof=1.2), dict(chi2_dof=1.5)]
    orig = burnview.burnmod.frame_model
    burnview.burnmod.frame_model = lambda ref, det, xx: np.interp(xx, p[:, 0], p[:, 1])
    try:
        burnview.draw_first_last(ax, profiles, reference, details, ['first', 'last'], 'cuts', fontsize=9)
    finally:
        burnview.burnmod.frame_model = orig
    assert len(ax.containers) == 2
    for c, (col, fit) in zip(ax.containers, burnview.FIRST_LAST_COLOURS):
        line = c.lines[0]
        assert to_hex(line.get_color()) == to_hex(col) and line.get_marker() == 'o'          # first or last
        assert line.get_markersize() == pytest.approx(V.MARKER_MS) and line.get_linestyle() in ('None', '', ' ')
        _bars_ok(c)
    fits = [l for l in ax.lines if l.get_label().startswith('fit')]
    assert [to_hex(l.get_color()) for l in fits] == [to_hex(f) for _c, f in burnview.FIRST_LAST_COLOURS]
    assert all(l.get_linewidth() == pytest.approx(V.FIT_LW) and l.get_zorder() == 4 for l in fits)
    leg = ax.get_legend()
    assert leg is not None and not leg.get_frame_on() and leg._loc == 1
    assert all(t.get_fontsize() == pytest.approx(0.8 * 9) for t in leg.get_texts())


# ---- the ROI close-up profiles
def test_the_roi_profiles_are_black_markerless_steps_with_a_reference_level(loaded, qapp, recorder):
    w = loaded
    _all_of(w, qapp, [0])
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    art = w.refRoi.art
    for key in ('col', 'row'):
        line = art['lines'][key]
        assert to_hex(line.get_color()) == to_hex('k') and line.get_drawstyle() == 'steps-mid'
        assert line.get_linewidth() == pytest.approx(V.LINE_LW) and line.get_marker() in ('None', '', None)
        lev = art['levels'][key]
        assert lev.get_linestyle() == ':' and lev.get_linewidth() == pytest.approx(V.REF_LW)
    assert recorder.exceptions == []
