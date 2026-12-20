"""#525 (Reflectivity half, step 1): the Reflectivity tab as built, so that the move of its code (the ``ref*`` methods)
out of mainwindow.py can be checked to the bit (AGENTS.md rule 1 (a): a pure move changes nothing a user sees, and
loses no connection). It is the move's guard, as tests/test_gui_mca_tab_fingerprint.py is the MCA move's: meant to live
until the move has landed, then to be thinned or deleted. The behaviour suites (tests/test_gui_ref_*.py) check what the
controls do.

tests/reference/ref_tab.json holds, on synthetic data only (synth.make_dataset: scans 1 and 2 one reflectivity
series, the second through one absorber foil; synth.make_identical_scans_dataset: the same with a repeat of scan 2):
- ``empty``: the tab right after the window opens, no data, brought forward;
- ``loaded``: scans 1 and 2 and all their frames selected, the tab brought forward (``following``: the Qz list made
  from the frames by itself, #588, no Qz chosen), then a Qz chosen: the close-up of its frame (the image panel) and its
  profiles; the sidebar's frame list; then ``analyzed`` (Analyze: the boxes at the peak found, the values below),
  ``accepted`` (Accept: one point in the data list and on the plot) and ``analyze_all`` (Analyze All: every Qz);
- ``reduced``: Ref Patch on the same frames, with the bootstrap of the step errors on, as a user has it (#374's two
  stages; the suite's other tests run without it, conftest's LSS_READER_STEP_ERROR): ``patch_window``, the Ref Patch
  window as it opens (its figure, join table with its cells' tooltips: the join checks' why, #231), and with Known
  ratio ticked (``known_ratio``); ``running``, the tab, the status line's task and the timer that polls the bootstrap
  while it runs (held behind a gate, as tests/test_gui_ref_two_stage.py does, so taken at a fixed moment; the status
  line read from its task, not as elided to its width); then the tab once the bootstrap's error
  bars are in (R/R_F, the data list, the line saying how the result was made); ``modes``, the curve with each display
  box turned over once (R/RF, LogY, Qz^2, Legend, Norm Factor); ``data_tabs``, the data lists' second sub-tab brought
  forward; ``reference_file``, a reference file added (Add Files) and selected beside the result; ``qc_menu``, the
  Qc subphase menu's actions; ``qoff_modes``, each mode of the menu beside Propose chosen in turn (#429);
- ``masked``: a point dropped at the first join (``dropped``), the patch finished, then Ref Patch again on the same
  frames, which leaves the mask out from the start and draws it apart (``patch_again``, F92), finished; then once
  more, Restore all (``restored``) and Cancel;
- ``three_scans``: the identical-scans window (``same_scans``), the patch window at its first and second join
  (``join_1``, ``join_2``), after Back (``back``), and the tab after the patch (each scan's points in its colour,
  #465 plan 4: the curves by label).
Each state also holds the messages the user was told (``messages``), as the Messages pane lists them, and the controls
outside the tab that lead into it (``entry_points``: the Pilatus tab's Reflectivity and Ref Patch buttons and its
merge-same-Qz box, with their receivers; ``main_tab.tabs_signals``, the main tabs' receivers, refTabShown among them).

Each state is held as tests/test_gui_mca_tab_fingerprint.py holds the MCA tab, with the walk shared in
tests/fingerprint.py: the controls in the order a user meets them, each by its kind in user terms, its text, tooltip's
own words (the Addendum pointer cut, the Addendum key held), enabled, hidden and checked; combo items; lists and
tables with their rows and selection; group titles; sub-tabs; figures (titles, labels, scales, legends, each curve's
label and whether it has data, collections and patches per axes, and here each errorbar container's label, which is
where a reflectivity curve's label is); connections (receivers of user signals, of the app's own signals, and the
figures' callbacks that are not matplotlib's). Numbers inside texts are written '#', the run's temporary folder
'<tmp>'. What differs from the MCA fingerprint:
- the close-up of a frame is an image panel (views.image, pyqtgraph), held from its state(): tiles, titles, labels,
  message, colour scale's kind and unit, the boxes' roles and dashes, the counts of its overlays and its texts' words;
  not its pixels, extents, views or colours;
- the join table's cells' tooltips (the join checks' why, on the Note column) are held beside the table, since the
  shared walk holds a row's first cell's only;
- the Qc subphase menu's actions are held with their tooltips, Addendum keys and receivers (the shared walk holds a
  button's menu by its texts);
- each test writes its preferences to its own file, so that what an earlier test of the same worker chose (the Qoff
  mode, say) does not change this one;
- the tab's tool row wraps with the window's width (flowrow, #587): the walk follows the row's own order, which the
  wrapping does not change, so LSS_TEST_SCREEN=portrait records the same.
Left out as in the MCA fingerprint: data values, object names, Qt classes beyond the kinds, matplotlib's automatic
labels (written '_'), the navigation toolbar's own actions, pixel sizes, geometry, splitter sizes, colours and fonts
(the italics of the join on show among them).

A deliberate change of a text, a control or a connection of the Reflectivity tab regenerates the reference (one
reviewed diff of the JSON, never a hand edit), and the commit says why (rule 2). In one process (conftest makes it
so):
    LSS_UPDATE_REF_TAB=1 pytest tests/test_gui_ref_tab_fingerprint.py -n0
or in PowerShell:
    $env:LSS_UPDATE_REF_TAB='1'; pytest tests/test_gui_ref_tab_fingerprint.py -n0; Remove-Item env:LSS_UPDATE_REF_TAB
"""
import json
import os
import threading
import time

import pytest

import fingerprint as fp
import sweep
import synth

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'ref_tab.json')
UPDATE = 'LSS_UPDATE_REF_TAB'
REGENERATE = '%s=1 pytest tests/test_gui_ref_tab_fingerprint.py -n0' % UPDATE
STATES = ('empty', 'loaded', 'reduced', 'masked', 'three_scans')    # the reference's keys; regenerating drops others
SETTLE_S = 60.0             # the longest the event loop is run for the window to settle (a slow runner's)
REFERENCE_FILE = '# Qz R dR\n0.02 1.0 0.1\n0.04 0.5 0.05\n0.08 0.1 0.01\n'     # tests/test_gui_ref_plot_style.py's


@pytest.fixture(autouse=True)
def _own_preferences(monkeypatch, tmp_path):
    """The preferences in a file of this test's own (the suite's is shared by the tests of a worker, and the Qoff
    mode, the display boxes and the like are kept there): every state starts from the defaults."""
    monkeypatch.setenv('LSS_READER_PREFS', os.path.join(os.fspath(tmp_path), 'prefs', 'preferences.json'))


@pytest.fixture
def gate(monkeypatch):
    """The bootstrap of the step errors on (the program's default; the suite runs without it), its output_curve
    waiting for this event (tests/test_gui_ref_two_stage.py's gate): the first stage's result is on show meanwhile."""
    from lss_core import experiment as expmod
    monkeypatch.delenv('LSS_READER_STEP_ERROR', raising=False)
    ev = threading.Event()
    real = expmod.output_curve

    def held(*a, **k):
        if k.get('step_error', a[7] if len(a) > 7 else None) == 'bootstrap':
            ev.wait(SETTLE_S)
        return real(*a, **k)
    monkeypatch.setattr(expmod, 'output_curve', held)
    yield ev
    ev.set()


def _texts(tmp_path):
    return fp.Texts(tmp_path, containers=True)


# ---- settling -------------------------------------------------------------------------------------------------------

def _active(w, name):
    t = getattr(w, name, None)
    try:
        return t is not None and t.isActive()
    except RuntimeError:                # deleted with the window
        return False


def _settled(w, boot):
    """Nothing of the window still to come: the frame selection drawn, no automatic save waiting (heartbeatPending:
    and the opening's MCA count), no typed-field save timer, no task waited on. ``boot``: whether the bootstrap of
    the step errors is under way (True: held behind the gate, as wanted; False: done)."""
    return (not _active(w, 'imageSelectionTimer') and not _active(w, 'refSaveTimer') and not w.heartbeatPending()
            and not getattr(w, 'waitingForTask', 0) and (getattr(w, 'refBoot', None) is not None) == boot)


def _settle(w, qapp, boot=False):
    """Run the event loop until _settled, at most SETTLE_S (waiting 5 ms a turn, not spinning)."""
    from PyQt5.QtTest import QTest
    end = time.monotonic() + SETTLE_S
    w.flushPendingSelection()
    qapp.processEvents()
    while not _settled(w, boot) and time.monotonic() < end:
        QTest.qWait(5)
    qapp.processEvents()
    assert _settled(w, boot), 'the window did not settle in %g s' % SETTLE_S


def _click(w, qapp, button, boot=False):
    assert button.isEnabled(), button.text()
    button.click()
    _settle(w, qapp, boot)


def _select(w, qapp, scans):
    """``scans`` (rows of the scan list) and all their frames selected, the selection drawn."""
    sweep._select_scans(w, qapp, scans)
    sweep._select_images(w, qapp)
    _settle(w, qapp)


# ---- what is held ---------------------------------------------------------------------------------------------------

def _tab(w, tx):
    """The tab, and the controls outside it that lead into it (the Pilatus tab's Reflectivity and Ref Patch buttons
    and merge-same-Qz box, the main tabs' receivers: refTabShown is one), so that a move that loses their wiring to a
    ``ref*`` slot fails too."""
    t = w.ui.PlotWidget
    i = t.indexOf(w.ui.refTab)
    return {'main_tab': {'text': tx.t(t.tabText(i)), 'tooltip': tx.tip(t.tabToolTip(i)), 'visible': t.isTabVisible(i),
                         'current': t.currentIndex() == i, 'tabs_signals': fp.signals(t, 'tabs')},
            'entry_points': [fp.walk(b, tx) for b in (w.ui.pilRefPushButton, w.ui.pilRefPatchPushButton,
                                                      w.ui.pilMergeSameQzCheckBox)],
            'controls': fp.walk(w.ui.refTab, tx, page=True)}


def _controls(w, tx):
    return fp.walk(w.ui.refTab, tx, page=True)


def _cell_tips(table, tx):
    """[row, column, tooltip] of each cell of ``table`` with a tooltip (the join checks' why is on the Note column)."""
    out = []
    for r in range(table.rowCount()):
        for c in range(table.columnCount()):
            it = table.item(r, c)
            if it is not None and it.toolTip():
                out.append([r, c, tx.item_tip(it.toolTip())])
    return out


def _patch_window(w, tx):
    d = w.uirefpatch
    assert d.isVisible(), 'the Ref Patch window is not on show'
    return {'title': tx.t(d.windowTitle()), 'controls': fp.walk(d, tx, page=True),
            'join_cells_tips': _cell_tips(d.joinTableWidget, tx)}


def _menu(menu, tx):
    """A menu's actions: text, tooltip's own words, Addendum key, greyed, and the receivers of ``triggered``."""
    out = []
    for a in menu.actions():
        if a.isSeparator():
            out.append('---')
            continue
        e = {'text': tx.t(a.text())}
        if a.toolTip() and a.toolTip() != a.text().replace('...', '').replace('&', '').strip():   # Qt's default
            e['tooltip'] = tx.tip(a.toolTip())
        if a.property('addendum'):
            e['addendum'] = str(a.property('addendum'))
        if not a.isEnabled():
            e['disabled'] = True
        n = fp.receivers(a, 'triggered')
        if n:
            e['signals'] = {'triggered': n}
        out.append(e)
    return out


def _status(w, tx):
    """The status line's task as statusprogress.StatusProgress draws it: the oldest unfinished task's label and text,
    how many more run, and whether its bar is busy (no fraction). Read from the task, not from the line, which is
    elided to its width by the font."""
    sp = w.statusProgress
    sp.refresh()
    if sp.shown is None:
        return None
    s = sp.shown.snapshot()
    return {'label': tx.t(s.label or ''), 'text': tx.t(s.text or ''), 'more': sp.more, 'busy': s.fraction is None,
            'shown': sp.isShowing()}


class _Messages:
    """The messages the user is told (the recorder's), each through ``tx.t``; ``new()``: those since the last call."""

    def __init__(self, recorder, tx):
        self.recorder, self.tx, self.seen = recorder, tx, 0

    def all(self):
        return [self.tx.t(m) for m in self.recorder.messages]

    def new(self):
        out = self.all()[self.seen:]
        self.seen = len(self.recorder.messages)
        return out


def _figure(w, tx):
    return fp.walk(w.ui.refRefDataPlotwidget.canvas, tx)


def _modes(w, qapp, tx):
    """The curve with each display box turned over once, then back: R/RF, LogY, Qz^2, Legend and Norm Factor."""
    out = []
    for box in (w.ui.refRRFCheckBox, w.ui.refLogYCheckBox, w.ui.refQzSqrCheckBox, w.ui.refLegendCheckBox,
                w.ui.refNormFacCheckBox):
        was = box.isChecked()
        box.click()
        _settle(w, qapp)
        assert box.isChecked() != was
        out.append({'box': tx.t(box.text()), 'checked': box.isChecked(), 'figure': _figure(w, tx)})
        box.click()
        _settle(w, qapp)
        assert box.isChecked() == was
    return out


def _data_tabs(w, qapp, tx):
    """Each of the data lists' sub-tabs brought forward in turn (the first again last)."""
    tabs = w.ui.refDataTabWidget
    out = []
    for i in list(range(1, tabs.count())) + [0]:
        tabs.setCurrentIndex(i)
        _settle(w, qapp)
        out.append({'tab': tx.t(tabs.tabText(i)), 'page': fp.walk(tabs.widget(i), tx, page=True)})
    return out


def _reference_file(w, qapp, tx, tmp_path, monkeypatch):
    """Add Files (its file dialog answered with one reference file), the file selected: the data's splitter (the
    lists, the curve and the files) walked; then Remove Files."""
    from PyQt5.QtWidgets import QFileDialog
    f = tmp_path / 'one_ref.txt'
    f.write_text(REFERENCE_FILE)
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', staticmethod(lambda *a, **k: ([f.as_posix()], '')))
    _click(w, qapp, w.ui.refAddFilePushButton)
    files = w.ui.refRefFileListWidget
    assert files.count() == 1
    files.item(0).setSelected(True)
    _settle(w, qapp)
    out = {'added': fp.walk(w.ui.refDataSplitter, tx)}
    _click(w, qapp, w.ui.refRemoveFilePushButton)
    assert files.count() == 0
    out['removed'] = fp.walk(w.ui.refDataSplitter, tx)
    return out


def _qoff_modes(w, qapp, tx, said):
    """Each mode of the menu beside Propose chosen in turn (#429: a Ref Patch result's Qoff proposed by that mode),
    then the first again: the tools row, the line under the plot, the curve and what the user was told."""
    combo = w.refQoffModeComboBox
    start = combo.currentIndex()
    out = []
    for i in list(range(combo.count())) + [start]:
        if i == combo.currentIndex():
            continue
        combo.setCurrentIndex(i)
        _settle(w, qapp)
        out.append({'mode': tx.t(combo.itemText(i)), 'tools': fp.walk(w.wrapRows['refToolsRow'], tx),
                    'provenance': fp.walk(w.refProvenanceLabel, tx), 'figure': _figure(w, tx),
                    'messages': said.new()})
    assert combo.currentIndex() == start
    return out


def _check(name, got):
    """``got`` against the reference's ``name``; with LSS_UPDATE_REF_TAB=1 written to the reference instead (and the
    test skipped, saying so). A value JSON cannot hold fails here, by name."""
    assert name in STATES, name
    got = json.loads(json.dumps(got))
    ref = {}
    if os.path.exists(REF):
        with open(REF, encoding='utf-8') as f:
            ref = json.load(f)
    if os.environ.get(UPDATE) == '1':
        if os.environ.get('PYTEST_XDIST_WORKER'):
            pytest.fail('%s=1 under pytest-xdist: the workers would overwrite each other\'s states; run %s'
                        % (UPDATE, REGENERATE))
        ref = {k: v for k, v in ref.items() if k in STATES}
        ref[name] = got
        with open(REF, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(ref, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write('\n')
        pytest.skip('%s=1: wrote %s to %s' % (UPDATE, name, os.path.relpath(REF)))
    assert name in ref, 'no reference for %s: %s writes it' % (name, REGENERATE)
    diffs = []
    fp.diff(ref[name], got, name, diffs)
    assert not diffs, ('the Reflectivity tab differs from the reference (first %d):\n%s\nA deliberate change? %s'
                       % (len(diffs[:12]), '\n'.join(diffs[:12]), REGENERATE))


# ---- the states -----------------------------------------------------------------------------------------------------

def test_the_reflectivity_tab_with_no_data_is_as_built(window, qapp, recorder, tmp_path):
    w = window
    w.ui.PlotWidget.setCurrentWidget(w.ui.refTab)
    _settle(w, qapp)
    tx = _texts(tmp_path)
    got = _tab(w, tx)
    got['messages'] = _Messages(recorder, tx).all()
    _check('empty', got)
    assert recorder.exceptions == []


def test_the_reflectivity_tab_with_frames_shown_is_as_built(loaded, qapp, recorder, tmp_path):
    w = loaded
    w.directory = str(tmp_path)
    tx = _texts(tmp_path)
    _select(w, qapp, [0, 1])
    w.ui.PlotWidget.setCurrentWidget(w.ui.refTab)
    _settle(w, qapp)
    lst = w.ui.refQzListWidget
    assert lst.count() > 2 and not lst.selectedItems(), 'the Qz list did not follow the frames (#588)'
    following = _controls(w, tx)
    lst.item(2).setSelected(True)                   # a Qz chosen: its close-up
    _settle(w, qapp)
    got = _tab(w, tx)
    got['following'] = following
    got['frame_list'] = fp.walk(w.ui.imageListWidget, tx)
    _click(w, qapp, w.ui.refAnalyzePushButton)
    got['analyzed'] = _controls(w, tx)
    _click(w, qapp, w.ui.refAcceptPushButton)
    got['accepted'] = _controls(w, tx)
    _click(w, qapp, w.ui.refAnalyzeAllPushButton)
    got['analyze_all'] = _controls(w, tx)
    got['messages'] = _Messages(recorder, tx).all()
    _check('loaded', got)
    assert recorder.exceptions == []


def test_the_reflectivity_tab_after_ref_patch_is_as_built(gate, loaded, qapp, recorder, tmp_path, monkeypatch):
    w = loaded
    w.directory = str(tmp_path)
    tx = _texts(tmp_path)
    said = _Messages(recorder, tx)
    _select(w, qapp, [0, 1])
    _click(w, qapp, w.ui.pilRefPatchPushButton)
    patch = _patch_window(w, tx)
    known = w.uirefpatch.knownRatioCheckBox
    if known.isEnabled():                           # Known ratio ticked and back (refShowKnown)
        known.click()
        _settle(w, qapp)
        patch['known_ratio'] = _patch_window(w, tx)
        known.click()
        _settle(w, qapp)
    patch['messages'] = said.new()
    _click(w, qapp, w.uirefpatch.nextPushButton, boot=True)        # Finish!: the first stage on show
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab and not w.uirefpatch.isVisible()
    timer = w.refBootTimer                         # refBootPoll's: the second stage polled
    running = {'controls': _controls(w, tx), 'status': _status(w, tx), 'messages': said.new(),
               'boot_timer': {'active': timer.isActive(), 'interval_ms': timer.interval(),
                              'signals': {'timeout': fp.receivers(timer, 'timeout')}}}
    gate.set()
    _settle(w, qapp)                                # the bootstrap's error bars in, the result saved
    got = _tab(w, tx)
    got['patch_window'] = patch
    got['running'] = running
    got['messages'] = said.new()
    got['modes'] = _modes(w, qapp, tx)
    got['data_tabs'] = _data_tabs(w, qapp, tx)
    got['reference_file'] = _reference_file(w, qapp, tx, tmp_path, monkeypatch)
    got['qc_menu'] = _menu(w.refQcMenu, tx)
    said.new()
    got['qoff_modes'] = _qoff_modes(w, qapp, tx, said)
    _check('reduced', got)
    assert recorder.exceptions == []


def test_the_reflectivity_tab_with_a_mask_is_as_built(loaded, qapp, recorder, tmp_path):
    w = loaded
    w.directory = str(tmp_path)
    tx = _texts(tmp_path)
    said = _Messages(recorder, tx)
    _select(w, qapp, [0, 1])
    _click(w, qapp, w.ui.pilRefPatchPushButton)
    w.uirefpatch.dropLineEdit.setText('0')
    _click(w, qapp, w.uirefpatch.dropPushButton)
    dropped = _patch_window(w, tx)
    _click(w, qapp, w.uirefpatch.nextPushButton)
    after_drop = said.new()
    _select(w, qapp, [0, 1])
    _click(w, qapp, w.ui.pilRefPatchPushButton)    # the same frames again: the mask left out from the start
    again = _patch_window(w, tx)
    again['messages'] = said.new()
    _click(w, qapp, w.uirefpatch.nextPushButton)
    got = _tab(w, tx)
    got['dropped'] = dropped
    got['dropped_messages'] = after_drop
    got['patch_again'] = again
    got['messages'] = said.new()
    _select(w, qapp, [0, 1])
    _click(w, qapp, w.ui.pilRefPatchPushButton)
    _click(w, qapp, w.uirefpatch.restoreAllPushButton)             # the mask cleared, the patch started again
    got['restored'] = _patch_window(w, tx)
    got['restored']['messages'] = said.new()
    _click(w, qapp, w.uirefpatch.cancelPushButton)
    got['cancelled'] = {'controls': _controls(w, tx), 'messages': said.new()}
    _check('masked', got)
    assert recorder.exceptions == []


def test_the_reflectivity_tab_after_a_three_scan_patch_is_as_built(window, qapp, recorder, tmp_path):
    w = window
    w.openSpecFile(fname=synth.make_identical_scans_dataset(tmp_path / 'same'))
    w.directory = str(tmp_path)
    tx = _texts(tmp_path)
    said = _Messages(recorder, tx)
    _settle(w, qapp)
    _select(w, qapp, [0, 1, 2])
    _click(w, qapp, w.ui.pilRefPatchPushButton)
    same = w.uirefpatchsamescan
    assert same.isVisible(), 'no identical-scans window'
    got = {'same_scans': {'title': tx.t(same.windowTitle()), 'controls': fp.walk(same, tx, page=True),
                          'messages': said.new()}}
    _click(w, qapp, same.nextPushButton)           # "Finish!" without merging: two joins
    got['join_1'] = _patch_window(w, tx)
    _click(w, qapp, w.uirefpatch.nextPushButton)
    got['join_2'] = _patch_window(w, tx)
    _click(w, qapp, w.uirefpatch.backPushButton)
    got['back'] = _patch_window(w, tx)
    got['patch_messages'] = said.new()
    _click(w, qapp, w.uirefpatch.nextPushButton)
    _click(w, qapp, w.uirefpatch.nextPushButton)
    assert not w.uirefpatch.isVisible()
    got.update(_tab(w, tx))
    got['messages'] = said.new()
    _check('three_scans', got)
    assert recorder.exceptions == []
