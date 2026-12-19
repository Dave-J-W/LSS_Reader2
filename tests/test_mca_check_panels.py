"""#738 Task 7b: the Fit check's 1 / 2 / 4 switch (the owner's spec of 2026-12-17, "Fit check 1 / 2 / 4": "The Fit
check gets the same switch and panel layout, showing the series fit (not refits) at those points").

With 1 panel the Fit check is as it was. With 2 or 4 the Fit check stays the first panel (its spectrum box, Play and
click-to-pick unchanged), and 1 or 3 more panels show Fit lines' stored fit of the series at fixed points
(``fitpreview.check_points``: the hottest; or the previews' four less the last), each jogged with ◀ ▶; nothing is
refitted. The count is a view setting kept in the preferences ('mca_check_panels'). Synthetic XFNTR spectra only (test_gui_mca_fit_check's)."""
import numpy as np
import pytest
from PyQt5.QtCore import QEvent, QObject, QTimer

import synth
from lss_core import fitpreview as F
from lss_core import preferences
from test_gui_mca_fit_check import _open

pytestmark = pytest.mark.gui


@pytest.fixture
def xf(window, qapp, tmp_path):
    return _open(window, qapp, tmp_path)


@pytest.fixture
def no_refits(monkeypatch):
    """Every refit a panel could make, spied on: the sum's (``fitpreview.refit_point``) and the per-element fit's
    (``fitcore.elements.fit_point``, which ``fitpreview.refit_element`` calls)."""
    from lss_core.fitcore import elements
    calls = []
    real_point, real_el = F.refit_point, elements.fit_point

    def spy_point(*a, **k):
        calls.append('refit_point')
        return real_point(*a, **k)

    def spy_el(*a, **k):
        calls.append('fit_point')
        return real_el(*a, **k)
    monkeypatch.setattr(F, 'refit_point', spy_point)
    monkeypatch.setattr(elements, 'fit_point', spy_el)
    return calls


def _check(w):
    return w.mcaCheckPages[0]


def _fitted(w, qapp, panels=None):
    """The Fit check on show after Fit lines, its play stopped; ``panels``: the switch clicked first."""
    e = _check(w)
    w.mcaSubTabs.setCurrentWidget(e['page'])
    if panels is not None:
        e['panels'].panelButtons[panels].click()
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: the Fit check's redraw, made in a later pass, now
    qapp.processEvents()
    w.mcaCheckTimer.stop()
    return e


# the extra panels' points on the synthetic XFNTR set (9 points; its Qc falls nearest point 1, which is also low Qz),
# by the ruling on #738 Task 7b's review: at 2 the hottest (point 4); at 4 the previews' four (low Qz 1, peak 4,
# another point 6, high Qz 9) less the last in scan order, where Play ends in the Fit check
XF_POINTS = {2: ([3], ['hottest']), 4: ([0, 3, 5], ['low Qz', 'peak', 'another point'])}


def _model_at(e, k):
    """Fit lines' stored fit of spectrum ``k`` over its window, on the spectrum's points, as a panel draws it."""
    st = e['state']
    f, d = st['fits'][k], st['spectra'][k]
    lo, hi = f.window
    x = d[(d[:, 0] >= lo) & (d[:, 0] <= hi), 0]
    return x, f.model(x)


def test_one_panel_is_the_fit_check_as_it_was(xf, qapp, recorder):
    """The default: 1, the switch in the row of controls, no more panels shown; the Fit check fills its page."""
    w = xf
    e = _fitted(w, qapp)
    p = e['panels']
    assert p.panels() == 1 and p.panelButtons[1].isChecked()
    assert 'mca_check_panels' not in w.prefs
    assert not p.extras.isVisibleTo(e['page']) and p.panel_widgets() == []
    for n, b in p.panelButtons.items():
        assert b.toolTip() and b.isVisibleTo(e['page'])
    assert e['canvas'].isVisibleTo(e['page']) and e['state'] and len(e['state']['fits']) == len(synth.XF_QZ)
    assert recorder.exceptions == []


@pytest.mark.parametrize('n', [2, 4])
def test_two_and_four_show_the_series_fit_at_the_default_points_with_no_refit(xf, qapp, recorder, no_refits, n):
    w = xf
    e = _fitted(w, qapp, panels=n)
    p = e['panels']
    assert p.panels() == n and w.prefs['mca_check_panels'] == n
    want, roles = XF_POINTS[n]
    assert p.points() == want and p.roles() == roles
    assert p.extras.isVisibleTo(e['page']) and len(p.panel_widgets()) == n - 1
    for panel, k in zip(p.panel_widgets(), want):
        x, y = panel.model_line.get_data()
        xs, ys = _model_at(e, k)
        assert np.array_equal(x, xs) and np.array_equal(y, ys)        # the stored fit itself, to the bit
        assert panel.text_of('title').startswith('%s · point %d' % (p.roles()[panel.index], k + 1))
        assert 'χ²/dof' in panel.text_of('state')
        f = e['state']['fits'][k]
        assert panel.result['area'] == f.peaks[e['state']['j']].area
    assert no_refits == []
    p.panelButtons[1].click()                             # back to the Fit check alone
    assert not p.extras.isVisibleTo(e['page']) and w.prefs['mca_check_panels'] == 1
    assert recorder.exceptions == []


def test_panels_say_no_fit_yet_before_fit_lines(xf, qapp, recorder, no_refits):
    w = xf
    e = _check(w)
    w.mcaSubTabs.setCurrentWidget(e['page'])
    e['panels'].panelButtons[4].click()
    qapp.processEvents()
    panels = e['panels'].panel_widgets()
    assert len(panels) == 3
    assert all(pn.text_of('state') == F.NO_FIT_YET and not len(pn.model_line.get_data()[0]) for pn in panels)
    assert all(len(pn.data_line.get_data()[0]) for pn in panels)          # the spectrum is drawn all the same
    assert no_refits == []
    assert recorder.exceptions == []


def test_jogging_an_extra_panel(xf, qapp, recorder, no_refits):
    w = xf
    e = _fitted(w, qapp, panels=4)
    p = e['panels']
    picked = w.mcaCheckPicked
    before = p.points()
    first = p.panel_widgets()[0]
    first.prevButton.click()                              # ◀ on the first extra panel: one point back
    assert p.points() == [max(before[0] - 1, 0)] + before[1:]
    k = p.points()[0]
    assert np.array_equal(first.model_line.get_data()[1], _model_at(e, k)[1])
    assert first.text_of('title').split(' · ')[1] == 'point %d' % (k + 1)
    last = p.panel_widgets()[-1]
    for _ in range(len(synth.XF_QZ) + 2):                 # ▶ stops at the last point
        last.nextButton.click()
    assert p.points()[-1] == len(synth.XF_QZ) - 1
    last.menu.actions()[2].trigger()                      # the title picks another point
    assert p.points()[-1] == 2 and np.array_equal(last.model_line.get_data()[1], _model_at(e, 2)[1])
    p.jog(+1)                                             # every extra panel at once
    assert p.points()[-1] == 3
    assert w.mcaCheckPicked == picked                     # the Fit check's own spectrum does not move
    assert no_refits == []
    w.mcaCheckChanged()                                   # a redraw of the same spectra keeps the points chosen
    assert p.points()[-1] == 3
    assert recorder.exceptions == []


def test_the_count_is_kept_between_sessions(xf, qapp, recorder):
    from mainwindow import MainWindow
    w = xf
    _check(w)['panels'].panelButtons[4].click()
    assert preferences.load()['mca_check_panels'] == 4
    w2 = MainWindow()                                     # the next session
    p2 = w2.mcaCheckPages[0]['panels']
    assert p2.panels() == 4 and p2.panelButtons[4].isChecked()
    p2.panelButtons[2].click()
    assert preferences.load()['mca_check_panels'] == 2
    assert recorder.exceptions == []


class _Resizes(QObject):
    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.seen.append((obj.objectName(), ev.size().width(), ev.size().height()))
        return False


def test_play_with_four_panels_keeps_its_timing_and_never_resizes_a_canvas(xf, qapp, recorder):
    """#786 (a timing test that went red when a layout change resized the canvas between Play steps): with 4 panels,
    Play steps the Fit check only; no canvas is resized between its steps, the extra panels are not redrawn, and
    the window's own events run between steps, which come at least MCA_CHECK_GAP_MS apart."""
    import time
    w = xf
    w.resize(1400, 1000)
    e = _fitted(w, qapp, panels=4)
    qapp.processEvents()
    p = e['panels']
    canvases = [e['canvas']] + [pn.canvas for pn in p.panel_widgets()]
    sizes = [c.size() for c in canvases]
    drawn = [pn.result for pn in p.panel_widgets()]
    spy = _Resizes()
    for c in canvases:
        c.installEventFilter(spy)
    steps, beats = [], []
    real_step = w.mcaCheckStep

    def step():
        steps.append(time.perf_counter())
        real_step()
    w.mcaCheckTimer.timeout.disconnect()
    w.mcaCheckTimer.timeout.connect(step)
    beat = QTimer()
    beat.setInterval(10)
    beat.timeout.connect(lambda: beats.append(time.perf_counter()))
    beat.start()
    e['play'].click()
    end = time.perf_counter() + 6.0
    while time.perf_counter() < end and (w.mcaCheckTimer.isActive() or not steps):
        qapp.processEvents()
    beat.stop()
    w.mcaCheckTimer.stop()
    assert len(steps) == len(synth.XF_QZ) - 1 and w.mcaCheckPicked == len(synth.XF_QZ) - 1
    for a, b in zip(steps, steps[1:]):
        assert b - a >= 0.8 * w.MCA_CHECK_GAP_MS / 1000.0, (a, b)
        assert any(a < t < b for t in beats)              # the window's own events ran in between
    assert spy.seen == [] and [c.size() for c in canvases] == sizes
    assert [pn.result for pn in p.panel_widgets()] == drawn        # the same objects: not redrawn
    assert recorder.exceptions == []


def test_portrait_puts_the_extra_panels_below_the_fit_check(xf, qapp, recorder, monkeypatch):
    from PyQt5.QtWidgets import QBoxLayout
    from views.fitpreviews import McaCheckPanels
    from views.fitsetup import portrait_screen
    w = xf
    p = _fitted(w, qapp, panels=4)['panels']
    assert p.portrait() == portrait_screen()              # the window's screen decides (LSS_TEST_SCREEN in tests)
    p.set_portrait(True)
    assert p.box.direction() == QBoxLayout.TopToBottom
    assert p.grid.itemAtPosition(0, 2) is not None        # the three panels side by side, under the Fit check
    p.set_portrait(False)
    assert p.box.direction() == QBoxLayout.LeftToRight
    assert p.grid.itemAtPosition(2, 0) is not None        # one above the other, right of it
    monkeypatch.setenv('LSS_TEST_SCREEN', 'portrait')
    from PyQt5.QtWidgets import QWidget
    assert McaCheckPanels(QWidget()).portrait()
    monkeypatch.setenv('LSS_TEST_SCREEN', 'landscape')
    assert not McaCheckPanels(QWidget()).portrait()
    assert recorder.exceptions == []


def test_result_of_is_refit_points_drawing_of_a_fit(recorder):
    """The one dict both draw from: ``refit_point``'s result is ``result_of`` its refitted fit (unchanged by 7b)."""
    from lss_core.fitcore import fluorescence as fluo
    from test_fitpreview_views import BELOW, ABOVE, OPTIONS
    from test_scatter import edge_scan
    _sp, total, _b, _, _ = edge_scan(below=BELOW, above=ABOVE)
    from lss_core import mcapresets
    plan = F.plan_from_preset(total, mcapresets.built_in(mcapresets.start_id()), options=OPTIONS)
    res = fluo.fit_line_series(plan.data, plan.options, **{k: v for k, v in plan.kwargs().items() if k != 'live'})
    held = F.held_from(res, plan.fit['poisson'])
    k = 6
    r = F.refit_point((1, k, total[k], held))
    d = np.asarray(total[k], float)
    mine = F.result_of(res['each'][k], d[:, 0], res['j'])
    assert np.array_equal(r['model'][0], mine['model'][0]) and np.array_equal(r['model'][1], mine['model'][1])
    assert r['area'] == mine['area'] and r['chi2_dof'] == mine['chi2_dof']
    assert set(r['components']) == set(mine['components'])
    assert F.result_of(None, d[:, 0], res['j'])['words'] == F.NO_FIT_YET


@pytest.mark.parametrize('n', [2, 4])
def test_one_spectrum_shows_no_extra_panel_and_keeps_no_old_fit(xf, qapp, recorder, n):
    """Review of 7b, finding 1: with one spectrum selected after a fit at 2 or 4 panels, no extra panel is shown, and
    none keeps the fit of a spectrum no longer on show; the note beside the switch says why."""
    import sweep
    w = xf
    e = _fitted(w, qapp, panels=n)
    p = e['panels']
    assert len(p.panel_widgets()) == n - 1
    sweep._select_images(w, qapp, [0])
    w.mcaCheckRefresh()
    assert len(e['state']['spectra']) == 1
    assert p.points() == [] and p.panel_widgets() == []
    assert not p.extras.isVisibleTo(e['page'])
    for pn in p._panels:                                  # hidden, and cleared: no old title, curve or numbers
        assert pn.title.text() == '' and not len(pn.model_line.get_data()[0]) and pn.result is None
    assert p.note.text() == 'one spectrum: the Fit check alone' and p.note.toolTip()
    assert recorder.exceptions == []


def test_two_spectra_at_four_panels_show_one_extra_panel(xf, qapp, recorder):
    import sweep
    w = xf
    e = _fitted(w, qapp, panels=4)
    p = e['panels']
    sweep._select_images(w, qapp, [0, 1])
    w.mcaCheckRefresh()
    assert len(e['state']['spectra']) == 2
    assert len(p.panel_widgets()) == 1 and p.extras.isVisibleTo(e['page'])
    assert all(not pn.isVisibleTo(e['page']) and pn.result is None for pn in p._panels[1:])
    assert p.note.text() == '2 spectra: 2 panels'
    assert recorder.exceptions == []


# hand-written: each kind's levels, and the points the ruling gives them (the indices worked out by hand from the
# spec's roles, not by the code's own calls)
BY_HAND = [
    # kind, levels, edge_index, {panels: [(role, index)]}
    ('energy-edge', [5, 3, 4, 6, 20, 30, 25, 22], 3,          # weakest below the edge 1, above it 4, hottest 5, last 7
     {2: [('hottest', 5)], 4: [('weakest', 1), ('above edge', 4), ('hottest', 5)]}),
    ('energy', [1, 2, 3, 4, 5, 9, 7, 8, 6], None,             # first 0, a third 3, two thirds 6, last 8; hottest 5
     {2: [('hottest', 5)], 4: [('first', 0), ('a third', 3), ('two thirds', 6)]}),
    ('xfntr', [1, 2, 5, 8, 9, 7, 6, 4, 3], 2,                 # low Qz 0, near Qc 2, peak 4, high Qz 8
     {2: [('hottest', 4)], 4: [('low Qz', 0), ('near Qc', 2), ('peak', 4)]}),
    ('time', [5, 6, 9, 4, 3, 2, 1, 1, 1, 1], None,            # first 0, hottest 2, middle 5, last 9
     {2: [('hottest', 2)], 4: [('first', 0), ('hottest', 2), ('middle', 5)]}),
    ('single', [7], None, {2: [], 4: []}),                    # one spectrum: the Fit check alone
    ('energy', [4], None, {2: [], 4: []}),                    # one spectrum of another kind: the same
    ('energy-edge', [1, 5, 3], 0,                             # 3 spectra at 4: weakest 0, above edge 1 (the hottest), last 2
     {2: [('hottest', 1)], 4: [('weakest', 0), ('above edge', 1)]}),
    ('time', [3, 8], None,                                    # 2 spectra at 4: first 0, hottest 1
     {2: [('hottest', 1)], 4: [('first', 0)]}),
]


@pytest.mark.parametrize('kind, levels, edge, want', BY_HAND)
def test_the_extra_panels_points_by_hand(kind, levels, edge, want):
    """The ruling on 7b's review: the extra panels are fixed points, never the Fit check's own. At 2, the hottest (the
    spec's 1-panel rule); at 4, the previews' four less the last in scan order, where Play ends in the Fit check; with
    fewer spectra the count drops, and one spectrum has none."""
    assert F.check_points(kind, levels, edge, panels=1) == []
    for n, points in want.items():
        assert F.check_points(kind, levels, edge, panels=n) == points, (kind, n)


def test_after_fit_lines_a_stale_fit_says_so(xf, qapp, recorder):
    """Review of 7b, finding 4: after Fit lines, spectra its fits are not of (other images selected) say so, not
    "no fit yet"."""
    import sweep
    w = xf
    e = _fitted(w, qapp, panels=4)
    sweep._select_images(w, qapp, [0, 1, 2])
    w.mcaCheckRefresh()
    assert len(e['state']['spectra']) == 3 and not e['state']['fits']
    panels = e['panels'].panel_widgets()
    assert panels and all(pn.text_of('state') == F.FIT_STALE for pn in panels)
    assert recorder.exceptions == []


def test_a_point_with_no_fit_in_fit_lines_result_says_so(qapp, recorder):
    """A point Fit lines gave no fit for (None in its list, or past its end) says "no fit at this point"; with no
    result at all, "no fit yet"."""
    from PyQt5.QtWidgets import QWidget
    from views.fitpreviews import McaCheckPanels
    e = np.linspace(5.0, 7.0, 50)
    data = [np.column_stack([e, 10.0 + k + np.exp(-(e - 6.0) ** 2 / 0.01), np.ones_like(e)]) for k in range(6)]
    s = F.Series(data, kind='time')
    p = McaCheckPanels(QWidget(), panels=4, portrait=False)
    p.set_series(s, data, [None] * 4, 0, selection='a')
    assert len(p.panel_widgets()) == 3
    assert all(pn.text_of('state') == F.NO_FIT_HERE for pn in p.panel_widgets())
    p.set_series(s, data, [], 0, selection='a')
    assert all(pn.text_of('state') == F.NO_FIT_YET for pn in p.panel_widgets())
    p.set_series(s, data, [], 0, selection='a', why=F.FIT_STALE)
    assert all(pn.text_of('state') == F.FIT_STALE for pn in p.panel_widgets())
    assert recorder.exceptions == []


def test_clicking_the_count_already_chosen_does_nothing(xf, qapp, recorder):
    """Review of 7b, finding 5: the count already chosen, clicked again, keeps the points jogged."""
    w = xf
    e = _fitted(w, qapp, panels=4)
    p = e['panels']
    changed = []
    p.panelsChanged.connect(changed.append)
    p.jog(+1)
    moved = p.points()
    p.panelButtons[4].click()
    assert p.points() == moved and p.panelButtons[4].isChecked() and changed == []
    assert recorder.exceptions == []


def test_titles_and_state_lines_are_elided_and_their_full_text_is_the_tooltip(qapp, recorder):
    """Review of 7b, finding 6: in a narrow column the title and the state line are cut with an ellipsis, and the
    full text is the tooltip (one sentence, through addendumtip); wide enough, they show whole."""
    from PyQt5.QtWidgets import QWidget
    from views import addendumtip
    from views.fitpreviews import CHECK_KEY, McaCheckPanels
    e = np.linspace(5.0, 7.0, 50)
    data = [np.column_stack([e, 10.0 + k + np.exp(-(e - 6.0) ** 2 / 0.01), np.ones_like(e)]) for k in range(6)]
    s = F.Series(data, kind='time', names=['a rather long scan name %d' % k for k in range(6)])
    host = QWidget()
    host.setMinimumWidth(400)
    p = McaCheckPanels(host, panels=2, portrait=False)
    p.resize(520, 400)
    p.show()
    p.set_series(s, data, [], 0, selection='a', why=F.FIT_STALE)
    qapp.processEvents()
    pn = p.panel_widgets()[0]
    full = 'hottest · point 6 · scan a rather long scan name 5'
    assert pn.title.text() != full and pn.title.text().endswith('…')
    assert pn.state.text() != F.FIT_STALE and pn.state.text().endswith('…')
    for widget, text in ((pn.title, full), (pn.state, F.FIT_STALE)):
        assert addendumtip.short_part(widget.toolTip(), True) == text and widget.property('addendum') == CHECK_KEY
    host.setMinimumWidth(10)
    p.resize(2400, 400)
    qapp.processEvents()
    assert pn.title.text() == full and pn.state.text() == F.FIT_STALE
    assert recorder.exceptions == []


def test_a_refresh_builds_no_preview_series_and_chooses_the_kind_once(xf, qapp, recorder, monkeypatch):
    """Review of 7b, finding 7: the panels' points come from a light series kept per file, scans and window; a refresh
    neither builds the previews' Series (which reads and hashes every spectrum) nor works out the kind again."""
    w = xf
    e = _fitted(w, qapp, panels=4)
    built, kinds = [], []
    real_kind = F.kind_of
    monkeypatch.setattr(w, 'mcaPreviewSeries', lambda nums: built.append(nums))
    monkeypatch.setattr(F, 'kind_of', lambda *a, **k: (kinds.append(1), real_kind(*a, **k))[1])
    for _ in range(3):
        w.mcaCheckChanged()
    assert built == [] and kinds == []
    assert e['panels'].points() == XF_POINTS[4][0]
    w.ui.mcaRanLineEdit.setText('5700:7100')             # another window: the kind worked out again, once
    for _ in range(2):
        w.mcaCheckChanged()
    assert built == [] and len(kinds) == 1
    assert recorder.exceptions == []


def test_four_panels_in_landscape_keep_the_windows_minimum_height(xf, qapp, recorder):
    """Review of 7b, finding 8: three panels one above the other right of the Fit check (landscape) must not raise the
    window's minimum height (a short screen could not hold the window), nor the Fit check page's (here the other MCA
    sub-tabs set the window's; the page's went from 96 to 566 px before the panels were put in a scroll area)."""
    w = xf
    e = _fitted(w, qapp)
    p = e['panels']
    p.set_portrait(False)
    qapp.processEvents()
    h1, page1 = w.minimumSizeHint().height(), e['page'].minimumSizeHint().height()
    p.panelButtons[4].click()
    qapp.processEvents()
    assert len(p.panel_widgets()) == 3 and p.extras.isVisibleTo(e['page'])
    assert w.minimumSizeHint().height() == h1
    assert e['page'].minimumSizeHint().height() == page1
    assert recorder.exceptions == []
