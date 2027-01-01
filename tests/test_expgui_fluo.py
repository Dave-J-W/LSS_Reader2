"""The experiment layout's Fluorescence experiment, functional (#399, part 2). Its pages (expgui/fluo.py) share one
model whose every number is an lss_core call: what a page shows must be what a script gets (Experiment.fluorescence
and FluorescenceResult.fit_lines, Fit lines' own path in lss_core.fitlines, Experiment.exafs,
Experiment.burn_fluorescence), saved once into the workbook in the output folder (never beside the data) and
compared from it. Synthetic data only: NX school has no MCA."""
import functools
import os
import threading
import time

import numpy as np
import pytest

import synth
from expgui import base
from expgui import fluo as F
from lss_core import fitlines, live, workbook
from lss_core.experiment import Experiment

XF_RANGE = '5600:7200'


def _settle(qapp, model=None, t=120):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (model is None or not model.running) and not base._LIVE:
            break
    qapp.processEvents()


def _xf(tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    return spec


def _model(qapp, spec, out, scans=None, **settings):
    m = F.FluoModel()
    m.open(spec, out, [])
    m.select(scans or sorted(m.exp.scans))
    m.settings.update(settings)
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None, m.error
    return m


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp)
    return w


def _core_rows(spec, scans, lines_fit):
    flu = Experiment(spec).fluorescence(scans)
    flu.fit_lines(**{k: v for k, v in lines_fit.items() if k in fitlines.FIT_LINES_KEYS})
    return np.asarray(flu.rows, float)


def test_the_file_s_mca_runs_are_series(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [])
    runs = [s for s in m.series if s['kind'] == F.MCA]
    assert len(runs) == 1 and runs[0]['scans'] == sorted(m.exp.scans)
    assert m.settings['fit_options'] == fitlines.DEFAULT_OPTIONS
    assert m.settings['line_options'] == fitlines.line_options({})
    assert F.mode_of(m.exp, runs[0]['scans']) == 'xfntr'
    assert recorder.exceptions == []


def test_sums_wait_for_a_range_and_are_not_auto_saved(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    r = m.result
    assert r.mode == 'xfntr' and r.waiting == F.WAIT_RANGE and r.outcome is None
    np.testing.assert_allclose(np.asarray(r.flu.rows, float),
                               np.asarray(Experiment(spec).fluorescence(r.scans).rows, float), rtol=1e-12)
    assert m.last_saved is None and not os.path.exists(m.workbook_path())
    assert len(r.monc) == len(r.flu.spectra) and all(v == v for v in r.monc)   # each spectrum's own #Monc
    assert recorder.exceptions == []


def test_fit_lines_on_the_page_equals_the_core_and_is_saved_once(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), range_ev=XF_RANGE)
    r = m.result
    assert r.waiting == '' and r.outcome.empty == '' and len(r.flu.rows[0]) == 7
    np.testing.assert_allclose(np.asarray(r.flu.rows, float), _core_rows(spec, r.scans, r.outcome.lines_fit),
                               rtol=1e-10)
    assert r.flu.command == r.outcome.command and r.notices[-1][0].startswith('Fit lines, %d spectra' % len(r.scans))
    _call, res, _used, _pts = live.remake(r.recipe, r.scans, Experiment(spec))
    np.testing.assert_allclose(np.asarray(res.rows, float), np.asarray(r.flu.rows, float), rtol=1e-10)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('fluorescence')) == 1 and m.last_saved
    first = m.last_saved
    m.reset()
    assert m.reduce()
    _settle(qapp, m)
    assert m.last_saved == first and len(workbook.Workbook(m.workbook_path()).results('fluorescence')) == 1
    assert recorder.exceptions == []


def test_the_check_state_is_made_in_the_job(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), range_ev=XF_RANGE)
    r = m.result
    st = r.check
    assert st['rows']['xname'] == 'qz' and len(st['spectra']) == len(r.scans) and st['view'][0] < st['view'][1]
    assert sorted(r.check_rows) == sorted(F.X_KEYS) and r.check_rows['frame']['xname'] == 'frame'
    np.testing.assert_array_equal(r.check_rows['energy']['x'], np.asarray(r.flu.rows, float)[:, 2])
    assert recorder.exceptions == []


def test_stop_ends_fit_lines(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod

    def held(plan, progress=None):
        while True:
            progress.check()
            time.sleep(0.005)
    monkeypatch.setattr(fitlines, 'run', held)
    m = F.FluoModel()
    m.open(_xf(tmp_path), str(tmp_path / 'out'), [])
    m.select(sorted(m.exp.scans))
    m.settings['range_ev'] = XF_RANGE
    assert m.reduce()
    time.sleep(0.2)
    assert m.stop()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and F.status_text(m) == fitlines.STOPPED
    assert recorder.exceptions == []


def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = F.fluo_job

    def held(exp, scans, st, progress=None):
        gate.wait(30)
        return real(exp, scans, st, progress)
    monkeypatch.setattr(F, 'fluo_job', held)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    m.select(sorted(m.exp.scans))
    m.settings['range_ev'] = XF_RANGE
    assert m.reduce() and m.running
    p = m.job_progress
    w.close()
    assert p is not None and p.cancelled                  # closing stopped the run (M1 of Task 5's review)
    sip.delete(w)
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert not os.path.exists(workbook.path_for(spec, str(tmp_path / 'out'))) or \
        not workbook.Workbook(workbook.path_for(spec, str(tmp_path / 'out'))).results('fluorescence')


def test_a_file_without_scans_opens_every_fluorescence_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line (f2eac559)
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        assert m.exp is not None and m.series == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in F.PAGES:
            w.goto('fluorescence', st)
            qapp.processEvents()
            assert w.pages[('fluorescence', st)].isVisible()
        assert F.status_text(m).startswith('Choose scans')
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_fluorescence_pages_long_tooltips_are_short_with_a_pointer_to_their_entries(qapp, recorder, tmp_path):
    """Tranche 6b (#647): the 22 controls that had long tooltips carry one short sentence and the pointer to their
    entry (a key of its own, or the main window's entry that the control shares, whose controls list names it)."""
    from PyQt5.QtWidgets import QWidget
    from lss_core import addendum
    from views import addendumtip
    keys = {'fluoRawElementComboBox': 'mca.lines', 'fluoRawFactsLabel': 'exp.fluo.raw-facts',
            'fluoRecommendedCheckBox': 'prefs.mca-fit-recommended', 'fluoElementsCheckBox': 'prefs.per-element-fits',
            'fluoFitPushButton': 'mca.fit-lines', 'fluoExafsBoxLineEdit': 'exp.fluo.exafs-box',
            'fluoNoticesList': 'exp.fluo.notices',
            'fluoCheckCard': 'exp.fluo.check-card', 'fluoElementsCard': 'exp.fluo.elements-card',
            'fluoMetaComboBox': 'exp.fluo.meta-page', 'fluoMetaPresetComboBox': 'exp.fluo.meta-preset',
            'fluoMetaCard': 'exp.fluo.meta-card', 'fluoComparePageComboBox': 'exp.fluo.presets-page',
            'fluoComparePresetsListWidget': 'exp.fluo.presets-list',
            'fluoCompareReferenceComboBox': 'exp.fluo.presets-reference',
            'fluoComparePushButton': 'exp.fluo.presets-compare', 'fluoDynamicsComboBox': 'exp.fluo.burn-series',
            'fluoDynamicsWindowLineEdit': 'exp.fluo.burn-line', 'fluoDynamicsRunPushButton': 'exp.fluo.burn-run',
            'fluoCompareQcCheckBox': 'exp.fluo.compare-qc'}
    book = addendum.cached()
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        for name, key in keys.items():
            wdg = w.findChild(QWidget, name)
            assert wdg is not None, name
            assert wdg.property('addendum') == key, name
            tip = wdg.toolTip()
            assert tip.endswith(addendum.pointer(book.entries[key], book)), name
            assert not addendum.too_long(addendumtip.short_part(tip, True)), name
            assert name in book.entries[key].controls, (name, key)
        card = [c for c in w.findChildren(QWidget, 'fluoCompareCard') if c.property('addendum') == 'exp.fluo.presets-card']
        assert len(card) == 1 and card[0].toolTip().endswith(addendum.pointer(book.entries['exp.fluo.presets-card'], book))
        assert 'the first %d spectra' % F.RAW_SHOWN in book.entries['exp.fluo.raw-facts'].text
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


def test_the_raw_page(qapp, recorder, tmp_path):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['fluorescence'] == 'expgui.fluo'
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert 'Fluorescence' in W.functional_names(w.modules)
        m = w.models['fluorescence']
        assert isinstance(m, F.FluoModel)
        for st, cls in F.PAGES.items():
            assert isinstance(w.pages[('fluorescence', st)], cls)
            assert w.pages[('fluorescence', st)].objectName() == 'fluo%sPage' % st.capitalize()
            w.goto('fluorescence', st)                    # every page drawn (PAGES grows with Tasks 6, 8, 9)
            qapp.processEvents()
            assert w.pages[('fluorescence', st)].isVisible()
        _settle(qapp, m)
        raw = w.pages[('fluorescence', 'raw')]
        s0 = m.series[0]                                 # its first series, as the Data dock chooses it
        m.select(s0['scans'], s0['label'])
        m.reduce()
        w.goto('fluorescence', 'raw')
        _settle(qapp, m)
        assert m.result is not None and raw.shown == min(len(m.result.flu.spectra), F.RAW_SHOWN)
        assert raw.facts.text().count('\n') + 1 == raw.shown
        k = raw.element.findData('Fe K')                 # xrf_lines.elements()' names: 'Fe K', 'Pb L', ...
        assert k >= 0
        raw.element.setCurrentIndex(k)
        assert raw.markers and all(mk['energy'] > 100 for mk in raw.markers)       # eV on the eV axis
    finally:
        w.close()
    assert recorder.exceptions == []


def _reduce_page(qapp, w, m, scans, rng):
    page = w.pages[('fluorescence', 'reduce')]
    w.goto('fluorescence', 'reduce')
    m.select(scans)
    page.rangeEdit.setText(rng)
    page.rangeEdit.editingFinished.emit()
    _settle(qapp, m)
    return page


def test_reduce_page_fits_lines_draws_its_checks_saves_and_exports(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    out = str(tmp_path / 'out')
    w = _window(qapp, spec, out)
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), XF_RANGE)
        r = m.result
        assert m.settings['range_ev'] == XF_RANGE and r.outcome is not None and r.outcome.empty == ''
        np.testing.assert_allclose(np.asarray(r.flu.rows, float), _core_rows(spec, r.scans, r.outcome.lines_fit),
                                   rtol=1e-10)
        assert page.notices.count() == len(r.notices) and page.status.text() == ''
        assert len(page.figI.axes[0].containers) == 2                    # the reader's fit and XeRay
        assert not page.figC.axes and not page.figE.axes                 # hidden tabs: drawn when shown (M2)
        for k in range(page.tabs.count()):
            page.tabs.setCurrentIndex(k)
            qapp.processEvents()
        assert len(page.figC.axes) >= 4                                   # the Fit check's four panels
        st = page.check_state()
        assert st['rows']['xname'] == 'qz' and st['picked'] == 0
        page.xCombo.setCurrentIndex(0)
        assert page.check_state()['rows']['xname'] == 'frame' and m.settings['x'] == 'frame'
        assert m.last_saved and page.prov.text().endswith('saved %s' % m.last_saved)
        paths = page.export_to(str(tmp_path / 'export' / 'xf'))
        assert any(p.endswith('_flu.txt') for p in paths) and all(os.path.exists(p) for p in paths)
        assert all(os.path.dirname(p) == str(tmp_path / 'export') for p in paths)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_bad_range_is_said_not_fitted(qapp, recorder, tmp_path):
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), 'six to seven')   # the reduce on show runs after it
        assert m.settings['range_ev'] == '' and m.result is not None and m.result.outcome is None
        assert 'lo:hi' in page.status.text() and page.typed_error == page.status.text()   # kept over the redraw
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        _settle(qapp, m)
        assert page.typed_error == '' and m.result.outcome is not None and 'lo:hi' not in page.status.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_stop_button_stops_fit_lines(qapp, recorder, tmp_path, monkeypatch):
    def held(plan, progress=None):
        while True:
            progress.check()
            time.sleep(0.005)
    monkeypatch.setattr(fitlines, 'run', held)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(sorted(m.exp.scans))
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        qapp.processEvents()
        assert m.running and page.fitButton.text() == 'Stop fitting'
        page.fitButton.click()
        _settle(qapp, m)
        assert page.status.text() == fitlines.STOPPED and page.fitButton.text() == 'Fit lines'
        monkeypatch.undo()
        page.fitButton.click()                                            # Fit lines again: it fits
        _settle(qapp, m)
        assert m.result is not None and m.result.outcome is not None
    finally:
        w.close()
    assert recorder.exceptions == []


def test_per_element_fits_on_the_page_equal_the_core(qapp, recorder, tmp_path):
    from test_fitlines_window import _elements_spec
    from lss_core import mcaelements_store, mcapresets
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
        r = m.result
        assert r.elements is not None
        exp = Experiment(spec)
        flu = exp.fluorescence(r.scans, elements=True)
        pars = [p for _s, _n, _d, p in exp.spectra(r.scans)]
        lo = fitlines.line_options({})
        pu, _w, parg = fitlines.pileup_for_result(flu, lo)                      # #421: on by default, Xspress3X
        assert pu is not None and parg == 'auto'
        # the window's preset, as the layout takes it (``_settings``: mcapresets.from_legacy as the window starts);
        # since #773 the default's per-element fit differs from the fit with no preset (its tail length's law)
        pre = mcapresets.from_legacy(None, None)
        p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400', line_opts=lo,
                          pileup=pu, elements_extra=mcapresets.to_legacy(pre)[2], preset=pre)
        both = fitlines.run(p)
        spectra, dt = fitlines.elements_inputs(flu)
        eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))           # #642: with the beams
        d = fitlines.elements_rows(fitlines.run_elements(spectra, p.data, eo, both), list(range(len(pars))), pars,
                                   pileup=p.pileup)[1]
        np.testing.assert_allclose(mcaelements_store.long_rows(r.elements)[0], mcaelements_store.long_rows(d)[0],
                                   rtol=1e-10, equal_nan=True)
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.elementsTab))
        qapp.processEvents()
        assert len(page.figE.axes) >= 8                                   # seven elements and the sum
        page.tabs.setCurrentIndex(page.tabs.indexOf(page.metaTab))
        for k in range(page.metaCombo.count()):
            page.metaCombo.setCurrentIndex(k)
            qapp.processEvents()
            assert page.figM.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('fluorescence elements')) == 1 and len(wb.results('fluorescence')) == 1
        assert page.tabs.indexOf(page.compareTab) >= 0 and page.compareButton.objectName() == 'fluoComparePushButton'
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_layout_gives_the_per_element_fits_the_window_s_beams_and_dead_time_factors(qapp, recorder, tmp_path,
                                                                                        window, monkeypatch):
    """#642: the layout's per-element fits had no beam energies, so the line model never held the scatter there,
    while the window's did. For the same file the layout now hands the fits the window's beams (each spectrum's
    #Energy) and the window's dead-time factors."""
    from test_fitlines_window import _elements_spec, _open_elements
    seen = []
    real = fitlines.run_elements

    def spy(spectra, data, options, both, progress=None):
        seen.append(options)
        return real(spectra, data, options, both, progress)
    monkeypatch.setattr(fitlines, 'run_elements', spy)
    spec = _elements_spec(tmp_path / 'layout')
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
        assert m.result.elements is not None
    finally:
        w.close()
    assert len(seen) == 1
    layout = seen[0]
    mw = _open_elements(window, qapp, tmp_path / 'window')
    nums = mw.selectedMcaScanNums
    ents, _elements = mw.mcaElementsPlan(nums)
    beams = fitlines.elements_beams(ents)
    assert len(beams) == 3 and np.all(np.isfinite(beams))                 # the file's #Energy at every point
    np.testing.assert_array_equal(layout['beams'], beams)
    dt = fitlines.elements_dt_factors(ents, sorted(layout['dt_factors']))
    assert {e: list(v) for e, v in layout['dt_factors'].items()} == {e: list(v) for e, v in dt.items()}
    assert recorder.exceptions == []


def test_pars_beams_takes_elements_beams_rule():
    assert fitlines.pars_beams([{'Energy': 10.2}, {'Energy': 0}, {}, None, {'Energy': 'x'}])[0] == 10.2
    assert np.all(np.isnan(fitlines.pars_beams([{'Energy': 0}, {}, None, {'Energy': 'x'}, {'Energy': -1}])))


def _held_run(plan, progress=None):
    while True:
        progress.check()
        time.sleep(0.005)


def test_a_stop_keeps_what_was_on_show_and_saves_nothing_under_the_new_settings(qapp, recorder, tmp_path,
                                                                                 monkeypatch):
    """M2 of Task 5's review: after "Stop fitting" the page says the fits and plots are as they were, so they are (the
    result made before stays, with its settings), and the auto-save does not record it under the settings of the run
    stopped. M4: the busy text names the button as it reads."""
    from lss_core import progress as progressmod
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), XF_RANGE)
        before, made, first = m.result, m.made_with, m.last_saved
        assert before.outcome is not None and first and len(m.saved_keys) == 1
        monkeypatch.setattr(fitlines, 'run', _held_run)
        page.rangeEdit.setText('5700:7100')
        page.rangeEdit.editingFinished.emit()
        qapp.processEvents()
        assert m.running and page.fitButton.text() == 'Stop fitting'
        assert '"%s"' % page.fitButton.text() in page.status.text()
        page.fitButton.click()
        _settle(qapp, m)
        assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == fitlines.STOPPED
        assert m.result is before and m.made_with == made and not m.current() and not page.saveButton.isEnabled()
        assert len(page.figI.axes[0].containers) == 2                    # still drawn: the fit made before
        assert w.pages[('fluorescence', 'raw')].shown > 0
        assert list(m.saved_keys.values()) == [first] and (tuple(m.scans), m.settings_key()) not in m.saved_keys
        assert len(workbook.Workbook(m.workbook_path()).results('fluorescence')) == 1
        assert 'Fit lines %s eV' % XF_RANGE in page.prov.text()           # the settings it was made with
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_stop_during_the_element_fits_keeps_the_sum_unsaved(qapp, recorder, tmp_path, monkeypatch):
    """M3 of Task 5's review: a Stop during the per-element fits leaves the sum, with ELEMENTS_STOPPED; it is not
    saved by itself and its key is not recorded, so the next full reduce with the same settings saves the elements."""
    from test_fitlines_window import _elements_spec
    entered = threading.Event()

    def held(spectra, data, options, both, progress=None):
        entered.set()
        _held_run(None, progress)
    monkeypatch.setattr(fitlines, 'run_elements', held)
    m = F.FluoModel()
    m.open(_elements_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select(sorted(m.exp.scans))
    m.settings.update(range_ev='4600:5400', elements=True)
    assert m.reduce()
    end = time.time() + 120
    while not entered.is_set() and time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)
    assert entered.is_set() and m.stop()
    _settle(qapp, m)
    r = m.result
    assert m.error is None and r.stopped and r.elements is None and r.outcome is not None
    assert fitlines.ELEMENTS_STOPPED in [t for t, _l in r.notices] and F.status_text(m) == ''
    assert m.last_saved is None and m.saved_keys == {} and not os.path.exists(m.workbook_path())
    monkeypatch.undo()
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None and m.result.elements is not None and not m.result.stopped
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('fluorescence')) == 1 and len(wb.results('fluorescence elements')) == 1
    assert recorder.exceptions == []


def test_a_new_file_during_a_run_stops_it_and_drops_its_result(qapp, recorder, tmp_path, monkeypatch):
    """M7 of Task 5's review: another file opened while Fit lines runs ends the run (its Progress cancelled) and its
    result is dropped, neither kept nor saved."""
    monkeypatch.setattr(fitlines, 'run', _held_run)
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(sorted(m.exp.scans))
    m.settings['range_ev'] = XF_RANGE
    assert m.reduce()
    p = m.job_progress
    assert p is not None and not p.cancelled
    spec2, _truth = synth.make_xfntr_dataset(tmp_path / 'xf2')
    m.open(spec2, str(tmp_path / 'out2'), [])
    assert p.cancelled
    _settle(qapp, m)
    assert not m.running and m.result is None and m.error is None and m.scans == [] and m.spec == spec2
    assert not os.path.exists(workbook.path_for(spec, str(tmp_path / 'out')))
    assert recorder.exceptions == []


def test_log_y_redraws_without_a_reduce(qapp, recorder, tmp_path):
    """M7 of Task 5's review: "Log y" is display only: the pages redraw, nothing is reduced again."""
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        raw = w.pages[('fluorescence', 'raw')]
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), XF_RANGE)
        w.goto('fluorescence', 'raw')
        _settle(qapp, m)
        r, made = m.result, m.made_with
        assert r is not None and raw.log.isChecked() and raw.panel._plot['logy'] is True
        assert page.figI.axes[0].get_yscale() == 'log'
        raw.log.setChecked(False)
        assert not m.running and m.result is r and m.made_with == made and m.settings['log'] is False
        assert raw.panel._plot['logy'] is False and page.figI.axes[0].get_yscale() == 'linear'
        raw.log.setChecked(True)
        assert not m.running and m.result is r and raw.panel._plot['logy'] is True
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_facts_say_what_the_header_lacks(qapp, recorder):
    """M8 of Task 5's review: a header without Channels prints '?', not a guess."""
    r = F.FluoResult(mode='xfntr', scans=[1], pars=[{'Q': [0, 0, 0.02], 'Energy': 10.0}], ids=[(1, 1)],
                     monc=[float('nan')])
    assert F.facts_text(r).endswith('elements ?')
    assert recorder.exceptions == []


def _escan(tmp_path):
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['escan'])
    d = m.get('escan')                         # the DataSet (Manifest.run would evaluate its call)
    return m.spec_path(d), list(d.scans)


def test_exafs_on_the_page_equals_the_core_saved_and_exported(qapp, recorder, tmp_path):
    from lss_core import exafs as ex
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        assert m.result.mode == 'exafs' and page.stack.currentIndex() == 1
        # the synthetic run starts at an edge of the table: the default box is that edge's line ± 0.275 keV,
        # which holds the run's line, so the first reduce sums it and saves it
        box = ex.default_box(Experiment(spec), scans)
        assert m.result.exafs is not None and m.result.exafs_window == pytest.approx(box)
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == 1
        default_rows = np.asarray(m.result.exafs.rows, float)
        page.boxEdit.setText('5.1:5.5')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        r = m.result
        assert m.settings['exafs_window'] == (5.1, 5.5) and r.exafs is not None
        want = Experiment(spec).exafs(scans, window=(5.1, 5.5), channels=None, monitor='Monc', monitor_gain=True,
                                      absorbers='point', errors=None)
        np.testing.assert_array_equal(r.exafs.rows, want.rows)
        assert not np.array_equal(np.asarray(r.exafs.rows, float), default_rows)     # another box, other sums (M6)
        assert page.figMu.axes and page.figIF.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('exafs')) == 2 and m.last_saved          # the default box's and the typed box's
        _call, res, _used, _pts = live.remake(r.recipe, scans, Experiment(spec))
        np.testing.assert_array_equal(res.rows, r.exafs.rows)
        paths = page.export_to(str(tmp_path / 'export' / 'e'))
        assert paths == [str(tmp_path / 'export' / 'e_exafs.txt')] and os.path.exists(paths[0])
        with open(paths[0]) as f:
            assert f.readline().startswith('# LSS_Reader EXAFS output')
    finally:
        w.close()
    assert recorder.exceptions == []


def test_exafs_box_typed_error_stays_and_fit_each_point_is_kept(qapp, recorder, tmp_path):
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        page.boxEdit.setText('nonsense')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        assert page.typed_error.startswith('Box (keV)') and page.status.text() == page.typed_error
        page.show_result()
        assert page.status.text() == page.typed_error
        page.boxEdit.setText('')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        assert page.typed_error == '' and m.settings['exafs_window'] is None
        page.fittedCheck.setChecked(True)
        _settle(qapp, m)
        assert m.settings['exafs_fit'] is True
        page.sync()
        assert page.fittedCheck.isChecked()
    finally:
        w.close()
    assert recorder.exceptions == []



# ---------------------------------------------------------------- Dynamics (Task 8)
def _burn(tmp_path, **kw):
    from synthetic import mca_burn
    spec, _truth = mca_burn.write(tmp_path / 'b', **kw)
    return spec


def test_dynamics_runs_the_burn_test_equal_to_the_core_and_saves_it_once(qapp, recorder, tmp_path):
    spec = _burn(tmp_path, npts=10, decay=0.01)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        assert [s['kind'] for s in m.series] == ['burn-fluo']
        page = w.pages[('fluorescence', 'dynamics')]
        assert page.combo.itemData(0) == [1]
        w.goto('fluorescence', 'dynamics')
        page.windowEdit.setText('6.0:6.8')
        page.run()
        _settle(qapp)
        assert page.result is not None and page.result.kind == 'fluorescence'
        want = Experiment(spec).burn_fluorescence([1], window=(6.0, 6.8))
        np.testing.assert_allclose(page.result.values['intensity'][0], want.values['intensity'][0], rtol=1e-12)
        assert page.summary.text().startswith('Burn test, scan 1 (fluorescence)') and page.fig.axes
        wb = workbook.Workbook(m.workbook_path())
        assert len(wb.results('burn test')) == 1 and page.last_saved
        page.run()
        _settle(qapp)
        assert len(workbook.Workbook(m.workbook_path()).results('burn test')) == 1
    finally:
        w.close()
    assert recorder.exceptions == []


def test_dynamics_exports_the_burn_test_on_show_with_its_provenance(qapp, recorder, tmp_path):
    """#961 row 8: the burn test on show is written as the old GUI's burn test Export wrote it (_burn.txt, the line
    against time with its errors; _burn_trends.txt, the trend models), and its provenance, the spectra's, is what
    File › Export… writes beside it. Before, the page wrote nothing. A burn of older settings says so."""
    spec = _burn(tmp_path, npts=6)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1', [1], 'burn-fluo')])
    page = F.DynamicsPage(m)
    assert not page.has_export()
    page.windowEdit.setText('6.0:6.8')
    page.run()
    assert page.export_state() == 'reducing'
    _settle(qapp)
    r = page.result
    assert page.has_export() and page.export_state() == '' and page.export_series() == 'S# 1'
    assert page.export_provenance() is r.provenance and r.provenance.scans() == [1]
    paths = page.export_to(str(tmp_path / 'exported' / 'b'))
    assert [os.path.basename(p) for p in paths] == ['b_burn.txt', 'b_burn_trends.txt']
    cols, arr = r.data()
    with open(paths[0], encoding='utf-8') as f:
        head = [next(f), next(f)]
    assert head == ['# %s S# 1, fluorescence burn; %s\n' % (os.path.basename(spec), '; '.join(r.notes) or 'no notes'),
                    '# %s\n' % '\t'.join(cols)]
    np.testing.assert_allclose(np.loadtxt(paths[0]), arr, rtol=1e-5)
    page.windowEdit.setText('6.1:6.8')                  # another line range: the burn on show is of older settings
    assert page.export_state() == 'settings changed since'
    page.close()
    assert recorder.exceptions == []


def test_the_tree_puts_a_fluorescence_burn_on_dynamics(qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QTreeWidgetItem
    from expgui import window as W
    spec = _burn(tmp_path, npts=6)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        it = QTreeWidgetItem(['S# 1 · burn-fluo'])
        it.setData(0, W.CELL_ROLE, ('fluorescence', 'dynamics'))
        it.setData(0, W.CELL_ROLE + 1, [1])
        w.real = True
        w.tree_clicked(it)
        _settle(qapp)
        page = w.pages[('fluorescence', 'dynamics')]
        assert page.combo.currentData() == [1] and page.result is not None and page.error is None
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_burn_of_a_file_closed_meanwhile_is_dropped(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = F.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(F, 'dynamics_job', slow)
    spec = _burn(tmp_path, npts=6)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1', [1], 'burn-fluo')])
    page = F.DynamicsPage(m)
    page.windowEdit.setText('6.0:6.8')
    page.run()
    assert page.running
    m.open(_xf(tmp_path), str(tmp_path / 'out2'), [])                 # another file while it runs
    gate.set()
    _settle(qapp)
    assert page.result is None and not page.running and recorder.exceptions == []


def test_compare_overlays_saved_xfntr_curves_with_a_ratio_and_qc(qapp, recorder, tmp_path):
    from lss_core import compare
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        m.select(sorted(m.exp.scans))
        for rng in (XF_RANGE, '5700:7100'):
            m.change(range_ev=rng)
            _settle(qapp, m)
            assert m.result.outcome is not None
        page = w.pages[('fluorescence', 'compare')]
        w.goto('fluorescence', 'compare')
        page.refresh()
        qapp.processEvents()
        assert page.list.count() == 2 and len(page.ticked_ids()) == 2
        e0 = page.shown()[0]
        assert page.columns[e0.rid] == ('Qz', 'I')
        ratios = page.ratios()
        assert len(ratios) == 1 and np.all(np.isfinite(ratios[0][2]))
        page.yCombo.setCurrentIndex(page.yCombo.findData('I_xeray'))
        assert page.columns[page.shown()[0].rid] == ('Qz', 'I_xeray')
        qz = np.asarray(e0.data, float)[:, 1]
        qc = float(np.mean(qz[:2]))
        page.qcEdit.setText('%r' % qc)
        page.qcCheck.setChecked(True)
        c = page.curve(page.shown()[0])
        raw = np.asarray(page.shown()[0].data, float)
        np.testing.assert_allclose(c, compare.normalise_at(raw[:, [1, 5, 6]], qc))
        assert page.columns[page.shown()[0].rid][1] == 'I_xeray / I_xeray(Qc)'
        assert page.figO.axes[0].get_ylabel() == 'I_xeray / I_xeray(Qc)'
        page.qcEdit.setText('abc')
        page.qcEdit.editingFinished.emit()
        assert page.qc is None and 'not a number' in page.note.text()
        page.qcEdit.setText('%r' % qc)
        page.qcEdit.editingFinished.emit()
        assert page.qc == qc and page.note.text() == ''
        page.kindCombo.setCurrentIndex(page.kindCombo.findData('exafs'))
        assert page.list.count() == 0 and not page.qcCheck.isEnabled()
    finally:
        w.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the final review's fixes (part 2)
def _gated_dynamics(monkeypatch):
    """Dynamics' job held until the gate is set."""
    gate = threading.Event()
    real = F.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(F, 'dynamics_job', slow)
    return gate


def _burn_item(n):
    from PyQt5.QtWidgets import QTreeWidgetItem
    from expgui import window as W
    it = QTreeWidgetItem(['S# %d · burn-fluo' % n])
    it.setData(0, W.CELL_ROLE, ('fluorescence', 'dynamics'))
    it.setData(0, W.CELL_ROLE + 1, [n])
    return it


def test_a_burn_landing_after_another_series_was_picked_is_saved_not_drawn(qapp, recorder, tmp_path, monkeypatch):
    """I2 of part 2's final review: a run of S# 1 that lands after S# 2 was picked is saved (the item is right, with
    its own recipe) but not drawn under S# 2's name; the page says so, and S# 2 runs when asked."""
    gate = _gated_dynamics(monkeypatch)
    spec = _burn(tmp_path, npts=6, nscans=2)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1', [1], 'burn-fluo'), ('S# 2', [2], 'burn-fluo')])
    page = F.DynamicsPage(m)
    try:
        page.windowEdit.setText('6.0:6.8')
        assert page.combo.currentData() == [1]
        page.run()
        assert page.running
        page.combo.setCurrentIndex(page.combo.findData([2]))        # another series picked while S# 1 runs
        gate.set()
        _settle(qapp)
        assert not page.running and page.result is None and page.error is None
        assert 'S# 1' in page.status.text() and 'not drawn' in page.status.text()
        assert len(workbook.Workbook(m.workbook_path()).results('burn test')) == 1
        page.run()
        _settle(qapp)
        assert page.result is not None and page.result.scan == 2 and page.status.text().startswith('saved')
        assert len(workbook.Workbook(m.workbook_path()).results('burn test')) == 2
    finally:
        page.close()
        page.deleteLater()
    assert recorder.exceptions == []


def test_a_failed_burn_landing_after_another_series_was_picked_is_said(qapp, recorder, tmp_path, monkeypatch):
    """N1 of part 2's re-review: a run of S# 1 that fails after S# 2 was picked is said on the page, not dropped
    silently; nothing is saved and nothing is drawn."""
    gate = threading.Event()

    def failing(exp, scans, kw):
        gate.wait(30)
        raise ValueError('the line is not in the spectra')
    monkeypatch.setattr(F, 'dynamics_job', failing)
    spec = _burn(tmp_path, npts=6, nscans=2)
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1', [1], 'burn-fluo'), ('S# 2', [2], 'burn-fluo')])
    page = F.DynamicsPage(m)
    try:
        page.windowEdit.setText('6.0:6.8')
        page.run()
        page.combo.setCurrentIndex(page.combo.findData([2]))        # another series picked while S# 1 runs
        gate.set()
        _settle(qapp)
        assert not page.running and page.result is None and page.error is None
        assert 'S# 1' in page.status.text() and 'failed' in page.status.text()
        assert 'the line is not in the spectra' in page.status.text()
    finally:
        page.close()
        page.deleteLater()
    assert recorder.exceptions == []


def test_the_tree_clicked_twice_runs_both_burns_and_draws_the_second(qapp, recorder, tmp_path, monkeypatch):
    """I2 of part 2's final review: a second burn clicked in the Data dock while the first runs runs next (it was
    ignored, and the first's result was drawn under the second's name); each burn's row is marked (I3)."""
    gate = _gated_dynamics(monkeypatch)
    spec = _burn(tmp_path, npts=6, nscans=2)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        w.real = True
        page = w.pages[('fluorescence', 'dynamics')]
        page.windowEdit.setText('6.0:6.8')
        w.tree_clicked(_burn_item(1))
        w.tree_clicked(_burn_item(2))
        assert page.running and page.pending and page.combo.currentData() == [2]
        gate.set()
        _settle(qapp)
        assert page.result is not None and page.error is None and page.result.scan == 2
        assert len(workbook.Workbook(w.models['fluorescence'].workbook_path()).results('burn test')) == 2
        rows = {tuple(s['scans']): s for s in w.session if s['exp'] == 'fluorescence'}
        assert rows[(1,)]['status'] == rows[(2,)]['status'] == 'reduced'
        assert rows[(1,)]['result'] != rows[(2,)]['result'] and rows[(2,)]['result'] == str(page.last_saved)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_burn_saved_marks_its_own_row_in_the_data_dock(qapp, recorder, tmp_path):
    """I3 of part 2's final review: the Dynamics page's save marks the burn's row, not the rows of the series on
    show on the other Fluorescence pages."""
    spec = _burn(tmp_path, npts=6)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        w.session.append(dict(label='S# 5–7', scans=[5, 6, 7], kind='xfntr', exp='fluorescence', stage='reduce',
                              status='new', result=''))
        m.scans = [5, 6, 7]                    # another series on show (set by hand: nothing to reduce of it here)
        w.real = True
        page = w.pages[('fluorescence', 'dynamics')]
        page.windowEdit.setText('6.0:6.8')
        w.tree_clicked(_burn_item(1))
        _settle(qapp)
        assert page.result is not None and page.last_saved
        burn_row = next(s for s in w.session if s['kind'] == 'burn-fluo')
        assert burn_row['status'] == 'reduced' and burn_row['result'] == str(page.last_saved)
        assert w.session[-1]['status'] == 'new' and w.session[-1]['result'] == ''
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_burn_running_when_its_window_closes_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    """M12 of part 2's final review: the window closed during a Dynamics run; the run lands on no page, nothing is
    saved and nothing raises."""
    from PyQt5 import sip
    gate = _gated_dynamics(monkeypatch)
    spec = _burn(tmp_path, npts=6)
    out = str(tmp_path / 'out')
    w = _window(qapp, spec, out)
    page = w.pages[('fluorescence', 'dynamics')]
    page.windowEdit.setText('6.0:6.8')
    page.run()
    assert page.running
    w.close()
    sip.delete(w)
    assert sip.isdeleted(page)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    path = workbook.path_for(spec, out)
    assert not os.path.exists(path) or not workbook.Workbook(path).results('burn test')


def test_the_stop_is_taken_at_once(qapp, recorder, tmp_path, monkeypatch):
    """M4 of part 2's final review: once "Stop fitting" is pressed, the button and the status say "Stopping…" until
    the run lands; then Fit lines again."""
    monkeypatch.setattr(fitlines, 'run', _held_run)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(sorted(m.exp.scans))
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        qapp.processEvents()
        assert m.running and page.fitButton.text() == 'Stop fitting' and page.fitButton.isEnabled()
        page.fitButton.click()
        assert m.running and m.stopping()                             # not landed: no event handled yet
        assert page.fitButton.text() == F.STOPPING and not page.fitButton.isEnabled()
        assert page.status.text() == F.STOPPING and w.pages[('fluorescence', 'raw')].status.text() == F.STOPPING
        _settle(qapp, m)
        assert page.fitButton.text() == 'Fit lines' and page.fitButton.isEnabled()
        assert page.status.text() == fitlines.STOPPED
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_stop_with_another_series_queued_leaves_that_series_stopped(qapp, recorder, tmp_path, monkeypatch):
    """M1 of part 2's final review: another series picked while Fit lines runs is queued behind the run (which is
    stopped, to be dropped); "Stop fitting" then runs nothing, and the series on show says it was stopped (it said
    nothing, and the button read "Stop fitting" on). The page asks the model (stop_clicked), not its ``pending``."""
    from lss_core import progress as progressmod
    monkeypatch.setattr(fitlines, 'run', _held_run)
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        scans = sorted(m.exp.scans)
        m.select(scans)
        page.rangeEdit.setText(XF_RANGE)
        page.rangeEdit.editingFinished.emit()
        qapp.processEvents()
        assert m.running
        m.select(scans[:3])                    # another series: the run in flight is stopped, to be dropped ...
        m.reduce()                             # ... and this one queued behind it
        assert m.running and m.pending and not m.stopping()
        assert page.fitButton.text() == 'Stop fitting' and page.fitButton.isEnabled()     # the queued run: stoppable
        page.fitButton.click()
        assert not m.pending and isinstance(m.error, progressmod.Cancelled)
        _settle(qapp, m)
        assert not m.running and m.result is None and isinstance(m.error, progressmod.Cancelled)
        assert m.scans == scans[:3] and page.status.text() == fitlines.STOPPED
        assert page.fitButton.text() == 'Fit lines' and not os.path.exists(m.workbook_path())
        assert not m.ensure()                  # a stopped series is not reduced on show until asked
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_bad_range_goes_when_the_field_is_written_again(qapp, recorder, tmp_path):
    """M3 of part 2's final review: a Range that could not be read is said until the field is written again from
    the settings (another page's change): then the box and the status agree."""
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), 'six to seven')
        assert page.typed_error and page.status.text() == page.typed_error
        w.pages[('fluorescence', 'raw')].log.setChecked(False)      # another page: the settings written again
        assert page.rangeEdit.text() == '' and page.typed_error == '' and 'lo:hi' not in page.status.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_stop_during_exafs_keeps_the_curve_on_show(qapp, recorder, tmp_path, monkeypatch):
    """M6 of part 2's final review: "Stop fitting" while an EXAFS curve is made keeps the curve on show, with the
    box it was made with, and saves nothing for the box stopped."""
    from lss_core import progress as progressmod
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        before = m.result
        assert before.exafs is not None and len(workbook.Workbook(m.workbook_path()).results('exafs')) == 1
        gate, entered = threading.Event(), threading.Event()
        real = Experiment.exafs

        def held(self, *a, **k):
            entered.set()
            gate.wait(30)
            return real(self, *a, **k)
        monkeypatch.setattr(Experiment, 'exafs', held)
        page.boxEdit.setText('5.1:5.5')
        page.boxEdit.editingFinished.emit()
        assert m.running and entered.wait(30)
        page.fitButton.click()
        assert page.fitButton.text() == F.STOPPING
        gate.set()
        _settle(qapp, m)
        assert isinstance(m.error, progressmod.Cancelled) and m.result is before
        assert page.status.text() == fitlines.STOPPED and page.stack.currentIndex() == 1 and page.figMu.axes
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == 1
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_box_is_written_back_exactly(qapp, recorder, tmp_path):
    """M6 of part 2's final review: the Box field keeps a box as typed, and one set from the settings is written in
    full (the '%g' round trip cut 5.1234567 to 5.12346, another box)."""
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        page.boxEdit.setText('5.1234567:5.50')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        assert m.settings['exafs_window'] == (5.1234567, 5.5) and page.boxEdit.text() == '5.1234567:5.50'
        m.change(exafs_window=(5.12345678, 5.5))
        _settle(qapp, m)
        assert page.boxEdit.text() == '5.12345678:5.5' and F.parse_range(page.boxEdit.text()) == (5.12345678, 5.5)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_compare_says_what_it_does_not_draw_and_compares_saved_exafs(qapp, recorder, tmp_path):
    """M7 of part 2's final review: a curve without the column chosen is named, not drawn; EXAFS items are listed
    and drawn, mu against energy."""
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        red = w.pages[('fluorescence', 'reduce')]
        w.goto('fluorescence', 'reduce')
        m.select(sorted(m.exp.scans))
        _settle(qapp, m)
        assert m.result is not None and m.result.outcome is None          # the sums: no XeRay column
        red.save()
        page = w.pages[('fluorescence', 'compare')]
        w.goto('fluorescence', 'compare')
        page.refresh()
        assert page.list.count() == 1 and len(page.shown()) == 1 and page.note.text() == ''
        page.yCombo.setCurrentIndex(page.yCombo.findData('I_xeray'))
        assert page.note.text() == 'Not drawn, no Qz or no I_xeray column: %s' % page.shown()[0].title()
    finally:
        w.close()
    spec, scans = _escan(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out_e'))
    try:
        m = w.models['fluorescence']
        w.goto('fluorescence', 'reduce')
        m.select(scans)
        _settle(qapp, m)
        assert m.result.exafs is not None and m.last_saved
        page = w.pages[('fluorescence', 'compare')]
        w.goto('fluorescence', 'compare')
        page.kindCombo.setCurrentIndex(page.kindCombo.findData('exafs'))
        assert page.list.count() == 1 and len(page.shown()) == 1
        e = page.shown()[0]
        assert page.columns[e.rid] == ('energy_eV', 'mu')
        c = page.curve(e)
        np.testing.assert_allclose(c, np.asarray(m.result.exafs.rows, float)[:, [0, 3, 4]], rtol=1e-12)   # stored
        assert page.figO.axes[0].get_ylabel() == 'mu' and page.note.text() == ''
    finally:
        w.close()
    assert recorder.exceptions == []


def test_compare_says_when_normalising_leaves_no_error_at_qc(qapp, recorder, monkeypatch):
    """M7 of part 2's final review: where no point with an error lies on each side of Qc, normalise_at has no error
    at Qc to give and every error bar goes: the page says so (it went silently); a Qc outside a curve too."""
    class Entry:
        rid, label, saved, note = 'F0001', 'sum', '', ''

        def __init__(self, data):
            self.data = np.asarray(data, float)

        def title(self):
            return self.rid
    page = F.ComparePage(F.FluoModel())
    try:
        page.names = {'F0001': ['Qz', 'I', 'dI']}
        page.columns = {'F0001': ('Qz', 'I / I(Qc)')}
        page.qcCheck.setChecked(True)
        page.qc = 0.015
        bare = Entry([[0.01, 1.0, np.nan], [0.02, 2.0, np.nan], [0.03, 3.0, 0.3]])
        assert page.normalised_why(bare) == 'no error' and np.all(np.isnan(page.curve(bare)[:, 2]))
        good = Entry([[0.01, 1.0, 0.1], [0.02, 2.0, 0.2], [0.03, 3.0, 0.3]])
        assert page.normalised_why(good) == ''
        page.qc = 0.5
        assert page.normalised_why(good) == 'outside'
        page.qc = 0.015
        monkeypatch.setattr(page, 'shown', lambda: [bare])
        page.draw()
        assert 'No error at Qc' in page.note.text() and 'F0001' in page.note.text()
        page.qc = None                                               # not normalised: nothing to say of it
        assert page.normalised_why(bare) == ''
    finally:
        page.close()
        page.deleteLater()
    assert recorder.exceptions == []


def test_fit_lines_on_the_page_skips_the_width_check_without_raw_counts(qapp, recorder, tmp_path, monkeypatch):
    """M14 of part 2's final review: the channel-width test needs raw counts; without them the page skips it, as the
    window's mcaWidthCheck does (one rule, fitlines.raw_width_check), and fits."""
    from lss_core.experiment import width_check
    spec = _xf(tmp_path)
    exp = Experiment(spec)
    real_flu, real_sp = Experiment.fluorescence, Experiment.spectra
    state = dict(after=False)

    @functools.wraps(real_flu)                 # its signature read (fitlines.fluorescence_recipe's default window)
    def flu(self, *a, **k):
        out = real_flu(self, *a, **k)
        state['after'] = True                  # the spectra the page reads after the sums: no raw counts
        return out

    def sp(self, *a, **k):
        got = real_sp(self, *a, **k)
        if not state['after']:
            return got
        return [(s, n, {kk: v for kk, v in d.items() if kk != 'Vortex'}, p) for s, n, d, p in got]
    monkeypatch.setattr(Experiment, 'fluorescence', flu)
    monkeypatch.setattr(Experiment, 'spectra', sp)
    r = F.fluo_job(exp, sorted(exp.scans), dict(F.DEFAULTS, range_ev=XF_RANGE))
    assert r.outcome is not None and r.outcome.empty == '' and len(r.flu.rows[0]) == 7
    assert fitlines.raw_width_check([{}], {}) == ('', None) and fitlines.raw_width_check([None], {}) == ('', None)
    raw = np.ones(600) * 1.5
    assert fitlines.raw_width_check([{'Vortex': raw}], {})[0] == width_check([raw], {})[0]
    assert recorder.exceptions == []


def test_the_private_test_judges_an_error_by_where_it_was_raised(qapp, recorder, tmp_path):
    """I1 of part 2's final review: the private real-data test counts "the core fails too" only for an error raised
    in lss_core (an MCA file missing beside the SPEC file: os.stat in the cache), followed through a FitFailed to its
    cause, and a failure of the page's own code (expgui/) as the page's."""
    from lss_core import exafs as ex
    from test_private_expgui_fluo import cause, origin
    spec = _xf(tmp_path)
    exp = Experiment(spec)
    name = os.path.basename(spec)
    scans = sorted(exp.scans)
    os.remove(os.path.join(exp.mca_folder, '%s_%d_mca' % (name, scans[0])))
    m = F.FluoModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(scans)
    assert m.reduce()
    _settle(qapp, m)
    assert isinstance(m.error, OSError)                    # raised in the worker, kept by the model
    where, module = origin(m.error)
    assert where == 'core' and module.startswith('lss_core/')
    espec, escans = _escan(tmp_path)
    eexp = Experiment(espec)
    try:
        F.fluo_job(eexp, escans, dict(F.DEFAULTS, exafs_window=('a', 'b')))     # the page's own code fails
    except ValueError as e:
        assert origin(e) == ('page', 'expgui/fluo.py')
    else:
        raise AssertionError('the page\'s job read a box of letters')
    try:
        try:
            ex.default_box(eexp, [])
        except ValueError as e:
            raise F.FitFailed('Fit lines failed') from e
    except F.FitFailed as e:
        assert isinstance(cause(e), ValueError) and origin(e) == ('core', 'lss_core/exafs.py')
    assert recorder.exceptions == []


def test_a_burn_on_another_file_with_the_same_scans_is_saved_there(qapp, recorder, tmp_path):
    """The window builds its pages once: the burn test of S# 1 on file A, then the same scans and settings on file
    B, is saved into B's workbook with B's id (base.DynamicsBase's save-once key names the workbook)."""
    import shutil
    spec_a = _burn(tmp_path, npts=6)
    shutil.copytree(os.path.dirname(spec_a), str(tmp_path / 'b2'))
    spec_b = str(tmp_path / 'b2' / os.path.basename(spec_a))
    m = F.FluoModel()
    m.open(spec_a, str(tmp_path / 'outA'), [('S# 1', [1], 'burn-fluo')])
    marks = []
    m.savedOf.connect(lambda rid, scans: marks.append((rid, list(scans))))
    page = F.DynamicsPage(m)
    page.windowEdit.setText('6.0:6.8')
    page.run()
    _settle(qapp)
    assert page.last_saved is not None and len(workbook.Workbook(m.workbook_path()).results('burn test')) == 1
    m.open(spec_b, str(tmp_path / 'outB'), [('S# 1', [1], 'burn-fluo')])
    page.run()
    _settle(qapp)
    burns = workbook.Workbook(m.workbook_path()).results('burn test')
    assert len(burns) == 1 and str(page.last_saved) == str(burns[0]['id'])
    assert page.status.text() == 'saved %s' % page.last_saved and marks[-1] == (str(page.last_saved), [1])
    page.close()
    assert recorder.exceptions == []


def test_expgui_fluo_reads_the_preset_preference(qapp, recorder, tmp_path):
    from lss_core import mcapresets, preferences
    m = F.FluoModel()
    m.reset_file()
    from lss_core.fitcore import presets
    start = m.settings['elements_extra']             # ruling 3: the window's default, no longer {}
    assert list(start) == ['preset'] and mcapresets.same(start['preset'], mcapresets.built_in(mcapresets.start_id()))
    held = mcapresets.built_in('gauss')
    held['background']['source'] = 'held'
    preferences.save(dict(preferences.load(), mca_preset=held))
    try:
        m.reset_file()
        extra = m.settings['elements_extra']
        assert list(extra) == ['preset'] and mcapresets.same(extra['preset'], held)
        assert extra['preset']['background']['source'] == 'held'
        spec = _xf(tmp_path)
        exp = Experiment(spec)
        scans = sorted(exp.scans)
        flu = exp.fluorescence(scans)
        pars = [p for _s, _n, _d, p in exp.spectra(scans)]
        p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                          line_opts=fitlines.line_options({}), elements_extra=m.settings.get('elements_extra'))
        opts = fitlines.elements_options(p, {})        # the layout's per-element fit gets the preset whole
        assert opts['preset'] == extra['preset'] and opts['preset']['background']['source'] == 'held'
        assert presets.line_shape(opts['preset']['line']) == ('gauss', False)
        assert opts['preset']['background']['scatter']['on'] is False
    finally:
        preferences.save({k: v for k, v in preferences.load().items() if k != 'mca_preset'})
    assert recorder.exceptions == []


def test_the_layout_records_the_same_preset_as_the_window_by_default(qapp, recorder):
    """Final review of #636: with no kept 'mca_preset' the layout starts at the preset the window starts at."""
    from lss_core import mcapresets
    m = F.FluoModel()
    m.reset_file()
    assert m.settings['preset']['meta']['id'] == 'tail-scatter' == mcapresets.start_id()
    assert m.settings['elements_extra'] == mcapresets.to_legacy(m.settings['preset'])[2]
    assert recorder.exceptions == []
