"""Refuse a push that would publish a private name or a local path (owner, 2026-12-06: the privacy scan runs
before the push, not after it). The rules it serves are in ``docs/PRIVACY.md``.

Run by ``.githooks/pre-push`` once a clone has ``git config core.hooksPath .githooks``. Git passes the remote's
name and URL as arguments, and one line per ref on stdin: ``<local ref> <local sha> <remote ref> <remote sha>``.
``python .githooks/push_guard.py --check <file>...`` searches files on disk instead, to try a terms file.

**What it reads:** everything the push would publish that the remote doesn't have yet. That is each new commit's
message and each new file version (``git rev-list --objects <pushed> --not <the remote's refs>``), with zip
containers (xlsx, docx, pptx, zip, npz) unpacked.

**What it refuses:**
- what ``privacy_guard.py`` refuses at commit time, for a commit that went past it;
- a local path that names an account (``C:\\Users\\<name>``, ``/home/<name>``, ``/Users/<name>``), a network share
  (``\\\\<host>\\<share>``) or a folder on a drive other than C; placeholders aside;
- a private name, from two sources:
  - the terms files: ``sample_data/private/privacy_terms.txt``, files named by ``git config lss.privacyTerms``,
    and ``$LSS_PRIVACY_TERMS`` (one name per line; ``re:`` starts a pattern; ``!`` stops a name being flagged);
  - the private folders themselves: the names of their files and folders, each SPEC file's ``#F`` name and
    ``#D`` date, and where a linked private folder really is.

**Only what the push adds counts.** A file version is flagged where it holds a finding more often than the same
file on the remote does (the pushed branch there, or the remote's main). A name already published there is not
flagged again on every edit of that file.

**Findings are shown masked,** so that a refusal can be quoted without publishing the name.

It cannot judge a derived number, a figure or a curve: that stays the audit's job (``docs/privacy_audit.md``).
``git push --no-verify`` skips it: only with the owner's say-so. It fails closed: an error refuses the push.
"""
import io
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import privacy_guard as pg      # noqa: E402

TERMS_FILE = 'sample_data/private/privacy_terms.txt'
MAX_BYTES = 64 * 2 ** 20        # a file version (or zip member) larger than this is not searched
MIN_NAME = 6                    # a name read from the private folders counts from this length on

# Account names, hosts and folders that are placeholders, CI's or the cloud containers', not a person's
PLACEHOLDER_ACCOUNTS = frozenset((
    'user', 'users', 'username', 'someone', 'somebody', 'you', 'your', 'yourname', 'name', 'me', 'public',
    'default', 'default user', 'all users', 'shared', 'runner', 'runneradmin', 'root', 'ubuntu', 'vscode',
    'codespace', 'jovyan', 'admin', 'guest', 'example', 'foo', 'x', 'xxx'))
PLACEHOLDER_HOSTS = frozenset((
    'server', 'fileserver', 'host', 'hostname', 'machine', 'computer', 'nas', 'example', 'localhost', 'share',
    'users', 'wsl', 'wsl$', 'wsl.localhost'))
PLACEHOLDER_FOLDERS = frozenset((
    'data', 'path', 'folder', 'dir', 'temp', 'tmp', 'scratch', 'example', 'my', 'your', 'some', 'x'))
# Names in the private folders that say nothing about a sample: the fixed layout and the operating system's own
GENERIC_NAMES = frozenset((
    'privacy_terms', 'readme', 'private', 'encrypted', 'sample_data', 'extracted_data', 'reflectivity',
    'fluorescence', 'calibration', 'processed', 'analysis', 'figures', 'results', 'backup', 'archive', 'desktop',
    'desktop.ini', 'thumbs', 'thumbs.db', '.ds_store', 'untitled', 'document', 'documents', 'downloads',
    'onedrive', 'dropbox', 'program files', 'microsoft', 'windows', 'appdata', 'roaming', 'python', 'scripts',
    '__pycache__', 'detector', 'detectors', 'research', 'projects', 'beamtime', 'beamtimes'))
DETECTOR_DIRS = ('pilatus', 'apex', 'vortex', 'images', 'frames', 'mca')      # beside a SPEC file: not descended
SESSION_DIRS = ('figures',)     # sessions' private copies of public figures (docs/PRIVACY.md): their names are public

WIN_ACCOUNT = re.compile(r'(?i)(?<![a-z0-9])[a-z]:(?:\\\\|\\|/){1,2}users(?:\\\\|\\|/){1,2}([^\\/\s"\'<>|:*?`)\]]+)')
HOME_ACCOUNT = re.compile(r'(?<![\w.~:])/(?:home|Users)/([A-Za-z0-9._-]+)')
# a share's host and name each 2 characters or more, not right after a drive letter (an escaped C:\\\\Work\\\\x)
SHARE = re.compile(r'(?<![\\\w:])\\{2,4}([A-Za-z0-9][A-Za-z0-9.-]{1,62})(?:\\\\|\\)[A-Za-z0-9$][\w.$-]+')
OTHER_DRIVE = re.compile(r'(?<![A-Za-z0-9_\\])([D-Z]):(?:\\\\|\\|/)([A-Za-z0-9_][\w .-]*)')

KINDS = {'name': 'a private name', 'account': 'an account name in a local path', 'share': 'a network share',
         'drive': 'a folder on a drive other than C'}


# ---- what counts as a finding -------------------------------------------------------------------------------

def trie_pattern(words):
    """One regex for any of ``words`` (lowercase literals), built as a trie, so that thousands of names cost one
    pass over a text."""
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node[''] = {}

    def build(node):
        alts = [re.escape(ch) + build(sub) for ch, sub in sorted(node.items()) if ch]
        if not alts:
            return ''
        body = alts[0] if len(alts) == 1 else '(?:%s)' % '|'.join(alts)
        return '(?:%s)?' % body if '' in node else body

    words = [w for w in words if w]
    return re.compile(build(trie)) if words else None


def placeholder_account(name):
    n = name.strip().lower()
    return n in PLACEHOLDER_ACCOUNTS or not re.search(r'[a-z0-9]', n) or n[0] in '{$%[(.'


class Scanner:
    """Counts the findings in a text: ``(kind, value)`` → how often."""

    def __init__(self, names=(), patterns=()):
        self.names = sorted({n.lower() for n in names if n and n.strip()})
        self.trie = trie_pattern(self.names)
        self.patterns = list(patterns)              # (source, compiled)

    def counts(self, text, paths=True):
        """``paths=False`` for a binary file read as text, where the path patterns would match noise."""
        c = Counter()
        low = text.lower()
        if self.trie is not None:
            for m in self.trie.finditer(low):
                c[('name', m.group(0))] += 1
        for src, rx in self.patterns:
            n = sum(1 for _ in rx.finditer(text))
            if n:
                c[('name', 're:' + src)] += n
        if not paths:
            return c
        # each path pattern runs only where its fixed part occurs (large data files have none)
        accounts = ([WIN_ACCOUNT] if 'users' in low else []) + \
            ([HOME_ACCOUNT] if '/home/' in text or '/Users/' in text else [])
        for rx in accounts:
            for m in rx.finditer(text):
                if not placeholder_account(m.group(1)):
                    c[('account', m.group(1).lower())] += 1
        if '\\\\' in text:
            for m in SHARE.finditer(text):
                if m.group(1).lower() not in PLACEHOLDER_HOSTS:
                    c[('share', m.group(1).lower())] += 1
        if ':/' in text or ':\\' in text:
            for m in OTHER_DRIVE.finditer(text):
                folder = m.group(2).strip()
                if folder and folder.split()[0].lower() not in PLACEHOLDER_FOLDERS:
                    c[('drive', '%s:/%s' % (m.group(1).lower(), folder.lower()))] += 1
        return c


def mask(value):
    """A finding as it may be quoted: its first and last character and its length."""
    s = str(value)
    if len(s) <= 3:
        return '%d characters' % len(s)
    return '%s...%s, %d characters' % (s[0], s[-1], len(s))


def describe(key):
    kind, value = key
    if kind == 'name' and value.startswith('re:'):
        return 'a private name (a pattern of a terms file)'
    return '%s (%s)' % (KINDS[kind], mask(value))


# ---- where the private names come from -----------------------------------------------------------------------

def private_roots(root):
    """``root``, and the main clone's root where ``root`` is a linked worktree (``git worktree add``): a worktree
    has no private folder of its own, so without the main clone's it would check against no names at all."""
    out = [root]
    r = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=root, capture_output=True, text=True)
    common = r.stdout.strip()
    if r.returncode == 0 and common:
        common = common if os.path.isabs(common) else os.path.join(root, common)
        common = os.path.normpath(common)
        if os.path.basename(common).lower() == '.git':
            main = os.path.dirname(common)
            if os.path.normcase(os.path.realpath(main)) != os.path.normcase(os.path.realpath(root)):
                out.append(main)
    return out


def term_files(root):
    """The terms files that exist: ``git config lss.privacyTerms`` (any number), ``$LSS_PRIVACY_TERMS``
    (os.pathsep between files) and ``sample_data/private/privacy_terms.txt`` (here and in the main clone)."""
    r = subprocess.run(['git', 'config', '--get-all', 'lss.privacyTerms'], cwd=root, capture_output=True,
                       text=True)
    named = [p.strip() for p in r.stdout.splitlines()]
    named += os.environ.get('LSS_PRIVACY_TERMS', '').split(os.pathsep)
    named += [os.path.join(r, *TERMS_FILE.split('/')) for r in private_roots(root)]
    out = []
    for p in named:
        if not p.strip():
            continue
        p = os.path.expanduser(p.strip())
        p = p if os.path.isabs(p) else os.path.join(root, p)
        if os.path.isfile(p) and p not in out:
            out.append(p)
    return out


def read_terms(files):
    """(names, patterns, allowed) from terms files: one name per line, matched anywhere and in any case; ``#``
    starts a comment; ``re:<regex>`` adds a pattern; ``!<name>`` stops a name being flagged."""
    names, patterns, allowed = set(), [], set()
    for f in files:
        with open(f, encoding='utf-8', errors='replace') as fh:
            for i, line in enumerate(fh, 1):
                s = line.strip()
                if not s or s.startswith('#'):
                    continue
                if s.startswith('!'):
                    allowed.add(s[1:].strip().lower())
                elif s.startswith('re:'):
                    try:
                        patterns.append((s[3:].strip(), re.compile(s[3:].strip(), re.IGNORECASE)))
                    except re.error:
                        raise ValueError('line %d of %s is not a valid pattern' % (i, f)) from None
                else:
                    names.add(s.lower())
    return names, patterns, allowed


def reduced(name):
    """A file's name without its extension and the frame or spectrum part its detector adds."""
    stem = os.path.splitext(name)[0] if '.' in name[1:] else name
    stem = re.sub(r'(?i)_SCAN-\d+.*$', '', stem)
    return re.sub(r'(?i)_\d+_mca$', '', stem).strip()


def candidate(name):
    """``name`` lowercased if it is distinctive enough to search for, else None: at least MIN_NAME characters with
    a letter, not generic, and with a digit, or with ``_``, ``-`` or a space and 8 characters or more. Plain words
    (an "isotherms" folder) would flag ordinary prose."""
    low = name.strip().lower()
    if len(low) < MIN_NAME or not re.search(r'[a-z]', low) or low in GENERIC_NAMES:
        return None
    if not (re.search(r'[0-9]', low) or (re.search(r'[_ -]', low) and len(low) >= 8)):
        return None
    return low


def _folder(root, rel):
    return os.path.join(root, *rel.strip('/').split('/'))


def folder_names(root, remote='origin'):
    """The names read from the private folders (``privacy_guard.PRIVATE``) that the remote's main doesn't hold yet,
    in its files or as a path: the names of files and folders (not descending into detector folders beside a SPEC
    file, whose frames are named after it, nor into ``figures``, where sessions keep private copies of public
    figures), each SPEC file's ``#F`` name and ``#D`` date, and the parts of where a linked private folder really
    is. A name already published isn't flagged again (it can't be taken back); new places for it are the audit's to
    find."""
    names, seen = set(), set()
    for rel, top in [(rel, _folder(r, rel)) for r in private_roots(root) for rel in pg.PRIVATE]:
        key = os.path.normcase(os.path.realpath(top))
        if key in seen:
            continue
        seen.add(key)
        if not os.path.isdir(top):
            continue
        real = os.path.realpath(top)
        if os.path.normcase(real) != os.path.normcase(os.path.abspath(top)):
            names.update(candidate(p) for p in re.split(r'[\\/]', real) if p)
        for d, dirs, files in os.walk(top):
            dirs[:] = [x for x in dirs if not x.lower().startswith(DETECTOR_DIRS + SESSION_DIRS)
                       and not x.startswith('.')]
            names.update(candidate(x) for x in dirs)
            for f in files:
                stem = candidate(reduced(f))
                if stem:
                    names.update((stem, f.lower()))
                if f.lower().endswith(pg.RAW):
                    continue
                try:
                    with open(os.path.join(d, f), 'rb') as fh:
                        head = fh.read(4096)
                except OSError:
                    continue
                if head.startswith(b'#F '):
                    names.update(spec_header_names(head))
    names.discard(None)
    return names - published(names, root, remote)


def published(names, root, remote):
    """The ``names`` that the remote's main already holds, in a text file or as a part of a path. One read of its
    blobs (``git cat-file --batch``) and one pass of the names' trie over each text file, lowercased: a few seconds
    on the reader's tree, where ``git grep -i -F -o`` with every name took 15 minutes and missed names that a
    one-name grep finds."""
    base = next((r for r in ('refs/remotes/%s/%s' % (remote, n) for n in ('HEAD', 'main', 'master'))
                 if has_object(r + '^{commit}', root)), None)
    if base is None or not names:
        return set()
    paths = git(['ls-tree', '-r', '--name-only', base], root).decode('utf-8', 'replace').lower()
    parts = set(re.split(r'[/\n]', paths))
    rx = trie_pattern(sorted(names))
    blobs = [l.split()[2] for l in git(['ls-tree', '-r', base], root).decode('utf-8', 'replace').splitlines()
             if l.split()[1] == 'blob']
    found = set()
    for data in read_objects(sorted(set(blobs)), root).values():
        if data is None or b'\0' in data[:8000]:          # binary, as git grep -I
            continue
        found.update(m.group(0) for m in rx.finditer(data.decode('utf-8', 'replace').lower()))
    return {n for n in names if n in parts or any(n in m for m in found)}


def spec_header_names(head):
    """The ``#F`` file name (and its stem) and the ``#D`` date of a SPEC file's header (a date with a time)."""
    out = set()
    for line in head.decode('utf-8', 'replace').splitlines()[:60]:
        if line.startswith('#S '):
            break
        if line.startswith('#F '):
            base = re.split(r'[\\/]', line[3:].strip())[-1]
            out.update((candidate(base), candidate(reduced(base))))
        elif line.startswith('#D ') and re.search(r'\d{1,2}:\d{2}', line):
            out.add(line[3:].strip().lower())
    out.discard(None)
    return out


def make_scanner(root, remote='origin'):
    """The scanner for this clone, and (names from terms files, names from the private folders)."""
    names, patterns, allowed = read_terms(term_files(root))
    folder = folder_names(root, remote)
    return Scanner((names | folder) - allowed, patterns), (len(names) + len(patterns), len(folder - allowed))


# ---- what the push would publish ------------------------------------------------------------------------------

def git(args, root, data=None):
    r = subprocess.run(['git'] + list(args), cwd=root, input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError('git %s: %s' % (' '.join(args[:2]), r.stderr.decode('utf-8', 'replace').strip()))
    return r.stdout


def is_zero(sha):
    return not sha or set(sha) == {'0'}


def has_object(spec, root):
    return subprocess.run(['git', 'cat-file', '-e', spec], cwd=root, capture_output=True).returncode == 0


def what_the_remote_has(remote, remote_sha, root):
    """rev-list arguments for what the remote has: its remote-tracking refs (all remotes' when ``remote`` has
    none, as for a push to a bare URL) and the sha it reported for the pushed ref."""
    refs = git(['for-each-ref', '--format=%(refname)', 'refs/remotes/%s' % remote], root).split()
    ex = ['--remotes=%s' % remote] if refs else ['--remotes']
    if not is_zero(remote_sha) and has_object(remote_sha, root):
        ex.append(remote_sha)
    return ex


def bases(remote, remote_sha, root):
    """The commits on the remote to compare each file with: the pushed ref's tip there, and the remote's main."""
    out = []
    if not is_zero(remote_sha) and has_object(remote_sha + '^{commit}', root):
        out.append(remote_sha)
    for name in ('HEAD', 'main', 'master'):
        ref = 'refs/remotes/%s/%s' % (remote, name)
        if has_object(ref + '^{commit}', root):
            out.append(ref)
            break
    return out


def batch_check(shas, root):
    """sha → (type, size)."""
    if not shas:
        return {}
    out = git(['cat-file', '--batch-check'], root, ('\n'.join(shas) + '\n').encode())
    info = {}
    for line in out.decode('utf-8', 'replace').splitlines():
        parts = line.split()
        if len(parts) == 3:
            info[parts[0]] = (parts[1], int(parts[2]))
    return info


def read_objects(specs, root):
    """spec → the blob's or commit's bytes, or None where the spec names nothing (or a tree)."""
    if not specs:
        return {}
    out = git(['cat-file', '--batch'], root, ('\n'.join(specs) + '\n').encode('utf-8', 'surrogateescape'))
    got, pos = {}, 0
    for spec in specs:
        nl = out.index(b'\n', pos)
        head = out[pos:nl].decode('utf-8', 'replace').split()
        pos = nl + 1
        if len(head) != 3 or head[1] not in ('blob', 'tree', 'commit', 'tag'):
            got[spec] = None
            continue
        size = int(head[2])
        got[spec] = out[pos:pos + size] if head[1] in ('blob', 'commit') else None
        pos += size + 1
    return got


def new_objects(local_sha, exclude, root):
    """(new commits, new file versions as (sha, path, size)) reachable from ``local_sha`` but not from
    ``exclude``."""
    commits = git(['rev-list', local_sha, '--not'] + exclude, root).decode().split()
    lines = git(['rev-list', '--objects', local_sha, '--not'] + exclude, root).decode('utf-8', 'surrogateescape')
    named = [ln.split(' ', 1) for ln in lines.splitlines() if ln.strip()]
    info = batch_check([n[0] for n in named], root)
    blobs = [(n[0], n[1] if len(n) > 1 else '', info[n[0]][1]) for n in named
             if info.get(n[0], ('', 0))[0] == 'blob']
    return commits, blobs


def decode(data):
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return data.decode('utf-16', 'replace')
    return data.decode('utf-8', 'replace')


def is_text(data):
    """As git judges it: no NUL in the first 8 KB (a UTF-16 file, with its byte-order mark, counts as text)."""
    return data[:2] in (b'\xff\xfe', b'\xfe\xff') or b'\x00' not in data[:8192]


def texts(data):
    """(text, is it text) to search in a file version: its bytes, and each member of a zip container (its name
    and its content)."""
    out = [(decode(data), is_text(data))]
    if data[:4] == b'PK\x03\x04':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    out.append((info.filename, True))
                    if info.file_size <= MAX_BYTES:
                        member = z.read(info)
                        out.append((decode(member), is_text(member)))
        except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, ValueError):
            pass
    return out


def counts_of(data, scanner):
    c = Counter()
    for t, plain in texts(data):
        c.update(scanner.counts(t, paths=plain))
    return c


def path_problem(path, data):
    """What ``privacy_guard`` would refuse about a new path, judged on the file version itself."""
    q = path.replace('\\', '/')
    if q.startswith(pg.PRIVATE):
        return 'a file in a private folder'
    if q.startswith(pg.PUBLIC):
        return None
    if q.lower().endswith(pg.RAW):
        return 'raw detector data outside the public sample folders'
    if data[:3] == b'#F ':
        return 'a SPEC file outside the public sample folders'
    return None


def first_new_line(text, base_text, key, scanner):
    """The first line of ``text`` holding ``key`` that the base doesn't hold as it is, or None."""
    old = set(base_text.splitlines()) if base_text else set()
    for i, line in enumerate(text.splitlines(), 1):
        if line not in old and scanner.counts(line).get(key):
            return i
    return None


def scan_push(updates, remote, root, scanner):
    """(findings as (where, what), commits read, file versions read, notes) for the pushed refs."""
    findings, notes, seen_blobs, seen_commits = [], [], set(), set()
    for upd in updates:
        if len(upd) < 4 or is_zero(upd[1]):
            continue                                    # a deletion publishes nothing
        _local_ref, local_sha, _remote_ref, remote_sha = upd[:4]
        commits, blobs = new_objects(local_sha, what_the_remote_has(remote, remote_sha, root), root)
        commits = [c for c in commits if c not in seen_commits]
        seen_commits.update(commits)
        blobs = [b for b in blobs if (b[0], b[1]) not in seen_blobs]
        seen_blobs.update((b[0], b[1]) for b in blobs)
        base = bases(remote, remote_sha, root)
        small = [b for b in blobs if b[2] <= MAX_BYTES]
        notes += ['%s: not searched (%.0f MB)' % (b[1], b[2] / 2 ** 20) for b in blobs if b[2] > MAX_BYTES]
        specs = [b[0] for b in small] + ['%s:%s' % (c, b[1]) for b in small for c in base] + commits
        got = read_objects(specs, root)
        for sha, path, _size in small:
            data = got[sha]
            olds = [got['%s:%s' % (c, path)] for c in base]
            olds = [o for o in olds if o is not None]
            new = counts_of(data, scanner)
            old = Counter()
            for o in olds:
                old |= counts_of(o, scanner)            # the most any base holds
            if not olds:                                # a new path: the commit guard's checks, and its name
                why = path_problem(path, data)
                if why:
                    findings.append((path, why))
                findings += [(path, 'its path holds ' + describe(k)) for k in scanner.counts(path)]
            plain = data[:4] != b'PK\x03\x04' and is_text(data)
            for key in sorted(k for k, n in new.items() if n > old.get(k, 0)):
                line = first_new_line(decode(data), decode(olds[0]) if olds else '', key, scanner) if plain else None
                findings.append(('%s:%d' % (path, line) if line else path, describe(key)))
        for c in commits:
            body = got[c] or b''
            msg = decode(body.split(b'\n\n', 1)[1] if b'\n\n' in body else b'')
            findings += [('the message of commit %s' % c[:9], describe(k)) for k in sorted(scanner.counts(msg))]
    return findings, len(seen_commits), len(seen_blobs), notes


# ---- the hook ---------------------------------------------------------------------------------------------------

REFUSED = """push guard: push refused. It would publish:
{lines}
Take these out of your unpushed commits and push again: for the last commit, fix the file and
`git commit --amend`; for several, `git reset --soft @{{u}}` and commit again. Pushed history is permanent,
unpushed history is yours to rewrite. Findings are masked: never quote one in full anywhere public, #55 included.
`git push --no-verify` only with the owner's say-so (docs/PRIVACY.md)."""


def check_files(paths, scanner):
    findings = []
    for p in paths:
        with open(p, 'rb') as fh:
            data = fh.read(MAX_BYTES + 1)
        findings += [(p, describe(k)) for k in sorted(counts_of(data, scanner))]
    return findings


def main(argv, stdin):
    try:                                                # a Windows console's code page can't print every path
        sys.stderr.reconfigure(errors='backslashreplace')
    except (AttributeError, ValueError):
        pass
    root = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip() \
        or '.'
    try:
        remote = argv[0] if argv and argv[0] != '--check' else 'origin'
        scanner, (listed, folder) = make_scanner(root, remote)
        if argv[:1] == ['--check']:
            findings = check_files(argv[1:], scanner)
            for where, what in findings:
                print('push guard: %s: %s' % (where, what), file=sys.stderr)
            return 1 if findings else 0
        updates = [ln.split() for ln in stdin.read().splitlines() if ln.strip()]
        findings, n_commits, n_files, notes = scan_push(updates, remote, root, scanner)
    except Exception as e:                              # fail closed
        print('push guard: the check failed (%s: %s), push refused. Say so on #55; `git push --no-verify` only '
              "with the owner's say-so." % (type(e).__name__, e), file=sys.stderr)
        return 1
    if not listed and not folder:
        notes = list(notes) + ['checked against no private names: no terms file and no private folder here or in '
                               'the main clone (only local paths and shares were looked for). On the owner\'s PC, '
                               'set `git config lss.privacyTerms <file>`.']
    for n in notes:
        print('push guard: ' + n, file=sys.stderr)
    if findings:
        print(REFUSED.format(lines='\n'.join('  %s: %s' % f for f in findings)), file=sys.stderr)
        return 1
    print('push guard: %d new commits and %d new file versions read against %d names from terms files and %d '
          'from the private folders; nothing private found.' % (n_commits, n_files, listed, folder),
          file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], sys.stdin))
