"""#570 meta tabs, task 2: the MCA tab's "Element checks" sub-tab (views.mcameta), two pages picked in a page picker,
drawn from the per-element result the window keeps (lss_core.mcameta.element_checks); no fit is run to draw them.
Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path.

Task 4: the "Alternative fits" sub-tab, its button "Fit alternatives" and five pages, with a test fake of fitbench's
fit_candidates_series (test_mcameta's, given residuals, words and shape parameters here); lss_core.fitcore.shapes is
not here before gidder's sync, and without it the button is off and the pages wait."""
import threading

import numpy as np
import pytest

import mcacheck
import sweep
import synth
import test_gui_mca_elements as T
import test_mcameta as TM
from lss_core import mcameta
from lss_core import plotstyle as S
from views import mcameta as MV

NAME = 'Element checks'
ALT = 'Alternative fits'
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
    assert NAME not in names or not tabs.isTabVisible(names.index(NAME))
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    tabs, names = _names(w)
    # the existing sub-tabs keep their order and names; this one comes after every one of them (task 4: and the
    # Alternative fits after it)
    assert names == ['Spectra'] + [l.name for l in mcacheck.LAYOUTS] + ['Elements', NAME, ALT]
    i = names.index(NAME)
    assert tabs.isTabVisible(i) and tabs.isTabVisible(names.index('Elements'))
    tip = tabs.tabToolTip(i)
    assert 'pile-up' in tip and '±2' in tip and 'gain or offset' in tip
    p = _picker(w)
    assert p is not None and [p.itemText(k) for k in range(p.count())] == [
        'Elements against the sum', 'Does the sum lose anything?']
    assert all(n in p.toolTip() for n in ('Elements against the sum', 'Does the sum lose anything?'))
    from PyQt5.QtCore import Qt
    assert [p.itemData(k, Qt.ToolTipRole) for k in range(2)] == [MV.VS_SUM.tip, MV.SUM_LOSS.tip]   # each page's why
    assert 'does not vary' in tip and 'toward' not in tip + MV.VS_SUM.tip
    e = w.mcaMetaPage
    assert e is w.mcaCheckPages[-2]                                         # the Alternative fits' entry is last
    assert e['pick'] is None and e['play'] is None and e['half'] is None    # pages along the scan: no spin box
    assert w.mcaCheckPages[1]['layout'] is mcacheck.ELEMENTS                # the Elements page where it was
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert not tabs.isTabVisible(i) and not tabs.isTabVisible(names.index('Elements'))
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
        assert list(_line(ax, 'element 1').get_markevery()) == [True] * P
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
    assert w.mcaSubTabs.currentIndex() == 1 and w.mcaCheckPicked == 1
    assert recorder.exceptions == []


# ---- task 4: the Alternative fits sub-tab ---------------------------------------------------------------------------

CURVE_RATES = np.linspace(0.0, 0.2, 21)


def rich_fake(x, ys, *, window, rates_mcps=None, kinds=TM.FAKE_KINDS, progress=None, stop=None, gate=None,
              curves=False):
    """A test fake of fitbench's fit_candidates_series: test_mcameta's fake, its fits given here a model off the data
    by a shape's own factor, Pearson residuals over the window, the runs and even/odd numbers, words, and shape
    parameters (no tail on the Gaussian; tail_share at its bound for 'tail' at point 1). ``gate``: dict(reached, go)
    of threading Events: after point 1 the fake sets ``reached`` and waits for ``go`` (a Stop pressed exactly then).
    ``curves``: a rate curve (``rate_curve[kind][key] = (rates, values)``) for 'tail' and 'tails2' tail_share; else
    none, as fitbench gives none with fewer than 5 points free."""
    def step(i, n):
        progress(i, n)
        if gate is not None and i == 1:
            gate['reached'].set()
            assert gate['go'].wait(30), 'the test never pressed Stop'
    cs = TM.fake_fit_candidates_series(x, ys, window=window, rates_mcps=rates_mcps, kinds=kinds,
                                       progress=step if progress is not None else None, stop=stop)
    if curves:
        cs.rate_curve = {kind: dict(tail_share=(CURVE_RATES, 0.1 + 0.05 * k + 0.2 * CURVE_RATES))
                         for k, kind in enumerate(kinds) if kind in ('tail', 'tails2')}
    x = np.asarray(x, float)
    inw = (x >= window[0]) & (x <= window[1])
    for i, p in enumerate(cs.points):
        for k, kind in enumerate(kinds):
            f = p[kind]
            if f is None:
                continue
            y = np.asarray(ys[i], float)
            f.model = y * (1.0 + 0.01 * k) + 1.0
            f.pearson = (y[inw] - f.model[inw]) / np.sqrt(np.maximum(f.model[inw], 1.0))
            f.r1, f.runs_z = 0.05 * k, 0.2 * k
            f.even, f.odd, f.pairs = 10.0 + k, 9.0, float(inw.sum() // 2)
            f.words = ['fake words %s %d' % (kind, i + 1)]
            if kind != 'gauss':
                f.params = dict(tail_share=0.1 + 0.05 * k + 0.01 * i, tail_length=0.05 + 0.01 * k, voigt_gamma=0.002)
                if kind == 'mixtail':
                    f.params['broad_share'] = 0.3 + 0.01 * i
                if kind == 'tails2':
                    f.params['step_over_peak'] = 0.002 * (i + 1)
            f.at_bound = ['tail_share'] if (kind == 'tail' and i == 0) else []
    return cs


@pytest.fixture
def shapes(monkeypatch):
    """The test fake in place of lss_core.fitcore.shapes (raising=False: the module is not here before the sync)."""
    import functools
    import sys
    import types
    import lss_core.fitcore
    mod = types.ModuleType('lss_core.fitcore.shapes')
    mod.fit_candidates_series = rich_fake
    mod.use = lambda **kw: setattr(mod, 'fit_candidates_series', functools.partial(rich_fake, **kw))
    monkeypatch.setitem(sys.modules, 'lss_core.fitcore.shapes', mod)
    monkeypatch.setattr(lss_core.fitcore, 'shapes', mod, raising=False)
    return mod


@pytest.fixture
def no_shapes(monkeypatch):
    """No lss_core.fitcore.shapes (as before gidder's sync, whatever is there now)."""
    import sys
    import lss_core.fitcore
    monkeypatch.setitem(sys.modules, 'lss_core.fitcore.shapes', None)      # its import fails
    monkeypatch.delattr(lss_core.fitcore, 'shapes', raising=False)


def _alt_show(w, qapp):
    tabs, names = _names(w)
    tabs.setCurrentIndex(names.index(ALT))
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e is not None and e['pages'] == MV.ALTERNATIVES
    return e


def _alt_picker(w):
    from PyQt5.QtWidgets import QComboBox
    return w.findChild(QComboBox, 'mcaMetaPagePicker1')


def _button(w):
    from PyQt5.QtWidgets import QPushButton
    return w.findChild(QPushButton, 'mcaFitAlternativesPushButton')


def _alt_page(w, qapp, k):
    _alt_picker(w).setCurrentIndex(k)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'] is MV.ALTERNATIVES[k]
    return e


def _run(w, qapp, wrap=None):
    """Press "Fit alternatives", runInBackground wrapped to see what it is given; the calls."""
    calls = []
    real = w.runInBackground

    def spy(label, fn, *a, **k):
        calls.append((label, fn, a, k))
        if wrap is not None:
            return wrap(real, label, fn, *a, **k)
        return real(label, fn, *a, **k)
    w.runInBackground = spy
    try:
        _button(w).click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    return calls


@pytest.mark.gui
def test_without_fitbenchs_function_the_button_is_off_and_the_pages_wait(window, qapp, tmp_path, no_shapes,
                                                                          recorder):
    w = _fitted(window, qapp, tmp_path)
    tabs, names = _names(w)
    assert names[-1] == ALT and tabs.isTabVisible(names.index(ALT))
    e = _alt_show(w, qapp)
    b = _button(w)
    assert b is not None and not b.isEnabled() and mcameta.WAITS in b.toolTip() and b.text() == 'Fit alternatives'
    p = _alt_picker(w)
    assert [p.itemText(k) for k in range(p.count())] == [l.name for l in MV.ALTERNATIVES] == [
        'One point', 'Along the scan', 'Shape against rate', 'Misfit against counts', 'Fit health']
    for k in range(5):
        e = _alt_page(w, qapp, k)
        assert MV.ALT_WAITS in _texts(e) and mcameta.WAITS in MV.ALT_TIP      # short on screen, the why in the tip
        assert len(MV.ALT_WAITS.split()) <= 5
        assert not [l for ax in e['canvas'].figure.axes for l in ax.lines if not l.get_label().startswith('_')]
        assert not [ax.patches for ax in e['canvas'].figure.axes if ax.patches]          # no bars, no bands
    calls = _run(w, qapp)                                     # a click on the disabled button does nothing
    assert calls == [] and w.mcaAlternativesData is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_button_runs_fitbenchs_job_on_fit_lines_spectra(window, qapp, tmp_path, shapes, recorder):
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    e = _alt_show(w, qapp)
    b = _button(w)
    assert b.isEnabled() and b.toolTip() == MV.ALT_BUTTON_TIP
    assert MV.ALT_NONE_YET in _texts(e)
    nums = w.mcaFitsCurrent()['nums']
    calls = _run(w, qapp)
    assert [c[0] for c in calls] == ['Fit alternatives'] and calls[0][1] is procjob.fit_alternatives_job
    _, _, args, kw = calls[0]
    assert kw == dict(process=True, soft_stop_s=procjob.SOFT_STOP_S, keep_task=True)    # the soft stop: Stop keeps
    #                                                                       the points; the task says if it stopped
    x, ys, window_, rates = args
    assert np.allclose(x, w.mcaKeV(nums[0])[:, 0]) and len(ys) == len(nums) == 3
    assert window_ == pytest.approx((4.6, 5.4))                             # Fit lines' window, keV
    ents, els = w.mcaElementsPlan(nums)
    for p, (es, pt) in enumerate(ents):
        assert np.array_equal(ys[p], es.sum(els)[pt])                       # the raw summed counts
        r = es.rate()[pt, es.indices(els)]
        assert rates[p] == pytest.approx(np.nansum(r) / 1e6) and np.isfinite(rates[p])
    a = w.mcaAlternativesData
    assert a is not None and a.key == w.mcaElementsKeyOf(nums) and not a.partial and a.P == 3
    assert a.kinds == TM.FAKE_KINDS and np.array_equal(a.frame, [n + 1 for n in nums])
    assert np.allclose(a.fitlines_I, np.asarray(rows, float)[:, 3]) and np.isfinite(a.norm).all()
    assert np.isfinite(a.area_pct('gauss')).all()
    assert any('3 of 3 points fitted' in m for m in recorder.messages)
    assert w.mcaIntData is rows and w.mcaElementsData is elements            # Fit lines' results untouched
    assert b.text() == 'Fit alternatives' and b.isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_five_pages_draw_from_the_result(window, qapp, tmp_path, shapes, monkeypatch, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    _run(w, qapp)
    a = w.mcaAlternativesData
    _no_fit(w, monkeypatch)                                   # drawing makes no fit
    colours = {a.names[k]: S.SHAPE_COLOURS[k] for k in range(len(a.kinds))}
    assert len(set(S.SHAPE_COLOURS)) == 5 and not {'k', '#000000'} & set(S.SHAPE_COLOURS)
    # 3. One point: the spectrum, every shape's model, one residual panel per shape with its five numbers
    e = _alt_page(w, qapp, 0)
    assert e['pick'] is not None and e['pick'].isEnabled() and e['pick'].maximum() == 3
    assert MV.ALT_METHOD in _title(e) and 'stopped' not in _title(e)
    e['pick'].setValue(2)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert _title(e).startswith('One point: spectrum 2 of 3')
    sp = w.mcaAlternativesSpectra
    inw = (sp['x'] >= sp['window'][0]) & (sp['x'] <= sp['window'][1])
    band = MV._fmt(np.sqrt((inw.sum() // 2) / 2.0), '%.2g')               # the fake's pairs: half the window
    for k, kind in enumerate(a.kinds):
        assert _line(e['axes']['spec'], a.names[k]).get_color() == colours[a.names[k]]
        r = e['axes']['r%d' % k]
        t = r.get_title(loc='left')
        assert t.startswith(a.names[k] + ': χ²/dof') and 'runs z' in t and '(0 ± 1)' in t
        # gidder's two numbers, side by side, each with its own band (the fake: even 10 + k, odd 9)
        assert ('even %s (0 ± %s) · odd %s (0 ± %s)' % (MV._fmt(10.0 + k), band, MV._fmt(9.0), band)) in t
        assert 'even−odd' not in t
        assert ('area %+.2f %%' % a.area_pct(kind)[1]) in t                 # the area line: area_pct of the point
        assert r.patches and r.lines and r.get_visible()
    assert e['axes']['spec'].get_yscale() == 'log'
    # 4. Along the scan
    e = _alt_page(w, qapp, 1)
    assert not e['pick'].isEnabled()                          # the spin box is One point's
    for k, kind in enumerate(a.kinds):
        for name, ref in (('area', a.area_pct(kind)), ('median', a.area_median_pct(kind)),
                          ('chi2', a.chi2_dof(kind))):
            line = _line(e['axes'][name], a.names[k])
            assert np.allclose(line.get_ydata(), ref, equal_nan=True) and line.get_color() == colours[a.names[k]]
    assert e['axes']['chi2'].get_yscale() == 'log' and e['axes']['chi2'].get_xlabel() == 'Frame (the energy does not vary)'
    # 5. Shape against rate: the four parameters, the shapes that have them; open at a bound; never voigt_gamma
    e = _alt_page(w, qapp, 2)
    assert set(e['axes']) == set(mcameta.RATE_PARAMS) | {'key'}
    rate = np.asarray(a.rates, float)
    order = np.argsort(rate)
    ts = e['axes']['tail_share']
    assert ts.get_ylabel() == "tail share of the line's area" and ts.get_xlabel() == 'summed rate (Mcps)'
    assert 'Gauss' not in [l.get_label() for l in ts.lines]
    tail = _line(ts, 'Tail')
    assert np.allclose(tail.get_xdata(), rate[order]) and np.allclose(tail.get_ydata(), a.param('tail', 'tail_share')[order])
    assert a.rate_curve == {} and tail.get_linestyle() == '-'               # no rate curve: the points joined
    assert not [l for ax in e['canvas'].figure.axes for l in ax.lines if l.get_gid() == 'rate curve']
    opened = [l for l in ts.lines if l.get_markerfacecolor() == 'none']
    assert len(opened) == 1 and opened[0].get_color() == colours['Tail']
    assert np.allclose(opened[0].get_ydata(), a.param('tail', 'tail_share')[:1])
    assert [l.get_label() for l in e['axes']['broad_share'].lines if not l.get_label().startswith('_')] == ['Mixtail']
    assert e['axes']['step_over_peak'].get_ylabel() == 'step over peak'
    e['canvas'].draw()
    px, py = ts.transData.transform((rate[0], a.param('tail', 'tail_share')[0]))
    ev = MouseEvent('motion_notify_event', e['canvas'], px, py)
    text = MV.alt_point_words(e['axes'], e['state'], ev)
    assert text.startswith('Tail, point 1') and 'fake words tail 1' in text and 'at its bound: tail_share' in text
    w.mcaMetaHover(e, ev)
    assert e['hoverTip']
    # 6. Misfit against counts
    e = _alt_page(w, qapp, 3)
    for k, kind in enumerate(a.kinds):
        line = _line(e['axes']['chi2'], a.names[k])
        assert np.allclose(line.get_xdata(), a.tops(kind)) and np.allclose(line.get_ydata(), a.chi2_dof(kind))
        assert np.allclose(_line(e['axes']['r1'], a.names[k]).get_ydata(), a.r1(kind))
    assert e['axes']['chi2'].get_xscale() == 'log'
    dof = np.median([a.fit(i, k).dof for i in range(3) for k in a.kinds])
    (band,) = e['axes']['chi2'].patches
    assert band.get_y() == pytest.approx(1 - np.sqrt(2 / dof)) and len(e['axes']['r1'].patches) == 1
    # 7. Fit health
    e = _alt_page(w, qapp, 4)
    for name in MV.HEALTH_PANELS:
        assert len(e['axes'][name].patches) == len(a.kinds)
    heights = [p.get_height() for p in e['axes']['bound'].patches]
    assert heights[a.kinds.index('tail')] == pytest.approx(1 / 3) and heights[0] == 0.0
    assert [t.get_text() for t in e['axes']['bound'].get_xticklabels()] == list(a.names)
    assert MV.ALT_METHOD in _title(e)
    assert MV.GAINS_WAIT in _texts(e) and 'fit_element_gains' in MV.HEALTH.tip     # the gain test waits, said;
    assert len(MV.GAINS_WAIT.split()) <= 5                                          # the why in the tooltip
    assert not e['axes']['gains'].patches and not e['axes']['gains'].lines
    assert recorder.exceptions == []


@pytest.mark.gui
def test_stop_keeps_the_points_fitted(window, qapp, tmp_path, shapes, recorder):
    from PyQt5.QtCore import QTimer
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    _alt_show(w, qapp)
    # deterministic: the fake waits after point 1 until Stop was pressed; nothing hangs on time but a 30 s guard
    gate = dict(reached=threading.Event(), go=threading.Event())
    shapes.use(gate=gate)
    seen = []

    def poll():
        if gate['reached'].is_set() and not seen:
            seen.append(_button(w).text())
            _button(w).click()                  # Stop: the job's Progress is cancelled
            gate['go'].set()                    # only now does the fake go on; its next stop() is True
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(poll)
    timer.start()
    try:
        _run(w, qapp)
    finally:
        timer.stop()
        gate['go'].set()                        # never leave the worker waiting
    assert seen == ['Stop']
    a = w.mcaAlternativesData
    assert a is not None and a.partial and MV.fitted_points(a) == 1
    e = w.mcaCheckShown()
    assert 'stopped after 1 of 3 points' in _title(e)
    assert w.mcaIntData is rows and w.mcaElementsData is elements
    assert _button(w).text() == 'Fit alternatives'
    assert recorder.exceptions == []


@pytest.mark.gui
def test_fitbenchs_rate_curve_is_drawn_as_a_line_when_given(window, qapp, tmp_path, shapes, recorder):
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    shapes.use(curves=True)
    _run(w, qapp)
    a = w.mcaAlternativesData
    assert set(a.rate_curve) == {'tail', 'tails2'}
    e = _alt_page(w, qapp, 2)
    ts = e['axes']['tail_share']
    curves = [l for l in ts.lines if l.get_gid() == 'rate curve']
    assert sorted(l.get_color() for l in curves) == sorted([S.SHAPE_COLOURS[1], S.SHAPE_COLOURS[4]])
    by = {l.get_color(): l for l in curves}
    r, v = a.curve('tail', 'tail_share')
    assert np.allclose(by[S.SHAPE_COLOURS[1]].get_xdata(), r) and np.allclose(by[S.SHAPE_COLOURS[1]].get_ydata(), v)
    assert np.allclose(r, CURVE_RATES)
    assert _line(ts, 'Tail').get_linestyle() == 'None'            # with a curve: the points, not joined
    assert _line(ts, 'Voigttail').get_linestyle() == '-'          # without one: joined, as before
    assert not [l for l in e['axes']['tail_length'].lines if l.get_gid() == 'rate curve']   # only where given
    assert recorder.exceptions == []


@pytest.mark.gui
def test_no_known_rate_gives_none_to_fitbench_and_page_5_says_so(window, qapp, tmp_path, shapes, monkeypatch,
                                                                  recorder):
    w = _fitted(window, qapp, tmp_path)
    nums = w.mcaFitsCurrent()['nums']
    es = w.mcaElementsPlan(nums)[0][0][0]
    monkeypatch.setattr(type(es), 'rate', lambda self: np.full(self.present.shape, np.nan))
    _alt_show(w, qapp)
    calls = _run(w, qapp)
    assert calls[0][2][3] is None                                 # the job's rates: None, no rate is known
    a = w.mcaAlternativesData
    assert a is not None and a.rates is None
    e = _alt_page(w, qapp, 2)
    assert MV.NO_RATE in _texts(e)
    assert not [l for ax in e['canvas'].figure.axes for l in ax.lines if not l.get_label().startswith('_')]
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_result_after_the_preference_was_turned_off_is_dropped(window, qapp, tmp_path, shapes, recorder):
    from PyQt5.QtCore import QTimer
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    gate = dict(reached=threading.Event(), go=threading.Event())
    shapes.use(gate=gate)
    done = []

    def poll():
        if gate['reached'].is_set() and not done:
            done.append(True)
            w.setPreference('mca_elements', False)     # while the job runs
            gate['go'].set()
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(poll)
    timer.start()
    try:
        _run(w, qapp)
    finally:
        timer.stop()
        gate['go'].set()
    assert done and w.mcaAlternativesData is None
    assert any('turned off while the shapes were fitted' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_cancel_keeps_the_sum_and_the_element_results(window, qapp, tmp_path, shapes, recorder):
    from lss_core import progress as progressmod
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    before = [list(r) for r in rows]
    e = _alt_show(w, qapp)

    def cancelled(real, label, fn, *a, **k):
        raise progressmod.Cancelled()
    _run(w, qapp, wrap=cancelled)
    assert w.mcaAlternativesData is None
    assert w.mcaIntData is rows and [list(r) for r in w.mcaIntData] == before and w.mcaElementsData is elements
    assert any('Fit alternatives: stopped' in m for m in recorder.messages)
    assert _button(w).text() == 'Fit alternatives' and _button(w).isEnabled()
    w.mcaCheckChanged()
    assert MV.ALT_NONE_YET in _texts(w.mcaCheckShown())
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stale_selection_says_again_and_a_new_fit_lines_clears(window, qapp, tmp_path, shapes, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    _run(w, qapp)
    assert w.mcaAlternativesData is not None
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    e = _alt_show(w, qapp)
    w.mcaCheckChanged()
    for k in range(5):
        e = _alt_page(w, qapp, k)
        assert mcacheck.AGAIN in _texts(e)
        assert not [l for ax in e['canvas'].figure.axes for l in ax.lines if not l.get_label().startswith('_')]
        assert 'alternative fits kept are not of the spectra on show' in e['canvas'].toolTip()
    assert not _button(w).isEnabled() and _button(w).toolTip().startswith(MV.ALT_BUTTON_NEEDS)
    # all seven again, Fit lines again: the kept fits are cleared (a new Fit lines), the button on
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    T._fit(w, qapp)
    assert w.mcaAlternativesData is None
    e = _alt_show(w, qapp)
    w.mcaCheckChanged()
    assert MV.ALT_NONE_YET in _texts(w.mcaCheckShown()) and _button(w).isEnabled()
    assert w.mcaCheckShown()['canvas'].toolTip() == ''
    assert recorder.exceptions == []


# ---- the final review's fixes ---------------------------------------------------------------------------------------

@pytest.mark.gui
def test_showing_the_sub_tab_with_nothing_to_pick_keeps_the_shared_pick(window, qapp, tmp_path, shapes, recorder):
    """Minor 5: before Fit lines the Alternative fits have no points; showing them leaves the Fit check's pick."""
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    w.mcaCheckPicked = 2
    e = _alt_show(w, qapp)
    assert w.mcaCheckPicked == 2 and e['pick'].value() == 1           # the spin box shows its own range only
    assert recorder.exceptions == []


@pytest.mark.gui
def test_spectra_of_other_energies_are_refused(window, qapp, tmp_path, shapes, monkeypatch, recorder):
    """Minor 4: every spectrum must have the first's energies (as Fit lines checks), else no job is run."""
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    nums = w.mcaFitsCurrent()['nums']
    real = w.mcaKeV

    def shifted(n):
        d = real(n)
        if n == nums[1]:
            d[:, 0] += 0.01                     # another calibration, the same channels
        return d
    monkeypatch.setattr(w, 'mcaKeV', shifted)
    seen = len(recorder.messages)
    assert _run(w, qapp) == [] and w.mcaAlternativesData is None
    new = recorder.messages[seen:]
    assert any('other energies' in m and 'fit them in groups with one energy axis' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stop_whose_result_does_not_come_back_says_so(window, qapp, tmp_path, shapes, recorder):
    """Minor 2: the soft stop's bound ended the job: the message says the fits did not come back after Stop."""
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)

    def timed_out(real, label, fn, *a, **k):
        raise procjob.StopTimedOut('cancelled: no result within %g s of Stop' % procjob.SOFT_STOP_S)
    seen = len(recorder.messages)
    _run(w, qapp, wrap=timed_out)
    new = recorder.messages[seen:]
    assert w.mcaAlternativesData is None
    assert any('did not come back within %g s of Stop' % procjob.SOFT_STOP_S in m for m in new), new
    assert not any('before any point was kept' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_point_with_no_fit_on_a_run_not_stopped_is_not_called_stopped(window, qapp, tmp_path, shapes, recorder):
    """Minor 3: fitbench gives no fit for a shape at a point, nobody pressed Stop: 'no fit at k of P points'."""
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    full = shapes.fit_candidates_series

    def gap(*a, **k):
        cs = full(*a, **k)
        cs.points[1]['tail'] = None
        return cs
    shapes.fit_candidates_series = gap
    seen = len(recorder.messages)
    _run(w, qapp)
    a = w.mcaAlternativesData
    assert a is not None and not a.partial and not a.stopped and a.unfitted == 1
    assert 'no fit at 1 of 3 points' in _title(w.mcaCheckShown()) and 'stopped' not in _title(w.mcaCheckShown())
    new = recorder.messages[seen:]
    assert any('3 of 3 points fitted (no fit at 1 of 3 points)' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_fit_lines_live_fits_do_not_redraw_the_page(window, qapp, tmp_path, shapes, monkeypatch, recorder):
    """Minor 6: during Fit lines' live drawing the Alternative fits page is not drawn again per batch."""
    w = _fitted(window, qapp, tmp_path)
    cur = w.mcaFitsCurrent()
    nums, fit = cur['nums'], cur['each'][0]
    e = _alt_show(w, qapp)
    _run(w, qapp)
    w.mcaLiveStart(nums)
    draws = []
    monkeypatch.setattr(e['canvas'], 'draw_idle', lambda: draws.append(1))
    for k in range(len(nums)):
        w.mcaLiveFits([('fit', k, fit)])
    qapp.processEvents()
    assert draws == [] and w.mcaCheckShown() is e
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_closing_the_window_ends_a_running_job_at_once(window, qapp, recorder):
    """Minor 1: the window's close kills a running Alternative fits job (ProcessTask.kill), nothing kept."""
    from PyQt5.QtGui import QCloseEvent

    class Running:
        done = False
        killed = 0

        def kill(self):
            self.killed += 1
    task = Running()
    window.__dict__.setdefault('backgroundTasks', {})[window.ALT_LABEL] = task
    try:
        window.closeEvent(QCloseEvent())
    finally:
        window.backgroundTasks.pop(window.ALT_LABEL, None)
    assert task.killed == 1
    assert window.mcaAltClosing is True         # the job's Cancelled then posts nothing to the closing window
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_fit_that_did_not_converge_is_drawn_pale_with_fitbenchs_reason(window, qapp, tmp_path, shapes, recorder):
    """gidder, 2026-12-10: a failed shape is fitbench's best try (``converged`` False, why in ``words[0]``). Along the
    scan it is a pale cross off the shape's line; on One point its model is pale and dashed and its residual panel's
    title gives the reason; the titles count it ('no converged fit at 1 of 3 points'), and the run is not 'stopped'."""
    w = _fitted(window, qapp, tmp_path)
    _alt_show(w, qapp)
    full = shapes.fit_candidates_series

    def failed(*a, **k):
        cs = full(*a, **k)
        f = cs.points[1]['tail']
        f.converged = False
        f.words = ['no converged fit: test reason']
        return cs
    shapes.fit_candidates_series = failed
    _run(w, qapp)
    a = w.mcaAlternativesData
    assert a is not None and a.unconverged == 1 and a.unfitted == 0 and not a.partial
    e = _alt_page(w, qapp, 1)
    assert 'no converged fit at 1 of 3 points' in _title(e) and 'stopped' not in _title(e)
    k = a.kinds.index('tail')
    crosses = [l for l in e['axes']['area'].lines if l.get_gid() == 'no converged fit']
    assert len(crosses) == 1 and crosses[0].get_color() == S.SHAPE_COLOURS[k] and crosses[0].get_alpha() == MV.PALE_ALPHA
    assert len(crosses[0].get_xdata()) == 1
    w.mcaCheckPicked = 1
    e = _alt_page(w, qapp, 0)
    labels = [l.get_label() for l in e['axes']['spec'].lines]
    assert a.names[k] + ' (no converged fit)' in labels
    assert e['axes']['r%d' % k].get_title(loc='left') == a.names[k] + ': no converged fit: test reason'
    assert MV.reason('no converged fit: x') == 'x' and MV.reason('no converged fit') == '' and MV.reason('y') == 'y'
    assert recorder.exceptions == []


def test_a_gap_before_the_stop_is_fitbenchs_and_one_after_it_the_stops():
    """Re-review: on a stopped run, a point fitbench skipped before the Stop is not said to be the stop's; points are
    fitted in order, so only the points past the last fitted one were not reached."""
    import types
    fits = {0: 'f', 2: 'f'}                     # point 1 skipped by fitbench, then Stop after point 2

    def one(partial):
        return types.SimpleNamespace(P=4, kinds=('gauss',), partial=partial,
                                     fit=lambda i, k: fits.get(i))
    assert MV.last_fitted(one(True)) == 2
    assert MV.last_fitted(types.SimpleNamespace(P=2, kinds=('gauss',), fit=lambda i, k: None)) == -1
