"""The Scans tab drawn through the shared toolkit (#465 plan 4, views.plot): scan colours in draw order, the thin
joining line, filled circles, thin cap-less error bars, the fit line FIT_LW wide, and on a log axis a bar that would
reach zero stopping at y * 1e-3. Drawing only: the numbers drawn are unchanged."""
import os

import numpy as np
import pytest
from matplotlib.colors import to_hex

import sweep
from views import plot as V

pytestmark = pytest.mark.gui

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  'sample_data', 'NX_school', '2026sep', '20260923')


def _ax(w):
    return w.ui.specPlotMplWidget.canvas.ax


def test_each_scan_is_drawn_in_the_toolkits_colour_for_its_order(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0, 1])
    qapp.processEvents()
    ax = _ax(w)
    assert len(ax.containers) == 2
    for k, c in enumerate(ax.containers):
        line = c.lines[0]
        assert to_hex(line.get_color()) == V.colour(k)
        assert line.get_marker() == 'o' and line.get_linestyle() == '-'
        assert line.get_linewidth() == pytest.approx(V.LINE_LW)
        assert line.get_markersize() == pytest.approx(V.MARKER_MS)
        bars = c.lines[2][0]
        assert bars.get_linewidth()[0] == pytest.approx(V.ERROR_LW)
        assert c.get_label().startswith('S ')
    assert recorder.exceptions == []


def test_log_y_stops_a_bar_that_would_reach_zero_at_a_thousandth(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0])
    qapp.processEvents()
    ycol = str(w.ui.spYComboBox.currentText())
    scan = w.selectedScanNums[0]
    col = np.asarray(w.specData[scan][ycol], float)
    col[0] = 0.0
    col[1] = 1.0                                         # one count: its bar (sqrt) reaches zero
    w.specData[scan][ycol] = col
    w.ui.spLogYCheckBox.setChecked(True)
    qapp.processEvents()
    c = _ax(w).containers[0]
    y = np.asarray(c.lines[0].get_ydata(), float)
    seg = c.lines[2][0].get_segments()
    lows = np.array([s[0][1] for s in seg])
    highs = np.array([s[1][1] for s in seg])
    s_up = highs - y
    pos = y > 0
    assert pos.any()
    assert np.all(lows[pos] >= y[pos] * V.LOG_CLIP * (1 - 1e-9))     # none runs to zero or below
    reaching = pos & (y - s_up <= 0)
    assert reaching.any()
    assert np.allclose(lows[reaching], y[reaching] * V.LOG_CLIP)     # a bar that would reach zero ends at y * 1e-3
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_fit_line_is_a_green_dashed_line_of_the_toolkits_width(window, qapp, tmp_path, recorder):
    w = window
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, [4])                    # scan 5, an alignment scan, is fitted
    qapp.processEvents()
    ax = _ax(w)
    fits = [l for l in ax.get_lines() if l.get_label().startswith('Fit (')]
    assert fits
    f = fits[0]
    assert f.get_linewidth() == pytest.approx(V.FIT_LW)
    assert f.get_linestyle() == '--' and to_hex(f.get_color()) == '#008000'
    assert f.get_label().startswith('Fit (')
    assert recorder.exceptions == []
