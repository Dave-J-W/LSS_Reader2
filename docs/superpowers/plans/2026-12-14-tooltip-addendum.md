# The manual's Addendum: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every control one short tooltip, and move the long explanations into a searchable Addendum. The
Addendum opens from Help › Addendum… and from F1 over a control. It is organised in 14 sections, works as the
glossary too, and is ready to link with the user's manual.

**Architecture:**
- `docs/manual/addendum.md` is the single source of the entries; `docs/manual/glossary.md` stays the glossary.
- `lss_core/addendum.py` (no Qt) parses both.
- `views/addendumtip.py` sets a control's short tooltip, its pointer, and an `addendum` property naming its entry.
- `views/addendumwindow.py` is the window.
- `views/addendumf1.py` is an application-wide F1 filter.
- `tests/test_addendum.py` checks the keys, the links to the manual, and a baseline of still-long tooltips that only
  shrinks.
- The text then moves tranche by tranche.

**Tech Stack:** Python 3, PyQt5 5.15 (`QTextBrowser.setMarkdown`), pytest with the repository's `recorder`, `window`
and `qapp` fixtures.

**Spec:** `docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md` (owner-approved design and sections,
2026-12-14).

## Global Constraints

- **Privacy:** never open, list or read anything under `sample_data/` (except `sample_data/NX_school`, which is
  public), `Y:\`, `Z:\`, `T:\`, a network drive, or a folder named `private`. Never run `tests/test_private_*` in a
  subagent.
- **The repository is public:** never write a local file path (anything like `C:\Users\...`) or a user or account
  name into any committed file, docstring, comment, test, MANUAL_NOTES entry or commit message. Refer to the
  interpreter as `git config lss.python`.
- **Never weaken a test (AGENTS.md rule 1).** An existing test that asserts a phrase of a tooltip whose text moves to
  the Addendum is changed to assert the same phrase in that control's entry:
  `addendum.cached().entries['<key>'].text`. That moves the assertion and does not weaken it. Each such change is
  listed in the task's report.
- **Rule 18:** every issue, pull request or commit number named in a commit message or doc comes with a sentence
  saying what it is.
- **Rule 9 as the owner now wants it:** a tooltip is one short sentence or less. The explanation goes in the
  control's Addendum entry, moved, not rewritten. A sentence dropped as no longer true is listed in the report with
  the reason.
- **Entries:** one per control (owner). Entry titles are the control's on-screen label; when two controls share a
  label, the title adds its place in brackets, e.g. "Range (MCA Fit options)". Keys are lower-case,
  `<area>.<slug>`, stable, and never reused.
- **The pointer's words are free** (owner: "an example, not the literal text"), short, and always name the entry.
  `addendumtip.tip` builds a standard form; pass `more=` only where the standard form reads badly.
- **No output number or control behaviour changes.**
- **Commits:** stage files by name, never `git add -A`. End every commit message with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No push, no branch switch, no stash, no reset in
  subagents.
- **Tests:** `QT_QPA_PLATFORM=offscreen LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest <files> -q -n 4
  -p no:cacheprovider`. Every GUI test asserts `recorder.exceptions == []`.

## File structure

| File | Role |
|---|---|
| `lss_core/addendum.py` (new) | Sections, entries, parsing of `addendum.md` and `glossary.md`, `too_long`, `pointer`, `cached` |
| `docs/manual/addendum.md` (new) | The entries, in 14 sections with their manual chapters |
| `views/addendumtip.py` (new) | `tip(target, short, key, more=None)` |
| `views/addendumwindow.py` (new) | `AddendumWindow`, `open_addendum(key=None)`, `open_manual(name)` |
| `views/addendumf1.py` (new) | `install(app)`, `key_for(widget)` |
| `tests/test_addendum_core.py` (new) | The parser and the helpers, no window |
| `tests/test_addendum.py` (new) | The window, F1, Help menus, coverage, the baseline, the manual links |
| `tests/addendum_long_tooltips.json` (new) | The baseline of tooltips still over the limit; only shrinks |
| `LSS_Reader.py`, `expgui/window.py`, `mainwindow.py` | F1 installed; Help › Addendum… |
| `packaging/lss_reader.spec` | Ship the two Markdown files |
| `tests/tools/dump_tooltips.py` | Two columns: Section, Addendum entry |
| Code that sets tooltips (tranches) | `setToolTip(long)` → `tip(widget, short, key)` |

---

### Task 1: The core: sections, entries, parsing

**Files:**
- Create: `lss_core/addendum.py`
- Test: `tests/test_addendum_core.py`

**Interfaces:**
- Produces:
  - `SECTIONS`: tuple of (number, name);
  - `LIMIT = 150`;
  - `Entry(key, title, section, where, controls, also, text)` and `Section(number, name, manual)`;
  - `Addendum(sections, entries, problems)`;
  - `parse(text, glossary='') -> Addendum`, `load(root=None) -> Addendum`, `cached() -> Addendum` (memoised;
    `cached.cache_clear()`);
  - `too_long(text) -> bool`;
  - `pointer(entry, book) -> str`;
  - `entry_markdown(entry, book) -> str`;
  - `section_markdown(number, book) -> str`;
  - `slug(text) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
"""lss_core.addendum: the manual's Addendum read for the window, the tooltips' pointers and F1 (the spec:
docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md)."""
from lss_core import addendum as A

TEXT = '''# Addendum

## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

<a id="mca.fit-lines"></a>
### Fit lines
<!-- key: mca.fit-lines; controls: mcaFitLinesPushButton; also: 10 -->
*Main window › MCA tab › Fit options*

Fits the line in every selected spectrum. See [Range](#mca.range).

<a id="mca.range"></a>
### Range (MCA Fit options)
<!-- key: mca.range; controls: mcaRangeLineEdit -->
*Main window › MCA tab › Fit options › This fit*

The energy window, in the tab's units.
'''

GLOSSARY = '''# Glossary

| Term | Meaning |
|---|---|
| **absfac** | The absorbers' transmission factor per unit. |
| **absorber setting** (`#A`) | The binary foils in the beam, in units; 0 is none |
'''


def test_sections_are_the_fourteen_of_the_spec():
    assert [n for n, _ in A.SECTIONS] == list(range(1, 15))
    assert dict(A.SECTIONS)[9] == 'Fluorescence line fits' and dict(A.SECTIONS)[14] == 'Glossary'


def test_parse_reads_entries_sections_and_manual_chapters():
    b = A.parse(TEXT, GLOSSARY)
    assert b.problems == []
    e = b.entries['mca.fit-lines']
    assert (e.title, e.section, e.controls, e.also) == ('Fit lines', 9, ('mcaFitLinesPushButton',), (10,))
    assert e.where == 'Main window › MCA tab › Fit options'
    assert e.text.startswith('Fits the line') and '[Range](#mca.range)' in e.text
    assert b.sections[9].manual == ('08_fluorescence.md',)
    assert b.entries['mca.range'].title == 'Range (MCA Fit options)'


def test_the_glossary_is_section_14():
    b = A.parse(TEXT, GLOSSARY)
    g = b.entries['glossary.absorber-setting']
    assert g.section == 14 and g.title == 'absorber setting (`#A`)' and g.text.startswith('The binary foils')
    assert b.entries['glossary.absfac'].section == 14


def test_problems_are_words_not_crashes():
    bad = TEXT.replace('<!-- key: mca.range; controls: mcaRangeLineEdit -->', '') + '\n## 15. Nothing\n'
    b = A.parse(bad, GLOSSARY)
    assert any('Range (MCA Fit options)' in p for p in b.problems)
    assert any('15' in p for p in b.problems)
    assert 'mca.fit-lines' in b.entries


def test_a_key_twice_and_an_anchor_that_differs_are_problems():
    twice = TEXT + TEXT.split('## 9. Fluorescence line fits')[1].replace('mca.range', 'mca.other').replace(
        '<a id="mca.other"></a>', '<a id="mca.wrong"></a>')
    b = A.parse(twice)
    assert any("'mca.fit-lines' twice" in p for p in b.problems)
    assert any('mca.wrong' in p for p in b.problems)


def test_too_long_is_over_the_limit_or_more_than_one_sentence():
    assert not A.too_long('Fits the line in every selected spectrum.')
    assert A.too_long('x' * (A.LIMIT + 1))
    assert A.too_long('Fits the line. Then it draws it.')
    assert not A.too_long('Fits the line (e.g. the strongest) in each spectrum.')


def test_pointer_names_the_entry_and_its_section():
    b = A.parse(TEXT)
    p = A.pointer(b.entries['mca.fit-lines'], b)
    assert "'Fit lines'" in p and 'Fluorescence line fits' in p and 'F1' in p


def test_entry_and_section_markdown():
    b = A.parse(TEXT)
    m = A.entry_markdown(b.entries['mca.fit-lines'], b)
    assert m.startswith('# Fit lines') and 'Main window › MCA tab' in m and 'Also used in: 10.' in m
    s = A.section_markdown(9, b)
    assert '[Fit lines](#mca.fit-lines)' in s and '[08_fluorescence.md](08_fluorescence.md)' in s


def test_load_reads_the_repository_files_without_problems():
    A.cached.cache_clear()
    b = A.cached()
    assert b.problems == []
    assert any(e.section == 14 for e in b.entries.values())          # the glossary is there
```


- [ ] **Step 2: Run them to see them fail**

Run: `"$(git config lss.python)" -m pytest tests/test_addendum_core.py -q -p no:cacheprovider`
Expected: FAIL, `ModuleNotFoundError: No module named 'lss_core.addendum'`.

- [ ] **Step 3: Write the module**

```python
"""The manual's Addendum (docs/manual/addendum.md) and its glossary (docs/manual/glossary.md), read for the reader's
Addendum window, its tooltips' pointers and F1 (the spec: docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md;
owner, 2026-12-14). No Qt. What cannot be read becomes words in ``problems``, never an exception."""
import functools
import os
import re
from dataclasses import dataclass, field

SECTIONS = ((1, 'Opening files and the session'), (2, 'SPEC scan plots and alignment'), (3, 'Pilatus image viewing'),
            (4, 'Reflectivity reduction'), (5, 'GID reduction'), (6, 'Line and area cuts'),
            (7, 'GISAXS, GIXOS and diffuse scattering'), (8, 'MCA spectra viewing'), (9, 'Fluorescence line fits'),
            (10, 'Burn tests, dynamics and dose'), (11, 'Timeline and comparing results'),
            (12, 'Plots and plot options'), (13, 'Scripts, tools and studies'), (14, 'Glossary'))
LIMIT = 150                     # characters of a short tooltip, its pointer left out (the owner: "one sentence or less")
GLOSSARY_SECTION = 14


@dataclass
class Section:
    number: int
    name: str
    manual: tuple = ()


@dataclass
class Entry:
    key: str
    title: str
    section: int
    where: str = ''
    controls: tuple = ()
    also: tuple = ()
    text: str = ''


@dataclass
class Addendum:
    sections: dict = field(default_factory=dict)
    entries: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)


_SEC = re.compile(r'^##\s+(\d+)\.\s+(.+?)\s*$')
_ENT = re.compile(r'^###\s+(.+?)\s*$')
_META = re.compile(r'^<!--\s*(.*?)\s*-->\s*$')
_ANCHOR = re.compile(r'^<a id="([^"]+)"></a>\s*$')
_WHERE = re.compile(r'^\*([^*].*?)\*\s*$')
_GLOSS = re.compile(r'^\|\s*\*\*(?P<term>.+?)\*\*(?P<rest>[^|]*)\|\s*(?P<meaning>.*?)\s*\|\s*$')
_SENTENCE_END = re.compile(r'[.!?](?=\s+[A-Z]|\s*$)')


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def _fields(s):
    out = {}
    for part in s.split(';'):
        if ':' in part:
            k, v = part.split(':', 1)
            out[k.strip()] = v.strip()
    return out


def _list(v):
    return tuple(x.strip() for x in (v or '').split(',') if x.strip())


def _meta(lines, i):
    """The fields of the comment on line ``i``, or None."""
    m = _META.match(lines[i]) if i < len(lines) else None
    return _fields(m.group(1)) if m else None


def parse(text, glossary=''):
    """The Addendum from the text of addendum.md and of glossary.md."""
    book = Addendum({n: Section(n, name) for n, name in SECTIONS})
    lines = (text or '').splitlines()
    sec, cur, body, anchor = None, None, [], None

    def close():
        if cur is None:
            return
        cur.text = '\n'.join(body).strip()
        if cur.key in book.entries:
            book.problems.append('key %r twice' % cur.key)
        else:
            book.entries[cur.key] = cur

    i = 0
    while i < len(lines):
        ln = lines[i]
        m = _SEC.match(ln)
        if m:
            close()
            cur, body, anchor = None, [], None
            n = int(m.group(1))
            if n in book.sections:
                sec = n
                f = _meta(lines, i + 1)
                if f is not None:
                    book.sections[n].manual = _list(f.get('manual'))
                    i += 1
            else:
                sec = None
                book.problems.append('section %d is not one of the 14' % n)
            i += 1
            continue
        m = _ANCHOR.match(ln)
        if m:
            anchor = m.group(1)
            i += 1
            continue
        m = _ENT.match(ln)
        if m:
            close()
            cur, body = None, []
            title = m.group(1)
            f = _meta(lines, i + 1)
            if f is not None:
                i += 1
            if sec is None or not f or not f.get('key'):
                book.problems.append('entry %r has no section or no key' % title)
            else:
                also = tuple(int(x) for x in _list(f.get('also')) if x.isdigit())
                cur = Entry(f['key'], title, sec, controls=_list(f.get('controls')), also=also)
                if anchor is not None and anchor != cur.key:
                    book.problems.append('anchor %r before entry %r' % (anchor, cur.key))
                if i + 1 < len(lines) and _WHERE.match(lines[i + 1]):
                    cur.where = _WHERE.match(lines[i + 1]).group(1)
                    i += 1
            anchor = None
            i += 1
            continue
        if cur is not None:
            body.append(ln)
        i += 1
    close()
    for ln in (glossary or '').splitlines():
        m = _GLOSS.match(ln)
        if not m:
            continue
        term = m.group('term').strip()
        title = (term + ' ' + m.group('rest').strip()).strip()
        key = 'glossary.' + slug(term)
        if key in book.entries:
            book.problems.append('key %r twice' % key)
            continue
        book.entries[key] = Entry(key, title, GLOSSARY_SECTION, text=m.group('meaning'))
    return book


def manual_dir(root=None):
    """docs/manual of the repository, or of the packaged build (its files sit beside lss_core there too)."""
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, 'docs', 'manual')


def load(root=None):
    folder = manual_dir(root)
    texts, problems = [], []
    for name in ('addendum.md', 'glossary.md'):
        try:
            with open(os.path.join(folder, name), encoding='utf-8') as f:
                texts.append(f.read())
        except OSError as e:
            texts.append('')
            problems.append('%s not read: %s' % (name, e.strerror or e))
    book = parse(*texts)
    book.problems[:0] = problems
    return book


@functools.lru_cache(maxsize=1)
def cached():
    return load()


def too_long(text):
    """Over the owner's "one sentence or less": more than LIMIT characters or more than one sentence."""
    t = (text or '').strip()
    return len(t) > LIMIT or len(_SENTENCE_END.findall(t)) > 1


def section_name(number, book):
    s = book.sections.get(number)
    return s.name if s else str(number)


def pointer(entry, book):
    return "More in the Addendum (F1): '%s', %s." % (entry.title, section_name(entry.section, book))


def entry_markdown(entry, book):
    head = '*%d. %s*' % (entry.section, section_name(entry.section, book))
    if entry.where:
        head += ' · ' + entry.where
    out = ['# ' + entry.title, '', head, '', entry.text]
    if entry.also:
        out += ['', 'Also used in: %s.' % ', '.join('%d. %s' % (n, section_name(n, book)) for n in entry.also)]
    return '\n'.join(out)


def section_markdown(number, book):
    s = book.sections[number]
    out = ['# %d. %s' % (s.number, s.name), '']
    if s.manual:
        out += ['Manual: ' + ', '.join('[%s](%s)' % (m, m) for m in s.manual), '']
    for e in sorted((e for e in book.entries.values() if e.section == number), key=lambda e: e.title.lower()):
        out.append('- [%s](#%s)' % (e.title, e.key))
    return '\n'.join(out)
```

- [ ] **Step 4: Create a minimal `docs/manual/addendum.md`** so that `load` finds it. It holds the 14 section
  headings, each with its manual comment, and no entries yet. Take the section-to-chapter table from the spec:

```markdown
# Addendum

[Contents](README.md) · [Glossary](glossary.md)

The explanations behind the reader's tooltips: one entry per control, in the section of the work it serves. In the
reader: Help › Addendum…, or F1 over a control.

## 1. Opening files and the session
<!-- section: 1; manual: 01_window.md, 11_saving.md -->

## 2. SPEC scan plots and alignment
<!-- section: 2; manual: 03_specplot.md -->

## 3. Pilatus image viewing
<!-- section: 3; manual: 04_frames.md, 02_normalisation.md -->

## 4. Reflectivity reduction
<!-- section: 4; manual: 05_reflectivity.md -->

## 5. GID reduction
<!-- section: 5; manual: 06_gid.md, gid_patching.md -->

## 6. Line and area cuts
<!-- section: 6; manual: 07_cuts.md -->

## 7. GISAXS, GIXOS and diffuse scattering
<!-- section: 7; manual: 07_cuts.md, 04_frames.md -->

## 8. MCA spectra viewing
<!-- section: 8; manual: 08_fluorescence.md -->

## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

## 10. Burn tests, dynamics and dose
<!-- section: 10; manual: 09_burn_tests.md -->

## 11. Timeline and comparing results
<!-- section: 11; manual: 10_timeline_compare.md -->

## 12. Plots and plot options
<!-- section: 12; manual: 12_plots.md -->

## 13. Scripts, tools and studies
<!-- section: 13; manual: 13_scripts_tools.md -->

## 14. Glossary
<!-- section: 14; manual: glossary.md -->

The terms are in [the glossary](glossary.md); the reader's Addendum window shows them here.
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `"$(git config lss.python)" -m pytest tests/test_addendum_core.py -q -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add lss_core/addendum.py docs/manual/addendum.md tests/test_addendum_core.py
git commit -m "Addendum: the core that reads the manual's Addendum and glossary (spec 2026-12-14)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: The tooltip helper, the window, F1 and the Help menus

**Files:**
- Create: `views/addendumtip.py`, `views/addendumwindow.py`, `views/addendumf1.py`
- Modify:
  - `LSS_Reader.py` (`create_app`, after the QApplication exists);
  - `expgui/window.py` (`main()` after its QApplication, and `build_menus` for the Help menu);
  - `lss_toolbox/studyview.py` (its standalone `QApplication`, line ~443, the same install);
  - `mainwindow.py` (Help menu, after the Error contributions action is inserted, ~line 479).
- Test: `tests/test_addendum.py`

**Interfaces:**
- Consumes: Task 1's `addendum.cached`, `pointer`, `entry_markdown`, `section_markdown`, `manual_dir`.
- Produces:
  - `addendumtip.tip(target, short, key, more=None)`, which sets the tooltip `short + '\n\n' + pointer` and the
    property `addendum`; `addendumtip.SEP = '\n\n'`;
  - `addendumtip.short_part(tooltip, has_key)`, the text before the pointer;
  - `addendumwindow.AddendumWindow`, `open_addendum(key=None) -> AddendumWindow`, `open_manual(name)`;
  - `addendumf1.install(app)` (idempotent), `addendumf1.key_for(widget)`;
  - QAction objectNames `actionAddendum` (main window) and `expAddendumAction` (Experiment layout), with the menu
    `expHelpMenu`.

- [ ] **Step 1: Write the failing tests** (`tests/test_addendum.py`, first part)

```python
"""The Addendum in the reader: the window, F1, Help › Addendum…, and (Task 3) coverage and the baseline (the spec:
docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md)."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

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


def test_tip_sets_the_short_text_the_pointer_and_the_key(qapp, book, recorder):
    b = QPushButton('One')
    addendumtip.tip(b, 'Does the first thing.', 't.one')
    assert b.toolTip().startswith('Does the first thing.' + addendumtip.SEP)
    assert "'One'" in b.toolTip() and b.property('addendum') == 't.one'
    assert addendumtip.short_part(b.toolTip(), True) == 'Does the first thing.'
    addendumtip.tip(b, 'Short.', 't.one', more='See One.')
    assert b.toolTip() == 'Short.' + addendumtip.SEP + 'See One.'
    assert recorder.exceptions == []


def test_tip_with_an_unknown_key_keeps_the_short_text(qapp, book, recorder):
    b = QPushButton('X')
    addendumtip.tip(b, 'Short.', 'no.such')
    assert b.toolTip() == 'Short.' and b.property('addendum') == 'no.such'   # the coverage test reports the key
    assert recorder.exceptions == []


def test_the_window_lists_sections_shows_entries_follows_links_and_searches(qapp, book, recorder):
    w = addendumwindow.open_addendum('t.one')
    assert w.isVisible() and w.objectName() == 'addendumWindow'
    assert 'The first.' in w.text.toPlainText()
    w._link(__import__('PyQt5.QtCore', fromlist=['QUrl']).QUrl('#t.two'))
    assert 'The second' in w.text.toPlainText()
    w.search.setText('calibration')
    shown = [w.tree.topLevelItem(i) for i in range(w.tree.topLevelItemCount())
             if not w.tree.topLevelItem(i).isHidden()]
    kids = [s.child(j).text(0) for s in shown for j in range(s.childCount()) if not s.child(j).isHidden()]
    assert kids == ['Two']
    assert addendumwindow.open_addendum() is w                        # one window per application
    assert recorder.exceptions == []


def test_a_section_page_links_its_manual_chapters(qapp, book, recorder):
    w = addendumwindow.open_addendum()
    w.show_section(9)
    assert '08_fluorescence.md' in w.text.toPlainText() or '08_fluorescence.md' in w.text.toMarkdown()
    assert recorder.exceptions == []


def test_f1_opens_the_entry_of_the_control_or_its_parent(qapp, book, recorder, monkeypatch):
    opened = []
    monkeypatch.setattr(addendumwindow, 'open_addendum', lambda key=None: opened.append(key))
    addendumf1.install(qapp)
    addendumf1.install(qapp)                                          # idempotent
    b = QPushButton('One')
    addendumtip.tip(b, 'Does the first thing.', 't.one')
    b.show()
    QTest.keyClick(b, Qt.Key_F1)
    plain = QPushButton('Plain')
    plain.show()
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
    acts[i + 1].trigger()
    from expgui.window import ExperimentWindow
    e = ExperimentWindow(None, None, 'experiment', str(tmp_path))
    from PyQt5.QtWidgets import QAction
    a = e.findChild(QAction, 'expAddendumAction')
    a.trigger()
    assert opened == [None, None]
    assert recorder.exceptions == []
```

`ExperimentWindow(parent=None, spec_path=None, hierarchy='experiment', out_dir=None)` opens its mock session when
`spec_path` is None (`expgui/window.py`), so the test needs no SPEC file.

- [ ] **Step 2: Run them to see them fail**

Run: `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest tests/test_addendum.py -q -p no:cacheprovider`
Expected: FAIL on `ImportError: cannot import name 'addendumf1'`.

- [ ] **Step 3: Write `views/addendumtip.py`**

```python
"""A control's short tooltip and its pointer into the manual's Addendum (the spec of 2026-12-14: one sentence or less
on the control, the explanation in its entry, F1 opens it). One place for the pointer's form."""
import logging

from lss_core import addendum

SEP = '\n\n'
log = logging.getLogger(__name__)


def tip(target, short, key, more=None):
    """``target`` (a QWidget or QAction) shows ``short`` and a pointer to the entry ``key``; F1 opens it."""
    book = addendum.cached()
    e = book.entries.get(key)
    if e is None:
        log.warning('Addendum: no entry %r for the tooltip %r', key, short)
        text = short
    else:
        text = short + SEP + (more or addendum.pointer(e, book))
    target.setToolTip(text)
    target.setProperty('addendum', key)
    return text


def short_part(tooltip, has_key):
    """The tooltip without its pointer (the whole of it when the control has no entry)."""
    if has_key and SEP in (tooltip or ''):
        return tooltip.rsplit(SEP, 1)[0]
    return tooltip or ''
```

- [ ] **Step 4: Write `views/addendumwindow.py`**

```python
"""Help › Addendum…: the manual's Addendum in the reader, one window per application (the spec of 2026-12-14). A tree
of the 14 sections with their entries, a search, the entry's text; links move between entries, or open a manual
chapter."""
import os

from PyQt5 import sip
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QLineEdit, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from lss_core import addendum

MANUAL_URL = 'https://github.com/Dave-J-W/LSS_Reader2/blob/main/docs/manual/'
KEY, SECTION = Qt.UserRole, Qt.UserRole + 1
_win = None


class AddendumWindow(QWidget):
    def __init__(self, book=None):
        super().__init__(None, Qt.Window)
        self.setObjectName('addendumWindow')
        self.setWindowTitle('Addendum')
        self.book = book or addendum.cached()
        self.search = QLineEdit()
        self.search.setObjectName('addendumSearch')
        self.search.setPlaceholderText('Search the Addendum')
        self.search.setClearButtonEnabled(True)
        self.tree = QTreeWidget()
        self.tree.setObjectName('addendumTree')
        self.tree.setHeaderHidden(True)
        self.text = QTextBrowser()
        self.text.setObjectName('addendumText')
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._link)
        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.search)
        lay.addWidget(self.tree)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(self.text)
        split.setStretchFactor(1, 3)
        outer = QVBoxLayout(self)
        outer.addWidget(split)
        self.resize(900, 600)
        self._items = {}
        self._fill()
        self.tree.currentItemChanged.connect(self._chosen)
        self.search.textChanged.connect(self._filter)

    def _fill(self):
        for n, s in sorted(self.book.sections.items()):
            top = QTreeWidgetItem(['%d. %s' % (n, s.name)])
            top.setData(0, SECTION, n)
            self.tree.addTopLevelItem(top)
            for e in sorted((e for e in self.book.entries.values() if e.section == n), key=lambda e: e.title.lower()):
                it = QTreeWidgetItem([e.title])
                it.setData(0, KEY, e.key)
                top.addChild(it)
                self._items[e.key] = it

    def _chosen(self, item, _old=None):
        if item is None:
            return
        key = item.data(0, KEY)
        if key:
            self.text.setMarkdown(addendum.entry_markdown(self.book.entries[key], self.book))
        else:
            self.text.setMarkdown(addendum.section_markdown(item.data(0, SECTION), self.book))

    def _filter(self, text):
        t = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            seen = 0
            for j in range(top.childCount()):
                it = top.child(j)
                e = self.book.entries[it.data(0, KEY)]
                hit = not t or t in e.title.lower() or t in e.text.lower()
                it.setHidden(not hit)
                seen += hit
            top.setHidden(bool(t) and not seen)
            top.setExpanded(bool(t) and bool(seen))

    def show_entry(self, key):
        it = self._items.get(key)
        if it is None:
            return False
        it.parent().setExpanded(True)
        self.tree.setCurrentItem(it)
        self._chosen(it)
        return True

    def show_section(self, number):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top.data(0, SECTION) == number:
                self.tree.setCurrentItem(top)
                self._chosen(top)
                return True
        return False

    def _link(self, url):
        s = url.toString()
        if s.startswith('#'):
            self.show_entry(s[1:])
        elif s.startswith('addendum.md#'):
            self.show_entry(s.split('#', 1)[1])
        elif '.md' in s and '://' not in s:
            open_manual(s)
        else:
            QDesktopServices.openUrl(url)


def open_addendum(key=None):
    """Show (or raise) the window, at the entry ``key`` when there is one."""
    global _win
    if _win is None or sip.isdeleted(_win):
        _win = AddendumWindow()
    _win.show()
    _win.raise_()
    _win.activateWindow()
    if key:
        _win.show_entry(key)
    return _win


def open_manual(name):
    """A manual chapter (``name``, e.g. '08_fluorescence.md#fit-lines'): the local file, else its page on GitHub."""
    path = os.path.join(addendum.manual_dir(), name.split('#', 1)[0])
    url = QUrl.fromLocalFile(path) if os.path.exists(path) else QUrl(MANUAL_URL + name)
    QDesktopServices.openUrl(url)
```

- [ ] **Step 5: Write `views/addendumf1.py`**

```python
"""F1 over a control opens its Addendum entry (the spec of 2026-12-14): the widget under the mouse first, else the one
that has the key press; the nearest parent with an entry; with none, the Addendum at its top."""
from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QApplication


def key_for(w):
    while w is not None:
        k = w.property('addendum') if hasattr(w, 'property') else None
        if k:
            return str(k)
        w = w.parentWidget() if hasattr(w, 'parentWidget') else None
    return None


class _F1(QObject):
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_F1 and ev.modifiers() == Qt.NoModifier:
            from views import addendumwindow
            hovered = QApplication.widgetAt(QCursor.pos())
            addendumwindow.open_addendum(key_for(hovered) or key_for(obj if hasattr(obj, 'parentWidget') else None))
            return True
        return False


def install(app):
    f = getattr(app, '_addendumF1', None)
    if f is None:
        f = _F1(app)
        app.installEventFilter(f)
        app._addendumF1 = f
    return f
```

- [ ] **Step 6: Install it and add the Help menu items**
  - `LSS_Reader.create_app`: right after the `QApplication` line, `from views import addendumf1;
    addendumf1.install(app)`.
  - `expgui/window.py` `main()` (after `app = ...`) and `lss_toolbox/studyview.py` (after its `QApplication`): the
    same two lines.
  - `mainwindow.py`, after `self.actionErrorContributions=act` (~line 482):

```python
        # the manual's Addendum, beside Documentation (owner, 2026-12-14; spec 2026-12-14-tooltip-addendum-design)
        act=QAction('Addendum...',self)
        act.setObjectName('actionAddendum')
        act.setToolTip('The explanations behind the tooltips, one entry per control, with the glossary. F1 over a '
                       'control opens its entry.')
        acts=self.ui.menuHelp.actions()
        i=acts.index(self.ui.actionDocumentation)
        if i+1<len(acts):
            self.ui.menuHelp.insertAction(acts[i+1],act)
        else:
            self.ui.menuHelp.addAction(act)
        act.triggered.connect(lambda: __import__('views.addendumwindow',fromlist=['x']).open_addendum())
        self.actionAddendum=act
```

  - `expgui/window.py` `build_menus`, at the end:

```python
        h = self.menuBar().addMenu('&Help')
        h.setObjectName('expHelpMenu')
        h.setToolTipsVisible(True)
        ad = QAction('&Addendum…', self)
        ad.setObjectName('expAddendumAction')
        ad.setToolTip('The explanations behind the tooltips, one entry per control, with the glossary. F1 over a '
                      'control opens its entry.')
        ad.triggered.connect(lambda: __import__('views.addendumwindow', fromlist=['x']).open_addendum())
        h.addAction(ad)
```

  Don't use the `lambda: open_addendum()` binding at import time. Tests monkeypatch
  `addendumwindow.open_addendum`, so the action must look it up when it fires.

- [ ] **Step 7: Run the tests**

Run: `QT_QPA_PLATFORM=offscreen LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_addendum.py
tests/test_addendum_core.py tests/test_expgui_align.py -q -n 4 -p no:cacheprovider`
Expected: all pass.

- [ ] **Step 8: Commit**

```bash
git add views/addendumtip.py views/addendumwindow.py views/addendumf1.py tests/test_addendum.py LSS_Reader.py expgui/window.py lss_toolbox/studyview.py mainwindow.py
git commit -m "Addendum: Help > Addendum..., the window, F1 over a control, and the tooltip helper" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Coverage, the baseline that only shrinks, the manual links, packaging, docs

**Files:**
- Modify: `tests/test_addendum.py` (append), `tests/tools/dump_tooltips.py`, `packaging/lss_reader.spec`,
  `docs/MANUAL_NOTES.md`, `docs/manual/README.md`
- Create: `tests/addendum_long_tooltips.json` (generated), `docs/notes/2026-12-14-tooltip-addendum.md`

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces:
  - `tests/test_addendum.py::collect(window, qapp, tmp_path)`, which returns rows `(window title, where,
    objectName, label, tooltip, key)` for every control. It covers the main window, the dialogs `dump_tooltips`
    builds (Preferences, GID worksheet, Burn test, Plot options), the Experiment layout window with its pages, and
    the menus' QActions;
  - the baseline file format: a sorted JSON list of strings `"<window> | <where> | <objectName> | <label>"`.

- [ ] **Step 1: Append the tests**

```python
import json
import os
import re

from views.addendumtip import short_part

BASELINE = os.path.join(os.path.dirname(__file__), 'addendum_long_tooltips.json')


def _dump():
    """tests/tools/dump_tooltips.py as a module, without putting tests/tools on sys.path (its import has no side
    effects once Task 3 Step 3 moves them into _setup())."""
    import importlib.util
    path = os.path.join(os.path.dirname(__file__), 'tools', 'dump_tooltips.py')
    spec = importlib.util.spec_from_file_location('dump_tooltips', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect(window, qapp, tmp_path):
    """Every control's (window, where, objectName, label, tooltip, key), as tests/tools/dump_tooltips.py lists them."""
    from PyQt5.QtWidgets import QAction, QWidget
    D = _dump()
    out = []

    def add(top, title):
        for w in [top] + top.findChildren(QWidget):
            tip = w.toolTip()
            if tip:
                k = w.property('addendum')
                out.append((title, D._where(w, top), w.objectName(), D._label(w), tip, str(k) if k else None))
        for a in top.findChildren(QAction):
            if a.toolTip() and a.toolTip().replace('&', '') != a.text().replace('&', ''):
                k = a.property('addendum')
                out.append((title, 'menus', a.objectName(), a.text().replace('&', ''), a.toolTip(),
                            str(k) if k else None))

    add(window, 'Main window')
    for build, title in ((window.buildPreferences, 'Preferences'), (window.buildGIDWorksheet, 'GID worksheet'),
                         (window.buildBurnDialog, 'Burn test'), (window.showPlotOptions, 'Plot options')):
        d = build()
        if d is not None:
            add(d, title)
    from expgui.window import ExperimentWindow
    add(ExperimentWindow(None, None, 'experiment', str(tmp_path)), 'Experiment layout')
    return out


def _long(rows):
    found = set()
    for title, where, name, label, tooltip, key in rows:
        if tooltip and A.too_long(short_part(tooltip, bool(key))):
            found.add('%s | %s | %s | %s' % (title, where, name, label))
    return sorted(found)


def test_every_key_exists_and_every_long_tooltip_is_in_the_baseline(window, qapp, recorder, tmp_path):
    A.cached.cache_clear()
    book = A.cached()
    rows = collect(window, qapp, tmp_path)
    missing = sorted({r[5] for r in rows if r[5] and r[5] not in book.entries})
    assert missing == [], 'tooltips point at entries the Addendum lacks: %s' % missing
    names = {r[2] for r in rows if r[2]}
    orphans = sorted(e.key for e in book.entries.values()
                     if e.section != A.GLOSSARY_SECTION and e.controls and not set(e.controls) & names)
    assert orphans == [], 'entries whose controls are not found: %s' % orphans
    now = _long(rows)
    if os.environ.get('LSS_UPDATE_ADDENDUM') == '1':
        with open(BASELINE, 'w', encoding='utf-8') as f:
            json.dump(now, f, indent=0, ensure_ascii=False)
            f.write('\n')
    with open(BASELINE, encoding='utf-8') as f:
        base = json.load(f)
    new = sorted(set(now) - set(base))
    assert new == [], 'tooltips over one sentence that are not in the baseline (shorten them): %s' % new[:20]
    fixed = sorted(set(base) - set(now))
    assert fixed == [], ('the baseline lists tooltips now short; regenerate it with LSS_UPDATE_ADDENDUM=1 '
                         '(it only shrinks): %s' % fixed[:20])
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
```

- [ ] **Step 2: Generate the baseline and run**

```bash
LSS_UPDATE_ADDENDUM=1 QT_QPA_PLATFORM=offscreen LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_addendum.py -q -p no:cacheprovider -k baseline
QT_QPA_PLATFORM=offscreen LSS_TEST_SCREEN=portrait "$(git config lss.python)" -m pytest tests/test_addendum.py tests/test_addendum_core.py -q -n 4 -p no:cacheprovider
```

Expected: the baseline lists about 300 rows; all tests pass. Report the count.

- [ ] **Step 3: `tests/tools/dump_tooltips.py`.**
  - First make importing it free of side effects. Move its module-level `os.chdir(ROOT)`, `sys.path.insert` and
    `os.environ` lines into a function `_setup()`, called first in `main()` (its Qt imports all happen inside
    functions). `collect` imports the module, and must not change the test process's working directory, log
    folder or preferences file.
  - Do this step before Step 2's run.
  - Then add two columns, "Section" and "Addendum entry". They come from
  the widget's or QAction's `addendum` property through `addendum.cached()`, and are empty when the control has
  none. Don't regenerate `docs/manual/controls.md`: that is done only before a release (AGENTS.md rule 11).

- [ ] **Step 4: Packaging.** In `packaging/lss_reader.spec`, after the `fit_rules.json` line, add:

```python
datas += [(os.path.join(ROOT, 'docs', 'manual', name), os.path.join('docs', 'manual'))
          for name in ('addendum.md', 'glossary.md')]
```

- [ ] **Step 5: Docs.**
  - `docs/MANUAL_NOTES.md`: a section "## Help › Addendum… and F1 (2026-12-14)". It says what the window holds,
    that F1 over a control opens its entry, that tooltips are being shortened tranche by tranche, and the caveat
    that menu items have the pointer only.
  - `docs/manual/README.md`: a contents row for the Addendum beside the glossary.
  - `docs/notes/2026-12-14-tooltip-addendum.md`: the owner's request and answers, in their words from the spec,
    with how each is known ("owner").

- [ ] **Step 6: Commit**

```bash
git add tests/test_addendum.py tests/addendum_long_tooltips.json tests/tools/dump_tooltips.py packaging/lss_reader.spec docs/MANUAL_NOTES.md docs/manual/README.md docs/notes/2026-12-14-tooltip-addendum.md
git commit -m "Addendum: coverage test, the baseline of long tooltips that only shrinks, manual links, packaging" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Tasks 4–9: The tranches, moving the text

Every tranche follows **the same procedure**, over its own rows of `tests/addendum_long_tooltips.json`. The rows are
selected by window and "where":

1. **List the tranche's rows** from the baseline. For each row, find the code that sets the tooltip, by grepping the
   first words of the tooltip as the window shows it. The candidates are `setToolTip(…)`, a `*TIP*` constant in a
   tips module, or a table of (control, text).
2. **Write the entry** in `docs/manual/addendum.md`, in its section, alphabetical by title:
   - the anchor `<a id="<key>"></a>`, the `### <title>` heading, and the comment `<!-- key: <key>; controls:
     <objectName>[, …]; also: <n>[, …] -->`;
   - the italic where-line;
   - the old tooltip's full text, moved, and edited only so that it reads on its own: the subject named where the
     tooltip relied on the control; "this" → the control's name. Tooltips built with `%` formatting move with their
     constant words; the varying part stays in the short tooltip.

   Choose the section by the work the control serves. Start from `docs/gui/workflows.yaml`, where the control's
   objectName appears in a step's `controls:` list; the workflow's id gives the section:

   | Workflow ids | Section |
   |---|---|
   | session, shared.* | 1 |
   | alignment | 2 |
   | frames-look, shared.frames, shared.absorber | 3 |
   | reflectivity, day-ref, burn-ref (reduction steps) | 4 |
   | gid | 5 |
   | cuts | 6 |
   | gisaxs | 7 |
   | mca-look | 8 |
   | xfntr, exafs, burn-fluo (line steps) | 9 |
   | burn-* (judging steps) | 10 |
   | shared.timeline | 11 |
   | flex-plot | 12 |
   | shared.script | 13 |

   Use the tab otherwise. Add the other sections that use the control as `also:`.
3. **Shorten the tooltip:** `addendumtip.tip(widget, '<one sentence or less: what it does>', '<key>')`, replacing
   the `setToolTip` call. For a tips-module constant, replace the constant with the short sentence, and call `tip`
   where it is set. Where one constant serves several controls, each control gets its own entry (owner: one per
   control) and its own `tip` call. The entries may link each other instead of repeating the text.
4. **Tests that quoted the moved words:** find them with `grep -rn "<distinctive phrase>" tests/`. Make each assert
   the phrase in `addendum.cached().entries['<key>'].text` instead (Global Constraints), and list them in the report.
5. **Regenerate the baseline** with `LSS_UPDATE_ADDENDUM=1` (Task 3, Step 2). It must only lose rows. A row that
   stays long in this tranche on purpose gets a line in the report saying why.
6. **Run** `tests/test_addendum.py`, `tests/test_addendum_core.py`, and the GUI tests of the tranche's area
   (`tests/test_gui_<area>*.py`, `tests/test_expgui_*.py` for Task 8). All green.
7. **Report:** rows moved, entries written, any sentence dropped and why, tests changed, and the baseline count
   before and after.
8. **Commit:** `Addendum tranche <n>: <area> (<k> tooltips moved)`, with the Co-Authored-By line.

| Task | Tranche | Baseline rows (window › where) | Sections |
|---|---|---|---|
| 4 | The session and image viewing | Main window: menus, the scan and frame lists, panes, status bar, preferences and Preferences dialog; SpecPlot tab; frames, colour scale, ROIs, absorbers | 1, 2, 3 |
| 5 | Reflectivity and GID | Main window › Reflectivity, Ref Patch; GID tab, GID worksheet; cut dialog; GISAXS controls | 4, 5, 6, 7 |
| 6 | MCA and fluorescence | Main window › MCA tab: spectra, Fit options and the preset panel (`views/mcapresettips.py`), Fit lines, per-element views, XFNTR, EXAFS | 8, 9 |
| 7 | Time, plots and scripts | Burn test dialog, Dynamics, Timeline, Compare, Plot and 2D_Plot tabs, Plot options, script pane, Tools menu, error contributions window | 10, 11, 12, 13 |
| 8 | The Experiment layout | Experiment layout: its five experiments' pages and menus. Reuse the main window's entry key where the control is the same idea, adding the page's objectName to that entry's `controls` | all |
| 9 | Tools and Studies windows | Add `lss_toolbox.window.ToolsWindow` and `lss_toolbox.studyview.StudiesWindow` to `collect` (built as their own tests build them), generate their rows, then move them | 13 |

Task 6 needs extra care: `views/mcapresettips.py` already holds the preset panel's words apart from its logic. Move
its long `*_TIP` texts into entries, and keep the short sentences there.

---

### Task 10: Finish: the manual-pass issue, the rule, the push

**Files:** none in the code; GitHub only.

- [ ] **Step 1: File the manual-pass issue** (labels `task`, `lane:gui`). It covers, once the manual is written or
  rewritten:
  - replacing quoted tooltip text in its chapters with links `addendum.md#<key>`;
  - a "see the Addendum" line where a chapter walks through a tab;
  - checking the section-to-chapter table.

  Quote the owner's "Addendum and manual will need to be integrated sensibly once manual is written. Plan for that
  but do not write manual in this task."
- [ ] **Step 2: Ask main man on #55** (one notice, rule 18) to word AGENTS.md rule 9 as the owner now wants it: a
  short tooltip, one sentence or less, with the explanation in the control's Addendum entry.
- [ ] **Step 3: Final checks:**
  - the quick tests of every touched area;
  - `pytest -m slow -k "mca or gid or refl"` only if a tranche changed code paths beyond tooltips (it shouldn't);
  - the scan gate on HEAD and on the squash;
  - `gh run list` first; then push to `claude/gui`, open the pull request with auto-merge, and bind it.
- [ ] **Step 4: Report** on the Addendum's task issue: the baseline count from start to end, with links to the
  window's screenshots (local only if they show private data; take them on NX school).

## Self-review

- **Spec coverage:**
  - the sections and the manual chapters (Task 1);
  - the helper, the window, F1, and Help in both windows (Task 2);
  - coverage, the baseline that only shrinks, the manual links, packaging, MANUAL_NOTES, the note (Task 3);
  - the move by area (Tasks 4–9);
  - the manual-pass issue and the rule-9 wording (Task 10).
  - Not covered by design: images in entries, translations.
- **Placeholders:** the tranche tasks give a procedure rather than code, because their content is the existing
  tooltip text, found by the procedure. Every machinery step has its code.
- **Type consistency:**
  - `addendum.cached()`, `Entry.key/.title/.section/.where/.controls/.also/.text` and `Section.manual` are used the
    same way in Tasks 1–3;
  - `addendumtip.SEP` and `short_part` (Task 2) are used by Task 3;
  - `open_addendum(key=None)` is patched by name in the tests and looked up at trigger time.
