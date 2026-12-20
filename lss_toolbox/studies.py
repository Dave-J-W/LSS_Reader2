"""Studies on disk, for the Studies window (``lss_toolbox.studyview``, Tools > Studies…): the public ones in
``docs/studies`` and, when it has been downloaded, those of the private companion repository LSS_Reader2-private
(owner, 2026-12-08: "a reader auxiliary module that shows some study results and figures if one has downloaded the
private repo"; ``docs/notes/2026-12-08-private-repository.md``).

A study is a folder holding a summary (``summary.md``, else ``README.md`` or ``walkthrough.md``) with its figures
and tables beside it, in subfolders too. In the private repository (``studies/<name>/``) the summary starts with a
header between ``---`` lines, one ``key: value`` per line; a line starting with ``#`` is a comment:

    ---
    title: One line saying what the study finds
    status: candidate
    issue: 457
    script: tests/tools/excess_scatter.py
    commit: 7429ac65
    date: 2026-12-08
    ---

``status`` is ``private`` (also when the header or the key is missing), ``candidate``, ``released`` or ``never``;
it says what a release tranche does with the study (the private repository's RELEASE.md). Any other value reads as
``unknown`` and the study is treated as private. Public studies have no header: their status is ``public``.

Where the private repository is looked for (``find_private``), the first that holds a ``studies`` folder wins:

1. ``$LSS_PRIVATE_STUDIES``: the clone, or its ``studies`` folder;
2. the folder chosen in the Studies window (the preference ``private_studies_dir``);
3. a folder named LSS_Reader2-private, in any letter case, beside this checkout or the program, or where clones
   usually go: the home folder, ``Documents/GitHub`` (GitHub Desktop), ``source/repos``, ``git``, ``repos``.

Nothing here needs Qt, and nothing is written.
"""
import os
import sys

from . import ROOT, packaged

ENV = 'LSS_PRIVATE_STUDIES'
PREF = 'private_studies_dir'
REPO_NAME = 'LSS_Reader2-private'
REPO_URL = 'https://github.com/Dave-J-W/LSS_Reader2-private'
PUBLIC_URL = 'https://github.com/Dave-J-W/LSS_Reader2/tree/main/docs/studies'
STATUSES = ('private', 'candidate', 'released', 'never')
SUMMARIES = ('summary.md', 'README.md', 'readme.md', 'walkthrough.md')
FIGURES = ('.png', '.svg', '.jpg', '.jpeg', '.gif')
TABLES = ('.csv', '.tsv')
DEPTH = 3                                   # levels of subfolders of a study that are listed
CLONE_PLACES = ('', 'Documents/GitHub', 'source/repos', 'git', 'repos')
SKIP_DIRS = ('__pycache__', 'decrypted')


class Study:
    """One study folder.

    ``name`` (the folder's), ``path``, ``kind`` ('private' or 'public'), ``title``, ``status``, ``meta`` (the
    header's fields, keys in lower case), ``summary`` (the summary's path, or None), ``body`` (its text without
    the header), ``figures``, ``tables`` and ``files`` (paths relative to ``path``, with '/'), ``problems``
    (what is wrong with the header, in words)."""

    def __init__(self, name, path, kind):
        self.name, self.path, self.kind = name, path, kind
        self.title, self.status, self.meta = name, 'public' if kind == 'public' else 'private', {}
        self.summary, self.body = None, ''
        self.figures, self.tables, self.files, self.problems = [], [], [], []
        self.trail = None                   # its trail folder of step cards, if it has one

    @property
    def date(self):
        return self.meta.get('date', '')

    def matches(self, text):
        """Whether ``text`` (lower case) is in its title, name, status, date or header fields."""
        if not text:
            return True
        hay = ' '.join([self.title, self.name, self.status, self.kind] + list(self.meta.values())).lower()
        return text in hay

    def __repr__(self):
        return 'Study(%r, %r, %r)' % (self.name, self.kind, self.status)


def read_header(text):
    """(fields, body): the ``key: value`` lines between a first line ``---`` and the next ``---``, and the text
    after them. Without that header: ({}, text)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != '---':
        return {}, text
    fields = {}
    for i, line in enumerate(lines[1:], 1):
        s = line.strip()
        if s == '---':
            return fields, ''.join(lines[i + 1:])
        if not s or s.startswith('#') or ':' not in s:
            continue
        key, value = s.split(':', 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        if value:
            fields[key.strip().lower()] = value
    return {}, text                         # no closing line: not a header


def first_heading(text):
    """The text of the first level-1 heading (``# ...``), or ''."""
    for line in text.splitlines():
        if line.startswith('# '):
            return line[2:].strip()
    return ''


def _files(path):
    out = []
    base = len(path.rstrip(os.sep)) + 1
    for dirpath, dirnames, filenames in os.walk(path):
        depth = dirpath[base:].count(os.sep) + 1 if len(dirpath) > base else 0
        dirnames[:] = sorted(d for d in dirnames if not d.startswith('.') and d not in SKIP_DIRS and depth < DEPTH)
        for n in sorted(filenames):
            if not n.startswith('.'):
                out.append(os.path.join(dirpath, n)[base:].replace(os.sep, '/'))
    return out


def read_study(path, kind):
    """The Study in folder ``path`` ('private' or 'public')."""
    s = Study(os.path.basename(os.path.normpath(path)), path, kind)
    s.files = _files(path)
    s.figures = [f for f in s.files if f.lower().endswith(FIGURES)]
    s.tables = [f for f in s.files if f.lower().endswith(TABLES)]
    s.summary = next((os.path.join(path, n) for n in SUMMARIES if os.path.isfile(os.path.join(path, n))), None)
    trail = os.path.join(path, 'trail')
    s.trail = trail if os.path.isdir(trail) else None      # step cards (lss_toolbox.trail, AGENTS.md rule 17)
    text = ''
    if s.summary:
        try:
            with open(s.summary, encoding='utf-8', errors='replace') as f:
                text = f.read().lstrip('﻿')
        except OSError as e:
            s.problems.append('the summary could not be read (%s)' % e)
    s.meta, s.body = read_header(text)
    s.title = s.meta.get('title') or first_heading(s.body) or s.name
    if kind != 'public':
        status = s.meta.get('status', 'private').lower()
        if status not in STATUSES:
            s.problems.append('status "%s" is none of %s: treated as private' % (status, ', '.join(STATUSES)))
            status = 'unknown'
        s.status = status
    return s


def scan(root, kind):
    """The studies in the folder ``root``: one per subfolder that holds a summary, a figure or a table, sorted by
    name. Folders whose names start with '_' or '.' (the template) are left out."""
    try:
        names = sorted(os.listdir(root), key=str.lower)
    except (OSError, TypeError):
        return []
    out = []
    for name in names:
        path = os.path.join(root, name)
        if name.startswith(('_', '.')) or not os.path.isdir(path):
            continue
        s = read_study(path, kind)
        if s.summary or s.figures or s.tables:
            out.append(s)
    return out


def studies_dir(path):
    """The ``studies`` folder of a clone of the private repository, given as the clone or as that folder; else
    None."""
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(path))
    sub = os.path.join(path, 'studies')
    if os.path.isdir(sub):
        return sub
    if os.path.basename(os.path.normpath(path)).lower() == 'studies' and os.path.isdir(path):
        return path
    return None


def search_places(home=None):
    """Clones named LSS_Reader2-private (any letter case) beside this checkout or the packaged program, then in
    the usual clone places under the home folder, in that order."""
    home = os.path.expanduser('~') if home is None else home
    parents = [os.path.dirname(ROOT)]
    if packaged():
        parents.append(os.path.dirname(os.path.dirname(os.path.abspath(sys.executable))))
    parents += [os.path.join(home, *p.split('/')) if p else home for p in CLONE_PLACES]     # #843: this OS's separator
    out = []
    for parent in parents:
        try:
            names = os.listdir(parent)
        except OSError:
            continue
        for n in names:
            p = os.path.join(parent, n)
            if n.lower() == REPO_NAME.lower() and os.path.isdir(p) and p not in out:
                out.append(p)
    return out


def find_private(chosen=None, environ=None, places=None):
    """(the private repository's studies folder, how it was found), or (None, why not): from
    ``$LSS_PRIVATE_STUDIES``, else the folder ``chosen`` in the window, else ``places`` (default
    ``search_places()``)."""
    environ = os.environ if environ is None else environ
    env = environ.get(ENV)
    if env:
        d = studies_dir(env)
        if d:
            return d, 'from $%s' % ENV
        return None, '$%s is %s, which holds no studies folder' % (ENV, env)
    if chosen:
        d = studies_dir(chosen)
        if d:
            return d, 'the folder chosen'
    for place in (search_places() if places is None else places):
        d = studies_dir(place)
        if d:
            return d, 'found at %s' % place
    if chosen:
        return None, 'the folder chosen (%s) holds no studies folder any more' % chosen
    return None, 'not downloaded'


def public_dir():
    """``docs/studies`` of this checkout, or None (the packaged program carries no documents)."""
    d = os.path.join(ROOT, 'docs', 'studies')
    return d if os.path.isdir(d) else None
