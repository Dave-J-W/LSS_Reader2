"""Write docs/gui/parity.md: the parity table of the old window and the Experiment layout, as a page to read.

    python tests/tools/parity_table.py           # rewrite the page
    python tests/tools/parity_table.py --check   # exit 1 if it is out of date

The table itself is expgui/parity.py (one row per control of docs/gui/inventory/*.yaml); this page adds the
inventory's label and place to each row, counts the rows by status and lists the gaps with what each lacks.
tests/test_expgui_parity.py fails when the page is out of date.
"""
import collections
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'docs', 'gui', 'parity.md')
STATUS_WORDS = {'hosted': 'hosted', 'gap': 'gap', 'export': 'to File › Export…', 'old': 'old GUI only'}


def _inventory():
    import yaml
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, 'docs', 'gui', 'inventory', '*.yaml'))):
        with open(path, encoding='utf-8') as f:
            out += [(os.path.splitext(os.path.basename(path))[0], e) for e in yaml.safe_load(f) or []]
    return out


def _cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ').strip()


def render():
    sys.path.insert(0, ROOT)
    from expgui import parity
    inv = [(f, e) for f, e in _inventory() if not e.get('removed')]
    rows = parity.ROWS
    by_status = collections.Counter(rows[str(e['id'])][0] for _f, e in inv if str(e['id']) in rows)
    by_gap = collections.Counter(rows[str(e['id'])][1][0] for _f, e in inv
                                 if str(e['id']) in rows and rows[str(e['id'])][0] == 'gap')
    out = ['# Parity: the old window and the Experiment layout (generated; do not edit)', '',
           'Made by `tests/tools/parity_table.py` from `expgui/parity.py` and `docs/gui/inventory/*.yaml`. '
           'The owner decided on 2026-12-23 that the Experiment layout becomes the default window once everything '
           'the old window does is hosted in it. Each control of the old window has one row here.', '',
           '- **hosted:** the layout does its job; the layout widgets that do it are named (a control may be hosted '
           'in more than one place while the two windows overlap).',
           '- **gap:** the layout lacks it yet; the gap says which piece of work brings it in.',
           '- **to File › Export…:** it writes to a file, and File › Export… does not do it yet; all '
           'write-outs move to that one top-level menu (one it does is hosted by `expExportAction`).',
           '- **old GUI only:** it only means something in the old window.', '',
           '`tests/test_expgui_parity.py` fails when a control has no row, when a hosted widget is gone, and when a '
           'write-out sits on a layout page that is not on the pending list.', '',
           '## Count', '', '| status | controls |', '|---|---|']
    out += ['| %s | %d |' % (STATUS_WORDS[s], by_status[s]) for s in ('hosted', 'gap', 'export', 'old')]
    out += ['| all | %d |' % sum(by_status.values()), '', '## Gaps', '', '| gap | controls | what it lacks |',
            '|---|---|---|']
    out += ['| %s | %d | %s |' % (k, by_gap[k], _cell(parity.GAPS[k])) for k in parity.GAPS if by_gap[k]]
    if parity.EXPORT_PENDING:
        out += ['', 'Write-out buttons still on layout pages, waiting for File › Export…: %s.'
                % ', '.join('`%s`' % n for n in parity.EXPORT_PENDING), '']
    else:
        out += ['', 'No write-out button is left on a layout page: File › Export… writes them all (gap 4b).', '']
    last = None
    for f, e in inv:
        if f != last:
            out += ['', '## %s' % f, '', '| control | label | old place | status | layout home or note |',
                    '|---|---|---|---|---|']
            last = f
        cid = str(e['id'])
        status, names, note = rows.get(cid, ('', [], 'no row'))
        home = ', '.join('`%s`' % n for n in names) if status == 'hosted' else (names[0] if status == 'gap' else '')
        out.append('| `%s` | %s | %s | %s | %s |' % (cid, _cell(e.get('label', '')), _cell(e.get('where', '')),
                                                     STATUS_WORDS.get(status, '?'),
                                                     ' — '.join(x for x in (home, _cell(note)) if x)))
    return '\n'.join(out) + '\n'


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    text = render()
    if '--check' in argv:
        with open(OUT, encoding='utf-8') as f:
            return 0 if f.read() == text else 1
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
