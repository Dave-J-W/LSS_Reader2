"""The parity table (expgui/parity.py): every control of the old window has a home in the Experiment layout, or is
named as a gap, a write-out moved to File › Export…, or old-GUI-only (the owner, 2026-12-23: the layout becomes the
default window once the old window's functions are hosted in it; redundancy is fine meanwhile, so a control may be
hosted in several places, and "hosted" is checked as "somewhere", not "once").

It fails when an inventory control has no row, when a hosted row names a layout widget that is gone, and when a
write-out control sits on a layout page that is not on the pending list (the owner moves all exporting to a
top-level menu, leaving only Save result buttons on the pages)."""
import glob
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
STATUSES = ('hosted', 'gap', 'export', 'old')


def _inventory():
    """[(file stem, entry)] of docs/gui/inventory/*.yaml, in inventory order."""
    import yaml
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'docs', 'gui', 'inventory', '*.yaml'))):
        with open(path, encoding='utf-8') as f:
            out += [(os.path.splitext(os.path.basename(path))[0], e) for e in yaml.safe_load(f) or []]
    return out


def test_every_live_control_has_one_row():
    """A row for every inventory control that is not removed, and none for a removed or unknown one."""
    from expgui import parity
    live = {str(e['id']) for _f, e in _inventory() if not e.get('removed')}
    removed = {str(e['id']) for _f, e in _inventory() if e.get('removed')}
    assert sorted(live - set(parity.ROWS)) == [], 'no row in expgui/parity.py'
    assert sorted(set(parity.ROWS) & removed) == [], 'a row for a control the inventory has removed'
    assert sorted(set(parity.ROWS) - live - removed) == [], 'a row for a control the inventory lacks'


def test_rows_are_well_formed():
    """Each row is (status, names, note): hosted names one or more layout widgets, a gap names one key of GAPS,
    export and old name nothing; the note says in words what hosts it or what is missing."""
    from expgui import parity
    for cid, row in parity.ROWS.items():
        status, names, note = row
        assert status in STATUSES, cid
        assert isinstance(note, str) and note.strip(), cid
        if status == 'hosted':
            assert names and all(isinstance(n, str) and n for n in names), cid
        elif status == 'gap':
            assert len(names) == 1 and names[0] in parity.GAPS, cid
        else:
            assert names == [], cid
    assert set(parity.GAPS) >= {g[1][0] for g in parity.ROWS.values() if g[0] == 'gap'}


BORROWED = 'GID › Map & cuts (classic)'     # a row's note: hosted by the old pages it borrows, there while borrowed


@pytest.fixture(params=['plain', 'borrowed'])
def layout(request, window, tmp_path, qapp):
    """The Experiment layout opened from a main window, as the View menu opens it (the Session page then hosts the
    main window's Timeline, live). 'plain': with no data, GID › Map & cuts (classic) never opened, the usual state.
    'borrowed': on the public NX file with the main window hidden behind it, as a start shows it, and that tab shown
    once, so that the main window's pages it borrows (#884) are in the layout: their controls are found there, and
    their write-outs must not be."""
    from expgui.window import ExperimentWindow
    if request.param == 'plain':
        w = ExperimentWindow(window, str(tmp_path))
        w.show()
    else:
        if not os.path.exists(NX):
            pytest.skip('NX_school sample data not present')
        window.prefs['gid_background_patch'] = False     # no background GID patch of the 45 frames (20 to 50 s)
        window.openSpecFileNamed(NX)
        window.directory = str(tmp_path)                   # never beside the sample data
        w = window.switchToLayout(keep=False)
        w.timer.stop()
        w.goto('gid', 'classic')
        for _ in range(5):
            qapp.processEvents()
        assert w.pages[('gid', 'classic')].borrowed
    w.goto('session', '')      # the Timeline is moved into the Session page when that page is shown
    qapp.processEvents()
    yield w
    w.close()


def _resolve(w, name):
    """The layout widget a hosted row names: an objectName, or '<experiment>/<stage>:<attribute path>' on a page
    ('session:…' for the Session page)."""
    from PyQt5.QtCore import QObject
    if ':' in name:
        cell, path = name.split(':', 1)
        obj = w.pages[('session', '') if cell == 'session' else tuple(cell.split('/'))]
        for part in path.split('.'):
            obj = getattr(obj, part, None)
            if obj is None:
                return None
        return obj
    return w if w.objectName() == name else w.findChild(QObject, name)


@pytest.mark.gui
def test_every_hosted_widget_is_there(layout):
    """A hosted row whose widget is gone fails: the table may not say "hosted" for something the layout lost. Not
    borrowed, the rows the classic GID tab hosts with the old pages are left out (their widgets are the old GUI's)."""
    from expgui import parity
    borrowed = layout.pages[('gid', 'classic')].borrowed
    gone = sorted('%s -> %s' % (cid, n) for cid, (status, names, note) in parity.ROWS.items() if status == 'hosted'
                  and (borrowed or not note.startswith(BORROWED)) for n in names if _resolve(layout, n) is None)
    assert gone == []


EXPORT_WORDS = re.compile(r'export|save image|save as|save figure|write .*to (a )?file', re.I)


@pytest.mark.gui
def test_no_write_out_on_a_page_but_the_pending_ones(layout):
    """Write-outs go to File › Export… (the owner, 2026-12-23); until that menu was built (gap 4b) the pages' own
    Export buttons were listed in EXPORT_PENDING, which may only shrink: a name on it whose widget is gone fails
    too. Gap 4b emptied it (2026-12-24), so no page button may say export, save image or save as."""
    from PyQt5.QtWidgets import QAbstractButton
    from expgui import parity
    found = sorted({b.objectName() or repr(b.text()) for p in layout.pages.values()
                    for b in p.findChildren(QAbstractButton) if EXPORT_WORDS.search(b.text().replace('&', ''))})
    assert sorted(set(found) - set(parity.EXPORT_PENDING)) == [], 'a write-out on a layout page'
    assert sorted(set(parity.EXPORT_PENDING) - set(found)) == [], 'pending but gone: take it off EXPORT_PENDING'


def test_the_table_in_docs_is_up_to_date():
    sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))
    import parity_table
    with open(parity_table.OUT, encoding='utf-8') as f:
        assert f.read() == parity_table.render(), 'rerun python tests/tools/parity_table.py'
