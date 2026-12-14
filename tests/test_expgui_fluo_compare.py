"""#636 §4 in the experiment layout: Fluorescence › Reduce & fit's "Compare presets" tab, which replaced its
Alternative fits tab, and the Element checks' preset selector, with the test double of compare
(tests/fake_compare.py). Synthetic data only, written under tmp_path."""
import threading

import numpy as np

import fake_compare as FC
from lss_core import mcacompare as MC
from test_expgui_fluo import _reduce_page, _settle, _window
from views import mcacompare as CV


def _page(qapp, tmp_path):
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
    assert m.result.elements is not None
    page.tabs.setCurrentIndex(page.tabs.indexOf(page.compareTab))
    qapp.processEvents()
    return w, m, page


def _texts(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def test_the_tab_waits_without_compare(qapp, recorder, tmp_path, monkeypatch):
    FC.remove(monkeypatch)
    w, m, page = _page(qapp, tmp_path)
    try:
        names = [page.tabs.tabText(k) for k in range(page.tabs.count())]
        assert CV.NAME in names and 'Alternative fits' not in names
        b = page.compareButton
        assert not b.isEnabled() and MC.WAITS in b.toolTip()
        for k in range(len(CV.COMPARE)):
            page.comparePages.setCurrentIndex(k)
            qapp.processEvents()
            assert CV.WAITS_TEXT in _texts(page.figX)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_compare_on_the_layout_runs_and_draws_every_page(qapp, recorder, tmp_path, monkeypatch):
    calls = []
    FC.install(monkeypatch, calls=calls)
    w, m, page = _page(qapp, tmp_path)
    try:
        r = m.result
        assert page.compareButton.isEnabled() and page.compareButton.toolTip() == CV.BUTTON_TIP
        picks = list(page.comparePicks)
        page.compareButton.click()
        _settle(qapp, m)
        cd = page.compare
        assert cd is not None and page.compareFor is r and list(cd.names) == picks
        c = calls[0]
        assert all(np.array_equal(a, b) for a, b in zip(c['spectra'], r.plan.data))
        assert c['line_options'] is r.plan.options and c['reference'] == page.compareRef.currentText()
        for k in range(len(CV.COMPARE)):
            page.comparePages.setCurrentIndex(k)
            qapp.processEvents()
            assert CV.WAITS_TEXT not in _texts(page.figX) and CV.NONE_YET not in _texts(page.figX)
        assert 'presets fitted' in page.status.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_stop_on_the_layout_keeps_the_presets_finished(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5.QtCore import QTimer
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    w, m, page = _page(qapp, tmp_path)
    seen = []

    def poll():
        if gate['reached'].is_set() and not seen:
            seen.append(page.compareButton.text())
            page.compareButton.click()
            gate['go'].set()
    timer = QTimer()
    timer.setInterval(5)
    timer.timeout.connect(poll)
    timer.start()
    try:
        page.compareButton.click()
        _settle(qapp, m)
        for _ in range(200):
            if page.compareRun is None:
                break
            _settle(qapp, m, t=0.1)
    finally:
        timer.stop()
        gate['go'].set()
    try:
        assert seen == ['Stop comparing']
        assert page.compare is not None and page.compare.stopped and len(page.compare.drawn()) == 1
        assert page.compareButton.text() == 'Compare'
    finally:
        w.close()
    assert recorder.exceptions == []


def test_closing_the_window_ends_a_running_compare(qapp, recorder, tmp_path, monkeypatch):
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    w, m, page = _page(qapp, tmp_path)
    try:
        page.compareButton.click()
        task = page.compareRun['task']
        assert gate['reached'].wait(30)
        w.close()
        assert task.progress.cancelled
    finally:
        gate['go'].set()
        _settle(qapp, m)
        w.close()
    assert recorder.exceptions == []


def test_a_settings_change_keeps_the_ticks(qapp, recorder, tmp_path, monkeypatch):
    FC.install(monkeypatch)
    w, m, page = _page(qapp, tmp_path)
    try:
        lst = page.compareList
        ticked = [k for k in range(lst.count()) if lst.item(k).isSelected()]
        assert len(ticked) >= 2
        lst.item(ticked[-1]).setSelected(False)
        qapp.processEvents()
        picks, first = list(page.comparePicks), lst.item(0)
        assert len(picks) == len(ticked) - 1
        m.change(x='frame')                      # display only: the page syncs, the list is not made again
        qapp.processEvents()
        assert page.comparePicks == picks and lst.item(0) is first
        assert [lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()] == picks
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_new_result_says_compare_again(qapp, recorder, tmp_path, monkeypatch):
    FC.install(monkeypatch)
    w, m, page = _page(qapp, tmp_path)
    try:
        page.compareButton.click()
        _settle(qapp, m)
        assert page.compare is not None
        page.rangeEdit.setText('4650:5350')
        page.rangeEdit.editingFinished.emit()
        _settle(qapp, m)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.compareTab))
        qapp.processEvents()
        assert CV.AGAIN in _texts(page.figX)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_element_checks_preset_selector_on_the_layout(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import mcameta
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    w, m, page = _page(qapp, tmp_path)
    try:
        s = page.metaPreset
        assert s.objectName() == 'fluoMetaPresetComboBox' and s.count() == 1 and s.toolTip() == CV.SELECTOR_TIP
        page.compareButton.click()
        _settle(qapp, m)
        cd = page.compare
        assert [s.itemText(k) for k in range(s.count())] == [CV.SELECTOR_FIT_LINES] + list(cd.names)
        s.setCurrentIndex(1)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.metaTab))
        qapp.processEvents()
        pu = m.result.plan.pileup           # #421: the synthetic seven-element Xspress3X file is corrected ('auto')
        assert pu is not None and (pu.sum_factor > 1).all()
        d = MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy'], pileup=pu)
        want = mcameta.element_checks(d, np.asarray(m.result.flu.rows, float))
        got = page.meta_state()['meta']
        assert got['fwhm_ev'].keys() == want['fwhm_ev'].keys()
        assert np.allclose(got['loss_sum'], want['loss_sum'], equal_nan=True)     # like with like
        raw = mcameta.element_checks(MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy']),
                                     np.asarray(m.result.flu.rows, float))
        assert not np.allclose(got['loss_sum'], raw['loss_sum'], equal_nan=True)
        assert page.figM.axes
    finally:
        w.close()
    assert recorder.exceptions == []
