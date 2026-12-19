"""#525 (MCA half, step 1): the MCA tab as built, so that #525's move of its code (the ``mca*`` methods) out of
mainwindow.py can be checked to the bit (AGENTS.md rule 1 (a): a pure move changes nothing a user sees).

tests/reference/mca_tab.json holds what a user sees of the MCA tab, on synthetic XFNTR spectra only
(synth.make_xfntr_dataset, as tests/test_gui_mca_fit_check.py's ``xf``), in three states:
- ``empty``: right after the window opens, no data;
- ``loaded``: the spectra loaded and plotted (the ``xf`` fixture's state);
- ``fitted``: after Fit lines has run to the end and settled (the Fit check's later redraws made, #743 step 3; the
  partner areas taken), with the Play timer stopped and the first spectrum picked, so that nothing depends on timing;
  then also the Fit setup sub-tab as it is drawn once brought forward and its previews have fitted
  (``fit_setup_shown``).
and a fourth, ``elements_fitted``: the seven-element synthetic file of tests/test_gui_mca_elements.py after Fit lines
with the per-element fits on, which makes the layouts only such a file has (Elements, Element checks, Compare
presets); each of them is also walked as drawn once brought forward (``pages_shown``).

For each it records the MCA tab's controls in the order a user meets them (a depth-first walk of the layouts, a nested
list; a grid's or form's items by row, then column), each by its kind in user terms (button, check box, combo, spin
box, label, field, table, list, tabs, group, figure, plot), with its text, tooltip, enabled, hidden and checked;
combo items with their tooltips and the current one; spin box text, prefix, suffix and range; table and list headers
and cells; group titles; sub-tab texts, tooltips, visibility and the current one. The Data strip and the Fit setup
rows (#738) are walked as any other controls, so their greyed rows and the reasons in their tooltips are held. The
figures say their titles, axis labels, scales, legend texts, the curves (label and point count), collections and
patches per axes; the spectra plot (pyqtgraph, views.spectra) its title, labels, scales, legend, and its curves
(label and point count).

Left out, as incidental to a user or not the same from run to run or platform to platform:
- every number inside a text (labels, tooltips, cells, figure texts), written '#' as in
  tests/test_gui_burn_tabs_fingerprint.py: some are fit results, which differ by platform and BLAS kernel; the words
  are compared exactly;
- the run's temporary folder in a text, written '<tmp>' (it differs every run);
- data values (lss_core's, which the move does not touch and other tests check), object names, Qt class names
  beyond the kinds above, pixel sizes, geometry, layout classes, stretches, splitter sizes, colours and fonts;
- matplotlib's own navigation toolbar (its actions are matplotlib's words, which change with its version): held as
  a 'toolbar', nothing more; decorative lines (QFrame HLine/VLine) are left out;
- spin boxes' values beyond their text (their text is held, its numbers '#').

A deliberate change of a text or a control of the MCA tab regenerates the reference (one reviewed diff of the JSON,
never a hand edit), and the commit says why (rule 2):
    LSS_UPDATE_MCA_TAB=1 pytest tests/test_gui_mca_tab_fingerprint.py -n0
"""
import json
import os
import time

import pytest

import test_gui_burn_tabs_fingerprint as burn
import test_gui_mca_fit_check as fitcheck

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'mca_tab.json')
UPDATE = 'LSS_UPDATE_MCA_TAB'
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


class _Texts:
    """Every user text through ``t``: the run's temporary folder written '<tmp>', then every number '#'
    (burn._t)."""

    def __init__(self, tmp_path):
        p = os.fspath(tmp_path)
        self.paths = sorted({p, p.replace('\\', '/'), p.replace('/', '\\'), os.path.realpath(p)}, key=len,
                            reverse=True)

    def t(self, text):
        if not isinstance(text, str):
            return text
        for p in self.paths:
            text = text.replace(p, '<tmp>')
        return burn._t(text)


# ---- the controls, as a user meets them -----------------------------------------------------------------------------

def _kind(w):
    """The control's kind in user terms, or None for a container (its controls are walked in its place)."""
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QCheckBox,
                                 QComboBox, QFrame, QGraphicsView, QGroupBox, QLabel, QLineEdit, QListView,
                                 QPlainTextEdit, QProgressBar, QRadioButton, QScrollArea, QSplitter, QStackedWidget,
                                 QTableView, QTabWidget, QTextEdit, QTreeView)
    from views.spectra import SpectraPanel
    for cls, kind in ((SpectraPanel, 'plot'), (FigureCanvasQTAgg, 'figure'), (NavigationToolbar2QT, 'toolbar'),
                      (QCheckBox, 'check box'), (QRadioButton, 'radio button'), (QAbstractButton, 'button'),
                      (QComboBox, 'combo'), (QAbstractSpinBox, 'spin box'), (QLineEdit, 'field'),
                      (QTabWidget, 'tabs'), (QGroupBox, 'group'), (QTableView, 'table'), (QTreeView, 'list'),
                      (QListView, 'list'), (QTextEdit, 'text'), (QPlainTextEdit, 'text'), (QLabel, 'label'),
                      (QAbstractSlider, 'slider'), (QProgressBar, 'progress'), (QGraphicsView, 'graphics')):
        if isinstance(w, cls):
            return kind
    if isinstance(w, (QSplitter, QStackedWidget, QScrollArea)) or w.layout() is not None:
        return None
    if isinstance(w, QFrame) and w.frameShape() in (QFrame.HLine, QFrame.VLine):
        return 'rule'
    return 'other'


def _layout_items(lay):
    """The widgets and layouts of ``lay`` in the order a user meets them: a grid's and a form's by row, then column
    (their order of insertion is the code's, not the user's); a box's as they stand."""
    from PyQt5.QtWidgets import QFormLayout, QGridLayout
    items = [lay.itemAt(i) for i in range(lay.count())]
    if isinstance(lay, QGridLayout):
        pos = [lay.getItemPosition(i)[:2] for i in range(lay.count())]
        items = [it for _p, _i, it in sorted(zip(pos, range(len(items)), items), key=lambda x: (x[0], x[1]))]
    elif isinstance(lay, QFormLayout):
        pos = [lay.getItemPosition(i) for i in range(lay.count())]
        items = [it for _p, _i, it in sorted(zip(pos, range(len(items)), items),
                                             key=lambda x: ((x[0][0], int(x[0][1])), x[1]))]
    out = []
    for it in items:
        if it.widget() is not None:
            out.append(it.widget())
        elif it.layout() is not None:
            out.append(it.layout())
    return out


def _walk_layout(lay, tx):
    from PyQt5.QtWidgets import QLayout
    out = []
    for it in _layout_items(lay):
        if isinstance(it, QLayout):
            sub = _walk_layout(it, tx)
            if sub:
                out.append(sub)
        else:
            e = _walk(it, tx)
            if e is not None:
                out.append(e)
    return out


def _state(w, out, tx, page=False):
    """Tooltip, enabled and hidden, each only where it is not the default (so the JSON stays readable). ``page``: a
    sub-tab's or a stack's page, whose hidden is Qt's (the page not current; the current one is held instead)."""
    if w.toolTip():
        out['tooltip'] = tx.t(w.toolTip())
    if not w.isEnabled():
        out['disabled'] = True
    if w.isHidden() and not page:      # hidden by the code (isVisible would depend on the tab shown and the screen)
        out['hidden'] = True
    return out


def _children(w, tx):
    """The controls a container holds, in order."""
    from PyQt5.QtWidgets import QScrollArea, QSplitter, QStackedWidget
    if isinstance(w, QSplitter):
        return [e for e in (_walk(w.widget(i), tx) for i in range(w.count())) if e is not None]
    if isinstance(w, QStackedWidget):
        return [e for e in (_walk(w.widget(i), tx, page=True) for i in range(w.count())) if e is not None]
    if isinstance(w, QScrollArea):
        return [_walk(w.widget(), tx)] if w.widget() is not None else []
    return _walk_layout(w.layout(), tx) if w.layout() is not None else []


def _model_rows(model, view, parent, tx, cols):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QTreeView
    rows = []
    for r in range(model.rowCount(parent)):
        idx = [model.index(r, c, parent) for c in cols]
        row = {'cells': [tx.t('' if i.data() is None else str(i.data())) for i in idx]}
        tip = idx[0].data(Qt.ToolTipRole) if idx else None
        if tip:
            row['tooltip'] = tx.t(str(tip))
        check = idx[0].data(Qt.CheckStateRole) if idx else None
        if check is not None:
            row['checked'] = int(check)
        if idx and not (model.flags(idx[0]) & Qt.ItemIsEnabled):
            row['disabled'] = True
        if isinstance(view, QTreeView):             # a tree's rows hide under their parent; a table's or list's alone
            hidden = view.isRowHidden(r, parent)
        else:
            hidden = view.isRowHidden(r) if hasattr(view, 'isRowHidden') else False
        if hidden:
            row['hidden'] = True
        if idx and isinstance(view, QTreeView) and model.hasChildren(idx[0]):   # a list model's is private
            row['children'] = _model_rows(model, view, idx[0], tx, cols)
        rows.append(row)
    return rows


def _items(w, tx):
    """A table's or list's header and rows (each row's cells; its tooltip, check state, greyed and hidden where
    set), and the rows selected."""
    from PyQt5.QtCore import QModelIndex, Qt
    model = w.model()
    if model is None:
        return {}
    try:
        ncols = model.columnCount(QModelIndex())
    except TypeError:                   # a list model's columnCount is private in PyQt: one column
        ncols = 1
    cols = list(range(ncols))
    out = {}
    if ncols > 1 or hasattr(w, 'horizontalHeader') or hasattr(w, 'header'):
        out['header'] = [tx.t(str(model.headerData(c, Qt.Horizontal) or '')) for c in cols]
        hidden = [c for c in cols if hasattr(w, 'isColumnHidden') and w.isColumnHidden(c)]
        if hidden:
            out['hidden_columns'] = hidden
    out['rows'] = _model_rows(model, w, QModelIndex(), tx, cols)
    sel = w.selectionModel()
    if sel is not None and sel.selectedRows():
        out['selected'] = sorted(i.row() for i in sel.selectedRows())
    return out


def _walk(w, tx, page=False):
    """One control (a dict) or a container's controls (a list; a dict {'box': [...]} where it is hidden, greyed, has
    a tooltip or is a stack of pages, with the current one), in order; None for what is left out. ``page``: a sub-tab's
    or a stack's page (_state)."""
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox, QLabel, QLineEdit,
                                 QStackedWidget, QTabWidget)
    kind = _kind(w)
    if kind is None:
        items = _children(w, tx)
        box = _state(w, {'box': items}, tx, page)
        if isinstance(w, QStackedWidget):
            box['current'] = w.currentIndex()
        return box if len(box) > 1 else items
    if kind == 'rule':
        return None
    out = _state(w, {'kind': kind}, tx, page)
    if isinstance(w, QAbstractButton):
        out['text'] = tx.t(w.text())
        if w.isCheckable():
            out['checked'] = w.isChecked()
        menu = w.menu() if hasattr(w, 'menu') else None
        if menu is not None and menu.actions():
            out['menu'] = [tx.t(a.text()) if not a.isSeparator() else '---' for a in menu.actions()]
    elif isinstance(w, QLabel):
        out['text'] = tx.t(w.text())
    elif isinstance(w, QLineEdit):
        out['text'] = tx.t(w.text())
        if w.placeholderText():
            out['placeholder'] = tx.t(w.placeholderText())
        if w.isReadOnly():
            out['read_only'] = True
    elif isinstance(w, QAbstractSpinBox):
        out['text'] = tx.t(w.text())
        for k in ('prefix', 'suffix', 'specialValueText'):
            v = getattr(w, k, lambda: '')()
            if v:
                out[k] = tx.t(v)
        if hasattr(w, 'minimum'):                       # the range is the code's, held as numbers
            out['range'] = [burn._g(w.minimum()), burn._g(w.maximum())]
    elif isinstance(w, QComboBox):
        out['items'] = [[tx.t(w.itemText(i))] + ([tx.t(w.itemData(i, 3))] if w.itemData(i, 3) else [])
                        for i in range(w.count())]
        out['current'] = w.currentIndex()
        if w.isEditable():
            out['text'] = tx.t(w.currentText())
    elif isinstance(w, QGroupBox):
        out['title'] = tx.t(w.title())
        if w.isCheckable():
            out['checked'] = w.isChecked()
        out['items'] = _children(w, tx)
    elif isinstance(w, QTabWidget):
        out['tabs'] = []
        for i in range(w.count()):
            tab = {'text': tx.t(w.tabText(i)), 'page': _walk(w.widget(i), tx, page=True)}
            if w.tabToolTip(i):
                tab['tooltip'] = tx.t(w.tabToolTip(i))
            if not w.isTabVisible(i):
                tab['hidden'] = True
            if not w.isTabEnabled(i):
                tab['disabled'] = True
            out['tabs'].append(tab)
        out['current'] = tx.t(w.tabText(w.currentIndex()))
    elif kind in ('table', 'list'):
        out.update(_items(w, tx))
    elif kind == 'text':
        out['text'] = tx.t(w.toPlainText())
    elif kind == 'figure':
        out.update(_figure(w.figure, tx))
    elif kind == 'plot':
        out.update(_spectra(w, tx))
        out['items'] = _children(w, tx)                 # its own buttons (Home, Back, Show all, Save image)
    return out


# ---- the figures ----------------------------------------------------------------------------------------------------

def _axes(ax, tx):
    out = {'title': [tx.t(getattr(ax, k).get_text()) for k in ('_left_title', 'title', '_right_title')],
           'xlabel': tx.t(ax.get_xlabel()), 'ylabel': tx.t(ax.get_ylabel()),
           'scale': [ax.get_xscale(), ax.get_yscale()],
           'lines': [[tx.t(str(ln.get_label())), len(ln.get_ydata())] for ln in ax.lines],
           'collections': len(ax.collections), 'patches': len(ax.patches),
           'texts': [tx.t(t.get_text()) for t in ax.texts]}
    if not ax.axison:
        out['off'] = True
    if not ax.get_visible():
        out['hidden'] = True
    leg = getattr(ax, 'legend_', None)          # a secondary axis has no get_legend
    if leg is not None:
        out['legend'] = [tx.t(t.get_text()) for t in leg.get_texts()]
    if ax.child_axes:
        out['children'] = [_axes(c, tx) for c in ax.child_axes]
    return out


def _figure(fig, tx):
    sup = getattr(fig, '_suptitle', None)
    out = {'axes': [_axes(a, tx) for a in fig.axes]}
    if sup is not None and sup.get_text():
        out['suptitle'] = tx.t(sup.get_text())
    if fig.texts:
        out['texts'] = [tx.t(t.get_text()) for t in fig.texts]
    if fig.legends:
        out['legends'] = [[tx.t(t.get_text()) for t in leg.get_texts()] for leg in fig.legends]
    return out


def _spectra(panel, tx):
    """The spectra plot (views.spectra, pyqtgraph) from its state(): its title, labels and scales, its legend's texts,
    and each curve's label and point count. Its view, sizes, styles and the line markers' places (which depend on
    the pixels) are left out."""
    st = panel.state()
    out = {'title': tx.t(st['title'] or ''), 'xlabel': tx.t(st['xlabel'] or ''), 'ylabel': tx.t(st['ylabel'] or ''),
           'scale': ['log' if st['logx'] else 'linear', 'log' if st['logy'] else 'linear'],
           'spectra': [[tx.t(str(s.get('label', ''))), len(s.get('x', ()))] for s in st['spectra']],
           'fits': [[tx.t(str(f.get('name', ''))), len(f.get('x', ()))] for f in st['fits']],
           'ranges': len(st['ranges'] or ()), 'residuals': None if st['residuals'] is None else
           len(st['residuals'].get('x', ())), 'markers': [tx.t(str(m.get('label', ''))) for m in st['markers']]}
    leg = st['legend']                  # its rows' words only (their styles are colours and widths)
    out['legend'] = {'shown': bool(leg.get('shown')), 'texts': [tx.t(str(e.get('label', ''))) for e in
                                                                leg.get('entries') or ()]}
    return out


# ---- the states -----------------------------------------------------------------------------------------------------

def _tab(w, tx):
    t = w.ui.PlotWidget
    i = t.indexOf(w.ui.mcaTab)
    return {'main_tab': {'text': tx.t(t.tabText(i)), 'tooltip': tx.t(t.tabToolTip(i)), 'visible': t.isTabVisible(i),
                         'current': t.currentIndex() == i},
            'controls': _walk(w.ui.mcaTab, tx)}


def _settled(w):
    shown = w.mcaCheckShown()
    return not w.__dict__.get('mcaCheckLaterCalls') and (shown is None or not shown['dirty'])


def _settle(w, qapp):
    """Run the event loop until the Fit check's redraws still to come are made (#743 step 3: mcaCheckLater's, a pass
    or two later) and the page on show is drawn, at most SETTLE_S."""
    end = time.monotonic() + SETTLE_S
    qapp.processEvents()
    while not _settled(w) and time.monotonic() < end:
        qapp.processEvents()
    assert _settled(w), 'the Fit check did not settle in %g s' % SETTLE_S


def _fix_timing(w, qapp):
    """The fingerprint must not depend on timing: settled, the partner areas taken (#743: a worker's), the Play timer
    stopped and the first spectrum picked by hand (Play steps every MCA_CHECK_STEP_MS while the loop runs)."""
    _settle(w, qapp)
    assert w.mcaPartnerWait()
    _settle(w, qapp)
    w.mcaCheckTimer.stop()
    pick = w.mcaCheckPages[0]['pick']
    if pick.maximum() > 1:
        pick.setValue(2)                # a pick by hand stops the play; to 2 and back so that 1 is always set
        pick.setValue(1)
    _settle(w, qapp)
    assert not w.mcaCheckTimer.isActive() and w.mcaCheckPicked == 0
    assert not w.heartbeatPending(), 'something of Fit lines is still to come'


def _fit_setup_shown(w, qapp, tx):
    """The Fit setup sub-tab brought forward, as a user who clicks it sees it once its previews have fitted (#738 Task
    7a: they fit in the background, only while it is shown)."""
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    prev = w.mcaFitSetup.previews
    for _ in range(3):                  # a refit can be posted by the showing itself: idle, then idle again
        qapp.processEvents()
        assert prev.wait_idle(SETTLE_S), 'the Fit setup previews did not settle in %g s' % SETTLE_S
    _settle(w, qapp)
    assert not prev.busy()
    return _walk(w.mcaFitSetup, tx, page=True)


def _check(name, got):
    """``got`` against the reference's ``name``; with LSS_UPDATE_MCA_TAB=1 written to the reference instead (and the
    test skipped, saying so)."""
    got = json.loads(json.dumps(got, default=repr))
    ref = {}
    if os.path.exists(REF):
        with open(REF, encoding='utf-8') as f:
            ref = json.load(f)
    if os.environ.get(UPDATE) == '1':
        ref[name] = got
        with open(REF, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(ref, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write('\n')
        pytest.skip('%s=1: wrote %s to %s' % (UPDATE, name, os.path.relpath(REF)))
    assert name in ref, 'no reference for %s: %s=1 writes it' % (name, UPDATE)
    diffs = []
    burn._diff(ref[name], got, name, diffs)
    assert not diffs, 'the MCA tab differs from the reference (first %d):\n%s' % (len(diffs), '\n'.join(diffs))


def test_the_mca_tab_with_no_data_is_as_built(window, qapp, recorder, tmp_path):
    _check('empty', _tab(window, _Texts(tmp_path)))
    assert recorder.exceptions == []


def test_the_mca_tab_with_spectra_loaded_is_as_built(window, qapp, recorder, tmp_path):
    w = fitcheck._open(window, qapp, tmp_path)      # tests/test_gui_mca_fit_check.py's xf
    _settle(w, qapp)
    assert not w.heartbeatPending()
    _check('loaded', _tab(w, _Texts(tmp_path)))
    assert recorder.exceptions == []


def test_the_mca_tab_after_fit_lines_is_as_built(window, qapp, recorder, tmp_path):
    w = fitcheck._open(window, qapp, tmp_path)
    w.mcaFitLinesPushButton.click()                 # Fit lines brings the Fit check forward and plays the fits
    _fix_timing(w, qapp)
    assert w.mcaSubTabs.currentWidget() is w.mcaCheckPages[0]['page']
    tx = _Texts(tmp_path)
    got = _tab(w, tx)
    got['fit_setup_shown'] = _fit_setup_shown(w, qapp, tx)
    _check('fitted', got)
    assert recorder.exceptions == []


def _pages_shown(w, qapp, tx, pages):
    """Each Fit check layout's sub-tab of ``pages`` (by its page widget) brought forward in turn, settled and walked:
    its figure as a user who clicks it sees it (a layout draws only while it is shown)."""
    tabs = w.mcaSubTabs
    out = []
    for e in pages:
        tabs.setCurrentWidget(e['page'])
        _settle(w, qapp)
        assert w.mcaPartnerWait()
        _settle(w, qapp)
        w.mcaCheckTimer.stop()
        out.append({'tab': tx.t(tabs.tabText(tabs.indexOf(e['page']))), 'page': _walk(e['page'], tx, page=True)})
    return out


def test_the_mca_tab_after_fit_lines_on_seven_elements_is_as_built(window, qapp, recorder, tmp_path):
    """Beyond the xf states: a file of seven detector elements with the per-element fits on (the synthetic one of
    tests/test_gui_mca_elements.py), after Fit lines, so that the layouts made only for such a file (Elements,
    Element checks, Compare presets: #570, #636) are held too, each also as it is drawn when brought forward."""
    import test_gui_mca_elements as T
    w = T._open(window, qapp, T._spec(tmp_path), tmp_path, on=True)
    w.mcaFitLinesPushButton.click()
    _fix_timing(w, qapp)
    tx = _Texts(tmp_path)
    got = _tab(w, tx)
    got['pages_shown'] = _pages_shown(w, qapp, tx, w.mcaCheckPages[1:])
    _check('elements_fitted', got)
    assert recorder.exceptions == []
