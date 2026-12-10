"""The line weight of the 1D plots is a preference (#465 plan 4, task 5; owner, 2026-12-09): File > Preferences >
Plotting > Line weight, 1.6 / 2.0 (default) / 2.5 / 3.0; the plots drawn redraw with it at once, a new window starts
with the saved one. Synthetic scans; the tests restore the weight and use the test session's own preferences file."""
import pytest

import sweep
from lss_core import preferences
from views import plot as V

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _weight_restored():
    yield
    V.set_weight(2.0)


def _combo(w, qapp):
    w.showPreferences()
    qapp.processEvents()
    d = w.preferencesDialog
    return d, d.findChild(type(w.ui.pilAxesComboBox), 'prefPlotLineWeightComboBox')


def test_the_combo_is_in_plotting_with_four_choices(window, qapp, recorder):
    d, c = _combo(window, qapp)
    assert c is not None and c.toolTip()
    assert [c.itemData(i) for i in range(c.count())] == ['1.6', '2.0', '2.5', '3.0']
    assert c.currentData() == '2.0' and V.weight() == 2.0
    d.close()
    assert recorder.exceptions == []


def test_choosing_a_weight_applies_at_once_redraws_the_scans_tab_and_is_kept(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0])
    qapp.processEvents()
    ax = w.ui.specPlotMplWidget.canvas.ax
    assert ax.containers[0].lines[0].get_linewidth() == pytest.approx(0.6 * 2.0)
    d, c = _combo(w, qapp)
    c.setCurrentIndex(c.findData('2.5'))
    qapp.processEvents()
    assert V.weight() == 2.5 and w.prefs['plot_line_weight'] == '2.5'
    ax = w.ui.specPlotMplWidget.canvas.ax
    assert ax.containers[0].lines[0].get_linewidth() == pytest.approx(0.6 * 2.5)
    assert preferences.load()['plot_line_weight'] == '2.5'
    d.close()
    assert recorder.exceptions == []


def test_a_new_window_starts_with_the_saved_weight(window, qapp, recorder):
    from lss_core import plotstyle
    assert plotstyle.weight_from_prefs(dict(preferences.DEFAULTS, plot_line_weight='3.0')) == 3.0
    window.setPreference('plot_line_weight', '3.0')
    assert V.weight() == 3.0
    V.set_weight(2.0)                                   # as a fresh process
    window.applyPlotWeight()                            # what the start-up does with the saved preference
    assert V.weight() == 3.0
    assert recorder.exceptions == []


def test_a_weight_change_keeps_the_zoom_of_the_scans_tab(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0])
    qapp.processEvents()
    ax = w.ui.specPlotMplWidget.canvas.ax
    lo, hi = ax.get_xlim()
    zoom = (lo + 0.3 * (hi - lo), lo + 0.6 * (hi - lo))
    ax.set_xlim(zoom)
    w.setPreference('plot_line_weight', '2.5')
    w.applyPlotWeight()
    w.redrawDataPlots()
    qapp.processEvents()
    ax = w.ui.specPlotMplWidget.canvas.ax
    assert ax.containers[0].lines[0].get_linewidth() == pytest.approx(0.6 * 2.5)
    assert ax.get_xlim() == pytest.approx(zoom)
    assert recorder.exceptions == []
