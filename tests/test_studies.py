"""The Studies window, Tools > Studies… (lss_toolbox.studies and studyview; owner, 2026-12-08): the studies of
docs/studies and, once downloaded, those of the private repository LSS_Reader2-private. Every private clone here is
made under tmp_path."""
import os

import pytest

from lss_toolbox import studies


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _private_clone(root):
    """A clone of the private repository: the template and four studies, one without a header, one with a status
    that is none of the four, one with figures only."""
    s = root / 'studies'
    _write(s / '_template' / 'summary.md', '---\nstatus: private\n---\n# Template\n')
    _write(s / 'excess-per-run' / 'summary.md',
           '---\ntitle: Excess scatter per run\n# status: private, candidate, released or never\nstatus: Candidate\n'
           'issue: 457\nscript: tests/tools/excess_scatter.py\ncommit: 7429ac65\ndate: 2026-12-08\nreleased:\n---\n'
           '# Excess scatter per run\n\nThe excess is 0.135 % of R.\n\n![F1](F1.png)\n')
    (s / 'excess-per-run' / 'F1.png').write_bytes(b'\x89PNG not drawn here')
    _write(s / 'excess-per-run' / 'tables' / 'per_run.csv', 'run,x\nA,0.1\n')
    _write(s / 'no-header' / 'summary.md', '# A study without a header\n\nText.\n')
    _write(s / 'odd-status' / 'summary.md', '---\nstatus: publish\n---\n# Odd\n')
    (s / 'figures-only').mkdir()
    (s / 'figures-only' / 'G.png').write_bytes(b'\x89PNG')
    (s / 'not-a-study').mkdir()
    return root


def test_the_header_gives_fields_and_leaves_the_body():
    meta, body = studies.read_header('---\ntitle: "A: b"\n# a comment\nstatus: candidate\nissue:\n---\n# T\n\nx\n')
    assert meta == {'title': 'A: b', 'status': 'candidate'}             # empty values and comments left out
    assert body == '# T\n\nx\n'
    assert studies.read_header('# no header\n') == ({}, '# no header\n')
    unclosed = '---\nstatus: candidate\n# T\n'
    assert studies.read_header(unclosed) == ({}, unclosed)               # no closing line: no header


def test_the_private_studies_their_status_and_files(tmp_path):
    clone = _private_clone(tmp_path / 'LSS_Reader2-private')
    found = {s.name: s for s in studies.scan(str(clone / 'studies'), 'private')}
    assert sorted(found) == ['excess-per-run', 'figures-only', 'no-header', 'odd-status']    # no template, no empty
    s = found['excess-per-run']
    assert (s.title, s.status, s.date, s.meta['issue']) == ('Excess scatter per run', 'candidate', '2026-12-08', '457')
    assert s.body.startswith('# Excess scatter per run') and 'released' not in s.meta
    assert (s.figures, s.tables) == (['F1.png'], ['tables/per_run.csv'])
    assert s.files == ['F1.png', 'summary.md', 'tables/per_run.csv']
    assert (found['no-header'].status, found['no-header'].title) == ('private', 'A study without a header')
    odd = found['odd-status']
    assert odd.status == 'unknown' and odd.problems == [
        'status "publish" is none of private, candidate, released, never: treated as private']
    assert found['figures-only'].summary is None and found['figures-only'].title == 'figures-only'
    assert s.matches('457') and s.matches('candidate') and not s.matches('burn')


def test_where_the_private_repository_is_found(tmp_path):
    a = _private_clone(tmp_path / 'a' / 'LSS_Reader2-private')
    b = _private_clone(tmp_path / 'b' / 'lss_reader2-private')
    empty = tmp_path / 'empty'
    empty.mkdir()
    # the variable wins, given as the clone or as its studies folder
    assert studies.find_private(chosen=str(b), environ={studies.ENV: str(a)}, places=[]) == (
        str(a / 'studies'), 'from $LSS_PRIVATE_STUDIES')
    assert studies.find_private(environ={studies.ENV: str(a / 'studies')}, places=[])[0] == str(a / 'studies')
    d, why = studies.find_private(chosen=str(b), environ={studies.ENV: str(empty)}, places=[])
    assert d is None and why == '$LSS_PRIVATE_STUDIES is %s, which holds no studies folder' % empty
    # then the folder chosen, then the places looked in
    assert studies.find_private(chosen=str(b), environ={}, places=[str(a)]) == (str(b / 'studies'), 'the folder chosen')
    assert studies.find_private(environ={}, places=[str(empty), str(a)]) == (str(a / 'studies'), 'found at %s' % a)
    assert studies.find_private(chosen=str(empty), environ={}, places=[]) == (
        None, 'the folder chosen (%s) holds no studies folder any more' % empty)
    assert studies.find_private(environ={}, places=[]) == (None, 'not downloaded')


def test_clones_are_looked_for_beside_the_checkout_then_where_clones_go(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    desktop = home / 'Documents' / 'GitHub' / 'LSS_Reader2-Private'     # GitHub Desktop's place, any letter case
    desktop.mkdir(parents=True)
    (home / 'Documents' / 'GitHub' / 'Other').mkdir()
    beside = tmp_path / 'work' / 'lss_reader2-private'
    beside.mkdir(parents=True)
    monkeypatch.setattr(studies, 'ROOT', str(tmp_path / 'work' / 'LSS_Reader2'))
    assert studies.search_places(home=str(home)) == [str(beside), str(desktop)]


def test_the_public_studies_of_this_checkout():
    found = {s.name: s for s in studies.scan(studies.public_dir(), 'public')}
    assert len(found) >= 30
    s = found['real_blank_checks']
    assert s.status == 'public' and s.title.startswith('The recommender and the reader')
    assert 'F1_no_partner.png' in s.figures and s.summary.endswith('summary.md')


# ---------------------------------------------------------------- the window

def _png(path, width=1200, height=300):
    from PyQt5 import QtGui
    image = QtGui.QImage(width, height, QtGui.QImage.Format_RGB32)
    image.fill(0x3366cc)
    assert image.save(str(path))


@pytest.fixture
def no_clone_found(monkeypatch):
    """No $LSS_PRIVATE_STUDIES, and no clone beside this checkout or in the home folder."""
    monkeypatch.delenv(studies.ENV, raising=False)
    monkeypatch.setattr(studies, 'search_places', lambda home=None: [])


def test_the_window_shows_a_private_study_with_its_figure(tmp_path, qapp, recorder, no_clone_found, monkeypatch):
    from PyQt5 import QtCore, QtGui
    from PyQt5.QtTest import QTest
    from lss_toolbox import studyview
    clone = _private_clone(tmp_path / 'LSS_Reader2-private')
    _png(clone / 'studies' / 'excess-per-run' / 'F1.png')
    monkeypatch.setenv(studies.ENV, str(clone))
    said = []
    w = studyview.StudiesWindow(host=studyview.Host(chosen=lambda: None, choose=lambda p: None, notify=said.append))
    assert w.where.text() == 'Private studies: 4, in %s' % os.path.join('LSS_Reader2-private', 'studies')
    assert str(clone / 'studies') in w.where.toolTip()
    assert w.tree.topLevelItem(0).text(0) == 'Private' and w.tree.topLevelItem(1).text(0) == 'Public'
    rows = w.study_items()
    assert {r.text(0) for r in rows[:4]} == {'Excess scatter per run', 'A study without a header', 'Odd',
                                            'figures-only'}
    assert len(rows) > 30                                               # the public ones follow
    row = next(r for r in rows if r.text(0) == 'Excess scatter per run')
    w.tree.setCurrentItem(row)
    assert row.text(1) == 'candidate' and 'release tranche' in row.toolTip(1)
    assert 'The excess is 0.135 % of R.' in w.summary.toPlainText()
    assert w.meta.text() == ('Excess scatter per run\ncandidate · issue #457 · made by tests/tools/excess_scatter.py '
                             'at 7429ac65 · 2026-12-08')
    assert (w.tabs.tabText(1), w.tabs.tabText(2)) == ('Figures (1)', 'Files (3)')
    assert w.figure.image is not None and w.figure.image.width() == 1200
    # the summary's image comes from the study's folder, fitted to the pane, and again once the window is shown
    image = w.summary.loadResource(QtGui.QTextDocument.ImageResource, QtCore.QUrl('F1.png'))
    assert isinstance(image, QtGui.QImage) and 0 < image.width() <= max(200, w.summary.viewport().width() - 30)
    w.resize(1400, 900)
    w.show()
    QTest.qWait(400)                                                    # the refit waits for the resize to settle
    shown = w.summary.document().resource(QtGui.QTextDocument.ImageResource, QtCore.QUrl('F1.png'))
    assert 700 < shown.width() <= w.summary.viewport().width()
    # the filter, and the public studies left out
    w.publicBox.setChecked(False)
    w.filterEdit.setText('candidate')
    assert [r.text(0) for r in w.study_items()] == ['Excess scatter per run']
    w.filterEdit.setText('')
    assert len(w.study_items()) == 4
    assert said == [] and recorder.exceptions == []


def test_without_the_private_repository_the_window_says_how_to_get_it(qapp, recorder, no_clone_found):
    from lss_toolbox import studyview
    w = studyview.StudiesWindow(host=studyview.Host(chosen=lambda: None, choose=lambda p: None))
    assert w.where.text() == 'Private studies: not downloaded'
    from lss_core import addendum
    from views import addendumtip
    assert w.where.toolTip().startswith('The private studies are not downloaded.' + addendumtip.SEP)
    assert w.where.property('addendum') == 'studies.private-repository'      # how to get them: the entry
    assert 'Clone it beside LSS_Reader2' in addendum.cached().entries['studies.private-repository'].text
    top = w.tree.topLevelItem(0)
    assert top.text(0) == 'Private: not downloaded' and studies.REPO_NAME in addendum.cached().entries['studies.private-repository'].text \
        and top.toolTip(0).startswith('The private studies are not downloaded.' + addendumtip.SEP)
    assert w.current is not None and w.current.kind == 'public'          # a public study is shown meanwhile
    assert recorder.exceptions == []


def test_a_folder_chosen_is_checked_kept_and_read(tmp_path, qapp, recorder, no_clone_found):
    from lss_toolbox import studyview
    clone = _private_clone(tmp_path / 'my clone')
    kept = []
    w = studyview.StudiesWindow(host=studyview.Host(chosen=lambda: kept[-1] if kept else None, choose=kept.append))
    (tmp_path / 'elsewhere').mkdir()
    recorder.directory = str(tmp_path / 'elsewhere')
    w.chooseButton.click()
    assert kept == [] and 'holds no studies folder' in w.statusBar().currentMessage()
    recorder.directory = str(clone)
    w.chooseButton.click()
    assert kept == [str(clone)] and w.private_dir == str(clone / 'studies')
    assert w.where.text().startswith('Private studies: 4, in ')
    assert recorder.exceptions == []


def test_the_tools_menu_opens_it_and_the_reader_keeps_the_folder(window, recorder, tmp_path, no_clone_found):
    from lss_core import preferences
    clone = _private_clone(tmp_path / 'somewhere')
    act = window.ui.menuTools.toolActions['studies']
    assert (act.objectName(), act.text()) == ('actionStudiesWindow', 'Studies…')
    act.trigger()
    w = window.studiesWindow
    assert w is not None and w.isVisible() and w.private_dir is None
    recorder.directory = str(clone)
    w.chooseButton.click()
    assert window.prefs['private_studies_dir'] == str(clone)            # through the reader's own setPreference
    assert preferences.load()['private_studies_dir'] == str(clone)      # and in its file
    assert w.private_dir == str(clone / 'studies')
    act.trigger()
    assert window.studiesWindow is w                                     # one per main window
    assert recorder.exceptions == []


def test_a_private_studies_folder_is_kept_once_chosen(tmp_path, monkeypatch):
    from lss_core import preferences
    monkeypatch.setenv(preferences.ENV, str(tmp_path / 'p.json'))
    p = preferences.load()
    assert studies.PREF not in p
    p[studies.PREF] = str(tmp_path / 'clone')
    assert preferences.save(p) is None
    assert preferences.load()[studies.PREF] == str(tmp_path / 'clone')
