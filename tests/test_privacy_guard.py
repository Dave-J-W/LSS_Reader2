"""The privacy guard the sessions on the owner's PC commit through (``.githooks/privacy_guard.py``; owner,
2026-12-02: they push to main directly and the privacy review is a periodic audit). It refuses private folders,
raw detector data and SPEC files outside the public sample folders, and passes what the repository holds now."""
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '.githooks'))

import privacy_guard as pg      # noqa: E402


def test_what_the_repository_holds_passes():
    files = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split('\n')
    assert pg.problems([f for f in files if f], ROOT) == []


def test_it_refuses_private_data(tmp_path):
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs' / 'run7').write_text('#F /data/x\n#E 1\n')
    (tmp_path / 'docs' / 'table.csv').write_text('a,b\n1,2\n')
    got = dict(pg.problems(['sample_data/private/x.csv', 'sample_data/bu\\y', 'docs/frame.TIF', 'docs/run7',
                            'docs/table.csv', 'sample_data/NX_school/2026sep/pilatus/a.tif'], str(tmp_path)))
    assert set(got) == {'sample_data/private/x.csv', 'sample_data/bu\\y', 'docs/frame.TIF', 'docs/run7'}


def test_the_hook_refuses_a_staged_private_file(tmp_path):
    def git(*a):
        return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a], cwd=tmp_path,
                              capture_output=True, text=True)
    git('init', '-q')
    (tmp_path / 'ok.txt').write_text('fine\n')
    (tmp_path / 'scan.h5').write_bytes(b'\x89HDF')
    git('add', 'ok.txt', 'scan.h5')
    r = subprocess.run([sys.executable, os.path.join(ROOT, '.githooks', 'privacy_guard.py')], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 1 and 'scan.h5' in r.stderr and 'ok.txt' not in r.stderr


def test_the_hook_uses_the_configured_python(tmp_path):
    """`git config lss.python` picks the interpreter, so a broken bare `python` (the Windows Store stub) can't
    block or skip the guard."""
    sh = shutil.which('sh')
    if not sh:
        pytest.skip('no sh to run the hook with')

    def git(*a):
        return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a], cwd=tmp_path,
                              capture_output=True, text=True)
    git('init', '-q')
    git('config', 'lss.python', sys.executable.replace('\\', '/'))
    (tmp_path / 'scan.h5').write_bytes(b'\x89HDF')
    git('add', 'scan.h5')
    r = subprocess.run([sh, os.path.join(ROOT, '.githooks', 'pre-commit').replace('\\', '/')], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 1 and 'scan.h5' in r.stderr
