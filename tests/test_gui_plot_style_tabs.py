"""The Cuts, Plot, MCA integrated, Fit check, GIOXS and Compare plots drawn through the shared toolkit (#465 plan 4,
views.plot, batch 2): colours by order, the thin joining line, filled circles or the shape a curve had, thin cap-less
error bars, fit lines FIT_LW wide in the colours they had, reference lines REF_LW wide, legends through V.legend.
Drawing only: the numbers drawn are unchanged (the existing guards of each plot read them)."""
import numpy as np
import pytest
from matplotlib.colors import to_hex, to_rgb
from matplotlib.font_manager import FontProperties

import sweep
from views import plot as V

from test_gui_mca_fit_check import _check, xf_kb  # noqa: F401
from test_gui_mca_plots import xf  # noqa: F401

pytestmark = pytest.mark.gui


def _col(line):
    return to_hex(line.get_color())


def _is_toolkit_curve(c, colour, *, markers, joined):
    """A container drawn by V.points: its colour, marker, joining line, thin cap-less bars."""
    line = c.lines[0]
    assert to_hex(line.get_color()) == to_hex(colour)
    assert (line.get_marker() == 'o') is markers
    if joined:
        assert line.get_linestyle() == '-' and line.get_linewidth() == pytest.approx(V.LINE_LW)
    if markers:
        assert line.get_markersize() == pytest.approx(V.MARKER_MS)
    if c.lines[2]:
        assert c.lines[2][0].get_linewidth()[0] == pytest.approx(V.ERROR_LW)
        assert not any(c.lines[1])                                   # no caps


def _cut(w, qapp, frames, errorbars=True, summed=False):
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, frames)
    w.ui.cutErrorbarCheckBox.setChecked(errorbars)
    w.ui.gixSumCheckBox.setChecked(summed)
    w.ui.pilCutDirComboBox.setCurrentIndex(2)
    w.ui.pilIntRangeLineEdit.setText('90:110')
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    return w.ui.cutPlotMplWidget.canvas.ax


@pytest.mark.parametrize('errorbars', [True, False])
def test_cut_frames_are_markerless_curves_in_colour_order(loaded, qapp, recorder, errorbars):
    ax = _cut(loaded, qapp, [0, 1, 2], errorbars)
    assert len(ax.containers) == 3
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=False, joined=True)
        assert bool(c.lines[2]) is errorbars
    assert recorder.exceptions == []


@pytest.mark.parametrize('errorbars', [True, False])
def test_the_summed_cut_has_circles_joined_only_with_error_bars(loaded, qapp, recorder, errorbars):
    ax = _cut(loaded, qapp, [0, 1, 2], errorbars, summed=True)
    assert len(ax.containers) == 1
    c = ax.containers[0]
    _is_toolkit_curve(c, V.colour(0), markers=True, joined=errorbars)
    if not errorbars:
        assert c.lines[0].get_linestyle() in ('None', '', ' ')       # plain 'o', as before
    assert recorder.exceptions == []


def test_cut_legend_is_the_toolkits(loaded, qapp, recorder):
    w = loaded
    w.ui.cutLegendCheckBox.setChecked(True)
    w.ui.cutLegendLocComboBox.setCurrentIndex(1)
    ax = _cut(w, qapp, [0, 1])
    leg = ax.get_legend()
    assert leg is not None and not leg.get_frame_on() and leg._loc == 2
    assert [t.get_text() for t in leg.get_texts()] == [c.get_label() for c in ax.containers]
    assert recorder.exceptions == []


def test_cut_fits_pair_with_their_curve_and_peaks_are_reference_lines(loaded, qapp, recorder):
    w = loaded
    _cut(w, qapp, [0, 1])
    w.fitCuts()
    qapp.processEvents()
    fits = [l for l in w.cutFitArtists if l.get_linestyle() == '--']
    guides = [l for l in w.cutFitArtists if l.get_linestyle() == ':']
    assert fits and guides
    for l in fits:
        assert l.get_linewidth() == pytest.approx(V.FIT_LW)
    for l in guides:
        assert l.get_linewidth() == pytest.approx(V.REF_LW)
    colours = {_col(l) for l in fits + guides}
    assert colours <= {V.colour(0), V.colour(1)} and V.colour(0) in colours     # each in its curve's colour
    assert recorder.exceptions == []


def test_gid_cut_is_a_blue_markerless_line_and_its_fit_black(window, qapp, recorder, tmp_path):
    from synthetic import gid_pinhole as gp
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=15, seed=3, level_scales=[1.0, 0.8],
                              header_dp=266.0, beam=gp.NX_BEAM)
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(n) for n in truth.scan_numbers()])
    sweep._select_images(w, qapp)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    for errorbars in (True, False):
        w.ui.cutErrorbarCheckBox.setChecked(errorbars)
        w.ui.pilCutDirComboBox.setCurrentIndex(0)
        w.ui.pilIntRangeLineEdit.setText('0.0:0.3')
        w.ui.pilLineAreaPushButton.click()
        qapp.processEvents()
        ax = w.ui.cutPlotMplWidget.canvas.ax
        assert len(ax.containers) == 1 and ax.containers[0].get_label() == 'GID Cut'
        _is_toolkit_curve(ax.containers[0], to_rgb('b'), markers=False, joined=True)
    w.fitCuts()
    fits = [l for l in w.cutFitArtists if l.get_linestyle() == '--']
    assert fits and all(_col(l) == '#000000' and l.get_linewidth() == pytest.approx(V.FIT_LW) for l in fits)
    assert recorder.exceptions == []


# ---- the Plot tab -------------------------------------------------------------------------------------------

def _plot_files(w, qapp, tmp_path, with_errors=True):
    files = []
    for n in range(2):
        f = tmp_path / ('curve%d.txt' % n)
        x = np.linspace(0.01, 0.1, 8)
        cols = [x, 1.0 / x + n, 0.1 * np.ones(8)] if with_errors else [x, 1.0 / x + n]
        np.savetxt(f, np.column_stack(cols))
        files.append(str(f))
    w.plotfiles = files
    w.updatePlotFile()
    for i in range(2):
        w.ui.plotFileListWidget.item(i).setSelected(True)
    qapp.processEvents()
    w.updateSelectedPlotFile()
    return w.ui.PlotMplWidget.canvas.ax


@pytest.mark.parametrize('style,markers,joined', [(0, True, False), (1, False, True), (2, True, True)])
def test_plot_tab_styles_keep_their_markers_and_take_the_toolkit_colours(window, qapp, recorder, tmp_path, style,
                                                                       markers, joined):
    w = window
    w.ui.onedStyComboBox.setCurrentIndex(style)
    ax = _plot_files(w, qapp, tmp_path)
    assert len(ax.containers) == 2
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=markers, joined=joined)
    assert recorder.exceptions == []


def test_plot_tab_file_without_errors_is_a_markerless_line(window, qapp, recorder, tmp_path):
    w = window
    w.ui.onedStyComboBox.setCurrentIndex(0)
    ax = _plot_files(w, qapp, tmp_path, with_errors=False)
    assert len(ax.containers) == 2
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=False, joined=True)
    assert recorder.exceptions == []


def test_plot_tab_fit_lines_and_legend(window, qapp, recorder, tmp_path):
    w = window
    w.ui.onedStyComboBox.setCurrentIndex(2)
    w.ui.plotLegendCheckBox.setChecked(True)
    w.ui.plotLegendLocComboBox.setCurrentIndex(0)
    x = np.linspace(0.02, 0.09, 10)
    ax = _plot_files(w, qapp, tmp_path)
    w.peakfitdata, w.peakbgfitdata, w.fitplotstatus = np.column_stack([x, 1 / x]), np.column_stack([x, 0 * x + 5]), 1
    w.updatePlotPlot()
    red = [l for l in ax.lines if l.get_color() == 'r']
    green = [l for l in ax.lines if l.get_color() == 'g']
    assert len(red) == 1 and len(green) == 1
    assert red[0].get_linewidth() == pytest.approx(V.FIT_LW) and red[0].get_linestyle() == '-'
    assert green[0].get_linewidth() == pytest.approx(V.FIT_LW)
    leg = ax.get_legend()
    assert leg is not None and not leg.get_frame_on()
    assert recorder.exceptions == []


@pytest.mark.parametrize('style,markers,joined', [(0, True, False), (1, False, True), (2, True, True)])
def test_plot_tab_derivative_takes_the_toolkit(window, qapp, recorder, tmp_path, style, markers, joined):
    w = window
    _plot_files(w, qapp, tmp_path)
    w.ui.onedStyComboBox.setCurrentIndex(style)
    w.graPlotPlot()
    ax = w.ui.PlotMplWidget.canvas.ax
    assert len(ax.containers) == 2
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=markers, joined=joined)
    assert recorder.exceptions == []


# ---- the MCA integrated pane and the Fit check ----------------------------------------------------------------

def test_mca_integrals_keep_their_shapes_in_the_toolkits_colours(xf, qapp, recorder, monkeypatch):
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    n = len(w.mcaIntData)
    monkeypatch.setattr(w, 'mcaPymcaAligned', lambda: [(1.0 + i, 0.1) for i in range(n)])
    w.updateMcaIntPlot()
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    labels = [c.get_label() for c in ax.containers]
    assert labels[0].startswith('#0') and len(ax.containers) == 3, labels
    for k, (c, shape, hollow) in enumerate(zip(ax.containers, 'os^', (False, True, True))):
        line = c.lines[0]
        assert line.get_marker() == shape and (line.get_markerfacecolor() == 'none') is hollow
        assert to_hex(line.get_color()) == V.colour(k)
        assert line.get_markersize() == pytest.approx(V.MARKER_MS)
        assert line.get_linestyle() == 'None'                          # no joining line, as before
        assert c.lines[2][0].get_linewidth()[0] == pytest.approx(V.ERROR_LW)
    leg = ax.get_legend()
    assert leg is not None and not leg.get_frame_on()
    assert recorder.exceptions == []


def test_mca_integrals_of_a_loaded_file_are_filled_circles_after_the_rest(xf, qapp, recorder, tmp_path):
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    f = tmp_path / 'int.txt'
    np.savetxt(f, np.column_stack([np.arange(5.0), np.arange(5.0) + 1, 0.1 * np.ones(5)]))
    w.mcafiles = [str(f)]
    w.selectedmcafiles_rows = [0]
    w.updateMcaIntPlot()
    cs = w.ui.mcaIntPlotMplWidget.canvas.ax.containers
    c = cs[-1]
    assert c.get_label() == '#1' and c.lines[0].get_marker() == 'o' and c.lines[0].get_markerfacecolor() != 'none'
    assert to_hex(c.lines[0].get_color()) == V.colour(len(cs) - 1)
    assert recorder.exceptions == []


def test_fit_check_panels_are_toolkit_drawn(xf_kb, qapp, recorder):
    w = xf_kb
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])     # the Fit check
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPartnerWait()                  # #743: the partner areas come from a worker; (d) is drawn once they are taken
    ax = _check(w)['axes']
    # (a) the sum: a markerless data line; each marker a REF_LW dotted line
    (s,) = ax['a'].containers
    _is_toolkit_curve(s, to_rgb('0.2'), markers=False, joined=True)
    marks = [l for l in ax['a'].lines if l.get_linestyle() == ':']
    assert len(marks) == 5 and all(l.get_linewidth() == pytest.approx(V.REF_LW) for l in marks)
    # (b) the data and the pulls share colour 0; the fit and the background are FIT_LW wide
    (d,) = ax['b'].containers
    _is_toolkit_curve(d, V.colour(0), markers=True, joined=False)
    fitted = [l for l in ax['b'].lines if str(l.get_label()).startswith('fit') or l.get_label() == 'background']
    assert len(fitted) == 2 and all(l.get_linewidth() == pytest.approx(V.FIT_LW) for l in fitted)
    pulls = list(ax['pulls'].containers)
    assert pulls and all(to_hex(c.lines[0].get_color()) == V.colour(0) for c in pulls)
    zero = [l for l in ax['pulls'].lines if len(l.get_xdata()) == 2 and l.get_ydata()[0] == 0.0]
    assert zero and zero[0].get_linewidth() == pytest.approx(V.REF_LW)
    # (c) the result: the reader's fit by pass colour, XeRay's x and the side-band +, in their pass's colour
    cs = ax['c'].containers
    assert to_hex(cs[0].lines[0].get_color()) == V.colour(0) and cs[0].lines[0].get_marker() == 'o'
    assert {'x', '+'} <= {c.lines[0].get_marker() for c in cs}
    for c in cs:
        assert to_hex(c.lines[0].get_color()) == V.colour(0)             # one pass
    # (d) the ratio, one pass
    assert to_hex(ax['d'].containers[0].lines[0].get_color()) == V.colour(0)
    # the legends keep their small type and no frame
    for name in 'abcd':
        leg = ax[name].get_legend()
        if leg is not None:
            assert not leg.get_frame_on()
            assert all(t.get_fontsize() == pytest.approx(FontProperties(size='x-small').get_size_in_points())
                       for t in leg.get_texts())
    assert recorder.exceptions == []


# ---- GIOXS ----------------------------------------------------------------------------------------------------

def test_gioxs_groups_and_background_are_toolkit_curves(loaded, qapp, recorder, dataset):
    import test_gui_gioxs as g
    w = loaded
    g._with_background(w, qapp, dataset)
    g._gioxs(w, qapp, [0, 2], 1)
    ax = w.uipdgioxs.plotWidget.canvas.ax
    assert len(ax.containers) == 3                                         # two groups and the background
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=True, joined=True)
    assert ax.containers[-1].get_label() == 'background'
    assert ax.get_yscale() == 'log' and ax.get_legend() is not None and not ax.get_legend().get_frame_on()
    assert recorder.exceptions == []


# ---- Compare --------------------------------------------------------------------------------------------------

def test_compare_curves_and_their_ratios_share_a_colour(loaded, qapp, dataset, recorder):
    import test_gui_compare as g
    w = loaded
    w.prefs['auto_save'] = True
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    g._patch(w, qapp)
    qapp.processEvents()
    g._patch(w, qapp, drop='0')
    qapp.processEvents()
    tab = g._show(w, qapp)
    assert len(tab.shown()) == 2 and len(tab.axes) == 2
    ax, rax = tab.axes
    assert len(ax.containers) == 2
    for k, c in enumerate(ax.containers):
        _is_toolkit_curve(c, V.colour(k), markers=True, joined=True)
    assert ax.get_legend() is not None and not ax.get_legend().get_frame_on()
    (r,) = rax.containers
    _is_toolkit_curve(r, V.colour(1), markers=True, joined=True)
    ones = [l for l in rax.lines if len(l.get_xdata()) == 2 and l.get_ydata()[0] == 1.0]
    assert ones and ones[0].get_linewidth() == pytest.approx(V.REF_LW)
    assert recorder.exceptions == []
