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
import test_gui_mca_fit_check as fitcheck

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'mca_tab.json')
UPDATE = 'LSS_UPDATE_MCA_TAB'
REGENERATE = '%s=1 pytest tests/test_gui_mca_tab_fingerprint.py -n0' % UPDATE
STATES = ('empty', 'loaded', 'fitted', 'elements_fitted')     # the reference's keys; regenerating drops any other
SETTLE_S = 60.0             # the longest the event loop is run for the Fit check to settle (a slow runner's)
TABLE_RATIO = 0.125         # the tabulated Kβ/Kα every K line is given here (_table_ratio_pinned)
POINTER = 'More in the Addendum'                # views.addendumtip's pointer, after addendumtip.SEP

# each kind's user signals whose receivers are counted (those a kind has)
SIGNALS = {'button': ('clicked', 'toggled'), 'check box': ('clicked', 'toggled', 'stateChanged'),
           'combo': ('currentIndexChanged', 'currentTextChanged', 'activated'),
           'spin box': ('valueChanged', 'editingFinished'),
           'field': ('editingFinished', 'textChanged', 'textEdited', 'returnPressed'),
           'tabs': ('currentChanged', 'tabBarClicked'), 'group': ('clicked', 'toggled'), 'label': ('linkActivated',),
           'list': ('itemSelectionChanged', 'itemClicked', 'itemDoubleClicked', 'itemChanged', 'clicked',
                    'doubleClicked'),
           'table': ('itemSelectionChanged', 'itemClicked', 'itemDoubleClicked', 'itemChanged', 'clicked',
                     'doubleClicked')}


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
    """Every user text through ``t``: the run's temporary folder written '<tmp>', then every number '#'. ``tip``: a
    tooltip without its Addendum pointer; ``item_tip``: an item's, the pointer written '<addendum>'. ``full``: the
    whole texts of labels shown elided ({id(widget): text})."""

    def __init__(self, tmp_path):
        from views import addendumtip
        p = os.fspath(tmp_path)
        self.paths = sorted({p, p.replace('\\', '/'), p.replace('/', '\\'), os.path.realpath(p)}, key=len,
                            reverse=True)
        self.cut = addendumtip.SEP + POINTER
        self.full = {}

    def t(self, text):
        if not isinstance(text, str):
            return text
        for p in self.paths:
            text = text.replace(p, '<tmp>')
        return fp.t(text)

    def tip(self, text, marker=''):
        text = text or ''
        i = text.find(self.cut)
        if i >= 0:
            text = text[:i] + marker
        return self.t(text)

    def item_tip(self, text):
        return self.tip(text, '\n\n<addendum>')


# ---- connections -----------------------------------------------------------------------------------------------------

def _receivers(w, name):
    try:
        return w.receivers(getattr(w, name))
    except (AttributeError, RuntimeError, TypeError):    # not this kind's, or a Qt object not made from Python
        return 0


def _signals(w, kind):
    """{signal: receivers} of ``w``'s user signals (SIGNALS) and of every signal its own Python classes declare,
    those with a receiver only (one lost makes its key go: the diff says 'missing now')."""
    from PyQt5.QtCore import pyqtSignal
    names = [n for n in SIGNALS.get(kind, ()) if hasattr(w, n)]
    for cls in type(w).__mro__:
        if cls.__module__.startswith('PyQt5') or cls is object:
            break
        names += [n for n, v in vars(cls).items() if isinstance(v, pyqtSignal)]
    out = {}
    for n in sorted(set(names)):
        k = _receivers(w, n)
        if k:
            out[n] = k
    return out


def _callbacks(canvas):
    """{event: n}: the figure's callbacks that are not matplotlib's own (the app's, e.g. a click that picks)."""
    out = {}
    for event, refs in canvas.callbacks.callbacks.items():
        n = 0
        for ref in refs.values():
            f = ref()
            f = getattr(f, '__func__', f)
            if f is not None and not str(getattr(f, '__module__', '')).startswith('matplotlib'):
                n += 1
        if n:
            out[event] = n
    return out


# ---- the controls, as a user meets them -----------------------------------------------------------------------------

def _kind(w):
    """The control's kind in user terms, or None for a container (its controls are walked in its place)."""
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QCheckBox, QComboBox, QFrame, QGraphicsView,
                                 QGroupBox, QLabel, QLineEdit, QListView, QScrollArea, QSplitter, QStackedWidget,
                                 QTableView, QTabWidget, QTreeView)
    from views.spectra import SpectraPanel
    for cls, kind in ((SpectraPanel, 'plot'), (FigureCanvasQTAgg, 'figure'), (NavigationToolbar2QT, 'toolbar'),
                      (QCheckBox, 'check box'), (QAbstractButton, 'button'), (QComboBox, 'combo'),
                      (QAbstractSpinBox, 'spin box'), (QLineEdit, 'field'), (QTabWidget, 'tabs'), (QGroupBox, 'group'),
                      (QTableView, 'table'), (QTreeView, 'list'), (QListView, 'list'), (QLabel, 'label'),
                      (QGraphicsView, 'graphics')):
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


def _state(w, out, tx, kind, page=False):
    """Tooltip (its own words), Addendum key, enabled, hidden and connections, each only where it is not the default
    (so the JSON stays readable). ``page``: a sub-tab's or a stack's page, whose hidden is Qt's (the page not current;
    the current one is held instead)."""
    if w.toolTip():
        out['tooltip'] = tx.tip(w.toolTip())
    if w.property('addendum'):
        out['addendum'] = str(w.property('addendum'))
    if not w.isEnabled():
        out['disabled'] = True
    if w.isHidden() and not page:      # hidden by the code (isVisible would depend on the tab shown and the screen)
        out['hidden'] = True
    sig = _signals(w, kind)
    if sig:
        out['signals'] = sig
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
        hidden = [c for c in cols if w.isColumnHidden(c)]
        if hidden:
            out['hidden_columns'] = hidden
    rows = []
    for r in range(model.rowCount(QModelIndex())):
        idx = [model.index(r, c, QModelIndex()) for c in cols]
        row = {'cells': [tx.t('' if i.data() is None else str(i.data())) for i in idx]}
        tip = idx[0].data(Qt.ToolTipRole) if idx else None
        if tip:
            row['tooltip'] = tx.item_tip(str(tip))
        check = idx[0].data(Qt.CheckStateRole) if idx else None
        if check is not None:
            row['checked'] = int(check)
        if idx and not (model.flags(idx[0]) & Qt.ItemIsEnabled):
            row['disabled'] = True
        if w.isRowHidden(*((r, QModelIndex()) if hasattr(w, 'header') else (r,))):
            row['hidden'] = True
        rows.append(row)
    out['rows'] = rows
    sel = w.selectionModel()
    if sel is not None and sel.selectedRows():
        out['selected'] = sorted(i.row() for i in sel.selectedRows())
    return out


def _walk(w, tx, page=False):
    """One control (a dict) or a container's controls (a list; a dict {'box': [...]} where it is hidden, greyed, has
    a tooltip, an Addendum key or connections of its own, or is a stack of pages, with the current one), in order;
    None for what is left out. ``page``: a sub-tab's or a stack's page (_state)."""
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox, QLabel, QLineEdit,
                                 QStackedWidget, QTabWidget)
    from views.fitpreviews import PreviewPanel
    if isinstance(w, PreviewPanel) and w.fixed:      # elided to the width by the font: held whole
        tx.full[id(w.title)] = w.text_of('title')
        tx.full[id(w.state)] = w.text_of('state')
    kind = _kind(w)
    if kind is None:
        items = _children(w, tx)
        box = _state(w, {'box': items}, tx, None, page)
        if isinstance(w, QStackedWidget):
            box['current'] = w.currentIndex()
        return box if len(box) > 1 else items
    if kind == 'rule':
        return None
    out = _state(w, {'kind': kind}, tx, kind, page)
    if isinstance(w, QAbstractButton):
        out['text'] = tx.t(tx.full.get(id(w), w.text()))
        if w.isCheckable():
            out['checked'] = w.isChecked()
        menu = w.menu() if hasattr(w, 'menu') else None
        if menu is not None and menu.actions():
            out['menu'] = [tx.t(a.text()) if not a.isSeparator() else '---' for a in menu.actions()]
    elif isinstance(w, QLabel):
        out['text'] = tx.t(tx.full.get(id(w), w.text()))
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
            out['range'] = [fp.g(w.minimum()), fp.g(w.maximum())]
    elif isinstance(w, QComboBox):
        out['items'] = [[tx.t(w.itemText(i))] + ([tx.item_tip(w.itemData(i, 3))] if w.itemData(i, 3) else [])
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
                tab['tooltip'] = tx.tip(w.tabToolTip(i))
            if w.widget(i).property('addendum'):        # a tab holds no property: its page carries the key
                tab['addendum'] = str(w.widget(i).property('addendum'))
            if not w.isTabVisible(i):
                tab['hidden'] = True
            if not w.isTabEnabled(i):
                tab['disabled'] = True
            out['tabs'].append(tab)
        out['current'] = tx.t(w.tabText(w.currentIndex()))
    elif kind in ('table', 'list'):
        out.update(_items(w, tx))
    elif kind == 'figure':
        out.update(_figure(w.figure, tx))
        cb = _callbacks(w)
        if cb:
            out['callbacks'] = cb
    elif kind == 'plot':
        out.update(_spectra(w, tx))
        out['items'] = _children(w, tx)                 # its own buttons (Home, Back, Show all, Save image)
    return out


# ---- the figures ----------------------------------------------------------------------------------------------------

def _label(text, tx):
    """An artist's label: matplotlib's automatic ones (``_child0``, ``_nolegend_``: never shown) written '_'."""
    text = str(text)
    return '_' if text.startswith('_') else tx.t(text)


def _curve(label, n, tx):
    return [_label(label, tx), 'data' if n else 'empty']


def _axes(ax, tx):
    out = {'title': [tx.t(ax.get_title(loc)) for loc in ('left', 'center', 'right')],
           'xlabel': tx.t(ax.get_xlabel()), 'ylabel': tx.t(ax.get_ylabel()),
           'scale': [ax.get_xscale(), ax.get_yscale()],
           'lines': [_curve(ln.get_label(), len(ln.get_ydata()), tx) for ln in ax.lines],
           'collections': len(ax.collections), 'patches': len(ax.patches),
           'texts': [tx.t(t.get_text()) for t in ax.texts]}
    if not ax.axison:
        out['off'] = True
    if not ax.get_visible():
        out['hidden'] = True
    leg = ax.get_legend() if hasattr(ax, 'get_legend') else None
    if leg is not None:
        out['legend'] = [tx.t(t.get_text()) for t in leg.get_texts()]
    if ax.child_axes:
        out['children'] = [_axes(c, tx) for c in ax.child_axes]
    return out


def _figure(fig, tx):
    out = {'axes': [_axes(a, tx) for a in fig.axes]}
    sup = fig.get_suptitle()
    if sup:
        out['suptitle'] = tx.t(sup)
    if fig.texts:
        out['texts'] = [tx.t(t.get_text()) for t in fig.texts]
    if fig.legends:
        out['legends'] = [[tx.t(t.get_text()) for t in leg.get_texts()] for leg in fig.legends]
    return out


def _spectra(panel, tx):
    """The spectra plot (views.spectra, pyqtgraph) from its state(): its title, labels and scales, its legend's texts,
    and each curve's label and whether it has data. Its view, sizes, styles and the line markers' places (which
    depend on the pixels) are left out."""
    st = panel.state()
    leg = st['legend']                  # its rows' words only (their styles are colours and widths)
    return {'title': tx.t(st['title'] or ''), 'xlabel': tx.t(st['xlabel'] or ''), 'ylabel': tx.t(st['ylabel'] or ''),
            'scale': ['log' if st['logx'] else 'linear', 'log' if st['logy'] else 'linear'],
            'spectra': [_curve(s.get('label', ''), len(s.get('x', ())), tx) for s in st['spectra']],
            'fits': [_curve(f.get('name', ''), len(f.get('x', ())), tx) for f in st['fits']],
            'ranges': len(st['ranges'] or ()),
            'residuals': None if st['residuals'] is None else bool(len(st['residuals'].get('x', ()))),
            'markers': [_label(m.get('label', ''), tx) for m in st['markers']],
            'legend': {'shown': bool(leg.get('shown')),
                       'texts': [tx.t(str(e.get('label', ''))) for e in leg.get('entries') or ()]}}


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
