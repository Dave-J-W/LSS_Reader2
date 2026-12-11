"""The experiment layout's page registry (``expgui.window.EXPERIMENT_MODULES``, #399): a module registered for an
experiment gives its model and its pages; the experiments without one stay mock pages."""
import sys
import time

import pytest
from PyQt5.QtWidgets import QLabel, QWidget

from expgui import base
from expgui import layout as L
from expgui import window as W

SERIES = [('S# 1–2', [1, 2], 'reflectivity'), ('S# 3', [3], 'gid')]


class FakeModel(base.ExperimentModel):
    NAME = 'gid'
    KINDS = ('gid',)


class FakePage(QWidget):
    def __init__(self, model):
        super().__init__()
        self.model = model
        self.history = None
        self.setObjectName('fakeGidPage')


Model = FakeModel
PAGES = {'reduce': FakePage}


def _settle(qapp, model, t=60):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not model.running and not base._LIVE:
            break
    qapp.processEvents()


@pytest.fixture
def registered(monkeypatch):
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', sys.modules[__name__])
    monkeypatch.setattr(W, 'session_from_spec', lambda path: [(l, list(s), k) for l, s, k in SERIES])


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    w = W.ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp, w.refl)
    return w


def test_a_registered_module_gives_its_model_and_pages(qapp, recorder, dataset, tmp_path, registered):
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert isinstance(w.models['gid'], FakeModel) and w.models['reflectivity'] is w.refl
    assert isinstance(w.pages[('gid', 'reduce')], FakePage)
    assert w.pages[('gid', 'reduce')].model is w.models['gid']
    assert isinstance(w.pages[('gid', 'raw')], W.Page)            # a stage the module lacks stays a mock page
    for exp in ('fluorescence', 'gixos', 'gisaxs', 'alignment'):
        assert all(isinstance(w.pages[(exp, st)], W.Page) for st in L.STAGE_IDS)
    status = {s['kind']: s['status'] for s in w.session}
    assert status['gid'] != 'mock' and status['reflectivity'] != 'mock'
    # the fake's model has the file and its fullest series on show, not reduced
    m = w.models['gid']
    assert m.scans == [3] and m.result is None
    assert m.out_dir == w.refl.out_dir
    text = ' '.join(lab.text() for lab in w.pages[('alignment', 'reduce')].findChildren(QLabel))
    assert 'Reflectivity and GID are' in text
    # Reflectivity still reduces on open
    assert w.refl.scans == [1, 2] and w.refl.error is None and w.refl.result is not None
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_both_hierarchies_show_every_page(qapp, recorder, dataset, tmp_path, registered, hierarchy):
    w = _window(qapp, dataset, str(tmp_path / 'out'), hierarchy)
    for key in L.CELLS:
        w.goto(*key)
        qapp.processEvents()
        assert w.cell_shown() == key
        assert w.pages[key].isVisible()
    assert recorder.exceptions == []


def test_without_a_registration_gid_is_a_mock(qapp, recorder, dataset, tmp_path, monkeypatch):
    monkeypatch.setattr(W, 'session_from_spec', lambda path: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert set(w.models) == {'reflectivity'}
    assert isinstance(w.pages[('gid', 'reduce')], W.Page)
    assert {s['kind']: s['status'] for s in w.session}['gid'] == 'mock'
    text = ' '.join(lab.text() for lab in w.pages[('gid', 'reduce')].findChildren(QLabel))
    assert '(Reflectivity is)' in text
    assert recorder.exceptions == []


def test_a_dotted_name_is_imported_when_needed(monkeypatch):
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', __name__)
    assert W.experiment_module('gid') is sys.modules[__name__]
    assert W.experiment_module('gisaxs') is None
