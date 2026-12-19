"""Helpers shared by the tabs' fingerprints (#525: tests/test_gui_burn_tabs_fingerprint.py and
tests/test_gui_mca_tab_fingerprint.py): numbers written as text, numbers inside texts masked, and a diff that names
the field that differs.

- ``g(v, digits)``: a number to ``digits`` significant digits, as text;
- ``t(text)``: a text with every number in it written '#';
- ``diff(a, b, path, out, limit)``: where ``b`` differs from ``a``, one line per difference.
"""
import difflib
import json
import math
import re

NUMBER = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')


def g(v, digits=4):
    """A number to ``digits`` significant digits, as text (NaN and infinities by name)."""
    v = float(v)
    return repr(v) if not math.isfinite(v) else '%.*g' % (digits, v)


def t(text):
    """A text with every number in it written '#' (fit results differ by platform and BLAS kernel)."""
    return NUMBER.sub('#', text) if isinstance(text, str) else text


def label(item):
    """A short name for a list item in a diff's path: a control's kind and its text or title, '' for others."""
    if isinstance(item, dict):
        if 'kind' in item:
            words = item.get('text') or item.get('title') or ''
            return ' %s%s' % (item['kind'], (' %r' % words[:40]) if words else '')
        if 'text' in item and isinstance(item['text'], str):         # a sub-tab
            return ' %r' % item['text'][:40]
    return ''


def _key(item):
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def diff(a, b, path, out, limit=12):
    """Where ``b`` differs from ``a``: one line per differing leaf (its path, then reference -> now), at most
    ``limit``, so that a failure names the field rather than printing the whole tab. Lists are aligned first
    (difflib on each item's JSON), so that a control put in or taken out reads as one line, not as every neighbour
    after it differing; each list item in a path says its kind and text. A leaf of another type differs (True is not
    1, 1 is not 1.0)."""
    if len(out) >= limit:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in b:
                out.append('%s.%s: missing now' % (path, k))
            elif k not in a:
                out.append('%s.%s: new' % (path, k))
            else:
                diff(a[k], b[k], '%s.%s' % (path, k), out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        ops = difflib.SequenceMatcher(None, [_key(x) for x in a], [_key(x) for x in b], autojunk=False).get_opcodes()
        for op, i0, i1, j0, j1 in ops:
            if len(out) >= limit:
                return
            if op == 'equal':
                continue
            if op == 'replace' and i1 - i0 == j1 - j0:          # changed in place: say which fields
                for i, j in zip(range(i0, i1), range(j0, j1)):
                    diff(a[i], b[j], '%s[%d%s]' % (path, i, label(a[i])), out, limit)
                continue
            for i in range(i0, i1):
                out.append('%s[%d%s]: missing now' % (path, i, label(a[i])))
            for j in range(j0, j1):
                out.append('%s[+%d%s]: new' % (path, j, label(b[j])))
    elif a != b or type(a) is not type(b):
        out.append('%s: %r -> %r' % (path, a, b))
