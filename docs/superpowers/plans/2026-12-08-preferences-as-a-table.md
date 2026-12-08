# Preferences as a table: implementation plan 3 of 4 (#465)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** File > Preferences is built by a new module, `prefsdialog.py`, from one table of groups and rows (key,
label, kind, group, tooltip), so that a new option becomes one row. `MainWindow.setPreference`'s body moves there
too. Every option the program writes or reads is kept at a restart: five are lost today.

**Architecture:** `prefsdialog.GROUPS` and `prefsdialog.ROWS` describe today's dialog exactly. `prefsdialog.build(window)`
lays them out in #479's three columns inside the screen-capped scroll area. `prefsdialog.set_preference(window, key,
value)` is `setPreference`'s body, with what the window does at once kept in two tables, `BEFORE_SAVE` and
`AFTER_SAVE`. `MainWindow.buildPreferences` and `MainWindow.setPreference` stay, one line each, so their 39 callers,
the inventory's handlers and the tests' spies are unchanged. A fingerprint of today's dialog, committed before any
code moves, proves that the new one is the same. `lss_core/preferences.py` gains four `DEFAULTS` keys and an
`OPTIONAL` table for a key that must stay absent until it is chosen.

**Tech Stack:** Python 3 (3.12 here, 3.13 on CI), PyQt5 5.15, pytest with pytest-xdist, `ast` (the keys test).

**Spec:** `docs/superpowers/specs/2026-12-05-shared-image-and-plot-widgets-design.md`, Part C2, "Coordination and
limits" and "Order" (C2 is step 3). Read it, `AGENTS.md`, and `mainwindow.py` `buildPreferences` (2464–2936) and
`setPreference` (3109–3154) before starting. Line numbers are at `2aef20b9`; after a pull, find the methods by name.

## Global Constraints

- **Privacy (binding on every subagent):** never open, list or read anything under `sample_data/` (except
  `sample_data/NX_school`, which is public), `Y:\`, a network drive, or a folder named `private`. Never write a
  local file path (anything like `C:\Users\...`) or a user or account name into any committed file, docstring,
  comment, test, reference file, MANUAL_NOTES entry or commit message: the repository is public. Refer to the
  interpreter as `git config lss.python`.
- **The dialog looks and behaves exactly as today:** the same controls, objectNames, texts, tooltips, order, tab
  order, groups, three columns and screen-capped scroll area, and the same values written. Task 1's fingerprint is
  the check; its reference file is never rewritten in this plan.
- **Rule 1:** never weaken a test. The only test edited in this plan is the stored-file dict of
  `test_gui_preferences.py::test_settings_are_saved_and_read_back`, which gains the four keys Task 4 adds (a
  deliberate change, said in the commit). No assertion is removed or loosened.
- **The inventory and ngui checks:** every control id stays inventoried (`docs/gui/inventory/dialogs.yaml`) and is
  either placed in `ngui/layout.py` or in its `RETIRED`. This plan renames no control, so neither file changes.
  `tests/test_gui_map.py` (with its release test) and `tests/test_ngui.py` run whenever a control's code moves
  (Tasks 2 and 3). **Baseline:** `test_ngui.py::test_window_builds_with_every_placed_control` fails on this PC at
  1908 x 900 against 1440 before any change (display scaling). Don't chase it; it must fail the same way after.
- **Text drawn:** run the GUI tests of each task twice: offscreen (the default) and with `QT_QPA_PLATFORM=windows`,
  because offscreen on this PC draws no text while CI does. Tests must not leak global state:
  `tests/conftest.py` restores matplotlib's rcParams, the numpy error mode, the PILATUS3 reading and the
  preferences file per test; anything else a test changes it puts back with `monkeypatch`.
- **Announce first:** before each task that edits `mainwindow.py`, the controller posts the line ranges below on
  #55. Ranges at `2aef20b9`:
  - Task 2: 46–49 (the import block: `import prefsdialog` and the re-export), 311–375 (`WrappingCheckBox`,
    `FittingScrollArea` leave), 2464–2936 (`buildPreferences` becomes one line);
  - Task 3: 3109–3154 (`setPreference` becomes one line);
  - Tasks 1 and 4 edit no line of `mainwindow.py`.
- **Owned elsewhere:** `lss_core/preferences.py` is shared. Keep `DEFAULTS`, `ENV`, `path()`, `load()` and `save()`
  compatible: keys are only added, none renamed, no default changed. A rename would need a migration and an
  `OUTPUT_DECISIONS` row, so there is none. The controller tells main man before Task 4's push, and gidder too
  (`gid_background_patch` is the GID lane's switch).
- **Not touched:** `TwoDDetector.py`, `lss_core/reflectivity.py`, `lss_core/burn.py`, the `_ref`/`_rrf` writers,
  `lss_core/export.py`, `lss_core/fitcore/`, the CI workflows, `ngui/`, `docs/gui/inventory/`. `tests/conftest.py`
  and `tests/sweep.py` are not edited.
- **Tests:** run only the files a task names, `-n 4` on this PC:
  `"$(git config lss.python)" -m pytest tests/test_x.py -n 4`. The windows run:
  `QT_QPA_PLATFORM=windows "$(git config lss.python)" -m pytest tests/test_x.py -n 4`. Task 1 records which of
  the guard files fail on this PC before any change; a later task may fail only where the baseline did. CI is the
  check of record.
- **Files are CRLF:** patch with the Edit tool, write new files with the Write tool; never a shell heredoc with
  backslash escapes.
- **Commits:** stage files by name; never `git add -A` or `git add .`; never `--no-verify`. Each message ends with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Implementers commit on `gui-local`; they never push,
  switch branches, stash or reset. The controller pushes, in turn with main man and gidder.
- **The trail (rule 11), in the task that makes the change:** Task 4's fix gets a `docs/MANUAL_NOTES.md` section, a
  note (rule 5) and an `OUTPUT_DECISIONS` row (a burn reading can change after a restart). Tasks 1–3 change
  nothing a user sees. No generated file is regenerated (`controls.md`, `inventory.md`, `ngui/inventory_text.py`).

## Rulings made while writing this plan

- **The table lives in `prefsdialog.py`, not in `lss_core/preferences.py`.** The core imports no Qt and is shared,
  and labels and tooltips are the window's text (rule 9). "Kept beside `DEFAULTS`" is met by a test:
  every row's key is in `DEFAULTS`, and every `DEFAULTS` key is a row or is listed in `prefsdialog.NOT_IN_DIALOG`
  with where it is set. Cost if wrong: moving one tuple.
- **`setPreference` stays a `MainWindow` method,** one line calling `prefsdialog.set_preference`. It has 39 callers
  outside the dialog, the inventory names it as the handler of 30 controls, and tests call it.
- **The table's order is the order the controls are made today, which is the tab order:** column 2's groups
  (Absorber foils, Ref Patch, Reflectivity errors, Fluorescence detector), then column 3's, then the Reduction
  options of column 1, with the two Reflectivity combos between Ref Patch and Reflectivity errors (measured,
  offscreen: `nextInFocusChain` of today's dialog). Changing the tab order is the owner's choice, not this plan's.
- **`timeline_env` goes into a new `OPTIONAL` table, not `DEFAULTS`:** absent means "nothing chosen, the file's
  first environment column is drawn", and `''` means "Environment: none, chosen" (#477). A default would make it
  always present, and `test_gui_timeline_live.py` asserts that a cancelled first choice leaves it absent.
- **A fifth key is lost today: `export_legacy`** (Export's "+ legacy" box, #372, 2026-12-07). It is fixed with the
  spec's four. `gid_background_patch` is only read (no control writes it): in `DEFAULTS` the preferences file can
  turn it off, as `docs/manual/06_gid.md` says it does.
- **A control whose key is missing from `window.prefs` shows `DEFAULTS[key]`.** Today the Reduction switches fall
  back to False and Calibrated foils raises. `load()` puts every `DEFAULTS` key into `window.prefs`, so nothing
  shows differently.

---

### Task 1: A fingerprint of today's dialog, before anything moves

**Files:**
- Create: `tests/test_gui_preferences_table.py`
- Create: `tests/reference/preferences_dialog.json` (written by the test from today's code)
- Modify: `docs/TESTING.md` (one row in the commands table, after the `LSS_UPDATE_CRASHES` row)

**Interfaces:**
- Consumes: `MainWindow.buildPreferences()`, the `window`, `qapp` and `recorder` fixtures.
- Produces: `tests/test_gui_preferences_table.py::test_the_dialog_is_the_one_built_by_hand`, which Tasks 2 and 3
  must pass unchanged, and the reference file it reads.

- [ ] **Step 0: Baseline.** Before writing anything, run the guard files offscreen and with
  `QT_QPA_PLATFORM=windows`, and keep both lists of failures for the report:

```bash
"$(git config lss.python)" -m pytest tests/test_gui_preferences.py tests/test_gui_reduction_options.py \
  tests/test_gui_map_preferences.py tests/test_reopen_settings.py tests/test_gui_badges.py \
  tests/test_gui_ref_output.py tests/test_mca_channels.py tests/test_ngui.py tests/test_gui_map.py \
  tests/test_known_ratio_patch.py tests/test_burn_default.py tests/test_gui_timeline_live.py -n 4
"$(git config lss.python)" -m pytest tests/test_gui_map.py -m "release or not release" -n0
```

  Repeat both with `QT_QPA_PLATFORM=windows` in front. For the release test, keep its `Problems:` count and lines:
  later tasks may not add one. Then start the program once with `QT_QPA_PLATFORM=windows` and `LSS_READER_PREFS`
  set to a file in the session's scratch folder (so the real preferences are not touched),
  `"$(git config lss.python)" LSS_Reader.py`, open File > Preferences… and keep a screenshot in the scratch folder,
  never in the repository: Task 2 compares against it.

- [ ] **Step 1: Write the test.** The whole file:

```python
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
```

- [ ] **Step 2: Run it; it fails** because the reference does not exist (`FileNotFoundError`):
  `"$(git config lss.python)" -m pytest tests/test_gui_preferences_table.py -n0`.
- [ ] **Step 3: Write the reference from today's code:**
  `LSS_UPDATE_PREFS_DIALOG=1 "$(git config lss.python)" -m pytest tests/test_gui_preferences_table.py -n0`
  (reported as skipped). Read the file: it must hold no local path, no account name and nothing from a private
  run (only labels, tooltips and the default values). Check by eye that `tab_order` has 43 entries (measured at
  `2aef20b9`, offscreen), that `writes` has 39 (every one of them but `prefScrollArea`, `prefFoilTable` and the two
  `qt_spinbox_lineedit`), that `prefPatchAutoCheckBox`'s `disabled_when_changed` is
  `["prefPatchThresholdSpinBox"]`, and that `prefNguiCheckBox` calls `setNgui`.
- [ ] **Step 4: Run it normally; it passes,** offscreen and with `QT_QPA_PLATFORM=windows`.
- [ ] **Step 5: See it catch a change.** With the Edit tool, change one character of the `prefPatchFoilPriorCheckBox`
  tooltip in `mainwindow.py`, run the test: it fails and names `layout....tooltip`. Swap the two `cols[2]` lines that
  add Layout and Plotting: it fails. Undo both edits with the Edit tool, run it again: it passes.
  `git diff --stat mainwindow.py` shows nothing.
- [ ] **Step 6: The command, in `docs/TESTING.md`'s commands table,** after the `LSS_UPDATE_CRASHES=1 pytest -m sweep`
  row:

```markdown
| `LSS_UPDATE_PREFS_DIALOG=1 pytest tests/test_gui_preferences_table.py -n0` | rewrite the Preferences dialog's fingerprint (`tests/reference/preferences_dialog.json`), only for a deliberate change of the dialog (#465 plan 3) | seconds |
```

- [ ] **Step 7: Commit** `tests/test_gui_preferences_table.py`, `tests/reference/preferences_dialog.json`,
  `docs/TESTING.md`: "Tests: a fingerprint of the Preferences dialog as built by hand, before it moves to a table
  (#465 plan 3)". The report gives the baseline lists of Step 0.

### Task 2: The dialog built from a table, in `prefsdialog.py`

**Files:**
- Create: `prefsdialog.py` (repository root, beside `gidtab.py`, `roipanel.py`, `exportall.py`)
- Create: `tests/test_prefsdialog.py`
- Modify: `mainwindow.py` 46–49 (imports), 311–375 (the two classes leave), 2464–2936 (`buildPreferences`)

**Interfaces:**
- Consumes: from the window: `prefs`, `setPreference(key, value)`, `setMapPreference(key, value)`, `setNgui(on)`,
  `refPatchMethod()`, `refPatchOutput()`, `lowBackground()`, `mcaChannels()`; `lss_core.preferences.DEFAULTS`.
- Produces (Tasks 3 and 4 use exactly these names):

```python
prefsdialog.WrappingCheckBox, prefsdialog.FittingScrollArea   # moved from mainwindow, re-exported there
prefsdialog.Group(title, column, layout, name='', tip='')     # layout: 'vbox', 'grid' or 'form'
prefsdialog.Row(key, kind, group, label='', tip='', name='', items=(), spin=(), cell=(), read='',
                write='setPreference', enabled_by='', wrap=False, build='')
                                                              # kind: 'check', 'combo', 'spin', 'line', 'label', 'custom'
prefsdialog.GROUPS: tuple[Group, ...]                         # in the order each column shows them
prefsdialog.ROWS: tuple[Row, ...]                             # in the order the controls are made (= tab order)
prefsdialog.NOT_IN_DIALOG: dict[str, str]                     # DEFAULTS key -> where the window sets it
prefsdialog.build(window) -> QDialog                          # what buildPreferences returned
MainWindow.buildPreferences(self) -> QDialog                  # return prefsdialog.build(self)
```

- [ ] **Step 1: Write the table's test,** `tests/test_prefsdialog.py` (no window: it reads the table):

```python
"""#465 plan 3 (spec C2): prefsdialog's table is consistent, and kept beside lss_core.preferences.DEFAULTS:
every row's key is a preference, and every preference is a row or says where the window sets it."""
from lss_core import preferences

import prefsdialog

KINDS = ('check', 'combo', 'spin', 'line', 'label', 'custom')


def test_every_row_writes_a_kept_preference_of_its_type():
    for r in prefsdialog.ROWS:
        assert r.kind in KINDS, r
        if r.kind == 'label':
            assert r.key == '' and r.label, r
            continue
        if r.kind == 'custom' and not r.key:              # the foil table: shown, writes nothing
            assert r.build in prefsdialog.BUILDERS, r
            continue
        assert r.key in preferences.DEFAULTS, r.key
        default = preferences.DEFAULTS[r.key]
        if r.kind == 'check':
            assert isinstance(default, bool) and r.label and r.tip and r.name, r.key
        elif r.kind == 'combo':
            assert default in [data for _text, data in r.items] and r.tip and r.name, r.key
        elif r.kind == 'spin':
            assert isinstance(default, float) and len(r.spin) == 5 and r.tip and r.name, r.key
        elif r.kind == 'line':
            assert isinstance(default, str) and r.label and r.tip and r.name, r.key
        else:
            assert r.build in prefsdialog.BUILDERS, r.key
        assert r.write in ('setPreference', 'setMapPreference', 'setNgui'), r.key


def test_every_preference_is_a_row_or_says_where_it_is_set():
    rows = {r.key for r in prefsdialog.ROWS if r.key}
    assert rows.isdisjoint(prefsdialog.NOT_IN_DIALOG)
    assert sorted(rows | set(prefsdialog.NOT_IN_DIALOG)) == sorted(preferences.DEFAULTS)
    assert all(prefsdialog.NOT_IN_DIALOG.values())


def test_groups_rows_and_names_fit_together():
    titles = [g.title for g in prefsdialog.GROUPS]
    assert len(titles) == len(set(titles)) == 9
    assert sorted({g.column for g in prefsdialog.GROUPS}) == [0, 1, 2]         # #479: three columns
    assert {r.group for r in prefsdialog.ROWS} == set(titles)                  # every group holds a row
    names = [r.name for r in prefsdialog.ROWS if r.name]
    assert len(names) == len(set(names)) and all(n.startswith('pref') for n in names)
    grids = {g.title for g in prefsdialog.GROUPS if g.layout == 'grid'}
    made = []
    for r in prefsdialog.ROWS:
        if r.group in grids and r.kind != 'custom':
            assert len(r.cell) in (2, 4), r
        if r.enabled_by:
            assert r.enabled_by in made, r                                     # a check box made before it
        made.append(r.name)
```

- [ ] **Step 2: Run it; it fails** with `ModuleNotFoundError: No module named 'prefsdialog'`.
- [ ] **Step 3: Write `prefsdialog.py`.** `MOVED` below marks a string or a block to paste **verbatim** from
  `mainwindow.py` at the lines named in its comment (at `2aef20b9`): Task 1's fingerprint fails on any character
  changed. Replace `self` by `window` in moved blocks, `QtC` by `Qt`, and `QCheckBox(` by `WrappingCheckBox(`
  (today's `QCheckBox=WrappingCheckBox` rebinding, line 2470).

```python
"""File > Preferences, built from one table (#465 plan 3; spec C2).

GROUPS and ROWS are the dialog: a new option is one Row, and one entry in set_preference's BEFORE_SAVE or
AFTER_SAVE (Task 3) if the window must act on it at once. Its key goes in lss_core.preferences.DEFAULTS (or
OPTIONAL), or it is not kept at a restart (tests/test_preferences_kept.py); a preference set elsewhere in the window
goes in NOT_IN_DIALOG (tests/test_prefsdialog.py).

ROWS are in the order the controls are made, which is the dialog's tab order: column 2's groups, then column 3's,
then column 1's Reduction options (#479 moved the groups, not the order). Short labels; the explanations are in
the tooltips (rule 9).
"""
from dataclasses import dataclass

from PyQt5.QtCore import QRect, QSize, Qt
from PyQt5.QtGui import QPalette
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
                             QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QStyle, QStyleOptionButton, QStyleOptionFocusRect,
                             QStylePainter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from lss_core import absorbers, display
from lss_core import preferences as prefs_store


class WrappingCheckBox(QCheckBox):
    MOVED  # mainwindow.py 311-363: the whole class, docstring and methods


class FittingScrollArea(QScrollArea):
    MOVED  # mainwindow.py 366-375


@dataclass(frozen=True)
class Group:
    title: str           # the QGroupBox's title
    column: int          # 0, 1 or 2 (#479)
    layout: str          # 'vbox', 'grid' or 'form' (a form puts each label above its field)
    name: str = ''       # objectName, and the dialog's attribute of that name
    tip: str = ''


@dataclass(frozen=True)
class Row:
    key: str             # the preference the control writes ('' for a label)
    kind: str            # 'check', 'combo', 'spin', 'line', 'label' or 'custom'
    group: str           # its Group's title
    label: str = ''      # a check box's or a label's text; in a form, the label of a combo, spin or line row
    tip: str = ''
    name: str = ''       # objectName, and the dialog's attribute of that name
    items: tuple = ()    # combo: ((text, data), ...)
    spin: tuple = ()     # spin: (minimum, maximum, step, decimals, suffix)
    cell: tuple = ()     # grid: (row, column) or (row, column, row span, column span)
    read: str = ''       # a window method giving the value shown ('' : window.prefs[key], else DEFAULTS[key])
    write: str = 'setPreference'   # the window method a change calls: setPreference(key, value),
                                   # setMapPreference(key, value), or setNgui(on)
    enabled_by: str = '' # the objectName of a check box, made before, that enables this control
    wrap: bool = False   # label: word wrap
    build: str = ''      # custom: its builder in BUILDERS


GROUPS = (
    Group('Absorber foils', 1, 'vbox'),
    Group('Ref Patch', 1, 'grid'),           # two rows: a column of the dialog is not as wide as the row of four was
    Group('Reflectivity errors', 1, 'vbox'),
    Group('Fluorescence detector', 1, 'grid', tip=MOVED),   # 2640-2643
    Group('Saving', 2, 'vbox', tip=MOVED),                  # 2686-2687
    Group('ORSO header', 2, 'form', tip=MOVED),             # 2720-2722 (F25, #148: the owner the .ort files name)
    Group('Layout', 2, 'vbox'),
    # #415 (owner, 2026-12-03): the maps' resampling on screen and in saved figures (the comment of 2761-2762)
    Group('Plotting', 2, 'form', name='prefPlottingGroup'),
    Group('Reduction options', 0, 'form', name='prefReductionGroup', tip=MOVED),   # 2796-2798
)

ROWS = (
    Row('calibrated_foils', 'check', 'Absorber foils', 'Calibrated foils', name='prefCalibratedCheckBox',
        tip=MOVED),                                          # 2497-2499 (a % format of absorbers' constants)
    Row('', 'custom', 'Absorber foils', build='foil_table'),
    Row('', 'label', 'Absorber foils', '%.2f-%.2f keV' % absorbers.CAL_RANGE_KEV, name='prefFoilRangeLabel',
        tip=MOVED),                                          # 2529-2531
    Row('patch_auto_known_ratio', 'check', 'Ref Patch', 'Known ratio when fit error >', name='prefPatchAutoCheckBox',
        cell=(0, 0), tip=MOVED),                             # 2539-2543
    Row('patch_threshold_percent', 'spin', 'Ref Patch', name='prefPatchThresholdSpinBox', spin=(0.1, 100.0, 0.5, 1, ' %'),
        cell=(0, 1), enabled_by='prefPatchAutoCheckBox', tip=MOVED),   # 2552
    Row('patch_foil_prior', 'check', 'Ref Patch', 'Foil prior', name='prefPatchFoilPriorCheckBox', cell=(1, 0),
        tip=MOVED),                                          # 2556-2562
    Row('patch_between_scans', 'check', 'Ref Patch', 'Between-scan error', name='prefPatchBetweenScansCheckBox',
        cell=(2, 0, 1, 2), tip=MOVED),                       # 2567-2579
    # the Reduction options' two combos are made here, as before #479 moved them (Q-UI-B4): the tab order
    Row('ref_patch_method', 'combo', 'Reduction options', 'Reflectivity patch', name='prefPatchMethodComboBox',
        items=(('Joint fit', 'joint'), ('Legacy fit', 'legacy')), read='refPatchMethod', tip=MOVED),   # 2588-2596
    Row('ref_patch_output', 'combo', 'Reduction options', 'Reflectivity output', name='prefPatchOutputComboBox',
        items=(('Stitched', 'stitched'), ('Every point', 'points'), ('Averaged chain (legacy)', 'averaged')),
        read='refPatchOutput', tip=MOVED),                   # 2602-2613
    Row('', 'label', 'Reflectivity errors', 'One count more per box below', wrap=True),
    Row('ref_low_background', 'spin', 'Reflectivity errors', name='prefLowBackgroundSpinBox',
        spin=(0.0, 100.0, 0.5, 1, ' background counts per box'), read='lowBackground', tip=MOVED),   # 2627-2634
    Row('mca_channels', 'custom', 'Fluorescence detector', build='mca_channels'),
    Row('save_asks_note', 'check', 'Saving', 'Ask for a note on every Save', name='prefSaveNoteCheckBox',
        tip=MOVED),                                          # 2692-2693
    Row('auto_save', 'check', 'Saving', 'Save every reduction automatically', name='prefAutoSaveCheckBox',
        tip=MOVED),                                          # 2699-2703
    Row('restore_workbook_settings', 'check', 'Saving', 'Restore a file\'s settings when it is opened',
        name='prefRestoreSettingsCheckBox', tip=MOVED),      # 2709-2714
    Row('orso_owner_name', 'line', 'ORSO header', 'Name', name='prefOrsoNameLineEdit',
        tip='Written as the owner\'s name in the ORSO header of every .ort file.'),
    Row('orso_owner_affiliation', 'line', 'ORSO header', 'Affiliation', name='prefOrsoAffiliationLineEdit',
        tip='Written as the owner\'s affiliation in the ORSO header of every .ort file.'),
    Row('ngui', 'check', 'Layout', 'ngui (new layout, prototype)', name='prefNguiCheckBox', write='setNgui',
        tip=MOVED),                                          # 2741-2745
    Row('state_badges', 'combo', 'Layout', name='prefBadgesComboBox',
        items=(('State badges: on', 'on'), ('State badges: when not default', 'when_not_default'),
               ('State badges: off', 'off')), tip=MOVED),    # 2754-2757
    Row('map_display', 'combo', 'Plotting', 'Maps on screen', name='prefMapDisplayComboBox',
        items=(('Fast (pixels as they are)', 'fast'), ('Smooth (bicubic)', 'smooth')), write='setMapPreference',
        tip=MOVED),                                          # 2772-2777
    Row('map_export', 'combo', 'Plotting', 'Maps in saved figures', name='prefMapExportComboBox',
        items=(('Smooth (bicubic)', 'smooth'), ('Pixels as they are', 'fast'),
               ('As on screen', display.MAP_EXPORT_AS_SHOWN)), write='setMapPreference', tip=MOVED),   # 2785-2789
    Row('sum_all_legacy_average', 'check', 'Reduction options', 'Sum All: average of normalised frames (legacy)',
        name='prefSumAllLegacyCheckBox', tip=MOVED),         # 2806-2807
    Row('repeats_legacy_average', 'check', 'Reduction options', 'Ref Patch repeats: average (legacy)',
        name='prefRepeatsLegacyCheckBox', tip=MOVED),        # 2809-2810
    Row('gisaxs_raw_counts', 'check', 'Reduction options', 'GISAXS: raw counts (legacy)',
        name='prefGisaxsRawCheckBox', tip=MOVED),            # 2812
    Row('pilatus_ff_legacy', 'check', 'Reduction options', 'PILATUS3: as camserver stored, sqrt errors (legacy)',
        name='prefPilatusFfLegacyCheckBox', tip=MOVED),      # 2814-2823
    Row('ref_keep_saturated', 'check', 'Reduction options', 'Ref Patch: keep points with saturated pixels',
        name='prefRefKeepSaturatedCheckBox', tip=MOVED),     # 2825-2830
    Row('mca_fit_legacy', 'check', 'Reduction options', 'Fluorescence fit: legacy Fit dialog',
        name='prefMcaFitLegacyCheckBox', tip=MOVED),         # 2832-2834
    Row('mca_fit_data_weights', 'check', 'Reduction options', 'Fit lines: data weights (legacy)',
        name='prefMcaFitDataWeightsCheckBox', tip=MOVED),    # 2836-2840
    Row('mca_pymca_beside', 'check', 'Reduction options', 'Fit lines: PyMca beside (SNIP 0.15 keV)',
        name='prefMcaPymcaCheckBox', tip=MOVED),             # 2842-2853
    Row('mca_pymca_each', 'check', 'Reduction options', 'PyMca beside: each spectrum alone',
        name='prefMcaPymcaEachCheckBox', tip=MOVED),         # 2855-2860
    Row('mca_fit_recommended', 'check', 'Reduction options', 'Choose the fit method from the conditions',
        name='prefMcaFitRecommendedCheckBox', tip=MOVED),    # 2863-2883
    Row('burn_legacy_tab', 'check', 'Reduction options', 'Burn test: show the Legacy tab',
        name='prefBurnLegacyCheckBox', tip=MOVED),           # 2885-2886
    Row('worker_processes', 'check', 'Reduction options', 'Fits on worker processes',
        name='prefWorkerProcessesCheckBox', tip=MOVED),      # 2888-2896
)

# the preferences the window sets elsewhere: key -> where (tests/test_prefsdialog.py)
NOT_IN_DIALOG = {
    'ref_qoff_mode': 'Reflectivity tab, the Qoff mode (refQoffModeChanged)',
    'live_on_open': 'the Live box (setupLive)',
    'peak_fit': 'the line cuts\' Fit options dialog (buildCutFitDialog)',
    'mca_fit': 'the MCA Fit options dialog (buildCutFitDialog)',
    'export_orso': 'Reflectivity Export, "+ ORSO" (setupRefCovarianceBox)',
    'live_interval_s': 'nowhere: the default, read by the live updates',
    'burn': 'the burn dialog\'s options (burnOptionsChanged)',
    'select_whole_series': 'the scan list\'s whole-series box (setupSeriesBox)',
    'mca_line_options': 'the MCA Fit options dialog (buildCutFitDialog)',
    'panes_shown': 'the View menu\'s panes (rememberPane)',
    'pil_display': 'the Pilatus frames display (pilSaveDisplay)',
    'fit_residuals': 'the residual panels (setFitResiduals)',
    'plot_options': 'each tab\'s Plot options (setPlotOptions)',
    'export_folder': 'Reflectivity Export\'s folder (saveRefData)',
    'export_all_formats': 'File > Export all (exportAllRun)',
    'mca_range': 'the MCA tab\'s Range field (keepMcaRange)',
    'mca_split': 'the MCA tab\'s splitter (setupMcaLayout)',
}

GROUP = {g.title: g for g in GROUPS}


def _foil_table(window, d, g, gl):
    """The foils' units, nominal and calibrated thicknesses and run-to-run spread (read-only)."""
    MOVED  # mainwindow.py 2501-2526: t=QTableWidget(...) to gl.addWidget(t), QtC -> Qt
    return t


def _mca_channels(window, d, g, gl):
    """The seven elements in a row, All and Centre under them (gl is the group's grid)."""
    MOVED  # mainwindow.py 2645-2684: boxes=[] to d.prefMcaChannelBoxes=boxes (not the group's creation, 2639-2644,
           # nor cols[1].addWidget(g3)); h3 -> gl, g3 -> g, self -> window, QCheckBox( -> WrappingCheckBox(


BUILDERS = {'foil_table': _foil_table, 'mca_channels': _mca_channels}


def _value(window, row):
    """The value a control shows."""
    if row.read:
        return getattr(window, row.read)()
    v = window.prefs.get(row.key, prefs_store.DEFAULTS.get(row.key))
    if row.kind == 'check':
        return bool(v)
    if row.kind == 'spin':
        return float(v)
    if row.kind == 'line':
        return str(v or '')
    return v


def _group(group, d):
    g = QGroupBox(group.title, d)
    if group.name:
        g.setObjectName(group.name)
    if group.tip:
        g.setToolTip(group.tip)
    if group.layout == 'grid':
        return g, QGridLayout(g)
    if group.layout == 'form':
        f = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapAllRows)       # label above its field: a column is not as wide
        return g, f
    return g, QVBoxLayout(g)


def _make(window, d, row, g, gl, made):
    """The control of ``row`` in its group ``g`` (layout ``gl``), its value shown; not yet connected."""
    if row.kind == 'custom':
        return BUILDERS[row.build](window, d, g, gl)
    if row.kind == 'label':
        w = QLabel(row.label, g)
        if row.wrap:
            w.setWordWrap(True)
    elif row.kind == 'check':
        w = WrappingCheckBox(row.label, g)               # long sentences wrap instead of widening a column (#479)
        w.setChecked(_value(window, row))
    elif row.kind == 'combo':
        w = QComboBox(g)
        for text, data in row.items:
            w.addItem(text, data)
        w.setCurrentIndex(max(0, w.findData(_value(window, row))))
    elif row.kind == 'spin':
        w = QDoubleSpinBox(g)
        lo, hi, step, decimals, suffix = row.spin
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setDecimals(decimals)
        w.setSuffix(suffix)
        w.setValue(_value(window, row))
    else:
        w = QLineEdit(_value(window, row), g)
    if row.name:
        w.setObjectName(row.name)
    if row.tip:
        w.setToolTip(row.tip)
    if row.enabled_by:                                   # before the box's own write: the order of today's lambda
        box = made[row.enabled_by]
        w.setEnabled(box.isChecked())
        box.toggled.connect(w.setEnabled)
    if isinstance(gl, QGridLayout):
        gl.addWidget(w, *row.cell)
    elif isinstance(gl, QFormLayout):
        if row.kind in ('check', 'label') or not row.label:
            gl.addRow(w)
        else:
            gl.addRow(row.label, w)
    else:
        gl.addWidget(w)
    return w


def _connect(window, row, w):
    """A change of ``w`` written through the window (looked up when it fires, so a test's spy sees it)."""
    if row.write == 'setNgui':                           # the window's method itself, as before
        w.toggled.connect(window.setNgui)
        return

    def write(value, key=row.key, how=row.write):
        getattr(window, how)(key, value)
    if row.kind == 'check':
        w.toggled.connect(lambda on: write(bool(on)))
    elif row.kind == 'combo':
        w.currentIndexChanged.connect(lambda i: write(str(w.itemData(i))))
    elif row.kind == 'spin':
        w.valueChanged.connect(lambda v: write(float(v)))
    elif row.kind == 'line':
        w.editingFinished.connect(lambda: write(str(w.text()).strip()))


def build(window):
    """The Preferences dialog of ``window`` (a MainWindow): GROUPS and ROWS laid out in three columns in a scroll
    area no larger than the screen, each control showing window.prefs, each change written through the window."""
    d = QDialog(window)
    d.setObjectName('preferencesDialog')
    d.setWindowTitle('Preferences')
    MOVED  # mainwindow.py 2474-2491: the #479 comment, lay, content, body, scroll, cols (unchanged)
    boxes, made = {}, {}
    for row in ROWS:
        if row.group not in boxes:                       # a group is made with its first row
            boxes[row.group] = _group(GROUP[row.group], d)
        g, gl = boxes[row.group]
        w = _make(window, d, row, g, gl, made)
        if row.name:
            made[row.name] = w
    for group in GROUPS:
        g, _gl = boxes[group.title]
        cols[group.column].addWidget(g)
        if group.name:
            setattr(d, group.name, g)
    close = QPushButton('Close', d)
    close.setObjectName('prefClosePushButton')
    close.clicked.connect(d.close)
    for col in cols:
        col.addStretch(1)
    lay.addWidget(close)
    MOVED  # mainwindow.py 2916-2919: every combo sized to a fixed number of characters
    d.prefContent = content
    MOVED  # mainwindow.py 2921-2923: never larger than the screen, both ways
    for row in ROWS:
        if row.name and row.kind in ('check', 'combo', 'spin', 'line'):
            _connect(window, row, made[row.name])
    for name, w in made.items():
        setattr(d, name, w)
    d.prefFoilTable = d.findChild(QTableWidget, 'prefFoilTable')
    d.prefClosePushButton = close
    return d
```

  Notes for the implementer:
  - `_foil_table` sets the table's objectName and tooltip itself, as today; its row has no `name`, so the generic
    code neither names it nor connects it, and `build` sets `d.prefFoilTable` by `findChild`.
  - The ORSO rows connect on `editingFinished` at the end, where today they connected at creation: different
    signals, so no order can change. Likewise the Reduction switches and the low-background spin box.
  - Nothing in `build` reads `QApplication` but the screen (`MOVED` 2921-2923): keep the `QApplication` import.

- [ ] **Step 4: Rewire `mainwindow.py`.**
  - After `import statusprogress` (line 49): `import prefsdialog` and
    `from prefsdialog import WrappingCheckBox, FittingScrollArea   # #479's classes, moved (#465 plan 3); a test imports them from here`.
  - Delete the two classes (311–375). Leave the Qt imports at the top of `mainwindow.py` as they are.
  - `buildPreferences` (2464–2936) becomes:

```python
    def buildPreferences(self):
        """File > Preferences, built from prefsdialog's table (#465 plan 3)."""
        return prefsdialog.build(self)
```

- [ ] **Step 5: Run Task 1's fingerprint and the table's test; both pass:**
  `"$(git config lss.python)" -m pytest tests/test_gui_preferences_table.py tests/test_prefsdialog.py -n0`. If the
  fingerprint fails, its message names the first difference: fix `prefsdialog.py`, never the reference.
- [ ] **Step 6: Run the guards,** offscreen and with `QT_QPA_PLATFORM=windows`: the files of Task 1 Step 0 plus
  `tests/test_gui_preferences_table.py tests/test_prefsdialog.py tests/test_plot_customization.py
  tests/test_gui_workbook.py`, and the release check
  `"$(git config lss.python)" -m pytest tests/test_gui_map.py -m "release or not release" -n0`. Failures only where
  the baseline had them; the release check's `Problems:` no more than at the baseline. Also open the dialog by hand
  once, as in Task 1 Step 0 (the same platform and scratch preferences file), and compare it with that screenshot:
  same columns, same wrapping. The screenshot is never committed.
- [ ] **Step 7: Commit** `prefsdialog.py`, `tests/test_prefsdialog.py`, `mainwindow.py`: "Preferences: the dialog
  built from one table in prefsdialog.py; no control, text or place changes (#465 plan 3)". The controller announces
  `mainwindow.py` 46–49, 311–375 and 2464–2936 on #55 before this task starts.

### Task 3: `setPreference`'s body into `prefsdialog`, with what the window does at once as two tables

**Files:**
- Modify: `prefsdialog.py` (append), `mainwindow.py` 3109–3154 (`setPreference`)
- Test: `tests/test_gui_preferences.py` (one test appended)

**Interfaces:**
- Consumes: from the window: `prefs`, `notify`, `updateBadges`, `setErrorModel`, `errorFields`, `applyMcaFitMode`,
  `experimentLayoutsWindow`, `uipdburn`, `log`, `absfac`, `ui.AbsFacLineEdit`, `absFacFromEnergy`,
  `selectedScanNums`, `specPar`, `mcafhead`, `forgetImageSelection`, `ui.imageListWidget`, `updateMcaImageList`,
  `prefsSaveNoted`.
- Produces:

```python
prefsdialog.set_preference(window, key, value) -> None   # what MainWindow.setPreference did
prefsdialog.BEFORE_SAVE: dict[str, callable]             # key -> effect(window, value), run before the file is written
prefsdialog.AFTER_SAVE: dict[str, callable]              # key -> effect(window, value), run after it
MainWindow.setPreference(self, key, value)               # prefsdialog.set_preference(self, key, value)
```

- [ ] **Step 1: Write the order test** at the end of `tests/test_gui_preferences.py`. Its first half characterises
  today's `setPreference` and passes before the move:

```python
def test_a_preference_acts_before_or_after_it_is_saved_as_before(window, recorder, monkeypatch):
    """#465 plan 3: setPreference's effects moved into prefsdialog run where they ran: the badges before the
    preferences file is written, the absorbers after it; an unchanged value does nothing."""
    order = []
    real = preferences.save
    monkeypatch.setattr(preferences, 'save', lambda p: order.append('save') or real(p))
    monkeypatch.setattr(window, 'updateBadges', lambda: order.append('badges'))
    monkeypatch.setattr(window, 'absFacFromEnergy', lambda: order.append('absorbers'))
    window.setPreference('state_badges', 'off')
    window.setPreference('calibrated_foils', not window.prefs['calibrated_foils'])
    assert order == ['badges', 'save', 'save', 'absorbers']
    window.setPreference('state_badges', 'off')                 # the same value: nothing again
    assert order == ['badges', 'save', 'save', 'absorbers']
    assert any(m.startswith('Absorbers: ') for m in recorder.messages)
    assert recorder.exceptions == []


def test_what_acts_at_once_is_in_two_tables():
    import prefsdialog
    assert set(prefsdialog.BEFORE_SAVE) == {'ref_patch_method', 'state_badges', 'ref_low_background',
                                            'mca_fit_legacy', 'pilatus_ff_legacy', 'worker_processes',
                                            'burn_legacy_tab'}
    assert set(prefsdialog.AFTER_SAVE) == {'calibrated_foils', 'mca_channels'}
    assert set(prefsdialog.BEFORE_SAVE) | set(prefsdialog.AFTER_SAVE) <= set(preferences.DEFAULTS)
```

- [ ] **Step 2: Run them:** the first passes on today's code (the characterisation), the second fails with
  `AttributeError: module 'prefsdialog' has no attribute 'BEFORE_SAVE'`.
- [ ] **Step 3: Append to `prefsdialog.py`** (add `from lss_core import images` to its imports). Each effect is the
  body of one `if key==...:` branch of `setPreference`, moved verbatim with `self` → `window`:

```python
def _badges(window, value):
    window.updateBadges()


def _low_background(window, value):
    if hasattr(window, 'errorFields'):              # #448: the error model takes it at once
        window.setErrorModel()


def _mca_fit_mode(window, value):
    window.applyMcaFitMode()


def _pilatus_reading(window, value):
    images.FLAT_FIELD_EXACT = not value
    ew = getattr(window, 'experimentLayoutsWindow', None)     # its raw frame on the screen: read again now
    raw = getattr(ew, 'pages', {}).get(('reflectivity', 'raw')) if ew is not None else None
    if raw is not None:
        raw.reading_changed()


def _worker_processes(window, value):              # #424: started in the background, or stopped
    from lss_core import procpool
    if value:
        procpool.start(on_ready=lambda state: window.log.info('worker processes: %s', procpool.describe()))
    else:
        procpool.stop()


def _burn_legacy_tab(window, value):
    if getattr(window, 'uipdburn', None) is not None:
        tabs = getattr(window.uipdburn, 'burnTabWidget', None)
        if tabs is not None:
            tabs.setTabVisible(1, bool(value))


def _calibrated_foils(window, value):
    MOVED  # mainwindow.py 3140-3144 (the body of "if key=='calibrated_foils':"), self -> window


def _mca_channels_changed(window, value):
    MOVED  # mainwindow.py 3146-3154 (the body of "if key=='mca_channels':"), self -> window


# what the window does at once when a preference changes, for the dialog and every other caller alike
BEFORE_SAVE = {'ref_patch_method': _badges, 'state_badges': _badges, 'ref_low_background': _low_background,
               'mca_fit_legacy': _mca_fit_mode, 'pilatus_ff_legacy': _pilatus_reading,
               'worker_processes': _worker_processes, 'burn_legacy_tab': _burn_legacy_tab}
AFTER_SAVE = {'calibrated_foils': _calibrated_foils, 'mca_channels': _mca_channels_changed}


def set_preference(window, key, value):
    """MainWindow.setPreference (#465 plan 3): keep ``value`` in window.prefs, act on it (BEFORE_SAVE), write the
    preferences file (a failure is said once a session), then act on what needs the file (AFTER_SAVE). An unchanged
    value does nothing."""
    if window.prefs.get(key) == value:
        return
    window.prefs[key] = value
    if key in BEFORE_SAVE:
        BEFORE_SAVE[key](window, value)
    err = prefs_store.save(window.prefs)
    if err and not getattr(window, 'prefsSaveNoted', False):
        window.prefsSaveNoted = True
        window.notify('Preferences could not be saved (%s); they hold for this session.' % err, title='Preferences')
    if key in AFTER_SAVE:
        AFTER_SAVE[key](window, value)
```

  `prefs_store.save` and `images.FLAT_FIELD_EXACT` are looked up on their modules when they run, as before, so the
  tests' monkeypatches of `lss_core.preferences.save`, `lss_core.images.FLAT_FIELD_EXACT` and `procpool.start`
  still reach them.
- [ ] **Step 4: `setPreference` (3109–3154) becomes:**

```python
    def setPreference(self,key,value):
        """Keep a preference, act on it at once and save it (prefsdialog.set_preference, #465 plan 3)."""
        prefsdialog.set_preference(self,key,value)
```

- [ ] **Step 5: Run,** offscreen and with `QT_QPA_PLATFORM=windows`: `tests/test_gui_preferences.py
  tests/test_gui_preferences_table.py tests/test_prefsdialog.py tests/test_gui_reduction_options.py
  tests/test_gui_badges.py tests/test_mca_channels.py tests/test_gui_map_preferences.py tests/test_reopen_settings.py
  tests/test_ngui.py tests/test_gui_map.py tests/test_gui_timeline_live.py tests/test_gui_timeline_env.py
  tests/test_gui_timeline_dose.py tests/test_burn_default.py`. Failures only where the baseline had them.
- [ ] **Step 6: Commit** `prefsdialog.py`, `mainwindow.py`, `tests/test_gui_preferences.py`: "Preferences:
  setPreference's body in prefsdialog, its effects in two tables, before and after the save (#465 plan 3)". The
  controller announces `mainwindow.py` 3109–3154 on #55 first.

### Task 4: Every preference the program writes or reads is kept at a restart

**Files:**
- Create: `tests/test_preferences_kept.py`
- Modify: `lss_core/preferences.py` (`DEFAULTS` +4 keys, new `OPTIONAL`, `load`, `save`), `prefsdialog.py`
  (`NOT_IN_DIALOG` +4), `tests/test_gui_preferences.py` (the stored dict of `test_settings_are_saved_and_read_back`)
- Trail: `docs/OUTPUT_DECISIONS.md` (one row at the top of "Changes of output"), `docs/MANUAL_NOTES.md` (one section
  at the end), `docs/notes/2026-12-08-preferences-lost-at-restart.md` (new)

**Interfaces:**
- Consumes: `prefsdialog.ROWS`, `prefsdialog.NOT_IN_DIALOG`; `MainWindow.setPreference`.
- Produces: `lss_core.preferences.OPTIONAL: dict[str, type]` (`{'timeline_env': str}`): a key with no default,
  absent until chosen, kept when stored with that type.

- [ ] **Step 1: Write the test,** the whole file:

```python
"""Every preference the program writes or reads is kept at a restart (#465 plan 3, spec C2).

lss_core.preferences.save() writes, and load() reads, only the keys of DEFAULTS and OPTIONAL. A key the window sets
that they lack holds for one session and is gone at the next start: until 2026-12-08, timeline_dose, timeline_env,
burn_estimator_2026_11_28 and export_legacy (gid_background_patch, only read, could not be turned off).

The keys are found in the program's source: every setPreference or setMapPreference call with a literal key, every
<x>.prefs.get / .pop / [...] with one, and prefsdialog's ROWS. A write whose key is in a variable is listed in
VARIABLE with the keys it can be, so a new one fails test_every_write_with_a_variable_key_is_listed.
"""
import ast
import glob
import json
import os

import pytest

from lss_core import preferences

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES = ('lss_core', 'views', 'expgui', 'ngui', 'lss_toolbox')
WRITERS = ('setPreference', 'setMapPreference')
VARIABLE = {                              # (file, enclosing function, the key's expression) -> the keys it can be
    ('mainwindow.py', 'apply', 'pref'): ('peak_fit', 'mca_fit'),          # buildCutFitDialog's Apply
    ('mainwindow.py', 'setMapPreference', 'key'): ('map_display', 'map_export'),
}


def _sources():
    files = glob.glob(os.path.join(ROOT, '*.py'))
    for pkg in PACKAGES:
        files += glob.glob(os.path.join(ROOT, pkg, '**', '*.py'), recursive=True)
    return sorted(files)


def _walk(tree):
    """(the innermost enclosing function's name, node) for every node of ``tree``."""
    stack = [('', tree)]
    while stack:
        fn, node = stack.pop()
        yield fn, node
        inner = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
        stack.extend((inner, child) for child in ast.iter_child_nodes(node))


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _is_prefs(node):
    return isinstance(node, ast.Attribute) and node.attr == 'prefs'         # self.prefs, w.prefs, window.prefs


def _scan():
    """(keys written, keys read, {(file, function, expression)} of the writes with a variable key)."""
    written, read, variable = set(), set(), set()
    for path in _sources():
        with open(path, encoding='utf-8') as f:
            tree = ast.parse(f.read(), path)
        rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
        for fn, node in _walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
                key = _literal(node.args[0])
                if node.func.attr in WRITERS:
                    if key is None:
                        variable.add((rel, fn, ast.unparse(node.args[0])))
                    else:
                        written.add(key)
                elif node.func.attr in ('get', 'pop') and _is_prefs(node.func.value) and key is not None:
                    read.add(key)
            elif isinstance(node, ast.Subscript) and _is_prefs(node.value) and _literal(node.slice) is not None:
                (written if isinstance(node.ctx, ast.Store) else read).add(_literal(node.slice))
    return written, read, variable


def test_every_write_with_a_variable_key_is_listed():
    assert _scan()[2] == set(VARIABLE)


def test_every_key_the_program_writes_or_reads_is_kept():
    import prefsdialog
    written, read, _ = _scan()
    keys = (written | read | {r.key for r in prefsdialog.ROWS if r.key}
            | {k for ks in VARIABLE.values() for k in ks})
    kept = set(preferences.DEFAULTS) | set(getattr(preferences, 'OPTIONAL', {}))
    assert sorted(keys - kept) == []


def _another(value):
    """A value of the type of ``value`` and unlike it."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, float):
        return value + 1.5
    if isinstance(value, str):
        return value + 'x'
    if isinstance(value, list):
        return value + [1]
    if isinstance(value, dict):
        return dict(value, kept=1)
    raise AssertionError('no other value for %r' % (value,))


@pytest.mark.parametrize('key', sorted(preferences.DEFAULTS))
def test_a_changed_value_is_read_back(key, tmp_path, monkeypatch):
    monkeypatch.setenv(preferences.ENV, str(tmp_path / 'p.json'))
    p = preferences.load()
    p[key] = _another(preferences.DEFAULTS[key])
    assert preferences.save(p) is None
    assert preferences.load()[key] == p[key]


def test_an_optional_key_is_absent_until_chosen(tmp_path, monkeypatch):
    """timeline_env (#477): absent, the file's first environment column is drawn; '' is "Environment: none",
    chosen, and is kept as such."""
    monkeypatch.setenv(preferences.ENV, str(tmp_path / 'p.json'))
    assert preferences.OPTIONAL == {'timeline_env': str}
    p = preferences.load()
    assert 'timeline_env' not in p
    assert preferences.save(p) is None and 'timeline_env' not in preferences.load()
    for chosen in ('', 'SurfPress'):
        p['timeline_env'] = chosen
        assert preferences.save(p) is None
        assert preferences.load()['timeline_env'] == chosen
    with open(preferences.path(), 'w') as f:
        json.dump({'timeline_env': 3}, f)                 # the wrong type: dropped, as for any key
    assert 'timeline_env' not in preferences.load()


@pytest.mark.gui
def test_the_window_keeps_them_across_a_restart(window, qapp, recorder, tmp_path):
    from mainwindow import MainWindow
    window.setPreference('timeline_dose', True)
    window.setPreference('burn_estimator_2026_11_28', True)
    window.setPreference('timeline_env', 'SurfPress')
    window.refLegacyCheckBox.setChecked(True)            # Export's "+ legacy" (#372)
    w = MainWindow()                                     # the next start reads the file
    w.directory = str(tmp_path)
    try:
        assert w.prefs['timeline_dose'] is True and w.prefs['burn_estimator_2026_11_28'] is True
        assert w.prefs['timeline_env'] == 'SurfPress'
        assert w.prefs['export_legacy'] is True and w.refLegacyCheckBox.isChecked()
        assert w.prefs['gid_background_patch'] is True   # GID patches in the background unless turned off
    finally:
        w.close()
        w.deleteLater()
        qapp.processEvents()
    assert recorder.exceptions == []
```

- [ ] **Step 2: Run it; it fails:** `test_every_key_the_program_writes_or_reads_is_kept` lists
  `['burn_estimator_2026_11_28', 'export_legacy', 'gid_background_patch', 'timeline_dose', 'timeline_env']`; the
  OPTIONAL and window tests fail on the missing table and keys. If the list differs, stop and report it.
- [ ] **Step 3: Fix `lss_core/preferences.py`.** Append to `DEFAULTS`, before its closing brace:

```python
    # the Timeline tab's Dose box (F107, Q-TL-7): the sx line coloured by the dose received; off by default
    'timeline_dose': False,
    # the burn options were applied since 2026-11-28 (#143): a saved 'stretched' is then the user's choice, not the
    # old default (MainWindow.burnOptions); False until the first Apply
    'burn_estimator_2026_11_28': False,
    # GID: a patchable series selected starts its patch in the background (gidbackground; docs/manual/06_gid.md);
    # no control: False here turns it off
    'gid_background_patch': True,
    # Reflectivity Export, "+ legacy": also the _ref_legacy.txt and _rrf_legacy.txt files (#372; owner, 2026-12-07:
    # a tick box, off by default)
    'export_legacy': False,
```

  After `DEFAULTS`:

```python
# Preferences with no default: absent until the user chooses, because a choice of '' differs from no choice.
# key -> the type a stored value must have to be kept
OPTIONAL = {
    # the Timeline tab's environment column (#477; mainwindow.timelineWork): absent, the file's first environment-like
    # column is drawn; '' the user chose "Environment: none"; a name, that column
    'timeline_env': str,
}
```

  In `load()`, after the `if` that keeps a `DEFAULTS` key, add the branch for `OPTIONAL` (the existing condition is
  unchanged):

```python
        elif k in OPTIONAL and type(v) is OPTIONAL[k]:
            prefs[k] = v
```

  In `save()`, write `OPTIONAL`'s keys too:

```python
            json.dump({k: prefs[k] for k in list(DEFAULTS) + list(OPTIONAL) if k in prefs}, f, indent=1)
```

  And the module docstring's second sentence gains: "A key in OPTIONAL has no default: it is kept once chosen."
- [ ] **Step 4: Say where the four new keys are set,** in `prefsdialog.NOT_IN_DIALOG`:

```python
    'timeline_dose': 'the Timeline tab\'s Dose box (timelineDoseToggled)',
    'burn_estimator_2026_11_28': 'the burn dialog\'s options, with "burn" (burnOptionsChanged)',
    'gid_background_patch': 'nowhere: the preferences file only (gidBackgroundStart reads it)',
    'export_legacy': 'Reflectivity Export, "+ legacy" (setupRefCovarianceBox)',
```

- [ ] **Step 5: The stored file has four more keys.** In `tests/test_gui_preferences.py`
  `test_settings_are_saved_and_read_back`, add to the expected dict, after `'worker_processes': True` (keep every
  other entry):

```python
                      'timeline_dose': False,                               # kept at a restart since #465 plan 3
                      'burn_estimator_2026_11_28': False,                   # the burn options' mark (#143), kept
                      'gid_background_patch': True,                         # GID patches in the background (06_gid.md)
                      'export_legacy': False}                               # Export's "+ legacy" (#372), kept
```

  `timeline_env` is not in it: never chosen, it stays absent. This is the plan's one edit of an existing assertion,
  and it adds to it (rule 1): say so in the commit.
- [ ] **Step 6: Run,** offscreen and with `QT_QPA_PLATFORM=windows`: `tests/test_preferences_kept.py
  tests/test_prefsdialog.py tests/test_gui_preferences.py tests/test_gui_preferences_table.py
  tests/test_known_ratio_patch.py tests/test_burn_default.py tests/test_burn.py tests/test_gui_burn_dose.py
  tests/test_gui_timeline_live.py tests/test_gui_timeline_env.py tests/test_gui_timeline_dose.py
  tests/test_gui_gid_background.py tests/test_gui_background_list.py tests/test_gid_background_frame.py
  tests/test_ngui.py tests/test_reopen_settings.py tests/test_ref_export_golden.py` (its "+ legacy" tests tick the
  box, and the next test must again find it off: `conftest._fresh_preferences` removes the file). All pass but the
  baseline's failures.
- [ ] **Step 7: The trail.**
  - `docs/OUTPUT_DECISIONS.md`, the first row under "Changes of output, with before and after" (after the header
    and `|---|` lines):

```markdown
| 2026-12-08 | **The burn options' "applied since 2026-11-28" mark is kept at a restart** (#465 plan 3; preference `burn_estimator_2026_11_28` now in `lss_core.preferences.DEFAULTS`, False; `MainWindow.burnOptions`). The mark that tells a 'stretched' chosen by the user from the old default saved with other options (#143) was set at every Apply of the burn options but never written to the preferences file, so at the next start the user's 'stretched' read as 'separated' again. A file without the mark still moves an old 'stretched' to 'separated', as before | a user who chose stretched and applied it: after a restart, the GID burn readings of separated → those of stretched, as chosen (the two readings the 2026-11-28 row compares); everyone else: unchanged | #143's rule (the owner, 2026-11-28) as it was meant; found by reading for #465 spec C2; `tests/test_preferences_kept.py` (T) |
```

  - `docs/MANUAL_NOTES.md`, at the end:

```markdown
## Preferences kept between sessions (#465 plan 3, 2026-12-08)

- **Kept at a restart now:** the Timeline tab's Dose box and its Environment column, Export's "+ legacy" box and the
  burn options' estimator once applied held only until the program closed; they are now kept like every other
  preference. Never choosing an Environment column still lets each file show its first one.
- **`gid_background_patch`** (on) is now read from the preferences file, so setting it to false there turns off the
  background GID patch, as the GID chapter says.
- **The Preferences dialog itself is unchanged.** It is built from one table (`prefsdialog.py`): a new option is one
  row there and one key in `lss_core/preferences.py`.
```

  - `docs/notes/2026-12-08-preferences-lost-at-restart.md`:

```markdown
# Five preferences were lost at every restart

- **Date, who:** 2026-12-08, GUI manager (found while doing #465 plan 3, spec C2)
- **Answer:** `lss_core.preferences.save()` writes, and `load()` reads, only the keys of `DEFAULTS`. The window set
  `timeline_dose`, `timeline_env`, `burn_estimator_2026_11_28` and `export_legacy`, and read `gid_background_patch`,
  without those keys being there, so each held for one session. The spec (2026-12-05) named four; `export_legacy`
  came with #372 on 2026-12-07. Four are in `DEFAULTS` now; `timeline_env` is in the new `OPTIONAL` table, because
  its absence ("nothing chosen") differs from `''` ("Environment: none", chosen; #477).
- **How it is known:** reading, then the test `tests/test_preferences_kept.py`, which finds every key the program
  writes or reads in its source and fails on one that is not kept (red before the fix with these five, green after).
- **Numbers that changed** (rule 1): the GID burn readings after a restart, for a user who chose 'stretched'; the
  `OUTPUT_DECISIONS` row of 2026-12-08.
```

- [ ] **Step 8: Commit** `lss_core/preferences.py`, `prefsdialog.py`, `tests/test_preferences_kept.py`,
  `tests/test_gui_preferences.py`, `docs/OUTPUT_DECISIONS.md`, `docs/MANUAL_NOTES.md`,
  `docs/notes/2026-12-08-preferences-lost-at-restart.md`: "Preferences: every key the program writes or reads is
  kept at a restart; five were lost (#465 plan 3)". The body says that `test_settings_are_saved_and_read_back`'s
  stored dict gains the four new keys, and that `lss_core/preferences.py` only gained keys and the `OPTIONAL`
  table. The controller tells main man and gidder before the push.

## Self-review against the spec

- C2 "become `prefsdialog.py`, built from one table (key, label, kind, group, tooltip)": Tasks 2 and 3 (`Row` has
  those five fields first, then what the controls need).
- "A new option becomes one row": `prefsdialog`'s docstring, `test_prefsdialog.py` (a key in `DEFAULTS` without a
  row or a `NOT_IN_DIALOG` entry fails).
- "Fixes four options that `save()` drops": Task 4, with the fifth found (`export_legacy`).
- "Guards: the four test files, and a new test that every key written is kept": run in Tasks 2–4;
  `tests/test_preferences_kept.py`; plus the fingerprint of Task 1, which the spec does not name, for "looks and
  behaves exactly as today".
- "Coordination and limits": announcements and ranges in Global Constraints; nothing in the not-touched list is
  edited; `tests/conftest.py` and `tests/sweep.py` are not edited.
