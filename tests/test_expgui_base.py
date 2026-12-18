"""The experiment layout's shared base (#399, expgui/base.py): every experiment's model opens a SPEC file, keeps the
series of its kinds, puts one on show, reduces it in a thread (once more after a change made meanwhile; a result of
a series or a file no longer on show dropped), saves each result once per settings, and says a setting that can't
be read instead of raising; its Input group lists every scan of the file and puts a selection on show. A tiny
model whose "reduction" hands its scans back checks the machinery alone; the synthetic dataset is written under
tmp_path, the output folder too."""
import os
import shutil
import threading
import time

import numpy as np
import pytest

from expgui import base as B

pytestmark = pytest.mark.gui

# the test model's job reads only its arguments and these (base.ExperimentModel.job: never the model's state)
GATE = threading.Event()          # holds a reduction in the thread until set
CALLS = []                        # (SPEC file, scans, width) of every job run


class Echo(B.ExperimentModel):
    """Its result is the scans it was given; ``saves`` records every save, ``fail_save`` makes one raise."""
    KINDS = ('alignment',)
    NAME = 'alignment'
    DEFAULTS = dict(width=1.0, bad=False)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.accepted = []
        self.saves = []
        self.fail_save = False

    def check(self, settings, scans=None):
        if settings['bad']:
            raise ValueError('Width: a positive number')
        if scans and max(scans) > 99:
            raise ValueError('S# %d is not in this file' % max(scans))

    def job(self, exp, scans, settings):
        GATE.wait(30)
        CALLS.append((exp.specfile, list(scans), settings['width']))
        return list(scans)

    def accept(self, out, scans=None, settings=None):
        self.accepted.append((out, scans, None if settings is None else settings['width']))
        super().accept(out, scans, settings)

    def save(self, auto=False, note='', settings=None):
        if self.fail_save:
            raise IOError('the workbook is open in Excel')
        self.saves.append((self.spec, tuple(self.scans), (settings or self.settings)['width'], auto))
        return 'r%d' % len(self.saves)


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
    GATE.set()
    del CALLS[:]
    m = Echo()
    m.open(dataset, str(tmp_path / 'out'), [('S# 1', [1], 'alignment'), ('S# 1–2', [1, 2], 'reflectivity'),
                                            ('S# 3', [3], 'alignment')])
    yield m
    GATE.set()
    B.wait_workers()


def test_open_keeps_only_its_kinds_and_reduce_hands_the_result_to_accept(qapp, recorder, echo):
    assert [s['scans'] for s in echo.series] == [[1], [3]]
    assert echo.scans == [] and not echo.reduce()                   # nothing on show: nothing to reduce
    assert echo.reduce_series([3, 1])
    _settle(qapp, echo)
    assert echo.result == [1, 3] and echo.accepted == [([1, 3], [1, 3], 1.0)] and echo.error is None
    assert echo.current() and echo.label == 'S# 1, 3'                # not a range over S# 2, which is not in it
    echo.settings['width'] = 2.0
    assert not echo.current()
    echo.select([1])                                                # select clears the result (reset)
    assert echo.result is None and echo.made_with is None
    assert recorder.exceptions == []


def test_a_change_while_reducing_is_reduced_once_more_and_accept_gets_its_own_settings(qapp, recorder, echo):
    echo.select([1])
    GATE.clear()
    assert echo.reduce() and echo.running
    echo.settings['width'] = 3.0
    assert not echo.reduce() and echo.pending                      # running: remembered, not started
    GATE.set()
    _settle(qapp, echo)
    assert [c[1:] for c in CALLS] == [([1], 1.0), ([1], 3.0)]
    assert echo.accepted == [([1], [1], 1.0), ([1], [1], 3.0)]      # each with the settings it was made with
    assert echo.current() and not echo.pending and echo.result == [1]
    assert recorder.exceptions == []


def test_a_result_of_a_series_no_longer_on_show_is_dropped(qapp, recorder, echo):
    echo.select([1])
    GATE.clear()
    assert echo.reduce()
    echo.select([3])                                                # another series on show meanwhile
    GATE.set()
    _settle(qapp, echo)
    assert [c[1:] for c in CALLS] == [([1], 1.0)] and echo.accepted == [] and echo.saves == []
    assert echo.result is None and echo.made_with is None and echo.scans == [3]
    assert recorder.exceptions == []


def _second_file(dataset, tmp_path):
    """The same SPEC file under another name in another folder: the same scan numbers, another file."""
    os.makedirs(str(tmp_path / 'b'))
    other = str(tmp_path / 'b' / 'other_run')
    shutil.copy(dataset, other)
    return other


def test_a_result_of_the_file_open_before_is_neither_kept_nor_saved(qapp, recorder, echo, dataset, tmp_path):
    other = _second_file(dataset, tmp_path)
    echo.select([1])
    GATE.clear()
    assert echo.reduce()
    echo.open(other, str(tmp_path / 'out_b'))                       # file B, while A's reduction runs
    echo.select([1])                                                # the same scan numbers on show
    GATE.set()
    _settle(qapp, echo)
    assert len(CALLS) == 1 and CALLS[0][0] == os.path.abspath(dataset)
    assert echo.accepted == [] and echo.saves == [] and echo.saved_keys == {}
    assert echo.result is None and echo.made_with is None and not echo.current()
    assert recorder.exceptions == []


def test_a_result_of_the_file_before_is_dropped_and_the_pending_one_made_from_the_new(qapp, recorder, echo, dataset,
                                                                                   tmp_path):
    other = _second_file(dataset, tmp_path)
    echo.select([1])
    GATE.clear()
    assert echo.reduce()
    echo.open(other, str(tmp_path / 'out_b'))
    echo.select([1])
    assert not echo.reduce() and echo.pending                      # as the window does after open
    GATE.set()
    _settle(qapp, echo)
    assert [c[0] for c in CALLS] == [os.path.abspath(dataset), os.path.abspath(other)]
    assert echo.accepted == [([1], [1], 1.0)] and echo.current()   # only B's
    assert echo.saves == [(other, (1,), 1.0, True)]
    assert recorder.exceptions == []


def test_ensure_while_the_file_before_reduces_queues_the_scans_on_show(qapp, recorder, echo, dataset, tmp_path):
    """I1 of the final review: the reduce-on-show hook did nothing while a reduction ran; the one in flight, of the
    file open before, was then dropped, and the scans on show were never reduced (the page stayed empty)."""
    other = _second_file(dataset, tmp_path)
    echo.select([1])
    GATE.clear()
    assert echo.reduce()                                            # file A's reduction, held in the thread
    echo.open(other, str(tmp_path / 'out_b'), [('S# 3', [3], 'alignment')])
    echo.select([3])                                                # as File › Open: put on show, not reduced
    assert echo.ensure() and echo.pending                           # a page put on show: queued behind A's
    GATE.set()
    _settle(qapp, echo)
    assert [(os.path.basename(c[0]), c[1]) for c in CALLS] == [(os.path.basename(dataset), [1]), ('other_run', [3])]
    assert echo.result == [3] and echo.current() and echo.spec == other
    assert echo.accepted == [([3], [3], 1.0)]                       # A's result dropped, B's kept
    assert echo.saves == [(other, (3,), 1.0, True)]
    assert recorder.exceptions == []


def test_ensure_reduces_once_and_leaves_a_reduction_of_the_same_scans_to_land(qapp, recorder, echo):
    assert not echo.ensure()                                        # nothing on show
    echo.select([1])
    GATE.clear()
    assert echo.ensure() and echo.running and not echo.pending      # no result yet: reduced
    assert not echo.ensure() and not echo.pending                   # already in flight for these: not twice
    echo.settings['width'] = 2.0
    assert echo.ensure() and echo.pending                           # in flight with other settings: once more
    GATE.set()
    _settle(qapp, echo)
    assert [c[1:] for c in CALLS] == [([1], 1.0), ([1], 2.0)] and echo.current()
    assert not echo.ensure()                                        # a result on show: nothing to do
    echo.settings['bad'] = True                                     # an error on show: not retried by showing
    echo.select([3])
    assert not echo.ensure() and isinstance(echo.error, ValueError)
    assert not echo.ensure() and len(CALLS) == 2
    assert recorder.exceptions == []


def test_ensure_reduces_a_result_of_the_same_scans_made_with_other_settings(qapp, recorder, echo):
    """#757: a run of the series on show let to land by ``select`` (the same scans again runs on) lands with the
    settings it started with. When it lands before a page's deferred ``ensure`` (Fluorescence's Reduce & fit calls it
    from a zero-delay timer), the settings set meanwhile must still be reduced: CI saw an EXAFS page keep a curve made
    without its box."""
    echo.select([1])
    GATE.clear()
    assert echo.ensure() and echo.running                           # the run started on show, width 1
    echo.settings['width'] = 2.0                                    # set before the series is put on show again
    echo.select([1])                                                # the same series: its run is let to land
    GATE.set()
    _settle(qapp, echo)                                             # it lands first, made with width 1
    assert echo.result == [1] and not echo.current()
    assert echo.ensure()                                            # the page's deferred call: reduced again
    _settle(qapp, echo)
    assert [c[1:] for c in CALLS] == [([1], 1.0), ([1], 2.0)] and echo.current()
    assert not echo.ensure() and len(CALLS) == 2                    # current now: nothing to do
    echo.result, echo.made_with = [9], None                         # a result set by hand: left alone
    assert not echo.ensure() and len(CALLS) == 2
    assert recorder.exceptions == []


def test_auto_save_once_per_settings_never_while_pending_nor_when_off(qapp, recorder, echo):
    echo.reduce_series([1])
    _settle(qapp, echo)
    assert echo.saves == [(echo.spec, (1,), 1.0, True)]
    echo.reduce()                                                   # the same settings again: not saved twice
    _settle(qapp, echo)
    assert len(echo.saves) == 1 and echo.current()
    echo.settings['width'] = 2.0                                    # new settings: a new version
    echo.reduce()
    _settle(qapp, echo)
    assert [s[2] for s in echo.saves] == [1.0, 2.0]
    GATE.clear()                                                    # a change while reducing: only the last saved
    echo.settings['width'] = 3.0
    assert echo.reduce()
    echo.settings['width'] = 4.0
    assert not echo.reduce() and echo.pending
    GATE.set()
    _settle(qapp, echo)
    assert [c[2] for c in CALLS][-2:] == [3.0, 4.0] and [s[2] for s in echo.saves] == [1.0, 2.0, 4.0]
    echo.auto_save = False                                          # off: reduced, never saved
    echo.settings['width'] = 5.0
    echo.reduce()
    _settle(qapp, echo)
    assert echo.current() and echo.result == [1] and len(echo.saves) == 3
    assert recorder.exceptions == []


def test_a_save_that_fails_is_said_with_a_second_reduced(qapp, recorder, echo):
    said = []
    echo.reduced.connect(lambda: said.append(echo.error))
    echo.fail_save = True
    echo.reduce_series([1])
    _settle(qapp, echo)
    assert said[0] is None and isinstance(said[1], IOError) and len(said) == 2
    assert echo.result == [1] and echo.saved_keys == {}            # kept, not marked saved
    assert recorder.exceptions == []


def test_a_setting_that_cannot_be_read_is_said_not_raised(qapp, recorder, echo):
    said = []
    echo.reduced.connect(lambda: said.append(echo.error))
    echo.select([1])
    echo.settings['bad'] = True
    assert not echo.reduce() and not echo.running
    assert isinstance(echo.error, ValueError) and 'Width' in str(echo.error) and len(said) == 1
    echo.settings['bad'] = False
    echo.select([1, 100])                                           # check sees the scans too
    assert not echo.reduce() and 'S# 100' in str(echo.error)
    assert CALLS == []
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


@pytest.mark.parametrize('scans, want', [([], ''), ([4], 'S# 4'), ([6, 7, 8, 9], 'S# 6–9'), ([1, 2], 'S# 1–2'),
                                         ([2, 7], 'S# 2, 7'), ([1, 2, 3, 7], 'S# 1, 2, 3, 7')])
def test_a_series_label_is_a_range_only_over_consecutive_scans(scans, want):
    assert B.series_label(scans) == want


def test_the_selector_puts_two_selected_scans_on_show_and_follows_the_series_on_show(qapp, recorder, echo):
    B.set_scan_selector(True)                                        # the list on (View > Every scan in Input, #595)
    box = B.SeriesBox(echo, ('alignment',), 'align', title='Input', selector=True)
    try:
        assert box.scanList.isVisibleTo(box) and box.useButton.isVisibleTo(box)
        assert box.combo.objectName() == 'alignSeriesComboBox_alignment'
        assert box.scansEdit.objectName() == 'alignScansLineEdit_alignment'
        assert box.scanList.objectName() == 'alignScanSelector'
        assert box.useButton.objectName() == 'alignUseSelectedButton'
        assert 'Alignment & beam' in box.combo.toolTip()
        rows = echo.all_scans()
        assert box.scanList.count() == len(rows) >= 4
        n, command, points = rows[0]
        it = box.scanList.item(0)
        assert it.text() == 'S# %d  %s  (%d pts)' % (n, command[:40], points)
        assert command in it.toolTip()

        def picked():
            return sorted(int(i.data(B.Qt.UserRole)) for i in box.scanList.selectedItems())
        # two scans that are not consecutive: on show, reduced, named as they are
        a, b = rows[0][0], rows[3][0]
        box.scanList.item(0).setSelected(True)
        box.scanList.item(3).setSelected(True)
        box.useButton.click()
        _settle(qapp, echo)
        assert echo.scans == [a, b] and echo.result == [a, b]        # on show, and reduced (reduce_on_choose)
        assert echo.label == 'S# %d, %d' % (a, b) and box.scansEdit.text() == B.scans_text([a, b])
        assert box.scanList.count() == len(rows) and picked() == [a, b]
        # chosen in the combo, then typed: the list's selection follows what is on show
        box.combo.activated.emit(1)                                  # S# 3
        _settle(qapp, echo)
        assert echo.scans == [3] and picked() == [3]
        box.scansEdit.setText('1-2')
        box.scansEdit.returnPressed.emit()
        _settle(qapp, echo)
        assert echo.scans == [1, 2] and picked() == [1, 2]
    finally:
        box.deleteLater()
    assert recorder.exceptions == []


def test_a_box_that_does_not_reduce_on_choose_only_puts_on_show(qapp, recorder, echo):
    box = B.SeriesBox(echo, ('alignment',), 'align', reduce_on_choose=False)
    try:
        assert box.scanList is None and box.useButton is None          # no selector unless asked
        box.combo.activated.emit(1)                                    # the second series, S# 3
        assert echo.scans == [3] and not echo.running and CALLS == []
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
        from views import addendumtip   # the short words end the tooltip before its pointer (tranche 4a)
        assert addendumtip.short_part(box.combo.toolTip(), True).endswith('every Reflectivity page.')
        assert box.combo.property('addendum') == 'exp.series' and box.reduce_on_choose
        assert box.scanList is None
    finally:
        box.deleteLater()
    assert recorder.exceptions == []


def test_reflectivity_clears_its_burn_before_it_says_a_new_file_is_open(qapp, recorder, dataset, tmp_path):
    from expgui import refl as R
    m = R.ReflModel()
    m.burn, m.burn_error, m.burn_scan = object(), None, 7           # a burn test of the file open before
    seen = []
    m.seriesChanged.connect(lambda: seen.append((m.burn, m.burn_scan)))
    m.open(dataset, str(tmp_path / 'out'))
    assert seen == [(None, None)]
    assert recorder.exceptions == []


def test_reflectivity_resets_through_the_base(qapp, monkeypatch):
    """M7 of the final review: ReflModel.reset copied the base's instead of calling it, so a field the base later
    clears would stay set for Reflectivity."""
    from expgui import refl as R
    m = R.ReflModel()
    real = B.ExperimentModel.reset
    monkeypatch.setattr(B.ExperimentModel, 'reset', lambda self: (real(self), setattr(self, 'later', None)))
    m.result, m.error, m.made_with, m.made_settings = object(), ValueError('x'), ((1,), ()), {'qc': 0.02}
    m.checks, m.atlas, m.later = [object()], object(), 'a field the base clears'
    m.settings['drops'] = m.settings['factors'] = [1]
    m.reset()
    assert (m.result, m.error, m.made_with, m.made_settings, m.checks, m.atlas, m.later) == (None,) * 4 + ([],) + (
        None, None)
    assert m.settings['drops'] is None and m.settings['factors'] is None


class Saver(Echo):
    """Its result is made from the width (the "data"); a save keeps the data and the width it records (the
    "recipe"), as a real save does, through the base's save_settings and save_key."""

    def job(self, exp, scans, settings):
        GATE.wait(30)
        return (list(scans), settings['width'])

    def save(self, auto=False, note='', settings=None):
        st, key = self.save_settings(settings), self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        self.saves.append(dict(data=self.result, recipe=dict(width=st['width']), auto=auto))
        self.saved_keys[key] = rid = 'r%d' % len(self.saves)
        return rid


def test_a_save_while_a_change_waits_writes_the_result_with_its_own_settings(qapp, recorder, dataset, tmp_path):
    """I1 of the Alignment review: a Save made after a change and before its reduction lands wrote the new settings'
    recipe beside the old data, and kept the new result from being saved by itself."""
    GATE.set()
    m = Saver()
    m.open(dataset, str(tmp_path / 'out'), [])
    m.select([1])
    m.reduce()
    _settle(qapp, m)
    assert m.saves == [dict(data=([1], 1.0), recipe=dict(width=1.0), auto=True)] and m.made_settings['width'] == 1.0
    GATE.clear()
    m.settings['width'] = 2.0
    assert not m.current() and m.reduce() and m.running
    m.save(auto=False)                                              # before the reduction lands
    user = m.saves[-1]
    assert user['recipe'] == dict(width=1.0) and not user['auto']   # the settings the result on show was made with
    GATE.set()
    assert m.job(None, [1], dict(m.DEFAULTS, **user['recipe'])) == user['data']    # its recipe remakes its data
    _settle(qapp, m)
    assert m.current() and m.made_settings['width'] == 2.0
    assert m.saves[-1] == dict(data=([1], 2.0), recipe=dict(width=2.0), auto=True)  # the new settings saved by itself
    assert len(m.saves) == 3
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the Compare page

SH = ['sh', 'Pilatus/Monc', 'err']
SLIT = ['S1L', 'Pilatus/Monc', 'err']


def _save_curves(path, items, kind='scan'):
    """Items (scan, data, columns, label) written into the workbook at ``path``, as a save writes them; their ids."""
    from lss_core import workbook
    wb = workbook.Workbook(path)
    ids = [wb.add_result(kind, [n], data=d, columns=cols, label=lab) for n, d, cols, lab in items]
    wb.save()
    return ids


def _curve(scale=1.0, n=11):
    x = np.linspace(0.0, 1.0, n)
    return np.column_stack([x, scale * (2.0 + x), 0.1 + 0.0 * x])


def _ticked(page, rid, on=True):
    for k in range(page.list.count()):
        if page.list.item(k).data(B.Qt.UserRole) == rid:
            page.list.item(k).setCheckState(B.Qt.Checked if on else B.Qt.Unchecked)


def test_compare_ticks_and_divides_only_curves_of_the_reference_columns(qapp, recorder, echo, monkeypatch):
    """M5 of the final review: on first open every saved item came ticked, whatever its columns, and the ratio
    divided an sh scan by a slit scan. Now a new item comes ticked only with the reference's columns (the first
    ticked, else those most items share: re-review N2, where the newest's let one odd newest item untick the
    rest), and only curves of the first ticked curve's columns are divided."""
    from lss_core import compare
    a, b, s = _save_curves(echo.workbook_path(), [(1, _curve(), SH, 'S# 1'), (2, _curve(2.0), SH, 'S# 2'),
                                                  (3, _curve(), SLIT, 'S# 3')])
    page = B.ComparePage(echo, 'scan', x_label='x', ratio='linear', prefix='echo')
    try:
        assert page.objectName() == 'echoComparePage' and page.list.objectName() == 'echoCompareList'
        assert [e.rid for e in page.entries] == [a, b, s]
        assert page.ticked_ids() == [a, b]                            # most items' columns, not the odd newest's
        assert page.columns[a] == ('sh', 'Pilatus/Monc') and 'S1L' in page.list.item(2).toolTip()
        _ticked(page, s)                                              # the slit scan ticked by hand
        assert page.ticked_ids() == [a, b, s]
        assert [e.rid for e, *_ in page.ratios()] == [b] and [e.rid for e in page.not_ratioed] == [s]
        assert s in page.note.text() and 'S1L' in page.note.text()   # drawn, named, never divided
        assert len(page.figO.axes[0].containers) == 3
        page.ratioCheck.setChecked(False)                             # re-review N1: no ratio drawn, no note
        assert len(page.figO.axes) == 1 and page.note.text() == ''
        page.ratioCheck.setChecked(True)
        assert s in page.note.text()
        _ticked(page, s, False)
        (e, x, r, sig), = page.ratios()                               # S# 2 over S# 1: their own columns
        want = compare.linear_ratio(page.entries[0].data, page.entries[1].data)     # as the workbook holds them
        assert e.rid == b and np.array_equal(r, want[1]) and np.array_equal(sig, want[2])
        assert np.allclose(r, 2.0) and page.note.text() == ''
        assert page.figO.axes[0].get_xlabel() == '' and page.figO.axes[1].get_xlabel() == 'sh'
        # a new save: ticked when it has the first ticked curve's columns, not otherwise
        c, d = _save_curves(echo.workbook_path(), [(4, _curve(3.0), SH, 'S# 4'), (5, _curve(), SLIT, 'S# 5')])
        echo.saved.emit(c)
        assert page.ticked_ids() == [a, b, c]
        # another series on show: the workbook is not read again; another file: its own ticks
        calls = []
        real = compare.entries
        monkeypatch.setattr(compare, 'entries', lambda *k, **kw: calls.append(1) or real(*k, **kw))
        echo.select([3])
        assert calls == [] and page.ticked_ids() == [a, b, c]
        echo.open(echo.spec, str(echo.out_dir) + '_other', [])       # another output folder: another workbook
        assert page.listed_for == echo.workbook_path() and page.entries == [] and page.ticked_ids() == []
        assert page.status.text().startswith('Nothing saved yet')
    finally:
        page.deleteLater()
    assert recorder.exceptions == []


def test_compare_reference_with_none_ticked_is_the_common_columns_newest_on_a_tie(qapp, recorder, echo):
    a, s = _save_curves(echo.workbook_path(), [(1, _curve(), SH, 'S# 1'), (2, _curve(), SLIT, 'S# 2')])
    page = B.ComparePage(echo, 'scan', x_label='x', ratio='linear', prefix='echo')
    try:
        assert page.common_columns() == ('S1L', 'Pilatus/Monc') and page.ticked_ids() == [s]
    finally:
        page.deleteLater()
    assert recorder.exceptions == []


def test_compare_loglog_divides_with_the_reflectivity_ratio_on_a_log_axis(qapp, recorder, echo):
    from lss_core import compare
    q = np.linspace(0.02, 0.5, 30)
    r1 = np.column_stack([q, (0.02 / q) ** 4, 0.05 * (0.02 / q) ** 4])
    r2 = np.column_stack([q * 1.01, 1.1 * (0.02 / q) ** 4, 0.05 * (0.02 / q) ** 4])
    cols = ['Qz', 'R', 'dR']
    a, b = _save_curves(echo.workbook_path(), [(1, r1, cols, 'R'), (2, r2, cols, 'R')], kind='reflectivity')
    page = B.ComparePage(echo, 'reflectivity', label='R', x_label='Qz (Å⁻¹)', ratio='loglog')
    try:
        assert page.objectName() == 'alignmentComparePage'           # the model's NAME without a prefix
        assert page.ticked_ids() == [a, b]
        (_e, x, r, sig), = page.ratios()
        want = compare.ratio(page.entries[0].data, page.entries[1].data)
        assert np.array_equal(x, want[0]) and np.array_equal(r, want[1]) and np.array_equal(sig, want[2])
        assert page.figO.axes[0].get_yscale() == 'log'
    finally:
        page.deleteLater()
    with pytest.raises(ValueError, match='ratio is one of'):
        B.ComparePage(echo, 'scan', ratio='log')
    assert recorder.exceptions == []


class _Slow(B.ExperimentModel):
    """A PROGRESS model whose job on scan 1 runs until it is stopped, and on any other scan returns at once."""
    NAME = 'toy'
    PROGRESS = True

    def job(self, exp, scans, settings, progress=None):
        if list(scans) == [1]:
            for _ in range(6000):
                progress.check()
                time.sleep(0.005)
        return 'done %s' % list(scans)


def _toy_spec(tmp_path):
    import synth
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'toy')
    return spec


def test_a_progress_model_stops_at_once(qapp, recorder, tmp_path):
    from lss_core import progress as progressmod
    m = _Slow()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce() and m.running and m.job_progress is not None
    assert m.stop()
    t0 = time.time()
    while m.running and time.time() - t0 < 20:
        qapp.processEvents()
        B.wait_workers(100)
    assert not m.running and m.result is None and isinstance(m.error, progressmod.Cancelled)
    assert not m.ensure()                       # a stopped run stays stopped until asked again
    assert not m.stop() and recorder.exceptions == []


def test_a_new_series_stops_the_run_it_would_drop(qapp, recorder, tmp_path):
    m = _Slow()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce()
    m.select([2])                               # stops the run of scan 1
    assert m.ensure()                           # queued behind the stopped one
    t0 = time.time()
    while (m.running or m.result is None) and time.time() - t0 < 20:
        qapp.processEvents()
        B.wait_workers(100)
    assert m.result == 'done [2]' and m.error is None and recorder.exceptions == []


def test_a_model_without_progress_is_called_as_before(qapp, recorder, tmp_path):
    class Plain(B.ExperimentModel):
        NAME = 'plain'

        def job(self, exp, scans, settings):
            return 'plain'
    m = Plain()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    assert m.reduce() and m.job_progress is None and not m.stop()
    B.wait_workers()
    qapp.processEvents()
    assert m.result == 'plain' and recorder.exceptions == []


def test_compare_page_hooks_choose_the_columns(qapp, recorder, tmp_path):
    from lss_core import workbook

    class Toy(B.ExperimentModel):
        NAME = 'toy'
    m = Toy()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    wb = workbook.Workbook(m.workbook_path())
    x = np.array([0.0, 1.0, 2.0])
    for k, (y, dy) in enumerate(((1.0, 2.0), (3.0, 4.0))):
        wb.add_result('scan', recipe='', origin='user', scans=[k + 1], label='c%d' % k, columns=['x', 'y', 'dy'],
                      data=np.column_stack([x, x * 0 + y, x * 0 + dy]))
    wb.save()

    class OnDy(B.ComparePage):
        def item_axes(self, row):
            return ('x', 'dy')

        def curve(self, e):
            d = np.asarray(e.data, float)
            return d[:, [0, 2, 2]]
    plain = B.ComparePage(m, 'scan', prefix='toyA')
    hooked = OnDy(m, 'scan', prefix='toyB')
    assert [round(float(r[2][0]), 9) for r in plain.ratios()] == [3.0]
    assert [round(float(r[2][0]), 9) for r in hooked.ratios()] == [2.0]
    assert hooked.columns[hooked.entries[0].rid] == ('x', 'dy')
    assert recorder.exceptions == []


def test_the_base_save_writes_the_items_once_with_their_recipes(qapp, recorder, tmp_path):
    """base.ExperimentModel.save, the loop GID, Fluorescence and Alignment & beam share (the final fix round of #399
    part 3): each of ``save_items``' (kind, item with its 'recipe') stored with its recipe and note; ``auto`` once per
    scans and settings, and an item already stored with the same content is not stored again; the hooks say what an
    experiment saves differently (``saves_nothing``, ``auto_waits``, ``records_key``)."""
    from lss_core import workbook

    class Items(B.ExperimentModel):
        NAME = 'toy'
        DEFAULTS = dict(width=1.0)
        hold = False

        def items(self, st=None):
            d = np.column_stack([np.arange(3.0), np.arange(3.0) * st['width'], np.ones(3)])
            return [('scan', dict(scans=[1], data=d, columns=['x', 'y', 'dy'], label='toy',
                                  recipe='curve = exp.curve(1, %r)' % st['width']))]

        def auto_waits(self):
            return self.hold
    m = Items()
    m.open(_toy_spec(tmp_path), str(tmp_path / 'out'), [])
    m.select([1])
    said = []
    m.saved.connect(said.append)
    assert m.save() is None                                     # nothing on show
    m.result = 'set by hand'
    rid = m.save(note='first')
    rows = workbook.Workbook(m.workbook_path()).results('scan')
    assert [(r['recipe'], r['note'], r['origin']) for r in rows] == [('curve = exp.curve(1, 1.0)', 'first', 'user')]
    assert said == [str(rid)] and m.last_saved == rid and m.saved_keys[m.save_key()] == rid
    assert m.save(auto=True) == rid                             # once per scans and settings
    m.saved_keys.clear()
    assert m.save(auto=True) == rid                             # the same content: not stored again
    assert len(workbook.Workbook(m.workbook_path()).results('scan')) == 1
    m.saved_keys.clear()
    m.hold = True                                               # an experiment whose auto-save waits (Fluorescence)
    assert m.save(auto=True) is None and m.saved_keys == {}
    assert m.save() != rid                                      # Save stores a new version all the same
    assert len(workbook.Workbook(m.workbook_path()).results('scan')) == 2
    assert recorder.exceptions == []
