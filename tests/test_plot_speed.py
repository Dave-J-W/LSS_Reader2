"""Plots drawn fast, showing the same thing (2026-11-23; tests/tools/plot_speed.py
measures them in the window).

- mplwidget.errorbars: the MCA spectra's error bars as one path each, not
  one per channel. 100 spectra of 2048 channels with log y: plotted in
  4.21 -> 0.76 s, log y switched on 2.37 -> 0.54 s.
- mplwidget.mesh: pcolor's maps (the GID patch map in log scale, the 2D_Plot
  tab) as one mesh: 500 x 500 cells redrawn 0.52 -> 0.09 s.
"""
import os

import numpy as np
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import PolyCollection, QuadMesh
from matplotlib.figure import Figure

import mplwidget
import sweep
import synth


def _axes():
    fig = Figure()
    FigureCanvasAgg(fig)
    return fig.add_subplot(111)


def test_errorbars_draws_errorbars_bars():
    """The same bar ends, colour and width as ax.errorbar, as one path."""
    x = np.linspace(0.01, 20.48, 2048)
    y = np.random.default_rng(1).poisson(3.0, size=x.size).astype(float)
    e = np.sqrt(y)
    ax = _axes()
    line, bars = mplwidget.errorbars(ax, x, y, e, fmt='o-', label='s1')
    ref = _axes().errorbar(x, y, e, fmt='o-', label='s1')
    segs = ref.lines[2][0].get_segments()                    # errorbar: one segment per point
    bx, by = bars.get_xdata(), bars.get_ydata()
    assert np.array_equal(bx[0::3], [s[0, 0] for s in segs]) and np.isnan(bx[2::3]).all()
    assert np.array_equal(by[0::3], [s[0, 1] for s in segs]) and np.array_equal(by[1::3], [s[1, 1] for s in segs])
    assert np.array_equal(line.get_xdata(), x) and np.array_equal(line.get_ydata(), y)
    assert bars.get_color() == line.get_color() and bars.get_linewidth() == line.get_linewidth()
    assert bars.get_zorder() < line.get_zorder() and bars.get_label().startswith('_')
    ax.set_yscale('log')
    ax.figure.canvas.draw()                                   # zeros and non-positive bar ends draw on a log axis


def test_mesh_draws_pcolors_cells():
    xx, yy = np.meshgrid(np.linspace(14, 18, 40), np.linspace(0, 1.2, 30))
    c = np.log10(np.random.default_rng(2).poisson(5.0, size=xx.shape) + 0.0)      # zeros: -inf, masked by both
    a = mplwidget.mesh(_axes(), xx, yy, c, cmap='jet', vmin=0, vmax=1)
    b = _axes().pcolor(xx, yy, c, cmap='jet', vmin=0, vmax=1)
    assert isinstance(a, QuadMesh)
    va, vb = np.ma.masked_invalid(a.get_array()).ravel(), np.ma.masked_invalid(b.get_array()).ravel()
    assert va.count() == vb.count() and np.array_equal(va.compressed(), vb.compressed())
    assert a.axes.get_xlim() == b.axes.get_xlim() and a.axes.get_ylim() == b.axes.get_ylim()
    xx[0, 0] = np.nan                                          # non-finite coordinates: pcolor, which skips them
    assert isinstance(mplwidget.mesh(_axes(), xx, yy, c), PolyCollection)


@pytest.mark.gui
def test_mca_spectra_are_drawn_with_one_bar_path_each(window, qapp, recorder, tmp_path):
    """60 spectra of 2048 channels, log y: a data path and a bar path each, no item per channel; every label kept
    and, above views.spectra.DETAIL_MAX, the legend collapsed (#475)."""
    import pyqtgraph as pg
    import spectrapix
    from views.spectra import DETAIL_MAX
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
    import plot_speed
    spec = synth.make_dataset(tmp_path / 'data')
    synth.write_mca(os.path.join(os.path.dirname(spec), 'vortex', 'sample_3_mca'), plot_speed.spectra(60, 2048))
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.ui.mcaLegendCheckBox.setChecked(True)
    window.ui.mcaLogYCheckBox.setChecked(True)
    sweep._select_scans(window, qapp, [2])
    sweep._select_images(window, qapp)
    p = window.mcaSpectra
    st = p.state()
    assert len(window.selectedMcaScanNums) == 60 and st['logy'] and p.scales() == ('linear', 'log')
    assert p.plot.getAxis('left').logMode and st['floor'] == (None, st['floor'][1]) and st['floor'][1] is not None
    # (the axis as drawn is a log one, and the data are drawn on the log floor: log10 of the values, zeros down to it)
    floors = {id(c) for c in p._floors.values() if c.isVisible()}   # 2 px lines up to WIDE_MAX: a spectrum's segments
    curves = [c for c in spectrapix.view_items(p, pg.PlotCurveItem) if id(c) not in floors]   # down to the log floor are
    assert len(floors) <= 60                                     # one more path, unsmoothed (#552)
    assert len(curves) == 2 * 60                                                       # nothing else drawn as a path
    bars = [c for c in curves if isinstance(c.opts['connect'], str) and c.opts['connect'] == 'pairs']   # a line
    # split off the floor has a connect array
    assert len(bars) == 60 and all(len(b.getData()[0]) == 2 * 2048 for b in bars)     # one bar path each
    assert sum(len(c.getData()[0]) == 2048 for c in curves if c not in bars) == 60    # one data path each
    assert not spectrapix.view_items(p, pg.ScatterPlotItem)                            # no item per point
    assert len(st['spectra']) == 60 > DETAIL_MAX and len({s['label'] for s in st['spectra']}) == 60
    labels = [s['label'] for s in st['spectra']]
    assert [e['label'] for e in st['legend']['entries']] == [labels[0], '… 58 more', labels[-1]]
    assert recorder.exceptions == []
