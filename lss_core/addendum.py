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


_TRANSLIT = {'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'θ': 'theta', 'λ': 'lambda', 'μ': 'mu',
             'σ': 'sigma', 'τ': 'tau', 'χ': 'chi', 'ω': 'omega', 'Δ': 'delta', '−': ' minus ', '²': '2', '³': '3'}


def slug(text):
    """A key part from a term: Greek letters and math signs spelled out, then only a-z, 0-9 and hyphens."""
    t = re.sub(r'(?<=\s)-(?=\s)', ' minus ', text)
    t = ''.join(_TRANSLIT.get(c, c) for c in t)
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')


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
                    book.problems.append('section %d has no meta comment' % n)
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
                words = _list(f.get('also'))
                for x in words:
                    if not x.isdigit():
                        book.problems.append('entry %r: also %r is not a section number' % (title, x))
                also = tuple(int(x) for x in words if x.isdigit())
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
    place = 0
    for ln in (glossary or '').splitlines():
        m = _GLOSS.match(ln)
        if not m:
            cells = [c.strip() for c in ln.strip().strip('|').split('|')]
            if ln.lstrip().startswith('|') and not re.fullmatch(r'[-:\s|]*', ln) and cells[0].lower() != 'term':
                book.problems.append('glossary row not read: %s' % ln.strip()[:60])
            continue
        place += 1
        term = m.group('term').strip()
        title = (term + ' ' + m.group('rest').strip()).strip()
        key = 'glossary.' + (slug(term) or 'term-%d' % place)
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
