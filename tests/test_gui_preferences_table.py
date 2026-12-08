"""#465 plan 3 (spec C2): the Preferences dialog built from prefsdialog's table is the dialog that was built by hand.

tests/reference/preferences_dialog.json was written from the hand-built dialog (mainwindow.buildPreferences at
2aef20b9) on fresh preferences. It records every widget's place in the layouts (#479's three columns, each group's
rows and grid cells), its class, objectName, text, tooltip and state; the tab order; the dialog's attributes; and
what each control writes when it is changed. It holds no pixel sizes, which differ between platforms:
test_gui_preferences.py checks the sizes.

Rewrite the reference only for a deliberate change of the dialog, and say so in the commit (rule 2):
    LSS_UPDATE_PREFS_DIALOG=1 pytest tests/test_gui_preferences_table.py -n0
"""
import json
import os

import pytest

pytestmark = pytest.mark.gui

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'preferences_dialog.json')
WRITERS = ('setPreference', 'setMapPreference', 'setNgui')     # what the dialog's controls call on the window


def _layout(lay):
    from PyQt5.QtWidgets import QBoxLayout, QFormLayout, QGridLayout
    out = {'class': type(lay).__name__, 'items': []}
    if isinstance(lay, QFormLayout):
        out['wrap'] = int(lay.rowWrapPolicy())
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
            entry['form'] = [int(v) for v in lay.getItemPosition(i)]      # (row, role)
        out['items'].append(entry)
    return out


def _widget(w):
    from PyQt5.QtWidgets import (QAbstractButton, QComboBox, QDoubleSpinBox, QGroupBox, QLabel, QLineEdit,
                                 QScrollArea, QTableWidget)
    pol = w.sizePolicy()
    out = {'class': type(w).__name__, 'name': w.objectName(), 'tooltip': w.toolTip(), 'enabled': w.isEnabled(),
           'policy': [int(pol.horizontalPolicy()), int(pol.verticalPolicy())]}
    if isinstance(w, QGroupBox):
        out['title'] = w.title()
    if isinstance(w, QAbstractButton):
        out.update(text=w.text(), checkable=w.isCheckable(), checked=w.isChecked())
    if isinstance(w, QLabel):
        out.update(text=w.text(), wrap=w.wordWrap())
    if isinstance(w, QLineEdit):
        out['text'] = w.text()
    if isinstance(w, QDoubleSpinBox):
        out.update(value=w.value(), range=[w.minimum(), w.maximum()], step=w.singleStep(), decimals=w.decimals(),
                   suffix=w.suffix())
    if isinstance(w, QComboBox):
        out.update(items=[[w.itemText(i), w.itemData(i)] for i in range(w.count())], current=w.currentIndex(),
                   adjust=int(w.sizeAdjustPolicy()), chars=w.minimumContentsLength())
    if isinstance(w, QTableWidget):
        out.update(shape=[w.rowCount(), w.columnCount()], edit=int(w.editTriggers()),
                   header=[[w.horizontalHeaderItem(c).text(), w.horizontalHeaderItem(c).toolTip()]
                           for c in range(w.columnCount())],
                   rows=[w.verticalHeaderItem(r).text() for r in range(w.rowCount())],
                   cells=[[[w.item(r, c).text(), w.item(r, c).toolTip(), int(w.item(r, c).flags()),
                            int(w.item(r, c).textAlignment())] for c in range(w.columnCount())]
                          for r in range(w.rowCount())])
    if isinstance(w, QScrollArea):
        out.update(resizable=w.widgetResizable(), frame=int(w.frameShape()), widget=_widget(w.widget()))
    elif w.layout() is not None:
        out['layout'] = _layout(w.layout())
    return out


def _tab_order(d):
    """The objectNames (class names when unnamed) of the widgets Tab visits, in order."""
    from PyQt5.QtCore import Qt
    out, w = [], d.nextInFocusChain()
    while w is not d:
        if w.focusPolicy() & Qt.TabFocus:
            out.append(w.objectName() or type(w).__name__)
        w = w.nextInFocusChain()
    return out


def _writes(d, calls, qapp):
    """For each control: the window calls it makes when changed and changed back, and which controls are then
    disabled. The window's writers are spies, so no preference changes and no control affects another."""
    from PyQt5.QtWidgets import QAbstractButton, QComboBox, QDoubleSpinBox, QLineEdit, QWidget
    out = {}
    for w in d.findChildren(QWidget):
        name = w.objectName()
        if not name.startswith('pref') or name == 'prefClosePushButton':
            continue
        if not isinstance(w, (QAbstractButton, QComboBox, QDoubleSpinBox, QLineEdit)):
            continue
        del calls[:]
        if isinstance(w, QComboBox):
            start = w.currentIndex()
            for i in range(w.count()):
                w.setCurrentIndex(i)
            w.setCurrentIndex(start)
        elif isinstance(w, QDoubleSpinBox):
            start = w.value()
            w.setValue(start + w.singleStep())
            w.setValue(start)
        elif isinstance(w, QLineEdit):
            start = w.text()
            w.setText(' a b ')
            w.editingFinished.emit()
            w.setText(start)
            w.editingFinished.emit()
        elif w.isCheckable():
            start = w.isChecked()
            w.setChecked(not start)
            off = sorted(o.objectName() for o in d.findChildren(QWidget)
                         if o.objectName().startswith('pref') and not o.isEnabled())
            w.setChecked(start)
            out[name] = {'calls': list(calls), 'disabled_when_changed': off}
            continue
        else:
            w.click()
        out[name] = {'calls': list(calls)}
    close = d.findChild(QWidget, 'prefClosePushButton')
    d.show()
    qapp.processEvents()
    close.click()
    qapp.processEvents()
    out['prefClosePushButton'] = {'visible_after': d.isVisible()}
    return out


def _fingerprint(window, qapp):
    calls = []
    for name in WRITERS:                     # before the build: a control may hold the method itself (setNgui)
        setattr(window, name, lambda *a, _n=name: calls.append([_n] + list(a)))
    try:
        d = window.buildPreferences()
        got = dict(title=d.windowTitle(), name=d.objectName(), modal=d.isModal(), layout=_layout(d.layout()),
                   tab_order=_tab_order(d), attributes=sorted(vars(d)))
        got['writes'] = _writes(d, calls, qapp)
    finally:
        for name in WRITERS:
            delattr(window, name)
    return json.loads(json.dumps(got))       # as the reference reads back: lists, ints, floats, str


def _first_difference(a, b, path='$'):
    if type(a) is not type(b):
        return '%s: %r != %r' % (path, a, b)
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return '%s.%s: only in the %s' % (path, k, 'reference' if k in a else 'new dialog')
            d = _first_difference(a[k], b[k], '%s.%s' % (path, k))
            if d:
                return d
        return ''
    if isinstance(a, list):
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_difference(x, y, '%s[%d]' % (path, i))
            if d:
                return d
        return '' if len(a) == len(b) else '%s: %d items in the reference, %d now' % (path, len(a), len(b))
    return '' if a == b else '%s: %r != %r' % (path, a, b)


def test_the_dialog_is_the_one_built_by_hand(window, qapp, recorder):
    got = _fingerprint(window, qapp)
    if os.environ.get('LSS_UPDATE_PREFS_DIALOG') == '1':
        with open(REF, 'w', encoding='utf-8') as f:
            json.dump(got, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write('\n')
        pytest.skip('reference rewritten: tests/reference/preferences_dialog.json')
    with open(REF, encoding='utf-8') as f:
        ref = json.load(f)
    missing = sorted(set(ref['attributes']) - set(got['attributes']))
    assert missing == []                     # the dialog may gain attributes, never lose one a caller reads
    for part in ('title', 'name', 'modal', 'layout', 'tab_order', 'writes'):
        assert _first_difference(ref[part], got[part], part) == ''
    assert recorder.exceptions == []
