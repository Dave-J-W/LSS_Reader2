"""The MCA spectra panel (views.spectra, #475): what the matplotlib canvas drew, drawn by pyqtgraph. The references
are made by matplotlib itself (mplwidget.errorbars, autoscale(tight=True)), not by the panel's code."""
import time

import numpy as np
import pytest
from PyQt5 import QtWidgets      # PyQt5 before pyqtgraph (skill)
import pyqtgraph as pg
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import colors as mcolors

import mplwidget
import spectrapix as sx
from views import spectra as S

pytestmark = pytest.mark.gui
RANGES = (5600.0, 7200.0, 400.0)


@pytest.fixture
def panel(qapp):
    p = S.SpectraPanel(name='testSpectra', plot_key='testPlot')
    w = sx.host(qapp, p)
    yield p
    w.close()
    w.deleteLater()


def _fit():
    return dict(x=np.linspace(7000.0, 9000.0, 300), y=np.full(300, 50.0), colour='k', style='--', width=1.6,
                name="reader's fit", legend=True, z=2.5, key=(0, 'reader'))


def _mpl(sp, fits, ranges, logx=False, logy=False):
    """matplotlib's picture of the same: the colours of the data lines and the limits of autoscale(tight=True)."""
    fig = Figure()
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    lines = [mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='o-', label=s['label'])[0] for s in sp]
    if ranges:
        ax.vlines(x=list(ranges[:2]), ymin=0, ymax=ranges[2], color='k')
    for f in fits:
        ax.plot(f['x'], f['y'], '--')
    if logx:
        ax.set_xscale('log')
    if logy:
        ax.set_yscale('log')
    ax.autoscale(tight=True)
    return [mcolors.to_hex(l.get_color()) for l in lines], (ax.get_xlim(), ax.get_ylim())


def test_colours_widths_and_paths_are_the_canvas_s(panel, recorder):
    for n in (3, 12, S.DETAIL_MAX + 1, S.WIDE_MAX + 1):
        sp = sx.spectra(n, channels=256)
        panel.show_plot(dict(spectra=sp))
        st = panel.state()
        colours, _ = _mpl(sp, [], None)
        assert [s['colour'] for s in st['spectra']] == colours            # C(k % 10), as matplotlib's cycle
        detail = n <= S.DETAIL_MAX
        assert {s['width'] for s in st['spectra']} == {S.SPECTRUM_PT if n <= S.WIDE_MAX else S.THIN_PT}   # 2 px, 1 px (#552)
        assert {s['marker'] for s in st['spectra']} == {'o' if detail else 'None'}
        bars = [i for i in sx.view_items(panel, pg.PlotCurveItem) if i.opts['connect'] == 'pairs']
        lines = [i for i in sx.view_items(panel, pg.PlotCurveItem) if i.opts['connect'] != 'pairs']
        assert len(bars) == len(lines) == n                               # one bar path and one data path each
        assert all(len(b.getData()[0]) == 2 * 256 for b in bars)
        assert len(sx.view_items(panel, pg.ScatterPlotItem)) == (n if detail else 0)
        assert all(b.zValue() < l.zValue() for b in bars for l in lines)  # every bar under every data line
    assert recorder.exceptions == []


@pytest.mark.parametrize('logx,logy', [(False, False), (False, True), (True, True)])
def test_a_new_drawing_shows_what_tight_autoscale_showed(panel, recorder, logx, logy):
    sp = sx.spectra(3, channels=512)
    fits = [_fit()]
    panel.show_plot(dict(spectra=sp, fits=fits, ranges=RANGES, logx=logx, logy=logy))
    _c, (mx, my) = _mpl(sp, fits, RANGES, logx, logy)
    (x0, x1), (y0, y1) = panel.state()['view']
    assert (x0, x1) == pytest.approx(mx, rel=1e-9) and (y0, y1) == pytest.approx(my, rel=1e-9)
    assert recorder.exceptions == []


def test_a_view_of_no_width_is_widened_as_matplotlib_widened_it():
    """MEASURED with matplotlib 3.11.2's autoscale(tight=True), #475 plan."""
    assert S.nonsingular((5.0, 5.0), False) == pytest.approx((4.75, 5.25))
    assert S.nonsingular((0.0, 0.0), False) == pytest.approx((-0.05, 0.05))
    assert S.nonsingular((3.0, 3.0), False) == pytest.approx((2.85, 3.15))
    assert S.nonsingular((5.0, 5.0), True) == pytest.approx((1.0, 10.0))
    assert S.nonsingular((1.0, 2.0), False) == (1.0, 2.0)


def test_zeros_on_a_log_axis_are_drawn_down_to_the_bottom(panel, recorder):
    """matplotlib clipped log10 of values <= 0 to -1000: an isolated channel between zeros is a spike from the bottom
    of the plot. The panel draws them FLOOR_DECADES below the smallest positive value, where no view can reach."""
    x = np.arange(40, dtype=float)
    y = np.zeros(40)
    y[[10, 20, 30]] = [5.0, 50.0, 500.0]
    e = np.sqrt(y)
    panel.show_plot(dict(spectra=[dict(x=x, y=y, e=e, label='spikes')], logy=True))
    st = panel.state()
    low = min(v[v > 0].min() for v in (y, y - e, y + e))
    assert st['floor'][1] == pytest.approx(np.log10(low) - S.FLOOR_DECADES)
    dx, dy = panel._drawn[0]
    assert np.all(dy[y == 0] == st['floor'][1]) and np.allclose(dy[y > 0], np.log10(y[y > 0]))
    colour = st['spectra'][0]['colour']
    bottom = np.log10(st['view'][1][0])
    for cx, v in ((10, 5.0), (20, 50.0)):
        assert sx.column(panel, cx, bottom, np.log10(v), colour) >= 0.95      # the whole column up to its value
    top = np.log10(50.0)
    for span in (1e-1, 1e-2, S.MIN_LOG_SPAN):                                 # down to the narrowest view
        panel.vb.setRange(xRange=(19.0, 21.0), yRange=(top - span, top), padding=0)
        assert sx.column(panel, 20, top - span, top, colour, reach=4) >= 0.95
    panel.vb.setRange(xRange=(19.0, 21.0), yRange=(1.69, 1.69 + 1e-6), padding=0)
    assert np.diff(panel.vb.viewRange()[1])[0] == pytest.approx(S.MIN_LOG_SPAN)
    panel.set_view_range(((0.0, 40.0), (1e-300, 1e4)))                        # zoomed out: the floor stays below
    assert np.log10(panel.view_range()[1][0]) == pytest.approx(st['floor'][1] + 1.0)
    panel.show_plot(dict(spectra=[dict(x=x, y=y, e=e, label='spikes')]))      # linear again: no floor, no limits
    assert panel.state()['floor'] == (None, None)
    assert panel.vb.state['limits']['yLimits'] == [-S.NO_LIMIT, S.NO_LIMIT]   # pyqtgraph's defaults back
    assert panel.vb.state['limits']['yRange'] == [None, None]
    assert recorder.exceptions == []


def test_the_legend_lists_each_spectrum_up_to_detail_max_then_collapses(panel, recorder):
    sp = sx.spectra(S.DETAIL_MAX, channels=64)
    panel.show_plot(dict(spectra=sp, fits=[_fit(), dict(_fit(), legend=False)], legend=True, legend_loc=2))
    leg = panel.state()['legend']
    assert leg['shown'] and leg['loc'] == 2 and not leg['collapsed']
    assert [e['label'] for e in leg['entries']] == [s['label'] for s in sp] + ["reader's fit"]
    assert len(panel._legend.items) == S.DETAIL_MAX + 1
    sp = sx.spectra(60, channels=64)
    panel.show_plot(dict(spectra=sp, legend=True))
    leg = panel.state()['legend']
    assert leg['collapsed'] and [e['label'] for e in leg['entries']] == [sp[0]['label'], '… 58 more', sp[-1]['label']]
    assert [s['label'] for s in panel.state()['spectra']] == [s['label'] for s in sp]     # every label kept
    panel.show_plot(dict(spectra=sp, legend=False))
    assert not panel.state()['legend']['shown'] and panel._legend is None
    for code in range(1, 11):                                                 # the combo's places, matplotlib's codes
        panel.show_plot(dict(spectra=sp[:2], legend=True, legend_loc=code))
        assert S.LEGEND_PLACES[panel.state()['legend']['loc']] in S._ANCHORS
    assert recorder.exceptions == []


def test_line_markers_never_move_the_view_and_crowded_labels_give_way(panel, qapp, recorder):
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp, legend=True))
    before = panel.state()
    marks = [dict(energy=8638.9, label='Zn Kα', kind='line', tip='Zn Kα 8.639 keV'),
             dict(energy=9572.0, label='Zn Kβ', kind='line', tip='Zn Kβ'),
             dict(energy=10000.0, label='elastic', kind='elastic', tip='elastic'),
             dict(energy=8260.0, label='elastic esc', kind='escape', tip='esc')]
    panel.set_markers(marks)
    qapp.processEvents()
    after = panel.state()
    assert after['view'] == before['view'] and after['legend'] == before['legend']
    assert [m['label'] for m in after['markers']] == [m['label'] for m in marks]
    assert len([i for i in panel.vb.childGroup.childItems() if getattr(i, '_lss_tip', None)]) == 2 * len(marks)
    panel.set_view_range(((0.0, 400000.0), before['view'][1]))
    shown = [m['label'] for m in panel.state()['markers'] if m['shown']]
    assert 'Zn Kα' in shown and len(shown) < len(marks)                       # element lines first; some hidden
    panel.set_view_range(((9400.0, 10100.0), before['view'][1]))
    shown = {m['label']: m['shown'] for m in panel.state()['markers']}
    assert shown == {'Zn Kα': False, 'Zn Kβ': True, 'elastic': True, 'elastic esc': False}   # out of view: hidden
    panel.show_all()
    y = np.mean(panel.vb.viewRange()[1])
    sx.move(panel, 8638.9, y)
    assert panel.tip_shown == 'Zn Kα 8.639 keV' and panel.readout.text().startswith('x = ')
    sx.move(panel, 8638.9, y, dx=60)
    assert panel.tip_shown == ''
    panel.set_markers([])
    assert panel.state()['markers'] == [] and not [i for i in panel.vb.childGroup.childItems()
                                                   if getattr(i, '_lss_tip', None)]
    assert recorder.exceptions == []


def test_the_residual_strip_comes_and_goes(panel, qapp, recorder):
    sp = sx.spectra(2)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum'))
    qapp.processEvents()
    h = panel.plot.geometry().height()
    r = np.random.default_rng(1).normal(size=30)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum', residuals=dict(x=np.linspace(6000, 7000, 30), r=r)))
    qapp.processEvents()
    assert panel.res.scene() is not None and panel.plot.geometry().height() < h
    assert np.array_equal(panel.res_points.getData()[1], r)
    assert np.array_equal(panel.state()['residuals']['r'], r)
    panel.show_plot(dict(spectra=sp, title='Fluorescence Spectrum'))
    qapp.processEvents()
    assert panel.res.scene() is None and panel.plot.geometry().height() == pytest.approx(h, abs=1)   # no gap left
    assert recorder.exceptions == []


def test_plot_options_reach_the_panel(panel, recorder):
    sp = sx.spectra(3, channels=1000)
    opts = dict(font=16, major=5, minor='on', direction='in', mirror='on', grid='major', ticknum='scientific',
                legend='shown', legend_loc='lower left', legend_frame='on', linewidth=2.5, titles='hidden',
                plots={'testPlot:0': dict(labels={'Intensity': 'Counts'}, xlim=[5000.0, 8000.0], ylim=None,
                                          curves=[dict(match='name', key=sp[0]['label'], linewidth=3.0,
                                                       color='tab:red', linestyle='--', marker='s')])})
    panel.plot_options = lambda: opts
    panel.show_plot(dict(spectra=sp, fits=[_fit()], title='Fluorescence Spectrum', xlabel='Energy (eV)',
                         ylabel='Intensity', grid=True), view='home')
    st = panel.state()
    assert st['texts'] == dict(title='', x='Energy (eV)', y='Counts') and st['font'] == 16.0
    first = st['spectra'][0]
    assert (first['width'], first['colour'], first['style'], first['marker']) == (3.0, '#d62728', '--', 's')
    assert {s['width'] for s in st['spectra'][1:]} == {2.5} and st['fits'][0]['width'] == 2.5
    assert st['view'][0] == (5000.0, 8000.0) and st['all'][0] != (5000.0, 8000.0)    # a fixed range at a new drawing
    assert st['legend']['shown'] and st['legend']['loc'] == 3 and st['legend']['frame']
    assert st['grid'] == dict(shown=True, minor=False, colour='r', style='--')
    left = panel.plot.getAxis('left')
    assert left.style['tickLength'] < 0 and left.nbins == 5 and left.ticknum == 'scientific'
    assert panel.plot.getAxis('top').isVisible() and panel.plot.getAxis('right').isVisible()
    assert st['frame'] == dict(box=True, mirror=True) and panel.plot.getAxis('top').style['tickLength'] < 0
    assert left.tickStrings([0.0, 5000.0, 10000.0], 1.0, 5000.0) == ['0.0e4', '0.5e4', '1.0e4']
    panel.show_all()
    assert panel.view_range()[0] == pytest.approx(st['all'][0])
    panel.home()
    assert panel.view_range()[0] == (5000.0, 8000.0)
    assert panel.curve_names() == [s['label'] for s in sp] + ["reader's fit"]
    assert panel.drawn_texts() == dict(title='Fluorescence Spectrum', x='Energy (eV)', y='Intensity')
    panel.plot_options = None
    panel.show_plot(dict(spectra=sp, title='T'), view='home')
    st = panel.state()
    assert st['texts']['title'] == 'T' and {s['width'] for s in st['spectra']} == {1.44}  # as drawn again
    assert panel.plot.getAxis('left').style['tickLength'] > 0 and st['frame'] == dict(box=True, mirror=False)
    top = panel.plot.getAxis('top')                      # #552: the box's side, drawn, with no ticks and no labels
    assert top.isVisible() and top.style['tickLength'] == 0 and not top.style['showValues']
    assert recorder.exceptions == []


def test_zoom_back_home_and_keep(panel, recorder):
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp, logy=True), view='home')
    seen = []
    panel.view_changed.connect(lambda r, how: seen.append(how))
    home = panel.view_range()
    assert not panel.back_button.isEnabled()
    panel.user_zoom(((6000.0, 6800.0), (1.0, 100.0)), 'box')
    zoom = panel.view_range()
    assert zoom[0] == pytest.approx((6000.0, 6800.0)) and zoom[1] == pytest.approx((1.0, 100.0))
    assert panel.back_button.isEnabled()
    panel.show_all()
    panel.back()
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(zoom))
    panel.home()
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(home))
    assert seen == ['box', 'all', 'back', 'home']
    panel.user_zoom(zoom, 'box')
    panel.show_plot(dict(spectra=sp, logy=True, legend=True), view='keep')     # the same scales: the view stays
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(zoom)) and panel.back_button.isEnabled()
    panel.show_plot(dict(spectra=sp, legend=True), view='keep')                # another scale: every point
    assert np.ravel(panel.view_range()) == pytest.approx(np.ravel(panel.state()["all"]))
    assert recorder.exceptions == []


def test_a_panel_behind_another_tab_draws_when_shown(qapp, recorder, monkeypatch):
    tabs = QtWidgets.QTabWidget()
    p = S.SpectraPanel()
    tabs.addTab(QtWidgets.QLabel('in front'), 'a')
    tabs.addTab(p, 'b')
    tabs.resize(800, 500)
    tabs.show()
    qapp.processEvents()
    calls = []
    real = S.SpectraPanel._apply
    monkeypatch.setattr(S.SpectraPanel, '_apply', lambda self: (calls.append(1), real(self)))
    p.show_plot(dict(spectra=sx.spectra(3)))
    p.set_markers([dict(energy=8000.0, label='a', kind='line', tip='a')])
    assert p._dirty and calls == [] and p._pool == []                         # nothing built while hidden
    tabs.setCurrentIndex(1)
    qapp.processEvents()
    assert not p._dirty and calls == [1] and len(p._pool) == 3 and len(p.state()['markers']) == 1
    monkeypatch.setattr(S, 'DEFER_HIDDEN', False)                             # LSS_READER_DRAW_HIDDEN=1
    tabs.setCurrentIndex(0)
    p.show_plot(dict(spectra=sx.spectra(2)))
    assert calls == [1, 1]
    tabs.close()
    tabs.deleteLater()
    assert recorder.exceptions == []


def test_a_view_set_while_the_drawing_waits_is_the_one_shown(qapp, recorder):
    """#475 review: Plot options redraw the spectra (show_plot(view='home')) and then give back the user's zoom
    (set_view_range). Behind another tab the drawing waits (#415), so the view it shows when the panel is shown is
    the newest one asked for, whichever came last. Line markers set while hidden never change the view."""
    tabs = QtWidgets.QTabWidget()
    p = S.SpectraPanel()
    tabs.addTab(QtWidgets.QLabel('in front'), 'a')
    tabs.addTab(p, 'b')
    tabs.resize(800, 500)
    tabs.show()
    tabs.setCurrentIndex(1)
    qapp.processEvents()
    sp = sx.spectra(3)
    p.show_plot(dict(spectra=sp))
    zoom = ((8500.0, 11000.0), (20.0, 150.0))
    p.user_zoom(zoom)

    def behind(then):
        tabs.setCurrentIndex(0)
        qapp.processEvents()
        then()
        tabs.setCurrentIndex(1)
        qapp.processEvents()
        return np.ravel(p.view_range())

    def redraw_then_zoom():
        p.show_plot(dict(spectra=sp), view='home')            # the redraw, waiting
        assert p._dirty
        p.set_view_range(zoom)                                # then the view given back

    assert behind(redraw_then_zoom) == pytest.approx(np.ravel(zoom))       # the zoom, not Home
    other = ((9000.0, 10500.0), (30.0, 120.0))
    p.user_zoom(other)                                        # the user's own zoom, after the program's
    assert behind(lambda: p.set_markers([dict(energy=9000.0, label='a', kind='line', tip='a')])) == \
        pytest.approx(np.ravel(other))                                      # markers alone: the view stays
    assert len(p.state()['markers']) == 1

    def zoom_then_redraw():
        p.show_plot(dict(spectra=sp))                         # waiting
        p.set_view_range(zoom)
        p.show_plot(dict(spectra=sp), view='home')            # a new drawing after it: Home

    home = np.ravel(p.state()['home'])
    assert behind(zoom_then_redraw) == pytest.approx(home) and not np.allclose(home, np.ravel(zoom))

    # #475's final review: new values drawn while hidden (the monitor badge, the error model: Home), then the
    # window's read and give-back of the view (Copy to all tabs: plotTabViews, restorePlotTabViews). The view read
    # is the waiting drawing's, so the new spectra show at their Home, not at the old zoom over new data
    big = [dict(s, y=1000.0 * s['y'], e=1000.0 * s['e']) for s in sp]
    p.user_zoom(zoom)
    read = {}

    def new_values_then_read_and_give_back():
        p.show_plot(dict(spectra=big), view='home')
        read['view'] = p.view_range()
        assert p._dirty                                       # read without drawing
        p.set_view_range(read['view'])

    shown = behind(new_values_then_read_and_give_back)
    home = np.ravel(p.state()['home'])
    assert shown == pytest.approx(home) and np.ravel(read['view']) == pytest.approx(home)
    assert not np.allclose(home, np.ravel(zoom))

    def home_then_keep():                                     # a 'keep' redraw while a Home waits (mcaSumAll)
        p.show_plot(dict(spectra=sp), view='home')
        p.show_plot(dict(spectra=sp), view='keep')

    p.user_zoom(zoom)
    shown = behind(home_then_keep)
    home = np.ravel(p.state()['home'])
    assert shown == pytest.approx(home) and not np.allclose(home, np.ravel(zoom))
    p.user_zoom(zoom)                                         # and the view read with nothing waiting: the zoom
    assert np.ravel(p.view_range()) == pytest.approx(np.ravel(zoom))
    tabs.close()
    tabs.deleteLater()
    assert recorder.exceptions == []


def test_a_left_drag_pans_and_a_program_view_in_the_middle_keeps_the_pan(panel, recorder):
    """The real mouse through views.image._TileBox (06c1595e): 'panning' steps are followed live and reported by a
    flush as a 'drag'; a program view set in the middle of the drag (the window's own step) must not undo the pan."""
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp))
    panel.set_view_range(((6000.0, 14000.0), (-20.0, 280.0)))       # zoomed in, so that a pan has room
    start = np.ravel(panel.view_range())
    seen = []
    panel.view_changed.connect(lambda r, how: seen.append((np.ravel(r), how)))
    mid = {}

    def program():
        mid['live'] = np.ravel(panel.view_range())
        panel.set_view_range(panel.view_range())                    # the program's own view: the current one
        mid['seen'] = list(seen)

    a, b = sx.drag(panel, (10000.0, 100.0), (8000.0, 60.0), during=(2, program))
    dx, dy = b[0] - a[0], b[1] - a[1]
    assert dx < 0 and dy < 0
    assert not np.allclose(mid['live'], start)                       # the pan had begun, followed live
    assert [how for _r, how in mid['seen']] == ['drag'] and mid['seen'][0][0] == pytest.approx(mid['live'])
    want = start - np.array([dx, dx, dy, dy])                        # the frame follows the mouse
    assert np.ravel(panel.view_range()) == pytest.approx(want, abs=1e-6 * 1e4)
    assert [how for _r, how in seen] == ['drag', 'drag'] and seen[-1][0] == pytest.approx(want, abs=1e-2)
    assert panel.back_button.isEnabled()
    assert recorder.exceptions == []


def test_a_collapsed_legend_counts_only_the_labelled_spectra(panel, recorder):
    sp = sx.spectra(30, channels=32)
    sp[0]['label'] = ''
    sp[-1]['label'] = ''
    panel.show_plot(dict(spectra=sp, legend=True))
    leg = panel.state()['legend']
    assert leg['collapsed'] and [e['label'] for e in leg['entries']] == [sp[1]['label'], '… 26 more', sp[-2]['label']]
    for s in sp[2:]:
        s['label'] = ''
    panel.show_plot(dict(spectra=sp, legend=True))
    assert [e['label'] for e in panel.state()['legend']['entries']] == [sp[1]['label']]
    assert recorder.exceptions == []


def test_state_holds_copies_so_that_changing_it_cannot_change_the_panel(panel, recorder):
    sp = sx.spectra(2, channels=64)
    fits = [_fit()]
    res = dict(x=np.linspace(6000, 7000, 5), r=np.arange(5.0))
    panel.show_plot(dict(spectra=sp, fits=fits, residuals=res))
    st = panel.state()
    y0, fy0, r0 = st['spectra'][0]['y'].copy(), st['fits'][0]['y'].copy(), res['r'].copy()
    st['spectra'][0]['y'][:] = -1.0
    st['spectra'][0]['x'][:] = -1.0
    st['fits'][0]['y'][:] = -1.0
    st['residuals']['r'][:] = -1.0
    again = panel.state()
    assert np.array_equal(again['spectra'][0]['y'], y0) and np.array_equal(again['fits'][0]['y'], fy0)
    assert np.array_equal(again['residuals']['r'], r0) and again['spectra'][0]['x'][0] == sp[0]['x'][0]
    assert np.array_equal(panel.res_points.getData()[1], r0)
    assert recorder.exceptions == []


def _first_build(qapp, n):
    """Seconds to build and paint ``n`` spectra of 2048 channels on a fresh panel (every item made and added), and
    the number of items made."""
    p = S.SpectraPanel(name='timedSpectra', plot_key='timedPlot')
    w = sx.host(qapp, p)
    data = sx.spectra(n)
    assert p._pool == []                                             # nothing to reuse
    t = time.perf_counter()
    p.show_plot(dict(spectra=data))
    p.glw.viewport().repaint()
    took = time.perf_counter() - t
    made = len(p._pool)
    w.close()
    w.deleteLater()
    qapp.processEvents()
    return took, made


def test_300_spectra_build_in_linear_not_quadratic_time(qapp, recorder):
    """The quick suite's guard (#475): the cost #475's profile found quadratic, adding items one at a time through
    PlotItem.addItem with auto-range on, must not come back. A wall-clock limit timed the runner instead (1.08 s
    against 1.0 s on a loaded CI runner, run 47686874381), so the guard compares sizes in the same test: three times
    the spectra may take about three times as long, never the nine times a quadratic add takes. Each size is the best
    of two first builds on fresh panels. MEASURED (#475's final review fixes, offscreen, the CPU shared): a first
    build of 300 took 0.45 to 0.49 s. A loose absolute backstop stays (5 s)."""
    t100 = min(_first_build(qapp, 100)[0] for _ in range(2))
    runs = [_first_build(qapp, 300) for _ in range(2)]
    t300 = min(t for t, _made in runs)
    assert all(made == 300 for _t, made in runs)
    assert t300 / t100 < 5.0, '300 spectra %.2f s, 100 spectra %.2f s: ratio %.1f (linear about 3, quadratic 9)' % (
        t300, t100, t300 / t100)
    assert t300 < 5.0, 'first build of 300: %.2f s' % t300
    assert recorder.exceptions == []


def test_a_small_plot_after_a_large_one_keeps_few_items(qapp, panel, recorder):
    """#475's final review: the pool of items (three per spectrum) is reused from one drawing to the next, but after
    a large selection the items beyond twice the new count (and a reserve of POOL_RESERVE spectra) are hidden at once
    and released when the window is idle, RELEASE_STEP spectra at a time, so that a small plot after a large one
    zooms as fast as on a fresh panel. A selection change of similar size still reuses every item."""
    view_curves = lambda: [i for i in panel.vb.childGroup.childItems()
                           if isinstance(i, (pg.PlotCurveItem, pg.ScatterPlotItem))]
    panel.show_plot(dict(spectra=sx.spectra(1000, channels=64)))
    assert len(panel._pool) == 1000
    panel.show_plot(dict(spectra=sx.spectra(3, channels=64)))
    assert len(sx.view_items(panel, pg.PlotCurveItem)) == 2 * 3                     # what is shown: 3 spectra, at once
    assert len(panel._pool) == 1000                                                 # the rest released when idle,
    steps = 0
    while len(panel._pool) > S.POOL_RESERVE and steps < 100:                        # a step at a time
        before = len(panel._pool)
        qapp.processEvents()
        assert before - len(panel._pool) <= S.RELEASE_STEP
        steps += 1
    assert len(panel._pool) == S.POOL_RESERVE and len(view_curves()) == 3 * S.POOL_RESERVE
    assert steps >= (1000 - S.POOL_RESERVE) // S.RELEASE_STEP
    assert len(panel.state()['spectra']) == 3 and len(sx.view_items(panel, pg.PlotCurveItem)) == 2 * 3
    panel.show_plot(dict(spectra=sx.spectra(300, channels=64)))
    kept = list(panel._pool)
    panel.show_plot(dict(spectra=sx.spectra(250, channels=64, seed=1)))             # similar size: all reused
    qapp.processEvents()
    assert len(panel._pool) == 300 and all(a is b for a, b in zip(panel._pool, kept))
    assert recorder.exceptions == []


def test_it_looks_like_the_matplotlib_canvas(panel, recorder):
    """#552 (the owner chose "E plus styling", docs/notes/2026-12-09-mca-plot-style.md): antialiased lines and markers,
    matplotlib's font, its automatic ticks, 10^n log labels, the axes boxed and the end ticks labelled. The
    references are matplotlib's own: its font file, AutoLocator on an axis of the same length,
    LogFormatterSciNotation."""
    from matplotlib import font_manager, ticker
    sp = sx.spectra(3)
    panel.show_plot(dict(spectra=sp, title='T', xlabel='Energy (eV)', ylabel='Intensity'))
    fam = S.font_family()
    want = font_manager.FontProperties(fname=font_manager.findfont('DejaVu Sans')).get_name()
    assert fam == want
    left, bottom = panel.plot.getAxis('left'), panel.plot.getAxis('bottom')
    assert left.style['tickFont'].family() == fam and bottom.style['tickFont'].family() == fam
    assert fam in bottom.labelStyle['font-family'] and panel._title.item.font().family() == fam
    for side in ('top', 'right'):                         # boxed, with no ticks
        ax = panel.plot.getAxis(side)
        assert ax.isVisible() and ax.style['tickLength'] == 0 and not ax.style['showValues']
    assert bottom.style['hideOverlappingLabels'] > 0      # the end ticks may be labelled past the axis's end
    bars, line, sym = panel._pool[0]
    assert bars.opts['antialias'] and line.opts['antialias'] and sym.opts['antialias']
    for size, ax in ((800.0, bottom), (300.0, left)):     # matplotlib's AutoLocator on an axis of that many pixels
        fig = Figure(figsize=(size / 100.0, size / 100.0), dpi=100)
        FigureCanvasAgg(fig)
        a = fig.add_axes((0, 0, 1, 1))
        a.set_xlim(5600.0, 6800.0)
        a.set_ylim(0.0, 360.0)
        axis = a.xaxis if ax is bottom else a.yaxis
        lim = (5600.0, 6800.0) if ax is bottom else (0.0, 360.0)
        mpl = [v for v in axis.get_major_locator()() if lim[0] <= v <= lim[1]]
        got = ax.tickValues(lim[0], lim[1], size)[0]
        assert np.allclose(sorted(v for v in got[1] if lim[0] <= v <= lim[1]), mpl)
        assert len(ax.tickValues(lim[0], lim[1], size)) == 1          # no minor ticks on a linear axis, as matplotlib
    fmt = ticker.LogFormatterSciNotation()
    for e in (-2, 0, 3):                                  # matplotlib writes $\mathdefault{10^{3}}$: 10³ here
        assert S.decade_label(e) == '10' + str(e).translate(S._SUPERSCRIPT)
        assert str(e) in fmt(10.0 ** e)
    assert recorder.exceptions == []


def test_log_axis_labels_decades_and_hides_the_ticks_between(panel, recorder):
    panel.show_plot(dict(spectra=sx.spectra(2), logy=True))
    left = panel.plot.getAxis('left')
    left.setRange(0.0, 3.0)
    assert left.logTickStrings([0.0, np.log10(2.0), 1.0, 2.0], 1.0, 1.0) == ['10⁰', '', '10¹', '10²']
    left.setRange(np.log10(2.0), np.log10(8.0))           # less than a decade: every tick labelled, m×10ⁿ
    assert left.logTickStrings([np.log10(2.0), np.log10(5.0)], 1.0, 1.0) == ['2×10⁰', '5×10⁰']
    assert recorder.exceptions == []


def test_a_wide_line_down_to_a_log_floor_is_smooth_only_off_it(panel, recorder):
    """Qt took 9 s to draw one spectrum's antialiased 2 px line down 100 decades to the floor (#552's note): the
    segments that reach the floor are drawn by a second, unsmoothed item; a 1 px line, or a line off any floor,
    needs none."""
    x = np.arange(40, dtype=float)
    y = np.full(40, 20.0)
    y[[5, 6, 30]] = 0.0
    sp = [dict(x=x, y=y, e=np.sqrt(y), label='zeros')]
    panel.show_plot(dict(spectra=sp, logy=True))          # one spectrum: 2 px lines (SPECTRUM_PT)
    bars, line, _sym = panel._pool[0]
    floor = panel._floors[('s', 0)]
    assert floor.isVisible() and not floor.opts['antialias'] and line.opts['antialias']
    on, down = np.asarray(line.opts['connect']), np.asarray(floor.opts['connect'])
    assert not on[[4, 5, 6, 29, 30]].any() and on[[0, 10, 31]].all()        # every segment to or from a zero is
    assert down[[4, 5, 6, 29, 30]].all() and not down[[0, 10, 31]].any()     # the floor item's, and only those
    assert not bars.opts['antialias']                     # its bars run down to the floor too: upright, unsmoothed
    assert line.opts['segmentedLineMode'] == 'on'         # a wide antialiased pen as segments (SPECTRUM_PT's numbers)
    t0 = time.perf_counter()
    panel.repaint_now()
    assert time.perf_counter() - t0 < 2.0                 # was 9 s antialiased (#552's note)
    panel.show_plot(dict(spectra=sp))                     # linear: no floor, the line smooth throughout
    assert not floor.isVisible() and line.opts['connect'] in ('all', 'finite') and bars.opts['antialias']
    n = S.WIDE_MAX + 1
    panel.show_plot(dict(spectra=sx.spectra(n, channels=64), logy=True))   # 1 px lines above WIDE_MAX: smooth
    assert all(panel._pool[k][1].opts['connect'] in ('all', 'finite') and panel._pool[k][1].opts['antialias']
               for k in range(n))                                     # everywhere
    panel.plot_options = lambda: dict(linewidth=2.5)            # wide by choice above WIDE_MAX: never smoothed
    panel.show_plot(dict(spectra=sx.spectra(n, channels=64), logy=True))
    assert not any(panel._pool[k][1].opts['antialias'] or panel._pool[k][0].opts['antialias'] for k in range(n))
    assert recorder.exceptions == []
