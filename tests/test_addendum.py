"""The Addendum in the reader: the window, F1, Help › Addendum…, and (Task 3) coverage and the baseline (the spec:
docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md)."""
import pytest
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAction, QApplication, QDialog, QLabel, QMenu, QPushButton, QWidget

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
    parent = QWidget()
    addendumtip.tip(parent, 'Does the second thing.', 't.two')
    child = QLabel('child', parent)                                    # no property of its own
    for w in (b, plain, parent, child):
        w.show()
    under = {'w': b}                                                   # the widget under the mouse, whatever the cursor
    monkeypatch.setattr(QApplication, 'widgetAt', staticmethod(lambda pos: under['w']))
    QTest.keyClick(b, Qt.Key_F1)                                       # the hovered control
    under['w'] = child
    QTest.keyClick(plain, Qt.Key_F1)                                   # hovered child: the parent's key
    under['w'] = None
    QTest.keyClick(child, Qt.Key_F1)                                   # nothing hovered: the focus receiver's parent
    QTest.keyClick(plain, Qt.Key_F1)                                   # no key anywhere: the top
    QTest.keyClick(b, Qt.Key_F2)                                       # other keys pass through
    QTest.keyClick(b, Qt.Key_F1, Qt.ShiftModifier)
    QTest.keyRelease(b, Qt.Key_Shift)     # let go: Qt keeps a QTest event's modifier for the tests after this one
    assert opened == ['t.one', 't.two', 't.two', None]
    assert addendumf1.key_for(None) is None
    assert recorder.exceptions == []


def test_f1_never_lets_an_exception_escape(qapp, book, recorder, monkeypatch, f1):
    def boom(key=None):
        raise RuntimeError('no addendum.md')
    monkeypatch.setattr(addendumwindow, 'open_addendum', boom)
    monkeypatch.setattr(QApplication, 'widgetAt', staticmethod(lambda pos: None))
    b = QPushButton('One')
    b.show()
    QTest.keyClick(b, Qt.Key_F1)
    assert recorder.exceptions == []


def test_f1_over_an_open_menu_uses_the_highlighted_action(qapp, book, recorder, monkeypatch, f1):
    opened = []
    monkeypatch.setattr(addendumwindow, 'open_addendum', lambda key=None: opened.append(key))
    monkeypatch.setattr(QApplication, 'widgetAt', staticmethod(lambda pos: None))
    menu = QMenu()
    act = menu.addAction('Item')
    addendumtip.tip(act, 'Does the first thing.', 't.one')
    other = menu.addAction('Other')
    menu.show()
    menu.setActiveAction(act)
    QTest.keyClick(menu, Qt.Key_F1)
    menu.setActiveAction(other)
    QTest.keyClick(menu, Qt.Key_F1)
    menu.hide()
    assert opened == ['t.one', None]
    assert recorder.exceptions == []


def test_the_window_opens_as_a_child_of_a_modal_dialog_and_leaves_it_afterwards(qapp, book, recorder, monkeypatch):
    d = QDialog()
    d.setModal(True)
    d.show()
    monkeypatch.setattr(QApplication, 'activeModalWidget', staticmethod(lambda: d))
    w = addendumwindow.open_addendum('t.one')
    assert w.parentWidget() is d and w.isWindow() and w.isVisible()
    monkeypatch.setattr(QApplication, 'activeModalWidget', staticmethod(lambda: None))
    assert addendumwindow.open_addendum() is w and w.parentWidget() is None and w.isVisible()
    w.close()
    d.close()
    assert recorder.exceptions == []


def test_showing_an_entry_clears_a_search_that_hides_it_and_a_bad_link_is_logged(qapp, book, recorder, caplog):
    w = addendumwindow.open_addendum('t.two')
    w.search.setText('calibration')                                   # shows Two only
    w.show_entry('t.one')                                              # hidden by the search: the filter is cleared
    assert w.search.text() == '' and not w._items['t.one'].isHidden()
    assert w.tree.currentItem() is w._items['t.one'] and 'The first.' in w.text.toPlainText()
    with caplog.at_level('WARNING'):
        w._link(QUrl('#no.such'))
    assert 'no.such' in caplog.text
    w.close()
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


# ---- Task 3: coverage, the baseline of long tooltips (it only shrinks), the manual's links ----
import json
import os
import re

from views.addendumtip import short_part

BASELINE = os.path.join(os.path.dirname(__file__), 'addendum_long_tooltips.json')
SKIPPED = []            # windows collect() could not build offscreen without data, by name (filled by every collect)
BUILT = []              # and the ones it did build
DOCSTRING_TIPS = ('toolsTitleLabel', 'toolsWhatLabel', 'toolsFactsLabel')   # a Tools page's title, summary and facts:
#   their tooltip is the chosen script's own docstring (a readout of the script), not text written for the control
# Tooltips that are readouts of data, not text written for the control (#719, M11: "a varying part stays in the short
# text"): (window, where, objectName): why. They are still collected, so their keys are checked, but _long leaves
# them out. A Tools form field has no name; it is exempt by its key and its fixed last line (_is_form_field).
READOUTS = {
    ('Tools window', 'items', 'toolsTree'):
        "each item's tooltip is the catalogue item's own 'demonstrates' text (lss_toolbox/catalog.py): a readout of "
        "the catalogue",
    ('Tools window', 'items', 'toolsVariationCombo'):
        "each item is a variation's label and the doc it points to (the 'shows' and 'source' of the catalogue's "
        "variations): a readout of the catalogue",
    ('Studies window', '', 'studiesWhereLabel'):
        "M11: a varying part stays in the short text (the private repository's place and how it was found)",
    ('Studies window', '', 'studiesMetaLabel'):
        "M11: a varying part stays in the short text (the study's status words, its folder and its problems)",
    ('Tools window', '', 'toolsStatusLabel'):
        "M11: a varying part stays in the short text (Tools' staleness details grow with real runs)",
}
# A user's own preset (one saved by the user) carries its own note as its item tooltip: user data, like a readout. The
# collect builds no user preset, so no row names one; a row that showed up would be a READOUTS row to add.


def _dump():
    """tests/tools/dump_tooltips.py as a module, without putting tests/tools on sys.path (its import has no side
    effects: it changes the working directory, the path and the environment only in _setup(), from main())."""
    import importlib.util
    path = os.path.join(os.path.dirname(__file__), 'tools', 'dump_tooltips.py')
    spec = importlib.util.spec_from_file_location('dump_tooltips', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _stable_label(w, D):
    """A label that does not change from run to run: empty when the control has an objectName (the key is then the
    name); else its fixed text. Never a QLineEdit's or QComboBox's current text, a spin box's value or a text box's
    contents: the placeholder or accessible name, else the class name."""
    from PyQt5.QtWidgets import QAbstractSpinBox, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit
    if w.objectName():
        return ''
    if isinstance(w, (QLineEdit, QComboBox, QAbstractSpinBox, QTextEdit, QPlainTextEdit)):
        return (getattr(w, 'placeholderText', lambda: '')() or w.accessibleName() or type(w).__name__)
    return D._label(w) or type(w).__name__


def _indexes(model, parent=None):
    """Every index of an item model, children of a tree's rows too (none for a model of None)."""
    from PyQt5.QtCore import QAbstractListModel, QAbstractTableModel, QModelIndex
    if model is None:
        return
    parent = parent if parent is not None else QModelIndex()
    # list and table models keep hasChildren private (and a list model columnCount too): neither has child rows
    flat = isinstance(model, (QAbstractListModel, QAbstractTableModel))
    for r in range(model.rowCount(parent)):
        for c in range(1 if isinstance(model, QAbstractListModel) else model.columnCount(parent)):
            index = model.index(r, c, parent)
            yield index
            if c == 0 and not flat and model.hasChildren(index):
                yield from _indexes(model, index)


def _shows_anothers_items(view):
    """True for a view that only shows the items of another control: a tree's header view (the tree's own model) and
    the popup list of a combo box (the combo's own model), both listed once with the control that owns them."""
    from PyQt5.QtWidgets import QComboBox, QHeaderView
    if isinstance(view, QHeaderView):
        return True
    p = view.parentWidget()
    while p is not None:
        if isinstance(p, QComboBox):
            return True
        p = p.parentWidget()
    return False


EARLIER_TASKS_WAIT_S = 60.0      # how long the collector waits for tasks that earlier tests started to end


def settle_earlier_tasks(window, qapp, timeout=EARLIER_TASKS_WAIT_S):
    """Wait for the tasks earlier tests in this worker started on threads (a fit, a count: lss_core.progress
    BackgroundTasks, tracked for the status bar) to end, then let the status bar's busy bar hide. Under many workers
    such a task can still run when this test builds its window; the busy bar then shows it, and its tooltip, a live
    readout of several sentences, was read as a control's (gidder, 2026-12-21: 'statusProgressBar', 'statusProgressLabel'
    and 'statusProgressWidget' "not in the baseline" on main 4f2e6eeb with -n 16, never alone). Fails, naming the
    tasks, if any still runs after ``timeout`` s: that one never finishes, and the test that started it is the fault."""
    import time
    from lss_core import progress as progressmod
    end = time.monotonic() + timeout
    while progressmod.tracked() and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.05)
    left = progressmod.tracked()
    assert not left, 'tasks of earlier tests still running after %g s: %s' % (timeout, [p.snapshot().label for p in left])
    window.statusProgress.refresh()
    assert not window.statusProgress.isShowing()


def collect(window, qapp, tmp_path, names=None):
    """Every control's (window, where, objectName, label, tooltip, key), as tests/tools/dump_tooltips.py lists them:
    the main window, the dialogs and panels built from it that need no data, the Experiment layout window and the
    menus' QActions. ``names`` (a set), if given, receives every objectName seen, with or without a tooltip. The
    windows that could not be built are named in SKIPPED, the built ones in BUILT. The window is read at rest: tasks
    that earlier tests started are waited for first (``settle_earlier_tasks``)."""
    from PyQt5.QtWidgets import QAbstractItemView, QAction, QComboBox, QTabWidget, QWidget
    from views.addendumtip import SEP
    import sweep
    settle_earlier_tasks(window, qapp)
    D = _dump()
    out = []
    book = A.cached()
    pointers = {A.pointer(e, book): e.key for e in book.entries.values()}
    SKIPPED.clear()
    BUILT.clear()

    def add(top, title):
        for w in [top] + top.findChildren(QWidget):
            if names is not None and w.objectName():
                names.add(w.objectName())
            tip = w.toolTip()
            if tip and w.objectName() not in DOCSTRING_TIPS:
                k = w.property('addendum')
                where = re.sub(r' \(\d+\)', '', D._where(w, top))      # 'Figures (5)': the count is data
                out.append((title, where, w.objectName(), _stable_label(w, D), tip, str(k) if k else None))
        for a in top.findChildren(QAction):
            if names is not None and a.objectName():
                names.add(a.objectName())
            if a.toolTip() and a.toolTip().replace('&', '') != a.text().replace('&', ''):
                k = a.property('addendum')
                out.append((title, 'menus', a.objectName(), '' if a.objectName() else a.text().replace('&', ''),
                            a.toolTip(), str(k) if k else None))
        # a tab's tooltip is not its page's: one row per tab of every QTabWidget, its key read from the page's property
        for tabs in top.findChildren(QTabWidget) + ([top] if isinstance(top, QTabWidget) else []):
            for i in range(tabs.count()):
                tip = tabs.tabToolTip(i)
                if tip:
                    k = tabs.widget(i).property('addendum')
                    out.append((title, 'tabs', tabs.objectName(), tabs.tabText(i).replace('&', ''), tip,
                                str(k) if k else None))
        # an item of a list, tree, table or combo box has no property to hold a key: its tooltip carries the pointer
        # (views.addendumtip.text), so the key is the entry whose pointer ends it (#719)
        for view in top.findChildren(QAbstractItemView) + top.findChildren(QComboBox):
            if _shows_anothers_items(view):
                continue
            model = view.model()
            if model is not None and not isinstance(view, QComboBox):     # a column's or row's header tooltip too
                for orient, count in ((Qt.Horizontal, model.columnCount), (Qt.Vertical, model.rowCount)):
                    try:
                        n = count()
                    except TypeError:                   # a list model keeps columnCount private: no columns to name
                        continue
                    for s in range(n):
                        tip = model.headerData(s, orient, Qt.ToolTipRole)
                        if tip:
                            tip = str(tip)
                            k = next((key for p, key in pointers.items() if tip.endswith(SEP + p)), None)
                            out.append((title, 'headers', view.objectName(),
                                        str(model.headerData(s, orient, Qt.DisplayRole) or ''), tip, k))
            for index in _indexes(model):
                tip = index.data(Qt.ToolTipRole)
                if tip:
                    tip = str(tip)
                    k = next((key for p, key in pointers.items() if tip.endswith(SEP + p)), None)
                    out.append((title, 'items', view.objectName(), str(index.data(Qt.DisplayRole) or ''), tip, k))

    def built(title, make, free=True):
        """Build one window in its own try/except, list it, free it. None from make, or an exception: skipped."""
        try:
            d = make()
        except Exception:
            d = None
        if d is None:
            SKIPPED.append(title)
            return
        BUILT.append(title)
        add(d, title)
        if free:
            sweep.dispose(d, qapp)

    # the per-element sub-tabs (Elements, Element checks, Compare presets) are made only with the preference on and a
    # several-element file; made here as the window itself makes them, then hidden again as it hides them
    saved = (window.prefs.get('mca_elements', False), getattr(window, 'mcaElementsMulti', False))
    try:
        window.prefs['mca_elements'] = True
        window.mcaElementsMulti = True
        window.updateMcaElementsTab()
        BUILT.append('MCA per-element sub-tabs')
    except Exception:
        SKIPPED.append('MCA per-element sub-tabs')
    add(window, 'Main window')
    window.prefs['mca_elements'], window.mcaElementsMulti = saved
    window.updateMcaElementsTab()
    BUILT.append('Main window')
    for title, build in (('Preferences', window.buildPreferences), ('GID worksheet', window.buildGIDWorksheet),
                         ('Burn test', window.buildBurnDialog), ('Plot options', window.showPlotOptions)):
        built(title, build)
    # the MCA Fit options panel (buildMcaPresetPanel) went in #738 Task 5b: its controls are the Fit setup sub-tab's,
    # built with the main window and collected with it
    built('Cut fit options', lambda: window.buildCutFitDialog('cut'))

    def monitor_doubt():
        import prefsdialog
        return prefsdialog._monitor_doubt_dialog(window, window, lambda **kw: None)     # exec_ returns at once
    built('Monitor doubt', monitor_doubt)

    def error_window():
        from errorwindow import ErrorContributionsWindow
        return ErrorContributionsWindow(window)
    built('Error contributions', error_window)

    def from_ui(method, attr):
        def make():
            getattr(window, method)()
            return getattr(window, attr, None)
        return make
    built('MCA merge window', from_ui('mcaIntMergeDia', 'uimcamerge'))
    # the Ref Patch window needs the sorted scans of a loaded reflectivity run: without data it half-builds and raises
    built('Ref Patch', from_ui('pilRefPatch', 'uirefpatch') if getattr(window, 'pilrefsort', None) else (lambda: None))
    built('GIOXS display', from_ui('gioxsDisplay', 'uipdgioxs'))
    built('GID form factor', from_ui('setGIDFormFactor', 'uipdformfac'))
    from expgui.window import ExperimentWindow
    built('Experiment layout', lambda: ExperimentWindow(None, None, 'experiment', str(tmp_path)))

    def export_dialog():         # the layout's File › Export… (gap 4b), offering nothing: its controls and tooltips
        from expgui.exportdialog import ExportDialog
        return ExportDialog(folder=str(tmp_path))
    built('Experiment layout export', export_dialog)

    def tools_window():          # as tests/test_toolbox_gui.py builds it: the catalogue's runs go to a folder of ours
        from lss_toolbox import window as tw
        w = tw.ToolsWindow(host=tw.Host(spec_file=lambda: None, open_spec=lambda p: None, notify=lambda m: None))
        from lss_toolbox import catalog
        w.show_item(next(t.id for t in catalog.TOOLS if not t.runnable))     # a page without a form: made when first shown
        w.wait_parsers(120)
        for t in catalog.TOOLS:              # and every other page, each runnable one with its form and data source (#719)
            w.page(t.id)
        return w

    def studies_window():        # as tests/test_studies.py builds it: no private clone is looked for or read
        from lss_toolbox import studyview
        return studyview.StudiesWindow(host=studyview.Host(chosen=lambda: None, choose=lambda p: None,
                                                           notify=lambda m: None))
    from lss_toolbox import studies
    kept = (os.environ.get('LSS_READER_TOOLS_DIR'), os.environ.get(studies.ENV), studies.search_places)
    os.environ['LSS_READER_TOOLS_DIR'] = str(tmp_path / 'toolruns')
    os.environ.pop(studies.ENV, None)
    studies.search_places = lambda home=None: []
    try:
        built('Tools window', tools_window)
        built('Studies window', studies_window)
    finally:
        for name, v in (('LSS_READER_TOOLS_DIR', kept[0]), (studies.ENV, kept[1])):
            if v is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = v
        studies.search_places = kept[2]
    return out


def _is_form_field(key, short):
    """A Tools form field's tooltip: the script's argparse help and default, then the fixed line texts.TIPS['form']
    (the key is the form's entry); the help and the default are readouts of the script."""
    from lss_toolbox import texts
    return key == texts.KEYS['form'] and short.endswith('\n' + texts.TIPS['form'])


def _exempt(title, where, name, key, short):
    """The reason this tooltip is a readout, or None."""
    if (title, where, name) in READOUTS:
        return READOUTS[(title, where, name)]
    if _is_form_field(key, short):
        return "a Tools form field: the script's argparse help and its default, then the fixed line"
    return None


def _long(rows):
    found = set()
    for title, where, name, label, tooltip, key in rows:
        short = short_part(tooltip, bool(key))
        if tooltip and A.too_long(short) and _exempt(title, where, name, key, short) is None:
            found.add('%s | %s | %s | %s' % (title, where, name, label))
    return sorted(found)


def _readouts(rows):
    """The (window, where, objectName) of every collected row that is a readout, with a form field's by its window."""
    found = {}
    for title, where, name, label, tooltip, key in rows:
        if tooltip:
            why = _exempt(title, where, name, key, short_part(tooltip, bool(key)))
            if why:
                found.setdefault((title, where, name or '(a Tools form field)'), why)
    return found


def test_every_key_exists_and_every_long_tooltip_is_in_the_baseline(window, qapp, recorder, tmp_path):
    A.cached.cache_clear()
    book = A.cached()
    names = set()
    rows = collect(window, qapp, tmp_path, names)
    readouts = _readouts(rows)
    print('\nbuilt: %s\nskipped (not buildable offscreen without data): %s' % (BUILT, SKIPPED))
    print('readouts (listed, their keys checked, not held to the short rule):')
    for k, why in sorted(readouts.items()):
        print('  %s: %s' % (k, why))
    stale = sorted(k for k in READOUTS if k not in readouts and k[0] in BUILT)     # a window not built here says nothing
    assert stale == [], 'READOUTS rows that no collected tooltip matches (the control moved or lost its tooltip): %s' % stale
    missing = sorted({r[5] for r in rows if r[5] and r[5] not in book.entries})
    assert missing == [], 'tooltips point at entries the Addendum lacks: %s' % missing
    orphans = {e.key: sorted(set(e.controls) - names) for e in book.entries.values()
               if e.section != A.GLOSSARY_SECTION and e.controls and set(e.controls) - names}
    assert orphans == {}, 'entries whose controls are not found (entry: missing names): %s' % orphans
    now = _long(rows)
    if os.environ.get('LSS_UPDATE_ADDENDUM') == '1':
        with open(BASELINE, 'w', encoding='utf-8') as f:
            json.dump(now, f, indent=0, ensure_ascii=False)
            f.write('\n')
    with open(BASELINE, encoding='utf-8') as f:
        base = json.load(f)
    new = sorted(set(now) - set(base))
    assert new == [], 'tooltips over one sentence that are not in the baseline (shorten them): %s' % new[:20]
    # the list only shrinks (rule 9), and the last tranche emptied it: a regenerated list with rows in it fails too
    assert base == [], 'the list of long tooltips is empty since #647 moved them all; shorten these: %s' % base[:20]
    assert recorder.exceptions == []


def test_the_manual_and_the_addendum_link_each_other_rightly():
    A.cached.cache_clear()
    book = A.cached()
    folder = A.manual_dir()
    bad = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.md'):
            continue
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            text = f.read()
        # inside addendum.md a link to an entry is (#key); elsewhere (addendum.md#key). Keys hold a dot, a chapter's
        # own heading anchors do not, so only links to entries are checked.
        pat = r'\]\(#([a-z0-9][a-z0-9.\-]*)\)' if name == 'addendum.md' else r'\]\(addendum\.md#([a-z0-9.\-]+)\)'
        for key in re.findall(pat, text):
            if '.' in key and key not in book.entries:
                bad.append('%s -> %s' % (name, key))
    for s in book.sections.values():
        for m in s.manual:
            if not os.path.exists(os.path.join(folder, m)):
                bad.append('section %d names %s, which is not in docs/manual' % (s.number, m))
    assert bad == [] and book.problems == []


def test_entries_formatted_from_constants_hold_the_constants_current_values():
    """Tooltips once built these from constants (M1 of the tranche 1a review); the entries repeat them, so a changed
    constant fails here until the entry is updated."""
    from lss_core import absorbers, errors
    book = A.cached()
    assert '%.2f-%.2f keV' % absorbers.CAL_RANGE_KEV in book.entries['prefs.calibrated-foils'].text
    assert absorbers.CAL_PROVENANCE in book.entries['prefs.calibrated-foils'].text
    assert absorbers.CAL_PROVENANCE in book.entries['prefs.foil-table'].text
    # #719: the foil table's +/- heading built the ratio error's constants in; its entry repeats them
    assert 'plus %.1f %% per step; x%.1f when the overlap is at Qz >= %.2f 1/A' % (
        100 * absorbers.CAL_STEP_SCATTER, absorbers.CAL_HIGH_QZ_SCALE, absorbers.CAL_HIGH_QZ) \
        in book.entries['prefs.foil-table'].text
    assert '= %s ' % absorbers.ABSFAC_10KEV in book.entries['main.absorber-ratio'].text
    assert errors.ELECTRONICS in book.entries['main.monitor-model'].text
    # #558: the EXAFS bar's entries repeat the drift cuts and the edge region
    from lss_core import exafs as exafsmod
    from lss_core import monitordoubt as mdoubt
    st = mdoubt.Settings()
    for key in ('exp.fluo.exafs-level', 'exp.fluo.exafs-doubt'):
        assert 'over %g %%' % (100 * st.drift) in book.entries[key].text
        assert 'over %g %%' % (100 * st.drift_strict) in book.entries[key].text
    assert 'from %g eV below the edge to %g eV above it' % (-exafsmod.DRIFT_EDGE_EV[0], exafsmod.DRIFT_EDGE_EV[1]) \
        in book.entries['exp.fluo.exafs-doubt'].text
    assert 'at %g %%' % (100 * st.drift) in book.entries['exp.fluo.exafs-doubt'].text
    assert 'the beam energy ± %g keV' % exafsmod.WITNESS_HALF_KEV in book.entries['exp.fluo.exafs-doubt'].text
    # tranche 1b: the Axes tooltip built the pixel size in, and Save image its dpi
    from lss_core import images
    from mainwindow import MainWindow
    assert '(%g mm)' % images.PIXEL_MM in book.entries['pilatus.axes'].text
    assert 'at %d dpi' % MainWindow.PIL_SAVE_DPI in book.entries['pilatus.save-image'].text
    # tranche 3: the Compare models line built the plausibility cut in; the error window's words are module constants
    from lss_core import trends
    import errorwindow
    assert 'support ≥ %d %%' % round(100 * trends.PLAUSIBLE) in book.entries['burn.compare-summary'].text
    assert errorwindow.STEADY in book.entries['errors.bs-steady'].text
    assert errorwindow.STEADY in book.entries['errors.bs-table'].text
    for term, meaning in errorwindow.TERMS:
        assert '- %s: %s' % (term, meaning) in book.entries['errors.bs-terms'].text
    # tranche 4a: the Experiment layout's tooltips built the error model's defaults, the between-scan default and the
    # close-up's checks from constants; the entries repeat them
    from lss_core import patching
    import roipanel
    d = errors.DEFAULT
    assert 'counting part × %g and an excess X of %g %% of each point' % (
        d.counting_scale, 100 * d.excess_fraction) in book.entries['main.error-model'].text
    assert patching.DEFAULT_BETWEEN_SCANS and 'on by default for the joint patch' in \
        book.entries['prefs.patch-between-scans'].text
    assert roipanel.CHECKS_TIP in book.entries['exp.ref.roi-checks'].text
    from expgui import base
    for key in ('ref.save', 'specplot.save'):       # the Save buttons' stale words, quoted in both entries
        assert '"%s."' % base.SAVE_STALE_TIP in book.entries[key].text
    # tranche 4b: the GISAXS and GIXOS pages' tooltips once carried what a cut sums in every one; the entries are now
    # the single source, so each entry of such a control must say it
    for key in ('exp.gisaxs.qy-band', 'exp.gisaxs.qz-band', 'exp.gisaxs.qy-cut-card', 'exp.gisaxs.qz-cut-card',
                'exp.gisaxs.track', 'exp.gisaxs.track-card', 'exp.gisaxs.track-band'):
        assert 'lies in the band, both ends included (lss_core.gisaxs.cut' in book.entries[key].text
    for key in ('exp.gixos.cut', 'exp.gixos.cut-card', 'exp.gixos.range', 'exp.gixos.save', 'exp.gixos.provenance',
                'exp.gixos.raw-provenance', 'exp.gixos.track', 'exp.gixos.track-card'):
        assert 'both ends included: columns a–b sum a to b' in book.entries[key].text
    # tranche 5a: the MCA tab's and the MCA Fit options' tooltips built these from constants or from fitcore's
    # component texts; the entries are the single source, so each must say them
    from lss_core import pileup
    from lss_core.fitcore import fluorescence, presets
    from views import mcapresettips, spectra
    assert 'Up to %d spectra it lists every spectrum' % spectra.DETAIL_MAX in book.entries['mca.legend'].text
    assert '(%d ms each)' % MainWindow.MCA_CHECK_STEP_MS in book.entries['mca.check-play'].text
    assert 'the Qz jitter, %.0e 1/A' % fluorescence.QZ_JITTER in book.entries['mca.merge-window'].text
    for k in range(1, 8):
        assert '#@CHANNEL %d in the MCA file' % k in book.entries['mca.element-%d' % k].text
    # #738 Task 5b: the Fit options panel's entries went with it; their explanations are the Fit setup parts' entries
    # (the panel's legacy background box and its "custom terms" went too: no entry names them)
    corr = book.entries['mca.fit-setup.corrections'].text
    assert '%.2f us' % (pileup.TAU_XSPRESS3X_S * 1e6) in corr
    assert '%.2f us' % (pileup.SIGMA_TAU_XSPRESS3X_S * 1e6) in corr
    assert 'tau 0.85 +- %.2f us' % (pileup.SIGMA_TAU_XSPRESS3X_S * 1e6) in corr
    comp = {c['name']: c['tooltip'] for c in presets.COMPONENTS}
    for key, name in (('mca.fit-setup', 'sum'), ('mca.fit-setup.line', 'line.tail'),
                      ('mca.fit-setup.line', 'line.step'), ('mca.fit-setup.line', 'line.pull'),
                      ('mca.fit-setup.background', 'background')):
        assert comp[name] in book.entries[key].text, key
    for c in presets.COMPONENTS:                 # each need fitcore names is in the Scatter part's entry
        for need in c.get('needs') or ():
            assert 'Needs %s' % need in book.entries['mca.fit-setup.scatter'].text, (c['name'], need)
    # #719: the six built-in presets' item tooltips are short sentences pointing at entries that hold fitcore's own
    # BUILT_IN_TIPS, word for word (fitcore's dict stays as it is: other code reads it). The built-ins the window
    # offers (mcapresets.BUILT_IN): fitcore's rung 0 (#739) gets its item tooltip when the window offers it (step 4)
    from lss_core import mcapresets
    offered = {p['meta']['id'] for p in mcapresets.BUILT_IN}
    assert set(mcapresettips.BUILT_IN_SHORT) == offered and offered <= set(presets.BUILT_IN_TIPS)
    for pid in offered:
        assert presets.BUILT_IN_TIPS[pid] in book.entries[mcapresettips.BUILT_IN_SHORT[pid][1]].text, pid
    scatter = comp['background.scatter']
    assert scatter.split(' The rate blur')[0].split(' Other lines')[0] in book.entries['mca.fit-setup.scatter'].text
    assert 'Two laws ship, both the 15-ID-C seven-element detector\'s' in scatter
    assert 'Two laws ship, both the 15-ID-C seven-element detector\'s' in book.entries['mca.fit-setup.scatter'].text
    # tranche 6b and task 9: the Fluorescence pages and the main window's MCA sub-tabs say the short text of each and
    # point at these entries (the long texts are the entries', no constant repeats them); an entry must still name
    # what the picker lists and what the layouts say
    import mcacheck
    from expgui import fluo
    from views import mcacompare as cview
    from views import mcameta
    for p in cview.COMPARE:
        assert p.name in book.entries['exp.fluo.presets-page'].text, p.name
    for p in mcameta.ELEMENT_CHECKS:
        assert p.name in book.entries['exp.fluo.meta-page'].text, p.name
    assert mcacheck.AGAIN in book.entries['exp.fluo.elements-card'].text
    assert mcacheck.AGAIN in book.entries['exp.fluo.meta-card'].text
    from lss_core import mcacompare as MC
    assert 'at most %d, one colour each' % MC.MAX_PRESETS in book.entries['exp.fluo.presets-list'].text
    assert cview.BUTTON_STOP in book.entries['exp.fluo.presets-compare'].text
    assert cview.BUTTON_PICKS % MC.MAX_PRESETS in book.entries['exp.fluo.presets-compare'].text
    assert cview.WAITS_TEXT in book.entries['exp.fluo.presets-card'].text
    # task 9: the Studies window's explanation names the repository and the variable it reads
    from lss_toolbox import studies
    assert studies.REPO_NAME in book.entries['studies.private-repository'].text
    assert studies.ENV in book.entries['studies.private-repository'].text
    assert studies.ENV in book.entries['studies.choose-folder'].text
    assert 'the first %d spectra' % fluo.RAW_SHOWN in book.entries['exp.fluo.raw-facts'].text


def test_the_mca_merge_windows_tooltip_keeps_the_grid_step(window, qapp, recorder):
    # tranche 5a: the default window's grid step is data, so it stays in the short tooltip; the rest is the entry's
    from lss_core.fitcore import fluorescence
    w = window
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)                              # the Qz axis
    w.mcaIntData = [[i, 0.01 * i, 8.0, 1.0, 0.1] for i in range(1, 8)]
    w.mcaIntMergeDia()
    try:
        field = w.uimcamerge.resLineEdit
        step = fluorescence.default_merge_window(w.mcaIntData, 'qz') / 0.1
        short = ('Points closer than this on the x axis are merged; on the Qz axis the default is 0.1 x the Qz grid '
                 'step (%.4g 1/A).' % step)
        assert 0.0099 < step < 0.0101
        assert field.toolTip().startswith(short + addendumtip.SEP) and field.property('addendum') == 'mca.merge-window'
        assert not A.too_long(addendumtip.short_part(field.toolTip(), True))
    finally:
        w.uimcamerge.close()
    w.mcaIntData = []                                                      # no data: no step known
    w.mcaIntMergeDia()
    try:
        assert w.uimcamerge.resLineEdit.toolTip().startswith(
            'Points closer than this on the x axis are merged; on the Qz axis the default is 0.1 x the Qz grid step '
            '(not known).' + addendumtip.SEP)
    finally:
        w.uimcamerge.close()
    assert recorder.exceptions == []


def test_the_mca_fit_setups_live_notes_stay_in_the_short_tooltip(window, qapp, recorder):
    # tranche 5a: the preset panel's tooltips said, after the control's sentence, why it is greyed or what is not
    # fitted as asked; since #738 Task 5b the Fit setup sub-tab's rows say it, the explanation in the parts' entries,
    # the pointer after it
    from lss_core import mcapresets
    w = window
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    det = t.control('background.scatter.detector')
    short = 'Rate law\'s detector; greyed: tick "Rate blur" first.'
    assert not det.isEnabled() and det.toolTip().startswith(short + addendumtip.SEP)
    assert det.property('addendum') == 'mca.fit-setup.scatter'
    assert not A.too_long(addendumtip.short_part(det.toolTip(), True))
    p = mcapresets.built_in('tail-scatter-rate')
    p['background']['scatter']['law_file'] = 'my_rate_law.json'
    w.mcaPresetApply(p, base=('built-in', 'tail-scatter-rate'))
    blur = t.control('background.scatter.rate_blur')
    tip = blur.toolTip()
    assert tip.startswith('Rate blur, elements only.\n\n') and blur.property('addendum') == 'mca.fit-setup.scatter'
    note = addendumtip.short_part(tip, True).split('\n\n', 1)[1]
    assert mcapresets.WAITS in note and 'The rate law named: the file my_rate_law.json' in note
    assert tip.endswith(A.pointer(A.cached().entries['mca.fit-setup.scatter'], A.cached()))
    lab = t.fallbackLabel
    words = mcapresets.to_legacy(p)[3]
    assert words and lab.text() == 'Fit lines leaves out: %s.' % '; '.join(words)
    assert lab.property('addendum') == 'mca.fit-setup'
    assert recorder.exceptions == []


def test_a_list_items_tooltip_names_its_entry(window, qapp, recorder):
    # tranche 1c2 review: the Monc Photons item of the MCA monitor list shares the badge menu's short text, and a
    # list item cannot take tip() or F1, so its tooltip carries the pointer that names the entry
    c = window.ui.mcaNormComboBox
    item = c.itemData(c.findText(window.MONC_PHOTONS), Qt.ToolTipRole)
    assert item == addendumtip.text(window.PHOTON_TIP, 'main.norm-photons')
    assert item.startswith(window.PHOTON_TIP + addendumtip.SEP) and "'" in item.split(addendumtip.SEP, 1)[1]
    assert recorder.exceptions == []


def test_the_tools_fixed_form_line_and_every_data_source_text_are_short():
    # #719: a Tools form field's tooltip is a readout (the script's help and default) ending in the fixed line, and a
    # runnable page's data-source text depends on the item's need, so each of those is checked here, whether or not
    # the catalogue has an item of that need
    from lss_toolbox import sources, texts
    assert not A.too_long(texts.TIPS['form']), texts.TIPS['form']
    assert sources.TIPS and all(not A.too_long(t) for t in sources.TIPS.values()), \
        {k: t for k, t in sources.TIPS.items() if A.too_long(t)}


def test_a_form_field_is_a_readout_only_with_the_forms_key_and_its_fixed_last_line():
    from lss_toolbox import texts
    key, fixed = texts.KEYS['form'], texts.TIPS['form']
    assert _is_form_field(key, 'help text\ndefault: x\n' + fixed)
    assert not _is_form_field(key, 'a long text of a control that is not a form field. ' + 'x' * 200)
    assert not _is_form_field('other.key', 'help\n' + fixed)
    assert _exempt('Tools window', 'items', 'toolsTree', 'tools.window-items', 'x. y.')    # a named readout
    assert _exempt('Main window', 'items', 'cutAxisComboBox', 'pilatus.cut-axis', 'x. y.') is None


def test_a_task_an_earlier_test_left_running_is_waited_for_before_the_tooltips_are_read(window, qapp):
    """A tracked task still running when the collector starts (as one an earlier test started can be under many
    workers) shows the busy bar with its live tooltip; settle_earlier_tasks waits for it and the bar hides, so the
    collected tooltips are the window's at rest."""
    import threading
    from lss_core import progress as progressmod
    go = threading.Event()
    progressmod.BackgroundTask(lambda _progress: go.wait(10), label="an earlier test's task")     # starts at once
    try:
        window.statusProgress.refresh()
        assert window.statusProgress.isShowing()
        assert len(window.statusProgress.bar.toolTip().split('\n')) > 1        # the live readout the collector misread
        threading.Timer(0.3, go.set).start()
        settle_earlier_tasks(window, qapp, timeout=10)
        assert not window.statusProgress.isShowing() and progressmod.tracked() == []
    finally:
        go.set()
