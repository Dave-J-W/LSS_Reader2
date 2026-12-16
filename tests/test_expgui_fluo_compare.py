"""#636 §4 in the experiment layout: Fluorescence › Reduce & fit's "Compare presets" tab, which replaced its
Alternative fits tab, and the Element checks' preset selector, with the test double of compare
(tests/fake_compare.py). Synthetic data only, written under tmp_path."""
import threading

import numpy as np

import fake_compare as FC
from lss_core import mcacompare as MC
from test_expgui_fluo import _reduce_page, _settle, _window
from views import mcacompare as CV


def _dt_spec(root, factors, npts=3, name='m'):
    """test_fitlines_window._elements_spec's file with the dead-time factors ``factors`` (one per element) written
    in its #@DCT lines and multiplied into its counts, as the Xspress3X writes them."""
    import os
    import synth
    from synthetic import mca_elements as me
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name), [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts,
                          share=[1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7], name=name, dt_factors=factors)
    return spec


def _page(qapp, tmp_path, spec=None):
    from test_fitlines_window import _elements_spec
    spec = spec or _elements_spec(tmp_path)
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
        from expgui import fluo
        from lss_core import addendum
        from views import addendumtip
        assert page.compareButton.isEnabled()
        assert page.compareButton.toolTip().startswith(fluo.COMPARE_ON + addendumtip.SEP)      # the short tip + pointer
        assert page.compareButton.property('addendum') == fluo.COMPARE_KEY
        assert "the page's status line saying when it lands" in addendum.cached().entries[fluo.COMPARE_KEY].text   # moved
        card = page.findChild(type(page.compareTab), 'fluoCompareCard')
        assert card.toolTip().startswith('Nine pages that compare the presets picked' )
        assert card.toolTip().endswith(addendum.pointer(addendum.cached().entries['exp.fluo.presets-card'],
                                                        addendum.cached()))
        assert card.property('addendum') == 'exp.fluo.presets-card'
        assert 'Compare needs "Per element" ticked' in addendum.cached().entries['exp.fluo.presets-card'].text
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


def test_d6_on_the_layout_draws_the_summed_rates_as_the_window_reads_them(qapp, recorder, tmp_path, monkeypatch):
    """The layout gives compare's result its summed rates (lss_core.mcacompare.result_rates, summed_rates), in the
    window's convention (ElementSpectra.rate: the dead-time factor taken out), and D6 draws its traces."""
    import os
    from lss_core import mcaelements
    FC.install(monkeypatch)
    w, m, page = _page(qapp, tmp_path, _dt_spec(tmp_path, [1.02, 1.04, 1.06, 1.08, 1.10, 1.12, 1.14]))
    try:
        page.compareButton.click()
        _settle(qapp, m)
        cd = page.compare
        assert cd is not None and cd.rates is not None
        es = mcaelements.read(os.path.join(str(tmp_path), 'vortex', 'm_1_mca'))
        assert not np.allclose(es.dt_factor, 1.0)            # the factor is in the file: the convention shows
        assert np.allclose(cd.rates, np.nansum(es.rate(), axis=1) / 1e6)
        from lss_core import pileup
        kept_in = np.nansum(pileup.element_rates(es), axis=1) / 1e6      # the pile-up's convention: f kept in
        assert not np.allclose(cd.rates, kept_in)
        page.comparePages.setCurrentIndex(CV.COMPARE.index(CV.VS_RATE))
        qapp.processEvents()
        assert CV.NO_RATE not in _texts(page.figX)
        drawn = [l for ax in page.figX.axes for l in ax.lines if not l.get_label().startswith('_')]
        assert drawn and all(np.allclose(np.sort(l.get_xdata()), np.sort(cd.rates)) for l in drawn)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_layout_compares_without_the_per_element_fits_as_the_window_does(qapp, recorder, tmp_path, monkeypatch):
    """One rule in both views (views.mcacompare.BUTTON_NEEDS): Fit lines with per-element spectra; the per-element
    fits need not have finished (a Stop or a failure during them), since compare fits the elements itself. Without
    per-element spectra the button is off and says what it needs."""
    from lss_core import fitlines
    calls = []
    FC.install(monkeypatch, calls=calls)
    w, m, page = _page(qapp, tmp_path)
    try:
        r = m.result
        want = fitlines.elements_inputs(r.flu)
        r.elements = r.element_spectra = r.element_dt = r.meta = None     # as after a Stop during the per-element fits
        page.compare_state()
        assert page.compareButton.isEnabled()
        page.compareButton.click()
        _settle(qapp, m)
        assert page.compare is not None and page.compareFor is r
        c = calls[0]
        assert len(c['elements']) == len(want[0])
        assert all(np.array_equal(a, b) for a, b in zip(c['elements'][0], want[0][sorted(want[0])[0]]))
        r.flu.elements = None                         # no per-element spectra at all
        page.compare_state()
        b = page.compareButton
        from expgui import fluo
        from lss_core import addendum
        from views import addendumtip
        why = page.compare_target_why(r)
        assert 'no per-element spectra' in why
        assert not b.isEnabled()
        # the reason is live: it stays in the short tooltip, with the pointer after it (M11); the rule moved
        assert b.toolTip() == addendumtip.text(fluo.COMPARE_NEEDS % why, fluo.COMPARE_KEY)
        assert 'Per element' in b.toolTip() and 'no per-element spectra' in b.toolTip()
        assert 'Fit lines first, on a file of several elements with the per-element fits on' in \
            addendum.cached().entries[fluo.COMPARE_KEY].text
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
        assert page.canX.toolTip() == CV.stale_tip(CV.OTHER_RESULT)      # the window's words, the layout's reason
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_element_checks_preset_selector_on_the_layout(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import mcameta
    FC.install(monkeypatch, fit_factory=FC.real_fit)
    w, m, page = _page(qapp, tmp_path)
    try:
        s = page.metaPreset
        assert s.objectName() == 'fluoMetaPresetComboBox' and s.count() == 1
        from lss_core import addendum
        assert s.property('addendum') == 'exp.fluo.meta-preset' and not addendum.too_long(s.toolTip().split('\n\n')[0])
        idea = 'Whose per-element fits the Element checks pages read'
        assert CV.SELECTOR_TIP.startswith(idea) and idea in addendum.cached().entries['exp.fluo.meta-preset'].text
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


def test_a_fault_reading_the_rates_never_loses_the_comparison():
    """compare_wait reads D6's summed rates while compare runs: any fault there (not only a file error) gives no
    rates, and compare's result still comes back (the rates are D6's axis only)."""
    from expgui import fluo

    class Task:
        def get(self):
            return 'the comparison'

    class Flu:
        def rate_source(self):
            raise RuntimeError('an unexpected fault')

    assert fluo.compare_wait(Task(), Flu(), {}) == ('the comparison', None)
