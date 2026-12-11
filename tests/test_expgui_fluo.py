"""The experiment layout's Fluorescence experiment, functional (#399, part 2). Its pages (expgui/fluo.py) share one
model whose every number is an lss_core call: what a page shows must be what a script gets (Experiment.fluorescence
and FluorescenceResult.fit_lines, Fit lines' own path in lss_core.fitlines, Experiment.exafs,
Experiment.burn_fluorescence), saved once into the workbook in the output folder (never beside the data) and
compared from it. Synthetic data only: NX school has no MCA."""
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


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _xf(tmp_path)
    m = F.FluoModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_the_raw_page_in_both_hierarchies(qapp, recorder, tmp_path, hierarchy):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['fluorescence'] == 'expgui.fluo'
    spec = _xf(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'), hierarchy)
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
        raw.series.combo.setCurrentIndex(0)
        raw.series.chosen(0)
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


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_reduce_page_fits_lines_draws_its_checks_saves_and_exports(qapp, recorder, tmp_path, hierarchy):
    spec = _xf(tmp_path)
    out = str(tmp_path / 'out')
    w = _window(qapp, spec, out, hierarchy)
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), XF_RANGE)
        r = m.result
        assert m.settings['range_ev'] == XF_RANGE and r.outcome is not None and r.outcome.empty == ''
        np.testing.assert_allclose(np.asarray(r.flu.rows, float), _core_rows(spec, r.scans, r.outcome.lines_fit),
                                   rtol=1e-10)
        assert page.notices.count() == len(r.notices) and page.status.text() == ''
        assert len(page.figI.axes[0].containers) == 2                    # the reader's fit and XeRay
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
    from lss_core import mcaelements_store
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
        p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                          line_opts=fitlines.line_options({}))
        both = fitlines.run(p)
        spectra, dt = fitlines.elements_inputs(flu)
        d = fitlines.elements_rows(fitlines.run_elements(spectra, p.data, fitlines.elements_options(p, dt), both),
                                   list(range(len(pars))), pars)[1]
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
        assert page.altLabel.text() and page.altLabel.isVisibleTo(page.tabs.widget(page.tabs.indexOf(page.altTab)))
    finally:
        w.close()
    assert recorder.exceptions == []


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
        # the synthetic run starts at 6.21 keV, an edge of the table (Nd L3, 6.208 keV): the default box is its
        # line ± 0.275 keV, which holds the run's line (5.0 keV), so the first reduce sums it and saves it
        box = ex.default_box(Experiment(spec), scans)
        assert m.result.exafs is not None and m.result.exafs_window == pytest.approx(box)
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == 1
        page.boxEdit.setText('5.1:5.5')
        page.boxEdit.editingFinished.emit()
        _settle(qapp, m)
        r = m.result
        assert m.settings['exafs_window'] == (5.1, 5.5) and r.exafs is not None
        want = Experiment(spec).exafs(scans, window=(5.1, 5.5), channels=None, monitor='Monc', monitor_gain=True,
                                      absorbers='point', errors=None)
        np.testing.assert_array_equal(r.exafs.rows, want.rows)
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
        assert page.combo.currentData() == [1] and (page.result is not None or page.status.text())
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
