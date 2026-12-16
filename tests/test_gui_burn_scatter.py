"""#716: the burn test's Trends tab shows, under the trends, one quantity's residuals from sliding 6-frame lines with
their counting errors and the pooled chi2/dof against counting (burnview.draw_scatter on lss_core's
BurnResult.block_residuals). Synthetic burns in the quick suite; the public NX school GID burn (scan 14) as the real
case."""
import os

import numpy as np
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _open(w, qapp):
    w.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return w.uipdburn


def _panel(d):
    axes = [a for a in d.burnScatterPlotWidget.canvas.fig.axes if a.axison]
    assert len(axes) == 1
    return axes[0]


def _legend(ax):
    return ' '.join(t.get_text() for t in ax.get_legend().get_texts())


def test_the_scatter_panel_draws_every_residual_with_its_counting_error(window, qapp, recorder, tmp_path):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    d = _open(window, qapp)
    assert recorder.exceptions == [] and recorder.messages == []
    res = window.burnResult
    box = d.burnScatterQuantityComboBox
    assert [box.itemData(k) for k in range(box.count())] == ['intensity'] and box.currentData() == 'intensity'
    for w in (box, d.burnScatterPlotWidget):
        assert w.property('addendum') == 'burn.scatter'
    br = res.block_residuals('intensity')
    assert br.step == 1 and br.n == 6 and len(br.t) > len(res.t)         # sliding: a frame is in several lines
    ax = _panel(d)
    assert _legend(ax) == 'Intensity: %s' % br.summary() and 'sliding 6-point lines' in _legend(ax)
    assert any(np.allclose(l.get_ydata(), 0.0) for l in ax.lines)        # the zero line
    xs, ys, halves, colours = [], [], [], set()
    for c in ax.containers:                                              # one errorbar per window
        data, _, (bars,) = c.lines
        xs += list(data.get_xdata())
        ys += list(data.get_ydata())
        halves += [abs(s[1][1] - s[0][1]) / 2 for s in bars.get_segments()]
        colours.add(data.get_color())
    assert len(ax.containers) == len(br.window_dof) and len(colours) == min(6, len(br.window_dof))
    order = np.argsort(br.window, kind='stable')                         # the entries in the windows' order
    assert np.allclose(ys, br.residual[order])
    assert np.allclose(halves, br.sigma[order])                         # the counting sigma, not sigma_residual
    assert not np.allclose(br.sigma, br.sigma_residual)
    # the entries of one frame side by side around its time, in the order of their windows
    x = np.array(xs)
    idx, win = br.index[order], br.window[order]
    k = int(np.bincount(idx).argmax())
    mine = idx == k
    step = float(np.median(np.diff(res.t)))
    assert np.all(np.diff(x[mine][np.argsort(win[mine])]) < 0) and np.ptp(x[mine]) < step / 2
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_chosen_quantity_is_drawn_and_kept_nx_school_burn(window, qapp, recorder, tmp_path):
    """The public GID burn, scan 14 (list row 13): FWHM scatters ×1.81 its counting error, the intensity ×1.12, as
    the Addendum's entry says (the default options); the choice is kept for the next burn."""
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [13])
    sweep._select_images(window, qapp)
    d = _open(window, qapp)
    assert recorder.exceptions == [] and window.burnResult.scan == 14
    box = d.burnScatterQuantityComboBox
    assert [box.itemData(k) for k in range(box.count())] == ['intensity', 'centre', 'fwhm', 'shoulder']
    assert box.currentData() == 'intensity' and '×1.12 the counting error' in _legend(_panel(d))
    box.setCurrentIndex(box.findData('fwhm'))
    box.activated.emit(box.currentIndex())
    qapp.processEvents()
    text = _legend(_panel(d))
    assert text.startswith('FWHM: χ²/dof 3.29 (counting alone: 0.41–1.88)') and '×1.81 the counting error' in text
    assert window.prefs.get('burn_scatter_quantity') == 'fwhm'
    d.burnAnalysePushButton.click()                                      # analysed again: FWHM still shown
    qapp.processEvents()
    assert box.currentData() == 'fwhm' and _legend(_panel(d)).startswith('FWHM:')
    assert recorder.exceptions == []
