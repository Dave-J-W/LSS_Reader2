"""#570 meta tabs, task 2: the MCA tab's "Element checks" sub-tab (views.mcameta), two pages picked in a page picker,
drawn from the per-element result the window keeps (lss_core.mcameta.element_checks); no fit is run to draw them.
Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path.

The Alternative fits' tests were replaced by tests/test_gui_mca_compare.py (#636 §4)."""
import numpy as np
import pytest

import mcacheck
import sweep
import synth
import test_gui_mca_elements as T
from lss_core import mcameta
from lss_core import plotstyle as S
from views import mcameta as MV

NAME = 'Element checks'
ALT = 'Compare presets'
NONE_YET = 'Fit lines with the per-element fits on makes these'


def _names(w):
    tabs = w.mcaSubTabs
    return tabs, [tabs.tabText(i) for i in range(tabs.count())]


def _fitted(window, qapp, tmp_path):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    T._fit(w, qapp)
    return w


def _show(w, qapp):
    tabs, names = _names(w)
    tabs.setCurrentIndex(names.index(NAME))
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e is not None and e['pages'] == MV.ELEMENT_CHECKS
    return e


def _picker(w):
    from PyQt5.QtWidgets import QComboBox
    return w.findChild(QComboBox, 'mcaMetaPagePicker0')


def _line(ax, label):
    found = [l for l in ax.lines if l.get_label() == label]
    assert len(found) == 1, (label, [l.get_label() for l in ax.lines])
    return found[0]


def _title(e):
    """The figure title, its wrapping undone (the method's name is long)."""
    return ' '.join(e['canvas'].figure._suptitle.get_text().split())


def _texts(e):
    return [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]


def _no_fit(w, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError('drawing a page must not run a fit')
    monkeypatch.setattr(w, 'runInBackground', refuse)


def _ref(w):
    return mcameta.element_checks(w.mcaElementsPaired(), np.asarray(w.mcaIntData, float))


@pytest.mark.gui
def test_the_sub_tab_shows_exactly_with_the_elements_page_after_the_others(window, qapp, tmp_path, recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=False)
    tabs, names = _names(w)
    # a file of several elements with the per-element fits off: shown, with Elements (#738, the owner's spec of
    # 2026-12-17; until then hidden)
    assert tabs.isTabVisible(names.index(NAME)) and tabs.isTabVisible(names.index('Elements'))
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    tabs, names = _names(w)
    # the existing sub-tabs keep their order and names; this one comes after every one of them (and Compare presets,
    # #636 §4, after it)
    assert names == ['Spectra', 'Fit setup'] + [l.name for l in mcacheck.LAYOUTS] + ['Elements', NAME, ALT]     # Fit setup: #738
    i = names.index(NAME)
    assert tabs.isTabVisible(i) and tabs.isTabVisible(names.index('Elements'))
    from lss_core import addendum
    from views import addendumtip
    assert tabs.tabToolTip(i).startswith(MV.TIP + addendumtip.SEP) and w.mcaMetaPage['page'].property('addendum') == \
        MV.TIP_KEY                                           # the long words moved to the entry
    tip = addendum.cached().entries[MV.TIP_KEY].text
    assert 'pile-up' in tip and '±2' in tip and 'gain or offset' in tip
    p = _picker(w)
    assert p is not None and [p.itemText(k) for k in range(p.count())] == [
        'Elements against the sum', 'Does the sum lose anything?']
    assert p.toolTip().startswith(MV.PICK_TIP + addendumtip.SEP)
    assert all(n in addendum.cached().entries['exp.fluo.meta-page'].text
               for n in ('Elements against the sum', 'Does the sum lose anything?'))
    from PyQt5.QtCore import Qt
    # each page's why: one short sentence and the pointer to its entry (#719), which holds the long text
    assert [p.itemData(k, Qt.ToolTipRole) for k in range(2)] == [MV.VS_SUM.item_tip(), MV.SUM_LOSS.item_tip()]
    assert all(l.item_tip().startswith(l.tip + addendumtip.SEP) and l.key in addendum.cached().entries
               and not addendum.too_long(l.tip) for l in MV.ELEMENT_CHECKS)
    page_text = addendum.cached().entries[MV.VS_SUM.key].text
    assert 'its bound or was pulled' in page_text and 'FWHM' in page_text
    assert 'does not vary' in tip and 'toward' not in tip + page_text
    e = w.mcaMetaPage
    assert e is w.mcaCheckPages[-2]                                         # Compare presets' entry is last
    assert e['pick'] is None and e['play'] is None and e['half'] is None    # pages along the scan: no spin box
    assert w.mcaCheckPages[1]['layout'] is mcacheck.ELEMENTS                # the Elements page where it was
    # the per-element fits off: both stay and say so (#738, the owner's spec of 2026-12-17; until then they went)
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert tabs.isTabVisible(i) and tabs.isTabVisible(names.index('Elements'))
    assert mcacheck.ELEMENTS_OFF in _texts(_show(w, qapp))
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_sub_tab_is_hidden_for_a_single_element_file(window, qapp, tmp_path, recorder):
    dataset = synth.make_dataset(tmp_path / 'one')
    w = window
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    tabs, names = _names(w)
    assert NAME not in names or not tabs.isTabVisible(names.index(NAME))
    assert recorder.exceptions == []


@pytest.mark.gui
def test_before_fit_lines_the_pages_say_what_makes_them(window, qapp, tmp_path, recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    e = _show(w, qapp)
    assert NONE_YET in _texts(e)
    _picker(w).setCurrentIndex(1)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert NONE_YET in _texts(e)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_both_pages_draw_the_element_checks_series(window, qapp, tmp_path, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    _no_fit(w, monkeypatch)
    e = _show(w, qapp)
    assert e['layout'] is MV.VS_SUM
    ref = _ref(w)
    assert not ref['missing']
    m = w.mcaElementsData.method
    assert m and m in _title(e)
    ax = e['axes']
    # the combo's default is Energy, which the synthetic file holds at 10 keV throughout: drawn against the frame,
    # and the label says why (review fix 2)
    assert w.ui.mcaXAxisComboBox.currentIndex() == 2 and np.ptp(ref['x']['energy']) == 0
    x = ref['x']['frame']
    assert ax['chi2'].get_xlabel() == 'Frame (the energy does not vary)'
    for k in range(1, 8):
        colour = S.ELEMENT_COLOURS[k - 1]
        for name, key in (('offset', 'offset_ev'), ('fwhm', 'fwhm_ev'), ('chi2', 'chi2')):
            line = _line(ax[name], 'element %d' % k)
            assert np.allclose(line.get_xdata(), x)
            assert np.allclose(line.get_ydata(), ref[key][k], equal_nan=True), (k, name)
            assert line.get_color() == colour
        assert np.isfinite(ref['fwhm_ev'][k]).all()
    for name, key in (('fwhm', 'sum_fwhm_ev'), ('chi2', 'sum_chi2')):
        sline = [l for l in ax[name].lines if l.get_color() == 'k']
        assert len(sline) == 1 and np.allclose(sline[0].get_ydata(), ref[key])
    assert ax['chi2'].get_yscale() == 'log'
    assert any(np.allclose(l.get_ydata(), 0.0) for l in ax['offset'].lines if l.get_label().startswith('_'))
    assert any(np.allclose(l.get_ydata(), 1.0) for l in ax['chi2'].lines if l.get_label().startswith('_'))
    leg = ax['key'].get_legend()                                         # one legend, in its strip under the panels
    assert leg is not None and getattr(leg, '_ncols', 4) == 4 and not ax['key'].axison
    assert not any(ax[n].get_legend() for n in MV.PANELS) and not e['canvas'].figure.legends
    labels = [t.get_text() for t in leg.get_texts()]
    assert ['element %d' % k for k in range(1, 8)] == labels[:7] and 'sum' in labels[7]
    # the x axis follows the MCA tab's where it varies (the synthetic Qz does)
    assert np.ptp(ref['x']['q']) > 0
    for k, key in enumerate(('frame', 'q')):
        w.ui.mcaXAxisComboBox.setCurrentIndex(k)
        qapp.processEvents()
        e = w.mcaCheckShown()
        assert np.allclose(_line(e['axes']['fwhm'], 'element 3').get_xdata(), ref['x'][key])
        assert e['axes']['chi2'].get_xlabel() == MV.XLABELS[key]
    # page 2, from the picker
    _picker(w).setCurrentIndex(1)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'] is MV.SUM_LOSS and set(e['axes']) == {'loss', 'cost'}
    loss, cost = e['axes']['loss'], e['axes']['cost']
    le = _line(loss, '7 added − the sum\'s free fit, in its error')
    ls = _line(loss, 'the sum\'s free fit − Fit lines\' sum, in Fit lines\' error')
    assert np.allclose(le.get_ydata(), ref['loss_elements'], equal_nan=True)
    assert np.allclose(ls.get_ydata(), ref['loss_sum'], equal_nan=True) and np.isfinite(ref['loss_sum']).all()
    sc = _line(cost, MV.COST)
    assert np.allclose(sc.get_ydata(), ref['summing_cost'], equal_nan=True)
    assert cost.get_ylabel() == 'summing cost (reduced chi2 excess, sum − elements)'
    spans = sorted((p.get_y(), p.get_y() + p.get_height()) for p in loss.patches)
    assert np.allclose(spans, [(-2.0, 2.0), (-1.0, 1.0)])                      # the +-2 and +-1 bands
    legend = [t.get_text() for t in loss.get_legend().get_texts()]
    assert le.get_label() in legend and ls.get_label() in legend and MV.COST in legend
    assert m in _title(e) and _title(e).startswith('Does the sum lose anything?')
    # back to page 1: drawn again on the rebuilt axes
    _picker(w).setCurrentIndex(0)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'] is MV.VS_SUM and _line(e['axes']['offset'], 'element 1')
    assert recorder.exceptions == []


@pytest.mark.gui
def test_marked_points_are_drawn_open(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    d = w.mcaElementsData
    P = len(d.frame)
    for e in d.each:     # only the two marks set here: the fit's own left out (since #773 the synthetic file's element
        d.each[e]['words'] = [[] for _ in range(P)]      # 6 ends with its tail length on its bound at its last point)
    d.each[2]['words'] = [['pulled: centre']] + [[] for _ in range(P - 1)]
    d.each[5]['words'] = [[] for _ in range(P - 1)] + [['at its bound: fwhm']]
    e = _show(w, qapp)
    w.mcaCheckChanged()
    ref = _ref(w)
    assert ref['marked'][2].tolist() == [True] + [False] * (P - 1)
    for name, key in (('offset', 'offset_ev'), ('fwhm', 'fwhm_ev'), ('chi2', 'chi2')):
        ax = e['axes'][name]
        opened = [l for l in ax.lines if l.get_markerfacecolor() == 'none']
        by = {l.get_color(): l for l in opened}
        assert set(by) == {S.ELEMENT_COLOURS[1], S.ELEMENT_COLOURS[4]}, name
        assert np.allclose(by[S.ELEMENT_COLOURS[1]].get_ydata(), ref[key][2][:1])
        assert np.allclose(by[S.ELEMENT_COLOURS[4]].get_ydata(), ref[key][5][-1:])
        main = _line(ax, 'element 2')
        assert main.get_markerfacecolor() == S.ELEMENT_COLOURS[1]           # the others filled
        assert list(main.get_markevery()) == [False] + [True] * (P - 1)
        for k in (1, 3, 4, 6, 7):                   # every element not flagged here drawn closed at every point
            assert list(_line(ax, 'element %d' % k).get_markevery()) == [True] * P, (name, k)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_result_with_no_centres_or_widths_asks_for_fit_lines_again(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    d = w.mcaElementsData
    P = len(d.frame)
    for e_ in d.elements:
        for k in ('centre', 'fwhm', 'chi2_dof'):
            d.each[e_][k] = np.full(P, np.nan)
    for k in ('total_centre', 'total_fwhm', 'total_chi2'):
        setattr(d, k, np.full(P, np.nan))
    e = _show(w, qapp)
    w.mcaCheckChanged()
    assert 'this saved result has no centres or widths: ' + mcacheck.AGAIN in _texts(e)
    assert not [l for l in e['axes']['fwhm'].lines if l.get_label().startswith('element')]
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stale_selection_says_fit_lines_again_and_why(window, qapp, tmp_path, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    e = _show(w, qapp)
    w.mcaCheckChanged()
    assert mcacheck.AGAIN in _texts(e)
    assert not [l for ax in e['canvas'].figure.axes for l in ax.lines if l.get_label().startswith('element')]
    sup = e['canvas'].figure._suptitle
    assert sup is None or sup.get_text() == ''
    assert 'elements' in e['canvas'].toolTip() and 'Fit lines again' in e['canvas'].toolTip()
    _picker(w).setCurrentIndex(1)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert mcacheck.AGAIN in _texts(e) and not e['axes']['loss'].lines
    # all seven again: drawn again, the tooltip cleared
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    e = _show(w, qapp)
    w.mcaCheckChanged()
    assert _line(e['axes']['loss'], MV.LOSS_ELEMENTS) and e['canvas'].toolTip() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_click_on_a_page_does_nothing(window, qapp, tmp_path, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    e = _show(w, qapp)
    tabs = w.mcaSubTabs
    i = tabs.currentIndex()
    e['canvas'].draw()
    bb = e['axes']['fwhm'].get_window_extent()
    w.mcaCheckClicked(e, MouseEvent('button_press_event', e['canvas'], (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, 1))
    qapp.processEvents()
    assert tabs.currentIndex() == i
    assert recorder.exceptions == []


# ---- review round 1: hover words, the paths a page without a spin box goes through -------------------------------

@pytest.mark.gui
def test_hover_over_a_point_gives_fitbenchs_words_and_nothing_far_away(window, qapp, tmp_path, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    d = w.mcaElementsData
    P = len(d.frame)
    d.each[2]['words'] = [['pulled: centre']] + [[] for _ in range(P - 1)]
    e = _show(w, qapp)
    w.mcaCheckChanged()
    e['canvas'].draw()
    ref = _ref(w)
    x = ref['x']['frame']

    def pixel(name, k, i):
        return e['axes'][name].transData.transform((x[i], ref[MV.PANEL_KEYS[name]][k][i]))

    def gap(name):          # element 2's first point from every other element's first point, in pixels
        p = pixel(name, 2, 0)
        return min(np.hypot(*(pixel(name, k, 0) - p)) for k in range(1, 8) if k != 2)

    name = max(MV.PANELS, key=gap)
    assert gap(name) > 6.0, 'no panel where element 2 stands apart'
    px, py = pixel(name, 2, 0)
    ev = MouseEvent('motion_notify_event', e['canvas'], px + 1, py - 1)
    assert ev.inaxes is e['axes'][name]
    text = MV.point_words(e['axes'], e['state'], ev)
    assert text.startswith('element 2, frame 1') and 'pulled: centre' in text
    w.mcaMetaHover(e, ev)                                                   # shown with QToolTip
    assert e['hoverTip'] and e['canvas'].toolTip() == ''                   # the canvas's own tooltip untouched
    bb = e['axes'][name].get_window_extent()
    far = MouseEvent('motion_notify_event', e['canvas'], bb.x0 + 2, bb.y1 - 2)
    assert MV.point_words(e['axes'], e['state'], far) == ''
    w.mcaMetaHover(e, far)
    assert not e['hoverTip']
    assert recorder.exceptions == []


@pytest.mark.gui
def test_live_fits_play_and_a_row_click_with_the_page_on_show(window, qapp, tmp_path, recorder):
    w = _fitted(window, qapp, tmp_path)
    cur = w.mcaFitsCurrent()
    nums, fit = cur['nums'], cur['each'][0]
    e = _show(w, qapp)
    # Fit lines' live fits arrive while the page is on show: the page has no spin box to step, and stays as it is
    w.mcaLiveStart(nums)
    w.mcaLiveFits([('fit', 0, fit)])
    qapp.processEvents()
    assert w.mcaCheckShown() is e and e['pick'] is None
    w.mcaLiveEnd(redraw=True)
    assert _line(e['axes']['fwhm'], 'element 1')
    # play after Fit lines: nothing to step through here
    w.mcaCheckChanged(play=True)
    qapp.processEvents()
    assert w.mcaCheckShown() is e and not w.mcaCheckTimer.isActive()
    assert _line(e['axes']['fwhm'], 'element 1')
    # a click on a result row brings the Fit check forward with that spectrum
    w.mcaIntRowClicked(1)
    qapp.processEvents()
    assert w.mcaSubTabs.currentWidget() is w.mcaCheckPages[0]['page'] and w.mcaCheckPicked == 1
    assert recorder.exceptions == []
