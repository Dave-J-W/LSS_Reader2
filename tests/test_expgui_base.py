"""The experiment layout's shared base (#399, expgui/base.py): every experiment's model opens a SPEC file, keeps the
series of its kinds, puts one on show, reduces it in a thread (once more after a change made meanwhile, a result of
a series no longer on show dropped), and says a setting that can't be read instead of raising; its Input group
lists every scan of the file and puts a selection on show. A tiny model whose "reduction" hands its scans back
checks the machinery alone; the synthetic dataset is written under tmp_path, the output folder too."""
import threading
import time

import pytest

from expgui import base as B

pytestmark = pytest.mark.gui


class Echo(B.ExperimentModel):
    """Its result is the scans it was given; ``gate`` holds a reduction in the thread until it is set."""
    KINDS = ('alignment',)
    NAME = 'alignment'
    DEFAULTS = dict(width=1.0, bad=False)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.gate = threading.Event()
        self.gate.set()
        self.calls = []
        self.accepted = []

    def check(self, settings):
        if settings['bad']:
            raise ValueError('Width: a positive number')

    def job(self, exp, scans, settings):
        self.gate.wait(30)
        self.calls.append((list(scans), settings['width']))
        return list(scans)

    def accept(self, out):
        self.accepted.append(out)
        super().accept(out)


def _settle(qapp, model, t=30):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        B.wait_workers(200)
        qapp.processEvents()
        if not model.running and not B._LIVE:
            break
    qapp.processEvents()


@pytest.fixture
def echo(qapp, dataset, tmp_path):
    m = Echo()
    m.open(dataset, str(tmp_path / 'out'), [('S# 1', [1], 'alignment'), ('S# 1–2', [1, 2], 'reflectivity'),
                                            ('S# 3', [3], 'alignment')])
    yield m
    m.gate.set()
    B.wait_workers()


def test_open_keeps_only_its_kinds_and_reduce_hands_the_result_to_accept(qapp, recorder, echo):
    assert [s['scans'] for s in echo.series] == [[1], [3]]
    assert echo.scans == [] and not echo.reduce()                   # nothing on show: nothing to reduce
    assert echo.reduce_series([3, 1])
    _settle(qapp, echo)
    assert echo.result == [1, 3] and echo.accepted == [[1, 3]] and echo.error is None
    assert echo.current() and echo.label == 'S# 1–3'
    echo.settings['width'] = 2.0
    assert not echo.current()
    echo.select([1])                                                # select clears the result (reset)
    assert echo.result is None and echo.made_with is None
    assert recorder.exceptions == []


def test_a_change_while_reducing_is_reduced_once_more(qapp, recorder, echo):
    echo.select([1])
    echo.gate.clear()
    assert echo.reduce() and echo.running
    echo.settings['width'] = 3.0
    assert not echo.reduce() and echo.pending                      # running: remembered, not started
    echo.gate.set()
    _settle(qapp, echo)
    assert echo.calls == [([1], 1.0), ([1], 3.0)]
    assert echo.current() and not echo.pending and echo.result == [1]
    assert recorder.exceptions == []


def test_a_result_of_a_series_no_longer_on_show_is_dropped(qapp, recorder, echo):
    echo.select([1])
    echo.gate.clear()
    assert echo.reduce()
    echo.select([3])                                                # another series on show meanwhile
    echo.gate.set()
    _settle(qapp, echo)
    assert echo.calls == [([1], 1.0)] and echo.accepted == []
    assert echo.result is None and echo.made_with is None and echo.scans == [3]
    assert recorder.exceptions == []


def test_a_setting_that_cannot_be_read_is_said_not_raised(qapp, recorder, echo):
    said = []
    echo.reduced.connect(lambda: said.append(echo.error))
    echo.select([1])
    echo.settings['bad'] = True
    assert not echo.reduce() and not echo.running
    assert isinstance(echo.error, ValueError) and 'Width' in str(echo.error) and len(said) == 1
    assert echo.calls == []
    assert recorder.exceptions == []


def test_a_job_that_raises_becomes_the_error(qapp, recorder, dataset, tmp_path):
    m = B.ExperimentModel()                                          # no job: NotImplementedError, said
    m.open(dataset, str(tmp_path / 'out'))
    assert m.reduce_series([1])
    _settle(qapp, m)
    assert isinstance(m.error, NotImplementedError) and m.result is None and m.made_with is None
    assert recorder.exceptions == []


def test_all_scans_lists_every_scan_of_the_file(qapp, dataset, tmp_path):
    from lss_core.experiment import Experiment
    exp = Experiment(dataset)
    m = Echo()
    assert m.all_scans() == []                                       # no file
    m.open(dataset, str(tmp_path / 'out'))
    got = m.all_scans()
    assert [n for n, _, _ in got] == sorted(exp.scans)
    for n, command, points in got:                                  # an MCA-only scan has no columns: 0 points
        assert command == exp.scans[n].command
        assert points == max((len(v) for v in exp.scans[n].columns.values()), default=0)
    assert sum(p > 0 for _, _, p in got) >= 2


def test_the_selector_puts_two_selected_scans_on_show(qapp, recorder, echo):
    box = B.SeriesBox(echo, ('alignment',), 'align', title='Input', selector=True)
    try:
        assert box.combo.objectName() == 'alignSeriesComboBox_alignment'
        assert box.scansEdit.objectName() == 'alignScansLineEdit_alignment'
        assert box.scanList.objectName() == 'alignScanSelector'
        assert box.useButton.objectName() == 'alignUseSelectedButton'
        assert 'Alignment & beam' in box.combo.toolTip()
        rows = echo.all_scans()
        assert box.scanList.count() == len(rows) >= 2
        n, command, points = rows[0]
        it = box.scanList.item(0)
        assert it.text() == 'S# %d  %s  (%d pts)' % (n, command[:40], points)
        assert command in it.toolTip()
        box.scanList.item(0).setSelected(True)
        box.scanList.item(1).setSelected(True)
        box.useButton.click()
        _settle(qapp, echo)
        want = sorted([rows[0][0], rows[1][0]])
        assert echo.scans == want and echo.result == want             # on show, and reduced (reduce_on_choose)
        assert box.scanList.count() == len(rows) and len(box.scanList.selectedItems()) == 2   # kept on select
        assert box.scansEdit.text() == B.scans_text(want)
    finally:
        box.deleteLater()
    assert recorder.exceptions == []


def test_a_box_that_does_not_reduce_on_choose_only_puts_on_show(qapp, recorder, echo):
    box = B.SeriesBox(echo, ('alignment',), 'align', reduce_on_choose=False)
    try:
        assert box.scanList is None and box.useButton is None          # no selector unless asked
        box.combo.activated.emit(1)                                    # the second series, S# 3
        assert echo.scans == [3] and not echo.running and echo.calls == []
    finally:
        box.deleteLater()
    assert recorder.exceptions == []


def test_reflectivity_keeps_its_input_box_names_and_its_shared_names(qapp, recorder):
    from expgui import refl as R
    assert R._LIVE is B._LIVE and R.Worker is B.Worker and R.parse_scans is B.parse_scans
    m = R.ReflModel()
    box = R.SeriesBox(m, kinds=('reflectivity',), title='Input')
    try:
        assert box.combo.objectName() == 'reflSeriesComboBox_reflectivity'
        assert box.scansEdit.objectName() == 'reflScansLineEdit_reflectivity'
        assert box.combo.toolTip().endswith('every Reflectivity page') and box.reduce_on_choose
        assert box.scanList is None
    finally:
        box.deleteLater()
    assert recorder.exceptions == []
