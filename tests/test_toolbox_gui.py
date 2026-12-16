"""The Tools window and menu (lss_toolbox.window, lss_toolbox.menu), tested
on their own: a bare QMainWindow stands in for the reader, so nothing here
depends on MainWindow (the reader's hook is one call, tested in
test_toolbox_reader.py). Runs go to a temporary folder.
"""
import os
import shlex
import shutil
import time

import pytest

from lss_toolbox import ROOT, catalog, runner

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _runs_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_TOOLS_DIR', str(tmp_path / 'runs'))


def _wait(qapp, cond, timeout=120.0):
    from PyQt5 import QtCore
    end = time.time() + timeout
    while not cond() and time.time() < end:
        qapp.processEvents(QtCore.QEventLoop.AllEvents, 50)
    return cond()


@pytest.fixture
def host_calls():
    return {'open': [], 'notify': []}


@pytest.fixture
def tools(qapp, recorder, host_calls):
    from lss_toolbox import window
    host = window.Host(spec_file=lambda: os.path.join(ROOT, catalog.NX), open_spec=host_calls['open'].append,
                       notify=host_calls['notify'].append)
    w = window.ToolsWindow(host=host)
    assert w.wait_parsers(120)
    yield w
    for p in w.pages.values():
        if p.proc is not None:
            p.proc.kill()
            p.proc.waitForFinished(5000)
            qapp.processEvents()
    w.close()
    window.wait_workers()
    w.deleteLater()
    qapp.processEvents()


def test_menu_on_a_bare_main_window(qapp, recorder):
    from PyQt5 import QtWidgets
    from lss_toolbox import menu
    mw = QtWidgets.QMainWindow()
    mw.menuBar().addMenu('File')
    mw.menuBar().addMenu('&Help')
    m = menu.install(mw)
    titles = [a.text() for a in mw.menuBar().actions()]
    assert titles == ['File', 'Tools', '&Help']
    assert set(m.toolActions) == {'all', 'studies'} | {t.id for t in catalog.TOOLS}     # studies: test_studies.py
    subs = [a.menu().title() for a in m.actions() if a.menu()]
    assert subs == [name for cat, name in catalog.CATEGORIES if catalog.in_category(cat)]
    m.toolActions['pinhole_beam_profile'].trigger()
    w = mw.toolsWindow
    assert w is not None and w.stack.currentWidget() is w.pages['pinhole_beam_profile']
    m.toolActions['all'].trigger()
    assert w.stack.currentWidget() is w.overview and 'Burn tests' in w.overview.toPlainText()
    assert mw.toolsWindow is w                  # one window, kept
    m.toolActions['studies'].trigger()          # a bare main window has no setPreference: the file keeps the folder
    from lss_toolbox import studyview
    assert mw.studiesWindow is not None and mw.studiesWindow.host.choose is studyview._choose_into_file
    w.wait_parsers(120)
    w.close()
    mw.close()
    from lss_toolbox import window
    window.wait_workers()
    assert recorder.exceptions == []


def _one_of_each_kind():
    """One tool of each kind a page shows (committed figures only, a plain form, variations, a subcommand) and the
    one with the most variations: the quick suite's corners (#439 point 5)."""
    picks = {}
    for t in catalog.TOOLS:
        kind = 'figures' if not t.runnable else 'subcommand' if t.subcommand else 'variations' if t.variations \
            else 'plain'
        picks.setdefault(kind, t)
    picks['most'] = max(catalog.TOOLS, key=lambda t: len(t.variations))
    return list({t.id: t for t in picks.values()}.values())


def test_a_page_of_each_kind_builds_from_its_script(tools, recorder):
    """Each page's form is the script's parser; each variation changes the command as the catalogue says. One
    page of each kind here; every page in the nightly test below (#439: 114 pages took 14 s on CI)."""
    for t in _one_of_each_kind():
        _check_page(tools, t)
    assert recorder.exceptions == []


@pytest.mark.slow
def test_every_page_builds_from_its_script(tools, recorder):
    """Each page's form is the script's parser; each variation changes the
    command as the catalogue says."""
    for t in catalog.TOOLS:
        _check_page(tools, t)
    assert recorder.exceptions == []


def _check_page(tools, t):
    from lss_toolbox import render, window
    p = tools.show_item(t.id)
    if not t.runnable:
        assert not p.settingsBox.isVisibleTo(p) and p.fileList.count() > 0      # committed figures shown
        return
    spec = runner.effective(window.cached_parser(t.script), t.subcommand)
    assert len(p.fields) == len(spec.get('actions', [])), t.id
    # a package's module (fitstudies/, #648) runs as 'python -m <module>', a plain script by its path (#691)
    from lss_toolbox import module_of
    mod = module_of(t.script)
    assert p.commandEdit.text().startswith('python -m %s' % mod if mod else 'python %s' % t.script), t.id
    for i, v in enumerate(t.variations, start=1):
        p.variationCombo.setCurrentIndex(i)
        cmd = p.commandEdit.text()
        for key, value in v.args.items():
            if value is True:
                assert ' %s' % key in cmd, (t.id, v.label, key)
            elif isinstance(value, str) and value and runner.OUT not in value and key.startswith('-'):
                a = runner.action_for(spec, key)
                if value != runner.default_text(a):
                    assert (' %s %s' % (key, value.split()[0]) in cmd or ' %s %r' % (key, value) in cmd
                            or ' %s=%s' % (key, value) in cmd), \
                        (t.id, v.label, cmd)
    p.variationCombo.setCurrentIndex(0)
    assert p.at_defaults(), t.id
    expected = render.command(t).replace("'{out}'", '').replace('{out}', '')
    assert p.commandEdit.text().split()[:2] == expected.split()[:2]


def test_the_documented_controls_are_the_window_s(tools, recorder):
    """docs/TOOLS.md lists the Tools window's controls from texts.CONTROLS;
    each is a control of the window or of a page, with that tooltip."""
    from lss_toolbox import texts
    p = tools.show_item('pinhole_figures')
    for name, label, tip in texts.CONTROLS:
        w = getattr(p, name, None) or getattr(tools, name, None)
        assert w is not None, name
        if name in texts.KEYS:                   # the long words are the entry's; the pointer names it
            assert w.property('addendum') == texts.KEYS[name], name
        if name != 'needLabel':                  # its short text is the item's own case (sources.TIPS)
            assert w.toolTip().startswith(tip), name
    from lss_toolbox import sources
    from lss_core import addendum
    from views import addendumtip
    assert p.needLabel.toolTip().startswith(sources.TIPS[p.need()] + addendumtip.SEP)
    data = addendum.cached().entries[texts.KEYS['needLabel']].text
    assert 'five cases' in data and len(sources.TIPS) == 5 and 'NX school' in data and 'private' in data
    assert recorder.exceptions == []


def test_a_text_tool_runs_from_its_page(tools, qapp, recorder, host_calls, tmp_path):
    p = tools.show_item('foil_fit_from_joins')
    p.variationCombo.setCurrentIndex([v.label for v in p.item.variations].index('Strict cuts') + 1)
    assert '--monc-tol 0.01 --chi2-max 5 --floor 0' in p.commandEdit.text()
    assert not p.repoCheck.isEnabled()                 # no committed products
    p.run()
    assert _wait(qapp, lambda: p.proc is None, 60)
    assert '337 with Monc/Monp unchanged' in p.log.toPlainText()
    run_dir = runner.past_runs('foil_fit_from_joins')[0]
    assert runner.read_record(run_dir)['exit_code'] == 0
    assert p.runCombo.currentData() == run_dir
    assert [p.fileList.item(i).text() for i in range(p.fileList.count())] == [runner.STDOUT]
    assert 'Foil thicknesses' in host_calls['notify'][-1]
    assert recorder.exceptions == []


def test_compare_with_the_committed_figures(tools, qapp, recorder):
    """A run folder holding one committed figure changed in a few pixels and
    one unchanged: the page finds which is which, and where."""
    from PyQt5 import QtGui
    item = catalog.get('gid_stray_light')
    run = runner.new_run_dir(item.id)
    committed = runner.product_files(item, 'committed')
    shutil.copy(committed['bands_11_12.png'], os.path.join(run, 'bands_11_12.png'))
    img = QtGui.QImage(committed['frames_11_12.png'])
    for x in range(10, 14):
        img.setPixel(x, 20, 0xFF00FF)
    img.save(os.path.join(run, 'frames_11_12.png'))
    shutil.copy(committed['bands_11_12.png'], os.path.join(run, 'extra.png'))
    p = tools.show_item(item.id)
    p.refresh_runs(select=run)
    assert p.compareCombo.currentData() == 'committed'
    got = p.compare_all()
    assert got['same'] == ['bands_11_12.png'] and got['differ'] == ['frames_11_12.png'] and got['new'] == ['extra.png']
    assert '1 same, 1 differ, 1 new' in p.compareSummary.text()
    rows = [p.fileList.item(i).text() for i in range(p.fileList.count())]
    assert '= bands_11_12.png' in rows and '≠ frames_11_12.png' in rows and '+ extra.png' in rows
    p.fileList.setCurrentRow(rows.index('≠ frames_11_12.png'))
    p.diffCheck.setChecked(True)
    assert p.viewB.image is not None and 'differ' in p.viewB.label.toolTip()
    assert recorder.exceptions == []


@pytest.mark.release      # rule 11 (2026-11-27): committed figures are regenerated before a release, not per commit
@pytest.mark.parametrize('item_id', ['burn_figures'])
def test_a_figure_tool_reproduces_its_committed_figures(tools, qapp, recorder, item_id):
    """Run with the defaults, compare: the burn-trend figures come out the
    same, pixel for pixel, as the committed ones (measured 2026-11-23)."""
    p = tools.show_item(item_id)
    assert p.at_defaults() and p.repoCheck.isEnabled()
    p.run()
    assert _wait(qapp, lambda: p.proc is None, 180)
    assert runner.read_record(runner.past_runs(item_id)[0])['exit_code'] == 0
    got = p.compare_all()
    assert got['differ'] == [] and len(got['same']) == 4, p.compareSummary.text()     # how much, if not
    p.variationCombo.setCurrentIndex(1)
    assert not p.repoCheck.isEnabled()                # committed products are the defaults' products
    assert recorder.exceptions == []


def test_a_synthetic_data_set_opens_in_the_host(tools, qapp, recorder, host_calls):
    p = tools.show_item('synthetic_dataset')
    assert p.runButton.text() == 'Make and open'
    p.variationCombo.setCurrentIndex([v.label for v in p.item.variations].index('Burn series') + 1)
    assert '--kind burn' in p.commandEdit.text()
    p.run()
    assert _wait(qapp, lambda: p.proc is None, 60)
    assert len(host_calls['open']) == 1 and os.path.isfile(host_calls['open'][0])
    assert p.openSpecButton.isEnabled()
    p.openSpecButton.click()
    assert host_calls['open'][1] == host_calls['open'][0]
    assert recorder.exceptions == []


def test_a_demonstrator_window_starts_and_stops(tools, qapp, recorder):
    p = tools.show_item('patch_demo_burn')
    assert p.runButton.text() == 'Open window' and not p.resultsBox.isVisible()
    p.variationCombo.setCurrentIndex(1)
    assert p.commandEdit.text() == 'python tests/tools/patch_demo.py --mode burn --set change=fade'
    p.run()
    assert _wait(qapp, lambda: p.proc is not None and p.proc.state() == p.proc.Running, 30)
    p.stop()
    assert _wait(qapp, lambda: p.proc is None, 30)
    assert 'Finished' in p.log.toPlainText()
    assert recorder.exceptions == []


def test_the_open_spec_file_fills_the_spec_option(tools, recorder):
    """The SPEC file open in the reader is one of the data choices (#384; it was the Open file button)."""
    p = tools.show_item('gid_stray_light')
    assert 'reader' in p.choiceButtons and not p.specButton.isVisibleTo(p)
    p.fields['--spec'].setText('')
    p.choiceButtons['reader'].click()
    assert p.fields['--spec'].text().endswith(catalog.NX)
    assert p.choiceButtons['reader'].isChecked() and 'open in the reader' in p.sourceLabel.text()
    p = tools.show_item('monitor_ratio')
    p.freeEdit.setText('')
    p.choiceButtons['reader'].click()
    # the free field quotes a path with a space in it (shlex); compare the path, not the text
    assert shlex.split(p.freeEdit.text())[0].endswith(catalog.NX)
    assert recorder.exceptions == []


def test_the_data_source_row(tools, qapp, recorder, tmp_path):
    """#384: every page says what data it reads (lss_toolbox.sources); a page that takes a SPEC file offers the
    shipped sample (the default), a SPEC file, an archive folder where it takes several, and the reader's file.
    A choice that cannot be used says why and stops Run."""
    from lss_toolbox import sources
    p = tools.show_item('pinhole_figures')
    n = sources.need(p.item, p.spec)
    assert sources.LABELS[n] in p.needLabel.text()
    if n in (sources.NONE, sources.SAMPLE):
        assert 'nothing to choose' in p.needLabel.text() and not p.sourceButtons.isVisibleTo(p)
    p = tools.show_item('gid_stray_light')
    offered = sources.choices(p.item, p.spec)
    assert list(p.choiceButtons)[:len(offered)] == list(offered) and offered[0] == sources.SAMPLE_CHOICE
    assert p.choiceButtons[sources.SAMPLE_CHOICE].isChecked() and 'shipped sample' in p.sourceLabel.text()
    assert p.choiceButtons[sources.SAMPLE_CHOICE].text() == sources.CHOICE_LABELS[sources.SAMPLE_CHOICE]
    # a file that is not a SPEC file: its sentence, and Run does nothing
    bad = tmp_path / 'notes.txt'
    bad.write_text('not a spec file')
    assert not p.choose_source(sources.FILES, [str(bad)])
    assert 'not a SPEC file' in p.sourceLabel.text() and p.source_error
    p.run()
    assert p.proc is None and 'Not run: ' in p.log.toPlainText()
    # a good SPEC file is used, and outlives a change of settings
    spec = os.path.join(ROOT, catalog.NX)
    assert p.choose_source(sources.FILES, [spec])
    assert p.source_error is None and p.fields['--spec'].text() == spec
    if p.item.variations:
        p.variationCombo.setCurrentIndex(1)
        assert p.fields['--spec'].text() == spec
        p.variationCombo.setCurrentIndex(0)
    # the shipped sample again: the field back to its default
    p.choiceButtons[sources.SAMPLE_CHOICE].click()
    assert p.choiceButtons[sources.SAMPLE_CHOICE].isChecked() and p.at_defaults()
    # an archive folder, on an item that takes several files
    many = [t for t in catalog.TOOLS if t.runnable and sources.FOLDER in sources.choices(t, tools.page(t.id).spec)]
    if many:
        q = tools.show_item(many[0].id)
        empty = tmp_path / 'empty'
        empty.mkdir()
        assert not q.choose_source(sources.FOLDER, [str(empty)])
        assert 'No SPEC file below' in q.sourceLabel.text() or q.item.takes_folders
        arch = tmp_path / 'archive' / 'run1'
        arch.mkdir(parents=True)
        shutil.copy(spec, str(arch / 'a_spec'))
        assert q.choose_source(sources.FOLDER, [str(tmp_path / 'archive')])
        assert 'every SPEC file below' in q.sourceLabel.text()
    # an item with no shipped default (the owner's own Pilatus 1M archive) says so before Run
    r = tools.show_item('pilatus1m_reflection') if 'pilatus1m_reflection' in tools.items else None
    if r is not None:
        assert sources.SAMPLE_CHOICE not in r.choiceButtons and 'No shipped default' in r.sourceLabel.text()
    assert recorder.exceptions == []


def test_run_time_and_quick_look(tools, qapp, recorder):
    """#384: the time a run takes is shown before Run, and a quick-look variation is offered on a long item."""
    from lss_toolbox import window
    assert window.duration(30) == 'about 30 s' and window.duration(274) == 'about 5 min'
    assert window.duration(5400) == 'about 1.5 h' and window.clock(83) == '1:23'
    long = [t for t in catalog.TOOLS if t.runnable and (t.seconds or 0) >= 60 and window.quick_variation(t)]
    assert long
    p = tools.show_item(long[0].id)
    assert p.timeLabel.text() == window.duration(long[0].seconds)
    assert p.quickButton.isVisibleTo(p)
    p.quickButton.click()
    assert p.variationCombo.currentIndex() == window.quick_variation(long[0])
    assert p.timeLabel.text() == 'a quick look' and not p.quickButton.isVisibleTo(p)
    p.variationCombo.setCurrentIndex(0)
    assert recorder.exceptions == []


def test_the_developer_controls_hide(tools, qapp, recorder):
    """#384: the comparison bar, the committed products' status and Replace are the developer's; the toggle hides
    them on every page (the packaged build never shows them)."""
    p = tools.show_item('gui_map')
    assert tools.developerCheck.isChecked() and p.compareCombo.isVisibleTo(p) and p.repoCheck.isVisibleTo(p)
    tools.developerCheck.setChecked(False)
    for w in (p.repoCheck, p.statusLabel, p.compareCombo, p.diffCheck, p.compareAllButton):
        assert not w.isVisibleTo(p)
    q = tools.show_item('pinhole_figures')
    assert not q.compareCombo.isVisibleTo(q) and q.runCombo.isVisibleTo(q)
    tools.developerCheck.setChecked(True)
    assert p.compareCombo.isVisibleTo(p) and q.compareCombo.isVisibleTo(q)
    assert recorder.exceptions == []


def test_the_packaged_page_is_simpler(qapp, recorder, monkeypatch):
    from lss_toolbox import window
    monkeypatch.setattr(window, 'packaged', lambda: True)
    w = window.ToolsWindow()
    assert not w.developerCheck.isVisibleTo(w)
    p = w.show_item('pinhole_figures') if 'pinhole_figures' in w.items else w.show_item(next(iter(w.items)))
    for c in (p.repoCheck, p.statusLabel, p.compareCombo, p.diffCheck, p.compareAllButton):
        assert not c.isVisibleTo(p)
    w.close()
    window.wait_workers()
    assert recorder.exceptions == []


def test_staleness_is_shown(tools, qapp, recorder):
    p = tools.show_item('gui_map')
    assert _wait(qapp, lambda: 'Checking' not in p.statusLabel.text(), 60)
    assert 'Committed products' in p.statusLabel.text()
    assert 'Depends on' in p.statusLabel.toolTip()
    assert recorder.exceptions == []


def test_without_the_repository_nothing_runs(qapp, recorder, monkeypatch):
    from lss_toolbox import window
    from views import addendumtip
    monkeypatch.setattr(window, 'available', lambda: (False, 'no tools here'))
    w = window.ToolsWindow()
    p = w.show_item('pinhole_figures')
    assert not p.runButton.isEnabled() and p.runButton.toolTip().startswith('no tools here' + addendumtip.SEP)
    assert p.runButton.property('addendum') == 'tools.window-run'
    assert w.statusBar().currentMessage() == 'no tools here'
    for t in catalog.TOOLS:                 # every page opens without its parser (as in a packaged build)
        w.show_item(t.id)
        qapp.processEvents()
    w.close()
    window.wait_workers()
    assert recorder.exceptions == []
