"""Sections of docs/timings.md that each bench owns (#475), so that one bench's run keeps the others' tables.

A section is the text between ``<!-- bench:NAME -->`` and ``<!-- /bench:NAME -->``. ``write_section`` replaces
its own section (or appends it); ``kept_sections`` returns every section, for a bench that writes the whole file
(test_bench_selection.py) to put back. A lock file beside the table keeps two benches from writing at once."""
import os
import re
import time

LOCK_WAIT_S = 30.0


def _marks(name):
    return '<!-- bench:%s -->' % name, '<!-- /bench:%s -->' % name


def kept_sections(path):
    """Every marked section in ``path`` (with its marks), in order, as one string ('' when there is none)."""
    if not os.path.exists(path):
        return ''
    with open(path, encoding='utf-8') as f:
        text = f.read()
    found = re.findall(r'<!-- bench:([\w-]+) -->.*?<!-- /bench:\1 -->', text, flags=re.S)
    out = []
    for name in found:
        a, b = _marks(name)
        out.append(text[text.index(a):text.index(b) + len(b)])
    return '\n\n'.join(out)


class _Lock:
    def __init__(self, path):
        self.path = path + '.lock'

    def __enter__(self):
        end = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                if time.monotonic() > end:
                    raise TimeoutError('another bench holds %s' % self.path)
                time.sleep(0.1)

    def __exit__(self, *exc):
        os.remove(self.path)


def write_section(path, name, lines):
    """Replace section ``name`` of ``path`` with ``lines`` (appended when it is not there yet)."""
    a, b = _marks(name)
    block = '\n'.join([a] + list(lines) + [b])
    with _Lock(path):
        text = ''
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                text = f.read()
        if a in text and b in text:
            text = text[:text.index(a)] + block + text[text.index(b) + len(b):]
        else:
            text = text.rstrip('\n') + ('\n\n' if text.strip() else '') + block + '\n'
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
