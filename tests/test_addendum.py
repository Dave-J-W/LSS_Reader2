"""The Addendum in the reader: the window, F1, Help › Addendum…, and (Task 3) coverage and the baseline (the spec:
docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md)."""
import pytest
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication, QPushButton

from lss_core import addendum as A
from views import addendumf1, addendumtip, addendumwindow

BOOK = A.parse('''## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

<a id="t.one"></a>
### One
<!-- key: t.one; controls: oneButton -->
*Test › here*

The first. See [Two](#t.two).

<a id="t.two"></a>
### Two
<!-- key: t.two; controls: twoButton -->

The second, about calibration.
''')


@pytest.fixture
def book(monkeypatch):
    monkeypatch.setattr(A, 'cached', lambda: BOOK)
    monkeypatch.setattr(addendumwindow, '_win', None)
    return BOOK


@pytest.fixture
def f1(qapp):
    """The F1 filter, installed for one test and removed after it."""
    f = addendumf1.install(qapp)
    try:
        yield f
    finally:
        addendumf1.uninstall(qapp)


def test_tip_sets_the_short_text_the_pointer_and_the_key(qapp, book, recorder):
    b = QPushButton('One')
    addendumtip.tip(b, 'Does the first thing.', 't.one')
    assert b.toolTip().startswith('Does the first thing.' + addendumtip.SEP)
    assert "'One'" in b.toolTip() and b.property('addendum') == 't.one'
    assert addendumtip.short_part(b.toolTip(), True) == 'Does the first thing.'
    addendumtip.tip(b, 'Short.', 't.one', more='See One.')
    assert b.toolTip() == 'Short.' + addendumtip.SEP + 'See One.'
    assert recorder.exceptions == []


def test_tip_with_an_unknown_key_raises_in_tests_and_keeps_the_short_text_otherwise(qapp, book, recorder, monkeypatch):
    b = QPushButton('X')
    with pytest.raises(KeyError):
        addendumtip.tip(b, 'Short.', 'no.such')                          # under pytest: the spec says it raises
    monkeypatch.delenv('PYTEST_CURRENT_TEST', raising=False)
    addendumtip.tip(b, 'Short.', 'no.such')
    assert b.toolTip() == 'Short.' and b.property('addendum') == 'no.such'   # the coverage test reports the key
    assert recorder.exceptions == []


def test_the_action_tip_is_one_constant():
    assert addendumtip.ACTION_TIP == ('The explanations behind the tooltips, with the glossary; F1 over a control '
                                      'opens its entry.')


def test_the_window_lists_sections_shows_entries_follows_links_and_searches(qapp, book, recorder):
    w = addendumwindow.open_addendum('t.one')
    assert w.isVisible() and w.objectName() == 'addendumWindow'
    assert 'The first.' in w.text.toPlainText()
    w._link(QUrl('#t.two'))
    assert 'The second' in w.text.toPlainText()
    w.search.setText('calibration')
    shown = [w.tree.topLevelItem(i) for i in range(w.tree.topLevelItemCount())
             if not w.tree.topLevelItem(i).isHidden()]
    kids = [s.child(j).text(0) for s in shown for j in range(s.childCount()) if not s.child(j).isHidden()]
    assert kids == ['Two']
    assert addendumwindow.open_addendum() is w                        # one window per application
    w.close()
    assert recorder.exceptions == []


def test_a_section_page_links_its_manual_chapters(qapp, book, recorder):
    w = addendumwindow.open_addendum()
    w.show_section(9)
    assert '08_fluorescence.md' in w.text.toPlainText() or '08_fluorescence.md' in w.text.toMarkdown()
    w.close()
    assert recorder.exceptions == []


def test_f1_opens_the_entry_of_the_control_or_its_parent(qapp, book, recorder, monkeypatch, f1):
    opened = []
    monkeypatch.setattr(addendumwindow, 'open_addendum', lambda key=None: opened.append(key))
    assert addendumf1.install(qapp) is f1                              # idempotent
    b = QPushButton('One')
    addendumtip.tip(b, 'Does the first thing.', 't.one')
    plain = QPushButton('Plain')
    b.show()
    plain.show()
    under = {'w': b}                                                   # the widget under the mouse, whatever the cursor
    monkeypatch.setattr(QApplication, 'widgetAt', staticmethod(lambda pos: under['w']))
    QTest.keyClick(b, Qt.Key_F1)
    under['w'] = None
    QTest.keyClick(plain, Qt.Key_F1)
    assert opened[0] == 't.one' and opened[-1] is None
    assert addendumf1.key_for(None) is None
    assert recorder.exceptions == []


def test_help_addendum_in_both_windows(window, qapp, recorder, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(addendumwindow, 'open_addendum', lambda key=None: opened.append(key))
    acts = window.ui.menuHelp.actions()
    i = acts.index(window.ui.actionDocumentation)
    assert acts[i + 1].objectName() == 'actionAddendum'
    assert acts[i + 1].toolTip() == addendumtip.ACTION_TIP
    acts[i + 1].trigger()
    from expgui.window import ExperimentWindow
    e = ExperimentWindow(None, None, 'experiment', str(tmp_path))
    a = e.findChild(QAction, 'expAddendumAction')
    assert a.toolTip() == addendumtip.ACTION_TIP
    a.trigger()
    assert opened == [None, None]
    assert recorder.exceptions == []
