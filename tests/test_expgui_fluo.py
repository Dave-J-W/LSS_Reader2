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
    w.close()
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
