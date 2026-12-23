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
        self.setObjectName('fakeGidPage')


Model = FakeModel
PAGES = {'reduce': FakePage}


@pytest.fixture(autouse=True)
def only_reflectivity(monkeypatch):
    """The registry these tests start from: Reflectivity alone, so that each test registers what it checks (the
    experiments made functional since, Alignment & beam first, have their own tests: test_expgui_align.py)."""
    monkeypatch.setattr(W, 'EXPERIMENT_MODULES', {'reflectivity': 'expgui.refl'})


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
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])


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
def test_design_a_shows_every_page_even_for_an_old_stage_argument(qapp, recorder, dataset, tmp_path, registered,
                                                                  hierarchy):
    """The owner, 2026-12-23: design A only, By stage dropped. ``hierarchy='stage'`` (an older caller, or
    ``python -m expgui --hierarchy stage``) still opens, as design A: the experiments on the main tabs, no radio."""
    from PyQt5.QtWidgets import QLabel, QRadioButton
    w = _window(qapp, dataset, str(tmp_path / 'out'), hierarchy)
    assert w.hierarchy == 'experiment'
    assert [w.main.tabText(i).replace('&&', '&') for i in range(w.main.count())] == \
        ['Session'] + [e[1] for e in L.EXPERIMENTS]
    assert not [r for r in w.findChildren(QRadioButton) if r.objectName().startswith('expHierarchy')]
    sess = w.main.widget(0)                     # #795 Q2: design A "with a 'Dynamics together' page in Session"
    assert [sess.tabText(i) for i in range(sess.count())] == ['Overview', 'Dynamics together']
    assert sess.widget(1) is w.dynamicsTogether and 'Not built yet' in w.dynamicsTogether.findChild(
        QLabel, 'expDynamicsTogetherNote').text()
    w.goto('session', '')
    sess.setCurrentIndex(1)
    assert w.cell_shown() == ('session', '') and w.dynamicsTogether.isVisible()
    w.goto('reflectivity', 'raw')
    w.goto('session', '')
    assert sess.currentIndex() == 0 and w.pages[('session', '')].isVisible()
    for key in L.CELLS:
        w.goto(*key)
        qapp.processEvents()
        assert w.cell_shown() == key
        assert w.pages[key].isVisible()
    assert recorder.exceptions == []


def test_without_a_registration_gid_is_a_mock(qapp, recorder, dataset, tmp_path, monkeypatch):
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert set(w.models) == {'reflectivity'}
    assert isinstance(w.pages[('gid', 'reduce')], W.Page)
    assert {s['kind']: s['status'] for s in w.session}['gid'] == 'mock'
    text = ' '.join(lab.text() for lab in w.pages[('gid', 'reduce')].findChildren(QLabel))
    assert '(Reflectivity is)' in text
    assert recorder.exceptions == []


def _gid_items(w):
    out = []
    for i in range(w.tree.topLevelItemCount()):
        top = w.tree.topLevelItem(i)
        if top.data(0, W.CELL_ROLE)[0] == 'gid':
            out = [top.child(k) for k in range(top.childCount())]
    return out


def test_a_saved_result_marks_every_row_inside_its_scans(qapp, recorder, dataset, tmp_path, monkeypatch):
    """Hand-picked scans spanning two routed rows of a non-Reflectivity experiment."""
    rows = [('S# 1', [1], 'gid'), ('S# 2', [2], 'gid'), ('S# 3', [3], 'gid'), ('S# 1–2', [1, 2], 'reflectivity')]
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', sys.modules[__name__])
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in rows])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    m = w.models['gid']
    m.select([1, 2], 'hand')
    m.saved.emit('G0001 v1')
    got = {s['label']: (s['status'], s['result']) for s in w.session if s['exp'] == 'gid'}
    assert got['S# 1'] == ('reduced', 'G0001 v1') and got['S# 2'] == ('reduced', 'G0001 v1')
    assert got['S# 3'][0] != 'reduced'
    refl = [s for s in w.session if s['exp'] == 'reflectivity'][0]
    assert refl['result'] != 'G0001 v1'
    assert recorder.exceptions == []


def test_a_module_that_cannot_load_is_a_mock_page_and_not_announced(qapp, recorder, dataset, tmp_path,
                                                                   monkeypatch, caplog):
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gisaxs', 'expgui.no_such_module_here')
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert set(w.models) == {'reflectivity'} and 'gisaxs' in w.load_errors
    assert isinstance(w.pages[('gisaxs', 'reduce')], W.Page)
    assert 'GISAXS' in w.statusBar().currentMessage() or 'gisaxs' in w.statusBar().currentMessage().lower()
    assert any('gisaxs' in r.getMessage() for r in caplog.records)
    assert W.functional_names(w.modules) == 'Reflectivity is'
    text = ' '.join(lab.text() for lab in w.pages[('gid', 'reduce')].findChildren(QLabel))
    assert '(Reflectivity is)' in text
    assert recorder.exceptions == []


def test_a_module_without_model_or_pages_is_a_mock_page(qapp, recorder, dataset, tmp_path, monkeypatch):
    import types
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', types.SimpleNamespace(Model=FakeModel))
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert 'gid' in w.load_errors and 'gid' not in w.models
    assert isinstance(w.pages[('gid', 'reduce')], W.Page)
    assert recorder.exceptions == []


class FailingModel(FakeModel):
    def open(self, spec, out_dir=None, series=None, exp=None):
        raise RuntimeError('cannot open here')


def test_another_experiments_open_failure_does_not_stop_the_window(qapp, recorder, dataset, tmp_path, monkeypatch):
    import types
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', types.SimpleNamespace(Model=FailingModel, PAGES=PAGES))
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    assert w.spec_path == dataset and w.real
    assert w.refl.scans == [1, 2] and w.refl.result is not None      # Reflectivity opened as normal
    assert 'cannot open here' in w.statusBar().currentMessage()
    assert {s['kind']: s['status'] for s in w.session}['gid'] == 'mock'
    assert recorder.exceptions == []


@pytest.mark.parametrize('reduce_on_choose', [True, False])
def test_a_click_on_a_series_reduces_only_when_the_model_says_so(qapp, recorder, dataset, tmp_path, monkeypatch,
                                                                 reduce_on_choose):
    import types

    class Clicked(FakeModel):
        REDUCE_ON_CHOOSE = reduce_on_choose
        calls = 0

        def reduce(self):
            type(self).calls += 1
            return False

    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', types.SimpleNamespace(Model=Clicked, PAGES=PAGES))
    monkeypatch.setattr(W, 'session_from_spec', lambda path, exp=None: [(l, list(s), k) for l, s, k in SERIES])
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    m = w.models['gid']
    m.select([1], 'other')
    item = _gid_items(w)[0]
    w.tree_clicked(item)
    assert m.scans == [3] and m.label == 'S# 3'
    assert Clicked.calls == (1 if reduce_on_choose else 0)
    assert w.current == ('gid', 'reduce')
    assert recorder.exceptions == []


def test_the_window_reads_a_spec_file_once_for_every_model(qapp, recorder, dataset, tmp_path, monkeypatch):
    """M1 of the final review: File › Open read the SPEC file once for the series and once again per model (three
    reads with two experiments, seven with five). Now one Experiment, shared; a model opened alone still reads its
    own, and one given the Experiment of another file refuses it."""
    from lss_core import experiment as E
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'alignment', 'expgui.align')
    reads = []
    real = E.Experiment.__init__

    def counted(self, *a, **k):
        reads.append(a[0] if a else k.get('specfile'))
        return real(self, *a, **k)
    monkeypatch.setattr(E.Experiment, '__init__', counted)
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    try:
        assert reads == [dataset]
        assert w.models['alignment'].exp is w.refl.exp and w.refl.exp.specfile == E.os.path.abspath(dataset)
        assert w.refl.result is not None and w.refl.error is None
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    m = base.ExperimentModel()
    m.open(dataset, str(tmp_path / 'alone'))
    assert len(reads) == 2 and m.exp is not w.refl.exp                # opened alone: its own reading
    other = tmp_path / 'b' / 'other_run'
    other.parent.mkdir()
    other.write_bytes(open(dataset, 'rb').read())
    with pytest.raises(ValueError, match='another SPEC file'):
        m.open(str(other), str(tmp_path / 'b_out'), exp=m.exp)
    assert recorder.exceptions == []


def test_the_data_dock_names_a_series_as_the_models_do(qapp, dataset, monkeypatch):
    """M6 of the final review: the Data dock labelled scans that are not consecutive "S# 2–7", a range over scans
    not in the series, where the model's busy text, provenance and saved command said "S# 2, 7"."""
    import types
    from lss_core import series as sermod
    assert all(label == base.series_label(scans) for label, scans, _k in W.session_from_spec(dataset))
    fake = [types.SimpleNamespace(data_scans=[7, 2], scans={}, kind='reflectivity'),
            types.SimpleNamespace(data_scans=[], scans={'a': 4, 'b': 5, 'c': 6}, kind='gid'),
            types.SimpleNamespace(data_scans=[3], scans={}, kind='alignment')]
    monkeypatch.setattr(sermod, 'all_series', lambda info: fake)
    assert W.session_from_spec(dataset) == [('S# 2, 7', [2, 7], 'reflectivity'), ('S# 4–6', [4, 5, 6], 'gid'),
                                            ('S# 3', [3], 'alignment')]


def test_a_dotted_name_is_imported_when_needed(monkeypatch):
    monkeypatch.setitem(W.EXPERIMENT_MODULES, 'gid', __name__)
    assert W.experiment_module('gid') is sys.modules[__name__]
    assert W.experiment_module('gisaxs') is None

def test_the_tab_on_show_has_room_for_its_bold_title(qapp, recorder, dataset, tmp_path, registered):
    """The tab on show is drawn bold (ngui.theme's sheet, font-weight 600); Qt sizes every tab by its bar's font, so
    with a regular bar font the bold title was cut at both ends ("ʃession", "ʔatching", main man 2026-12-23 on
    m882z). The bar's font is the bold one now, as ``theme.tab_sheet``'s: every bar's font is at least DemiBold (the
    check that bites offscreen, whose fonts measure bold as regular), and every tab of every bar, put on show in turn,
    fits its bold title (the check that bites on a real screen: "Session" needed 100 px in 97 before)."""
    from PyQt5.QtGui import QFont, QFontMetrics
    from PyQt5.QtWidgets import QTabWidget
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    try:
        cut = []
        for tw in [w.main] + [t for t in w.main.findChildren(QTabWidget)]:
            bar = tw.tabBar()
            if bar.font().weight() < QFont.DemiBold:
                cut.append('%s: the bar\'s font is not bold (weight %d)' % (tw.objectName(), bar.font().weight()))
            for i in range(bar.count()):
                bar.setCurrentIndex(i)
                qapp.processEvents()
                f = QFont(bar.font())
                f.setWeight(QFont.DemiBold)
                text = bar.tabText(i).replace('&&', '&')
                need = QFontMetrics(f).horizontalAdvance(text) + 2 * 12             # the sheet's 12 px padding
                if not bar.tabIcon(i).isNull():
                    need += bar.iconSize().width() + 4
                if need > bar.tabRect(i).width():
                    cut.append('%s: %s (%d px > %d)' % (tw.objectName(), text, need, bar.tabRect(i).width()))
        assert cut == [], cut
        # the 12 px chips get a 12 px icon slot: the bold titles' room comes out of it, so the bar does not grow
        # (1185 px before, 1274 with bold bars alone, 1178 now on a 150 % screen: 'Alignment & beam' was cut)
        assert (w.main.iconSize().width(), w.main.iconSize().height()) == (12, 12)
    finally:
        w.close()
    assert recorder.exceptions == []
