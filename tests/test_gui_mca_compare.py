"""#636 §4: the MCA tab's "Compare presets" sub-tab (views.mcacompare, lss_core.mcacompare), which replaced #577's
Alternative fits: a list of presets, a reference, "Compare" (fitbench's presets.compare in a worker job, Stop keeps
the presets finished), nine pages and "To workbook". With the test double of compare (tests/fake_compare.py); before
gidder's sync lss_core.fitcore.presets has no compare, and the button is off and the pages wait. Seven-element data is
synthetic (tests/synthetic/mca_elements.py), written under tmp_path."""
import json
import threading

import numpy as np
import pytest

import fake_compare as FC
import mcacheck
import sweep
import test_gui_mca_elements as T
from lss_core import fitlines, mcaelements_fit, mcapresets
from lss_core import mcacompare as MC
from lss_core import workbook as workbookmod
from views import addendumtip
from views import mcacompare as CV

NAME = 'Compare presets'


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
    assert e is not None and e['pages'] == CV.COMPARE
    return e


def _find(w, cls, name):
    from PyQt5 import QtWidgets
    return w.findChild(getattr(QtWidgets, cls), name)


def _picker(w):
    return _find(w, 'QComboBox', 'mcaMetaPagePicker1')


def _button(w):
    return _find(w, 'QPushButton', 'mcaComparePushButton')


def _list(w):
    return _find(w, 'QListWidget', 'mcaComparePresetsListWidget')


def _ref(w):
    return _find(w, 'QComboBox', 'mcaCompareReferenceComboBox')


def _export(w):
    return _find(w, 'QPushButton', 'mcaCompareExportPushButton')


def _page(w, qapp, k):
    _picker(w).setCurrentIndex(k)
    qapp.processEvents()
    e = w.mcaCheckShown()
    assert e['layout'] is CV.COMPARE[k]
    return e


def _texts(e):
    return [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]


def _labelled(e):
    return [l for ax in e['canvas'].figure.axes for l in ax.lines if not l.get_label().startswith('_')]


def _title(e):
    return ' '.join(e['canvas'].figure._suptitle.get_text().split())


def _run(w, qapp, wrap=None):
    """Press "Compare", runInBackground wrapped to see what it is given; the calls."""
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


def _gated(w, qapp, monkeypatch, action):
    """Run with the double waiting after the first preset; ``action(w)`` runs then, before the double goes on. The
    test takes the ``compare`` fixture as well, so that the button was on when the sub-tab was shown (the window reads
    whether compare is there when the sub-tab is shown, and a double put in later is not seen before then)."""
    from PyQt5.QtCore import QTimer
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    seen = []

    def poll():
        if gate['reached'].is_set() and not seen:
            seen.append(_button(w).text())
            action(w)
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
    return seen


@pytest.fixture
def compare(monkeypatch):
    return FC.install(monkeypatch)


@pytest.fixture
def no_compare(monkeypatch):
    FC.remove(monkeypatch)


@pytest.mark.gui
def test_the_sub_tab_replaces_the_alternative_fits_and_shows_with_element_checks(window, qapp, tmp_path, compare,
                                                                                recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    tabs, names = _names(w)
    assert names == ['Spectra', 'Fit setup'] + [l.name for l in mcacheck.LAYOUTS] + ['Elements', 'Element checks', NAME]  # #738
    i = names.index(NAME)
    assert tabs.isTabVisible(i) and tabs.tabToolTip(i).startswith(CV.TAB_TIP + addendumtip.SEP)
    assert w.mcaComparePage['page'].property('addendum') == CV.TAB_KEY
    assert w.mcaComparePage is w.mcaCheckPages[-1] and w.mcaComparePage['compare']
    p = _picker(w)
    assert [p.itemText(k) for k in range(p.count())] == [l.name for l in CV.COMPARE]
    choices, used = w.mcaCompareChoices()
    lst = _list(w)
    assert [lst.item(k).text() for k in range(lst.count())] == [c.name for c in choices]
    picked = [lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
    assert picked == MC.default_picks(choices, used) == w.mcaComparePicks
    r = _ref(w)
    assert [r.itemText(k) for k in range(r.count())] == picked and r.currentText() == used
    for wdg, tip in ((lst, CV.LIST_TIP), (r, CV.REF_TIP), (_export(w), CV.EXPORT_TIP)):
        assert wdg.toolTip().startswith(tip + addendumtip.SEP) and wdg.property('addendum')
    # #719: a built-in's item says one short sentence and points at the entry that holds fitcore's own text
    from lss_core import addendum
    from views import mcapresettips
    short, key = mcapresettips.BUILT_IN_SHORT['gauss']
    assert lst.item(0).toolTip() == addendumtip.text(short, key) == mcapresettips.built_in_tip('gauss')
    assert not addendum.too_long(short) and mcapresets.BUILT_IN_TIPS['gauss'] in addendum.cached().entries[key].text
    assert [lst.item(k).toolTip() for k in range(6)] == [mcapresettips.built_in_tip(b['meta']['id'])
                                                         for b in mcapresets.BUILT_IN]
    # the per-element fits off: the sub-tab stays (#738, the owner's spec of 2026-12-17; until then it went)
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert tabs.isTabVisible(i)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_without_compare_the_button_is_off_and_the_pages_wait(window, qapp, tmp_path, no_compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    b = _button(w)
    assert not b.isEnabled() and MC.WAITS in b.toolTip() and b.text() == 'Compare' and not _export(w).isEnabled()
    for k in range(len(CV.COMPARE)):
        e = _page(w, qapp, k)
        assert CV.WAITS_TEXT in _texts(e) and not _labelled(e)
        assert not [ax for ax in e['canvas'].figure.axes if ax.tables]
    assert _run(w, qapp) == [] and w.mcaCompareData is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_compare_runs_the_job_on_fit_lines_spectra_with_the_presets_picked(window, qapp, tmp_path, compare, recorder):
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    e = _show(w, qapp)
    assert _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_TIP + addendumtip.SEP) \
        and CV.NONE_YET in _texts(e)
    assert _button(w).property('addendum') == w.COMPARE_KEY
    nums = w.mcaFitsCurrent()['nums']
    calls = _run(w, qapp)
    assert [c[0] for c in calls] == [w.COMPARE_LABEL] and calls[0][1] is MC.compare_job
    _, _, args, kw = calls[0]
    assert kw == dict(process=True, soft_stop_s=procjob.SOFT_STOP_S, keep_task=True)
    inp = args[0]
    assert [p['meta']['name'] for p in inp.presets] == w.mcaComparePicks
    assert inp.reference == _ref(w).currentText()
    assert len(inp.spectra) == len(nums) == 3
    assert all(np.array_equal(inp.spectra[k], w.mcaKeV(n)) for k, n in enumerate(nums))
    assert inp.line_options.x_range == pytest.approx((4.6, 5.4))            # Fit lines' window, keV
    ents, els = w.mcaElementsPlan(nums)
    series = w.mcaElementsSeries(nums, ents, els)
    assert inp.numbers == tuple(sorted(series))
    for k, el in enumerate(inp.numbers):                                    # the per-element fits' own series
        assert all(np.array_equal(a, b) for a, b in zip(inp.elements[k], series[el]))
    dt = mcaelements_fit.dt_factors_of(fitlines.elements_dt_factors(ents, sorted(series)), sorted(series),
                                       series, len(nums))
    assert np.array_equal(inp.dt_factors, dt)
    assert inp.beam_kev is None                     # the synthetic file's beam is fixed: the gate holds no scatter
    cd = w.mcaCompareData
    assert cd is not None and cd.key == w.mcaElementsKeyOf(nums) and cd.P == 3 and not cd.stopped
    assert np.array_equal(cd.frame, [n + 1 for n in nums]) and cd.rates is not None
    assert any(m.startswith('Compare: 3 of 3 presets fitted') for m in recorder.messages)
    assert w.mcaIntData is rows and w.mcaElementsData is elements            # Fit lines' results untouched
    assert _button(w).text() == 'Compare' and _export(w).isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_compare_starts_without_the_per_element_fits(window, qapp, tmp_path, compare, recorder):
    """One rule in both views (views.mcacompare.BUTTON_NEEDS): Fit lines with per-element spectra; the per-element
    fits need not have finished (as after a Stop during them), since compare fits the elements itself."""
    w = _fitted(window, qapp, tmp_path)
    w.mcaElementsData = None                       # as after a Stop during the per-element fits: the sum stands
    _show(w, qapp)
    assert _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_TIP + addendumtip.SEP)
    _run(w, qapp)
    assert w.mcaCompareData is not None and w.mcaElementsData is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_nine_pages_draw_from_the_result(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    for k, layout in enumerate(CV.COMPARE):
        e = _page(w, qapp, k)
        texts = _texts(e)
        assert CV.WAITS_TEXT not in texts and CV.AGAIN not in texts and CV.NONE_YET not in texts, layout.name
        assert ('reference: %s' % cd.reference) in _title(e)
        for l in _labelled(e):
            for n in cd.names:
                if l.get_label() == n:
                    assert l.get_color() == cd.colour(n)
    e = _page(w, qapp, 0)
    assert e['pick'].isEnabled() and [e['axes']['r%d' % k].get_visible() for k in range(3)] == [True] * 3
    e = _page(w, qapp, 8)
    assert len(e['axes']['table'].tables) == 1
    e = _page(w, qapp, 1)
    assert cd.reference in e['axes']['vs_ref_pct'].get_ylabel() and not e['pick'].isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_picks_and_the_reference_follow_the_list(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    lst = _list(w)
    first = [lst.item(k) for k in range(lst.count()) if lst.item(k).isSelected()]
    first[0].setSelected(False)                                    # keep two
    qapp.processEvents()
    two = [it.text() for it in first[1:]]
    assert w.mcaComparePicks == two
    r = _ref(w)
    assert [r.itemText(k) for k in range(r.count())] == two
    r.setCurrentIndex(1)
    calls = _run(w, qapp)
    assert calls[0][2][0].reference == two[1] and w.mcaCompareData.reference == two[1]
    for it in first[1:]:
        it.setSelected(False)
    qapp.processEvents()
    assert not _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_PICKS % MC.MAX_PRESETS + addendumtip.SEP)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_more_presets_than_colours_are_refused(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    store = {}
    for k in range(3):
        p = mcapresets.built_in('gauss')
        p['line']['pull_centre_ev'] = 5.0 + k
        store, _ = mcapresets.save_user(store, 'mine %d' % k, p)
    w.setPreference('mca_presets', store)
    _show(w, qapp)
    lst = _list(w)
    for k in range(lst.count()):
        lst.item(k).setSelected(True)
    qapp.processEvents()
    assert len(w.mcaComparePicks) == 9 > MC.MAX_PRESETS
    assert not _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_PICKS % MC.MAX_PRESETS + addendumtip.SEP)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_pick_no_longer_offered_is_never_dropped_silently(window, qapp, tmp_path, compare, recorder):
    """A preset ticked that vanished from the list's source while the tab was on show (a saved preset removed, the
    preset in use edited): Compare is not run with fewer presets, nor with none; the list is made again and said."""
    w = _fitted(window, qapp, tmp_path)
    store, _ = mcapresets.save_user({}, 'mine', mcapresets.built_in('gauss'))
    w.setPreference('mca_presets', store)
    _show(w, qapp)
    calls = []
    w.runInBackground = lambda *a, **k: calls.append(a)
    try:
        for picks in (['mine'], ['mine', w.mcaComparePicks[0]]):
            w.prefs['mca_presets'] = store
            w.mcaCompareFill()
            lst = _list(w)
            for k in range(lst.count()):
                lst.item(k).setSelected(lst.item(k).text() in picks)
            qapp.processEvents()
            assert sorted(w.mcaComparePicks) == sorted(picks)
            w.prefs['mca_presets'] = {}              # the preset removed, with no refresh of the list

            n = len(recorder.messages)
            w.mcaCompare()
            assert calls == [] and w.mcaCompareData is None
            assert any('no longer offered: "mine"' in m for m in recorder.messages[n:])
            names = [_list(w).item(k).text() for k in range(_list(w).count())]
            assert 'mine' not in names and 'mine' not in w.mcaComparePicks and w.mcaComparePicks
    finally:
        del w.runInBackground
    assert recorder.exceptions == []


@pytest.mark.gui
def test_stop_keeps_the_presets_finished(window, qapp, tmp_path, compare, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    _show(w, qapp)
    seen = _gated(w, qapp, monkeypatch, lambda w_: _button(w_).click())
    assert seen == ['Stop comparing']
    cd = w.mcaCompareData
    assert cd is not None and cd.stopped and cd.drawn() == [cd.names[0]]
    assert 'stopped: 2 of 3 presets not fitted' in _title(w.mcaCheckShown())
    assert w.mcaIntData is rows and w.mcaElementsData is elements and _button(w).text() == 'Compare'
    assert any('(stopped)' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_cancel_keeps_the_sum_and_the_element_results(window, qapp, tmp_path, compare, recorder):
    from lss_core import progress as progressmod
    w = _fitted(window, qapp, tmp_path)
    rows, elements = w.mcaIntData, w.mcaElementsData
    before = [list(r) for r in rows]
    _show(w, qapp)

    def cancelled(real, label, fn, *a, **k):
        raise progressmod.Cancelled()
    _run(w, qapp, wrap=cancelled)
    assert w.mcaCompareData is None
    assert w.mcaIntData is rows and [list(r) for r in w.mcaIntData] == before and w.mcaElementsData is elements
    assert any('Compare: stopped before any preset was kept' in m for m in recorder.messages)
    assert _button(w).text() == 'Compare' and _button(w).isEnabled()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stop_whose_result_does_not_come_back_says_so(window, qapp, tmp_path, compare, recorder):
    from lss_core import procjob
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)

    def timed_out(real, label, fn, *a, **k):
        raise procjob.StopTimedOut('cancelled: no result within %g s of Stop' % procjob.SOFT_STOP_S)
    seen = len(recorder.messages)
    _run(w, qapp, wrap=timed_out)
    new = recorder.messages[seen:]
    assert w.mcaCompareData is None
    assert any('did not come back within %g s of Stop' % procjob.SOFT_STOP_S in m for m in new), new
    assert not any('before any preset was kept' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_result_after_the_preference_was_turned_off_is_dropped(window, qapp, tmp_path, compare, monkeypatch,
                                                                  recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _gated(w, qapp, monkeypatch, lambda w_: w_.setPreference('mca_elements', False))
    assert w.mcaCompareData is None
    assert any('turned off while the presets were compared' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stale_selection_says_compare_again_and_a_new_fit_lines_clears(window, qapp, tmp_path, compare, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    assert w.mcaCompareData is not None
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    _show(w, qapp)
    w.mcaCheckChanged()
    for k in range(len(CV.COMPARE)):
        e = _page(w, qapp, k)
        assert CV.AGAIN in _texts(e) and not _labelled(e)
        assert 'comparison kept is not of the spectra on show' in e['canvas'].toolTip()
    assert not _button(w).isEnabled() and _button(w).toolTip().startswith(CV.BUTTON_NEEDS.split('%s')[0])
    assert not _export(w).isEnabled()
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    T._fit(w, qapp)
    assert w.mcaCompareData is None
    _show(w, qapp)
    w.mcaCheckChanged()
    assert CV.NONE_YET in _texts(w.mcaCheckShown()) and _button(w).isEnabled()
    assert w.mcaCheckShown()['canvas'].toolTip() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_spectra_of_other_energies_are_refused(window, qapp, tmp_path, compare, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    nums = w.mcaFitsCurrent()['nums']
    real = w.mcaKeV

    def shifted(n):
        d = real(n)
        if n == nums[1]:
            d[:, 0] += 0.01                     # another calibration, the same channels
        return d
    monkeypatch.setattr(w, 'mcaKeV', shifted)
    seen = len(recorder.messages)
    assert _run(w, qapp) == [] and w.mcaCompareData is None
    new = recorder.messages[seen:]
    assert any('cannot be compared as one series' in m and 'different energy axes' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_showing_the_sub_tab_with_nothing_to_pick_keeps_the_shared_pick(window, qapp, tmp_path, compare, recorder):
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    w.mcaCheckPicked = 2
    e = _show(w, qapp)
    assert w.mcaCheckPicked == 2 and e['pick'].value() == 1
    assert recorder.exceptions == []


@pytest.mark.gui
def test_fit_lines_live_fits_do_not_redraw_the_page(window, qapp, tmp_path, compare, monkeypatch, recorder):
    w = _fitted(window, qapp, tmp_path)
    cur = w.mcaFitsCurrent()
    nums, fit = cur['nums'], cur['each'][0]
    e = _show(w, qapp)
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
def test_closing_the_window_ends_a_running_compare_at_once(window, qapp, recorder):
    from PyQt5.QtGui import QCloseEvent

    class Running:
        done = False
        killed = 0

        def kill(self):
            self.killed += 1
    task = Running()
    window.__dict__.setdefault('backgroundTasks', {})[window.COMPARE_LABEL] = task
    try:
        window.closeEvent(QCloseEvent())
    finally:
        window.backgroundTasks.pop(window.COMPARE_LABEL, None)
    assert task.killed == 1 and window.mcaCompareClosing is True
    assert recorder.exceptions == []


@pytest.mark.gui
def test_hover_over_a_point_gives_compares_words(window, qapp, tmp_path, compare, recorder):
    from matplotlib.backend_bases import MouseEvent
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    e = _page(w, qapp, 1)
    e['canvas'].draw()
    ax = e['axes']['vs_ref_pct']
    name, xs, ys = ax._lss_cmp_points[0]
    px, py = ax.transData.transform((xs[0], ys[0]))
    text = CV.point_words(e['axes'], e['state'], MouseEvent('motion_notify_event', e['canvas'], px, py))
    assert text.startswith(name + ', point 1') and 'fake words' in text
    w.mcaMetaHover(e, MouseEvent('motion_notify_event', e['canvas'], px, py))      # the window's hover runs
    assert recorder.exceptions == []


@pytest.mark.gui
def test_to_workbook_saves_the_summary_as_one_result(window, qapp, tmp_path, compare, recorder):
    w = _fitted(window, qapp, tmp_path)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    _export(w).click()
    qapp.processEvents()
    wb = workbookmod.Workbook(w.workbookPath())
    saved = wb.results(kind=MC.KIND)
    assert len(saved) == 1 and saved[0]['label'] == MC.LABEL
    assert np.asarray(wb.data(saved[0]['id']), float).shape[0] == len(cd.names)
    st = json.loads(saved[0]['settings'])
    assert st['presets'] == list(cd.names) and st['reference'] == cd.reference
    assert wb.wb.sheetnames == list(workbookmod.SHEETS)
    assert recorder.exceptions == []


# ---- task 5: Element checks' preset selector ---------------------------------------------------------------------------

def _selector(w):
    return _find(w, 'QComboBox', 'mcaMetaPresetComboBox')


def _meta_show(w, qapp):
    tabs, names = _names(w)
    tabs.setCurrentIndex(names.index('Element checks'))
    qapp.processEvents()
    return w.mcaCheckShown()


@pytest.mark.gui
def test_the_selector_reads_fit_lines_fits_until_a_preset_is_compared(window, qapp, tmp_path, compare, recorder):
    from views import mcameta as MV
    w = _fitted(window, qapp, tmp_path)
    s = _selector(w)
    assert s is not None and s.count() == 1 and s.itemText(0) == CV.SELECTOR_FIT_LINES and s.itemData(0) is None
    assert s.toolTip().startswith(CV.SELECTOR_TIP + addendumtip.SEP)
    assert s.property('addendum') == 'exp.fluo.meta-preset'
    e = _meta_show(w, qapp)
    assert e['pages'] == MV.ELEMENT_CHECKS and e['state']['meta'] is not None
    _show(w, qapp)
    _run(w, qapp)                    # the double gives no fits: no preset is offered
    assert s.count() == 1
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_selector_draws_a_compared_presets_element_checks(window, qapp, tmp_path, monkeypatch, recorder):
    from lss_core import mcameta
    w = _fitted(window, qapp, tmp_path)
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    _show(w, qapp)
    _run(w, qapp)
    cd = w.mcaCompareData
    s = _selector(w)
    assert [s.itemText(k) for k in range(s.count())] == [CV.SELECTOR_FIT_LINES] + list(cd.names)
    s.setCurrentIndex(2)
    e = _meta_show(w, qapp)
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    pu = w.mcaLinePileup        # #421: the synthetic seven-element Xspress3X file is corrected ('auto')
    assert pu is not None and (pu.sum_factor > 1).all()
    d = MC.elements_data_of(cd, cd.names[1], cd.x['q'], cd.x['energy'], pileup=pu)
    want = mcameta.element_checks(d, np.asarray(w.mcaIntData, float))
    got = e['state']['meta']
    for el in want['fwhm_ev']:
        assert np.allclose(got['fwhm_ev'][el], want['fwhm_ev'][el], equal_nan=True)
    # the preset's fit carries the rows' pile-up correction, as Fit lines' own (like with like)
    assert np.allclose(got['loss_sum'], want['loss_sum'], equal_nan=True)
    raw = mcameta.element_checks(MC.elements_data_of(cd, cd.names[1], cd.x['q'], cd.x['energy']),
                                 np.asarray(w.mcaIntData, float))
    assert not np.allclose(got['loss_sum'], raw['loss_sum'], equal_nan=True)
    assert cd.names[1] in e['state']['method']
    fl = mcameta.element_checks(w.mcaElementsPaired(), np.asarray(w.mcaIntData, float))
    # the two sources differ, so that going back to Fit lines' fits below is a check that can fail
    assert any(not np.allclose(want['fwhm_ev'][el], fl['fwhm_ev'][el], equal_nan=True) for el in fl['fwhm_ev'])
    s.setCurrentIndex(0)
    qapp.processEvents()
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    for el in fl['fwhm_ev']:
        assert np.allclose(e['state']['meta']['fwhm_ev'][el], fl['fwhm_ev'][el], equal_nan=True)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_selector_says_compare_again_for_other_spectra(window, qapp, tmp_path, monkeypatch, recorder):
    from PyQt5.QtWidgets import QPushButton
    w = _fitted(window, qapp, tmp_path)
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    _show(w, qapp)
    _run(w, qapp)
    _selector(w).setCurrentIndex(1)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    e = _meta_show(w, qapp)
    w.mcaCheckChanged()
    e = w.mcaCheckShown()
    # the shared words, then the reason the Compare presets pages give (both views say it so: views.mcacompare)
    reason = w.mcaCompareState()['why']
    assert reason and e['state']['meta'] is None and e['state']['why'] == CV.stale_why(reason)
    assert e['state']['why'].startswith(CV.STALE + ': ')
    assert w.mcaCompareState()['why_tip'] == CV.stale_tip(reason)
    assert recorder.exceptions == []
