"""#525 (burn half): the GID and Burn test tabs as built, before and after their code moves out of mainwindow.py.

tests/reference/burn_tabs.json was written from the tabs as mainwindow.py built them (main at 0c829ddc), on two
synthetic burns: a Pilatus burn test (synth.make_burn_dataset) and a static-angle GID burn that starts by itself
(synth.make_gid_burn_dataset). For each, it records:
- the main tab bar;
- every widget of the Burn test tab: class, objectName, text, tooltip, state, place in the layouts, and the
  sub-tabs and splitters;
- every figure's titles, labels, scales and the data of each curve (length, first and last x to 4 significant
  digits, first and last y to 2);
- the result's words and the burn test's script line.

For the GID burn it also records the GID tab's frames, band and line cut.

What differs between platforms is left out:
- pixel sizes;
- the numbers inside texts (labels, tooltips, table cells, figure texts), each written `#`. They are fit results,
  and some depend on the BLAS kernel: CI's Linux runners differed from Windows in a double exponential the
  synthetic data cannot pin down (2.17e-07 s against 2.26e-07 s, errors ±7e+05) and in a residual's sum near zero.
The words, the layout and the order are compared exactly. The values themselves are lss_core's, which the move does
not touch, and the burn tests check them.

The burn test's script is held as values (#819, as tests/test_gid_script_window.py's burn recipe golden; the owner,
2026-12-18: "Goldens hold numbers within a tolerance, not incidental structure"): parsed by tests/recipe_values.py
into its statements, held exactly, and its calls, its numbers exact as before, a call's keyword arguments and the
dicts in them (monitor_doubt, errors) compared on the keys the reference holds. Two exact texts back them (review M1
of #819): the Pilatus burn is the run of tests/reference/gid_script_window/burn_script.json's reflectivity burn (the
same generator and the same button), so its script is asserted equal to that golden's kept text; the GID burn here
is a run of its own (it starts by itself from the GID tab, on another seed), so its script's text is kept exact here
too ('script_text'). So a new burn keyword or monitor_doubt threshold changes burn_script.json's kept text and this
reference's GID burn text. Each script is checked to be one lss_core.live.parse remakes. Every leaf's type is
compared too (a bool is not an integer, an integer not a float).

Rewrite the reference only for a deliberate change of these tabs, and say so in the commit (rule 2):
    LSS_UPDATE_BURN_TABS=1 pytest tests/test_gui_burn_tabs_fingerprint.py -n0
"""
import json
import math
import os
import re

import numpy as np
import pytest

import recipe_values
import sweep
import synth

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'burn_tabs.json')
BURN_SCRIPT = os.path.join(os.path.dirname(REF), 'gid_script_window', 'burn_script.json')


def _g(v, digits=4):
    """A number to ``digits`` significant digits, as text (NaN and infinities by name)."""
    v = float(v)
    return repr(v) if not math.isfinite(v) else '%.*g' % (digits, v)


NUMBER = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')


def _t(text):
    """A text with every number in it written '#' (the module's docstring says why)."""
    return NUMBER.sub('#', text) if isinstance(text, str) else text


def _layout(lay):
    from PyQt5.QtWidgets import QBoxLayout, QFormLayout, QGridLayout
    out = {'class': type(lay).__name__, 'items': []}
    for i in range(lay.count()):
        item = lay.itemAt(i)
        if item.widget() is not None:
            entry = _widget(item.widget())
        elif item.layout() is not None:
            entry = _layout(item.layout())
        else:
            entry = {'class': 'spacer'}
        if isinstance(lay, QBoxLayout):
            entry['stretch'] = lay.stretch(i)
        elif isinstance(lay, QGridLayout):
            entry['cell'] = [int(v) for v in lay.getItemPosition(i)]
        elif isinstance(lay, QFormLayout):
            entry['form'] = [int(v) for v in lay.getItemPosition(i)]
        out['items'].append(entry)
    return out


def _widget(w):
    from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox, QLabel, QLineEdit,
                                 QScrollArea, QSplitter, QTabWidget, QTableWidget, QTextEdit)
    out = {'class': type(w).__name__, 'name': w.objectName(), 'tooltip': w.toolTip(), 'enabled': w.isEnabled(),
           'hidden': w.isHidden()}
    if isinstance(w, QGroupBox):
        out.update(title=w.title(), checkable=w.isCheckable(), checked=w.isChecked())
    if isinstance(w, QAbstractButton):
        out.update(text=w.text(), checkable=w.isCheckable(), checked=w.isChecked())
    if isinstance(w, QLabel):
        out.update(text=w.text(), wrap=w.wordWrap())
    if isinstance(w, QLineEdit):
        out.update(text=w.text(), placeholder=w.placeholderText())
    if isinstance(w, QTextEdit):
        out['text'] = w.toPlainText()
    if isinstance(w, QAbstractSpinBox):
        out.update(text=w.text(), suffix=getattr(w, 'suffix', lambda: '')(),
                   range=[_g(w.minimum()), _g(w.maximum())] if hasattr(w, 'minimum') else None)
    if isinstance(w, QComboBox):
        out.update(items=[[w.itemText(i), repr(w.itemData(i)), w.itemData(i, 3) or ''] for i in range(w.count())],
                   current=w.currentIndex())
    if isinstance(w, QTableWidget):
        out.update(shape=[w.rowCount(), w.columnCount()],
                   header=[(w.horizontalHeaderItem(c).text() if w.horizontalHeaderItem(c) else '')
                           for c in range(w.columnCount())],
                   cells=[[(w.item(r, c).text() if w.item(r, c) else None) for c in range(w.columnCount())]
                          for r in range(w.rowCount())])
    if isinstance(w, QTabWidget):
        out['tabs'] = [{'text': w.tabText(i), 'tooltip': w.tabToolTip(i), 'visible': w.isTabVisible(i),
                        'page': _widget(w.widget(i))} for i in range(w.count())]
        out['current'] = w.currentIndex()
    elif isinstance(w, QSplitter):
        out['orientation'] = int(w.orientation())
        out['children'] = [_widget(w.widget(i)) for i in range(w.count())]
    elif isinstance(w, QScrollArea):
        out['widget'] = _widget(w.widget()) if w.widget() is not None else None
    elif w.layout() is not None:
        out['layout'] = _layout(w.layout())
    return out


def _axes(ax):
    out = {'on': ax.axison, 'title': [getattr(ax, k).get_text() for k in ('_left_title', 'title', '_right_title')],
           'xlabel': ax.get_xlabel(), 'ylabel': ax.get_ylabel(), 'scale': [ax.get_xscale(), ax.get_yscale()],
           'lines': [], 'collections': len(ax.collections), 'texts': [t.get_text() for t in ax.texts]}
    for ln in ax.lines:
        y = np.asarray(ln.get_ydata(), float)
        x = np.asarray(ln.get_xdata(), float)
        out['lines'].append([ln.get_label(), len(y)] + ([_g(x[0]), _g(x[-1]), _g(y[0], 2), _g(y[-1], 2)]
                                                        if len(y) else []))
    leg = getattr(ax, 'legend_', None)          # a secondary axis (the right-hand % axes) has no get_legend
    out['legend'] = [t.get_text() for t in leg.get_texts()] if leg is not None else None
    out['children'] = [_axes(c) for c in ax.child_axes]
    return out


def _figures(root):
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    out = []
    for cv in root.findChildren(FigureCanvasQTAgg):
        fig = cv.figure
        sup = getattr(fig, '_suptitle', None)
        out.append({'canvas': cv.objectName() or (cv.parent().objectName() if cv.parent() is not None else ''),
                    'suptitle': sup.get_text() if sup is not None else '',
                    'texts': [t.get_text() for t in fig.texts],
                    'axes': [_axes(a) for a in fig.axes]})
    return out


def _tabbar(w):
    t = w.ui.PlotWidget
    return [[t.tabText(i), t.tabToolTip(i), t.isTabVisible(i)] for i in range(t.count())]


def _burn_state(w):
    u = w.uipdburn
    script = getattr(w, 'burnScript', None)
    return {'tabbar': _tabbar(w), 'current': w.ui.PlotWidget.tabText(w.ui.PlotWidget.currentIndex()),
            'burn_tab': _widget(w.burnTab), 'figures': _figures(w.burnTab),
            'result': [u.burnResultLabel.text(), u.burnResultLabel.toolTip()],
            'script': recipe_values.parse(script) if isinstance(script, str) else script}


def _pilatus_burn(w, qapp, tmp_path):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return _burn_state(w)


def _gid_burn(w, qapp, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_GID_AUTO_BURN', '1')
    spec = synth.make_gid_burn_dataset(tmp_path / 'data', seed=5)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0])
    w.flushPendingSelection()
    for _ in range(5):
        qapp.processEvents()
    tab = w.gidTab
    st = tab.frames.state()
    gid = {'frames': [[f['title'], f['ylabel'], [_g(v) for v in f['extent']]] for f in st['frames']],
           'band': [_g(v) for v in st['band']], 'cut': _figures(tab), 'status': tab.statusLabel.text(),
           'info': tab.infoLabel.text(), 'auto': tab.autoBox.isChecked(), 'burn_enabled': tab.burnButton.isEnabled(),
           'state': {k: (list(v) if isinstance(v, tuple) else v) for k, v in sorted(w.gidBurnState.items())
                     if isinstance(v, (bool, int, float, str, tuple, list, type(None)))}}
    burn = _burn_state(w)
    burn['script_text'] = w.burnScript          # review M1 of #819: the auto-burn path's text, held here alone
    return {'gid_tab': gid, 'burn': burn}


TEXTS = ('tooltip', 'text', 'cells', 'header', 'title', 'xlabel', 'ylabel', 'texts', 'legend', 'suptitle', 'result',
         'status', 'info', 'tabbar', 'placeholder')       # the fields whose numbers are written '#'


def _mask(node, inside=False):
    """``node`` with ``_t`` applied to every string under a key of TEXTS; the script's values are left as they are
    (its keywords are not the widgets' fields)."""
    if isinstance(node, dict):
        return {k: (v if k in ('script', 'script_text') else _mask(v, inside or k in TEXTS)) for k, v in node.items()}
    if isinstance(node, list):
        return [_mask(v, inside) for v in node]
    return _t(node) if inside else node


def _check(name, got):
    got = _mask(json.loads(json.dumps(got, default=repr)))
    ref = json.load(open(REF, encoding='utf-8')) if os.path.exists(REF) else {}
    if os.environ.get('LSS_UPDATE_BURN_TABS') == '1':
        ref[name] = got
        with open(REF, 'w', encoding='utf-8') as f:
            json.dump(ref, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write('\n')
        return
    assert name in ref, 'no reference for %s: LSS_UPDATE_BURN_TABS=1 writes it' % name
    diffs = []
    _diff(ref[name], got, name, diffs)
    assert not diffs, 'differs from the reference (first %d):\n%s' % (len(diffs), '\n'.join(diffs))


def _diff(a, b, path, out, limit=12):
    """Where ``b`` differs from ``a``: one line per differing leaf (its path, then reference -> now), at most
    ``limit``, so that a failure names the field rather than printing the whole tab. A dict inside the script's
    keyword arguments (recipe_values.held) may have keys the reference does not (#819); a leaf of another type
    differs (True is not 1, 1 is not 1.0)."""
    if len(out) >= limit:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        held = recipe_values.held(path)
        for k in sorted(set(a) | set(b)):
            if k not in b:
                out.append('%s.%s: missing now' % (path, k))
            elif k not in a:
                if not held:
                    out.append('%s.%s: new' % (path, k))
            else:
                _diff(a[k], b[k], '%s.%s' % (path, k), out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append('%s: %d items -> %d' % (path, len(a), len(b)))
        for k, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, '%s[%d]' % (path, k), out, limit)
    elif a != b or type(a) is not type(b):
        out.append('%s: %r -> %r' % (path, a, b))


def test_the_burn_test_tab_after_a_pilatus_burn_is_as_built(window, qapp, recorder, tmp_path):
    _check('pilatus_burn', _pilatus_burn(window, qapp, tmp_path))
    # review M1 of #819: this is the run of burn_script.json's reflectivity burn, whose text that golden keeps
    with open(BURN_SCRIPT, encoding='utf-8') as f:
        assert window.burnScript == json.load(f)['reflectivity_text']
    _remakes(window.burnScript)
    assert recorder.exceptions == []


def test_the_gid_and_burn_test_tabs_after_a_gid_burn_are_as_built(window, qapp, recorder, tmp_path, monkeypatch):
    _check('gid_burn', _gid_burn(window, qapp, tmp_path, monkeypatch))
    _remakes(window.burnScript)
    assert recorder.exceptions == []


def _remakes(script):
    """``script`` is a burn test's recipe lss_core.live.parse remakes: `burn = exp.burn(1, ...)` (review H1 of #819)."""
    from lss_core import live
    call = live.parse(script)
    assert call.method == 'burn' and call.args == [1], script


def test_the_script_compared_as_values_is_no_loophole():
    """#819's relaxation on a copy of the reference (no window): a new keyword of the burn or a new monitor_doubt
    threshold passes in the parsed values; a changed or lost value, a value of another type, a list of another
    length, a call added or lost, a change of the statements (a renamed target, a call left unassigned, a statement
    added), a changed word of the GID burn's kept text and a new key outside the keyword arguments differ."""
    import copy
    with open(REF, encoding='utf-8') as f:
        full = json.load(f)
    ref = full['pilatus_burn']

    def diffs(edit, ref=ref, name='pilatus_burn'):
        now = copy.deepcopy(ref)
        edit(now)
        out = []
        _diff(ref, now, name, out)
        return out

    def kw(f):
        return lambda s: f(s['script']['calls']['exp.burn()']['kw'])
    assert isinstance(ref['script'], dict) and 'exp.burn()' in ref['script']['calls']
    assert diffs(kw(lambda d: d.update(new_keyword=1))) == []
    assert diffs(kw(lambda d: d['monitor_doubt'].update(new_threshold=0.5))) == []
    assert diffs(kw(lambda d: d.update(estimator='stretched'))) != []
    assert diffs(kw(lambda d: d['monitor_doubt'].update(spike=d['monitor_doubt']['spike'] * (1 + 1e-12)))) != []
    assert diffs(kw(lambda d: d['monitor_doubt'].pop('spike'))) != []
    assert diffs(kw(lambda d: d.pop('errors'))) != []
    assert diffs(kw(lambda d: d['monitor_doubt'].update(level=True))) != []
    assert diffs(kw(lambda d: d['monitor_doubt'].update(neighbours=5.0))) != []
    assert diffs(kw(lambda d: d['monitor_doubt']['tests'].pop())) != []
    assert diffs(kw(lambda d: d['beam_mm'].append(1.0))) != []
    assert diffs(lambda s: s['script']['calls']['exp.burn()']['args'].append(2)) != []
    assert diffs(lambda s: s['script']['calls'].update({'new()': dict(args=[], kw={})})) != []
    assert diffs(lambda s: s['script']['calls'].pop('print()')) != []
    assert diffs(lambda s: s['script']['calls']['exp.burn()'].update(more=1)) != []
    assert diffs(lambda s: s.update(new_key=1)) != []
    # review H1: the statements are exact
    assert diffs(lambda s: s['script']['statements'][0].update(targets=['b'])) != []
    assert diffs(lambda s: s['script']['statements'][0].update(kind='expr')) != []
    assert diffs(lambda s: s['script']['statements'].append(dict(kind='import', names=['os']))) != []
    assert diffs(lambda s: s['script']['statements'][0]['value']['args'][0].update(literal=2)) != []
    # review M1: the GID burn's text is exact
    gid = full['gid_burn']['burn']
    assert isinstance(gid['script_text'], str) and gid['script_text'].startswith('burn = exp.burn(1, ')
    assert diffs(lambda s: s.update(script_text=s['script_text'].replace('(1.0, 0.04)', '[1.0, 0.04]')),
                 gid, 'gid_burn.burn') != []
