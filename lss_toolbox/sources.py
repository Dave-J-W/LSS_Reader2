"""What data a Tools item needs, and how the user's choice becomes its
arguments (owner, 2026-12-02: "Package them so that they work without
selecting a directory if possible (because they have a synthetic data
demo), include sample data with the built LSS reader distribution and use
that too, if a local data folder is needed for a large tranche of data then
make that obvious in the GUI so user can select either a spec file or a
top-level folder with all the archived data").

Every item has one **need**, read from the catalogue and the script's own
parser (never typed by hand, so it cannot drift):

- ``NONE``: synthetic data made by the run; nothing to choose.
- ``SAMPLE``: the sample data shipped with the reader (the public NX school
  file, ``sample_data/``) or tables committed beside the code; nothing to
  choose.
- ``ONE``: one SPEC file; the shipped sample by default, or one the user
  picks.
- ``MANY``: SPEC files, or a top-level folder searched below for them
  (an archive); the shipped sample by default where the script has one.
- ``ABSENT``: data that is not distributed (the owner's private sets);
  such items are not offered in the packaged build.

A **choice** is one of ``SAMPLE_CHOICE`` (the shipped sample), ``FILES``
(SPEC files the user picked) or ``FOLDER`` (a top-level folder). The
window offers the choices ``choices(item, spec)`` returns, and
``arguments(item, spec, choice, paths)`` gives the form values (option ->
text) or the free-text arguments that carry it. GUI-free.
"""
import os
import shlex

from . import ROOT, catalog

NONE, SAMPLE, ONE, MANY, ABSENT = 'none', 'sample', 'one', 'many', 'absent'
SAMPLE_CHOICE, FILES, FOLDER = 'sample', 'files', 'folder'

LABELS = {
    NONE: 'Synthetic data, made by the run',
    SAMPLE: 'The sample data shipped with the reader',
    ONE: 'A SPEC file',
    MANY: 'SPEC files or an archive folder',
    ABSENT: 'Data not distributed with the reader',
}
TIPS = {
    NONE: 'The run makes its own data with a known truth; nothing to choose.',
    SAMPLE: 'The run reads the public NX school data (sample_data/ beside the program) or tables committed with '
            'the code; nothing to choose.',
    ONE: 'The shipped NX school file by default; choose another SPEC file to run it on your data.',
    MANY: 'The shipped NX school file by default; choose SPEC files, or a top-level folder: every SPEC file '
          'below it is used (an archive of a whole run).',
    ABSENT: "The run reads the owner's private data, which is not distributed; it is offered only in a source "
            'checkout that holds them.',
}
CHOICE_LABELS = {SAMPLE_CHOICE: 'Shipped sample (NX school)', FILES: 'SPEC file…', FOLDER: 'Archive folder…'}

# Windows limits a command line to 32767 characters; an archive expanded into file names must stay below it
MAX_COMMAND = 30000


def sample_spec(root=None):
    """The shipped sample SPEC file (absolute path), or None when it is not
    beside the program."""
    p = os.path.join(root or ROOT, catalog.NX)
    return p if os.path.isfile(p) else None


def is_spec(path):
    """A SPEC data file: its first line starts with '#F' (the file name
    record every SPEC file begins with)."""
    try:
        with open(path, 'rb') as f:
            return f.read(2) == b'#F'
    except OSError:
        return False


def spec_files(paths):
    """SPEC files among ``paths``: files as given (when they are SPEC
    files), folders searched below (hidden folders skipped), in sorted
    order, each once."""
    out, seen = [], set()

    def add(p):
        q = os.path.abspath(p)
        if q not in seen and is_spec(q):
            seen.add(q)
            out.append(p)
    for p in paths:
        if os.path.isdir(p):
            for d, dirs, names in os.walk(p):
                dirs[:] = sorted(x for x in dirs if not x.startswith('.'))
                for n in sorted(names):
                    if not n.startswith('.'):
                        add(os.path.join(d, n))
        else:
            add(p)
    return out


def _action(item, spec):
    from . import runner
    if not item.spec_option or item.spec_option == 'free' or not spec or not spec.get('actions'):
        return None
    try:
        return runner.action_for(runner.effective(spec, item.subcommand), item.spec_option)
    except KeyError:
        return None


def takes_many(item, spec):
    """Whether the item's SPEC option accepts several files (nargs + or *,
    an append option, or a positional list)."""
    a = _action(item, spec)
    if a is None:
        return False
    return a['kind'] == 'append' or a['nargs'] in ('+', '*') or (isinstance(a['nargs'], int) and a['nargs'] > 1)


def need(item, spec=None):
    """The item's data need (``NONE``, ``SAMPLE``, ``ONE``, ``MANY`` or
    ``ABSENT``); ``spec``: its parser (``introspect``), which tells one file
    from several."""
    if not item.runnable:
        return SAMPLE if item.kind == 'external' else NONE
    if item.spec_option:
        return MANY if takes_many(item, spec) else ONE
    if item.data == 'private':
        return ABSENT
    if item.data == 'synthetic':
        return NONE
    return SAMPLE


def choices(item, spec=None, root=None):
    """The data choices the window offers for this item, the default first:
    the shipped sample (where it is beside the program and the item has a
    default that reads it), SPEC files, and an archive folder (items that
    take several files)."""
    n = need(item, spec)
    if n not in (ONE, MANY):
        return ()
    out = []
    if item.data != 'private' and sample_spec(root):
        out.append(SAMPLE_CHOICE)
    out.append(FILES)
    if n == MANY:
        out.append(FOLDER)
    return tuple(out)


def arguments(item, spec, choice, paths=(), free=None):
    """How ``choice`` reaches the script. Returns ``(values, free)``:
    ``values`` the form values to set (option -> text; '' restores the
    item's default), ``free`` the new free-text arguments (or None: leave
    them). ``paths``: the files or the folder the user picked. A folder is
    passed as it is to a script that searches folders itself
    (``Tool.takes_folders``), else expanded into its SPEC files. Raises
    ValueError with a message for the user when the choice cannot be
    carried (no SPEC file in the folder, too many for one command line)."""
    paths = [p for p in paths if p]
    if choice == SAMPLE_CHOICE:
        if item.spec_option == 'free':
            return {}, item.free
        return {item.spec_option: _default_text(item)}, None
    if not paths:
        raise ValueError('Choose a SPEC file or a folder first.')
    if choice == FOLDER and not item.takes_folders:
        files = spec_files(paths)
        if not files:
            raise ValueError('No SPEC file below %s.' % ', '.join(paths))
    elif choice == FOLDER:
        files = list(paths)
    else:
        files = [p for p in paths if is_spec(p)]
        if not files:
            raise ValueError('%s is not a SPEC file (its first line does not start with #F).' % paths[0])
    if item.spec_option == 'free':
        rest = shlex.split(free if free is not None else item.free)[1:]
        return {}, ' '.join(shlex.quote(x) for x in [files[0]] + rest)
    if not takes_many(item, spec):
        files = files[:1]
        a = _action(item, spec)
        if a is None or a['options']:
            # one value of an option with a flag: the runner passes the field's text as one argument, unsplit,
            # so it must not be quoted (shlex.quote quotes every Windows path, for its backslashes: the script
            # got "'C:\...'"; measured on the owner's PC 2026-12-02). A positional's text is split back by
            # shlex, which keeps quoted backslashes and spaces, so it stays quoted
            return {item.spec_option: files[0]}, None
    text = ' '.join(shlex.quote(x) for x in files)
    if len(text) > MAX_COMMAND:
        raise ValueError('%d SPEC files are too many for one run (the command line would hold %d characters); '
                         'choose a smaller folder.' % (len(files), len(text)))
    return {item.spec_option: text}, None


def _default_text(item):
    v = item.defaults.get(item.spec_option)
    if v is None:
        return ''
    if isinstance(v, (list, tuple)):
        return ' '.join(shlex.quote(str(x)) for x in v)
    return str(v)


def offered(item, packaged):
    """Whether the Tools menu offers the item: everything in a source
    checkout; in the packaged build only what runs from what is shipped
    (no private data unless the user gives the files, no checks of the
    repository, no figures made elsewhere, nothing that writes the
    repository's documents)."""
    if not packaged:
        return True
    if not item.runnable or not item.packaged or item.kind in ('check', 'external'):
        return False
    return need(item) != ABSENT
