"""The experiment layout's Reflectivity experiment, functional (#399; owner, 2026-12-02: "turn the new experiment
layout into something functional that I can do immersive testing on", "one experiment, polished"). Its four pages
(expgui/refl.py) share one model that reduces a real SPEC file with ``lss_core.Experiment``: what it shows must be
what a script gets, saved into the workbook in the output folder (never beside the data), exported with its
covariance sidecars, and compared from the workbook."""
import os
import time

import numpy as np
import pytest

from expgui import refl as R


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """The pages' wiring is checked here, the atlas's edge numbers in test_atlas.py (#439 point 3): 5 bootstrap
    replicates for its edge fits instead of 50 (the window's test took 11 s on CI)."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


def _settle(qapp, model, t=60):
    """Run the event loop until no reduction is in flight (the workers report through queued signals)."""
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        R.wait_workers(200)
        qapp.processEvents()
        if not model.running and not R._LIVE:
            break
    qapp.processEvents()


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp, w.refl)
    return w


def test_the_model_reduces_as_a_script_does_saves_and_exports(qapp, recorder, dataset, tmp_path):
    from lss_core import workbook
    from lss_core.experiment import Experiment
    out = str(tmp_path / 'out')
    m = R.ReflModel()
    m.open(dataset, out, [('S# 1–2', [1, 2], 'reflectivity'), ('S# 3', [3], 'gid')])
    assert [s['scans'] for s in m.series] == [[1, 2]]                    # only Reflectivity's series are kept
    assert m.reduce_series([2, 1])                                       # the reduce-on-arrival hook
    _settle(qapp, m)
    assert m.error is None and m.current()
    want = Experiment(dataset).reflectivity([1, 2], **R.reflectivity_kwargs(R.DEFAULTS))
    assert np.allclose(np.asarray(m.result.ref, float), np.asarray(want.ref, float), equal_nan=True)
    # saved by itself, in the output folder and not beside the data (rule 7), with its recipe; never twice
    path = m.workbook_path()
    assert os.path.dirname(path) == out and os.path.exists(path)
    assert not any(n.endswith('.xlsx') for n in os.listdir(os.path.dirname(dataset)))
    rid = m.last_saved
    assert rid and m.save(auto=True) == rid
    rows = workbook.Workbook(path).results(kind='reflectivity')
    assert {r['label'] for r in rows} >= {'R'} and all(r.get('recipe') for r in rows if 'recipe' in r)
    os.makedirs(str(tmp_path / 'exp'))
    paths = m.export(str(tmp_path / 'exp' / 'run'))
    names = sorted(os.path.basename(p) for p in paths)
    assert 'run_ref.txt' in names and any(n.endswith('.cov.json') for n in names)
    # a setting changed: reduced again, and saved as a new version
    m.settings['bg_offset'] = 0.3
    assert not m.current()
    m.reduce()
    _settle(qapp, m)
    assert m.current() and m.last_saved != rid
    # a setting that can't be read is said, not raised
    m.settings['slit'] = 'wide'
    assert not m.reduce() and m.error is not None
    assert recorder.exceptions == []


def test_the_window_opens_a_file_and_every_page_works_in_both_hierarchies(qapp, recorder, dataset, tmp_path):
    out = str(tmp_path / 'out')
    w = _window(qapp, dataset, out)
    try:
        m = w.refl
        assert w.real and m.scans == [1, 2] and m.result is not None and m.last_saved   # reduced on open
        assert w.cell_shown() == ('reflectivity', 'reduce')
        assert not w.simulateButton.isEnabled()                          # nothing simulated with a real file
        mock = [s for s in w.session if s['exp'] != 'reflectivity']
        assert all(s['status'] == 'mock' for s in mock)
        red = w.pages[('reflectivity', 'reduce')]
        assert red.figR.axes and red.saveButton.isEnabled() and red.exportButton.isEnabled()
        assert 'S# 1' in red.provenanceLabel.text()
        # a control changed: re-reduced after the debounce, the provenance says so meanwhile
        first = m.last_saved
        red.bgSpin.setValue(red.bgSpin.value() + 0.2)
        assert 'settings changed since' in red.provenanceLabel.text()
        red.timer.timeout.emit()                                          # the debounce, without waiting for it
        _settle(qapp, m)
        assert m.current() and m.last_saved != first
        # Raw: a frame with its ROI boxes and the counts against Qz
        w.goto('reflectivity', 'raw')
        qapp.processEvents()
        raw = w.pages[('reflectivity', 'raw')]
        assert raw.slider.maximum() == len(m.frames()) - 1 > 0
        raw.slider.setValue(1)
        qapp.processEvents()
        assert raw.figF.axes and raw.figF.axes[0].images and raw.figF.axes[0].patches     # the image, its boxes
        # Compare: both saved versions, from the workbook
        w.goto('reflectivity', 'compare')
        cmp_ = w.pages[('reflectivity', 'compare')]
        cmp_.refresh()
        assert len(cmp_.tab.entries) >= 2
        # the other hierarchy holds the same functional pages
        w.byStage.setChecked(True)
        qapp.processEvents()
        assert w.hierarchy == 'stage'
        w.goto('reflectivity', 'reduce')
        assert w.main.currentWidget().currentWidget() is red
        w.byExp.setChecked(True)
        qapp.processEvents()
    finally:
        R.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_a_result_arriving_after_its_window_closed_is_dropped_quietly(qapp, recorder, dataset, tmp_path):
    """The window owns its model (expgui/window.py): closed while a reduction runs, the model goes with it, and the
    worker's result must then find nobody, not a deleted model (CI of 0bd00b81: "wrapped C/C++ object of type
    ReflModel has been deleted", raised in the next test, once the atlas made the reduction longer)."""
    from PyQt5 import sip
    from PyQt5.QtCore import QObject
    owner = QObject()
    m = R.ReflModel(owner)
    m.open(dataset, str(tmp_path / 'out'), [('S# 1–2', [1, 2], 'reflectivity')])
    assert m.reduce_series([1, 2]) and R._LIVE                # in flight
    sip.delete(owner)                                         # the window goes, and its model with it
    assert sip.isdeleted(m)
    R.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []


def test_a_file_without_scans_opens_empty_and_says_so(qapp, recorder, tmp_path):
    bad = tmp_path / 'not_spec'
    bad.write_bytes(b'\x00\x01 not a SPEC file')
    w = _window(qapp, str(bad), str(tmp_path / 'out'))
    try:
        assert w.refl.series == [] and w.refl.result is None
        assert 'Choose a series' in w.pages[('reflectivity', 'reduce')].status.text()
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_the_default_output_folder_is_never_beside_the_data(tmp_path, monkeypatch):
    spec = str(tmp_path / 'data' / 'run1')
    monkeypatch.delenv('LSS_READER_LAYOUT_OUT', raising=False)          # the user's default, not the suite's
    d = R.default_out_dir(spec)
    assert not d.startswith(str(tmp_path)) and d.endswith(os.path.join('.lss_reader', 'experiment_layout', 'run1'))
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout'))  # the suite's: one folder per process (#454)
    assert R.default_out_dir(spec) == os.path.join(str(tmp_path / 'layout'), 'run1')


@pytest.mark.parametrize('text, want', [('1-3, 5', [1, 2, 3, 5]), ('6–9', [6, 7, 8, 9]), ('4', [4])])
def test_scans_are_typed_as_ranges(text, want):
    assert R.parse_scans(text) == want
