"""Helpers shared by the tabs' fingerprints (#525: tests/test_gui_burn_tabs_fingerprint.py,
tests/test_gui_mca_tab_fingerprint.py and tests/test_gui_ref_tab_fingerprint.py): numbers written as text, numbers
inside texts masked, a diff that names the field that differs, and the walk of a tab's controls as a user meets them.

- ``g(v, digits)``: a number to ``digits`` significant digits, as text;
- ``t(text)``: a text with every number in it written '#';
- ``diff(a, b, path, out, limit)``: where ``b`` differs from ``a``, one line per difference;
- ``Texts``: every user text through ``t``, the run's temporary folder written '<tmp>', a tooltip's Addendum pointer
  cut;
- ``walk(widget, tx)``: the controls of ``widget`` in the order a user meets them, each by its kind in user terms
  with its texts, state and connections (the MCA and Reflectivity fingerprints; their docstrings say what is held
  and what is left out). Written for the MCA tab (#826) and moved here unchanged when the Reflectivity tab's
  fingerprint came; added for that tab: the image panel's kind (views.image, the close-up of a frame; the MCA tab
  has none) and, asked for by ``Texts(..., containers=True)``, each axes' errorbar containers by label, so that the
  MCA reference is the same.
"""
import difflib
import json
import math
import os
import re

NUMBER = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')


def g(v, digits=4):
    """A number to ``digits`` significant digits, as text (NaN and infinities by name)."""
    v = float(v)
    return repr(v) if not math.isfinite(v) else '%.*g' % (digits, v)


def t(text):
    """A text with every number in it written '#' (fit results differ by platform and BLAS kernel)."""
    return NUMBER.sub('#', text) if isinstance(text, str) else text


def label(item):
    """A short name for a list item in a diff's path: a control's kind and its text or title, '' for others."""
    if isinstance(item, dict):
        if 'kind' in item:
            words = item.get('text') or item.get('title') or ''
            return ' %s%s' % (item['kind'], (' %r' % words[:40]) if words else '')
        if 'text' in item and isinstance(item['text'], str):         # a sub-tab
            return ' %r' % item['text'][:40]
    return ''


def _key(item):
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def diff(a, b, path, out, limit=12):
    """Where ``b`` differs from ``a``: one line per differing leaf (its path, then reference -> now), at most
    ``limit``, so that a failure names the field rather than printing the whole tab. Lists are aligned first
    (difflib on each item's JSON), so that a control put in or taken out reads as one line, not as every neighbour
    after it differing; each list item in a path says its kind and text. A leaf of another type differs (True is not
    1, 1 is not 1.0)."""
    if len(out) >= limit:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in b:
                out.append('%s.%s: missing now' % (path, k))
            elif k not in a:
                out.append('%s.%s: new' % (path, k))
            else:
                diff(a[k], b[k], '%s.%s' % (path, k), out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        ops = difflib.SequenceMatcher(None, [_key(x) for x in a], [_key(x) for x in b], autojunk=False).get_opcodes()
        for op, i0, i1, j0, j1 in ops:
            if len(out) >= limit:
                return
            if op == 'equal':
                continue
            if op == 'replace' and i1 - i0 == j1 - j0:          # changed in place: say which fields
                for i, j in zip(range(i0, i1), range(j0, j1)):
                    diff(a[i], b[j], '%s[%d%s]' % (path, i, label(a[i])), out, limit)
                continue
            for i in range(i0, i1):
                out.append('%s[%d%s]: missing now' % (path, i, label(a[i])))
            for j in range(j0, j1):
                out.append('%s[+%d%s]: new' % (path, j, label(b[j])))
    elif a != b or type(a) is not type(b):
        out.append('%s: %r -> %r' % (path, a, b))


# ---- the walk of a tab's controls (moved from tests/test_gui_mca_tab_fingerprint.py, #826) ---------------------------

POINTER = 'More in the Addendum'                # views.addendumtip's pointer, after addendumtip.SEP
TMP_TAIL = re.compile(r'<tmp>[^\s\'"]*')         # a path in the temporary folder: its separators written '/'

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


class Texts:
    """Every user text through ``t``: the run's temporary folder written '<tmp>' (a path in it with '/' between its
    parts, as on every platform), then every number '#'. ``tip``: a
    tooltip without its Addendum pointer; ``item_tip``: an item's, the pointer written '<addendum>'. ``full``: the
    whole texts of labels shown elided ({id(widget): text}). ``containers``: each axes' errorbar containers held by
    label too (the Reflectivity fingerprint's; the MCA reference was written without them)."""

    def __init__(self, tmp_path, containers=False):
        from views import addendumtip
        p = os.fspath(tmp_path)
        self.paths = sorted({p, p.replace('\\', '/'), p.replace('/', '\\'), os.path.realpath(p)}, key=len,
                            reverse=True)
        self.cut = addendumtip.SEP + POINTER
        self.full = {}
        self.containers = containers

    def t(self, text):
        if not isinstance(text, str):
            return text
        for p in self.paths:
            text = text.replace(p, '<tmp>')
        text = TMP_TAIL.sub(lambda m: m.group(0).replace('\\', '/'), text)     # the same on every platform
        return t(text)

    def tip(self, text, marker=''):
        text = text or ''
        i = text.find(self.cut)
        if i >= 0:
            text = text[:i] + marker
        return self.t(text)

    def item_tip(self, text):
        return self.tip(text, '\n\n<addendum>')


# ---- connections

def receivers(w, name):
    try:
        return w.receivers(getattr(w, name))
    except (AttributeError, RuntimeError, TypeError):    # not this kind's, or a Qt object not made from Python
        return 0


def signals(w, kind):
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
        k = receivers(w, n)
        if k:
            out[n] = k
    return out


def callbacks(canvas):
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


# ---- the controls, as a user meets them

def kind(w):
    """The control's kind in user terms, or None for a container (its controls are walked in its place)."""
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QCheckBox, QComboBox, QFrame, QGraphicsView,
                                 QGroupBox, QLabel, QLineEdit, QListView, QScrollArea, QSplitter, QStackedWidget,
                                 QTableView, QTabWidget, QTreeView)
    from views.image import ImagePanel
    from views.spectra import SpectraPanel
    for cls, k in ((SpectraPanel, 'plot'), (ImagePanel, 'image'), (FigureCanvasQTAgg, 'figure'),
                   (NavigationToolbar2QT, 'toolbar'), (QCheckBox, 'check box'), (QAbstractButton, 'button'),
                   (QComboBox, 'combo'), (QAbstractSpinBox, 'spin box'), (QLineEdit, 'field'), (QTabWidget, 'tabs'),
                   (QGroupBox, 'group'), (QTableView, 'table'), (QTreeView, 'list'), (QListView, 'list'),
                   (QLabel, 'label'), (QGraphicsView, 'graphics')):
        if isinstance(w, cls):
            return k
    if isinstance(w, (QSplitter, QStackedWidget, QScrollArea)) or w.layout() is not None:
        return None
    if isinstance(w, QFrame) and w.frameShape() in (QFrame.HLine, QFrame.VLine):
        return 'rule'
    return 'other'


def layout_items(lay):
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


def walk_layout(lay, tx):
    from PyQt5.QtWidgets import QLayout
    out = []
    for it in layout_items(lay):
        if isinstance(it, QLayout):
            sub = walk_layout(it, tx)
            if sub:
                out.append(sub)
        else:
            e = walk(it, tx)
            if e is not None:
                out.append(e)
    return out


def state(w, out, tx, kind, page=False):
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
    sig = signals(w, kind)
    if sig:
        out['signals'] = sig
    return out


def children(w, tx):
    """The controls a container holds, in order."""
    from PyQt5.QtWidgets import QScrollArea, QSplitter, QStackedWidget
    if isinstance(w, QSplitter):
        return [e for e in (walk(w.widget(i), tx) for i in range(w.count())) if e is not None]
    if isinstance(w, QStackedWidget):
        return [e for e in (walk(w.widget(i), tx, page=True) for i in range(w.count())) if e is not None]
    if isinstance(w, QScrollArea):
        return [walk(w.widget(), tx)] if w.widget() is not None else []
    return walk_layout(w.layout(), tx) if w.layout() is not None else []


def items(w, tx):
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


def walk(w, tx, page=False):
    """One control (a dict) or a container's controls (a list; a dict {'box': [...]} where it is hidden, greyed, has
    a tooltip, an Addendum key or connections of its own, or is a stack of pages, with the current one), in order;
    None for what is left out. ``page``: a sub-tab's or a stack's page (state)."""
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox, QLabel, QLineEdit,
                                 QStackedWidget, QTabWidget)
    from views.fitpreviews import PreviewPanel
    if isinstance(w, PreviewPanel) and w.fixed:      # elided to the width by the font: held whole
        tx.full[id(w.title)] = w.text_of('title')
        tx.full[id(w.state)] = w.text_of('state')
    k = kind(w)
    if k is None:
        its = children(w, tx)
        box = state(w, {'box': its}, tx, None, page)
        if isinstance(w, QStackedWidget):
            box['current'] = w.currentIndex()
        return box if len(box) > 1 else its
    if k == 'rule':
        return None
    out = state(w, {'kind': k}, tx, k, page)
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
        for name in ('prefix', 'suffix', 'specialValueText'):
            v = getattr(w, name, lambda: '')()
            if v:
                out[name] = tx.t(v)
        if hasattr(w, 'minimum'):                       # the range is the code's, held as numbers
            out['range'] = [g(w.minimum()), g(w.maximum())]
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
        out['items'] = children(w, tx)
    elif isinstance(w, QTabWidget):
        out['tabs'] = []
        for i in range(w.count()):
            tab = {'text': tx.t(w.tabText(i)), 'page': walk(w.widget(i), tx, page=True)}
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
    elif k in ('table', 'list'):
        out.update(items(w, tx))
    elif k == 'figure':
        out.update(figure(w.figure, tx))
        cb = callbacks(w)
        if cb:
            out['callbacks'] = cb
    elif k == 'plot':
        out.update(spectra(w, tx))
        out['items'] = children(w, tx)                  # its own buttons (Home, Back, Show all, Save image)
    elif k == 'image':
        out.update(image(w, tx))
    return out


# ---- the figures

def artist_label(text, tx):
    """An artist's label: matplotlib's automatic ones (``_child0``, ``_nolegend_``: never shown) written '_'."""
    text = str(text)
    return '_' if text.startswith('_') else tx.t(text)


def curve(name, n, tx):
    return [artist_label(name, tx), 'data' if n else 'empty']


def axes(ax, tx):
    """An axes' titles, labels, scales, curves, collections, patches and texts; with ``tx.containers``, its errorbar
    containers by label, where it has any (an errorbar's label is its container's: its own lines and collections are
    among the others, unlabelled)."""
    out = {'title': [tx.t(ax.get_title(loc)) for loc in ('left', 'center', 'right')],
           'xlabel': tx.t(ax.get_xlabel()), 'ylabel': tx.t(ax.get_ylabel()),
           'scale': [ax.get_xscale(), ax.get_yscale()],
           'lines': [curve(ln.get_label(), len(ln.get_ydata()), tx) for ln in ax.lines],
           'collections': len(ax.collections), 'patches': len(ax.patches),
           'texts': [tx.t(s.get_text()) for s in ax.texts]}
    if tx.containers and ax.containers:
        out['containers'] = [artist_label(c.get_label(), tx) for c in ax.containers]
    if not ax.axison:
        out['off'] = True
    if not ax.get_visible():
        out['hidden'] = True
    leg = ax.get_legend() if hasattr(ax, 'get_legend') else None
    if leg is not None:
        out['legend'] = [tx.t(s.get_text()) for s in leg.get_texts()]
    if ax.child_axes:
        out['children'] = [axes(c, tx) for c in ax.child_axes]
    return out


def figure(fig, tx):
    out = {'axes': [axes(a, tx) for a in fig.axes]}
    sup = fig.get_suptitle()
    if sup:
        out['suptitle'] = tx.t(sup)
    if fig.texts:
        out['texts'] = [tx.t(s.get_text()) for s in fig.texts]
    if fig.legends:
        out['legends'] = [[tx.t(s.get_text()) for s in leg.get_texts()] for leg in fig.legends]
    return out


def spectra(panel, tx):
    """The spectra plot (views.spectra, pyqtgraph) from its state(): its title, labels and scales, its legend's texts,
    and each curve's label and whether it has data. Its view, sizes, styles and the line markers' places (which
    depend on the pixels) are left out."""
    st = panel.state()
    leg = st['legend']                  # its rows' words only (their styles are colours and widths)
    return {'title': tx.t(st['title'] or ''), 'xlabel': tx.t(st['xlabel'] or ''), 'ylabel': tx.t(st['ylabel'] or ''),
            'scale': ['log' if st['logx'] else 'linear', 'log' if st['logy'] else 'linear'],
            'spectra': [curve(s.get('label', ''), len(s.get('x', ())), tx) for s in st['spectra']],
            'fits': [curve(f.get('name', ''), len(f.get('x', ())), tx) for f in st['fits']],
            'ranges': len(st['ranges'] or ()),
            'residuals': None if st['residuals'] is None else bool(len(st['residuals'].get('x', ()))),
            'markers': [artist_label(m.get('label', ''), tx) for m in st['markers']],
            'legend': {'shown': bool(leg.get('shown')),
                       'texts': [tx.t(str(e.get('label', ''))) for e in leg.get('entries') or ()]}}


def image(panel, tx):
    """An image panel (views.image, pyqtgraph: the close-up of a frame) from its state(): its tiles, title, message,
    colour scale's kind and unit, interpolation and aspect, whether its colour bar is made and shown; per tile
    whether it has a frame, its title and labels, its boxes' roles and dashes, the counts of its lines, marks, curves
    and shades, its texts' words, its note and whether a saturation overlay is on. The frames' values, extents,
    views, tick labels (which follow the views), places and colours are left out."""
    st = panel.state()
    sc = st['scale']
    frames = []
    for f in st['frames']:
        frames.append({'frame': 'data' if f['data'] is not None else 'empty', 'title': tx.t(f['title'] or ''),
                       'xlabel': tx.t(f['xlabel'] or ''), 'ylabel': tx.t(f['ylabel'] or ''),
                       'boxes': [[b['role'], b['dashed']] for b in f['boxes']], 'lines': len(f['lines']),
                       'saturated': f['saturated'] is not None, 'note': tx.t(f['note'] or ''),
                       'marks': len(f['marks']), 'texts': [tx.t(s['text']) for s in f['texts']],
                       'curves': len(f['curves']), 'shades': len(f['shades'])})
    return {'tiles': st['tiles'], 'title': tx.t(st['title'] or ''), 'message': tx.t(st['message'] or ''),
            'scale': {'log': bool(sc['log']), 'unit': tx.t(sc['unit'] or '')}, 'interpolation': st['interpolation'],
            'aspect': str(st['aspect']), 'colorbar': [bool(st['colorbar']), bool(st['colorbar_shown'])],
            'frames': frames}
