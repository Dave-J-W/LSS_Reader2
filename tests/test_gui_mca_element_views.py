"""#570 task 4: the four views of the per-element fits, each with its switch: the spectra overlay of the picked point
(pyqtgraph panel), the result per element in the integrated pane, the ratio to the sum under it, and the Fit check
"Elements" page. Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path."""
import numpy as np
import pytest

import sweep
import test_gui_mca_elements as T
from lss_core import plotstyle as S

OKABE_ITO = {'#e69f00', '#56b4e9', '#009e73', '#f0e442', '#0072b2', '#d55e00', '#cc79a7'}


def _fitted(window, qapp, tmp_path, on=True):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=on)
    T._fit(w, qapp)
    return w


def _checkbox(w, key):
    from PyQt5.QtWidgets import QCheckBox
    return w.findChild(QCheckBox, key)


def _switch(w, qapp, key, on):
    _checkbox(w, key).setChecked(on)
    qapp.processEvents()


def _iax(w):
    return w.ui.mcaIntPlotMplWidget.canvas.ax


def _labels(ax):
    return [c.get_label() for c in ax.containers]


def _curve(ax, label):
    return next(c for c in ax.containers if c.get_label() == label)


def _x(w):
    d = w.mcaElementsData
    return (d.frame, d.q, d.energy)[min(w.ui.mcaXAxisComboBox.currentIndex(), 2)]


def _no_fit(w, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError('a switch must not run a fit')
    monkeypatch.setattr(w, 'runInBackground', refuse)


# ---- colours -------------------------------------------------------------------------------------------------------

def test_element_colours_are_okabe_ito_without_black_and_apart_from_the_scans():
    assert len(S.ELEMENT_COLOURS) == 7 and len(set(S.ELEMENT_COLOURS)) == 7
    assert {c.lower() for c in S.ELEMENT_COLOURS} == OKABE_ITO
    assert not {c.lower() for c in S.ELEMENT_COLOURS} & {c.lower() for c in S.SCAN_COLOURS}


# ---- the integrated pane -------------------------------------------------------------------------------------------

@pytest.mark.gui
def test_default_switches_draw_the_old_curves_and_the_combined_one(window, qapp, tmp_path, recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=False)
    T._fit(w, qapp)
    off = _labels(_iax(w))
    n_lines_off = len(_iax(w).lines)
    assert off and len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 1
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    T._fit(w, qapp)
    on = _labels(_iax(w))
    assert on[:len(off)] == off and len(on) == len(off) + 1 and 'combined' in on[-1]
    assert not any(l.startswith('element') for l in on)
    assert len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 1                     # no ratio panel
    assert len(_iax(w).lines) > n_lines_off                                      # the combined curve's own artists
    assert recorder.exceptions == []


@pytest.mark.gui
def test_preference_off_draws_exactly_as_before(window, qapp, tmp_path):
    w = _fitted(window, qapp, tmp_path, on=False)
    assert w.mcaElementsData is None
    assert not any('combined' in l or l.startswith('element') for l in _labels(_iax(w)))
    assert len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 1


@pytest.mark.gui
def test_each_switch_hides_or_shows_its_curves(window, qapp, tmp_path, monkeypatch):
    w = _fitted(window, qapp, tmp_path)
    d = w.mcaElementsData
    sum_labels = [l for l in _labels(_iax(w)) if l.startswith('#0')]
    assert sum_labels and 'combined' in _labels(_iax(w))[-1]
    _no_fit(w, monkeypatch)
    rows = repr([list(r) for r in w.mcaIntData])
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    ax = _iax(w)
    el = [c for c in ax.containers if c.get_label().startswith('element')]
    assert [c.get_label() for c in el] == ['element %d' % e for e in d.elements]
    for e, c in zip(d.elements, el):
        line = c.lines[0]
        assert line.get_color().lower() == S.ELEMENT_COLOURS[e - 1].lower()
        assert line.get_marker() in ('None', None, '') and line.get_linestyle() == '-'
        assert line.get_linewidth() == pytest.approx(S.CURVE_LW)
        assert np.allclose(line.get_ydata(), d.each[e]['I'])
    assert np.allclose(el[0].lines[0].get_xdata(), _x(w))
    texts = [t.get_text() for t in ax.get_legend().get_texts()]
    assert all(('element %d' % e) in texts for e in d.elements) and 'combined' in texts
    _switch(w, qapp, 'mcaShowSumCheckBox', False)
    assert not any(l.startswith('#0') for l in _labels(_iax(w))) and 'combined' in _labels(_iax(w))
    _switch(w, qapp, 'mcaShowCombinedCheckBox', False)
    assert _labels(_iax(w)) == ['element %d' % e for e in d.elements]
    _switch(w, qapp, 'mcaShowElementsCheckBox', False)
    assert _labels(_iax(w)) == []
    _switch(w, qapp, 'mcaShowSumCheckBox', True)
    _switch(w, qapp, 'mcaShowCombinedCheckBox', True)
    assert _labels(_iax(w)) == sum_labels + ['combined']
    assert repr([list(r) for r in w.mcaIntData]) == rows


@pytest.mark.gui
def test_the_combined_curve_is_hollow(window, qapp, tmp_path):
    w = _fitted(window, qapp, tmp_path)
    c = _curve(_iax(w), 'combined')
    d = w.mcaElementsData
    assert c.lines[0].get_markerfacecolor() == 'none' and c.lines[0].get_marker() not in ('None', None, '')
    assert np.allclose(c.lines[0].get_ydata(), d.combined_I)
    sumc = [x for x in _iax(w).containers if x.get_label().startswith('#0')][0]
    assert sumc.lines[0].get_markerfacecolor() != 'none'


# ---- the ratio panel -----------------------------------------------------------------------------------------------

@pytest.mark.gui
def test_the_ratio_panel_is_element_over_sum_with_errors_in_quadrature(window, qapp, tmp_path, monkeypatch):
    w = _fitted(window, qapp, tmp_path)
    canvas = w.ui.mcaIntPlotMplWidget.canvas
    before = _iax(w).get_position().bounds
    _no_fit(w, monkeypatch)
    _switch(w, qapp, 'mcaShowRatioCheckBox', True)
    assert len(canvas.fig.axes) == 2
    top, low = canvas.fig.axes
    assert top is _iax(w) and top.get_shared_x_axes().joined(top, low)
    assert top.get_position().bounds != before and low.get_position().y1 <= top.get_position().y0 + 1e-9
    d = w.mcaElementsData
    rows = np.array(w.mcaIntData, float)
    S_, dS = rows[:, 3], rows[:, 4]
    assert [c.get_label() for c in low.containers] == ['element %d' % e for e in d.elements]
    for e, c in zip(d.elements, low.containers):
        r = d.each[e]['I'] / S_
        dr = np.abs(r) * np.hypot(d.each[e]['dI'] / d.each[e]['I'], dS / S_)
        assert np.allclose(c.lines[0].get_ydata(), r)
        assert c.lines[0].get_color().lower() == S.ELEMENT_COLOURS[e - 1].lower()
        segs = np.array(c.lines[2][0].get_segments())            # (points, 2 ends, xy)
        assert np.allclose(segs[:, 1, 1] - r, dr) and np.allclose(r - segs[:, 0, 1], dr)
        assert 0.05 < r.mean() < 0.3                              # near its share of the sum (1/7 for equal shares)
    assert np.allclose(low.containers[0].lines[0].get_xdata(), _x(w))
    _switch(w, qapp, 'mcaShowRatioCheckBox', False)
    assert len(canvas.fig.axes) == 1 and _iax(w).get_position().bounds == before


@pytest.mark.gui
def test_a_switch_redraws_only_what_it_affects(window, qapp, tmp_path, monkeypatch):
    w = _fitted(window, qapp, tmp_path)
    calls = []
    real = w.mcaSpectra.show_plot
    monkeypatch.setattr(w.mcaSpectra, 'show_plot', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    _no_fit(w, monkeypatch)
    for key in ('mcaShowRatioCheckBox', 'mcaShowCombinedCheckBox', 'mcaShowSumCheckBox'):
        _switch(w, qapp, key, not _checkbox(w, key).isChecked())
    assert calls == []                                          # the spectra panel is untouched by these three
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    assert calls                                                # the overlay is the Elements switch's


# ---- the spectra overlay -------------------------------------------------------------------------------------------

def _state_names(w):
    st = w.mcaSpectra.state()
    return st, [f['name'] for f in st['fits'] if f['name'].startswith('element')]


def _pick(w, qapp, row):
    from PyQt5.QtCore import QItemSelectionModel
    lw = w.ui.imageListWidget
    lw.selectionModel().setCurrentIndex(lw.model().index(row, 0), QItemSelectionModel.NoUpdate)
    qapp.processEvents()


@pytest.mark.gui
def test_the_overlay_shows_seven_elements_of_the_picked_point_only(window, qapp, tmp_path):
    w = _fitted(window, qapp, tmp_path)
    st, names = _state_names(w)
    assert names == [] and len(st['spectra']) == 3                    # Elements off: nothing new
    assert not any(s['colour'] == '#000000' for s in st['spectra'])
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    _pick(w, qapp, 1)
    st, names = _state_names(w)
    assert names == ['element %d' % e for e in range(1, 8)]
    els = [f for f in st['fits'] if f['name'].startswith('element')]
    assert [f['colour'].lower() for f in els] == [c.lower() for c in S.ELEMENT_COLOURS]
    assert len(st['spectra']) == 3 and st['detail']                  # DETAIL_MAX logic as before
    black = [k for k, s in enumerate(st['spectra']) if s['colour'] == '#000000']
    assert black == [1]                                              # the picked point's sum, black; the others as now
    first = [f['y'].copy() for f in els]
    _pick(w, qapp, 2)
    st, names = _state_names(w)
    assert [k for k, s in enumerate(st['spectra']) if s['colour'] == '#000000'] == [2]
    els2 = [f for f in st['fits'] if f['name'].startswith('element')]
    assert len(els2) == 7 and not np.allclose(els2[3]['y'], first[3])  # another point's elements
    # the seven are the point's own spectra: together they are the sum drawn
    tot = np.sum([f['y'] for f in els2], axis=0)
    assert np.allclose(tot, st['spectra'][2]['y'], rtol=1e-6, atol=1e-6)
    _switch(w, qapp, 'mcaShowElementsCheckBox', False)
    st, names = _state_names(w)
    assert names == [] and not any(s['colour'] == '#000000' for s in st['spectra'])


# ---- the Fit check "Elements" page ---------------------------------------------------------------------------------

def _tab_names(w):
    tabs = w.mcaSubTabs
    return tabs, [tabs.tabText(i) for i in range(tabs.count())]


@pytest.mark.gui
def test_the_elements_page_exists_only_with_the_preference(window, qapp, tmp_path):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=False)
    tabs, names = _tab_names(w)
    assert 'Elements' not in names
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    tabs, names = _tab_names(w)
    i = names.index('Elements')
    assert tabs.isTabVisible(i) and tabs.tabToolTip(i)
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert not tabs.isTabVisible(i)


@pytest.mark.gui
def test_the_elements_page_draws_eight_panels_and_a_click_opens_one_in_b(window, qapp, tmp_path, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    tabs, names = _tab_names(w)
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'].name == 'Elements'
    assert all(k in e['axes'] for k in ['e%d' % k for k in range(1, 8)] + ['s'])
    for k in range(1, 8):
        ax = e['axes']['e%d' % k]
        assert ('element %d' % k) in ax.get_title() and 'value' in ax.get_title()      # its flag in the title
        assert 'I =' in ''.join(t.get_text() for t in ax.texts) and ax.containers     # its data, its number as text
    sax = e['axes']['s']
    assert 'sum' in sax.get_title() and sax.containers and sax.lines                  # the sum: data and its fit
    pulls = e['axes']['s_pulls']
    assert pulls.lines or pulls.containers
    # a click on element 3's panel opens it in (b) of the Fit check
    bb = e['axes']['e3'].get_window_extent()
    ev = MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1)
    w.mcaCheckClicked(e, ev)
    qapp.processEvents()
    assert tabs.currentIndex() == 1
    b = w.mcaCheckPages[0]['axes']['b']
    assert 'element 3' in b.get_title() and b.containers
    # a pick of another spectrum goes back to the sum's own fit
    w.mcaCheckPick(w.mcaCheckPages[0], 1)
    assert 'element' not in w.mcaCheckPages[0]['axes']['b'].get_title()
    assert recorder.exceptions == []
