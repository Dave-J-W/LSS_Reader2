"""The experiment-layout prototype (owner, 2026-12-01: "Propose a plan for making the data reduction workflow
customized to each experiment type ... two designs hierarchies ... I want to see and try both"; plan:
docs/gui/experiment_layout.md). One table (expgui/layout.py) fills both hierarchies; the scan identification
routes each series to its experiment; nothing of today's main tabs is left without a home."""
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
    assert set(L.CELLS) == {(e, s) for e in L.EXP_IDS for s in L.STAGE_IDS}       # 6 experiments x 4 stages
    for key, cell in L.CELLS.items():
        assert cell['figures'], key
        for kind, caption in cell['figures']:
            assert kind in expfigures.DRAW and caption, (key, kind)
        assert cell['groups'] and all(items and all(was for _c, was in items) for _t, items in cell['groups']), key
        assert bool(cell.get('history')) == (key[1] == 'compare'), key                # every Compare: its history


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
        assert main == ['Session'] + [s[1] for s in L.STAGES]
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


def test_reduce_on_arrival_reaches_reduced_and_no_page_keeps_a_history(qapp, recorder):
    w = _window(qapp)
    try:
        assert w.pages[('gid', 'compare')].history is None   # GID's Compare is functional (#399 part 3)
        # GISAXS's Compare is functional too (#399 part 5): no experiment has a mock Compare page, so none keeps the
        # simulated history, and the pipeline itself is checked on its sessions' statuses
        assert all(p.history is None for p in w.pages.values())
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
