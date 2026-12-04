"""The Tools' import tracer parses each file once per version (#416): what it lists is what the walk of before
lists, a changed file is read again, and a module made since is found (only the statements are kept, not which
files exist)."""
import ast
import os
import time

import pytest

from lss_toolbox import ROOT, catalog, introspect


def _reference_imports_of(path, dirs):
    """The tracer's one-level imports as computed before #416: a walk of a fresh parse each time."""
    out = set()
    try:
        with open(path, encoding='utf-8') as f:
            tree = ast.parse(f.read(), filename=path)
    except (OSError, SyntaxError):
        return out
    pkg_dir = os.path.dirname(path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split('.')
                for i in range(1, len(parts) + 1):
                    f = introspect._module_file('.'.join(parts[:i]), dirs)
                    if f:
                        out.add(f)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = pkg_dir
                for _ in range(node.level - 1):
                    base = os.path.dirname(base)
                here = [base]
                mod = node.module or ''
                f = introspect._module_file(mod, here) if mod else os.path.join(base, '__init__.py')
                if f and os.path.isfile(f):
                    out.add(f)
                for a in node.names:
                    g = introspect._module_file('.'.join(filter(None, [mod, a.name])), here)
                    if g:
                        out.add(g)
            elif node.module:
                parts = node.module.split('.')
                for i in range(1, len(parts) + 1):
                    f = introspect._module_file('.'.join(parts[:i]), dirs)
                    if f:
                        out.add(f)
                for a in node.names:
                    g = introspect._module_file(node.module + '.' + a.name, dirs)
                    if g:
                        out.add(g)
    return out


# slow (#439): 43 s on the runner; a study/table depth check, nightly. Parse-once's own tests below stay in quick.
@pytest.mark.slow
def test_every_file_the_tools_reach_lists_the_imports_the_walk_of_before_lists():
    introspect.forget()
    checked = 0
    for script in sorted(set(catalog.scripts())):
        path = os.path.join(ROOT, script)
        dirs = [os.path.dirname(path), ROOT, os.path.join(ROOT, 'tests')]
        for rel in introspect.repo_imports(script):
            f = os.path.join(ROOT, rel)
            assert introspect._imports_of(f, dirs) == _reference_imports_of(f, dirs), (script, rel)
            checked += 1
    assert checked > 500


def _counting(monkeypatch):
    introspect.forget()
    parsed = []
    real = introspect._parse

    def parse(path):
        parsed.append(os.path.basename(path))
        return real(path)
    monkeypatch.setattr(introspect, '_parse', parse)
    return parsed


def test_a_file_is_parsed_once_per_version_and_a_module_made_since_is_found(tmp_path, monkeypatch):
    parsed = _counting(monkeypatch)
    a, dirs = tmp_path / 'a.py', [str(tmp_path)]
    a.write_text('import b\n')
    assert introspect._imports_of(str(a), dirs) == set()                 # b.py is not there yet
    (tmp_path / 'b.py').write_text('X = 1\n')
    assert introspect._imports_of(str(a), dirs) == {str(tmp_path / 'b.py')}
    assert introspect.docstring(str(a)) == '' and not introspect.uses_argparse(str(a))
    assert parsed == ['a.py']
    a.write_text('"""New."""\nimport b\nimport c\n')                      # a new version: size and time differ
    later = time.time_ns() + 10 ** 9
    os.utime(a, ns=(later, later))
    (tmp_path / 'c.py').write_text('')
    assert introspect._imports_of(str(a), dirs) == {str(tmp_path / 'b.py'), str(tmp_path / 'c.py')}
    assert introspect.docstring(str(a)) == 'New.' and parsed == ['a.py', 'a.py']


def test_a_file_that_does_not_parse_is_read_again_once_mended(tmp_path, monkeypatch):
    parsed = _counting(monkeypatch)
    a, dirs = tmp_path / 'a.py', [str(tmp_path)]
    (tmp_path / 'b.py').write_text('')
    a.write_text('import b\ndef broken(:\n')
    assert introspect._imports_of(str(a), dirs) == set() and introspect.docstring(str(a)) == ''
    a.write_text('import b\n')
    later = time.time_ns() + 10 ** 9
    os.utime(a, ns=(later, later))
    assert introspect._imports_of(str(a), dirs) == {str(tmp_path / 'b.py')}
    assert introspect._imports_of(str(tmp_path / 'missing.py'), dirs) == set()
    assert parsed.count('a.py') == 3                     # the broken version twice (nothing kept), the mended once
