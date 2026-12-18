"""#570 task 4: the four views of the per-element fits, each with its switch: the spectra overlay of the picked point
(pyqtgraph panel), the result per element in the integrated pane, the ratio to the sum under it, and the Fit check
"Elements" page. Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path."""
import numpy as np
import pytest

import sweep
import test_gui_mca_elements as T
from lss_core import plotstyle as S

ELEMENT_SET = {'#e69f00', '#56b4e9', '#009e73', '#a08c00', '#0072b2', '#d55e00', '#cc79a7'}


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

def test_element_colours_are_okabe_ito_with_a_darker_yellow_without_black_and_apart_from_the_scans():
    assert len(S.ELEMENT_COLOURS) == 7 and len(set(S.ELEMENT_COLOURS)) == 7
    assert {c.lower() for c in S.ELEMENT_COLOURS} == ELEMENT_SET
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
def test_preference_off_draws_exactly_as_before(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path, on=False)
    assert w.mcaElementsData is None
    assert not any('combined' in l or l.startswith('element') for l in _labels(_iax(w)))
    assert len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 1
    assert recorder.exceptions == []


@pytest.mark.gui
def test_each_switch_hides_or_shows_its_curves(window, qapp, tmp_path, monkeypatch, recorder):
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
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_combined_curve_is_hollow(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    c = _curve(_iax(w), 'combined')
    d = w.mcaElementsData
    assert c.lines[0].get_markerfacecolor() == 'none' and c.lines[0].get_marker() not in ('None', None, '')
    assert np.allclose(c.lines[0].get_ydata(), d.combined_I)
    sumc = [x for x in _iax(w).containers if x.get_label().startswith('#0')][0]
    assert sumc.lines[0].get_markerfacecolor() != 'none'
    assert recorder.exceptions == []


# ---- the ratio panel -----------------------------------------------------------------------------------------------

@pytest.mark.gui
def test_the_ratio_panel_is_element_over_sum_with_errors_in_quadrature(window, qapp, tmp_path, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    canvas = w.ui.mcaIntPlotMplWidget.canvas
    before = _iax(w).get_position().bounds
    _no_fit(w, monkeypatch)
    _switch(w, qapp, 'mcaShowRatioCheckBox', True)
    assert len(canvas.fig.axes) == 2
    top, low = canvas.fig.axes
    assert top is _iax(w) and top.get_shared_x_axes().joined(top, low)
    assert not top.xaxis.get_tick_params(which='major')['labelbottom']
    assert low.xaxis.get_tick_params(which='major')['labelbottom']
    assert top.get_position().bounds != before and low.get_position().y1 <= top.get_position().y0 + 1e-9
    d = w.mcaElementsData
    # over the sum fitted the same way (fitbench's free fit of the sum, #570 task 4b), not Fit lines' sum
    S_, dS = d.total_I, d.total_dI
    assert np.isfinite(S_).all() and not np.allclose(S_, np.array(w.mcaIntData, float)[:, 3], rtol=1e-9)
    from lss_core import addendum      # the tooltip is short now (rule 9); its words are the entry's
    assert 'lss_core.fitcore.elements' in addendum.cached().entries['mca.show-ratio'].text
    assert _checkbox(w, 'mcaShowRatioCheckBox').property('addendum') == 'mca.show-ratio'
    assert [c.get_label() for c in low.containers] == ['element %d' % e for e in d.elements]
    for e, c in zip(d.elements, low.containers):
        r = d.each[e]['I'] / S_
        dr = np.abs(r) * np.hypot(d.each[e]['dI'] / d.each[e]['I'], dS / S_)
        assert np.allclose(c.lines[0].get_ydata(), r)
        assert c.lines[0].get_color().lower() == S.ELEMENT_COLOURS[e - 1].lower()
        segs = np.array(c.lines[2][0].get_segments())            # (points, 2 ends, xy)
        assert np.allclose(segs[:, 1, 1] - r, dr) and np.allclose(r - segs[:, 0, 1], dr)
        assert abs(r.mean() - T.SHARE[e - 1] / sum(T.SHARE)) < 0.01      # its share of the sum
    assert np.allclose(low.containers[0].lines[0].get_xdata(), _x(w))
    _switch(w, qapp, 'mcaShowRatioCheckBox', False)
    assert len(canvas.fig.axes) == 1 and _iax(w).get_position().bounds == before
    canvas.draw()
    assert _iax(w).xaxis.get_tick_params(which='major')['labelbottom']           # the x tick labels are back
    assert any(t.get_visible() and t.get_text() for t in _iax(w).get_xticklabels())
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_switch_redraws_only_what_it_affects(window, qapp, tmp_path, monkeypatch, recorder):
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
    assert recorder.exceptions == []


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
def test_the_overlay_shows_seven_elements_of_the_picked_point_only(window, qapp, tmp_path, recorder):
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
    assert recorder.exceptions == []


# ---- the Fit check "Elements" page ---------------------------------------------------------------------------------

def _tab_names(w):
    tabs = w.mcaSubTabs
    return tabs, [tabs.tabText(i) for i in range(tabs.count())]


def _page_texts(w, qapp, i):
    """The words drawn on the MCA sub-tab ``i``, shown as a user shows it: the MCA tab, then Spectra, then the sub-tab
    (a page marked for redrawing is drawn when it is shown)."""
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.mcaSubTabs.setCurrentIndex(0)
    qapp.processEvents()
    w.mcaSubTabs.setCurrentIndex(i)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e is not None and e['page'] is w.mcaSubTabs.widget(i)
    return [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]


@pytest.mark.gui
def test_the_elements_page_stays_with_the_per_element_fits_off_and_says_so(window, qapp, tmp_path, recorder):
    """#738 (the owner's spec, 2026-12-17): the per-element fits' switch no longer hides the element sub-tabs. They
    show for a file of several elements, on or off, and with the fits off say so (until then they went with it)."""
    import mcacheck
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=False, select=False)
    tabs, names = _tab_names(w)
    assert 'Elements' not in names                           # no file of elements listed yet
    sweep._select_scans(w, qapp, None)
    tabs, names = _tab_names(w)
    i = names.index('Elements')
    assert tabs.isTabVisible(i) and tabs.tabToolTip(i)
    assert tabs.isTabVisible(names.index('Element checks')) and tabs.isTabVisible(names.index('Compare presets'))
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    assert mcacheck.ELEMENTS_OFF in _page_texts(w, qapp, i)
    assert not w.mcaElementsViewOn()                         # what the fits and the overlays ask: still off
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    assert tabs.isTabVisible(i) and mcacheck.ELEMENTS_OFF not in _page_texts(w, qapp, i)
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert tabs.isTabVisible(i) and mcacheck.ELEMENTS_OFF in _page_texts(w, qapp, i)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_fit_check_finds_its_pages_by_widget_with_a_sub_tab_put_before_them(window, qapp, tmp_path, recorder):
    """#738: Fit setup goes after Spectra, before every layout's sub-tab. ``mcaCheckShown`` finds the page on show by
    its widget, so a page put in between shifts nothing (until then it read the page from the tab's position)."""
    import mcacheck
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    tabs = w.mcaSubTabs
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    assert tabs.indexOf(w.mcaFitSetup) == 1                  # Fit setup, put in by #738 Task 5a
    tabs.setCurrentWidget(w.mcaFitSetup)
    qapp.processEvents()
    assert w.mcaCheckShown() is None                         # a sub-tab of no layout
    tabs.setCurrentIndex(0)
    qapp.processEvents()
    assert w.mcaCheckShown() is None                         # Spectra
    shown = 0
    for e in w.mcaCheckPages:
        k = tabs.indexOf(e['page'])
        if tabs.isTabVisible(k):
            tabs.setCurrentIndex(k)
            qapp.processEvents()
            assert w.mcaCheckShown() is e, tabs.tabText(k)
            shown += 1
    assert shown >= 2
    first = w.mcaCheckPages[0]
    assert tabs.indexOf(first['page']) == 2 and first['layout'] is mcacheck.LAYOUTS[0]
    assert recorder.exceptions == []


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
    assert tabs.currentWidget() is w.mcaCheckPages[0]['page']
    b = w.mcaCheckPages[0]['axes']['b']
    assert 'element 3' in b.get_title() and b.containers
    # a pick of another spectrum goes back to the sum's own fit
    w.mcaCheckPick(w.mcaCheckPages[0], 1)
    assert 'element' not in w.mcaCheckPages[0]['axes']['b'].get_title()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_press_that_starts_a_zoom_or_a_pan_stays_on_the_elements_page(window, qapp, tmp_path, recorder):
    # #741 (the owner, 17 December: "The per-element plots can't be zoomed on without a forced switching back to the
    # fitting tab"): while the page's toolbar zooms or pans, a press is the toolbar's, not a pick
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    tabs, names = _tab_names(w)
    here = names.index('Elements')
    tabs.setCurrentIndex(here)
    qapp.processEvents()
    e = w.mcaCheckShown()
    tb = e['canvas'].toolbar
    assert tb is not None
    bb = e['axes']['e3'].get_window_extent()
    before = getattr(w, 'mcaCheckElement', None)
    for mode in (tb.zoom, tb.pan):
        mode()                                         # on
        assert str(tb.mode)
        w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2,
                                        (bb.y0 + bb.y1) / 2, 1))
        qapp.processEvents()
        assert tabs.currentIndex() == here and getattr(w, 'mcaCheckElement', None) == before
        mode()                                         # off again
    assert not str(tb.mode)
    w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1))
    qapp.processEvents()
    assert tabs.currentWidget() is w.mcaCheckPages[0]['page'] and w.mcaCheckElement == 3     # no tool on: (b)
    assert recorder.exceptions == []


# ---- review round: the method in every view, fits kept, the preference off, zoom, the page's controls ---------------

@pytest.mark.gui
def test_the_method_is_named_in_every_view(window, qapp, tmp_path, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    m = w.mcaElementsData.method
    assert m == T.METHOD
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    _switch(w, qapp, 'mcaShowRatioCheckBox', True)
    assert m in _iax(w).get_legend().get_title().get_text()                   # the result pane
    top, low = w.ui.mcaIntPlotMplWidget.canvas.fig.axes
    assert low.get_legend().get_title().get_text() == m                       # the ratio panel
    assert m in w.mcaSpectra.state()['title']                                 # the overlay
    tabs, names = _tab_names(w)
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert m in e['canvas'].figure._suptitle.get_text()                       # the Elements page
    e['canvas'].draw()
    bb = e['axes']['e3'].get_window_extent()
    w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1))
    assert m in w.mcaCheckPages[0]['axes']['b'].get_title()                   # (b) of an element
    assert recorder.exceptions == []


@pytest.mark.gui
def test_elements_keep_their_fits_and_the_page_draws_them_with_pulls(window, qapp, tmp_path, recorder):
    import pickle
    from matplotlib.backend_bases import MouseEvent
    from lss_core import mcaelements_store as store
    w = _fitted(window, qapp, tmp_path)
    d = w.mcaElementsData
    assert len(d.total_results) == 3 and all(r is not None for r in d.total_results)
    for e in d.elements:
        res = d.each[e]['results']
        assert len(res) == 3 and all(r is not None and hasattr(r, 'model') for r in res)
        pickle.dumps(res)                                                     # they come back from the worker
    arr, _cols = store.long_rows(d)
    back = store.from_long(arr, method=d.method)                              # the workbook holds numbers only
    assert all(back.each[e].get('results') is None for e in back.elements)
    tabs, names = _tab_names(w)
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    e = w.mcaCheckShown()
    for k in range(1, 8):
        ax, rax = e['axes']['e%d' % k], e['axes']['e%d_pulls' % k]
        assert [l for l in ax.lines if l.get_color() == 'k'] and rax.containers, k   # its fit curve and its pulls
    e['canvas'].draw()
    bb = e['axes']['e2_pulls'].get_window_extent()                            # a click on the pulls strip counts
    w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1))
    b = w.mcaCheckPages[0]['axes']
    assert 'element 2' in b['b'].get_title() and [l for l in b['b'].lines if l.get_color() == 'k']
    assert b['pulls'].containers
    assert 'no fit curve' not in ''.join(t.get_text() for t in b['pulls'].texts)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_turning_the_preference_off_removes_the_views(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    _switch(w, qapp, 'mcaShowRatioCheckBox', True)
    assert len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 2
    assert [s for s in w.mcaSpectra.state()['spectra'] if s['colour'] == '#000000']
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert len(w.ui.mcaIntPlotMplWidget.canvas.fig.axes) == 1
    labels = _labels(_iax(w))
    assert not any('combined' in l or l.startswith('element') for l in labels) and labels
    st = w.mcaSpectra.state()
    assert not [s for s in st['spectra'] if s['colour'] == '#000000']
    assert not [f for f in st['fits'] if f['name'].startswith('element')]
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_switch_keeps_the_users_zoom(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    ax = _iax(w)
    lo, hi = ax.get_xlim()
    ax.set_xlim(lo + 0.3 * (hi - lo), hi - 0.3 * (hi - lo))
    ax.set_ylim(0.0, 1.0)
    zoom = (ax.get_xlim(), ax.get_ylim())
    _switch(w, qapp, 'mcaShowCombinedCheckBox', False)
    ax = _iax(w)
    assert (ax.get_xlim(), ax.get_ylim()) == zoom
    ax.set_autoscale_on(True)
    _switch(w, qapp, 'mcaShowCombinedCheckBox', True)
    assert _iax(w).get_xlim() != zoom[0] or _iax(w).get_ylim() != zoom[1]      # not zoomed: autoscaled as before
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_elements_page_has_its_own_spin_box_and_no_hidden_controls(window, qapp, tmp_path, recorder):
    from PyQt5.QtWidgets import QDoubleSpinBox, QPushButton, QSpinBox
    w = _fitted(window, qapp, tmp_path)
    page = w.mcaCheckPages[1]['page']
    box = page.findChild(QSpinBox, 'mcaCheckSpectrumSpinBox1')
    assert box is not None and 'eight panels' in box.toolTip() and 'single-fit' not in box.toolTip()
    assert page.findChild(QPushButton, 'mcaCheckPlayPushButton1') is None
    assert page.findChild(QDoubleSpinBox, 'mcaCheckPartnerSpinBox1') is None
    assert w.mcaCheckPages[0]['play'] is not None and w.mcaCheckPages[0]['half'] is not None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_no_view_names_the_stand_in_and_every_one_names_fitbenchs_method(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    m = w.mcaElementsData.method
    assert m == T.METHOD and m.startswith('the sum free, then each element from it')
    _switch(w, qapp, 'mcaShowElementsCheckBox', True)
    _switch(w, qapp, 'mcaShowRatioCheckBox', True)
    tabs, names = _tab_names(w)
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    e = w.mcaCheckShown()
    top, low = w.ui.mcaIntPlotMplWidget.canvas.fig.axes
    texts = [_iax(w).get_legend().get_title().get_text(), low.get_legend().get_title().get_text(),
             w.mcaSpectra.state()['title'], e['canvas'].figure._suptitle.get_text()]
    for t in texts:
        assert m in t and 'stand-in' not in t, t
    from lss_core import addendum      # the tooltips are short now (rule 9); the words are in the entries
    tips = [addendum.cached().entries[k].text for k in ('mca.show-combined', 'mca.show-ratio')]
    assert all('stand-in' not in t and 'the fit code' in t for t in tips)
    assert all('stand-in' not in _checkbox(w, n).toolTip() for n in ('mcaShowCombinedCheckBox', 'mcaShowRatioCheckBox'))
    assert 'the fit code' in e['axes']['s'].get_title()                 # the sum's panel: fitbench's free fit of it
    assert all('stand-in' not in m_ for m_ in recorder.messages)
    assert recorder.exceptions == []


def test_the_elements_page_titles_show_fitbenchs_words_and_name_the_summing_cost():
    import mcacheck
    t = mcacheck._flag_text(dict(flag=0, centre_offset=0.003, summing_cost=0.12,
                                 words=['at its bound: fwhm', 'pulled: the centre and width are mostly the pull\'s '
                                        '(a weak line; 80 % and 90 % of their information)']))
    assert 'centre +3 eV' in t and 'at its bound: fwhm' in t and 'pulled' in t
    assert 'summing cost 0.12' in t and 'reduced \u03c7\u00b2 excess' in t
    assert 'information' not in t                         # the long words short in a panel's title
    from lss_core import addendum
    assert 'reduced \u03c7\u00b2 excess of the sum minus that of the elements' in \
        addendum.cached().entries[mcacheck.ELEMENTS.key].text
    assert mcacheck._flag_text(dict(flag=1)) == 'no value'


@pytest.mark.gui
def test_the_per_element_row_names_fitbenchs_method(window, qapp, recorder):
    """The switch was Preferences' row until #738 Task 5b; it is the Fit setup sub-tab's Checks and output row since,
    pointing at that part's entry, and the per-element fits' own entry keeps the method's words."""
    from PyQt5.QtWidgets import QCheckBox
    assert window.buildPreferences().findChild(QCheckBox, 'prefMcaElementsCheckBox') is None
    c = window.mcaFitSetup.control('checks.elements')
    assert c.parentWidget().layout().labelForField(c).text().startswith('Per-element fits')
    # #647 (the manual's Addendum): the explanation moved from the tooltip to the control's entry
    from lss_core import addendum
    text = addendum.cached().entries['prefs.per-element-fits'].text
    assert 'lss_core.fitcore.elements' in text and 'stand-in' not in text
    assert 'fitSetup_checks_elements' in addendum.cached().entries['prefs.per-element-fits'].controls
    assert c.property('addendum') == 'mca.fit-setup.checks'
    assert recorder.exceptions == []


# ---- final review: kept fits of other spectra are not drawn; the views say so --------------------------------------

@pytest.mark.gui
def test_the_elements_page_and_b_say_fit_lines_again_for_other_spectra(window, qapp, tmp_path, recorder):
    """Final review I1 (the reviewer's probe 1): fit all seven, then Centre: the page and (b) draw no kept fit, say
    'fit lines again for these spectra', and give the why in their tooltip; all seven again, they draw it again."""
    AGAIN = 'fit lines again for these spectra'
    from matplotlib.backend_bases import MouseEvent
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    tabs, names = _tab_names(w)
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    e = w.mcaCheckShown()
    w.mcaCheckChanged()
    for k in range(1, 8):
        ax = e['axes']['e%d' % k]
        assert [t.get_text() for t in ax.texts] == [AGAIN] and not ax.containers, k
    assert not e['axes']['s'].lines
    sup = e['canvas'].figure._suptitle
    assert sup is None or sup.get_text() == ''                             # no method named over no fit
    assert 'elements' in e['canvas'].toolTip() and 'Fit lines again' in e['canvas'].toolTip()
    e['canvas'].draw()
    bb = e['axes']['e3'].get_window_extent()
    w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1))
    qapp.processEvents()
    first = w.mcaCheckPages[0]
    b = first['axes']['b']
    assert [t.get_text() for t in b.texts] == [AGAIN] and 'element 3' not in b.get_title()
    assert 'elements' in first['canvas'].toolTip()
    w.mcaCheckPick(first, 0)                                               # a spectrum picked: the sum's own fit
    assert first['canvas'].toolTip() == ''
    # all seven again: the kept fits are of these spectra again
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    tabs.setCurrentIndex(names.index('Elements'))
    qapp.processEvents()
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    assert 'I =' in ''.join(t.get_text() for t in e['axes']['e3'].texts)
    assert T.METHOD in e['canvas'].figure._suptitle.get_text() and e['canvas'].toolTip() == ''
    assert recorder.exceptions == []
