"""#525 (MCA half, step 1): the MCA tab as built, so that #525's move of its code (the ``mca*`` methods) out of
mainwindow.py can be checked to the bit (AGENTS.md rule 1 (a): a pure move changes nothing a user sees, and loses
no connection). It is the move's guard: meant to live until #525's MCA move has landed, then to be thinned or
deleted. It is not the only guard: the behaviour suites (test_gui_mca_fit_check, test_gui_mca_meta,
test_gui_mca_compare, test_mca_check_panels, test_mca_merge, test_gui_mca_elements) check what the controls do.

tests/reference/mca_tab.json holds, on synthetic data only:
- ``empty``: the tab right after the window opens, no data;
- ``loaded``: the XFNTR spectra loaded and plotted (synth.make_xfntr_dataset, tests/test_gui_mca_fit_check.py's
  ``xf``); then ``sum_all``, the integrals after Sum All, and ``merge_dialog``, the Merge dialog over them;
- ``fitted``: the same after Fit lines, settled (the Fit check's later redraws made, #743 step 3; the partner areas
  taken; Play stopped and the first spectrum picked by hand, so that nothing depends on timing). Beside it:
  ``running``, the Data strip, its lock message (a label in no layout), the Fit lines buttons and the Fit setup's lock
  as they are while Fit lines runs (taken when it starts its fit, a fixed moment); ``play``, Play pressed and one
  step made by hand (the timer's state, wiring and the spectrum picked); ``panels``, the Fit check page with 2 and
  with 4 panels (#738 Task 7b); ``fit_setup_shown``, the Fit setup sub-tab once brought forward and its previews
  fitted;
- ``elements_fitted``: the seven-element synthetic file of tests/test_gui_mca_elements.py after Fit lines with the
  per-element fits on, which makes the layouts only such a file has (Elements, Element checks, Compare presets: #570,
  #636); ``pages_shown`` walks each of them as drawn once brought forward, every page of a page picker, and the
  Compare presets pages again after Compare has run (on tests/fake_compare.py's double, as test_gui_mca_compare).

Each state is the MCA tab's controls in the order a user meets them: a depth-first walk of the layouts as a nested
list, a grid's or form's items by row, then column. Each control has its kind in user terms (button, check box,
combo, spin box, label, field, table, list, tabs, group, figure, plot, toolbar, graphics, other), its text, its
tooltip's own words, enabled, hidden and checked; combo items with their tooltips and the current one; spin box
text, prefix, suffix and range; list headers, cells and selection; group titles; sub-tab texts, tooltips, visibility
and the current one. The Data strip and the Fit setup rows (#738) are walked as any other controls, so their greyed
rows and the reasons in their tooltips are held. Figures: titles, axis labels, scales, legend texts, each curve's
label and whether it has data, collections and patches per axes. The spectra plot (pyqtgraph, views.spectra): its
title, labels, scales, legend texts, and each curve's label and whether it has data.

Connections, so that a move that loses one fails: each control's receivers of its user signals (``clicked``,
``toggled``, ``currentIndexChanged``, ``valueChanged``, ``editingFinished``, ``currentChanged`` and the like, by
kind), the receivers of every signal a Python class of the app declares (the Fit setup's ``settingsChanged``, the
Data strip's ``changed``, ...), and each figure's matplotlib callbacks that are not matplotlib's own (a click in the
result panel picks a spectrum), counted per event.

Held otherwise than word for word:
- a tooltip's pointer into the Addendum ("More in the Addendum (F1): '<entry>', <section>.") is cut off; the
  control's Addendum key is held instead (``addendum``, the property F1 reads; a sub-tab's is its page's), and a list
  or combo item's pointer is written '<addendum>' (it has no key to hold). So a renamed Addendum entry or section
  does not change this reference; tests/test_addendum*.py check that the keys resolve;
- every number inside a text, written '#' (tests/fingerprint.py's ``t``): some are fit results, which differ by
  platform and BLAS kernel. The words are compared exactly;
- the run's temporary folder, were it in a text, written '<tmp>' (none is today; kept as a guard);
- a curve's point count: only whether it has data (the counts are lss_core's: its windows and grids);
- the fixed-width preview panels' titles and state lines (the Fit check's extra panels), held whole (``text_of``),
  not as elided to the width by the platform's font;
- the tabulated Kβ/Kα of the Fit check's ratio panel is pinned (``_table_ratio_pinned``): it is drawn only where
  PyMca5 is installed (CI has it, from requirements.txt), so the panel is held as drawn with PyMca5.

Left out: data values (lss_core's, which the move does not touch and other tests check), object names, Qt class names
beyond the kinds, matplotlib's automatic labels of unlabelled artists (written '_'), the navigation toolbar's own
actions (matplotlib's words), decorative lines, pixel sizes, geometry, layout classes, stretches, splitter sizes,
colours and fonts.

A deliberate change of a text, a control or a connection of the MCA tab regenerates the reference (one reviewed diff
of the JSON, never a hand edit), and the commit says why (rule 2). In one process (conftest makes it so):
    LSS_UPDATE_MCA_TAB=1 pytest tests/test_gui_mca_tab_fingerprint.py -n0
or in PowerShell:
    $env:LSS_UPDATE_MCA_TAB='1'; pytest tests/test_gui_mca_tab_fingerprint.py -n0; Remove-Item env:LSS_UPDATE_MCA_TAB
"""
import json
import os
import time

import pytest

import fingerprint as fp
from fingerprint import Texts as _Texts, receivers as _receivers, state as _state, walk as _walk
import test_gui_mca_fit_check as fitcheck

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'mca_tab.json')
UPDATE = 'LSS_UPDATE_MCA_TAB'
REGENERATE = '%s=1 pytest tests/test_gui_mca_tab_fingerprint.py -n0' % UPDATE
STATES = ('empty', 'loaded', 'fitted', 'elements_fitted')     # the reference's keys; regenerating drops any other
SETTLE_S = 60.0             # the longest the event loop is run for the Fit check to settle (a slow runner's)
TABLE_RATIO = 0.125         # the tabulated Kβ/Kα every K line is given here (_table_ratio_pinned)


@pytest.fixture(autouse=True)
def _table_ratio_pinned(monkeypatch):
    """The Fit check's ratio panel draws the tabulated Kβ/Kα (a line and its legend entry) only where PyMca5 is
    installed (lss_core.fitcore.fluorescence.table_ratio: None without it). It is in requirements.txt, so CI has it,
    but a local environment may not: the table is pinned to TABLE_RATIO for every K line, so that the panel is the
    same everywhere (its value is '#' in the label)."""
    from lss_core.fitcore import fluorescence
    monkeypatch.setattr(fluorescence, 'table_ratio',
                        lambda element: TABLE_RATIO if str(element).split()[-1] == 'K' else None)


# ---- settling -------------------------------------------------------------------------------------------------------

def _settled(w, fitted):
    """The Fit check's redraws still to come made (mcaCheckLater's list, #743 step 3) and the page on show drawn.
    ``fitted``: Fit lines has run, so the list must exist (a rename would make this pass at once: it fails instead)."""
    calls = vars(w).get('mcaCheckLaterCalls')
    if fitted:
        assert 'mcaCheckLaterCalls' in vars(w), 'mcaCheckLaterCalls is gone: update this test to what replaced it'
    shown = w.mcaCheckShown()
    return not calls and (shown is None or not shown['dirty'])


def _settle(w, qapp, fitted=False):
    """Run the event loop until _settled, at most SETTLE_S (waiting 5 ms a turn, not spinning)."""
    from PyQt5.QtTest import QTest
    end = time.monotonic() + SETTLE_S
    qapp.processEvents()
    while not _settled(w, fitted) and time.monotonic() < end:
        QTest.qWait(5)
    assert _settled(w, fitted), 'the Fit check did not settle in %g s' % SETTLE_S


def _stop_play(w, qapp):
    """The Play timer stopped and the first spectrum picked by hand (Play steps every MCA_CHECK_STEP_MS while the loop
    runs; to 2 and back so that 1 is always set), settled."""
    w.mcaCheckTimer.stop()
    pick = w.mcaCheckPages[0]['pick']
    if pick.maximum() > 1:
        pick.setValue(2)
        pick.setValue(1)
    _settle(w, qapp, fitted=True)
    assert not w.mcaCheckTimer.isActive() and w.mcaCheckPicked == 0


def _fix_timing(w, qapp):
    """The fingerprint must not depend on timing: settled, the partner areas taken (#743: a worker's), Play stopped
    and the first spectrum picked."""
    _settle(w, qapp, fitted=True)
    assert w.mcaPartnerWait()
    _settle(w, qapp, fitted=True)
    _stop_play(w, qapp)
    assert not w.heartbeatPending(), 'something of Fit lines is still to come'


# ---- the states -----------------------------------------------------------------------------------------------------

def _tab(w, tx):
    t = w.ui.PlotWidget
    i = t.indexOf(w.ui.mcaTab)
    return {'main_tab': {'text': tx.t(t.tabText(i)), 'tooltip': tx.tip(t.tabToolTip(i)), 'visible': t.isTabVisible(i),
                         'current': t.currentIndex() == i},
            'controls': _walk(w.ui.mcaTab, tx, page=True)}


def _fit_setup_shown(w, qapp, tx):
    """The Fit setup sub-tab brought forward, as a user who clicks it sees it once its previews have fitted (#738 Task
    7a: they fit in the background, only while it is shown)."""
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    prev = w.mcaFitSetup.previews
    for _ in range(3):                  # a refit can be posted by the showing itself: idle, then idle again
        qapp.processEvents()
        assert prev.wait_idle(SETTLE_S), 'the Fit setup previews did not settle in %g s' % SETTLE_S
    _settle(w, qapp, fitted=True)
    assert not prev.busy()
    return _walk(w.mcaFitSetup, tx, page=True)


def _running(w, tx):
    """Wrap Fit lines' first background run, to take what a user sees while Fit lines runs (at that fixed moment):
    the Data strip with its lock message (in no layout), the Fit lines buttons and the Fit setup's lock. Returns the
    dict it fills."""
    got = {}
    real = w.runInBackground

    def spy(label, fn, *a, **k):
        if label == 'Fit lines' and not got:
            strip, tab = w.mcaDataStrip, w.mcaFitSetup
            lock = strip.lockLabel
            got.update(data_strip=_walk(strip, tx, page=True),
                       data_strip_lock=_state(lock, {'text': tx.t(lock.text())}, tx, 'label'),
                       fit_lines=[_walk(w.mcaFitLinesPushButton, tx), _walk(tab.fitLinesButton, tx)],
                       fit_setup_lock=_walk(tab.lockLabel, tx), fit_setup_controls_enabled=tab.controlsBox.isEnabled(),
                       fit_setup_save_enabled=tab.saveWorkbookButton.isEnabled())
        return real(label, fn, *a, **k)
    w.runInBackground = spy
    return got


def _play(w, qapp, tx):
    """Play pressed, then one step made by hand (mcaCheckStep, as the timer would): the timer's state and wiring and
    the spectrum picked, read at once (no event loop between, so no timing in it). Then stopped again."""
    e = w.mcaCheckPages[0]
    t = w.mcaCheckTimer

    def now():                          # the interval is MCA_CHECK_STEP_MS less the time the step took, at least
        #                                   MCA_CHECK_GAP_MS (#743): timing, so only its bounds are held
        ms = t.interval()
        return {'timer_active': t.isActive(), 'timer_single_shot': t.isSingleShot(),
                'timer_ms_within_gap_and_step': w.MCA_CHECK_GAP_MS <= ms <= w.MCA_CHECK_STEP_MS,
                'timer_signals': {'timeout': _receivers(t, 'timeout')}, 'picked': w.mcaCheckPicked,
                'pick_value': e['pick'].value(), 'single_fit_title': tx.t(e['axes']['b'].get_title())}
    e['play'].click()
    out = {'pressed': now()}
    w.mcaCheckStep()
    out['stepped'] = now()
    _stop_play(w, qapp)
    return out


def _panels(w, qapp, tx):
    """The Fit check page with 2 and with 4 panels (#738 Task 7b's switch), then back to 1."""
    e = w.mcaCheckPages[0]
    out = {}
    for n in (2, 4):
        e['panels'].panelButtons[n].click()
        _settle(w, qapp, fitted=True)
        out[str(n)] = _walk(e['page'], tx, page=True)
    e['panels'].panelButtons[1].click()
    _settle(w, qapp, fitted=True)
    return out


def _pages_shown(w, qapp, tx, pages):
    """Each layout's sub-tab of ``pages`` brought forward in turn, and each page of its page picker, settled and
    walked: its figure as a user who clicks it sees it (a layout draws only while it is shown). The first page whole,
    the picker's further pages by their figure alone (the controls around it are the same, the picker's current
    aside, which ``page_picked`` holds)."""
    tabs = w.mcaSubTabs
    out = []
    for e in pages:
        tabs.setCurrentWidget(e['page'])
        picker = e.get('picker')
        for k in range(picker.count() if picker is not None else 1):
            if picker is not None:
                picker.setCurrentIndex(k)
            _settle(w, qapp, fitted=True)
            assert w.mcaPartnerWait()
            _settle(w, qapp, fitted=True)
            w.mcaCheckTimer.stop()
            name = tx.t(tabs.tabText(tabs.indexOf(e['page'])))
            if k == 0:
                out.append({'tab': name, 'page_picked': k, 'page': _walk(e['page'], tx, page=True)})
            else:
                assert picker.currentIndex() == k
                out.append({'tab': name, 'page_picked': k, 'figure': _walk(e['canvas'], tx)})
        if picker is not None:
            picker.setCurrentIndex(0)
    return out


def _check(name, got):
    """``got`` against the reference's ``name``; with LSS_UPDATE_MCA_TAB=1 written to the reference instead (and the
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
    assert not diffs, ('the MCA tab differs from the reference (first %d):\n%s\nA deliberate change? %s'
                       % (len(diffs[:12]), '\n'.join(diffs[:12]), REGENERATE))


def test_the_mca_tab_with_no_data_is_as_built(window, qapp, recorder, tmp_path):
    _check('empty', _tab(window, _Texts(tmp_path)))
    assert recorder.exceptions == []


def test_the_mca_tab_with_spectra_loaded_is_as_built(window, qapp, recorder, tmp_path):
    w = fitcheck._open(window, qapp, tmp_path)      # tests/test_gui_mca_fit_check.py's xf
    _settle(w, qapp)
    assert not w.heartbeatPending()
    tx = _Texts(tmp_path)
    got = _tab(w, tx)
    w.ui.mcaSumAllPushButton.click()
    _settle(w, qapp)
    got['sum_all'] = {'integrals': _walk(w.ui.mcaIntPlotMplWidget, tx), 'results': _walk(w.ui.mcaDataListWidget, tx)}
    w.ui.mcaMergePushButton.click()
    qapp.processEvents()
    dia = w.uimcamerge
    assert dia.isVisible()
    got['merge_dialog'] = {'title': tx.t(dia.windowTitle()), 'controls': _walk(dia, tx, page=True)}
    dia.cancelPushButton.click()
    qapp.processEvents()
    assert not dia.isVisible()
    _check('loaded', got)
    assert recorder.exceptions == []


def test_the_mca_tab_after_fit_lines_is_as_built(window, qapp, recorder, tmp_path):
    w = fitcheck._open(window, qapp, tmp_path)
    tx = _Texts(tmp_path)
    running = _running(w, tx)
    try:
        w.mcaFitLinesPushButton.click()             # Fit lines brings the Fit check forward and plays the fits
    finally:
        del w.runInBackground
    assert running, 'Fit lines ran no background fit labelled "Fit lines"'
    _fix_timing(w, qapp)
    assert w.mcaSubTabs.currentWidget() is w.mcaCheckPages[0]['page']
    got = _tab(w, tx)
    got['running'] = running
    got['play'] = _play(w, qapp, tx)
    got['panels'] = _panels(w, qapp, tx)
    got['fit_setup_shown'] = _fit_setup_shown(w, qapp, tx)
    _check('fitted', got)
    assert recorder.exceptions == []


def test_the_mca_tab_after_fit_lines_on_seven_elements_is_as_built(window, qapp, recorder, tmp_path, monkeypatch):
    """A file of seven detector elements with the per-element fits on (the synthetic one of
    tests/test_gui_mca_elements.py), after Fit lines: the layouts made only for such a file (Elements, Element checks,
    Compare presets: #570, #636) are held, each also as drawn when brought forward, every page of each, and Compare
    presets again after Compare has run (the double of tests/fake_compare.py, put in before the sub-tab is shown, as
    test_gui_mca_compare does)."""
    import fake_compare
    import test_gui_mca_elements as T
    fake_compare.install(monkeypatch)
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    w.mcaFitLinesPushButton.click()
    _fix_timing(w, qapp)
    tx = _Texts(tmp_path)
    got = _tab(w, tx)
    got['pages_shown'] = _pages_shown(w, qapp, tx, w.mcaCheckPages[1:])
    cmp = w.mcaComparePage
    w.mcaSubTabs.setCurrentWidget(cmp['page'])
    _settle(w, qapp, fitted=True)
    assert cmp['button'].isEnabled()
    cmp['button'].click()
    _settle(w, qapp, fitted=True)
    assert w.mcaCompareData is not None
    got['compared'] = _pages_shown(w, qapp, tx, [cmp])
    _check('elements_fitted', got)
    assert recorder.exceptions == []
