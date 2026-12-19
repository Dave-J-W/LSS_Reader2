"""The test suite's own machinery: windows freed after every test, nothing
left on disk, parallel by default (2026-11-23, docs/TESTING.md).

Measured before these: a quick run held about 10 GB in its one process
(every window of every test stayed alive), took 9 min 44 s, and left
1.2 GB and 121 folders in the temporary folder."""
import gc
import os

import pytest

import conftest
import sweep


def _windows_alive():
    import mainwindow
    gc.collect()
    return [o for o in gc.get_objects() if isinstance(o, mainwindow.MainWindow)]


@pytest.mark.gui
def test_free_windows_really_deletes_a_loaded_window(qapp, recorder, dataset, tmp_path):
    """close() + deleteLater() + processEvents() left the window alive (no
    event loop runs in the tests, so deferred deletes wait forever, and the
    window's own signal connections keep its Python side)."""
    from PyQt5 import sip
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    w.show()
    sweep.state_pilatus_two_scans_all_frames(w, qapp, dataset)
    w.close()
    w.deleteLater()
    qapp.processEvents()
    assert not sip.isdeleted(w)                        # the old fixture's teardown: still there
    assert conftest.free_windows(qapp) == []
    assert sip.isdeleted(w)
    del w
    assert _windows_alive() == []
    assert recorder.exceptions == []


@pytest.mark.gui
def test_free_windows_keeps_a_slot_exception_from_aborting(qapp):
    """By teardown the recorder's excepthook is gone, and PyQt5 aborts the
    process on an unhandled slot exception: free_windows collects them."""
    from PyQt5 import QtWidgets

    class Grumpy(QtWidgets.QWidget):
        def closeEvent(self, event):
            raise RuntimeError('refuses to close quietly')
    g = Grumpy()
    g.show()
    raised = conftest.free_windows(qapp)
    assert [type(v) for _, v, _ in raised] == [RuntimeError]
    from PyQt5 import sip
    from PyQt5.QtCore import Qt
    assert sip.isdeleted(g)
    # Left on purpose: pyqtgraph's menus and bare hidden widgets, which an earlier test in this worker may have made
    # (conftest._owned_by_python, #465). Asserting only Desktop failed by test order on CI (#528).
    left = [type(w).__name__ for w in qapp.topLevelWidgets()
            if not sip.isdeleted(w) and w.windowType() != Qt.Desktop and not conftest._owned_by_python(w)]
    assert left == []


@pytest.mark.gui
def test_free_windows_frees_a_combo_boxs_popup_with_it_never_before(qapp):
    """#759: a combo box whose list was shown has a popup frame that Qt lists among the top-level widgets. Freed on
    its own, it left the combo box a dangling pointer: an access violation at the next touch (CI's quick 4/4 on main
    after #756, test_ngui_experiments). The combo box goes first, its popup with it."""
    from PyQt5 import QtWidgets
    w = QtWidgets.QWidget()
    c = QtWidgets.QComboBox(w)
    c.addItems(['a', 'b'])
    w.show()
    popup = c.view().window()                       # the list's frame, made on first use
    assert popup is not w and popup.isWindow()
    gone = []
    c.destroyed.connect(lambda *_: gone.append('combo'))
    popup.destroyed.connect(lambda *_: gone.append('popup'))
    assert popup not in conftest.windows_innermost_first(qapp)
    assert conftest.free_windows(qapp) == []
    assert gone == ['combo', 'popup']


@pytest.mark.gui
def test_free_windows_closes_a_child_window_before_any_of_its_tabs_is_freed(qapp):
    """#759: a window that is a child of another (the Experiment layout window, of the main window) is closed, and its
    own closeEvent run, before its tab widgets are freed; the parent window frees only its own."""
    from PyQt5 import QtWidgets, sip
    seen = []

    class Child(QtWidgets.QMainWindow):
        def closeEvent(self, ev):
            seen.append(not sip.isdeleted(self.tabs))
            super().closeEvent(ev)
    main = QtWidgets.QMainWindow()
    main.setCentralWidget(QtWidgets.QTabWidget())
    child = Child(main)
    child.tabs = QtWidgets.QTabWidget()
    child.setCentralWidget(child.tabs)
    main.show()
    child.show()
    order = conftest.windows_innermost_first(qapp)
    assert order.index(child) < order.index(main)
    assert conftest.free_windows(qapp) == []
    assert seen == [True] and sip.isdeleted(child) and sip.isdeleted(main)


def test_tmp_path_kept_only_for_failures(pytestconfig):
    assert pytestconfig.getini('tmp_path_retention_policy') == 'failed'
    assert int(pytestconfig.getini('tmp_path_retention_count')) == 1


def test_temporary_folders_and_cache_budget_of_the_test_process():
    for var in ('LSS_READER_LOG_DIR', 'LSS_READER_DISK_CACHE'):
        assert os.path.isdir(os.environ[var]) and os.path.basename(os.environ[var]).startswith('lss_reader_test_')
    assert os.environ['LSS_READER_RAM_CACHE_MB'] == '512'


@pytest.mark.gui
def test_sweep_output_folders_are_inside_the_tests_tmp_path(window, qapp, dataset, tmp_path):
    """They were made in the system's temporary folder and never removed."""
    sweep.state_spec_loaded(window, qapp, dataset)
    assert os.path.commonpath([window.directory, str(tmp_path)]) == str(tmp_path)
    assert os.path.basename(window.directory).startswith('lss-sweep-out-')


def test_parallel_unless_benchmarking_or_regenerating(monkeypatch, pytestconfig):
    class Config:
        def __init__(self, mark):
            self.mark = mark

        def getoption(self, name, default=None):
            return self.mark
    for k in conftest.SERIAL_ENV:
        monkeypatch.delenv(k, raising=False)
    assert not conftest._wants_serial(Config("not sweep and not slow and not bench"))
    assert not conftest._wants_serial(Config('slow'))
    assert conftest._wants_serial(Config('bench'))
    monkeypatch.setenv('LSS_UPDATE_CRASHES', '1')
    assert conftest._wants_serial(Config('sweep'))


def test_auto_workers_fit_the_cpus_and_the_memory(monkeypatch):
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else (os.cpu_count() or 1)   # Windows
    assert 1 <= conftest.pytest_xdist_auto_num_workers(None) <= cpus
    monkeypatch.setattr(conftest, '_available_memory_mb', lambda: 3 * conftest.WORKER_MEMORY_MB)
    assert conftest.pytest_xdist_auto_num_workers(None) == min(cpus, 3)
    monkeypatch.setattr(conftest, '_available_memory_mb', lambda: 100)
    assert conftest.pytest_xdist_auto_num_workers(None) == 1


@pytest.mark.gui
def test_sweep_parts_cover_every_control_once(qapp, recorder, tmp_path):
    """The crash sweep shares each state among SWEEP_PARTS tests: together
    they trigger every control, none twice."""
    import test_gui_sweep
    from mainwindow import MainWindow

    def make():
        w = MainWindow()
        w.directory = str(tmp_path)
        return w
    n = test_gui_sweep.SWEEP_PARTS
    every = sweep.control_keys(make, qapp, recorder)
    parts = [sweep.control_keys(make, qapp, recorder, (i, n)) for i in range(n)]
    assert sorted(k for p in parts for k in p) == sorted(every) and len(every) > 100
    assert all(p for p in parts)


@pytest.mark.gui
def test_a_menu_shown_with_exec_returns_at_once(qapp, recorder):
    """A QPushButton with a menu opens it with QMenu.exec, which waited
    forever offscreen (the sweep's random walk hung on the prototype
    window's button, 2026-11-23). The recorder makes it return, like a
    dialog; a timer closes any real menu after 2 s so that a missing stub
    fails here instead of hanging."""
    import time
    from PyQt5 import QtCore, QtWidgets
    button = QtWidgets.QPushButton('provenance')
    menu = QtWidgets.QMenu(button)
    menu.addAction('one')
    button.setMenu(menu)
    button.show()
    QtCore.QTimer.singleShot(2000, menu.close)
    t = time.perf_counter()
    button.click()
    qapp.processEvents()
    assert time.perf_counter() - t < 1.0
    assert recorder.menus and recorder.menus[-1] is menu
    assert QtWidgets.QMenu.exec([menu.actions()[0]], QtCore.QPoint(0, 0)) is None    # the static form
    assert recorder.exceptions == []


def test_the_fit_tests_are_the_readers_own_and_quick():
    """#648 (owner, 2026-12-15: "Everything belongs in reader except large benchmarks"): the fit code and its tests
    are mastered here, so the frozen copy of xrf-fitbench's tests is gone. #417 had marked that copy 'fitbench',
    left it out of the quick suite and run it nightly; now there is no such marker, folder or nightly job, and the
    fit tests, the studies' included, run in the quick suite like the rest."""
    import tomllib
    assert not hasattr(conftest, 'is_fitbench_copy')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert not os.path.exists(os.path.join(root, 'fitbench'))
    with open(os.path.join(root, 'pyproject.toml'), 'rb') as f:
        ini = tomllib.load(f)['tool']['pytest']['ini_options']
    assert 'fitbench' not in ini['addopts']
    assert not [m for m in ini['markers'] if m.split(':')[0].strip() == 'fitbench']
    with open(os.path.join(root, '.github', 'workflows', 'nightly.yml'), encoding='utf-8') as f:
        assert 'mark: [slow, sweep]' in f.read()
    assert os.path.isfile(os.path.join(root, 'tests', 'test_mca_scatter.py'))    # once a frozen copy, now quick


def test_tests_on_private_data_are_marked_and_find_the_data_by_variable(monkeypatch, tmp_path):
    """Rule 16 (#541): every test file that reads the private data marks its tests 'private', so `-m private` runs
    them all; and they find the data where $LSS_BU_DIR and $LSS_PRIVATE_DIR say, as the PC runner's fresh
    checkout needs, or else beside this checkout."""
    import glob
    import private_data
    monkeypatch.delenv('LSS_BU_DIR', raising=False)
    monkeypatch.delenv('LSS_PRIVATE_DIR', raising=False)
    assert private_data.bu('a') == os.path.join(private_data.ROOT, 'sample_data', 'bu', 'a')
    assert private_data.private('b') == os.path.join(private_data.ROOT, 'sample_data', 'private', 'b')
    monkeypatch.setenv('LSS_BU_DIR', str(tmp_path / 'bu'))
    monkeypatch.setenv('LSS_PRIVATE_DIR', str(tmp_path / 'p'))
    assert private_data.bu('a', 'c') == os.path.join(str(tmp_path / 'bu'), 'a', 'c')
    assert private_data.private('b') == os.path.join(str(tmp_path / 'p'), 'b')
    readers = []
    for path in sorted(glob.glob(os.path.join(private_data.ROOT, 'tests', 'test_*.py'))):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        if 'private_data.bu(' in text or 'private_data.private(' in text:
            readers.append(os.path.basename(path))
            assert 'mark.private' in text, path
    assert {'test_real_bu.py', 'test_api.py', 'test_xfntr.py', 'test_lss_core.py'} <= set(readers)
    with open(os.path.join(private_data.ROOT, 'pyproject.toml'), encoding='utf-8') as f:
        assert '"private: ' in f.read()


def test_a_tests_matplotlib_settings_end_with_it(request):
    """matplotlib's rcParams changed inside a test are put back when it ends (the autouse fixture), so a figure
    script a test runs in-process cannot restyle the plots of later tests in its worker (CI, 2026-12-08: the top
    and right spines turned off by one, and the GID result's pixel check found none)."""
    import matplotlib
    assert '_matplotlib_settings_restored' in request.fixturenames
    before = {k: matplotlib.rcParams[k] for k in ('axes.spines.top', 'axes.spines.right', 'font.size')}
    with conftest.matplotlib_settings_kept():
        matplotlib.rcParams.update({'axes.spines.top': not before['axes.spines.top'],
                                    'axes.spines.right': not before['axes.spines.right'],
                                    'font.size': before['font.size'] + 3})
    assert {k: matplotlib.rcParams[k] for k in before} == before


def _ids(modules, per_module=3):
    return ['tests/test_%s.py::test_%d' % (m, k) for m in modules for k in range(per_module)]


def _parts(ids, n):
    return [conftest.shard_of(ids, '%d/%d' % (i, n)) for i in range(1, n + 1)]


def _modules(part):
    return {i.split('::')[0][len('tests/test_'):-len('.py')] for i in part}


def _durations(monkeypatch, tmp_path, table):
    import json
    path = tmp_path / 'quick_durations.json'
    path.write_text(json.dumps({'tests/test_%s.py' % m: t for m, t in table.items()}), encoding='utf-8')
    monkeypatch.setattr(conftest, 'DURATIONS_FILE', str(path))


def test_the_shards_of_the_quick_suite_split_it_exactly():
    """CI runs the quick suite in parts (#511; four since 2026-12-15, three before): every test in exactly one, each
    module whole in one part (#673: its fixtures are built in one part only), the same split every time."""
    import random
    ids = sorted(m + '::test_%d' % k for m in conftest._module_times() for k in range(3))
    for n in (3, 4):                          # 4: as tests.yml runs it now
        parts = _parts(ids, n)
        assert set.union(*parts) == set(ids) and sum(len(p) for p in parts) == len(ids)
        homes = [{i.split('::')[0] for i in p} for p in parts]
        assert sum(len(h) for h in homes) == len(set.union(*homes)), 'a module split between parts'
        shuffled = list(ids)
        random.Random(673).shuffle(shuffled)
        assert _parts(shuffled, n) == parts == _parts(ids, n)
    for bad in ('0/3', '4/3', '2', 'a/b'):
        with pytest.raises(pytest.UsageError):
            conftest.shard_of(ids, bad)


def test_the_shards_balance_the_modules_measured_times(monkeypatch, tmp_path):
    """Longest first, each module to the least-loaded part (#673). By hand, 2 parts: a(10) -> 1, b(7) -> 2,
    c(5) -> 2 (12), d(4) -> 1 (14), e(3) -> 2 (15), f(1) -> 1 (15); 3 parts: 10 each."""
    _durations(monkeypatch, tmp_path, {'a': 10, 'b': 7, 'c': 5, 'd': 4, 'e': 3, 'f': 1})
    ids = _ids('abcdef')
    assert [_modules(p) for p in _parts(ids, 2)] == [set('adf'), set('bce')]
    assert [_modules(p) for p in _parts(ids, 3)] == [set('a'), set('be'), set('cdf')]


def test_a_module_missing_from_the_durations_gets_their_median(monkeypatch, tmp_path):
    """A new module n gets the file's median, 3 s (of 2, 2, 3, 4, 100): a(4) -> 1, b(3) -> 2, n(3) -> 2 (6),
    c(2) -> 1 (6). Taken as the mean (22 s) n would sit alone; as 0 or 1 s, beside a."""
    _durations(monkeypatch, tmp_path, {'a': 4, 'b': 3, 'c': 2, 'x': 2, 'y': 100})
    assert [_modules(p) for p in _parts(_ids('abcn'), 2)] == [set('ac'), set('bn')]


@pytest.mark.parametrize('content', [None, 'not json', '[1, 2]', '{"tests/test_a.py": "slow"}'])
def test_without_a_readable_durations_file_the_split_is_still_valid(monkeypatch, tmp_path, content):
    """Every module the same time: dealt out in name order, a part each in turn."""
    path = tmp_path / 'quick_durations.json'
    if content is not None:
        path.write_text(content, encoding='utf-8')
    monkeypatch.setattr(conftest, 'DURATIONS_FILE', str(path))
    ids = _ids('abcde')
    parts = _parts(ids, 2)
    assert set.union(*parts) == set(ids) and sum(len(p) for p in parts) == len(ids)
    assert [_modules(p) for p in parts] == [set('ace'), set('bd')]


def test_the_durations_file_covers_the_test_modules():
    """tests/quick_durations.json names at least 90 % of the test modules there are now, so a stale file is
    noticed (#673). Modules it lacks get the median time."""
    import glob
    here = os.path.dirname(os.path.abspath(__file__))
    modules = {'tests/' + os.path.basename(p) for p in glob.glob(os.path.join(here, 'test_*.py'))}
    known = set(conftest._module_times())
    covered = len(modules & known) / len(modules)
    assert covered >= 0.9, ('tests/quick_durations.json names only %.0f %% of the test modules: rerun '
                            'tests/tools/quick_durations.py on the junit files of a recent CI run (docs/TESTING.md)'
                            % (100 * covered))


def test_the_durations_tool_sums_each_module_and_takes_the_median_over_files(tmp_path):
    """tests/tools/quick_durations.py: a testcase's module from its classname (with or without a class), a module
    skipped at collection left out, and with several files each module's median over the files it is in."""
    import importlib.util
    import json
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools', 'quick_durations.py')
    spec = importlib.util.spec_from_file_location('quick_durations', path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    def junit(name, cases):
        rows = ''.join('<testcase classname="%s" name="%s" time="%s" />' % c for c in cases)
        (tmp_path / name).write_text('<testsuites><testsuite>%s</testsuite></testsuites>' % rows, encoding='utf-8')
        return str(tmp_path / name)

    files = [junit('1.xml', [('tests.test_x', 't1', 1.0), ('tests.test_x.TestY', 't2', 2.04),
                             ('', 'tests.test_gone', 0.0)]),
             junit('2.xml', [('tests.test_x', 't1', 4.0), ('tests.test_z', 't', 0.5)]),
             junit('3.xml', [('tests.test_x', 't1', 9.0)])]
    out = tmp_path / 'out.json'
    assert tool.main(files + ['-o', str(out), '--raw']) == 0
    assert json.loads(out.read_text(encoding='utf-8')) == {'tests/test_x.py': 4.0, 'tests/test_z.py': 0.5}
    assert tool.module_of('tests.test_conftest_absent.TestA', str(tmp_path)) == 'tests/test_conftest_absent.py'


def test_the_durations_tool_divides_out_each_runners_speed(tmp_path):
    """tests/tools/quick_durations.py rescales each junit file to the reference table before the median (#673): a
    part run on a runner twice as slow gives the same module times, and a module the reference lacks is scaled by
    the same factor. --raw keeps the files' own times."""
    import importlib.util
    import json
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools', 'quick_durations.py')
    spec = importlib.util.spec_from_file_location('quick_durations', path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    reference = {'tests/test_a.py': 10.0, 'tests/test_b.py': 30.0}
    assert tool.rescaled({'tests/test_a.py': 40.0, 'tests/test_b.py': 40.0, 'tests/test_new.py': 8.0}, reference) == \
        {'tests/test_a.py': 20.0, 'tests/test_b.py': 20.0, 'tests/test_new.py': 4.0}
    assert tool.rescaled({'tests/test_new.py': 8.0}, reference) == {'tests/test_new.py': 8.0}   # nothing in common
    ref = tmp_path / 'ref.json'
    ref.write_text(json.dumps(reference), encoding='utf-8')
    rows = ''.join('<testcase classname="tests.test_%s" name="t" time="%s" />' % c for c in (('a', 20.0), ('b', 60.0)))
    (tmp_path / 'slow.xml').write_text('<testsuites><testsuite>%s</testsuite></testsuites>' % rows, encoding='utf-8')
    out = tmp_path / 'out.json'
    assert tool.main([str(tmp_path / 'slow.xml'), '-o', str(out), '--reference', str(ref)]) == 0
    assert json.loads(out.read_text(encoding='utf-8')) == reference              # the runner's 2x divided out
    assert tool.main([str(tmp_path / 'slow.xml'), '-o', str(out), '--reference', str(ref), '--raw']) == 0
    assert json.loads(out.read_text(encoding='utf-8')) == {'tests/test_a.py': 20.0, 'tests/test_b.py': 60.0}
