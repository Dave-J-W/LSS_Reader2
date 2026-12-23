"""The experiment-layout prototype (owner, 2026-12-01: "Propose a plan for making the data reduction workflow
customized to each experiment type ... two designs hierarchies ... I want to see and try both"; plan:
docs/gui/experiment_layout.md). One table (expgui/layout.py) fills both hierarchies; the scan identification
routes each series to its experiment; nothing of today's main tabs is left without a home."""
import glob
import os
import shutil

import pytest

from expgui import base
from expgui import figures as expfigures
from expgui import layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def test_every_cell_has_its_figures_and_its_controls_say_where_they_are_today():
    # 6 experiments x 4 stages, and the stages only some have (#882: Reflectivity's Patching)
    assert set(L.CELLS) == {(e, s[0]) for e in L.EXP_IDS for s in L.stages_of(e)}
    assert {(e, s) for e in L.EXP_IDS for s in L.STAGE_IDS} <= set(L.CELLS)
    assert [s[0] for s in L.stages_of('reflectivity')] == ['raw', 'patching', 'reduce', 'dynamics', 'compare']
    for key, cell in L.CELLS.items():
        assert cell['figures'], key
        for kind, caption in cell['figures']:
            assert kind in expfigures.DRAW and caption, (key, kind)
        assert cell['groups'] and all(items and all(was for _c, was in items) for _t, items in cell['groups']), key
        assert 'history' not in cell, key                # the mock History list is gone (#681)


def test_todays_main_tabs_all_have_a_home(window, qapp, recorder):
    tabs = window.ui.PlotWidget
    today = {tabs.tabText(i).replace('&', '') for i in range(tabs.count())}
    assert today <= set(L.FROM_TABS), today - set(L.FROM_TABS)                         # nothing left behind
    for tab, homes in L.FROM_TABS.items():
        for exp, stage in homes:
            assert (exp, stage) in L.CELLS or (exp, stage) == ('session', ''), (tab, exp, stage)
    assert recorder.exceptions == []


def test_every_series_kind_is_routed():
    from lss_core import series
    for kind in set(series.KINDS) | {'burn-ref', 'burn-gid', 'burn-fluo', 'gixos'}:
        exp, stage = L.route(kind if kind != 'burn' else 'burn-ref')
        assert exp in L.EXP_IDS and stage in L.STAGE_IDS
    assert L.route('reflectivity') == ('reflectivity', 'reduce') and L.route('burn-gid') == ('gid', 'dynamics')
    assert L.route('xfntr') == ('fluorescence', 'reduce') and L.route('nonsense') == ('alignment', 'raw')
    assert all(k in L.AUTO_REDUCTION for k in L.ROUTES if k != 'other')               # each has its pipeline


def _window(qapp, path=None, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, path, hierarchy)
    w.timer.stop()                                    # the simulated pipeline is stepped by hand (a timer races)
    w.show()
    qapp.processEvents()
    return w


def _pages_in(w):
    from PyQt5.QtWidgets import QTabWidget
    out = []
    for i in range(w.main.count()):
        t = w.main.widget(i)
        out += [t.widget(j) for j in range(t.count())] if isinstance(t, QTabWidget) else [t]
    return out


def test_both_hierarchies_hold_every_page_once_and_keep_the_page_on_show(qapp, recorder):
    w = _window(qapp)
    try:
        main = [w.main.tabText(i).replace('&&', '&') for i in range(w.main.count())]
        assert main == ['Session'] + [e[1] for e in L.EXPERIMENTS]                    # A: experiments on top
        pages = _pages_in(w)
        assert len(pages) == len(L.CELLS) + 1 and set(map(id, pages)) == set(map(id, w.pages.values()))
        w.goto('gid', 'dynamics')
        assert w.cell_shown() == ('gid', 'dynamics')
        w.byStage.setChecked(True)                                                     # B: stages on top
        qapp.processEvents()
        main = [w.main.tabText(i).replace('&&', '&') for i in range(w.main.count())]
        assert main == ['Session'] + [s[1] for s in L.ALL_STAGES]
        assert w.cell_shown() == ('gid', 'dynamics')                                   # the same page on show
        assert set(map(id, _pages_in(w))) == set(map(id, w.pages.values()))
        sub = w.main.currentWidget()
        assert sub.tabText(sub.currentIndex()) == 'GID'
        w.goto('fluorescence', 'reduce')
        w.byExp.setChecked(True)
        qapp.processEvents()
        assert w.cell_shown() == ('fluorescence', 'reduce')
        for p in w.pages.values():                                                     # every mock figure draws
            if not hasattr(p, 'figures'):
                continue                                   # Reflectivity's functional pages (#399): their own test
            if not p.drawn:
                p.draw()
            assert len(p.canvases) == len(p.figures)
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


@needs_nx
def test_the_nx_file_is_routed_by_the_scan_identification(qapp, recorder, tmp_path):
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)                             # never read sample_data in place from a window (rule 7)
    w = _window(qapp, spec)
    try:
        got = {s['label']: (s['kind'], s['exp'], s['stage']) for s in w.session}
        assert got['S# 6–9'] == ('reflectivity', 'reflectivity', 'reduce')
        assert got['S# 11–12'] == ('gid', 'gid', 'reduce')
        assert got['S# 14'] == ('burn-gid', 'gid', 'dynamics')                       # Det_Th 16.5°: a GID burn
        top = [w.tree.topLevelItem(i) for i in range(w.tree.topLevelItemCount())]
        refl = top[L.EXP_IDS.index('reflectivity')]
        assert refl.childCount() == sum(1 for s in w.session if s['exp'] == 'reflectivity')
        w.tree_clicked(top[L.EXP_IDS.index('gid')].child(2))                         # a burn: its Dynamics page
        assert w.cell_shown() == ('gid', 'dynamics')
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_simulated_reduce_on_arrival_reaches_reduced(qapp, recorder):
    w = _window(qapp)
    try:
        assert all(s['status'] == 'queued' for s in w.session)
        for _ in range(3 * len(w.session)):
            w.advance()
        assert all(s['status'] == 'reduced' and s['result'] for s in w.session)
        s = None
        while s is None or s['exp'] != 'gisaxs':
            s = w.simulate_new()                                                       # a new scan arrives
        assert w.banner.isVisible() and 'GISAXS' in w.banner.text() and s['status'] == 'queued'
        for _ in range(3 * len(w.session)):
            w.advance()
        assert s['status'] == 'reduced' and s['result']
        w.auto.setChecked(False)
        assert w.simulate_new()['status'] == 'new'                                     # off: waits to be reduced
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_the_view_menu_opens_it_on_the_open_file(loaded, qapp, recorder):
    w = loaded
    act = w.experimentLayoutsAction
    assert act.toolTip() and act.objectName() == 'actionExperimentLayouts'
    act.trigger()
    qapp.processEvents()
    e = w.experimentLayoutsWindow
    e.timer.stop()
    assert e.isVisible() and e.session and str(w.specFileName) in e.windowTitle()
    assert w.showExperimentLayouts() is e                                              # once
    assert recorder.exceptions == []


def _wait_until(qapp, cond, t=120):
    """Handle events until ``cond()`` (the window's own timer steps reduce on arrival), for at most ``t`` seconds."""
    import time
    end = time.time() + t
    while time.time() < end and not cond():
        qapp.processEvents()
        base.wait_workers(100)
        qapp.processEvents()
    qapp.processEvents()
    return cond()


@needs_nx
def test_real_reduce_on_arrival_reduces_a_series_and_its_compare_page_lists_it(qapp, recorder, tmp_path):
    """#681: with a real SPEC file open and Reduce on arrival ticked, a series that arrives is reduced by its
    experiment's model, ends 'reduced' with the id it was saved under, and the Compare page lists that item."""
    from expgui.window import ExperimentWindow
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)                             # never read sample_data in place from a window (rule 7)
    os.makedirs(str(tmp_path / 'pilatus'))
    for n in (6, 7, 8, 9):                            # the frames of the reflectivity series (public data), beside the copy
        for f in glob.glob(os.path.join(os.path.dirname(NX), 'pilatus', '20260923_SCAN-%d_*' % n)):
            shutil.copy(f, str(tmp_path / 'pilatus'))
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    try:
        w.show()
        assert _wait_until(qapp, lambda: not w.refl.running and not base._LIVE)        # the first series, on open
        w.auto.setChecked(True)
        s = w.add_series('S# 6–8', [6, 7, 8], 'reflectivity', quiet=False)
        assert s['status'] == 'queued'
        assert _wait_until(qapp, lambda: s['status'] in ('reduced', 'failed'))
        assert s['status'] == 'reduced', s['note']
        assert s['result'] and s['result'] == w.refl.saved_keys[((6, 7, 8), w.refl.settings_key())]
        page = w.pages[('reflectivity', 'compare')]
        assert any(e.rid == s['result'].split()[0] for e in page.tab.entries), [e.rid for e in page.tab.entries]
        shown = {w.tree.topLevelItem(i).child(j).text(1) for i in range(w.tree.topLevelItemCount())
                 for j in range(w.tree.topLevelItem(i).childCount())}
        assert s['result'] in shown                                                   # the Data dock says it too
        assert not w.arrivalTimer.isActive()                                          # nothing left queued
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


@pytest.mark.parametrize('how', ['raises', 'refuses'])
def test_a_reduce_on_arrival_that_cannot_run_ends_failed_not_a_crash(qapp, recorder, how):
    w = _window(qapp)
    try:
        w.real = True                                  # as with a file open; the model's reduce_series is the stand-in
        model = w.models['reflectivity']

        def boom(scans, label=None):
            raise RuntimeError('no such frames')

        def refuse(scans, label=None):
            model.error = ValueError('not a reflectivity series')
            return False

        model.reduce_series = boom if how == 'raises' else refuse
        w.auto.setChecked(True)
        s = w.add_series('S# 90', [90], 'reflectivity', quiet=False)
        other = w.add_series('S# 91', [91], 'gid', quiet=False)        # queued behind it, and still gets its turn
        assert _wait_until(qapp, lambda: s['status'] == 'failed' and other['status'] != 'queued', 20)
        assert s['note'] and ('no such frames' if how == 'raises' else 'not a reflectivity series') in s['note']
        assert 'failed' in w.statusBar().currentMessage()
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_a_series_of_an_experiment_without_a_model_stays_mock_with_a_real_file(qapp, recorder):
    w = _window(qapp)
    try:
        w.real = True
        del w.models['fluorescence']
        w.auto.setChecked(True)
        s = w.add_series('S# 80', [80], 'xfntr', quiet=False)
        assert s['status'] == 'mock' and not w.arrivalTimer.isActive()
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_a_series_that_saves_nothing_is_not_credited_with_the_previous_ones_id(qapp, recorder):
    """#681 review: a run that saved nothing ends 'reduced' with an empty result, never the previous series' id."""
    w = _window(qapp)
    try:
        w.real = True
        for old in w.session:                          # the mock session's own series are not part of this
            old['status'] = 'new'
        model = w.models['reflectivity']
        calls = []

        def fake(scans, label=None):
            calls.append(list(scans))
            model.error = None
            model.made_with = (tuple(sorted(scans)), model.settings_key())
            if len(calls) == 1:                        # the first run saves an item, the second saves nothing
                model.last_saved = 'R0007 v1'
                model.saved_keys[model.made_with] = 'R0007 v1'
            return True

        model.reduce_series = fake
        a = w.add_series('S# 90', [90], 'reflectivity', quiet=False)
        b = w.add_series('S# 91', [91], 'reflectivity', quiet=False)
        assert _wait_until(qapp, lambda: a['status'] == 'reduced' and b['status'] == 'reduced', 20)
        assert a['result'] == 'R0007 v1'
        assert b['result'] == '' and b['note']
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_the_mock_session_loaded_after_a_real_file_still_simulates(qapp, recorder):
    from expgui import window as W
    w = _window(qapp)
    try:
        w.real = True                                  # as after a real file was open
        del w.models['fluorescence']                   # an experiment that failed to load: still simulated in the mock
        w.auto.setChecked(True)
        w.load_session(W.MOCK_SESSION, 'mock session')
        w.timer.stop()
        assert not w.real
        xf = [s for s in w.session if s['exp'] == 'fluorescence']
        assert xf and all(s['status'] == 'queued' for s in xf)
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_unticking_reduce_on_arrival_takes_queued_series_back_to_new(qapp, recorder):
    w = _window(qapp)
    try:
        w.real = True
        w.models['reflectivity'].running = True        # busy with something of the user's: nothing starts
        w.auto.setChecked(True)
        s = w.add_series('S# 92', [92], 'reflectivity', quiet=False)
        assert s['status'] == 'queued'
        w.auto.setChecked(False)
        assert s['status'] == 'new'
        w.auto.setChecked(True)
        assert s['status'] == 'new'                    # ticking queues nothing already listed
    finally:
        w.models['reflectivity'].running = False
        w.arrivalTimer.stop()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []
